from django.conf import settings
from django.urls import reverse

import requests

from rdmo.projects.models import Integration, Issue, IssueResource

urlnames = {
    'send-integration': 'v1-projects:project-issue-send-integration'
}

project_id = 1
issue_id = 1
integration_id = 1

remote_url = 'https://example.com/issues/1'

oauth_session_prefix = 'plugins.projects.providers.OauthIssueProvider.oauth'

data = {
    'subject': 'Subject',
    'message': 'Message',
    'integration': integration_id
}


def test_send_integration_authorize(db, client, login, mocker):
    login('owner')

    mocked_request = mocker.patch('rdmo.services.client.requests.request')

    url = reverse(urlnames['send-integration'], args=[project_id, issue_id])
    response = client.post(url, data, content_type='application/json')

    # without an access token, the frontend is told to redirect to the authorize url
    assert response.status_code == 200
    assert response.json()['redirect_url'].startswith(settings.OAUTH_PROVIDER['authorize_url'] + '?')
    assert client.session.get(f'{oauth_session_prefix}.oauth_next_url') is None
    assert client.session.get(f'{oauth_session_prefix}.oauth_next_method') == 'send'

    # the issue is stored in the session, to be sent after the authorization
    assert client.session.get(f'{oauth_session_prefix}.issue')['issue_id'] == issue_id

    mocked_request.assert_not_called()


def test_send_integration(db, client, login, mocker):
    login('owner')
    session = client.session
    session[f'{oauth_session_prefix}.oauth_access_token'] = 'access_token'
    session.save()

    mocked_request = mocker.patch('rdmo.services.client.requests.request')
    mocked_request.return_value.status_code = 200
    mocked_request.return_value.json.return_value = {'url': remote_url}

    url = reverse(urlnames['send-integration'], args=[project_id, issue_id])
    response = client.post(url, data, content_type='application/json')

    # the frontend is told to redirect to the issue in the service
    assert response.status_code == 200
    assert response.json() == {'redirect_url': remote_url}

    integration = Integration.objects.get(id=integration_id)
    args, kwargs = mocked_request.call_args
    assert args == ('post', integration.get_option_value('project_url'))
    assert kwargs['json'] == {'title': data['subject'], 'body': data['message']}

    # the issue is updated in rdmo
    assert Issue.objects.get(id=issue_id).status == Issue.ISSUE_STATUS_IN_PROGRESS
    assert IssueResource.objects.filter(issue_id=issue_id, integration=integration, url=remote_url).exists()
    assert client.session.get(f'{oauth_session_prefix}.issue') is None


def test_send_integration_error(db, client, login, mocker):
    login('owner')
    session = client.session
    session[f'{oauth_session_prefix}.oauth_access_token'] = 'access_token'
    session.save()

    mocked_request = mocker.patch('rdmo.services.client.requests.request')
    mocked_request.side_effect = requests.ConnectionError

    url = reverse(urlnames['send-integration'], args=[project_id, issue_id])
    response = client.post(url, data, content_type='application/json')

    # the error is returned and nothing is changed in rdmo
    assert response.status_code == 400
    assert 'integration' in response.json()

    assert Issue.objects.get(id=issue_id).status == Issue.ISSUE_STATUS_OPEN
    assert not IssueResource.objects.filter(issue_id=issue_id, url=remote_url).exists()
    assert client.session.get(f'{oauth_session_prefix}.issue') is None


def test_callback(db, client, login, mocker):
    login('owner')
    integration = Integration.objects.get(id=integration_id)

    # the state of an authorization, which was started when sending the issue
    session = client.session
    session[f'{oauth_session_prefix}.oauth_state'] = 'state'
    session[f'{oauth_session_prefix}.oauth_next_method'] = 'send'
    session[f'{oauth_session_prefix}.issue'] = {
        'issue_id': issue_id,
        'integration_id': integration_id,
        'url': integration.get_option_value('project_url'),
        'data': {'title': data['subject'], 'body': data['message']}
    }
    session.save()

    mocked_post = mocker.patch('rdmo.services.client.requests.post')
    mocked_post.return_value.status_code = 200
    mocked_post.return_value.json.return_value = {'access_token': 'access_token'}

    mocked_request = mocker.patch('rdmo.services.client.requests.request')
    mocked_request.return_value.status_code = 200
    mocked_request.return_value.json.return_value = {'url': remote_url}

    url = reverse('oauth_callback', args=['oauth'])
    response = client.get(url, {'state': 'state', 'code': 'code'})

    # after the authorization, the pending issue is sent and the user is redirected to it
    assert response.status_code == 302
    assert response.url == remote_url

    assert mocked_request.call_args.args == ('post', integration.get_option_value('project_url'))
    assert Issue.objects.get(id=issue_id).status == Issue.ISSUE_STATUS_IN_PROGRESS
    assert IssueResource.objects.filter(issue_id=issue_id, integration=integration, url=remote_url).exists()
    assert client.session.get(f'{oauth_session_prefix}.issue') is None
