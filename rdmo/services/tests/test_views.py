import pytest

from django.http import HttpResponse
from django.urls import reverse

from rdmo.services.client import OauthClient

# the oauth export from testing/config/settings/base.py uses the OauthClient
session_prefix = 'project_exports.oauth'


def test_oauth_callback(db, client, mocker):
    session = client.session
    session[f'{session_prefix}.oauth_state'] = 'state'
    session.save()

    mocked_callback = mocker.patch.object(OauthClient, 'callback', return_value=HttpResponse('callback'))

    url = reverse('oauth_callback', args=['oauth'])
    response = client.get(url, {'state': 'state', 'code': 'code'})

    # the plugin with the pending authorization handles the callback
    assert response.status_code == 200
    assert response.content == b'callback'
    mocked_callback.assert_called_once()


@pytest.mark.parametrize(
    'plugin_type',
    [
        'PROJECT_ISSUE_PROVIDERS',
        'PROJECT_EXPORTS',
        'PROJECT_IMPORTS',
    ],
)
def test_oauth_callback_same_key(db, client, mocker, plugin_type):
    # the oauth issue provider, export, and import from testing/config/settings/base.py all use the key oauth,
    # only the plugin with the pending authorization handles the callback
    session = client.session
    session[f'{plugin_type.lower()}.oauth.oauth_state'] = 'state'
    session.save()

    mocked_callback = mocker.patch.object(OauthClient, 'callback', autospec=True, return_value=HttpResponse())

    url = reverse('oauth_callback', args=['oauth'])
    response = client.get(url, {'state': 'state', 'code': 'code'})

    assert response.status_code == 200
    mocked_callback.assert_called_once()

    oauth_client = mocked_callback.call_args.args[0]
    assert oauth_client.plugin.plugin_type == plugin_type


@pytest.mark.parametrize(
    'plugin_type',
    [
        'PROJECT_ISSUE_PROVIDERS',
        'PROJECT_EXPORTS',
        'PROJECT_IMPORTS',
    ],
)
def test_oauth_callback_same_key_several_pending(db, client, mocker, plugin_type):
    # authorizations are pending for all plugins with the key oauth (e.g. an abandoned one),
    # the callback is handled by the plugin whose state matches
    session = client.session
    for other_type in ('PROJECT_ISSUE_PROVIDERS', 'PROJECT_EXPORTS', 'PROJECT_IMPORTS'):
        session[f'{other_type.lower()}.oauth.oauth_state'] = f'state-{other_type}'
    session.save()

    mocked_callback = mocker.patch.object(OauthClient, 'callback', autospec=True, return_value=HttpResponse())

    url = reverse('oauth_callback', args=['oauth'])
    response = client.get(url, {'state': f'state-{plugin_type}', 'code': 'code'})

    assert response.status_code == 200
    mocked_callback.assert_called_once()

    oauth_client = mocked_callback.call_args.args[0]
    assert oauth_client.plugin.plugin_type == plugin_type


def test_oauth_callback_state_mismatch(db, client, mocker):
    session = client.session
    session[f'{session_prefix}.oauth_state'] = 'state'
    session.save()

    mocked_callback = mocker.patch.object(OauthClient, 'callback')

    url = reverse('oauth_callback', args=['oauth'])
    response = client.get(url, {'state': 'other', 'code': 'code'})

    # no plugin handles the callback, and the pending authorization is kept
    assert response.status_code == 400
    mocked_callback.assert_not_called()
    assert client.session[f'{session_prefix}.oauth_state'] == 'state'


def test_oauth_callback_missing_state(db, client, mocker):
    session = client.session
    session[f'{session_prefix}.oauth_state'] = 'state'
    session.save()

    mocked_callback = mocker.patch.object(OauthClient, 'callback')

    url = reverse('oauth_callback', args=['oauth'])
    response = client.get(url, {'code': 'code'})

    assert response.status_code == 400
    mocked_callback.assert_not_called()


def test_oauth_callback_not_pending(db, client, mocker):
    mocked_callback = mocker.patch.object(OauthClient, 'callback')

    url = reverse('oauth_callback', args=['oauth'])
    response = client.get(url, {'state': 'state', 'code': 'code'})

    # without a started authorization, no plugin handles the callback
    assert response.status_code == 400
    mocked_callback.assert_not_called()


def test_oauth_callback_unknown_provider(db, client, mocker):
    mocked_callback = mocker.patch.object(OauthClient, 'callback')

    url = reverse('oauth_callback', args=['unknown'])
    response = client.get(url, {'state': 'state', 'code': 'code'})

    assert response.status_code == 404
    mocked_callback.assert_not_called()
