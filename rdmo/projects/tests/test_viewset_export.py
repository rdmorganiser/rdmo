import pytest

from django.urls import reverse

users = (
    'owner',
    'manager',
    'author',
    'guest',
    'admin',
    'api',
    'site',
    'user',
    'anonymous',
)

view_project_permission_map = {
    'owner': [1, 2, 3, 4, 5, 10, 12],
    'manager': [1, 3, 5, 12],
    'author': [1, 3, 5, 12],
    'guest': [1, 3, 5, 12],
    'admin': [1, 2, 3, 4, 5, 10, 11, 12],
    'api': [1, 2, 3, 4, 5, 10, 11, 12],
    'site': [1, 2, 3, 4, 5, 10, 11, 12],
    'user': [12],
}

projects = [1, 2, 3, 4, 5, 12]

urlnames = {
    'list': 'v1-projects:project-exports',
}

plugin_keys = [
    'xml',
    'csv',
    'json',
    'set',
    'script',
    'oauth',
]


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
def test_list(db, client, login, username, project_id):
    login(username)

    url = reverse(urlnames['list'], args=[project_id])
    response = client.get(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert list(response.json().keys()) == plugin_keys

        assert response.json()['xml']['label']
        assert response.json()['xml']['description']
        assert response.json()['xml']['download'] is True
        assert response.json()['xml']['snapshots'] is True
        assert response.json()['set']['snapshots'] is True
        assert response.json()['oauth']['snapshots'] is False
        assert response.json()['xml']['export_format'] == 'xml'
        assert response.json()['csv']['export_format'] == 'csv'
        assert response.json()['json']['export_format'] == 'json'
        assert response.json()['xml']['execute_script_tags'] is None
        assert response.json()['script']['execute_script_tags'] is True
    else:
        assert response.status_code == 404
