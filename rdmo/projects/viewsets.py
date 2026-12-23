from collections import defaultdict
from functools import cached_property

from django.conf import settings
from django.contrib.sites.shortcuts import get_current_site
from django.db import transaction
from django.db.models import Case, F, IntegerField, OuterRef, Prefetch, Q, Subquery, When
from django.db.models.functions import Coalesce, Greatest
from django.http import Http404, HttpResponseRedirect
from django.template import TemplateSyntaxError
from django.template.loader import render_to_string
from django.utils.translation import gettext_lazy as _

from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.generics import get_object_or_404
from rest_framework.mixins import ListModelMixin, RetrieveModelMixin, UpdateModelMixin
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.reverse import reverse
from rest_framework.viewsets import GenericViewSet, ModelViewSet, ReadOnlyModelViewSet

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework_extensions.mixins import NestedViewSetMixin

from rdmo.conditions.models import Condition
from rdmo.conditions.prefetch import condition_prefetch
from rdmo.core.constants import VALUE_TYPE_FILE
from rdmo.core.exceptions import SendMailException
from rdmo.core.mail import send_mail
from rdmo.core.permissions import HasModelPermission
from rdmo.core.plugins import get_plugins
from rdmo.core.utils import get_file_size, human2bytes, is_truthy, render_to_format, return_file_response
from rdmo.core.views import ChoicesViewSet
from rdmo.options.models import OptionSet
from rdmo.questions.models import Catalog, Page, Question, QuestionSet
from rdmo.questions.prefetch import get_page_prefetch_lookups
from rdmo.views.models import View

from .constants import ROLE_CHOICES, ROLE_RANKS
from .exceptions import CatalogMissingConflict, CatalogMissingNotFound
from .exports.utils import get_exports, handle_download, handle_export
from .filters import (
    AttributeFilterBackend,
    IssueActiveFilterBackend,
    OptionFilterBackend,
    ProjectDateFilterBackend,
    ProjectOrderingFilter,
    ProjectRoleFilterBackend,
    ProjectSearchFilterBackend,
    ProjectUserFilterBackend,
    SnapshotFilterBackend,
)
from .imports.copy import copy_project
from .imports.utils import get_imports, handle_import, handle_upload
from .issues import annotate_issues
from .models import Continuation, Integration, Invite, Issue, Membership, Project, Snapshot, Value, Visibility
from .permissions import (
    HasProjectCreateImportsModelPermission,
    HasProjectCreatePermission,
    HasProjectExportModelPermission,
    HasProjectExportObjectPermission,
    HasProjectImportModelPermission,
    HasProjectImportObjectPermission,
    HasProjectImportsModelPermission,
    HasProjectImportsObjectPermission,
    HasProjectIssueSendModelPermission,
    HasProjectIssueSendObjectPermission,
    HasProjectIssueSyncModelPermission,
    HasProjectIssueSyncObjectPermission,
    HasProjectLeavePermission,
    HasProjectPagePermission,
    HasProjectPermission,
    HasProjectProgressModelPermission,
    HasProjectProgressObjectPermission,
    HasProjectSnapshotExportObjectPermission,
    HasProjectsPermission,
    HasProjectVisibilityModelPermission,
    HasProjectVisibilityObjectPermission,
)
from .progress import (
    compute_navigation,
    compute_page,
    compute_progress,
)
from .serializers.v1 import (
    IntegrationSerializer,
    InviteSerializer,
    IssueSerializer,
    MembershipSerializer,
    ProjectAnswersSerializer,
    ProjectCopySerializer,
    ProjectFileSerializer,
    ProjectHierarchySerializer,
    ProjectIndexSerializer,
    ProjectIntegrationSerializer,
    ProjectInviteCreateSerializer,
    ProjectInviteSerializer,
    ProjectInviteUpdateSerializer,
    ProjectIssueSendEmailSerializer,
    ProjectIssueSendIntegrationSerializer,
    ProjectIssueSerializer,
    ProjectListSerializer,
    ProjectMembershipCreateSerializer,
    ProjectMembershipHierarchySerializer,
    ProjectMembershipSerializer,
    ProjectMembershipUpdateSerializer,
    ProjectQuestionsSerializer,
    ProjectResolveSerializer,
    ProjectSerializer,
    ProjectSnapshotSerializer,
    ProjectValueSerializer,
    ProjectViewSerializer,
    ProjectViewsSerializer,
    ProjectVisibilitySerializer,
    SnapshotSerializer,
    UserInviteSerializer,
    ValueSearchSerializer,
    ValueSerializer,
)
from .serializers.v1.overview import CatalogSerializer, ProjectOverviewSerializer
from .serializers.v1.page import PageSerializer, QuestionSerializer
from .signals import value_created, value_deleted, value_updated
from .utils import (
    check_conditions,
    check_options,
    compute_answers_document_nodes,
    compute_set_prefix_from_set_value,
    compute_value_maps,
    get_contact_message,
    get_issue_send_content,
    get_project_fields,
    get_value_path,
    render_attachments,
    save_project_fields,
    send_contact_message,
    send_invite_email,
)


class ProjectPagination(PageNumberPagination):
    page_size = settings.PROJECT_TABLE_PAGE_SIZE


class ProjectViewSet(ModelViewSet):
    permission_classes = (HasModelPermission | HasProjectsPermission,)
    pagination_class = ProjectPagination

    filter_backends = (
        DjangoFilterBackend,
        ProjectUserFilterBackend,
        ProjectRoleFilterBackend,
        ProjectDateFilterBackend,
        ProjectOrderingFilter,
        ProjectSearchFilterBackend,
    )
    filterset_fields = (
        'title',
        # user is part of ProjectUserFilterBackend
        'catalog',
        'catalog__uri',
    )
    ordering_fields = (
        'title',
        'progress',
        'role',
        'current_role',
        'highest_role',
        'owner',
        'updated',
        'created',
        'last_changed',
    )

    @cached_property
    def project_fields(self):
        return get_project_fields()

    def get_queryset(self):
        if hasattr(self, '_cached_queryset'):
            return self._cached_queryset

        # for the user action (below), we need to set filter_for_user to s to filter the
        # projects for the current user regardless of their permissions, e.g. for admins
        filter_for_user = self.action == 'user'

        # create a query to prefetch the memberships incl. the socialaccounts
        membership_queryset = Membership.objects.select_related('user')
        if settings.SOCIALACCOUNT:
            membership_queryset = membership_queryset.prefetch_related('user__socialaccount_set')

        queryset = Project.objects.filter_user(self.request.user, filter_for_user).distinct()
        if self.action in (
            'answers',
            'export',
            'export_download',
            'export_snapshot',
            'export_snapshot_download',
            'exports',
            'navigation',
            'update_import',
            'update_imports',
            'update_upload',
        ):
            # these actions only need the project catalog and visibility before computing the answer tree.
            return queryset.select_related('catalog', 'visibility')
        elif self.action in ('resolve', 'resolve_post'):
            # these actions fetch values, elements, and conditions explicitly, so they
            # do not need the project prefetches or last_changed annotation.
            return queryset

        if self.action == 'index':
            self._cached_queryset = queryset.values('id', 'title').order_by('title', 'id')
            return self._cached_queryset

        queryset = queryset.prefetch_related(
            Prefetch('memberships', queryset=membership_queryset, to_attr='prefetched_memberships'),
        ).select_related('catalog', 'visibility')

        # prepare subquery for the role of the current user
        current_role_subquery = Subquery(
            Membership.objects.filter(project=OuterRef('pk'), user=self.request.user).values('role'),
        )

        # create a case for the highest role in the hierarchy, and the other way around
        role_rank_case = Case(
            *[When(role=role, then=rank) for role, rank in ROLE_RANKS.items()],
            output_field=IntegerField(),
        )

        # prepare subquery for the highest role in the hierarchy for the current user
        highest_role_membership_subquery = (
            Membership.objects.filter(
                user=self.request.user,
                project__tree_id=OuterRef('tree_id'),
                project__lft__lte=OuterRef('lft'),
                project__rght__gte=OuterRef('rght'),
            )
            .annotate(role_rank=role_rank_case)
            .order_by('-role_rank')
        )

        # prepare subquery for last_changed
        last_changed_subquery = Subquery(
            Value.objects.filter(project=OuterRef('pk')).order_by('-updated').values('updated')[:1],
        )

        # prefetch the values for the project fields as a list in project.fields
        # (without PROJECT_FIELDS, attribute_ids is empty and no query is performed)
        if self.action in (
            'list',
            'user',
            'retrieve',
            'create',
            'update',
            'partial_update',
            'copy',
        ):
            attribute_ids = [question.attribute_id for question in self.project_fields.values()]
            queryset = queryset.prefetch_related(
                Prefetch(
                    'values',
                    queryset=Value.objects.filter(
                        snapshot=None,
                        attribute_id__in=attribute_ids,
                        set_prefix='',
                        set_index=0,
                        collection_index=0,
                    ),
                    to_attr='fields',
                ),
            )

        # annotate the queryset with the subqueries
        queryset = queryset.annotate(
            current_role=current_role_subquery,
            # it is important that each highest_role field has its own subquery since you cannot use
            # something like OuterRef('highest_role_membership_id') in a different subquery
            highest_role=Subquery(highest_role_membership_subquery.values('role')[:1]),
            highest_role_project_id=Subquery(highest_role_membership_subquery.values('project_id')[:1]),
            highest_role_project_title=Subquery(highest_role_membership_subquery.values('project__title')[:1]),
            highest_role_membership_id=Subquery(highest_role_membership_subquery.values('id')[:1]),
            # the 'updated' field from a Project always returns a valid DateTime value
            # when Greatest returns null, then Coalesce will return the value for 'updated' as a fall-back
            # when Greatest returns a value, then Coalesce will return this value
            last_changed=Coalesce(Greatest(last_changed_subquery, 'updated'), 'updated'),
        )

        # order queryset by last_changed by default
        queryset = queryset.order_by('-last_changed')

        # cache queryset and return
        self._cached_queryset = queryset
        return self._cached_queryset

    def get_serializer_class(self):
        if self.action in ['list', 'user']:
            return ProjectListSerializer
        elif self.action == 'index':
            return ProjectIndexSerializer
        else:
            return ProjectSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['project_fields'] = self.project_fields
        return context

    @action(detail=False, filter_backends=(ProjectSearchFilterBackend,), pagination_class=None)
    def index(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        around = request.query_params.get('around')

        if around and not request.query_params.get('search'):
            project_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1).run_validation(around)
            projects = queryset.around(project_id)
        else:
            projects = queryset[: settings.PROJECT_TABLE_PAGE_SIZE]

        return Response(self.get_serializer(projects, many=True).data)

    @action(detail=False, methods=['GET'], permission_classes=(HasModelPermission | HasProjectsPermission,))
    def user(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)

    @action(detail=True, methods=['POST'], permission_classes=(HasModelPermission | HasProjectPermission,))
    def copy(self, request, pk=None):
        instance = self.get_object()
        serializer = ProjectCopySerializer(instance, data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)

        # update instance
        for key, value in serializer.validated_data.items():
            if key in ['title', 'description', 'catalog', 'parent']:
                setattr(instance, key, value)

        site = get_current_site(self.request)
        owners = [self.request.user]
        project_copy = copy_project(instance, site, owners)

        # store the values for the project fields in the copy
        save_project_fields(self.project_fields, project_copy, serializer.validated_data.get('fields', {}))

        # re-fetch the project to get all the fields from the subqueries
        project_copy = self.get_queryset().get(pk=project_copy.pk)

        serializer = self.get_serializer(project_copy)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    @action(detail=True, permission_classes=(HasModelPermission | HasProjectPermission,))
    def overview(self, request, pk=None):
        project = self.get_object()
        serializer = ProjectOverviewSerializer(project, context={'request': request})
        return Response(serializer.data)

    @action(
        detail=True,
        url_path=r'navigation(?:/(?P<section_id>\d+))?',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def navigation(self, request, pk=None, section_id=None):
        project = self.get_object()
        project.prefetch_catalog()

        # compute navigation from the answer tree
        navigation = compute_navigation(project)

        return Response(navigation)

    @action(detail=True, permission_classes=(HasModelPermission | HasProjectPermission,))
    def resolve(self, request, pk=None):
        snapshot_id = request.GET.get('snapshot')
        set_prefix = request.GET.get('set_prefix')
        set_index = request.GET.get('set_index')

        values = self.get_object().values.filter(snapshot_id=snapshot_id).order_by()
        attribute_values_map = None
        # reuse condition results across selectors within this request
        resolved_conditions = {}

        for element_key, element_model in (
            ('page', Page),
            ('questionset', QuestionSet),
            ('question', Question),
            ('optionset', OptionSet),
            ('condition', Condition),
        ):
            element_id = request.GET.get(element_key)
            if not element_id:
                continue

            try:
                element = element_model.objects.get(id=element_id)
            except element_model.DoesNotExist:
                continue

            conditions = [element] if element_model is Condition else element.conditions.all()
            if not conditions:
                return Response({'result': True})

            if attribute_values_map is None:
                attribute_values_map, _, _ = compute_value_maps(values)

            if check_conditions(conditions, attribute_values_map, set_prefix, set_index, resolved_conditions):
                return Response({'result': True})

        return Response({'result': False})

    @resolve.mapping.post
    def resolve_post(self, request, pk=None):
        project = self.get_object()

        serializer = ProjectResolveSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        validated_data = serializer.validated_data

        # gather element_ids
        element_ids = defaultdict(set)
        for params in validated_data:
            element_ids[params['element_type']].add(params['element_id'])

        elements = defaultdict(dict)

        # gather conditions and keep empty sets for existing elements without conditions
        for element_type, element_model in (
            ('pages', Page),
            ('questionsets', QuestionSet),
            ('questions', Question),
            ('optionsets', OptionSet),
        ):
            if element_type in element_ids:
                queryset = element_model.objects.filter(id__in=element_ids[element_type]).order_by()
                for element_id, condition_id in queryset.values_list('id', 'conditions'):
                    element_condition_ids = elements[element_type].setdefault(element_id, set())
                    if condition_id:
                        element_condition_ids.add(condition_id)

        # gather referenced and directly requested condition ids
        condition_ids = set(element_ids.get('conditions', ()))
        for element_dict in elements.values():
            for element_condition_ids in element_dict.values():
                condition_ids.update(element_condition_ids)

        condition_map = Condition.objects.in_bulk(condition_ids)
        elements['conditions'] = {
            condition_id: {condition_id}
            for condition_id in element_ids.get('conditions', ())
            if condition_id in condition_map
        }

        source_ids = {condition.source_id for condition in condition_map.values() if condition.source_id}
        if source_ids:
            source_values = project.values.filter(snapshot=None, attribute_id__in=source_ids).order_by()
            attribute_values_map, _, _ = compute_value_maps(source_values)
        else:
            attribute_values_map = {}

        # resolve conditions
        resolved_conditions = {}
        for params in validated_data:
            set_prefix = params['set_prefix']
            set_index = params['set_index']
            element_type = params['element_type']
            element_id = params['element_id']

            element_condition_ids = elements.get(element_type, {}).get(element_id)
            if element_condition_ids is None:
                params['result'] = False
                continue

            element_conditions = [condition_map[condition_id] for condition_id in element_condition_ids]
            params['result'] = check_conditions(
                element_conditions,
                attribute_values_map,
                set_prefix,
                set_index,
                resolved_conditions,
            )

        return Response(validated_data)

    @action(detail=True, permission_classes=(HasModelPermission | HasProjectPermission,))
    def options(self, request, pk=None):
        project = self.get_object()
        if project.catalog_id is None:
            raise CatalogMissingConflict()

        try:
            try:
                optionset_id = request.GET.get('optionset')
                optionset = OptionSet.objects.get(pk=optionset_id)
            except (ValueError, OptionSet.DoesNotExist) as e:
                raise NotFound() from e

            # check if the optionset belongs to this catalog and if it has a provider
            project.prefetch_catalog()
            provider = optionset.get_provider(request)
            if (
                Question.objects.filter_by_catalog(project.catalog).filter(optionsets=optionset)
                and provider is not None
            ):
                options = []
                for option in provider.get_options(
                    project, search=request.GET.get('search'), user=request.user, site=request.site
                ):
                    if 'id' not in option:
                        raise RuntimeError(f"'id' is missing in options of '{provider.label}'")
                    elif 'text' not in option:
                        raise RuntimeError(f"'text' is missing in options of '{provider.label}'")
                    if 'text_and_help' not in option:
                        if 'help' in option:
                            option['text_and_help'] = '{text} [{help}]'.format(**option)
                        else:
                            option['text_and_help'] = '{text}'.format(**option)
                    options.append(option)

                return Response(options)

        except OptionSet.DoesNotExist:
            pass

        # if it didn't work return 404
        raise NotFound()

    @action(
        detail=True,
        methods=['get', 'post'],
        permission_classes=(HasProjectProgressModelPermission | HasProjectProgressObjectPermission,),
    )
    def progress(self, request, pk=None):
        project = self.get_object()
        if project.catalog_id is None:
            return Response({})

        if request.method == 'POST' or project.progress_count is None or project.progress_total is None:
            project.prefetch_catalog()

            progress_count, progress_total = compute_progress(project)
            if progress_count != project.progress_count or progress_total != project.progress_total:
                project.progress_count = progress_count
                project.progress_total = progress_total
                project.save(update_fields=('progress_count', 'progress_total', 'updated'))

        try:
            ratio = project.progress_count / project.progress_total
        except ZeroDivisionError:
            ratio = 0

        return Response(
            {
                'count': project.progress_count,
                'total': project.progress_total,
                'ratio': ratio,
            }
        )

    @action(
        detail=True,
        methods=['get', 'post', 'delete'],
        permission_classes=(HasProjectVisibilityModelPermission | HasProjectVisibilityObjectPermission,),
    )
    def visibility(self, request, pk=None):
        project = self.get_object()

        try:
            instance = project.visibility
        except Visibility.DoesNotExist:
            instance = None

        if request.method == 'POST':
            data = {'project': project.id}

            if settings.MULTISITE:
                if request.user.has_perm('projects.change_visibility'):
                    data['sites'] = request.data.getlist('sites', [])
                else:
                    site_ids = instance.sites.values_list('id', flat=True) if instance is not None else []
                    data['sites'] = list(
                        {
                            *site_ids,
                            get_current_site(self.request).id,
                        }
                    )

            if settings.GROUPS:
                data['groups'] = request.data.getlist('groups', [])

            serializer = ProjectVisibilitySerializer(instance, data=data)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)

        elif request.method == 'DELETE':
            if instance is not None:
                if settings.MULTISITE and not request.user.has_perm('projects.delete_visibility'):
                    instance.remove_site(get_current_site(self.request))
                else:
                    instance.delete()

                return Response(status=status.HTTP_204_NO_CONTENT)
        else:
            if instance is not None:
                serializer = ProjectVisibilitySerializer(instance)
                return Response(serializer.data)

        # if nothing worked, raise 404
        raise Http404

    @action(
        detail=True,
        methods=['get', 'post'],
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def contact(self, request, pk):
        if settings.PROJECT_CONTACT:
            project = self.get_object()
            if request.method == 'POST':
                subject = request.data.get('subject')
                message = request.data.get('message')

                if subject and message:
                    try:
                        send_contact_message(request, subject, message)
                    except SendMailException as e:
                        raise ValidationError(
                            {
                                'non_field_errors': [
                                    _('Could not send email: %(reason)s') % {'reason': str(e)},
                                ]
                            }
                        ) from e
                    return Response(status=status.HTTP_204_NO_CONTENT)
                else:
                    raise ValidationError(
                        {
                            'subject': [_('This field may not be blank.')] if not subject else [],
                            'message': [_('This field may not be blank.')] if not message else [],
                        }
                    )
            else:
                project.prefetch_catalog()
                return Response(get_contact_message(request, project))
        else:
            raise Http404

    @action(detail=True, methods=['get'], permission_classes=(HasModelPermission | HasProjectPermission,))
    def hierarchy(self, request, pk):
        project = self.get_object()

        if settings.PROJECT_HIERARCHY_FULL:
            queryset = Project.objects.filter(tree_id=project.tree_id)
        else:
            queryset = project.get_family()

        # prefetch the memberships (and select the visibility) for all projects in the hierarchy
        queryset = queryset.select_related('visibility').prefetch_related(
            Prefetch(
                'memberships',
                queryset=Membership.objects.select_related('user'),
                to_attr='prefetched_memberships',
            ),
        )

        cached_trees = queryset.get_cached_trees()
        serializer_context = self.get_serializer_context()
        serializer_context['project'] = project
        serializer = ProjectHierarchySerializer(cached_trees[0], context=serializer_context)
        return Response(serializer.data)

    @action(
        detail=True,
        url_path=r'answers-tree',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def answers_tree(self, request, pk, snapshot_id=None):
        project = self.get_object()
        project.prefetch_catalog()

        try:
            snapshot = project.snapshots.get(pk=snapshot_id) if snapshot_id else None
        except Snapshot.DoesNotExist as e:
            raise Http404 from e

        return Response(project.get_answer_tree(snapshot=snapshot, verbose=request.GET.getlist('verbose')))

    @action(
        detail=True,
        url_path=r'snapshots/(?P<snapshot_id>\d+)/answers-tree',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def answers_tree_snapshot(self, request, pk, snapshot_id):
        # extra method since DRF does not officially support optional named parameters inside url_path
        return self.answers_tree(request, pk, snapshot_id)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'answers',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def answers(self, request, pk, snapshot_id=None):
        project = self.get_object()
        project.prefetch_catalog()

        try:
            snapshot = project.snapshots.get(pk=snapshot_id) if snapshot_id else None
        except Snapshot.DoesNotExist as e:
            raise Http404 from e

        include_help = is_truthy(request.GET.get('include_help'))

        nodes = compute_answers_document_nodes(project, snapshot, True, include_help)

        serializer = ProjectAnswersSerializer(
            {
                'html': render_to_string(
                    'projects/project_answers.html',
                    {
                        'project': project,
                        'snapshot': snapshot,
                        'answer_tree_nodes': nodes,
                        'include_help': include_help,
                        'include_answers': True,
                    },
                ),
                'attachments': project.values.filter(snapshot=snapshot)
                .filter(value_type=VALUE_TYPE_FILE)
                .order_by('file'),
            }
        )
        return Response(serializer.data)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'snapshots/(?P<snapshot_id>\d+)/answers',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def answers_snapshot(self, request, pk, snapshot_id):
        # extra method since DRF does not officially support optional named parameters inside url_path
        return self.answers(request, pk, snapshot_id)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'answers/export/(?P<export_format>[a-z]+)',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def answers_export(self, request, pk, export_format, snapshot_id=None):
        project = self.get_object()
        project.prefetch_catalog()

        try:
            snapshot = project.snapshots.get(pk=snapshot_id) if snapshot_id else None
        except Snapshot.DoesNotExist as e:
            raise Http404 from e

        include_help = is_truthy(request.GET.get('include_help'))

        nodes = compute_answers_document_nodes(project, snapshot, True, include_help)

        return render_to_format(
            self.request,
            export_format,
            project.title,
            'projects/project_answers_export.html',
            {
                'project': project,
                'snapshot': snapshot,
                'answer_tree_nodes': nodes,
                'include_help': include_help,
                'include_answers': True,
                'format': export_format,
                'resource_path': get_value_path(project, snapshot),
            },
        )

    @action(
        detail=True,
        methods=['get'],
        url_path=r'snapshots/(?P<snapshot_id>\d+)/answers/export/(?P<export_format>[a-z]+)',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def answers_export_snapshot(self, request, pk, export_format, snapshot_id):
        # extra method since DRF does not officially support optional named parameters inside url_path
        return self.answers_export(request, pk, export_format, snapshot_id)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'questions',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def questions(self, request, pk):
        project = self.get_object()
        project.prefetch_catalog()

        include_help = is_truthy(request.GET.get('include_help'))

        nodes = compute_answers_document_nodes(project, None, False, include_help)

        serializer = ProjectQuestionsSerializer(
            {
                'html': render_to_string(
                    'projects/project_answers.html',
                    {
                        'project': project,
                        'snapshot': None,
                        'answer_tree_nodes': nodes,
                        'include_help': include_help,
                        'include_answers': False,
                    },
                ),
            }
        )
        return Response(serializer.data)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'questions/export/(?P<export_format>[a-z]+)',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def questions_export(self, request, pk, export_format):
        project = self.get_object()
        project.prefetch_catalog()

        include_help = is_truthy(request.GET.get('include_help'))

        nodes = compute_answers_document_nodes(project, None, False, include_help)

        return render_to_format(
            self.request,
            export_format,
            project.title,
            'projects/project_answers_export.html',
            {
                'project': project,
                'snapshot': None,
                'answer_tree_nodes': nodes,
                'include_help': include_help,
                'include_answers': False,
            },
        )

    @action(
        detail=True,
        methods=['get'],
        permission_classes=(HasModelPermission | HasProjectPermission,),
        url_path=r'views',
    )
    def views(self, request, pk):
        project = self.get_object()
        serializer = ProjectViewsSerializer(project.views, many=True)
        return Response(serializer.data)

    @action(
        detail=True,
        methods=['get'],
        permission_classes=(HasModelPermission | HasProjectPermission,),
        url_path=r'views/(?P<view_id>\d+)',
    )
    def view(self, request, pk, view_id, snapshot_id=None):
        project = self.get_object()
        project.prefetch_catalog()

        try:
            view = project.views.get(pk=view_id)
        except View.DoesNotExist as e:
            raise Http404 from e

        try:
            snapshot = project.snapshots.get(pk=snapshot_id) if snapshot_id else None
        except Snapshot.DoesNotExist as e:
            raise Http404 from e

        serializer = ProjectViewSerializer(
            view,
            context={
                'html': view.render(project, snapshot),
                'attachments': project.values.filter(snapshot=snapshot)
                .filter(value_type=VALUE_TYPE_FILE)
                .order_by('file'),
            },
        )
        return Response(serializer.data)

    @action(
        detail=True,
        methods=['get'],
        permission_classes=(HasModelPermission | HasProjectPermission,),
        url_path=r'snapshots/(?P<snapshot_id>\d+)/views/(?P<view_id>\d+)',
    )
    def view_snapshot(self, request, pk, view_id, snapshot_id):
        # extra method since DRF does not officially support optional named parameters inside url_path
        return self.view(request, pk, view_id, snapshot_id)

    @action(
        detail=True,
        methods=['get'],
        permission_classes=(HasModelPermission | HasProjectPermission,),
        url_path=r'views/(?P<view_id>\d+)/export/(?P<export_format>[a-z]+)',
    )
    def view_export(self, request, pk, view_id, export_format, snapshot_id=None):
        project = self.get_object()
        project.prefetch_catalog()

        try:
            view = project.views.get(pk=view_id)
        except View.DoesNotExist as e:
            raise Http404 from e

        try:
            snapshot = project.snapshots.get(pk=snapshot_id) if snapshot_id else None
        except Snapshot.DoesNotExist as e:
            raise Http404 from e

        return render_to_format(
            self.request,
            export_format,
            project.title,
            'projects/project_view_export.html',
            {
                'project': project,
                'snapshot': snapshot,
                'html': view.render(project, snapshot, export_format=export_format),
                'resource_path': get_value_path(project, snapshot),
            },
        )

    @action(
        detail=True,
        methods=['get'],
        permission_classes=(HasModelPermission | HasProjectPermission,),
        url_path=r'snapshots/(?P<snapshot_id>\d+)/views/(?P<view_id>\d+)/export/(?P<export_format>[a-z]+)',
    )
    def view_export_snapshot(self, request, pk, view_id, export_format, snapshot_id):
        # extra method since DRF does not officially support optional named parameters inside url_path
        return self.view_export(request, pk, view_id, export_format, snapshot_id)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'files',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def files(self, request, pk, snapshot_id=None):
        project = self.get_object()
        try:
            snapshot = project.snapshots.get(pk=snapshot_id) if snapshot_id else None
        except Snapshot.DoesNotExist as e:
            raise Http404 from e

        files = project.values.filter(snapshot=snapshot).filter(value_type=VALUE_TYPE_FILE).order_by('file')
        serializer = ProjectFileSerializer(files, many=True, context=self.get_serializer_context())
        return Response(serializer.data)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'snapshots/(?P<snapshot_id>\d+)/files',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def files_snapshot(self, request, pk, snapshot_id):
        # extra method since DRF does not officially support optional named parameters inside url_path
        return self.files(request, pk, snapshot_id)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'exports',
        url_name='exports',
        permission_classes=(HasModelPermission | HasProjectPermission,),
    )
    def exports(self, request, pk):
        return Response(get_exports(request, self.get_object()))

    @action(
        detail=True,
        methods=['get', 'post'],
        url_path=r'exports/(?P<key>[^/]+)',
        permission_classes=(HasProjectExportModelPermission | HasProjectExportObjectPermission,),
    )
    def export(self, request, pk, key, snapshot_id=None):
        project = self.get_object()

        try:
            snapshot = project.snapshots.get(pk=snapshot_id) if snapshot_id else None
        except Snapshot.DoesNotExist as e:
            raise Http404 from e

        return handle_export(request, key, project, snapshot)

    @action(
        detail=True,
        methods=['get', 'post'],
        url_path=r'snapshots/(?P<snapshot_id>\d+)/exports/(?P<key>[^/]+)',
        permission_classes=(HasProjectExportModelPermission | HasProjectSnapshotExportObjectPermission,),
    )
    def export_snapshot(self, request, pk, key, snapshot_id):
        # extra method since DRF does not officially support optional named parameters inside url_path
        return self.export(request, pk, key, snapshot_id)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'exports/(?P<key>[^/]+)/download',
        permission_classes=(HasProjectExportModelPermission | HasProjectExportObjectPermission,),
    )
    def export_download(self, request, pk, key, snapshot_id=None):
        project = self.get_object()

        try:
            snapshot = project.snapshots.get(pk=snapshot_id) if snapshot_id else None
        except Snapshot.DoesNotExist as e:
            raise Http404 from e

        return handle_download(request, key, project, snapshot)

    @action(
        detail=True,
        methods=['get'],
        url_path=r'snapshots/(?P<snapshot_id>\d+)/exports/(?P<key>[^/]+)/download',
        permission_classes=(HasProjectExportModelPermission | HasProjectSnapshotExportObjectPermission,),
    )
    def export_snapshot_download(self, request, pk, key, snapshot_id):
        # extra method since DRF does not officially support optional named parameters inside url_path
        return self.export_download(request, pk, key, snapshot_id)

    @action(
        detail=False,
        methods=['get', 'post'],
        url_path=r'imports/(?P<key>[^/]+)',
        url_name='create-import',
        permission_classes=(HasProjectCreatePermission,),
    )
    def create_import(self, request, key):
        return handle_import(request, key)

    @action(
        detail=False,
        methods=['get'],
        url_path=r'imports',
        url_name='create-imports',
        permission_classes=(HasProjectCreateImportsModelPermission,),
    )
    def create_imports(self, request):
        return Response(get_imports(request))

    @create_imports.mapping.post
    def create_upload(self, request):
        return handle_upload(request)

    @action(
        detail=True,
        methods=['get', 'post'],
        url_path=r'imports/(?P<key>[^/]+)',
        url_name='update-import',
        permission_classes=(HasProjectImportModelPermission | HasProjectImportObjectPermission,),
    )
    def update_import(self, request, pk, key):
        return handle_import(request, key, self.get_object())

    @action(
        detail=True,
        methods=['get'],
        url_path=r'imports',
        url_name='update-imports',
        permission_classes=(HasProjectImportsModelPermission | HasProjectImportsObjectPermission,),
    )
    def update_imports(self, request, pk):
        return Response(get_imports(request, self.get_object()))

    @update_imports.mapping.post
    def update_upload(self, request, pk):
        return handle_upload(request, self.get_object())

    @action(detail=False, permission_classes=(IsAuthenticated,))
    def providers(self, request):
        return Response(
            {
                key: {
                    'label': plugin.label,
                    'add_label': plugin.add_label,
                    'description': plugin.description,
                    # The creation of the title is a bit buried here. Lets keep it for now.
                    # We should keep this in mind when we merge this with the new way plugins are organized.
                    'fields': [
                        {
                            **field,
                            'title': field.get('title', field['key'].title().replace('_', ' ')),
                            'required': field.get('required', True),
                            'secret': field.get('secret', False),
                        }
                        for field in plugin.fields
                    ],
                }
                for key, plugin in get_plugins('PROJECT_ISSUE_PROVIDERS').items()
            }
        )

    @action(detail=False, permission_classes=(IsAuthenticated,))
    def fields(self, request):
        return Response(
            [
                {
                    'key': field,
                    'question': QuestionSerializer(question, context={'request': request}).data,
                }
                for field, question in self.project_fields.items()
            ]
        )

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)

        # in order to return all the fields from the subqueries, we need to re-fetch the project
        # from the database again, and inject it into the the response
        project = self.get_queryset().get(pk=response.data['id'])
        response.data = self.get_serializer(project).data
        return response

    def update(self, request, *args, **kwargs):
        response = super().update(request, *args, **kwargs)

        # in order to return all the fields from the subqueries, we need to re-fetch the project
        # from the database again, and inject it into the the response
        project = self.get_queryset().filter(pk=response.data['id']).first()
        if project is None:
            # the project was updated, but the user had only access through the previous parent
            return Response(status=status.HTTP_204_NO_CONTENT)

        response.data = self.get_serializer(project).data
        return response

    def perform_create(self, serializer):
        project = serializer.save(site=get_current_site(self.request))

        # add current user as owner
        membership = Membership(project=project, user=self.request.user, role='owner')
        membership.save()

        # create the issues for the tasks of the new project
        project.sync_issues()


class ProjectNestedViewSetMixin(NestedViewSetMixin):
    def initial(self, request, *args, **kwargs):
        self.project = self.get_project_from_parent_viewset()
        super().initial(request, *args, **kwargs)

    def get_project_from_parent_viewset(self):
        try:
            return Project.objects.filter_user(self.request.user).get(pk=self.get_parents_query_dict().get('project'))
        except Project.DoesNotExist as e:
            raise Http404 from e

    def perform_create(self, serializer):
        # this call provides the nested serializers with the project
        serializer.save(project=self.project)


class ProjectUserViewSetMixin:
    def create(self, request, *args, **kwargs):
        # use serializer_class_create to create the user
        serializer_create = self.serializer_class_create(
            data=request.data,
            context=self.get_serializer_context(),
        )
        serializer_create.is_valid(raise_exception=True)
        self.perform_create(serializer_create)

        # but serializer_class to return it
        serializer = self.serializer_class(serializer_create.instance, context=self.get_serializer_context())
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()

        # use serializer_class_update to create the user
        serializer_update = self.serializer_class_update(
            instance,
            data=request.data,
            partial=partial,
            context=self.get_serializer_context(),
        )
        serializer_update.is_valid(raise_exception=True)
        self.perform_update(serializer_update)

        # but serializer_class to return it
        serializer = self.serializer_class(serializer_update.instance, context=self.get_serializer_context())
        return Response(serializer.data)


class ProjectMembershipViewSet(ProjectNestedViewSetMixin, ProjectUserViewSetMixin, ModelViewSet):
    permission_classes = (HasModelPermission | HasProjectPermission,)

    serializer_class = ProjectMembershipSerializer
    serializer_class_create = ProjectMembershipCreateSerializer
    serializer_class_update = ProjectMembershipUpdateSerializer

    filter_backends = (DjangoFilterBackend,)
    filterset_fields = (
        'user',
        'user__username',
        'role',
    )

    def get_queryset(self):
        queryset = Membership.objects.filter(project=self.project).select_related('user')
        if settings.SOCIALACCOUNT:
            queryset = queryset.prefetch_related('user__socialaccount_set')
        return queryset

    @action(detail=False, methods=['get'], permission_classes=(HasModelPermission | HasProjectPermission,))
    def hierarchy(self, request, parent_lookup_project=None):
        # get the ancestors of this project
        ancestors = self.project.get_ancestors()

        # add a subquery to find the highest occurrence of a user in the project hierarchy
        highest_project = Membership.objects.filter(
            project__in=ancestors,
            user_id=OuterRef('user_id'),
        ).order_by('-project__level')

        # query memberships for all ancestors, but only the highest level
        memberships = (
            Membership.objects.filter(project__in=ancestors)
            .annotate(highest=Subquery(highest_project.values('project__level')[:1]))
            .filter(highest=F('project__level'))
            .select_related('project', 'user')
        )

        if settings.SOCIALACCOUNT:
            # prefetch the users social account, if that relation exists
            memberships = memberships.prefetch_related('user__socialaccount_set')

        serializer = ProjectMembershipHierarchySerializer(
            memberships,
            many=True,
            context={
                'request': request,
                'view': self,
            },
        )
        return Response(serializer.data)

    @action(detail=False, methods=['delete'], permission_classes=(HasProjectLeavePermission,))
    def leave(self, request, parent_lookup_project=None):
        membership = Membership.objects.filter(project=self.project).get(user=request.user)
        membership.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectIntegrationViewSet(ProjectNestedViewSetMixin, ModelViewSet):
    permission_classes = (HasModelPermission | HasProjectPermission,)
    serializer_class = ProjectIntegrationSerializer

    filter_backends = (DjangoFilterBackend,)
    filterset_fields = ('provider_key',)

    def get_queryset(self):
        queryset = Integration.objects.filter(project=self.project)
        if self.action == 'list':
            queryset = queryset.prefetch_related('options')
        return queryset


class ProjectInviteViewSet(ProjectNestedViewSetMixin, ProjectUserViewSetMixin, ModelViewSet):
    permission_classes = (HasModelPermission | HasProjectPermission,)

    serializer_class = ProjectInviteSerializer
    serializer_class_create = ProjectInviteCreateSerializer
    serializer_class_update = ProjectInviteUpdateSerializer

    filter_backends = (DjangoFilterBackend,)
    filterset_fields = (
        'user',
        'user__username',
        'email',
        'role',
    )

    def get_queryset(self):
        return Invite.objects.filter(project=self.project)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['project'] = self.project
        return context

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                super().perform_create(serializer)
                if settings.PROJECT_SEND_INVITE:
                    send_invite_email(self.request, serializer.instance)
        except SendMailException as e:
            raise ValidationError(
                {
                    'non_field_errors': [
                        _('Could not send email: %(reason)s') % {'reason': str(e)},
                    ]
                }
            ) from e


class ProjectIssueViewSet(
    ProjectNestedViewSetMixin, ListModelMixin, RetrieveModelMixin, UpdateModelMixin, GenericViewSet
):
    permission_classes = (HasModelPermission | HasProjectPermission,)
    serializer_class = ProjectIssueSerializer

    filter_backends = (DjangoFilterBackend, IssueActiveFilterBackend)
    filterset_fields = (
        'task',
        'task__uri',
        'task__task_type',
        'status',
    )

    def get_permissions(self):
        if self.action == 'create':
            return [(HasProjectIssueSyncModelPermission | HasProjectIssueSyncObjectPermission)()]
        return super().get_permissions()

    def get_queryset(self):
        return (
            self.project.issues.select_related('task')
            .prefetch_related('resources', condition_prefetch('task__conditions'))
            .annotate_active()
        )

    def list(self, request, *args, **kwargs):
        issues = list(self.filter_queryset(self.get_queryset()))
        annotate_issues(issues)

        serializer = self.get_serializer(issues, many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        self.project.sync_issues()
        return self.list(request, *args, **kwargs)

    @action(
        detail=True,
        methods=['GET'],
        url_path='send-content',
        permission_classes=(HasProjectIssueSendModelPermission | HasProjectIssueSendObjectPermission,),
    )
    def send_content(self, request, parent_lookup_project, pk=None):
        if not settings.PROJECT_SEND_ISSUE:
            raise Http404

        return Response(get_issue_send_content(request._request, self.get_object()))

    @action(
        detail=True,
        methods=['POST'],
        url_path='send-email',
        permission_classes=(HasProjectIssueSendModelPermission | HasProjectIssueSendObjectPermission,),
    )
    def send_email(self, request, parent_lookup_project, pk=None):
        if not settings.PROJECT_SEND_ISSUE:
            raise Http404

        issue = self.get_object()
        project = issue.project
        data = request.data.copy()
        if data.get('attachments_snapshot') == 'current':
            data['attachments_snapshot'] = None

        serializer = ProjectIssueSendEmailSerializer(
            data=data,
            context={
                **self.get_serializer_context(),
                'project': project,
            },
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            attachments = render_attachments(request, project, data)
        except TemplateSyntaxError as e:
            raise serializers.ValidationError(
                {
                    'non_field_errors': [_('Could not render attachment: %(reason)s') % {'reason': str(e)}],
                }
            ) from e

        recipients = data['recipients'] + data['recipients_input']
        sender = [request.user.email] if request.user.email else []

        try:
            send_mail(
                data['subject'],
                data['message'],
                to=recipients,
                cc=sender,
                reply_to=sender,
                attachments=attachments,
            )
        except SendMailException as e:
            raise serializers.ValidationError(
                {
                    'non_field_errors': [_('Could not send email: %(reason)s') % {'reason': str(e)}],
                }
            ) from e

        issue.status = Issue.ISSUE_STATUS_IN_PROGRESS
        issue.save(update_fields=('status',))

        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=True,
        methods=['POST'],
        url_path='send-integration',
        permission_classes=(HasProjectIssueSendModelPermission | HasProjectIssueSendObjectPermission,),
    )
    def send_integration(self, request, parent_lookup_project, pk=None):
        if not settings.PROJECT_SEND_ISSUE:
            raise Http404

        issue = self.get_object()
        project = issue.project
        data = request.data.copy()
        if data.get('attachments_snapshot') == 'current':
            data['attachments_snapshot'] = None

        serializer = ProjectIssueSendIntegrationSerializer(
            data=data,
            context={
                **self.get_serializer_context(),
                'project': project,
            },
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            attachments = render_attachments(request, project, data)
        except TemplateSyntaxError as e:
            raise serializers.ValidationError(
                {
                    'non_field_errors': [_('Could not render attachment: %(reason)s') % {'reason': str(e)}],
                }
            ) from e

        integration = data['integration']

        provider = integration.get_provider(request._request)
        response = provider.send_issue(issue, data['subject'], data['message'], attachments)

        if isinstance(response, HttpResponseRedirect):
            return Response({'redirect_url': response.url})

        raise serializers.ValidationError(
            {
                'integration': [_('The integration could not send this task.')],
            }
        )


class ProjectSnapshotViewSet(ProjectNestedViewSetMixin, ModelViewSet):
    permission_classes = (HasModelPermission | HasProjectPermission,)
    serializer_class = ProjectSnapshotSerializer

    def get_queryset(self):
        return self.project.snapshots.all()

    @action(detail=True, methods=['POST'], permission_classes=(HasModelPermission | HasProjectPermission,))
    def rollback(self, request, parent_lookup_project, pk=None):
        snapshot = self.get_object()
        snapshot.rollback()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectValueViewSet(ProjectNestedViewSetMixin, ModelViewSet):
    permission_classes = (HasModelPermission | HasProjectPermission,)
    serializer_class = ProjectValueSerializer

    filter_backends = (AttributeFilterBackend, DjangoFilterBackend)
    filterset_fields = (
        # attribute is part of AttributeFilterBackend
        'attribute__uri',
        'option',
        'option__uri',
    )

    def perform_create(self, serializer):
        super().perform_create(serializer)
        value_created.send(sender=Value, instance=serializer.instance)

    def perform_update(self, serializer):
        super().perform_update(serializer)
        value_updated.send(sender=Value, instance=serializer.instance)

    def perform_destroy(self, instance):
        super().perform_destroy(instance)
        value_deleted.send(sender=Value, instance=instance)

    def get_queryset(self):
        return self.project.values.filter(snapshot=None).select_related('attribute', 'option')

    @action(
        detail=False, methods=['POST'], url_path='set', permission_classes=(HasModelPermission | HasProjectPermission,)
    )
    def copy_set(self, request, parent_lookup_project, pk=None):
        catalog = self.project.catalog
        if catalog is None:
            raise CatalogMissingConflict()

        # copy all values for questions in questionset collections with the attribute
        # for this value and the same set_prefix and set_index

        # obtain the id of the set value for the set we want to copy
        copy_value_id = request.data.get('copy_set_value')
        if not copy_value_id:
            raise ValidationError({'copy_set_value': [_('This field is required.')]})

        # look for the source value using the user's permissions
        copy_value = get_object_or_404(Value.objects.filter_user(request.user), id=copy_value_id)
        source_catalog = copy_value.project.catalog
        if source_catalog is None:
            raise CatalogMissingConflict(_('The original project has no catalogue.'))

        # when the user can see this value, collect all values for this set and its descendants
        copy_values = Value.objects.filter_user(request.user).filter_set(copy_value, source_catalog)

        # init list of values to return
        response_values = []

        set_value_id = request.data.get('id')
        if set_value_id:
            # if an id is given in the post request, this is an import

            # look for the set value for the set we want to import into
            # this is done with get_queryset since we already checked that the user
            # has write permissions on this project
            set_value = get_object_or_404(self.get_queryset(), id=set_value_id)

            # collect all non-empty values for this set and all descendants and convert
            # them to a list to compare them later to the new values
            set_values = self.get_queryset().filter_set(set_value, catalog)
            set_values_list = set_values.exclude_empty().values_list('attribute', 'set_prefix', 'set_index')
            set_empty_values_list = set_values.filter_empty().values_list(
                'attribute',
                'set_prefix',
                'set_index',
                'collection_index',
            )
        else:
            # otherwise, we want to create a new set and need to create a new set value,
            # for this, we de-serialize the posted new set value and save it
            set_value_serializer = self.get_serializer(data=request.data)
            set_value_serializer.is_valid(raise_exception=True)
            set_value = set_value_serializer.save(project=self.project, snapshot=None)

            set_values = Value.objects.none()
            set_values_list = set_empty_values_list = []

            # add the new set value to response_values
            response_values.append(ValueSerializer(instance=set_value).data)

        # create new values for the new set
        new_values = []
        updated_values = []
        for value in copy_values:
            value.id = None
            value.project = set_value.project
            value.snapshot = None
            if value.set_prefix == set_value.set_prefix:
                value.set_index = set_value.set_index
            else:
                value.set_prefix = compute_set_prefix_from_set_value(set_value, value)

            # skip this value if value.option does not match the optionsets of its question
            if not check_options(catalog, value):
                continue

            # check if the value already exists, we do not consider collection_index
            # since we do not want to import e.g. into partially filled checkboxes
            if (value.attribute_id, value.set_prefix, value.set_index) in set_values_list:
                # do not overwrite existing values
                pass
            elif (
                value.attribute_id,
                value.set_prefix,
                value.set_index,
                value.collection_index,
            ) in set_empty_values_list:
                # update empty values
                updated_value = set_values.get(
                    attribute_id=value.attribute_id,
                    set_prefix=value.set_prefix,
                    set_index=value.set_index,
                    collection_index=value.collection_index,
                )
                updated_value.text = value.text
                updated_value.option = value.option
                updated_value.external_id = value.external_id
                updated_value.save()

                updated_values.append(updated_value)
            else:
                new_values.append(value)

        # bulk create the new values
        created_values = Value.objects.bulk_create(new_values)
        response_values += [ValueSerializer(instance=value).data for value in created_values]
        response_values += [ValueSerializer(instance=value).data for value in updated_values]

        # return all new values
        return Response(response_values, status=status.HTTP_201_CREATED)

    @action(
        detail=True, methods=['DELETE'], url_path='set', permission_classes=(HasModelPermission | HasProjectPermission,)
    )
    def delete_set(self, request, parent_lookup_project, pk=None):
        set_value = self.get_object()

        catalog = self.project.catalog
        if catalog is None:
            raise CatalogMissingConflict()

        # delete all values for questions in questionset collections with the attribute
        # for this value and the same set_prefix and set_index
        set_value.delete()

        # collect all values for this set and all descendants and delete them
        values = self.get_queryset().filter_set(set_value, catalog)
        values.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['GET', 'POST'], permission_classes=(HasModelPermission | HasProjectPermission,))
    def file(self, request, parent_lookup_project, pk=None):
        value = self.get_object()

        if request.method == 'POST':
            value.file = request.FILES.get('file')

            # check if the project is reached
            file_quota = human2bytes(settings.PROJECT_FILE_QUOTA)
            if value.file and get_file_size(value.file, default=0) + value.project.file_size > file_quota:
                raise serializers.ValidationError(
                    {
                        'value': [_('You have reached the file quota for this project.')],
                    }
                )

            value.save()
            serializer = self.get_serializer(value)
            return Response(serializer.data)

        else:
            if value.file:
                return return_file_response(value.file.name, value.file_type)

        # if it didn't work return 404
        raise NotFound()


class ProjectPageViewSet(ProjectNestedViewSetMixin, RetrieveModelMixin, GenericViewSet):
    permission_classes = (HasModelPermission | HasProjectPagePermission,)
    serializer_class = PageSerializer

    def check_catalog(self):
        if self.project.catalog_id is None:
            raise CatalogMissingNotFound()

    def get_queryset(self):
        self.check_catalog()
        self.project.prefetch_catalog()
        return Page.objects.filter_by_catalog(self.project.catalog).prefetch_related(
            *get_page_prefetch_lookups(optionsets=True, optionsets_conditions=True, options=True)
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['catalog'] = self.project.catalog
        return context

    def dispatch(self, *args, **kwargs):
        response = super().dispatch(*args, **kwargs)
        if response.status_code == 200 and kwargs.get('pk'):
            try:
                continuation = Continuation.objects.get(project=self.project, user=self.request.user)
            except Continuation.DoesNotExist:
                continuation = Continuation(project=self.project, user=self.request.user)

            continuation.page_id = kwargs.get('pk')
            continuation.save()

        return response

    def retrieve(self, request, *args, **kwargs):
        page = self.get_object()
        direction = 'prev' if is_truthy(request.GET.get('back')) else 'next'
        computed_page_id = compute_page(self.project, page, direction)

        if computed_page_id == page.id:
            serializer = self.get_serializer(page)
            return Response(serializer.data)
        elif computed_page_id is not None:
            url = reverse('v1-projects:project-page-detail', args=[self.project.id, computed_page_id])
            return HttpResponseRedirect(url, status=303)
        else:
            # if no page was found, we are probably at the end of the catalog
            return Response(
                {
                    'detail': _('No Page matches the given query.'),
                    'done': True,
                },
                status=status.HTTP_404_NOT_FOUND,
            )

    @action(detail=False, url_path='continue', permission_classes=(HasModelPermission | HasProjectPagePermission,))
    def get_continue(self, request, pk=None, parent_lookup_project=None):
        queryset = self.get_queryset()

        if not self.project.catalog.elements:
            raise NotFound(_('This catalogue has no sections.'))

        if not self.project.catalog.pages:
            return Response({})

        page = None
        continuation = Continuation.objects.filter(project=self.project, user=self.request.user).first()
        if continuation is not None:
            page = queryset.filter(id=continuation.page_id).first()

        if page is None:
            page = queryset.get(id=self.project.catalog.pages[0].id)

        serializer = self.get_serializer(page)
        return Response(serializer.data)


class MembershipViewSet(ReadOnlyModelViewSet):
    permission_classes = (HasModelPermission | HasProjectsPermission,)
    serializer_class = MembershipSerializer

    filter_backends = (DjangoFilterBackend,)
    filterset_fields = (
        'user',
        'user__username',
        'role',
    )

    def get_queryset(self):
        return Membership.objects.filter_user(self.request.user)


class IntegrationViewSet(ReadOnlyModelViewSet):
    permission_classes = (HasModelPermission | HasProjectsPermission,)
    serializer_class = IntegrationSerializer

    filter_backends = (DjangoFilterBackend,)
    filterset_fields = (
        'project',
        'provider_key',
    )

    def get_queryset(self):
        return Integration.objects.filter_user(self.request.user)


class InviteViewSet(ReadOnlyModelViewSet):
    permission_classes = (HasModelPermission | HasProjectsPermission,)
    serializer_class = InviteSerializer

    filter_backends = (DjangoFilterBackend,)
    filterset_fields = (
        'user',
        'user__username',
        'email',
        'role',
    )

    def get_queryset(self):
        return Invite.objects.filter_user(self.request.user)

    def get_detail_permission_object(self, obj):
        return obj.project

    @action(detail=False, permission_classes=(IsAuthenticated,))
    def user(self, request):
        invites = Invite.objects.filter(user=self.request.user)
        serializer = UserInviteSerializer(invites, many=True)
        return Response(serializer.data)


class IssueViewSet(ReadOnlyModelViewSet):
    permission_classes = (HasModelPermission | HasProjectsPermission,)
    serializer_class = IssueSerializer

    filter_backends = (DjangoFilterBackend, IssueActiveFilterBackend)
    filterset_fields = (
        'task',
        'task__uri',
        'task__task_type',
        'status',
    )

    def get_queryset(self):
        return (
            Issue.objects.filter_user(self.request.user)
            .annotate_active()
            .select_related('task')
            .prefetch_related('resources', 'project__catalog', condition_prefetch('task__conditions'))
        )

    def list(self, request, *args, **kwargs):
        issues = list(self.filter_queryset(self.get_queryset()))
        annotate_issues(issues)

        serializer = self.get_serializer(issues, many=True)
        return Response(serializer.data)


class SnapshotViewSet(ReadOnlyModelViewSet):
    permission_classes = (HasModelPermission | HasProjectsPermission,)
    serializer_class = SnapshotSerializer

    filter_backends = (DjangoFilterBackend,)
    filterset_fields = (
        'title',
        'project',
    )

    def get_queryset(self):
        return Snapshot.objects.filter_user(self.request.user)


class ValueViewSet(ReadOnlyModelViewSet):
    permission_classes = (HasModelPermission | HasProjectsPermission,)
    serializer_class = ValueSerializer

    filter_backends = (
        AttributeFilterBackend,
        SnapshotFilterBackend,
        OptionFilterBackend,
        DjangoFilterBackend,
        SearchFilter,
    )
    filterset_fields = (
        'project',
        # snapshot is part of SnapshotFilterBackend
        # attribute is part of AttributeFilterBackend
        'attribute__uri',
        'attribute__path',
        # option is part of OptionFilterBackend
        'option__uri',
        'option__uri_path',
    )

    search_fields = ['text', 'project__title', 'snapshot__title']

    def get_queryset(self):
        return Value.objects.filter_user(self.request.user).select_related('attribute', 'option')

    @action(detail=False, permission_classes=(HasModelPermission | HasProjectsPermission,))
    def search(self, request):
        queryset = self.filter_queryset(self.get_queryset()).exclude_empty().select_related('project', 'snapshot')

        # add a subquery to get the label for the set the value is part in
        try:
            set_attribute = int(request.GET.get('set_attribute'))
            set_label_subquery = Subquery(
                Value.objects.filter(
                    project_id=OuterRef('project_id'),
                    attribute=set_attribute,
                    set_prefix='',
                    set_index=OuterRef('set_index'),
                ).values('text')[:1],
            )
            queryset = queryset.annotate(set_label=set_label_subquery)
        except (ValueError, TypeError):
            pass

        if is_truthy(request.GET.get('collection')):
            # if collection is set (for checkboxes), we first select each distinct set and create a Q object with it
            # by doing so we can select an undetermined number of values which belong to an exact number of sets
            # given by settings.PROJECT_VALUES_SEARCH_LIMIT
            #
            # DISTINCT ON is not available on sqlite so we just apply the limit like for all other questions, this
            # will display the last set of checked values incomplete
            fields = ('project_id', 'snapshot_id', 'attribute_id', 'set_prefix', 'set_index')
            values_list = queryset.values(*fields).order_by(*fields).distinct()[: settings.PROJECT_VALUES_SEARCH_LIMIT]

            q = Q()
            for values_dict in values_list:
                q |= Q(**values_dict)

            queryset = queryset.filter(q).order_by(*Value._meta.ordering)
        else:
            queryset = queryset.order_by(*Value._meta.ordering)[: settings.PROJECT_VALUES_SEARCH_LIMIT]

        serializer = ValueSearchSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, permission_classes=(HasModelPermission | HasProjectsPermission,))
    def file(self, request, pk=None):
        value = self.get_object()

        if value.file:
            return return_file_response(value.file.name, value.file_type)

        # if it didn't work return 404
        raise NotFound()


class CatalogViewSet(ListModelMixin, GenericViewSet):
    permission_classes = (IsAuthenticated,)

    serializer_class = CatalogSerializer

    def get_queryset(self):
        queryset = Catalog.objects.filter_current_site().filter_group(self.request.user)
        availability_subquery = Subquery(
            queryset.filter_availability(self.request.user).values('pk'),
        )
        return (
            queryset.filter(Q(pk__in=availability_subquery) | Q(projects__user=self.request.user))
            .order_by('-available', 'order', 'id')
            .distinct()
        )


class RoleViewSet(ChoicesViewSet):
    permission_classes = (IsAuthenticated,)
    queryset = ROLE_CHOICES
