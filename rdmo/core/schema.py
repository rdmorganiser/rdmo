from rest_framework import serializers

from drf_spectacular.drainage import isolate_view_method
from drf_spectacular.extensions import OpenApiViewExtension
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view, inline_serializer


def filter_endpoints(endpoints):
    for path, path_regex, method, callback in endpoints:
        if not path.startswith(('/api/v1/management/',)):
            yield (path, path_regex, method, callback)


class ViewExtension(OpenApiViewExtension):
    def view_replacement(self):
        # create the replaced class using type to assign the name dynamically (for errors/warnings)
        replaced_class_name = f'Fixed{self.target_class.__name__}'
        replaced_class = type(replaced_class_name, (self.target_class,), {})

        # optionally, patch the get_queryset method
        self.patch_get_queryset_with_try_except(replaced_class)

        # apply the decorator and return
        extend_schema_view(**self.get_extend_schema_view_args())(replaced_class)
        return replaced_class

    def get_extend_schema_view_args(self):
        return {action: extend_schema(**self.get_extend_schema_args(action)) for action in self.actions}

    def get_extend_schema_args(self, action):
        return {}

    def patch_get_queryset_with_try_except(self, cls):
        def get_queryset(self):
            try:
                return super(cls, self).get_queryset()
            except AttributeError as e:
                # fallback for drf-spectacular (e.g., self.project or self.request.user not set)
                serializer_class = self.get_serializer_class()
                model = getattr(getattr(serializer_class, 'Meta', None), 'model', None)
                if model and hasattr(model, 'objects'):
                    return model.objects.none()
                # unexpected error
                raise e from e

        cls.get_queryset = get_queryset


class ModelViewSetMixin:
    actions = [
        'list',
        'create',
        'retrieve',
        'update',
        'partial_update',
        'destroy',
    ]


class ReadOnlyModelViewSetMixin:
    actions = [
        'list',
        'retrieve',
    ]


class ExportViewSetMixin:
    actions = [
        'export',
        'detail_export',
    ]


class ParentLookupIdMixin:
    def get_extend_schema_args(self, action):
        return {
            'parameters': [
                OpenApiParameter('parent_lookup_project', int, OpenApiParameter.PATH),
            ],
        }


class OperationIdMixin:
    def get_extend_schema_args(self, action):
        return {
            'operation_id': self.operation_id_template.format(action),
        }


class KeyValueMixin:
    def get_extend_schema_view_args(self):
        return {
            'list': extend_schema(
                responses={
                    200: {
                        'type': 'object',
                        'example': {
                            'key1': 'value1',
                            'key2': 'value2',
                            'key3': 'value3',
                        },
                    },
                }
            ),
        }


class ConditionViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.conditions.viewsets.ConditionViewSet'
    operation_id_template = 'conditions_conditions_{}'


class AttributeViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.domain.viewsets.AttributeViewSet'
    operation_id_template = 'domain_attributes_{}'


class SettingsViewSetExtension(KeyValueMixin, ViewExtension):
    target_class = 'rdmo.core.viewsets.SettingsViewSet'


class TemplatesViewSetExtension(KeyValueMixin, ViewExtension):
    target_class = 'rdmo.core.viewsets.TemplatesViewSet'


class OptionSetViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.options.viewsets.OptionSetViewSet'
    operation_id_template = 'options_optionsets_{}'


class OptionViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.options.viewsets.OptionViewSet'
    operation_id_template = 'options_options_{}'


class ProjectViewSetExtension(ViewExtension):
    target_class = 'rdmo.projects.viewsets.ProjectViewSet'
    actions = ('index',)

    def get_extend_schema_args(self, action):
        from rdmo.projects.serializers.v1 import ProjectIndexSerializer

        return {
            'description': (
                'Returns only the ID and title of each project in the result.  \n'
                'Without query parameters, returns the first page of accessible projects in title order.'
            ),
            'parameters': [
                OpenApiParameter(
                    'around',
                    int,
                    description=(
                        'ID of the project to show with its alphabetical neighbors.  \n'
                        'If the project is unavailable, returns the first page.  \n'
                        'Ignored when search is non-empty.'
                    ),
                ),
                OpenApiParameter('search', str, description='Filter by project title or owner details.'),
            ],
            'responses': ProjectIndexSerializer(many=True),
        }

    # the uploads are mapped to the POST method of the create_imports and update_imports actions
    # (using @create_imports.mapping.post), @extend_schema_view does not see such mapped methods,
    # so extend_schema is applied directly to (an isolated copy of) them
    upload_methods = {
        'create_upload': 'ProjectCreateUpload',
        'update_upload': 'ProjectUpdateUpload',
    }

    def view_replacement(self):
        replaced_class = super().view_replacement()

        for method_name, name in self.upload_methods.items():
            extend_schema(
                request={
                    'multipart/form-data': inline_serializer(
                        name=name,
                        fields={'uploaded_file': serializers.FileField(help_text='The file to import.')},
                    ),
                },
                responses={
                    200: inline_serializer(
                        name=f'{name}Response',
                        fields={
                            'key': serializers.CharField(
                                help_text='The key of the import plugin, which accepted the file.',
                            )
                        },
                    ),
                },
            )(isolate_view_method(replaced_class, method_name))

        return replaced_class


class ProjectIntegrationViewSetExtension(ParentLookupIdMixin, ModelViewSetMixin, ViewExtension):
    target_class = 'rdmo.projects.viewsets.ProjectIntegrationViewSet'


class ProjectInviteViewSetExtension(ParentLookupIdMixin, ModelViewSetMixin, ViewExtension):
    target_class = 'rdmo.projects.viewsets.ProjectInviteViewSet'


class ProjectIssueViewSetExtension(ParentLookupIdMixin, ViewExtension):
    target_class = 'rdmo.projects.viewsets.ProjectIssueViewSet'
    actions = (
        'list',
        'create',
        'retrieve',
        'update',
        'partial_update',
        'send_content',
        'send_email',
        'send_integration',
    )

    def get_extend_schema_args(self, action):
        schema_args = super().get_extend_schema_args(action)

        if action == 'create':
            from rdmo.projects.serializers.v1 import ProjectIssueSerializer

            schema_args.update(
                {
                    'description': 'Creates the missing issues for the tasks of the project '
                    'and returns all issues of the project.',
                    'request': None,
                    'responses': {200: ProjectIssueSerializer(many=True)},
                }
            )
        elif action == 'send_content':
            schema_args.update(
                {
                    'responses': {
                        200: inline_serializer(
                            name='ProjectIssueSendContentResponse',
                            fields={
                                'subject': serializers.CharField(),
                                'message': serializers.CharField(),
                            },
                        ),
                    },
                }
            )
        elif action == 'send_email':
            from rdmo.projects.serializers.v1 import ProjectIssueSendEmailSerializer

            schema_args.update(
                {
                    'request': ProjectIssueSendEmailSerializer,
                    'responses': {204: None},
                }
            )
        elif action == 'send_integration':
            from rdmo.projects.serializers.v1 import ProjectIssueSendIntegrationSerializer

            schema_args.update(
                {
                    'request': ProjectIssueSendIntegrationSerializer,
                    'responses': {
                        200: inline_serializer(
                            name='ProjectIssueSendIntegrationResponse',
                            fields={'redirect_url': serializers.URLField()},
                        ),
                    },
                }
            )

        return schema_args


class ProjectMembershipViewSetExtension(ParentLookupIdMixin, ModelViewSetMixin, ViewExtension):
    target_class = 'rdmo.projects.viewsets.ProjectMembershipViewSet'
    actions = ['hierarchy', 'leave']


class ProjectPageViewSetExtension(ParentLookupIdMixin, ViewExtension):
    target_class = 'rdmo.projects.viewsets.ProjectPageViewSet'
    actions = ['retrieve', 'get_continue']


class ProjectSnapshotViewSetExtension(ParentLookupIdMixin, ViewExtension):
    target_class = 'rdmo.projects.viewsets.ProjectSnapshotViewSet'
    actions = ['list', 'create', 'retrieve', 'update', 'partial_update']


class ProjectValueViewSetExtension(ParentLookupIdMixin, ModelViewSetMixin, ViewExtension):
    target_class = 'rdmo.projects.viewsets.ProjectValueViewSet'
    actions = [*ModelViewSetMixin.actions, 'copy_set', 'delete_set', 'file']

    def get_extend_schema_args(self, action):
        args = super().get_extend_schema_args(action)
        if action == 'copy_set':
            from rdmo.projects.serializers.v1 import ValueSetCopyResultSerializer, ValueSetCopySerializer

            args.update(
                description=(
                    'Copy a tab or block and return its destination coordinates and Values. '
                    'Existing clients can also send copy_set_value with new tab fields or an existing '
                    'destination id for reuse. These requests return an array of created and updated Values.'
                ),
                request=ValueSetCopySerializer,
                responses={201: ValueSetCopyResultSerializer},
            )
        return args

    def view_replacement(self):
        from rdmo.projects.serializers.v1 import ValueSetSelectorSerializer

        cls = super().view_replacement()
        # The secondary handler on copy_set.mapping is not a standalone DRF action.
        args = super().get_extend_schema_args('delete_element_set')
        args['parameters'].append(ValueSetSelectorSerializer)
        extend_schema(**args, operation_id='projects_projects_values_set_delete_element', responses={204: None})(
            isolate_view_method(cls, 'delete_element_set')
        )
        return cls


class MembershipViewSetExtension(ReadOnlyModelViewSetMixin, ViewExtension):
    target_class = 'rdmo.projects.viewsets.MembershipViewSet'
    operation_id_template = 'projects_membership_{}'


class CatalogViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.questions.viewsets.CatalogViewSet'
    operation_id_template = 'questions_catalog_{}'


class SectionViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.questions.viewsets.SectionViewSet'
    operation_id_template = 'questions_section_{}'


class PageViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.questions.viewsets.PageViewSet'
    operation_id_template = 'questions_page_{}'


class QuestionSetViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.questions.viewsets.QuestionSetViewSet'
    operation_id_template = 'questions_questionset_{}'


class QuestionViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.questions.viewsets.QuestionViewSet'
    operation_id_template = 'questions_questions_{}'


class TaskViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.tasks.viewsets.TaskViewSet'
    operation_id_template = 'tasks_tasks_{}'


class ViewViewSetExtension(OperationIdMixin, ExportViewSetMixin, ViewExtension):
    target_class = 'rdmo.views.viewsets.ViewViewSet'
    operation_id_template = 'views_views_{}'
