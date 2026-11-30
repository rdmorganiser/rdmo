from django.core.checks import Error, register

from rdmo.core.plugins import get_plugins
from rdmo.options.providers import Provider


@register()
def check_optionset_providers(app_configs, **kwargs):
    errors = []

    try:
        plugins = get_plugins('OPTIONSET_PROVIDERS')
    except Exception as exc:
        errors.append(
            Error(
                f'OPTIONSET_PROVIDERS could not be loaded: {exc}',
                id='options.E001',
            )
        )
        return errors

    for key, plugin in plugins.items():
        search = getattr(plugin, 'search', False)
        refresh = getattr(plugin, 'refresh', False)

        has_get_options = getattr(type(plugin), 'get_options', None) is not Provider.get_options

        if not has_get_options:
            errors.append(
                Error(
                    f'Optionset provider "{key}" ({type(plugin).__name__}) is missing a '
                    f'"get_options" method, which is needed to retrieve the options.',
                    hint='Override the "get_options" method on the provider.',
                    id='options.E002',
                )
            )

        if not isinstance(search, bool):
            errors.append(
                Error(
                    f'Optionset provider "{key}" ({type(plugin).__name__}) has "search" '
                    f'set to a non-boolean value, it must be True or False.',
                    hint='Set "search" to True or False on the provider.',
                    id='options.E003',
                )
            )

        if not isinstance(refresh, bool):
            errors.append(
                Error(
                    f'Optionset provider "{key}" ({type(plugin).__name__}) has "refresh" '
                    f'set to a non-boolean value, it must be True or False.',
                    hint='Set "refresh" to True or False on the provider.',
                    id='options.E004',
                )
            )

    return errors
