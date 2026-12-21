import pytest

from django.urls import reverse

from rdmo.projects.models import Value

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

export_project_permission_map = {
    'owner': [1, 2, 3, 4, 5, 10, 12],
    'manager': [1, 3, 5, 7],
    'admin': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    'api': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    'site': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
}

projects = [1, 2, 3, 4, 5, 12]

plugin_keys = [
    'xml',
    'set',
    'script',
]

plugin_download = [
    'xml',
]

plugin_snapshot = [
    'xml',
]

# the snapshots of each project in the fixtures
project_snapshots = {
    1: [1, 7],
    2: [3],
    3: [4],
    4: [5],
    5: [6],
    12: [8],
}

urlnames = {
    'export': 'v1-projects:project-export',
    'export-snapshot': 'v1-projects:project-export-snapshot',
    'download': 'v1-projects:project-export-download',
    'download-snapshot': 'v1-projects:project-export-snapshot-download',
}


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_get(db, client, login, username, project_id, plugin_key):
    login(username)

    url = reverse(urlnames['export'], args=[project_id, plugin_key])
    response = client.get(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in export_project_permission_map.get(username, []):
        # exports which are downloaded do not implement render
        if plugin_key in plugin_download:
            assert response.status_code == 404
        else:
            assert response.status_code == 200
            assert response['content-type'] == 'application/json'
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_post(db, client, login, username, project_id, plugin_key):
    login(username)

    url = reverse(urlnames['export'], args=[project_id, plugin_key])
    response = client.post(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in export_project_permission_map.get(username, []):
        assert response.status_code == (404 if plugin_key in plugin_download else 200)
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_get_download(db, client, login, username, project_id, plugin_key):
    login(username)

    url = reverse(urlnames['download'], args=[project_id, plugin_key])
    response = client.get(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in export_project_permission_map.get(username, []):
        # only exports which implement download can be downloaded
        if plugin_key in plugin_download:
            assert response.status_code == 200
            assert response['content-type'] == 'application/xml'
        else:
            assert response.status_code == 404
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_head(db, client, login, plugin_key):
    login('owner')

    url = reverse(urlnames['export'], args=[1, plugin_key])
    response = client.head(url)

    assert response.status_code == (404 if plugin_key in plugin_download else 200)


@pytest.mark.parametrize('method', ['put', 'patch', 'delete'])
def test_method_not_allowed(db, client, login, method):
    login('owner')

    url = reverse(urlnames['export'], args=[1, 'set'])
    response = getattr(client, method)(url)

    assert response.status_code == 405


@pytest.mark.parametrize('method', ['head', 'post', 'put', 'patch', 'delete'])
def test_download_method_not_allowed(db, client, login, method):
    login('owner')

    url = reverse(urlnames['download'], args=[1, 'xml'])
    response = getattr(client, method)(url)

    assert response.status_code == 405


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_get_download_snapshot(db, client, login, username, project_id, plugin_key):
    login(username)

    snapshot_id = project_snapshots[project_id][0]

    url = reverse(urlnames['download-snapshot'], args=[project_id, snapshot_id, plugin_key])
    response = client.get(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in export_project_permission_map.get(username, []):
        if plugin_key in plugin_snapshot:
            assert response.status_code == 200
            assert response['content-type'] == 'application/xml'
        else:
            assert response.status_code == 404
    else:
        assert response.status_code == 404


def test_get_snapshot(db, client, login):
    # the xml export supports snapshots, but it is downloaded and does not implement render
    login('owner')

    url = reverse(urlnames['export-snapshot'], args=[1, 1, 'xml'])
    response = client.get(url)

    assert response.status_code == 404


@pytest.mark.parametrize('snapshot_id', [8, 999])
def test_get_download_snapshot_not_found(db, client, login, snapshot_id):
    # snapshot 8 belongs to project 12, not to project 1
    login('owner')

    url = reverse(urlnames['download-snapshot'], args=[1, snapshot_id, 'xml'])
    response = client.get(url)

    assert response.status_code == 404


def test_get_missing_file(db, client, files, login):
    login('owner')

    # remove the file of value 240 from the storage, but keep the value
    value = Value.objects.get(id=240)
    value.file.storage.delete(value.file.name)

    url = reverse(urlnames['download'], args=[1, 'xml'])
    response = client.get(url)

    assert response.status_code == 200
    assert response['content-type'] == 'application/xml'
