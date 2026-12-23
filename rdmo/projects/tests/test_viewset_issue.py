import pytest

from django.urls import reverse

from rdmo.questions.models import Catalog

from ..models import Issue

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

view_issue_permission_map = {
    'owner': [1, 2, 3, 4, 5, 10, 12],
    'manager': [1, 3, 5, 12],
    'author': [1, 3, 5, 12],
    'guest': [1, 3, 5, 12],
    'api': [1, 2, 3, 4, 5, 10, 11, 12],
    'site': [1, 2, 3, 4, 5, 10, 11, 12],
}

urlnames = {
    'list': 'v1-projects:issue-list',
    'detail': 'v1-projects:issue-detail',
}

projects = [1, 2, 3, 4, 5, 10]
issues = [1, 2, 3, 4]
issues_visible = [8, 9, 21, 33, 55, 67, 79]

site_id = 1
project_id = 1
project_count = 4

issue_status = ('open', 'in_progress', 'closed')


@pytest.mark.parametrize('username,password', users)
def test_list(db, client, username, password):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'])
    response = client.get(url)

    if password:
        assert response.status_code == 200
        response_items = response.json()
        assert isinstance(response_items, list)

        if username == 'user':
            assert sorted([item['id'] for item in response_items]) == issues_visible
        else:
            values_list = (
                Issue.objects.filter(project__in=view_issue_permission_map.get(username, []))
                .order_by('id')
                .values_list('id', flat=True)
            )
            assert sorted([item['id'] for item in response_items]) == list(values_list)

        assert all(isinstance(item['active'], bool) for item in response_items)
        assert all(isinstance(item['resolve'], bool) for item in response_items)
        assert all(isinstance(item['dates'], list) for item in response_items)
    else:
        assert response.status_code == 401


def test_list_filter_active(db, client):
    # the task of this issue is not used for the project anymore
    issue = Issue.objects.get(id=10)
    issue.task.catalogs.set([Catalog.objects.get(id=2)])

    client.login(username='owner', password='owner')
    url = reverse(urlnames['list'])

    response = client.get(url)
    assert response.status_code == 200
    issue_ids = {item['id'] for item in response.json()}
    assert issue.id in issue_ids

    response = client.get(url, {'active': 'true'})
    assert response.status_code == 200
    active_ids = {item['id'] for item in response.json()}
    assert issue.id not in active_ids
    assert all(item['active'] for item in response.json())

    response = client.get(url, {'active': 'false'})
    assert response.status_code == 200
    inactive_ids = {item['id'] for item in response.json()}
    assert issue.id in inactive_ids
    assert not any(item['active'] for item in response.json())

    assert active_ids | inactive_ids == issue_ids
    assert not active_ids & inactive_ids


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('issue_id', issues)
def test_detail(db, client, username, password, issue_id):
    client.login(username=username, password=password)
    issue = Issue.objects.get(id=issue_id)

    url = reverse(urlnames['detail'], args=[issue_id])
    response = client.get(url)

    if issue.project.id in view_issue_permission_map.get(username, []):
        assert response.status_code == 200
        response_data = response.json()
        assert isinstance(response_data, dict)
        assert response_data['id'] == issue_id
        assert isinstance(response_data['active'], bool)
        assert isinstance(response_data['resolve'], bool)
        assert isinstance(response_data['dates'], list)
    elif password:
        assert response.status_code == 404
    else:
        assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
def test_create(db, client, username, password):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'])
    response = client.post(url)

    if password:
        assert response.status_code == 405
    else:
        assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('issue_id', issues)
def test_update(db, client, username, password, issue_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['detail'], args=[issue_id])
    data = {}
    response = client.put(url, data, content_type='application/json')

    if password:
        assert response.status_code == 405
    else:
        assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('issue_id', issues)
def test_delete(db, client, username, password, issue_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['detail'], args=[issue_id])
    response = client.delete(url)

    if password:
        assert response.status_code == 405
    else:
        assert response.status_code == 401
