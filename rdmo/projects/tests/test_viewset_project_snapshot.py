from pathlib import Path

import pytest

from django.conf import settings
from django.urls import reverse

from rdmo.core.constants import VALUE_TYPE_FILE

from ..models import Project, Snapshot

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

view_snapshot_permission_map = {
    'owner': [1, 2, 3, 4, 5, 12],
    'manager': [1, 3, 5, 12],
    'author': [1, 3, 5, 12],
    'guest': [1, 3, 5, 12],
    'user': [12],
    'api': [1, 2, 3, 4, 5, 12],
    'site': [1, 2, 3, 4, 5, 12],
}

snapshot_permission_map = {
    'owner': [1, 2, 3, 4, 5, 12],
    'manager': [1, 3, 5],
    'api': [1, 2, 3, 4, 5, 12],
    'site': [1, 2, 3, 4, 5, 12],
}
add_snapshot_permission_map = snapshot_permission_map
change_snapshot_permission_map = snapshot_permission_map
rollback_snapshot_permission_map = snapshot_permission_map
delete_snapshot_permission_map = snapshot_permission_map

urlnames = {
    'list': 'v1-projects:project-snapshot-list',
    'detail': 'v1-projects:project-snapshot-detail',
    'rollback': 'v1-projects:project-snapshot-rollback',
}

projects = [1, 2, 3, 4, 5, 12]
snapshots = [1, 3, 7, 4, 5, 6]
snapshots_visible = [8]

@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_list(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    response = client.get(url)

    if project_id in view_snapshot_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), list)

        if username == 'user':
            assert sorted([item['id'] for item in response.json()]) == snapshots_visible
        else:
            values_list = Snapshot.objects.filter(project_id=project_id) \
                                          .order_by('id').values_list('id', flat=True)
            assert sorted([item['id'] for item in response.json()]) == list(values_list)

    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', [('owner', 'owner'), ('guest', 'guest')])
def test_list_without_catalog(db, client, username, password):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username=username, password=password)
    url = reverse(urlnames['list'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 200


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('snapshot_id', snapshots)
def test_detail(db, client, username, password, snapshot_id):
    client.login(username=username, password=password)
    snapshot = Snapshot.objects.get(id=snapshot_id)

    url = reverse(urlnames['detail'], args=[snapshot.project_id, snapshot_id])
    response = client.get(url)

    if snapshot.project_id in view_snapshot_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), dict)
        assert response.json().get('id') == snapshot_id
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create(db, client, files, username, password, project_id):
    client.login(username=username, password=password)
    project = Project.objects.get(id=project_id)

    snapshot_count = project.snapshots.count()
    values_count = project.values.count()
    current_values_count = project.values.filter(snapshot=None).count()

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'title': 'A new snapshot',
        'description': 'Some description',
    }
    response = client.post(url, data)

    if project_id in add_snapshot_permission_map.get(username, []):
        assert response.status_code == 201
        assert isinstance(response.json(), dict)
        assert response.json().get('id') in project.snapshots.values_list('id', flat=True)
        assert project.snapshots.count() == snapshot_count + 1
        assert project.values.count() == values_count + current_values_count

        for file_value in project.values.filter(value_type=VALUE_TYPE_FILE):
            assert Path(settings.MEDIA_ROOT).joinpath(file_value.file.name).exists()
    else:
        if project_id in view_snapshot_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        assert project.snapshots.count() == snapshot_count
        assert project.values.count() == values_count


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('snapshot_id', snapshots)
def test_update(db, client, files, username, password, snapshot_id):
    client.login(username=username, password=password)
    snapshot = Snapshot.objects.get(id=snapshot_id)

    snapshot_count = snapshot.project.snapshots.count()
    values_count = snapshot.project.values.count()
    values_files = [value.file.name for value in snapshot.project.values.filter(value_type=VALUE_TYPE_FILE)]

    url = reverse(urlnames['detail'], args=[snapshot.project_id, snapshot_id])
    data = {
        'title': 'A new title',
        'description': 'A new description',
    }
    response = client.put(url, data, content_type='application/json')

    if snapshot.project_id in change_snapshot_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), dict)
        assert response.json().get('id') in snapshot.project.snapshots.values_list('id', flat=True)
    elif snapshot.project_id in view_snapshot_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404

    assert snapshot.project.snapshots.count() == snapshot_count
    assert snapshot.project.values.count() == values_count
    for file_value in values_files:
        assert Path(settings.MEDIA_ROOT).joinpath(file_value).exists()


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('snapshot_id', snapshots)
def test_rollback(db, client, files, username, password, snapshot_id):
    client.login(username=username, password=password)
    snapshot = Snapshot.objects.get(id=snapshot_id)

    snapshot_count = snapshot.project.snapshots.count()
    values_count = snapshot.project.values.count()

    # we want to keep all the snapshots before the rolled back snapshot
    snapshots_kept = sorted(
        snapshot.project.snapshots.filter(created__lt=snapshot.created).values_list('id', flat=True),
    )
    # we want to keep all the values of snapshots before the rolled back snapshot
    values_kept = sorted(
        snapshot.project.values.filter(
            snapshot__in=snapshot.project.snapshots.filter(created__lte=snapshot.created),
        ).values_list('id', flat=True),
    )
    # we want to keep all the files for values of snapshots before the rolled back snapshot
    files_kept = sorted(
        snapshot.project.values.filter(
            snapshot__in=snapshot.project.snapshots.filter(created__lte=snapshot.created),
            value_type=VALUE_TYPE_FILE,
        ).values_list('file', flat=True),
    )
    # we want to remove all the files for values of snapshots after the rolled back snapshot
    files_removed = sorted(
        snapshot.project.values.filter(
            snapshot__in=snapshot.project.snapshots.filter(created__gt=snapshot.created),
            value_type=VALUE_TYPE_FILE,
        ).values_list('file', flat=True),
    )

    url = reverse(urlnames['rollback'], args=[snapshot.project_id, snapshot_id])
    response = client.post(url)

    # chatgpt told me to refetch the project
    project = Project.objects.get(id=snapshot.project_id)

    if project.id in rollback_snapshot_permission_map.get(username, []):
        assert response.status_code == 204

        # check that we still have all the snapshots we want to keep
        assert sorted(project.snapshots.values_list('id', flat=True)) == snapshots_kept

        # check that we still have all the values we want to keep
        assert sorted(project.values.values_list('id', flat=True)) == values_kept

        # check that we still have all the files we want to keep
        for file_path in files_kept:
            assert Path(settings.MEDIA_ROOT).joinpath(file_path).exists()

        # check that we deleted the files we want to remove
        for file_path in files_removed:
            assert not Path(settings.MEDIA_ROOT).joinpath(file_path).exists()

    else:
        if project.id in view_snapshot_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        assert project.snapshots.count() == snapshot_count
        assert project.values.count() == values_count

        for file_path in files_kept + files_removed:
            assert Path(settings.MEDIA_ROOT).joinpath(file_path).exists()


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('snapshot_id', snapshots)
def test_delete(db, client, files, username, password, snapshot_id):
    client.login(username=username, password=password)
    snapshot = Snapshot.objects.get(id=snapshot_id)

    snapshot_count = snapshot.project.snapshots.count()
    values_count = snapshot.project.values.count()

    # we want to keep all the snapshots but the one to delete
    snapshots_kept = sorted(
        snapshot.project.snapshots.exclude(id=snapshot_id).values_list('id', flat=True),
    )
    # we want to keep all the values of snapshots but the values for the snapshot to delete
    values_kept = sorted(
        snapshot.project.values.exclude(snapshot_id=snapshot_id).values_list('id', flat=True),
    )
    # we want to keep all the files of values of snapshots but the ones for the snapshot to delete
    files_kept = sorted(
        snapshot.project.values.exclude(snapshot_id=snapshot_id)
                               .filter(value_type=VALUE_TYPE_FILE)
                               .values_list('file', flat=True),
    )
    # we want to remove all the files of values of the snapshot to delete
    files_removed = sorted(
        snapshot.project.values.filter(snapshot_id=snapshot_id)
                               .filter(value_type=VALUE_TYPE_FILE)
                               .values_list('file', flat=True),
    )

    url = reverse(urlnames['detail'], args=[snapshot.project_id, snapshot_id])
    response = client.delete(url)

    # chatgpt told me to refetch the project
    project = Project.objects.get(id=snapshot.project_id)

    if project.id in delete_snapshot_permission_map.get(username, []):
        assert response.status_code == 204

        # check that we still have all the other snapshots
        assert sorted(project.snapshots.values_list('id', flat=True)) == snapshots_kept

        # check that we still have all the values we want to keep
        assert sorted(project.values.values_list('id', flat=True)) == values_kept

        # check that we still have all the files we want to keep
        for file_path in files_kept:
            assert Path(settings.MEDIA_ROOT).joinpath(file_path).exists()

        # check that we deleted the files we want to remove
        for file_path in files_removed:
            assert not Path(settings.MEDIA_ROOT).joinpath(file_path).exists()

    else:
        if project.id in view_snapshot_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        assert project.snapshots.count() == snapshot_count
        assert project.values.count() == values_count

        for file_path in files_kept + files_removed:
            assert Path(settings.MEDIA_ROOT).joinpath(file_path).exists()
