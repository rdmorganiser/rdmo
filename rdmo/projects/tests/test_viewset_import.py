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

# the projects, which have a parent project, which can be viewed by the user
# (the manager, author and guest are members of project 3, but not of its parent project 2)
parent_project_permission_map = {
    'owner': [3, 4, 5],
    'manager': [5],
    'author': [5],
    'guest': [5],
    'admin': [3, 4, 5],
    'api': [3, 4, 5],
    'site': [3, 4, 5],
}

projects = [1, 2, 3, 4, 5, 12]

urlnames = {
    'create-list': 'v1-projects:project-create-imports',
    'update-list': 'v1-projects:project-update-imports',
}

plugin_keys = [
    'xml',
    'parent',
    'set',
    'url',
    'oauth',
]


@pytest.mark.parametrize('username', users)
def test_create_list(db, client, login, username):
    login(username)

    url = reverse(urlnames['create-list'])
    response = client.get(url)

    if username == 'anonymous':
        assert response.status_code == 401
    else:
        assert response.status_code == 200
        assert list(response.json().keys()) == plugin_keys

        assert response.json()['xml']['label']
        assert response.json()['xml']['description']
        assert response.json()['xml']['create'] is True
        assert response.json()['xml']['update'] is True
        assert response.json()['set']['create'] is False
        assert response.json()['set']['update'] is True
        assert response.json()['parent']['create'] is False
        assert response.json()['parent']['update'] is False
        assert response.json()['xml']['upload'] is True
        assert response.json()['xml']['accept'] == {
            'application/xml': ['.xml'],
            'text/xml': ['.xml'],
        }


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
def test_update_list(db, client, login, username, project_id):
    login(username)

    url = reverse(urlnames['update-list'], args=[project_id])
    response = client.get(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert list(response.json().keys()) == plugin_keys

        # the plugins with update = True are always listed as available
        assert response.json()['xml']['update'] is True
        assert response.json()['set']['update'] is True

        # the parent import is only available for projects with a parent, which the user can view
        has_parent = project_id in parent_project_permission_map.get(username, [])
        assert response.json()['parent']['update'] is has_parent
    else:
        assert response.status_code == 404
