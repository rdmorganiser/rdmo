import pytest

from django.urls import reverse

from rdmo.projects.models import Project, Value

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

import_project_permission_map = {
    'owner': [1, 2, 3, 4, 5, 10, 12],
    'manager': [1, 3, 5],
    'admin': [1, 2, 3, 4, 5, 10, 11, 12],
    'api': [1, 2, 3, 4, 5, 10, 11, 12],
    'site': [1, 2, 3, 4, 5, 10, 11, 12],
}

# the ancestors of the projects, which can be viewed by the user, the manager is
# a member of project 3, but not of its parent project 2
ancestors_map = {
    'owner': {3: [2], 4: [2], 5: [3, 2]},
    'manager': {5: [3]},
    'admin': {3: [2], 4: [2], 5: [3, 2]},
    'api': {3: [2], 4: [2], 5: [3, 2]},
    'site': {3: [2], 4: [2], 5: [3, 2]},
}

projects = [1, 2, 3, 4, 5]

urlnames = {
    'create-import': 'v1-projects:project-create-import',
    'import': 'v1-projects:project-update-import',
}

session_key = 'project_imports.parent.ancestor'


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
def test_parent_get(db, client, login, username, project_id):
    login(username)

    url = reverse(urlnames['import'], args=[project_id, 'parent'])
    response = client.get(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif (
        project_id in import_project_permission_map.get(username, [])
        and ancestors_map.get(username, {}).get(project_id)
    ):
        assert response.status_code == 200

        # the form contains a radio button for each ancestor
        html = response.json()['html']
        ancestors = ancestors_map[username][project_id]
        assert html.count('type="radio"') == len(ancestors)
        for ancestor_id in ancestors:
            assert f'value="{ancestor_id}"' in html
    else:
        # the import is not available for projects without a (visible) parent
        assert response.status_code == 404


def test_parent_get_create(db, client, login):
    login('owner')

    url = reverse(urlnames['create-import'], args=['parent'])
    response = client.get(url)

    assert response.status_code == 404


@pytest.mark.parametrize('ancestor_id', [3, 2])
def test_parent_get_ancestor(db, client, login, ancestor_id):
    login('owner')

    url = reverse(urlnames['import'], args=[5, 'parent'])
    response = client.get(url, {'ancestor': ancestor_id})

    assert response.status_code == 200
    assert client.session[session_key] == ancestor_id

    # the preview is shown directly
    data = response.json()
    assert data['file_name'] == Project.objects.get(id=ancestor_id).title
    assert 'values' in data


@pytest.mark.parametrize('ancestor_id', ['', '1', '4', 'foo'])
def test_parent_get_ancestor_invalid(db, client, login, ancestor_id):
    login('owner')

    url = reverse(urlnames['import'], args=[3, 'parent'])
    response = client.get(url, {'ancestor': ancestor_id})

    # the form is shown with errors
    assert response.status_code == 200
    assert 'html' in response.json()
    assert session_key not in client.session


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
def test_parent_get_ancestor_permissions(db, client, login, username, project_id):
    login(username)

    # use the parent of the project as ancestor, like after the project was created with a parent,
    # projects without a parent use project 2, which is never an ancestor of them
    ancestor_id = Project.objects.get(id=project_id).parent_id or 2

    url = reverse(urlnames['import'], args=[project_id, 'parent'])
    response = client.get(url, {'ancestor': ancestor_id})

    if username == 'anonymous':
        assert response.status_code == 401
        assert session_key not in client.session
    elif (
        project_id in import_project_permission_map.get(username, [])
        and ancestor_id in ancestors_map.get(username, {}).get(project_id, [])
    ):
        # the preview is shown directly
        assert response.status_code == 200
        assert response.json()['file_name'] == Project.objects.get(id=ancestor_id).title
        assert client.session[session_key] == ancestor_id
    else:
        # the import is not available for projects without a (visible) parent
        assert response.status_code == 404
        assert session_key not in client.session


def test_parent_get_ancestor_not_visible(db, client, login):
    login('manager')  # the manager is a member of project 5 and its parent 3, but not of project 2

    url = reverse(urlnames['import'], args=[5, 'parent'])
    response = client.get(url, {'ancestor': 2})

    # the import is available (project 3 is visible), but project 2 is no valid choice
    assert response.status_code == 200
    assert 'html' in response.json()
    assert session_key not in client.session


@pytest.mark.parametrize('ancestor_id,current_id', [(3, 249), (2, 249)])
def test_parent_post_form(db, client, login, ancestor_id, current_id):
    login('owner')

    Value.objects.filter(project_id=ancestor_id, snapshot=None).update(text='Imported from the ancestor')

    url = reverse(urlnames['import'], args=[5, 'parent'])
    response = client.post(url, {'ancestor': ancestor_id})

    assert response.status_code == 200
    assert client.session[session_key] == ancestor_id

    data = response.json()
    assert data['file_name'] == Project.objects.get(id=ancestor_id).title

    # title, description and catalog are kept
    assert data['changed'] == {'title': False, 'description': False, 'catalog': False}

    # the value of the ancestor is matched to the value of the project
    assert len(data['values']) == 1
    assert data['values'][0]['text'] == 'Imported from the ancestor'
    assert data['values'][0]['current']['id'] == current_id
    assert data['values'][0]['changed'] is True


@pytest.mark.parametrize('ancestor_id', [None, '', '1', '4', 'foo'])
def test_parent_post_form_invalid(db, client, login, ancestor_id):
    login('owner')

    url = reverse(urlnames['import'], args=[3, 'parent'])
    data = {} if ancestor_id is None else {'ancestor': ancestor_id}
    response = client.post(url, data)

    assert response.status_code == 200
    assert 'html' in response.json()
    assert session_key not in client.session


def test_parent_post_form_not_visible(db, client, login):
    login('manager')  # the manager is no member of the parent project 2 of project 3

    url = reverse(urlnames['import'], args=[3, 'parent'])
    response = client.post(url, {'ancestor': 2})

    assert response.status_code == 404
    assert session_key not in client.session


def test_parent_post_preview(db, client, login):
    login('owner')
    session = client.session
    session[session_key] = 2
    session.save()

    Value.objects.filter(id=242).update(text='Imported from the parent')

    project = Project.objects.get(id=3)
    title, catalog_id = project.title, project.catalog_id
    value_count = project.values.count()

    url = reverse(urlnames['import'], args=[3, 'parent'])
    response = client.post(url, {'import': '', 'fields': ['values.0']})

    assert response.status_code == 200
    assert response.json() == {'success': True}
    assert session_key not in client.session

    project.refresh_from_db()
    assert project.title == title
    assert project.catalog_id == catalog_id
    assert project.values.count() == value_count
    assert Value.objects.get(id=247).text == 'Imported from the parent'

    # the parent is not changed
    assert Value.objects.filter(project_id=2).count() == 2


def test_parent_post_preview_not_included(db, client, login):
    login('owner')
    session = client.session
    session[session_key] = 2
    session.save()

    Value.objects.filter(id=242).update(text='Imported from the parent')

    url = reverse(urlnames['import'], args=[3, 'parent'])
    response = client.post(url, {'import': '', 'fields': []})

    assert response.status_code == 200
    assert response.json() == {'success': True}
    assert Value.objects.get(id=247).text != 'Imported from the parent'


def test_parent_post_preview_no_session(db, client, login):
    login('owner')

    url = reverse(urlnames['import'], args=[3, 'parent'])
    response = client.post(url, {'import': '', 'fields': ['values.0']})

    assert response.status_code == 404


def test_parent_post_preview_no_ancestor(db, client, login):
    login('owner')
    session = client.session
    session[session_key] = 1  # project 1 is not an ancestor of project 3
    session.save()

    url = reverse(urlnames['import'], args=[3, 'parent'])
    response = client.post(url, {'import': '', 'fields': ['values.0']})

    assert response.status_code == 404


def test_parent_post_cancel(db, client, login):
    login('owner')
    session = client.session
    session[session_key] = 2
    session.save()

    url = reverse(urlnames['import'], args=[3, 'parent'])
    response = client.post(url, {'cancel': 'cancel'})

    assert response.status_code == 200
    assert response.json() == {'cancel': True}
    assert session_key not in client.session
