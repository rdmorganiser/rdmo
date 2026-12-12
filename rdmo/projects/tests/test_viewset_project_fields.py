import pytest

from django.urls import reverse

from rdmo.domain.models import Attribute
from rdmo.questions.models import Question

from ..models import Project, Value

urlnames = {
    'list': 'v1-projects:project-list',
    'user': 'v1-projects:project-user',
    'detail': 'v1-projects:project-detail',
}

attribute_uri = 'http://example.com/terms/domain/identifier'
question_uri = 'http://example.com/terms/questions/identifier'

project_fields = {
    'identifier': question_uri
}

project_id = 1


@pytest.fixture
def identifier_values(db):
    attribute = Attribute.objects.get(uri=attribute_uri)
    return [
        Value.objects.create(project=project, attribute=attribute, text=f'identifier-{project.id}')
        for project in Project.objects.all()
    ]


@pytest.fixture
def project_fields_settings(settings, identifier_values):
    settings.PROJECT_FIELDS = project_fields
    return settings


def test_list(db, client, login, project_fields_settings):
    login('owner')

    response = client.get(reverse(urlnames['list']))
    assert response.status_code == 200

    results = response.json()['results']
    assert results
    for project in results:
        assert project['identifier'] == f"identifier-{project['id']}"


def test_user(db, client, login, project_fields_settings):
    login('owner')

    response = client.get(reverse(urlnames['user']))
    assert response.status_code == 200

    results = response.json()['results']
    assert results
    for project in results:
        assert project['identifier'] == f"identifier-{project['id']}"


def test_detail(db, client, login, project_fields_settings):
    login('owner')

    response = client.get(reverse(urlnames['detail'], args=[project_id]))
    assert response.status_code == 200
    assert response.json()['identifier'] == f'identifier-{project_id}'


def test_detail_no_project_fields(db, client, login, identifier_values):
    login('owner')

    response = client.get(reverse(urlnames['detail'], args=[project_id]))
    assert response.status_code == 200
    assert 'identifier' not in response.json()


def test_detail_missing_question(db, client, login, settings, identifier_values):
    settings.PROJECT_FIELDS = {
        **project_fields,
        'missing': 'http://example.com/terms/questions/missing'
    }
    login('owner')

    response = client.get(reverse(urlnames['detail'], args=[project_id]))
    assert response.status_code == 200

    response_data = response.json()
    assert response_data['missing'] is None
    assert response_data['identifier'] == f'identifier-{project_id}'


def test_detail_question_without_attribute(db, client, login, project_fields_settings):
    Question.objects.filter(uri=question_uri).update(attribute=None)
    login('owner')

    response = client.get(reverse(urlnames['detail'], args=[project_id]))
    assert response.status_code == 200
    assert response.json()['identifier'] is None


def test_detail_no_value(db, client, login, project_fields_settings):
    Value.objects.filter(project_id=project_id, attribute__uri=attribute_uri).delete()
    login('owner')

    response = client.get(reverse(urlnames['detail'], args=[project_id]))
    assert response.status_code == 200
    assert response.json()['identifier'] is None


def test_detail_snapshot_value(db, client, login, project_fields_settings):
    project = Project.objects.get(id=project_id)
    Value.objects.filter(project=project, attribute__uri=attribute_uri).update(
        snapshot=project.snapshots.first()
    )
    login('owner')

    response = client.get(reverse(urlnames['detail'], args=[project_id]))
    assert response.status_code == 200
    assert response.json()['identifier'] is None


@pytest.mark.parametrize('lookup', [
    {'set_prefix': '0'},
    {'set_index': 1},
    {'collection_index': 1},
])
def test_detail_value_not_first(db, client, login, project_fields_settings, lookup):
    Value.objects.filter(project_id=project_id, attribute__uri=attribute_uri).update(**lookup)
    login('owner')

    response = client.get(reverse(urlnames['detail'], args=[project_id]))
    assert response.status_code == 200
    assert response.json()['identifier'] is None
