import pytest

from django.contrib.auth.models import Group, User
from django.contrib.sites.models import Site
from django.urls import reverse

from rdmo.questions.models import Catalog
from rdmo.tasks.models import Task
from rdmo.views.models import View

from ..models import Membership, Project, Snapshot, Value, Visibility
from .helpers.ordering import get_projects_ordered_by_last_changed
from .helpers.roles import get_project_roles

users = (
    ('owner', 'owner'),
    ('manager', 'manager'),
    ('author', 'author'),
    ('guest', 'guest'),
    ('admin', 'admin'),
    ('api', 'api'),
    ('site', 'site'),
    ('user', 'user'),
    ('anonymous', None),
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

change_project_permission_map = {
    'owner': [1, 2, 3, 4, 5, 10, 12],
    'manager': [1, 3, 5],
    'admin': [1, 2, 3, 4, 5, 10, 12],
    'api': [1, 2, 3, 4, 5, 10, 12],
    'site': [1, 2, 3, 4, 5, 10, 12],
}

delete_project_permission_map = {
    'owner': [1, 2, 3, 4, 5, 10, 12],
    'admin': [1, 2, 3, 4, 5, 10, 12],
    'api': [1, 2, 3, 4, 5, 10, 12],
    'site': [1, 2, 3, 4, 5, 10, 12],
}

urlnames = {
    'list': 'v1-projects:project-list',
    'index': 'v1-projects:project-index',
    'user': 'v1-projects:project-user',
    'detail': 'v1-projects:project-detail',
    'files': 'v1-projects:project-files',
    'hierarchy': 'v1-projects:project-hierarchy',
    'copy': 'v1-projects:project-copy',
    'overview': 'v1-projects:project-overview',
    'navigation': 'v1-projects:project-navigation',
    'options': 'v1-projects:project-options',
    'resolve': 'v1-projects:project-resolve',
    'providers': 'v1-projects:project-providers',
}

projects = [1, 2, 3, 4, 5, 12]
projects_visible = [12]
conditions = [1]

catalog_id = 1
catalog_id_not_available = 2

section_id = 1

optionset_id = 4

project_id = 1
parent_id = 3
parent_ancestors = [2, 3]

owner_id = 5
owner_projects = [1, 2, 3, 4, 5, 10, 12]

page_size = 5

site_id = 1
view_id = 1
task_id = 1


@pytest.mark.parametrize('username,password', users)
def test_list(db, client, username, password):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'])
    response = client.get(url)

    if password:
        response_data = response.json()

        assert response.status_code == 200
        assert isinstance(response_data, dict)

        if username == 'user':
            assert sorted([item['id'] for item in response.json().get('results')]) == projects_visible
        else:
            project_ids = list(
                get_projects_ordered_by_last_changed()
                .filter(id__in=view_project_permission_map.get(username, []))
                .values_list('id', flat=True),
            )
            assert response_data['count'] == len(project_ids)
            assert [item['id'] for item in response_data['results']] == project_ids[:page_size]
    else:
        assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
def test_index(db, client, username, password):
    client.login(username=username, password=password)
    response = client.get(reverse(urlnames['index']))

    if password:
        expected = Project.objects.filter(pk__in=view_project_permission_map[username]).order_by('title', 'id')
        assert response.status_code == 200
        assert response.json() == list(expected.values('id', 'title')[:page_size])
    else:
        assert response.status_code == 401


def test_index_around_project(db, client):
    client.login(username='admin', password='admin')
    ordered = list(Project.objects.order_by('title', 'id').values('id', 'title'))
    selected = ordered[page_size]

    response = client.get(reverse(urlnames['index']), {'around': selected['id']})

    assert response.status_code == 200
    assert response.json() == ordered[page_size - 2 : 2 * page_size - 2]


def test_index_around_inaccessible_project(db, client):
    client.login(username='manager', password='manager')
    url = reverse(urlnames['index'])

    response = client.get(url, {'around': parent_ancestors[0]})

    assert response.status_code == 200
    assert response.json() == client.get(url).json()


def test_index_search(db, client):
    client.login(username='owner', password='owner')
    params = {'search': 'owner'}
    response = client.get(reverse(urlnames['index']), params)
    results = client.get(reverse(urlnames['list']), {**params, 'ordering': 'title'}).json()['results']

    assert response.status_code == 200
    assert results
    assert response.json() == [{'id': project['id'], 'title': project['title']} for project in results]


@pytest.mark.parametrize('username,password', users)
def test_list_user(db, client, username, password):
    client.login(username=username, password=password)

    url = reverse(urlnames['list']) + f'?user={owner_id}'
    response = client.get(url)
    response_data = response.json()

    if password:
        assert response.status_code == 200
        assert isinstance(response_data, dict)

        if username == 'user':
            # only the visible project
            project_ids = list(
                get_projects_ordered_by_last_changed().filter(id__in=[12]).values_list('id', flat=True),
            )

            assert [item['id'] for item in response_data['results']] == project_ids
        elif username in ['manager', 'author', 'guest']:
            # only memberships and visible
            project_ids = list(
                get_projects_ordered_by_last_changed().filter(id__in=[1, 3, 5, 12]).values_list('id', flat=True),
            )

            assert [item['id'] for item in response_data['results']] == project_ids
        else:
            project_ids = list(
                get_projects_ordered_by_last_changed().filter(id__in=owner_projects).values_list('id', flat=True),
            )

            assert response_data['count'] == len(project_ids)
            assert [item['id'] for item in response_data['results']] == project_ids[:page_size]
    else:
        assert response.status_code == 401


def test_list_multisite(db, client, settings):
    settings.MULTISITE = True
    client.login(username='example-manager', password='example-manager')

    # create a project on site 2, which is visible on site 1
    project = Project.objects.create(title='foo.example.com project', site=Site.objects.get(id=2))
    visibility = Visibility.objects.create(project=project)
    visibility.sites.add(Site.objects.get(id=1))

    url = reverse(urlnames['list'])
    response = client.get(url)
    response_data = response.json()

    assert response.status_code == 200
    assert project.id == response_data['results'][0]['id']
    assert response_data['count'] == len(view_project_permission_map['site']) + 1


@pytest.mark.parametrize('username,password', users)
def test_user(db, client, username, password):
    client.login(username=username, password=password)

    url = reverse(urlnames['user'])
    response = client.get(url)

    if password:
        response_data = response.json()

        assert response.status_code == 200
        assert isinstance(response_data, dict)

        if username in ['admin', 'site', 'api', 'user']:
            assert sorted([item['id'] for item in response.json().get('results')]) == projects_visible
        else:
            project_ids = list(
                get_projects_ordered_by_last_changed()
                .filter(id__in=view_project_permission_map.get(username, []))
                .values_list('id', flat=True),
            )

            assert response_data['count'] == len(project_ids)
            assert [item['id'] for item in response_data['results']] == project_ids[:page_size]
    else:
        assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_detail(db, client, username, password, project_id):
    client.login(username=username, password=password)
    project = Project.objects.get(pk=project_id)
    project_ancestors = project.get_ancestors()

    current_role, highest_role = get_project_roles(project, project_ancestors, username)

    url = reverse(urlnames['detail'], args=[project_id])
    response = client.get(url)
    response_data = response.json()

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert response_data.get('id') == project_id

        if current_role:
            assert response_data['current_role']['role'] == current_role
        else:
            assert response_data['current_role'] is None

        if highest_role:
            assert response_data['highest_role']['role'] == highest_role
        else:
            assert response_data['highest_role'] is None

        assert [p['id'] for p in response_data['ancestors']] == [p.id for p in project_ancestors] + [project_id]

    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('username,password', [('owner', 'owner'), ('guest', 'guest')])
def test_detail_without_catalog(db, client, username, password):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username=username, password=password)
    url = reverse(urlnames['detail'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 200


@pytest.mark.parametrize('username,password', users)
def test_create(db, client, username, password):
    client.login(username=username, password=password)

    project_count = Project.objects.count()

    url = reverse(urlnames['list'])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id,
    }
    response = client.post(url, data)
    response_data = response.json()

    if password:
        assert response.status_code == 201
        assert Project.objects.count() == project_count + 1
        assert Project.objects.get(id=response_data['id'])

        assert response_data['title'] == data['title']
        assert response_data['description'] == data['description']
        assert response_data['catalog'] == data['catalog']
        assert response_data['current_role']['role'] == 'owner'
        assert response_data['highest_role']['role'] == 'owner'
        assert response_data['ancestors'] == [
            {
                'id': response_data['id'],
                'title': data['title'],
            },
        ]
    else:
        assert response.status_code == 401
        assert Project.objects.count() == project_count


def test_create_restricted(db, client, settings):
    settings.PROJECT_CREATE_RESTRICTED = True
    settings.PROJECT_CREATE_GROUPS = ['projects']

    group = Group.objects.create(name='projects')
    user = User.objects.get(username='user')
    user.groups.add(group)

    client.login(username='user', password='user')

    url = reverse(urlnames['list'])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id,
    }
    response = client.post(url, data)

    assert response.status_code == 201


def test_create_forbidden(db, client, settings):
    settings.PROJECT_CREATE_RESTRICTED = True

    client.login(username='user', password='user')

    url = reverse(urlnames['list'])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id,
    }
    response = client.post(url, data)

    assert response.status_code == 403


def test_create_catalog_missing(db, client):
    client.login(username='user', password='user')

    url = reverse(urlnames['list'])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
    }
    response = client.post(url, data)

    assert response.status_code == 400


def test_create_catalog_not_available(db, client):
    client.login(username='user', password='user')

    url = reverse(urlnames['list'])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id_not_available,
    }
    response = client.post(url, data)

    assert response.status_code == 400


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_parent(db, client, username, password, project_id):
    client.login(username=username, password=password)
    project_ancestors = Project.objects.get(id=project_id).get_ancestors().values_list('id', flat=True)

    url = reverse(urlnames['list'])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id,
        'parent': project_id,
    }
    response = client.post(url, data)
    response_data = response.json()

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 201
        assert isinstance(response.json(), dict)
        assert Project.objects.get(id=response_data['id'])
        assert response_data['parent'] == project_id
        assert [p['id'] for p in response_data['ancestors']] == [*project_ancestors, project_id, response_data['id']]
    else:
        if password:
            assert response.status_code == 400
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_tasks(db, client, username, password, project_id):
    client.login(username=username, password=password)

    task = Task.objects.get(id=task_id)
    task.available = False
    task.save()

    url = reverse(urlnames['list'])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id,
    }
    response = client.post(url, data)

    if password:
        assert response.status_code == 201

        project = Project.objects.get(id=response.json().get('id'))

        if username in ('admin', 'api'):
            available_tasks = Task.objects.filter(sites=site_id)
        else:
            available_tasks = Task.objects.filter(sites=site_id).exclude(id=task_id)

        assert {t.id for t in available_tasks} == {t.id for t in project.tasks.all()}

        # the issues for the tasks are created with the project
        assert {i.task_id for i in project.issues.all()} == {t.id for t in project.tasks.all()}
    else:
        assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_views(db, client, username, password, project_id):
    client.login(username=username, password=password)

    view = View.objects.get(id=view_id)
    view.available = False
    view.save()

    url = reverse(urlnames['list'])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id,
    }
    response = client.post(url, data)

    if password:
        assert response.status_code == 201

        project = Project.objects.get(id=response.json().get('id'))

        if username in ('admin', 'api'):
            available_views = View.objects.filter(sites=site_id)
        else:
            available_views = View.objects.filter(sites=site_id, available=True)

        assert {v.id for v in available_views} == {v.id for v in project.views.all()}
    else:
        assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_copy(db, files, client, username, password, project_id):
    client.login(username=username, password=password)

    project_count = Project.objects.count()
    snapshot_count = Snapshot.objects.count()
    value_count = Value.objects.count()

    project = Project.objects.get(id=project_id)
    project_snapshots_count = project.snapshots.count()
    project_values_count = project.values.count()

    url = reverse(urlnames['copy'], args=[project_id])
    data = {
        'title': 'New title',
        'description': project.description,
        'catalog': project.catalog.id,
        'tasks': [2],  # will be ignored but should not crash
        'views': [2],  # will be ignored but should not crash
    }
    response = client.post(url, data, content_type='application/json')

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 201

        for key, value in response.json().items():
            if key in ['title', 'description', 'catalog']:
                assert value == data[key]

        assert Project.objects.count() == project_count + 1
        assert Snapshot.objects.count() == snapshot_count + project_snapshots_count
        assert Value.objects.count() == value_count + project_values_count

        # the issues for the tasks are created with the copy
        project_copy = Project.objects.get(id=response.json()['id'])
        assert {i.task_id for i in project_copy.issues.all()} == {t.id for t in project_copy.tasks.all()}
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401

        assert Project.objects.count() == project_count
        assert Value.objects.count() == value_count


def test_copy_restricted(db, files, client, settings):
    settings.PROJECT_CREATE_RESTRICTED = True
    settings.PROJECT_CREATE_GROUPS = ['projects']

    group = Group.objects.create(name='projects')
    user = User.objects.get(username='user')
    user.groups.add(group)

    Membership.objects.create(user=user, project_id=project_id, role='guest')

    client.login(username='user', password='user')

    url = reverse(urlnames['copy'], args=[project_id])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id,
    }
    response = client.post(url, data, content_type='application/json')

    assert response.status_code == 201


def test_copy_forbidden(db, client, settings):
    settings.PROJECT_CREATE_RESTRICTED = True

    user = User.objects.get(username='user')

    Membership.objects.create(user=user, project_id=project_id, role='guest')

    client.login(username='user', password='user')

    url = reverse(urlnames['copy'], args=[project_id])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id,
    }
    response = client.post(url, data)

    assert response.status_code == 403


def test_copy_catalog_missing(db, client):
    client.login(username='guest', password='guest')

    url = reverse(urlnames['copy'], args=[project_id])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
    }
    response = client.post(url, data)

    assert response.status_code == 400


def test_copy_catalog_not_available(db, client):
    client.login(username='guest', password='guest')

    url = reverse(urlnames['copy'], args=[project_id])
    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'description': 'At vero eos et accusam et justo duo dolores et ea rebum.',
        'catalog': catalog_id_not_available,
    }
    response = client.post(url, data)

    assert response.status_code == 400


@pytest.mark.parametrize('project_id', projects)
def test_copy_parent(db, files, client, project_id):
    client.login(username='owner', password='owner')
    project = Project.objects.get(pk=project_id)

    url = reverse(urlnames['copy'], args=[project_id])
    data = {
        'title': 'New title',
        'description': project.description,
        'catalog': project.catalog.id,
        'parent': parent_id,
    }
    response = client.post(url, data, content_type='application/json')
    response_data = response.json()

    assert response.status_code == 201
    assert response_data['parent'] == parent_id
    assert [p['id'] for p in response_data['ancestors']] == [*parent_ancestors, response_data['id']]


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_update(db, client, username, password, project_id):
    client.login(username=username, password=password)
    project = Project.objects.get(pk=project_id)
    project_ancestors = project.get_ancestors()

    current_role, highest_role = get_project_roles(project, project_ancestors, username)

    url = reverse(urlnames['detail'], args=[project_id])
    data = {
        'title': 'New title',
        'description': project.description,
        'catalog': project.catalog.id,
    }
    response = client.put(url, data, content_type='application/json')
    response_data = response.json()

    if project_id in change_project_permission_map.get(username, []):
        assert response.status_code == 200

        assert response_data['title'] == data['title']
        assert response_data['description'] == data['description']
        assert response_data['catalog'] == data['catalog']

        if current_role:
            assert response_data['current_role']['role'] == current_role
        else:
            assert response_data['current_role'] is None

        if highest_role:
            assert response_data['highest_role']['role'] == highest_role
        else:
            assert response_data['highest_role'] is None

        assert [p['id'] for p in response_data['ancestors']] == [p.id for p in project_ancestors] + [project_id]

    else:
        if project_id in view_project_permission_map.get(username, []):
            assert response.status_code == 403
        elif password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401

        assert Project.objects.get(id=project_id).title == project.title
        assert Project.objects.get(id=project_id).description == project.description


def test_update_site_read_only(db, client):
    client.login(username='owner', password='owner')
    project = Project.objects.get(pk=project_id)

    url = reverse(urlnames['detail'], args=[project_id])
    data = {
        'title': project.title,
        'catalog': project.catalog.id,
        'site': 2,
    }
    response = client.put(url, data, content_type='application/json')

    assert response.status_code == 200
    assert response.json()['site'] == site_id
    assert Project.objects.get(pk=project_id).site_id == site_id


@pytest.mark.parametrize('stale_progress', [False, True])
def test_update_replacement_catalog(db, client, stale_progress):
    project = Project.objects.get(pk=1)
    original_ids = set(project.values.values_list('id', flat=True))
    client.login(username='owner', password='owner')
    progress_url = reverse('v1-projects:project-progress', args=[project.pk])
    response = client.post(progress_url)
    assert response.status_code == 200
    original_progress = response.json()
    assert 0 < original_progress['count'] <= original_progress['total']

    project.catalog.delete()
    project.refresh_from_db()
    assert project.catalog_id is None
    assert project.progress_count is None
    assert project.progress_total is None

    if stale_progress:
        # Simulate a project whose catalog was deleted before cache invalidation was added.
        Project.objects.filter(pk=project.pk).update(
            progress_count=original_progress['count'],
            progress_total=original_progress['total'],
        )

    response = client.get(progress_url)
    assert response.status_code == 200
    assert response.json() == {}

    catalog = Catalog.objects.get(uri_path='catalog2')
    catalog.available = True
    catalog.save(update_fields=('available',))
    response = client.patch(
        reverse(urlnames['detail'], args=[project.pk]),
        {'catalog': catalog.pk},
        content_type='application/json',
    )
    assert response.status_code == 200
    project.refresh_from_db()
    assert project.catalog_id == catalog.pk
    assert project.progress_count is None
    assert project.progress_total is None
    assert set(project.values.values_list('id', flat=True)) == original_ids

    response = client.get(reverse('v1-projects:project-answers', args=[project.pk]))
    assert response.status_code == 200
    assert 'This project has no catalogue.' not in response.json()['html']

    response = client.get(progress_url)
    assert response.status_code == 200
    assert response.json() == {'count': 0, 'total': 0, 'ratio': 0}


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_update_parent(db, client, username, password, project_id):
    client.login(username=username, password=password)
    project = Project.objects.get(pk=project_id)

    url = reverse(urlnames['detail'], args=[project_id])
    data = {
        'title': 'New title',
        'description': project.description,
        'catalog': project.catalog.id,
        'parent': parent_id,
    }
    response = client.put(url, data, content_type='application/json')
    response_data = response.json()

    if project_id in change_project_permission_map.get(username, []):
        if parent_id in view_project_permission_map.get(username, []):
            if project_id in parent_ancestors:
                assert response.status_code == 400
                assert Project.objects.get(pk=project_id).parent == project.parent
            else:
                assert response.status_code == 200
                assert Project.objects.get(pk=project_id).parent_id == parent_id
                assert [p['id'] for p in response_data['ancestors']] == [*parent_ancestors, project_id]
        else:
            assert response.status_code == 404
            assert Project.objects.get(pk=project_id).parent == project.parent
    else:
        if project_id in view_project_permission_map.get(username, []):
            assert response.status_code == 403
        elif password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401

        assert Project.objects.get(pk=project_id).parent == project.parent


def test_update_parent_inherited_access_lost(db, client):
    # the user can only access project 5 as owner of its parent 3
    Membership.objects.create(project_id=3, user=User.objects.get(username='user'), role='owner')

    client.login(username='user', password='user')
    url = reverse(urlnames['detail'], args=[5])
    assert client.get(url).status_code == 200

    response = client.patch(url, {'parent': None}, content_type='application/json')
    assert response.status_code == 204
    assert Project.objects.get(pk=5).parent is None

    # the user can not access the project anymore
    assert client.get(url).status_code == 404


def test_update_parent_inherited_access_kept(db, client):
    # the user can access project 5 as owner of its parent 3, and is also owner of project 1, which has no children
    user = User.objects.get(username='user')
    Membership.objects.create(project_id=3, user=user, role='owner')
    Membership.objects.create(project_id=1, user=user, role='owner')

    client.login(username='user', password='user')
    url = reverse(urlnames['detail'], args=[5])
    response = client.patch(url, {'parent': 1}, content_type='application/json')
    assert response.status_code == 200
    assert Project.objects.get(pk=5).parent_id == 1

    response_data = response.json()
    assert [p['id'] for p in response_data['ancestors']] == [1, 5]
    assert response_data['highest_role']['role'] == 'owner'
    assert response_data['highest_role']['project_id'] == 1


def test_update_parent_direct_access(db, client):
    # the owner is also a direct member of project 5
    client.login(username='owner', password='owner')
    url = reverse(urlnames['detail'], args=[5])
    response = client.patch(url, {'parent': None}, content_type='application/json')
    assert response.status_code == 200
    assert response.json()['parent'] is None
    assert Project.objects.get(pk=5).parent is None


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_delete(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['detail'], args=[project_id])
    response = client.delete(url)

    if project_id in delete_project_permission_map.get(username, []):
        assert response.status_code == 204
        assert Project.objects.filter(id=project_id).first() is None
    else:
        if project_id in view_project_permission_map.get(username, []):
            assert response.status_code == 403
        elif password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401

        assert Project.objects.filter(id=project_id).first()


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('condition_id', conditions)
def test_overview(db, client, username, password, project_id, condition_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['overview'], args=[project_id])
    response = client.get(url)

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), dict)
        assert response.json().get('id') == project_id
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_navigation(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['navigation'], args=[project_id])
    response = client.get(url)

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_navigation_section(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['navigation'], args=[project_id]) + f'{section_id}/'
    response = client.get(url)

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


def test_navigation_without_sections(db, client):
    from rdmo.questions.models.section import Section

    project_id = 1
    username = 'owner'
    Section.objects.all().delete()

    client.login(username=username, password=username)

    url = reverse(urlnames['navigation'], args=[project_id])
    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == []


def test_navigation_without_pages(db, client):
    from rdmo.questions.models.page import Page

    project_id = 1
    username = 'owner'
    Page.objects.all().delete()

    client.login(username=username, password=username)

    url = reverse(urlnames['navigation'], args=[project_id])
    response = client.get(url)
    response_data = response.json()

    assert response.status_code == 200
    for data in response_data:
        assert data['count'] == 0
        assert data['first'] is None


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('condition_id', conditions)
def test_resolve(db, client, username, password, project_id, condition_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['resolve'], args=[project_id]) + f'?condition={condition_id}'
    response = client.get(url)

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), dict)
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('condition_id', conditions)
def test_resolve_post(db, client, username, password, project_id, condition_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['resolve'], args=[project_id])
    data = [
        {
            'set_prefix': '',
            'set_index': 0,
            'element_type': 'conditions',
            'element_id': condition_id,
        }
    ]
    response = client.post(url, data, content_type='application/json')

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
def test_options(db, client, username, password):
    client.login(username=username, password=password)

    url = reverse(urlnames['options'], args=[project_id]) + f'?optionset={optionset_id}'
    response = client.get(url)

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), list)

        for item in response.json():
            assert item['text_and_help'] == '{text} [{help}]'.format(**item)
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


def test_options_without_catalog(db, client):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username='owner', password='owner')
    url = reverse(urlnames['options'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 409
    assert response.json() == {'detail': 'This project has no catalogue.'}
    assert 'done' not in response.json()


def test_options_text_and_help(db, client, mocker):
    mocker.patch(
        'plugins.options.providers.SimpleProvider.get_options',
        return_value=[
            {
                'id': 'simple_1',
                'text': 'Simple answer 1',
            },
        ],
    )

    client.login(username='author', password='author')

    url = reverse(urlnames['options'], args=[project_id]) + f'?optionset={optionset_id}'
    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == [
        {
            'id': 'simple_1',
            'text': 'Simple answer 1',
            'text_and_help': 'Simple answer 1',
        },
    ]


@pytest.mark.parametrize('username,password', users)
def test_providers(db, client, username, password):
    client.login(username=username, password=password)

    url = reverse(urlnames['providers'])
    response = client.get(url)

    if password:
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()['oauth']['add_label']
        assert response.json()['oauth']['description']
    else:
        assert response.status_code == 401


@pytest.mark.parametrize('username,password', [('owner', 'owner'), ('guest', 'guest')])
def test_hierarchy_without_catalog(db, client, username, password):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username=username, password=password)
    url = reverse(urlnames['hierarchy'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 200


@pytest.mark.parametrize('username,password', [('owner', 'owner'), ('guest', 'guest')])
def test_files_without_catalog(db, client, username, password):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username=username, password=password)
    url = reverse(urlnames['files'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 200
