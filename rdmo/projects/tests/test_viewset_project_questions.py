import pytest

from django.urls import reverse

from rdmo.core.constants import VALUE_TYPE_FILE

from ..models import Project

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
    'user': [12]
}

projects = [1, 2, 3, 4, 5, 12]

export_formats = ['html']

urlnames = {
    'questions': 'v1-projects:project-questions',
    'questions-export': 'v1-projects:project-questions-export',
}

@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_view(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['questions'], args=[project_id])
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
    url = reverse(urlnames['questions'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 200


@pytest.mark.parametrize('username,password', [('user', 'user'), ('anonymous', None)])
def test_view_without_catalog_forbidden(db, client, username, password):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username=username, password=password)
    url = reverse(urlnames['questions'], args=[project.pk])
    response = client.get(url)

    if password:
        assert response.status_code == 404
    else:
        assert response.status_code == 401


def test_delete_preserves_project_questions(db, client):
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
    response = client.get(reverse(urlnames['questions'], args=[project.pk]))
    assert response.status_code == 200
    assert 'This project has no catalog.' in response.json()['html']


def test_view_without_catalog_attachments(db, client):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username='owner', password='owner')

    response = client.get(reverse(urlnames['questions'], args=[project.pk]))
    assert response.status_code == 200
    data = response.json()
    assert 'This project has no catalog.' in data['html']
    assert {attachment['id'] for attachment in data['attachments']} == set(
        project.values.filter(snapshot=None, value_type=VALUE_TYPE_FILE).values_list('id', flat=True)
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
    url = reverse(urlnames['questions'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 200
    assert 'This project has no catalog.' not in response.json()['html']


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('export_format', export_formats)
def test_view_export(db, client, username, password, project_id, export_format):
    client.login(username=username, password=password)

    url = reverse(urlnames['questions-export'], args=[project_id, export_format])
    response = client.get(url)

    if project_id in view_project_permission_map.get(username, []):
        assert response.status_code == 200
    else:
        if password:
            assert response.status_code == 404
        else:
            assert response.status_code == 401


def test_view_export_without_catalog(db, client):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username='owner', password='owner')
    url = reverse(urlnames['questions-export'], args=[project.pk, 'html'])
    response = client.get(url)

    assert response.status_code == 200
    assert 'This project has no catalog.' in response.content.decode()


def test_view_includes_questions(db, client):
    project_id = projects[0]
    username, password = users[0]

    client.login(username=username, password=password)

    url = reverse(urlnames['questions'], args=[project_id])

    response = client.get(url)
    content = response.data["html"]

    assert 'Questions for' in content


@pytest.mark.parametrize('export_format', export_formats)
def test_view_export_includes_questions(db, client, export_format):
    project_id = projects[0]
    username, password = users[0]

    client.login(username=username, password=password)

    url = reverse(urlnames['questions-export'], args=[project_id, export_format])

    response = client.get(url)
    content = response.content.decode()

    assert 'Questions for' in content


@pytest.mark.parametrize('include_help', [True, False])
def test_view_includes_help_text(db, client, include_help):
    project_id = projects[0]
    username, password = users[0]

    client.login(username=username, password=password)

    url = reverse(urlnames['questions'], args=[project_id])

    response = client.get(url, {'include_help': 'true'} if include_help else {})
    content = response.data["html"]

    assert include_help == ('class="help-text' in content)


@pytest.mark.parametrize('include_help', [True, False])
@pytest.mark.parametrize('export_format', export_formats)
def test_view_export_includes_help_text(db, client, export_format, include_help):
    project_id = projects[0]
    username, password = users[0]

    client.login(username=username, password=password)

    url = reverse(urlnames['questions-export'], args=[project_id, export_format])

    response = client.get(url, {'include_help': 'true'} if include_help else {})
    content = response.content.decode()

    assert include_help == ('class="help-text' in content)
