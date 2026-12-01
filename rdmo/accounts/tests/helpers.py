import sys
import types
from contextlib import contextmanager
from importlib import import_module, reload

import pytest

from django.test import override_settings
from django.urls import clear_url_caches, get_resolver, reverse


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
def override_url_settings(**settings):
    """Rebuild the account URL patterns when entering and leaving a settings override."""
    try:
        with override_settings(**settings):
            reload_urls('rdmo.accounts.urls')
            yield
    finally:
        reload_urls('rdmo.accounts.urls')


@pytest.fixture
def enable_terms_of_use():
    with override_url_settings(ACCOUNT_TERMS_OF_USE=True):
        yield


@pytest.fixture
def enable_socialaccount(settings):
    # Arrange: this fixture enable and initializes the allauth.sociallaccount
    # INSTALLED_APPS already has "allauth.socialaccount","allauth.socialaccount.providers.dummy"
    settings.SOCIALACCOUNT = True
    settings.SOCIALACCOUNT_SIGNUP = True

    assert reverse("dummy_login")  # Ensure the route exists

    yield  # Run test

    # 🔹 Cleanup: reset settings
    settings.SOCIALACCOUNT = False
    settings.SOCIALACCOUNT_SIGNUP = False


@pytest.fixture
def enable_shibboleth(settings):
    """Mark the instance as using Shibboleth without touching INSTALLED_APPS."""
    settings.SHIBBOLETH = True
    try:
        yield
    finally:
        settings.SHIBBOLETH = False


@pytest.fixture
def fake_shibboleth(monkeypatch):
    """Factory fixture: returns a function to (re)create a fake 'shibboleth'
    package with a configurable app_settings object. Cleans up automatically.
    """
    created = []

    def _make(*, has_unquote: bool) -> None:
        mod = types.ModuleType('shibboleth')
        app_settings = types.SimpleNamespace()
        if has_unquote:
            # Mimic the RDMO/unquoted-aware builds
            app_settings.UNQUOTE_ATTRIBUTES = False
        mod.app_settings = app_settings
        monkeypatch.setitem(sys.modules, 'shibboleth', mod)
        created.append('shibboleth')

    yield _make

    # 🔹 Cleanup injected modules
    for name in created:
        sys.modules.pop(name, None)
