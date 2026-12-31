from collections.abc import Mapping
from functools import cached_property
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from rest_framework import serializers

from rdmo.accounts.serializers.v1 import UserLookupSerializer
from rdmo.accounts.utils import get_full_name
from rdmo.conditions.models import Condition
from rdmo.core.constants import VALUE_TYPE_FILE
from rdmo.core.serializers import MarkdownSerializerMixin, TranslationSerializerMixin
from rdmo.domain.models import Attribute
from rdmo.questions.models import Catalog, Page, Question
from rdmo.services.validators import ProviderValidator
from rdmo.tasks.models import Task
from rdmo.views.models import View

from ...constants import ROLE_CHOICES
from ...models import (
    Integration,
    IntegrationOption,
    Invite,
    Issue,
    IssueResource,
    Membership,
    Project,
    Snapshot,
    Value,
    Visibility,
)
from ...utils import save_project_fields
from ...validators import (
    ProjectFieldsConflictValidator,
    ProjectFieldsValidator,
    ProjectParentValidator,
    ValueConflictValidator,
    ValueQuotaValidator,
    ValueRangeValidator,
    ValueTypeValidator,
)


class ProjectUserSerializer(serializers.ModelSerializer):
    current = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    socialaccounts = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = [
            'id',
            'current',
            'username',
            'first_name',
            'last_name',
            'full_name',
            'email',
            'socialaccounts',
        ]

    def get_full_name(self, obj) -> str:
        return get_full_name(obj)

    def get_socialaccounts(self, obj) -> list[dict[str, str]]:
        if settings.SOCIALACCOUNT:
            return [
                {
                    'provider': socialaccount.provider,
                    'uid': socialaccount.uid,
                }
                for socialaccount in obj.socialaccount_set.all()
            ]
        else:
            return []

    def get_current(self, obj) -> bool:
        request = self.context.get('request')
        if request:
            return obj == request.user


class ProjectAncestorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = (
            'id',
            'title',
        )


class ProjectHierarchySerializer(serializers.ModelSerializer):
    current = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = (
            'id',
            'current',
            'title',
            'permissions',
            'children',
        )

    def get_current(self, obj):
        project = self.context.get('project')
        if project:
            return project.id == obj.id

    def get_permissions(self, obj) -> dict[str, bool]:
        request = self.context.get('request')
        return {
            'can_view_project': request.user.has_perm('projects.view_project_object', obj),
            'can_change_project': request.user.has_perm('projects.change_project_object', obj),
            'can_delete_project': request.user.has_perm('projects.delete_project_object', obj),
        }

    def get_children(self, obj):
        # get the children from the cached mptt tree
        serializer = ProjectHierarchySerializer(obj.get_children(), many=True, read_only=True, context=self.context)
        return serializer.data


class ProjectFieldOptionField(serializers.IntegerField):
    def get_attribute(self, instance):
        # use option_id, so that the option does not need to be fetched from the database
        return instance.option_id


class ProjectFieldSerializer(serializers.ModelSerializer):
    option = ProjectFieldOptionField(required=False, allow_null=True, default=None)

    # updated is writable, so that the client can send it back to be checked for conflicts
    updated = serializers.DateTimeField(required=False, allow_null=True)

    class Meta:
        model = Value
        fields = (
            'id',
            'created',
            'updated',
            'text',
            'option',
            'external_id',
            'unit',
            'value_type',
            'disabled',
        )
        read_only_fields = (
            'created',
            'value_type',
            'disabled',
        )


class ProjectFieldsSerializer(serializers.Serializer):
    class Meta:
        validators = [
            ProjectFieldsValidator(),
            ProjectFieldsConflictValidator(),
        ]

    def get_fields(self):
        fields = super().get_fields()
        for field in settings.PROJECT_FIELDS:
            fields[field] = ProjectFieldSerializer(required=False, allow_null=True)
        return fields

    @cached_property
    def attribute_ids(self):
        return {field: question.attribute_id for field, question in self.context['project_fields'].items()}

    def to_representation(self, values):
        # the values of the project fields are prefetched as a list into project.fields by the viewset,
        # map them to the keys of the PROJECT_FIELDS (if there are more than one, use the first)
        values_by_attribute = {}
        for value in values:
            values_by_attribute.setdefault(value.attribute_id, value)

        return super().to_representation(
            {field: values_by_attribute.get(attribute_id) for field, attribute_id in self.attribute_ids.items()}
        )


class ProjectCopyFieldsSerializer(ProjectFieldsSerializer):
    class Meta:
        # the values are stored in the new project, so they are not checked for conflicts with the original
        validators = [
            ProjectFieldsValidator(),
        ]


class ProjectSerializer(MarkdownSerializerMixin, serializers.ModelSerializer):
    class CatalogField(serializers.PrimaryKeyRelatedField):
        def get_queryset(self):
            queryset = Catalog.objects.filter_for_user(self.context['request'].user)

            # find the projects current catalog
            instance = self.root.instance
            catalog_id = getattr(instance, 'catalog_id', None)
            if catalog_id is None:
                return queryset

            # allow the project to keep its current catalog, even if it is unavailable to the user
            return Catalog.objects.filter(Q(pk__in=queryset.values('pk')) | Q(pk=catalog_id))

    class ParentField(serializers.PrimaryKeyRelatedField):
        def get_queryset(self):
            return Project.objects.filter_user(self.context['request'].user)

    markdown_fields = ('catalog_help',)

    catalog = CatalogField(required=True)

    parent = ParentField(required=False, allow_null=True)
    parent_title = serializers.CharField(source='parent.title', read_only=True)

    site = serializers.PrimaryKeyRelatedField(read_only=True)

    owners = ProjectUserSerializer(many=True, read_only=True)
    managers = ProjectUserSerializer(many=True, read_only=True)
    authors = ProjectUserSerializer(many=True, read_only=True)
    guests = ProjectUserSerializer(many=True, read_only=True)

    ancestors = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    current_role = serializers.SerializerMethodField()
    highest_role = serializers.SerializerMethodField()
    last_changed = serializers.DateTimeField(read_only=True)

    visibility = serializers.SerializerMethodField()

    fields = ProjectFieldsSerializer(required=False)

    class Meta:
        model = Project
        fields = (
            'id',
            'title',
            'description',
            'fields',
            'catalog',
            'catalog_uri',
            'catalog_title',
            'catalog_help',
            'parent',
            'parent_title',
            'owners',
            'managers',
            'authors',
            'guests',
            'created',
            'updated',
            'current_role',
            'highest_role',
            'last_changed',
            'site',
            'progress_total',
            'progress_count',
            'visibility',
            'ancestors',
            'permissions',
        )
        validators = [
            ProjectParentValidator(),
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance:
            # this prefetches the ancestors of all instances for the serializer in one
            # query and caches them in the project instances
            projects = self.instance if isinstance(self.instance, list) else [self.instance]
            prefetched = Project.objects.prefetch_ancestors(projects)
            for project in projects:
                project._cached_ancestors = prefetched[project.id]

    def create(self, validated_data):
        project_fields_data = validated_data.pop('fields', {})
        project = super().create(validated_data)
        save_project_fields(self.context['project_fields'], project, project_fields_data)
        return project

    def update(self, instance, validated_data):
        project_fields_data = validated_data.pop('fields', {})
        project = super().update(instance, validated_data)
        save_project_fields(self.context['project_fields'], project, project_fields_data)
        return project

    def get_permissions(self, obj) -> dict[str, bool]:
        request = self.context.get('request')
        return {
            'can_view_project': request.user.has_perm('projects.view_project_object', obj),
            'can_change_project': request.user.has_perm('projects.change_project_object', obj),
            'can_delete_project': request.user.has_perm('projects.delete_project_object', obj),
            'can_leave_project': request.user.has_perm('projects.leave_project_object', obj),
            'can_export_project': request.user.has_perm('projects.export_project_object', obj),
            'can_import_project': request.user.has_perm('projects.import_project_object', obj),
            'can_view_visibility': request.user.has_perm('projects.view_visibility_object', obj),
            'can_add_visibility': request.user.has_perm('projects.add_visibility_object', obj),
            'can_change_visibility': request.user.has_perm('projects.change_visibility_object', obj),
            'can_delete_visibility': request.user.has_perm('projects.delete_visibility_object', obj),
            'can_view_membership': request.user.has_perm('projects.view_membership_object', obj),
            'can_add_membership': request.user.has_perm('projects.add_membership_object', obj),
            'can_change_membership': request.user.has_perm('projects.change_membership_object', obj),
            'can_delete_membership': request.user.has_perm('projects.delete_membership_object', obj),
            'can_view_invite': request.user.has_perm('projects.view_invite_object', obj),
            'can_add_invite': request.user.has_perm('projects.add_invite_object', obj),
            'can_change_invite': request.user.has_perm('projects.change_invite_object', obj),
            'can_delete_invite': request.user.has_perm('projects.delete_invite_object', obj),
            'can_view_integration': request.user.has_perm('projects.view_integration_object', obj),
            'can_add_integration': request.user.has_perm('projects.add_integration_object', obj),
            'can_change_integration': request.user.has_perm('projects.change_integration_object', obj),
            'can_delete_integration': request.user.has_perm('projects.delete_integration_object', obj),
            'can_view_issue': request.user.has_perm('projects.view_issue_object', obj),
            'can_add_issue': request.user.has_perm('projects.add_issue_object', obj),
            'can_change_issue': request.user.has_perm('projects.change_issue_object', obj),
            'can_delete_issue': request.user.has_perm('projects.delete_issue_object', obj),
            'can_view_snapshot': request.user.has_perm('projects.view_snapshot_object', obj),
            'can_add_snapshot': request.user.has_perm('projects.add_snapshot_object', obj),
            'can_change_snapshot': request.user.has_perm('projects.change_snapshot_object', obj),
            'can_delete_snapshot': request.user.has_perm('projects.delete_snapshot_object', obj),
            'can_rollback_snapshot': request.user.has_perm('projects.rollback_snapshot_object', obj),
            'can_export_snapshot': request.user.has_perm('projects.export_snapshot_object', obj),
            'can_view_value': request.user.has_perm('projects.view_value_object', obj),
            'can_add_value': request.user.has_perm('projects.add_value_object', obj),
            'can_change_value': request.user.has_perm('projects.change_value_object', obj),
            'can_delete_value': request.user.has_perm('projects.delete_value_object', obj),
        }

    def get_current_role(self, obj):
        if hasattr(obj, 'current_role') and obj.current_role is not None:
            return {
                'role': obj.current_role,
                'role_display': dict(ROLE_CHOICES)[obj.current_role],
            }

    def get_highest_role(self, obj):
        if hasattr(obj, 'highest_role') and obj.highest_role is not None:
            return {
                'role': obj.highest_role,
                'role_display': dict(ROLE_CHOICES)[obj.highest_role],
                'project_id': obj.highest_role_project_id,
                'project_title': obj.highest_role_project_title,
                'membership_id': obj.highest_role_membership_id,
            }

    def get_ancestors(self, obj) -> list[dict[str, Any]]:
        return ProjectAncestorSerializer(obj.get_cached_ancestors(), many=True, context=self.context).data

    def get_visibility(self, obj) -> dict:
        if hasattr(obj, 'visibility'):
            return {
                'help_display': obj.visibility.get_help_display(),
            }


class ProjectListSerializer(ProjectSerializer):
    class Meta:
        model = Project
        fields = ProjectSerializer.Meta.fields

    def get_permissions(self, obj) -> dict[str, bool]:
        request = self.context.get('request')
        return {
            'can_view_project': request.user.has_perm('projects.view_project_object', obj),
            'can_change_project': request.user.has_perm('projects.change_project_object', obj),
            'can_delete_project': request.user.has_perm('projects.delete_project_object', obj),
        }


class ProjectIndexSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ('id', 'title')


class ProjectCopySerializer(ProjectSerializer):
    fields = ProjectCopyFieldsSerializer(required=False)

    class Meta:
        model = Project
        fields = ProjectSerializer.Meta.fields


class ProjectResolveSerializer(serializers.Serializer):
    set_prefix = serializers.CharField(allow_blank=True)
    set_index = serializers.IntegerField()
    element_type = serializers.ChoiceField(choices=['pages', 'questionsets', 'questions', 'optionsets', 'conditions'])
    element_id = serializers.IntegerField()


class ProjectVisibilitySerializer(serializers.ModelSerializer):
    help_display = serializers.CharField(source='get_help_display', read_only=True)

    class Meta:
        model = Visibility
        fields = (
            'project',
            'sites',
            'groups',
            'help_display',
        )


class ProjectMembershipSerializer(serializers.ModelSerializer):
    user = ProjectUserSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = (
            'id',
            'user',
            'role',
        )


class ProjectMembershipCreateSerializer(UserLookupSerializer, serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.all(),
        allow_null=True,
        required=False,
    )
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = Membership
        fields = (
            'id',
            'user',
            'role',
            'lookup',  # write-only
            'first_name',  # read-only
            'last_name',  # read-only
            'email',  # read-only
        )

    def validate_user(self, value):
        if self.context['view'].project.memberships.filter(user=value).exists():
            raise serializers.ValidationError(_('The user is already a member of this project.'))
        return value

    def validate(self, data):
        lookup = data.pop('lookup', None)
        if lookup:
            if data.get('user'):
                raise serializers.ValidationError(_('Cannot combine `lookup` and `user`.'))
            user, _email = self.resolve_lookup(lookup)
            self.validate_user(user)
            data['user'] = user

        user = data.get('user')
        if not user:
            raise serializers.ValidationError(_('User account must be provided via `user` or `lookup`.'))

        return data


class ProjectMembershipUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = ('role',)


class ProjectMembershipHierarchySerializer(serializers.ModelSerializer):
    user = ProjectUserSerializer(read_only=True)
    project = ProjectAncestorSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = (
            'id',
            'user',
            'role',
            'project',
        )


class ProjectIntegrationOptionSerializer(serializers.ModelSerializer):
    secret = serializers.SerializerMethodField()
    value = serializers.CharField(allow_blank=True, required=False)
    remove = serializers.BooleanField(default=False, required=False, write_only=True)

    class Meta:
        model = IntegrationOption
        fields = (
            'key',
            'title',
            'value',
            'secret',
            'remove',
        )

    def get_secret(self, obj):
        if obj.secret:
            return True

        provider = obj.integration.provider
        if provider is None:
            return False

        return any(field.get('key') == obj.key and field.get('secret', False) for field in provider.fields)

    # if the value is secret, set configured and remove value
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        if representation['secret']:
            representation['configured'] = bool(instance.value)
            representation.pop('value', None)
        return representation


class ProjectIntegrationSerializer(serializers.ModelSerializer):
    provider = serializers.SerializerMethodField()
    webhook = serializers.SerializerMethodField()
    options = ProjectIntegrationOptionSerializer(many=True)

    class Meta:
        model = Integration
        fields = (
            'id',
            'title',
            'provider_key',
            'provider',
            'webhook',
            'options',
        )
        validators = [
            ProviderValidator(),
        ]

    def create(self, validated_data):
        provider_key = validated_data.get('provider_key')
        project = validated_data.get('project')
        title = validated_data.get('title')
        options = {option.get('key'): option.get('value') for option in validated_data.get('options', [])}

        integration = Integration(project=project, title=title, provider_key=provider_key)
        integration.save()
        integration.save_options(options)

        return integration

    def update(self, integration, validated_data):
        options = {
            option.get('key'): '' if option.get('remove', False) else option.get('value')
            for option in validated_data.get('options', [])
        }

        title = validated_data.get('title')
        if title is not None:
            integration.title = title
            integration.save(update_fields=('title',))

        for field in integration.provider.fields:
            key = field.get('key')
            if field.get('secret', False) and key not in options:
                options[key] = integration.get_option_value(key)

        integration.save_options(options)

        return integration

    def get_provider(self, obj):
        provider = obj.provider
        if provider is None:
            return None
        return {attr: getattr(provider, attr, None) for attr in ['label', 'send_label', 'description']}

    def get_webhook(self, obj):
        provider = obj.get_provider(self.context.get('request'))
        if provider is not None:
            return provider.get_webhook_data()


class ProjectInviteSerializer(serializers.ModelSerializer):
    user = ProjectUserSerializer(read_only=True)

    class Meta:
        model = Invite
        fields = (
            'id',
            'user',
            'email',
            'role',
            'timestamp',
        )


class ProjectInviteCreateSerializer(UserLookupSerializer, serializers.ModelSerializer):
    timestamp = serializers.DateTimeField(read_only=True)
    user = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.all(),
        allow_null=True,
        required=False,
    )
    email = serializers.EmailField(required=False, allow_null=True)

    class Meta:
        model = Invite
        fields = (
            'id',
            'user',
            'email',
            'role',
            'lookup',
            'timestamp',
        )

    def validate_user(self, value):
        if self.context['view'].project.memberships.filter(user=value).exists():
            raise serializers.ValidationError(_('The user is already a member of this project.'))
        return value

    def validate_email(self, value):
        if self.context['view'].project.memberships.filter(user__email=value).exists():
            raise serializers.ValidationError(_('A user with that email address is already a member of this project.'))
        return value

    def validate(self, data):
        User = get_user_model()

        lookup = data.pop('lookup', None)

        if lookup:
            if data.get('user') or data.get('email'):
                raise serializers.ValidationError(
                    _('`lookup` must not be combined with `user` or `email`.'),
                )
            user, email = self.resolve_lookup(lookup)
            if user:
                self.validate_user(user)
            elif email:
                self.validate_email(email)
            data['user'], data['email'] = user, email

        user = data.get('user')
        email = data.get('email')

        if not user and not email and not lookup:
            raise serializers.ValidationError(
                _('Either a user account, an email address or a lookup must be provided.')
            )
        elif user and email and not lookup:
            raise serializers.ValidationError(_('User account and email address are mutually exclusive.'))

        if user:
            data['email'] = user.email
        elif email:
            try:
                data['user'] = User.objects.get(email=email)
            except User.DoesNotExist:
                data['user'] = None
            except User.MultipleObjectsReturned as e:
                raise serializers.ValidationError(
                    {'email': _('Multiple user accounts found with that email address.')}
                ) from e

        return data

    def create(self, validated_data):
        invite = super().create(validated_data)
        invite.make_token()
        invite.save()
        return invite


class ProjectInviteUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invite
        fields = ('role',)


class ProjectIssueTaskConditionSerializer(serializers.ModelSerializer):
    target_option_text = serializers.CharField(source='target_option.text', read_only=True)

    class Meta:
        model = Condition
        fields = (
            'id',
            'source',
            'relation',
            'relation_label',
            'target_text',
            'target_option',
            'target_option_text',
        )


class ProjectIssueTaskSerializer(MarkdownSerializerMixin, serializers.ModelSerializer):
    markdown_fields = ('title', 'text')

    task_type_display = serializers.CharField(source='get_task_type_display', read_only=True)
    task_area_display = serializers.CharField(source='get_task_area_display', read_only=True)
    conditions = ProjectIssueTaskConditionSerializer(read_only=True, many=True)

    class Meta:
        model = Task
        fields = (
            'id',
            'uri',
            'order',
            'task_type',
            'task_type_display',
            'task_area',
            'task_area_display',
            'title',
            'text',
            'conditions',
            'is_sendable',
        )


class ProjectIssueResourceSerializer(serializers.ModelSerializer):
    integration = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = IssueResource
        fields = (
            'id',
            'integration',
            'url',
        )


class ProjectIssuePageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Page
        fields = (
            'id',
            'title',
            'help',
        )


class ProjectIssueQuestionSerializer(serializers.ModelSerializer):
    pages = ProjectIssuePageSerializer(source='page_list', read_only=True, many=True)

    class Meta:
        model = Question
        fields = (
            'id',
            'attribute',
            'text',
            'help',
            'pages',
        )


class ProjectIssueSerializer(serializers.ModelSerializer):
    task = ProjectIssueTaskSerializer(read_only=True, allow_null=True)
    resources = ProjectIssueResourceSerializer(read_only=True, many=True)
    questions = ProjectIssueQuestionSerializer(read_only=True, many=True)

    active = serializers.BooleanField(read_only=True)
    resolve = serializers.BooleanField(read_only=True)
    dates = serializers.ReadOnlyField()

    class Meta:
        model = Issue
        fields = (
            'id',
            'task',
            'status',
            'active',
            'resolve',
            'resources',
            'dates',
            'questions',
        )


class ProjectSnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = Snapshot
        fields = (
            'id',
            'title',
            'description',
            'created',
            'updated',
        )


class ProjectValueSerializer(serializers.ModelSerializer):
    attribute = serializers.PrimaryKeyRelatedField(queryset=Attribute.objects.all(), required=True)

    class Meta:
        model = Value
        fields = (
            'id',
            'created',
            'updated',
            'attribute',
            'attribute_uri',
            'set_prefix',
            'set_index',
            'set_collection',
            'collection_index',
            'text',
            'option',
            'option_uri',
            'file_name',
            'file_url',
            'value_type',
            'unit',
            'external_id',
            'disabled',
        )
        validators = (
            ValueConflictValidator(),
            ValueQuotaValidator(),
            ValueTypeValidator(),
            ValueRangeValidator(),
        )


class ValueSetSelectorSerializer(serializers.Serializer):
    element_type = serializers.ChoiceField(choices=('page', 'questionset'))
    element_id = serializers.IntegerField(min_value=1)
    expected_value_id = serializers.IntegerField(min_value=1)
    page_id = serializers.IntegerField(min_value=1)
    ancestor_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False)
    set_prefix = serializers.CharField(allow_blank=True, max_length=16, trim_whitespace=False)
    set_index = serializers.IntegerField(min_value=0)

    def validate(self, attrs):
        if hasattr(self.initial_data, 'getlist') and any(
            key != 'ancestor_ids' and len(self.initial_data.getlist(key)) != 1 for key in self.initial_data
        ):
            raise serializers.ValidationError(_('Repeated set parameters.'))
        if self.initial_data.keys() - self.fields.keys():
            raise serializers.ValidationError(_('Unexpected set parameters.'))
        return attrs


class ValueSetCopySerializer(ValueSetSelectorSerializer):
    minimum_set_index = serializers.IntegerField(min_value=0, required=False)
    title = serializers.CharField(required=False)


class ProjectViewsSerializer(MarkdownSerializerMixin, serializers.ModelSerializer):
    markdown_fields = ('title', 'help')

    class Meta:
        model = View
        fields = (
            'id',
            'title',
            'help',
        )


class ProjectAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Value
        fields = (
            'id',
            'created',
            'updated',
            'file_name',
            'file_url',
        )


class ProjectAnswersSerializer(serializers.Serializer):
    html = serializers.CharField(read_only=True)
    attachments = ProjectAttachmentSerializer(many=True, read_only=True)


class ProjectQuestionsSerializer(serializers.Serializer):
    html = serializers.CharField(read_only=True)


class ProjectFileSerializer(serializers.ModelSerializer):
    file_name = serializers.ReadOnlyField()

    class Meta:
        model = Value
        fields = (
            'id',
            'file_name',
        )


class ProjectViewSerializer(MarkdownSerializerMixin, serializers.ModelSerializer):
    markdown_fields = ('title', 'help')

    html = serializers.SerializerMethodField()
    attachments = serializers.SerializerMethodField()

    class Meta:
        model = View
        fields = (
            'id',
            'title',
            'help',
            'html',
            'attachments',
        )

    def get_html(self, obj):
        return self.context.get('html', '')

    def get_attachments(self, obj):
        attachments = self.context.get('attachments', [])
        serializer = ProjectAttachmentSerializer(attachments, many=True, read_only=True)
        return serializer.data


class MembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = (
            'id',
            'project',
            'user',
            'role',
        )


class IntegrationSerializer(serializers.ModelSerializer):
    provider = serializers.SerializerMethodField()
    options = ProjectIntegrationOptionSerializer(many=True, read_only=True)

    class Meta:
        model = Integration
        fields = (
            'id',
            'project',
            'title',
            'provider_key',
            'provider',
            'options',
        )

    def get_provider(self, obj):
        provider = obj.provider
        if provider is None:
            return None
        return {attr: getattr(provider, attr, None) for attr in ['label', 'send_label', 'description']}


class InviteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invite
        fields = (
            'id',
            'project',
            'user',
            'email',
            'role',
            'timestamp',
        )


class UserInviteSerializer(InviteSerializer):
    title = serializers.CharField(source='project.title', read_only=True)
    description = serializers.CharField(source='project.description', read_only=True)

    class Meta:
        model = Invite
        fields = (
            *InviteSerializer.Meta.fields,
            'title',
            'description',
            'token',
        )


class IssueTaskSerializer(serializers.ModelSerializer):
    task_type_display = serializers.CharField(source='get_task_type_display', read_only=True)
    task_area_display = serializers.CharField(source='get_task_area_display', read_only=True)
    conditions = ProjectIssueTaskConditionSerializer(read_only=True, many=True)

    class Meta:
        model = Task
        fields = (
            'id',
            'uri',
            'order',
            'task_type',
            'task_type_display',
            'task_area',
            'task_area_display',
            'title',
            'text',
            'conditions',
            'is_sendable',
        )


class IssueResourceSerializer(serializers.ModelSerializer):
    integration = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = IssueResource
        fields = (
            'id',
            'integration',
            'url',
        )


class IssuePageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Page
        fields = (
            'id',
            'title',
            'help',
        )


class IssueQuestionSerializer(serializers.ModelSerializer):
    pages = ProjectIssuePageSerializer(source='page_list', read_only=True, many=True)

    class Meta:
        model = Question
        fields = (
            'id',
            'text',
            'help',
            'pages',
        )


class IssueSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(read_only=True)

    task = IssueTaskSerializer(read_only=True, allow_null=True)
    resources = IssueResourceSerializer(read_only=True, many=True)
    questions = IssueQuestionSerializer(read_only=True, many=True)

    active = serializers.BooleanField(read_only=True)
    resolve = serializers.BooleanField(read_only=True)
    dates = serializers.ReadOnlyField()

    class Meta:
        model = Issue
        fields = (
            'id',
            'project',
            'task',
            'status',
            'active',
            'resolve',
            'resources',
            'dates',
            'questions',
        )


class ProjectIssueSendSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=128)
    message = serializers.CharField()
    attachments_answers = serializers.ListField(
        child=serializers.ChoiceField(choices=('project_answers',)),
        required=False,
        default=list,
    )
    attachments_views = serializers.PrimaryKeyRelatedField(
        many=True,
        required=False,
        default=list,
        queryset=View.objects.none(),
    )
    attachments_files = serializers.PrimaryKeyRelatedField(
        many=True,
        required=False,
        default=list,
        queryset=Value.objects.none(),
    )
    attachments_snapshot = serializers.PrimaryKeyRelatedField(
        required=False,
        allow_null=True,
        default=None,
        queryset=Snapshot.objects.none(),
    )
    attachments_format = serializers.ChoiceField(
        choices=settings.EXPORT_FORMATS,
        required=False,
        allow_null=True,
        default=None,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        project = self.context.get('project')
        if project:
            self.fields['attachments_views'].child_relation.queryset = project.views.all()
            self.fields['attachments_files'].child_relation.queryset = project.values.filter(
                value_type=VALUE_TYPE_FILE,
            )
            self.fields['attachments_snapshot'].queryset = project.snapshots.all()

    def validate(self, data):
        snapshot = data.get('attachments_snapshot')

        snapshot_id = snapshot.id if snapshot else None
        if any(value.snapshot_id != snapshot_id for value in data['attachments_files']):
            raise serializers.ValidationError({'attachments_files': _('Select a valid choice.')})

        if (data['attachments_answers'] or data['attachments_views']) and not data.get('attachments_format'):
            raise serializers.ValidationError({'attachments_format': _('This field is required.')})

        return data


class ProjectIssueSendEmailSerializer(ProjectIssueSendSerializer):
    recipients = serializers.ListField(
        child=serializers.ChoiceField(choices=settings.EMAIL_RECIPIENTS_CHOICES),
        required=False,
        default=list,
    )
    recipients_input = serializers.CharField(
        required=False,
        allow_blank=True,
        default='',
    )

    def validate_recipients_input(self, recipients_input):
        if recipients_input and not settings.EMAIL_RECIPIENTS_INPUT:
            raise serializers.ValidationError(_('This field is not available.'))

        email_field = serializers.EmailField()
        return [email_field.run_validation(line.strip()) for line in recipients_input.splitlines() if line.strip()]

    def validate(self, data):
        data = super().validate(data)

        if not data['recipients'] and not data['recipients_input']:
            raise serializers.ValidationError({'recipients': _('At least one recipient is required.')})

        return data


class ProjectIssueSendIntegrationSerializer(ProjectIssueSendSerializer):
    integration = serializers.PrimaryKeyRelatedField(queryset=Integration.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        project = self.context.get('project')
        if project:
            self.fields['integration'].queryset = project.integrations.all()

    def validate_integration(self, integration):
        if integration.provider is None:
            raise serializers.ValidationError(_('Select a valid choice.'))
        return integration


class SnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = Snapshot
        fields = (
            'id',
            'project',
            'title',
            'description',
            'created',
            'updated',
        )


class ValueSerializer(serializers.ModelSerializer):
    attribute = serializers.PrimaryKeyRelatedField(queryset=Attribute.objects.all(), required=True)

    class Meta:
        model = Value
        fields = (
            'id',
            'created',
            'updated',
            'project',
            'snapshot',
            'attribute',
            'attribute_uri',
            'set_prefix',
            'set_index',
            'set_collection',
            'collection_index',
            'text',
            'option',
            'option_uri',
            'file_name',
            'file_url',
            'value_type',
            'unit',
            'external_id',
            'disabled',
        )


class ValueSetCopyResultSerializer(serializers.Serializer):
    set_prefix = serializers.CharField(allow_blank=True)
    set_index = serializers.IntegerField()
    values = ValueSerializer(many=True)


class ValueSearchSerializer(serializers.ModelSerializer):
    project_label = serializers.CharField(source='project.title', required=False, read_only=True)
    snapshot_label = serializers.CharField(source='snapshot.title', required=False, read_only=True)
    set_label = serializers.CharField(required=False, read_only=True)
    value_label = serializers.CharField(source='label', read_only=True)

    class Meta:
        model = Value
        fields = (
            'id',
            'attribute',
            'project_label',
            'snapshot_label',
            'set_label',
            'value_label',
            'set_prefix',
            'set_index',
            'set_collection',
            'collection_index',
            'text',
            'option',
            'external_id',
        )
