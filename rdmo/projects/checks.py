from django.core.checks import Error, register

from rdmo.core.plugins import get_plugins
from rdmo.projects.imports.plugins import Import
from rdmo.projects.exports.plugins import Export
from rdmo.projects.providers import IssueProvider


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
        create = getattr(plugin, 'create', False)
        update = getattr(plugin, 'update', False)
        upload = getattr(plugin, 'upload', False)
        accept = getattr(plugin, 'accept', None)

        has_render = getattr(type(plugin), 'render', None) is not Import.render
        has_submit = getattr(type(plugin), 'submit', None) is not Import.submit
        has_check = getattr(type(plugin), 'check', None) is not Import.check
        is_accept_dict = isinstance(accept, dict) and bool(accept)

        if not create and not update:
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) has neither '
                    f'"create" nor "update" set to True, it cannot be used at all.',
                    hint='Set either "create = True" or "update = True" (or both) on the plugin.',
                    id='projects.E002',
                )
            )

        if not has_render:
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) is missing a '
                    f'"render" method, which is needed for the import preview.',
                    hint='Add a "render" method to the plugin.',
                    id='projects.E003',
                )
            )

        if not has_submit:
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) is missing a '
                    f'"submit" method, which is needed for the actual import.',
                    hint='Add a "submit" method to the plugin.',
                    id='projects.E004',
                )
            )

        if upload and not has_check:
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) has "upload" set '
                    f'to True but is missing a "check" method, which is needed to '
                    f'validate uploaded files.',
                    hint='Either set "upload = False" or add a "check" method to the plugin.',
                    id='projects.E005',
                )
            )

        if upload:
            if not is_accept_dict:
                errors.append(
                    Error(
                        f'Import plugin "{key}" ({type(plugin).__name__}) has "upload" set '
                        f'to True but "accept" is not a non-empty dict, the plugin would '
                        f'not accept any uploaded files.',
                        hint='Set "accept" to a dict of accepted mime types, e.g. '
                             f'{{"application/xml": [".xml"]}}, or set "upload = False".',
                        id='projects.E006',
                    )
                )

        if not upload and accept:
            errors.append(
                Error(
                    f'Import plugin "{key}" ({type(plugin).__name__}) has "upload" set '
                    f'to False but "accept" is set, the "accept" attribute is not used '
                    f'when "upload" is disabled.',
                    hint='Either set "upload = True" or remove the "accept" attribute.',
                    id='projects.E007',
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

        has_send_issue = getattr(type(plugin), 'send_issue', None) is not IssueProvider.send_issue
        has_webhook = getattr(type(plugin), 'webhook', None) is not IssueProvider.webhook
        is_fields_list = isinstance(fields, list)

        if not add_label:
            errors.append(
                Error(
                    f'Issue provider "{key}" ({type(plugin).__name__}) is missing '
                    f'an "add_label" attribute, which is needed for the UI.',
                    hint='Set "add_label" to a translated string on the provider.',
                    id='projects.E202',
                )
            )

        if not send_label:
            errors.append(
                Error(
                    f'Issue provider "{key}" ({type(plugin).__name__}) is missing '
                    f'a "send_label" attribute, which is needed for the UI.',
                    hint='Set "send_label" to a translated string on the provider.',
                    id='projects.E203',
                )
            )

        if not is_fields_list:
            errors.append(
                Error(
                    f'Issue provider "{key}" ({type(plugin).__name__}) has no "fields" '
                    f'attribute or it is not a list, which is needed for the UI.',
                    hint='Set "fields" to a list of field definitions on the provider.',
                    id='projects.E204',
                )
            )

        if not has_send_issue:
            errors.append(
                Error(
                    f'Issue provider "{key}" ({type(plugin).__name__}) is missing a '
                    f'"send_issue" method, which is needed to send the issue.',
                    hint='Override the "send_issue" method on the provider.',
                    id='projects.E205',
                )
            )

        if not has_webhook:
            errors.append(
                Error(
                    f'Issue provider "{key}" ({type(plugin).__name__}) is missing a '
                    f'"webhook" method, which is needed to handle incoming webhooks.',
                    hint='Override the "webhook" method on the provider.',
                    id='projects.E206',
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
        download = getattr(plugin, 'download', False)

        has_render = getattr(type(plugin), 'render', None) is not Export.render
        has_submit = getattr(type(plugin), 'submit', None) is not Export.submit

        if not has_render:
            errors.append(
                Error(
                    f'Export plugin "{key}" ({type(plugin).__name__}) is missing a '
                    f'"render" method, which is needed for the export.',
                    hint='Add a "render" method to the plugin.',
                    id='projects.E102',
                )
            )

        if not download and not has_submit:
            errors.append(
                Error(
                    f'Export plugin "{key}" ({type(plugin).__name__}) has "download" '
                    f'set to False but is missing a "submit" method, which is needed '
                    f'when the export is not downloaded directly.',
                    hint='Either set "download = True" or add a "submit" method to the plugin.',
                    id='projects.E103',
                )
            )

    return errors
