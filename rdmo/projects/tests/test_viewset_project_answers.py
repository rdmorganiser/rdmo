import pytest

from django.urls import reverse

from rdmo.core.constants import VALUE_TYPE_FILE

from ..models import Project, Snapshot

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

projects = [1, 2, 3, 4, 5, 12]

snapshots = [1, 3]

export_formats = ['html']

urlnames = {
    'answers': 'v1-projects:project-answers',
    'answers-snapshot': 'v1-projects:project-answers-snapshot',
    'answers-export': 'v1-projects:project-answers-export',
    'answers-export-snapshot': 'v1-projects:project-answers-export-snapshot',
}


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_view(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['answers'], args=[project_id])
    response = client.get(url)

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), dict)
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('username,password', [('owner', 'owner'), ('guest', 'guest')])
def test_view_without_catalog(db, client, username, password):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username=username, password=password)
    url = reverse(urlnames['answers'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 200


@pytest.mark.parametrize('username,password', [('user', 'user'), ('anonymous', None)])
def test_view_without_catalog_forbidden(db, client, username, password):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username=username, password=password)
    url = reverse(urlnames['answers'], args=[project.pk])
    response = client.get(url)

    if password:
        assert response.status_code == 404
    else:
        assert response.status_code == 401


def test_delete_preserves_project_answers(db, client):
    project = Project.objects.get(pk=1)
    original_values = list(project.values.order_by('id').values())
    assert original_values
    assert project.values.filter(snapshot__isnull=False).exists()

    client.login(username='admin', password='admin')
    response = client.delete(reverse('v1-questions:catalog-detail', args=[project.catalog_id]))
    assert response.status_code == 204

    project.refresh_from_db()
    assert project.catalog_id is None
    assert list(project.values.order_by('id').values()) == original_values

    client.login(username='owner', password='owner')
    response = client.get(reverse(urlnames['answers'], args=[project.pk]))
    assert response.status_code == 200
    assert 'This project has no catalogue.' in response.json()['html']


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('snapshot_id', snapshots)
def test_view_snapshot(db, client, username, password, snapshot_id):
    client.login(username=username, password=password)
    snapshot = Snapshot.objects.get(pk=snapshot_id)

    url = reverse(urlnames['answers-snapshot'], args=[snapshot.project.id, snapshot_id])
    response = client.get(url)

    if snapshot.project.id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert isinstance(response.json(), dict)
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('snapshot_id', [None, 1])
def test_view_without_catalog_attachments(db, client, snapshot_id):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username='owner', password='owner')
    urlname = 'answers-snapshot' if snapshot_id is not None else 'answers'
    args = [project.pk, snapshot_id] if snapshot_id is not None else [project.pk]

    response = client.get(reverse(urlnames[urlname], args=args))
    assert response.status_code == 200
    data = response.json()
    assert 'This project has no catalogue.' in data['html']
    assert {attachment['id'] for attachment in data['attachments']} == set(
        project.values.filter(snapshot_id=snapshot_id, value_type=VALUE_TYPE_FILE).values_list('id', flat=True),
    )


@pytest.mark.parametrize('unavailable_on_site', [False, True])
def test_view_unavailable_catalog(db, client, unavailable_on_site, settings):
    project = Project.objects.get(pk=1)
    catalog = project.catalog
    if unavailable_on_site:
        settings.MULTISITE = True
        catalog.sites.clear()
    else:
        catalog.available = False
        catalog.save()
    client.login(username='owner', password='owner')
    url = reverse(urlnames['answers'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 200
    assert 'This project has no catalogue.' not in response.json()['html']


@pytest.mark.parametrize('username,password', users)
def test_view_snapshot_not_found(db, client, username, password):
    client.login(username=username, password=password)

    url = reverse(urlnames['answers-snapshot'], args=[1, 100])
    response = client.get(url)

    if password:
        assert response.status_code == 404
    else:
        assert response.status_code == 401


def test_view_snapshot_not_found_without_catalog(db, client):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username='owner', password='owner')
    response = client.get(reverse(urlnames['answers-snapshot'], args=[project.pk, 999999]))
    assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('export_format', export_formats)
def test_view_export(db, client, username, password, project_id, export_format):
    client.login(username=username, password=password)

    url = reverse(urlnames['answers-export'], args=[project_id, export_format])
    response = client.get(url)

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('snapshot_id', [None, 1])
def test_view_export_without_catalog(db, client, snapshot_id):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username='owner', password='owner')
    if snapshot_id is None:
        url = reverse(urlnames['answers-export'], args=[project.pk, 'html'])
    else:
        url = reverse(urlnames['answers-export-snapshot'], args=[project.pk, snapshot_id, 'html'])
    response = client.get(url)

    assert response.status_code == 200
    assert 'This project has no catalogue.' in response.content.decode()


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('snapshot_id', snapshots)
@pytest.mark.parametrize('export_format', export_formats)
def test_view_snapshot_export(db, client, username, password, snapshot_id, export_format):
    client.login(username=username, password=password)
    snapshot = Snapshot.objects.get(pk=snapshot_id)

    url = reverse(urlnames['answers-export-snapshot'], args=[snapshot.project.id, snapshot_id, export_format])
    response = client.get(url)

    if snapshot.project.id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


@pytest.mark.parametrize('username,password', users)
def test_view_snapshot_export_not_found(db, client, username, password):
    client.login(username=username, password=password)

    url = reverse(urlnames['answers-export-snapshot'], args=[1, 100, 'html'])
    response = client.get(url)

    if password:
        assert response.status_code == 404
    else:
        assert response.status_code == 401


def test_view_includes_answers(db, client):
    project_id = projects[0]
    username, password = users[0]

    client.login(username=username, password=password)

    url = reverse(urlnames['answers'], args=[project_id])

    response = client.get(url)
    data = response.json()

    # title and help are set in the frontend, the html contains only the document itself
    assert 'title' not in data
    assert 'help' not in data
    assert 'Answers for' not in data['html']
    assert 'a summary of the project information' not in data['html']


@pytest.mark.parametrize('export_format', export_formats)
def test_view_export_includes_answers(db, client, export_format):
    project_id = projects[0]
    username, password = users[0]

    client.login(username=username, password=password)

    url = reverse(urlnames['answers-export'], args=[project_id, export_format])

    response = client.get(url)
    content = response.content.decode()

    # the export still contains the title, the description is only shown with include_help
    assert 'Answers to' in content
    assert 'a summary of the project information' not in content


@pytest.mark.parametrize('include_help', [True, False])
def test_view_includes_help_text(db, client, include_help):
    project_id = projects[0]
    username, password = users[0]

    client.login(username=username, password=password)

    url = reverse(urlnames['answers'], args=[project_id])

    response = client.get(url, {'include_help': 'true'} if include_help else {})
    content = response.data['html']

    assert include_help == ('class="help-text' in content)


@pytest.mark.parametrize('include_help', [True, False])
@pytest.mark.parametrize('export_format', export_formats)
def test_view_export_includes_help_text(db, client, export_format, include_help):
    project_id = projects[0]
    username, password = users[0]

    client.login(username=username, password=password)

    url = reverse(urlnames['answers-export'], args=[project_id, export_format])

    response = client.get(url, {'include_help': 'true'} if include_help else {})
    content = response.content.decode()

    assert include_help == ('class="help-text' in content)
    assert include_help == ('a summary of the project information' in content)


@pytest.mark.parametrize('snapshot_id', snapshots)
@pytest.mark.parametrize('include_help', [True, False])
def test_view_snapshot_includes_help_text(db, client, snapshot_id, include_help):
    username, password = users[0]
    client.login(username=username, password=password)
    snapshot = Snapshot.objects.get(pk=snapshot_id)
    project_id = snapshot.project.id

    url = reverse(urlnames['answers-snapshot'], args=[project_id, snapshot_id])

    response = client.get(url, {'include_help': 'true'} if include_help else {})
    content = response.data['html']

    assert include_help == ('class="help-text' in content)


@pytest.mark.parametrize('snapshot_id', snapshots)
@pytest.mark.parametrize('include_help', [True, False])
@pytest.mark.parametrize('export_format', export_formats)
def test_view_snapshot_export_includes_help_text(db, client, snapshot_id, export_format, include_help):
    username, password = users[0]
    client.login(username=username, password=password)
    snapshot = Snapshot.objects.get(pk=snapshot_id)
    project_id = snapshot.project.id

    url = reverse(urlnames['answers-export-snapshot'], args=[project_id, snapshot_id, export_format])

    response = client.get(url, {'include_help': 'true'} if include_help else {})
    content = response.content.decode()

    assert include_help == ('class="help-text' in content)


@pytest.mark.parametrize('snapshot_id', [None, 7])
def test_answers_export_files(db, client, snapshot_id):
    # file values are rendered with their file name, so that pandoc can find them using the resource path
    client.login(username='owner', password='owner')

    if snapshot_id is None:
        url = reverse(urlnames['answers-export'], args=[1, 'html'])
    else:
        url = reverse(urlnames['answers-export-snapshot'], args=[1, snapshot_id, 'html'])
    response = client.get(url)

    assert response.status_code == 200
    html = response.content.decode()
    assert '<img src="rdmo-logo.svg" alt="rdmo-logo.svg" />' in html
    assert '<a href="test.txt">test.txt</a>' in html
    assert '/api/v1/projects/values/' not in html
