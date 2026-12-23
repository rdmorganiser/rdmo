import json

import pytest

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from ..models import Integration, IntegrationOption

users = (
    ('owner', 'owner'),
    ('manager', 'manager'),
    ('author', 'author'),
    ('guest', 'guest'),
    ('api', 'api'),
    ('user', 'user'),
    ('site', 'site'),
    ('anonymous', None),
)

view_integration_permission_map = {
    'owner': [1, 2, 3, 4, 5, 12],
    'manager': [1, 3, 5, 12],
    'author': [1, 3, 5, 12],
    'guest': [1, 3, 5, 12],
    'user': [12],
    'api': [1, 2, 3, 4, 5, 12],
    'site': [1, 2, 3, 4, 5, 12],
}

add_integration_permission_map = change_integration_permission_map = delete_integration_permission_map = {
    'owner': [1, 2, 3, 4, 5, 12],
    'manager': [1, 3, 5],
    'api': [1, 2, 3, 4, 5, 12],
    'site': [1, 2, 3, 4, 5, 12],
}

urlnames = {
    'list': 'v1-projects:project-integration-list',
    'detail': 'v1-projects:project-integration-detail',
}

projects = [1, 2, 3, 4, 5, 12]
integrations = [1, 2]
integrations_visible = []


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_list(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    response = client.get(url)

    if project_id in view_integration_permission_map.get(username, []):
        assert response.status_code == 200

        if username == 'user':
            assert sorted([item['id'] for item in response.json()]) == integrations_visible
        else:
            values_list = Integration.objects.filter(project_id=project_id).order_by('id').values_list('id', flat=True)
            assert sorted([item['id'] for item in response.json()]) == list(values_list)
    else:
        assert response.status_code == 404


@pytest.mark.performance
def test_list_options_queries(db, client, django_assert_num_queries):
    project_id = 1
    first_id, second_id = integrations
    assert client.login(username='owner', password='owner')
    url = reverse(urlnames['list'], args=[project_id])

    with CaptureQueriesContext(connection) as single_queries:
        response = client.get(url)

    assert response.status_code == 200
    (first_item,) = response.json()
    assert first_item['id'] == first_id
    assert first_item['webhook'] == {
        'description': 'Use the Payload URL and the configured secret to receive updates from the external service.',
        'url': f'http://testserver/projects/{project_id}/integrations/{first_id}/webhook/',
    }
    expected_options = {
        'project_url': {
            'key': 'project_url',
            'title': 'Project Url',
            'value': 'https://example.com/projects/1',
            'secret': False,
        },
        'secret': {'key': 'secret', 'title': 'Secret', 'secret': True, 'configured': True},
    }
    assert {option['key']: option for option in first_item['options']} == expected_options

    Integration.objects.filter(pk=second_id).update(project_id=project_id)
    with django_assert_num_queries(len(single_queries)) as multiple_queries:
        response = client.get(url)

    assert response.status_code == 200
    items = {item['id']: item for item in response.json()}
    assert items.keys() == {first_id, second_id}
    for integration_id, item in items.items():
        expected_options = {
            'project_url': {
                'key': 'project_url',
                'title': 'Project Url',
                'value': f'https://example.com/projects/{integration_id}',
                'secret': False,
            },
            'secret': {'key': 'secret', 'title': 'Secret', 'secret': True, 'configured': True},
        }
        assert {option['key']: option for option in item['options']} == expected_options

    assert sum(IntegrationOption._meta.db_table in query['sql'] for query in multiple_queries) == 1


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('integration_id', integrations)
def test_detail(db, client, username, password, project_id, integration_id):
    client.login(username=username, password=password)
    integration = Integration.objects.filter(project_id=project_id, id=integration_id).first()

    url = reverse(urlnames['detail'], args=[project_id, integration_id])
    response = client.get(url)

    if integration and project_id in view_integration_permission_map.get(username, []):
        assert response.status_code == 200
        assert response.json().get('id') == integration_id
        assert response.json().get('webhook') == {
            'description': (
                'Use the Payload URL and the configured secret to receive updates from the external service.'
            ),
            'url': f'http://testserver/projects/{project_id}/integrations/{integration_id}/webhook/',
        }
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'title': f'Integration {username} {project_id}',
        'provider_key': 'oauth',
        'options': [
            {
                'key': 'project_url',
                'value': 'https://example.com/projects/1',
            },
        ],
    }
    response = client.post(url, data=json.dumps(data), content_type='application/json')

    if project_id in add_integration_permission_map.get(username, []):
        assert response.status_code == 201, response.content
        assert response.json()['title'] == data['title']
    elif project_id in view_integration_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_error1(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'title': f'Integration {username} {project_id}',
        'provider_key': 'wrong',
        'options': [
            {
                'key': 'project_url',
                'value': 'https://example.com/projects/1',
            },
        ],
    }
    response = client.post(url, data=json.dumps(data), content_type='application/json')

    if project_id in add_integration_permission_map.get(username, []):
        assert response.status_code == 400, response.json()
        assert response.json()['provider_key'], response.json()
    elif project_id in view_integration_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_error2(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'title': f'Integration {username} {project_id}',
        'provider_key': 'oauth',
        'options': [
            {
                'key': 'project_url',
                'value': '',
            },
        ],
    }
    response = client.post(url, data=json.dumps(data), content_type='application/json')

    if project_id in add_integration_permission_map.get(username, []):
        assert response.status_code == 400, response.json()
        assert response.json()['project_url'] == ['This field may not be blank.'], response.json()
    elif project_id in view_integration_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_error3(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'title': f'Integration {username} {project_id}',
        'provider_key': 'oauth',
        'options': [
            {
                'key': 'project_url',
                'value': 'https://example.com/projects/1',
            },
            {
                'key': 'foo',
                'value': 'bar',
            },
        ],
    }
    response = client.post(url, data=json.dumps(data), content_type='application/json')

    if project_id in add_integration_permission_map.get(username, []):
        assert response.status_code == 400, response.json()
        assert 'foo' in response.json()['options'][0], response.json()
    elif project_id in view_integration_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('integration_id', integrations)
def test_update(db, client, username, password, project_id, integration_id):
    client.login(username=username, password=password)
    integration = Integration.objects.filter(project_id=project_id, id=integration_id).first()

    url = reverse(urlnames['detail'], args=[project_id, integration_id])
    data = {
        'title': f'Integration {username} {project_id}-{integration_id}',
        'provider_key': 'oauth',
        'options': [
            {
                'key': 'project_url',
                'value': 'https://example.com/projects/2',
            },
        ],
    }
    response = client.put(url, data, content_type='application/json')

    if integration and project_id in change_integration_permission_map.get(username, []):
        assert response.status_code == 200
        assert response.json()['title'] == data['title']
        assert sorted(response.json().get('options'), key=lambda obj: obj['key']) == [
            {
                'key': 'project_url',
                'title': 'Project Url',
                'value': 'https://example.com/projects/2',
                'secret': False,
            },
            {
                'key': 'secret',
                'title': 'Secret',
                'secret': True,
                'configured': bool(integration.get_option_value('secret')),
            },
        ]
    elif integration and project_id in view_integration_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('integration_id', integrations)
def test_delete(db, client, username, password, project_id, integration_id):
    client.login(username=username, password=password)
    integration = Integration.objects.filter(project_id=project_id, id=integration_id).first()

    url = reverse(urlnames['detail'], args=[project_id, integration_id])
    response = client.delete(url)

    if integration and project_id in delete_integration_permission_map.get(username, []):
        assert response.status_code == 204
    elif integration and project_id in view_integration_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404
