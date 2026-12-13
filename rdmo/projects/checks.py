from django.conf import settings
from django.core.checks import Error, Warning, register
from django.db import DatabaseError
from django.utils.functional import cached_property

from rdmo.core.plugins import get_plugins
from rdmo.questions.models import Question

from .models import Project
from .serializers.v1 import ProjectSerializer


@register()
def check_project_import_plugins(app_configs, **kwargs):
    errors = []

    try:
        plugins = get_plugins('PROJECT_IMPORTS')
    except Exception as exc:
        errors.append(
            Error(
                f'PROJECT_IMPORTS could not be loaded: {exc}',
                id='projects.E001',
            )
        )
        return errors

    for key, plugin in plugins.items():
        # the attributes are read from the class, since they can be properties, which depend on the
        # current project (e.g. ParentImport.update), a property counts as possibly True and is not
        # checked any further
        create = getattr(type(plugin), 'create', False)
        update = getattr(type(plugin), 'update', False)
        accept = getattr(type(plugin), 'accept', None)

        is_accept_dict = isinstance(accept, (property, cached_property)) or (isinstance(accept, dict) and bool(accept))

        if not create and not update:
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) has neither '
                    f'"create" nor "update" set to True, it cannot be used at all.',
                    hint='Set either "create = True" or "update = True" (or both) on the plugin.',
                    id='projects.E002',
                )
            )

        if not plugin.implements('upload') and not plugin.implements('render'):
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) has neither an '
                    f'"upload" nor a "render" method, it cannot be used at all.',
                    hint='Add an "upload" method, or "render" and "submit" methods, to the plugin.',
                    id='projects.E003',
                )
            )

        if plugin.implements('render') != plugin.implements('submit'):
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) implements only one of '
                    f'the "render" and "submit" methods, which are needed together for the '
                    f'form or preview of the import.',
                    hint='Add the missing method, or remove the other one, if the plugin '
                         'imports uploaded files directly in its "upload" method.',
                    id='projects.E004',
                )
            )

        if plugin.implements('upload') and not plugin.implements('check'):
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) has an "upload" '
                    f'method but is missing a "check" method, which is needed to '
                    f'validate uploaded files.',
                    hint='Either remove the "upload" method or add a "check" method to the plugin.',
                    id='projects.E005',
                )
            )

        if plugin.implements('upload') and not is_accept_dict:
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) has an "upload" '
                    f'method but "accept" is not a non-empty dict, the plugin would '
                    f'not accept any uploaded files.',
                    hint='Set "accept" to a dict of accepted mime types, e.g. '
                         '{"application/xml": [".xml"]}, or remove the "upload" method.',
                    id='projects.E006',
                )
            )

        if not plugin.implements('upload') and accept:
            errors.append(
                Warning(
                    f'Import plugin "{key}" ({type(plugin).__name__}) has no "upload" '
                    f'method but "accept" is set, the "accept" attribute is only used '
                    f'for uploaded files.',
                    hint='Either add an "upload" method or remove the "accept" attribute.',
                    id='projects.W007',
                )
            )

    return errors


@register()
def check_project_issue_providers(app_configs, **kwargs):
    errors = []

    try:
        plugins = get_plugins('PROJECT_ISSUE_PROVIDERS')
    except Exception as exc:
        errors.append(
            Error(
                f'PROJECT_ISSUE_PROVIDERS could not be loaded: {exc}',
                id='projects.E201',
            )
        )
        return errors

    for key, plugin in plugins.items():
        add_label = getattr(plugin, 'add_label', None)
        send_label = getattr(plugin, 'send_label', None)
        fields = getattr(plugin, 'fields', None)

        if not add_label:
            errors.append(
                Warning(
                    f'Issue provider "{key}" ({type(plugin).__name__}) is missing '
                    f'an "add_label" attribute, which is needed for the UI.',
                    hint='Set "add_label" to a translated string on the provider.',
                    id='projects.W202',
                )
            )

        if not send_label:
            errors.append(
                Warning(
                    f'Issue provider "{key}" ({type(plugin).__name__}) is missing '
                    f'a "send_label" attribute, which is needed for the UI.',
                    hint='Set "send_label" to a translated string on the provider.',
                    id='projects.W203',
                )
            )

        if not isinstance(fields, (list, tuple)):
            errors.append(
                Error(
                    f'Issue provider "{key}" ({type(plugin).__name__}) has no "fields" '
                    f'attribute or it is not a list or tuple, which is needed for the UI.',
                    hint='Set "fields" to a list or tuple of field definitions on the provider.',
                    id='projects.E204',
                )
            )

        if not plugin.implements('send_issue'):
            errors.append(
                Error(
                    f'Issue provider "{key}" ({type(plugin).__name__}) is missing a '
                    f'"send_issue" method, which is needed to send the issue.',
                    hint='Override the "send_issue" method on the provider.',
                    id='projects.E205',
                )
            )

        if not plugin.implements('webhook'):
            errors.append(
                Warning(
                    f'Issue provider "{key}" ({type(plugin).__name__}) is missing a '
                    f'"webhook" method, so incoming webhooks are not handled.',
                    hint='Override the "webhook" method on the provider, if the service sends webhooks.',
                    id='projects.W206',
                )
            )

    return errors


@register()
def check_project_export_plugins(app_configs, **kwargs):
    errors = []

    try:
        plugins = get_plugins('PROJECT_EXPORTS')
    except Exception as exc:
        errors.append(
            Error(
                f'PROJECT_EXPORTS could not be loaded: {exc}',
                id='projects.E101',
            )
        )
        return errors

    for key, plugin in plugins.items():
        if not plugin.implements('download') and not plugin.implements('render'):
            errors.append(
                Error(
                    f'Export plugin "{key}" ({type(plugin).__name__}) has neither a '
                    f'"download" nor a "render" method, it cannot be used at all.',
                    hint='Add a "download" method, or "render" and "submit" methods, to the plugin.',
                    id='projects.E102',
                )
            )

        if plugin.implements('render') and not plugin.implements('submit'):
            errors.append(
                Error(
                    f'Export plugin "{key}" ({type(plugin).__name__}) has a "render" '
                    f'method but is missing a "submit" method, which is needed to '
                    f'handle the form of the export.',
                    hint='Either remove the "render" method or add a "submit" method to the plugin.',
                    id='projects.E103',
                )
            )

    return errors


@register()
def check_project_fields(app_configs, **kwargs):
    errors = []

    project_fields = settings.PROJECT_FIELDS
    if not isinstance(project_fields, dict):
        errors.append(
            Error(
                'PROJECT_FIELDS is not a dict.',
                hint='Set PROJECT_FIELDS to a dict which maps field keys to question URIs.',
                id='projects.E301',
            )
        )
        return errors

    # the keys are added as fields to the ProjectSerializer and as annotations to the queryset
    # of the ProjectViewSet, so they must not collide with existing serializer or model fields
    reserved_keys = {'pk', *ProjectSerializer.Meta.fields}
    for field in Project._meta.get_fields():
        reserved_keys.add(field.name)
        if getattr(field, 'attname', None):
            reserved_keys.add(field.attname)

    for key, uri in project_fields.items():
        if not isinstance(key, str) or not key.isidentifier() or '__' in key:
            errors.append(
                Error(
                    f'PROJECT_FIELDS key "{key}" is not a valid field name.',
                    hint='Use a valid Python identifier without "__", e.g. "identifier".',
                    id='projects.E302',
                )
            )
        elif key in reserved_keys:
            errors.append(
                Error(
                    f'PROJECT_FIELDS key "{key}" collides with an existing field of the project.',
                    hint='Choose a different key.',
                    id='projects.E303',
                )
            )

        if not isinstance(uri, str) or not uri:
            errors.append(
                Error(
                    f'PROJECT_FIELDS key "{key}" does not map to a question URI.',
                    hint='Set the value to the URI of a question, which has an attribute.',
                    id='projects.E304',
                )
            )

    return errors


@register()
def check_project_fields_questions(app_configs, **kwargs):
    errors = []

    project_fields = settings.PROJECT_FIELDS
    if not isinstance(project_fields, dict) or not project_fields:
        return errors  # an invalid setting is reported by check_project_fields

    uris = [uri for uri in project_fields.values() if isinstance(uri, str) and uri]

    try:
        attribute_ids = dict(Question.objects.filter(uri__in=uris).values_list('uri', 'attribute_id'))
    except DatabaseError:
        return errors  # the database is not available or not migrated yet, e.g. during the first migrate

    for key, uri in project_fields.items():
        if uri not in uris:
            continue  # an invalid uri is reported by check_project_fields

        if uri not in attribute_ids:
            errors.append(
                Warning(
                    f'PROJECT_FIELDS key "{key}": no question with the URI "{uri}" could be found, '
                    f'the field is not displayed.',
                    hint='Check the URI or import the question.',
                    id='projects.W305',
                )
            )
        elif attribute_ids[uri] is None:
            errors.append(
                Warning(
                    f'PROJECT_FIELDS key "{key}": the question "{uri}" has no attribute, '
                    f'the field is not displayed.',
                    hint='Add an attribute to the question.',
                    id='projects.W306',
                )
            )

    return errors
