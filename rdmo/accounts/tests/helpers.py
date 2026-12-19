import sys
from contextlib import contextmanager
from importlib import import_module, reload

from django.test import override_settings
from django.urls import clear_url_caches, get_resolver


def reload_urlconf(urlconf=None, root_urlconf=None):
    clear_url_caches()
    if urlconf is None and root_urlconf is None:
        from django.conf import settings

        urlconf = settings.ROOT_URLCONF
    elif urlconf is None and root_urlconf is not None:
        # take the settings during pytest run
        urlconf = root_urlconf

    if urlconf in sys.modules:
        reload(sys.modules[urlconf])
    else:
        import_module(urlconf)


def reload_urls(*app_names: str, root_urlconf=None) -> None:
    # reload the urlconf of the app
    for _app in app_names:
        reload_urlconf(urlconf=_app)

    # reload the core urlconf
    reload_urlconf(urlconf='rdmo.core.urls')

    # reload the testcase settings urlconf
    reload_urlconf(root_urlconf=root_urlconf)

    get_resolver()._populate()


@contextmanager
def override_account_settings(**settings):
    """Rebuild the account URL patterns when entering and leaving a settings override."""
    try:
        with override_settings(**settings):
            reload_urls('rdmo.accounts.urls')
            yield
    finally:
        reload_urls('rdmo.accounts.urls')
