import pytest

from django.urls import reverse

from rdmo.domain.models import Attribute
from rdmo.options.models import OptionSet
from rdmo.questions.models import Question

from ..models import Project, Value

urlnames = {
    'list': 'v1-projects:project-list',
    'user': 'v1-projects:project-user',
    'detail': 'v1-projects:project-detail',
    'copy': 'v1-projects:project-copy',
    'fields': 'v1-projects:project-fields',
}

attribute_uri = 'http://example.com/terms/domain/identifier'
question_uri = 'http://example.com/terms/questions/identifier'

project_fields = {
    'identifier': question_uri
}

project_id = 1
catalog_id = 1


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
        assert project['identifier']['text'] == f"identifier-{project['id']}"


def test_user(db, client, login, project_fields_settings):
    login('owner')

    response = client.get(reverse(urlnames['user']))
    assert response.status_code == 200

    results = response.json()['results']
    assert results
    for project in results:
        assert project['identifier']['text'] == f"identifier-{project['id']}"


def test_detail(db, client, login, project_fields_settings):
    login('owner')

    response = client.get(reverse(urlnames['detail'], args=[project_id]))
    assert response.status_code == 200
    assert response.json()['identifier']['text'] == f'identifier-{project_id}'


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
    assert response_data['identifier']['text'] == f'identifier-{project_id}'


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


def test_detail_value(db, client, login, project_fields_settings):
    login('owner')

    response = client.get(reverse(urlnames['detail'], args=[project_id]))
    assert response.status_code == 200

    value = Value.objects.get(project_id=project_id, attribute__uri=attribute_uri)
    assert response.json()['identifier'] == {
        'id': value.id,
        'text': value.text,
        'option': None,
        'external_id': '',
        'unit': '',
        'value_type': 'text'
    }


def test_fields(db, client, login, settings):
    settings.PROJECT_FIELDS = {
        **project_fields,
        'missing': 'http://example.com/terms/questions/missing'
    }
    login('owner')

    response = client.get(reverse(urlnames['fields']))
    assert response.status_code == 200

    response_data = response.json()
    assert [field['key'] for field in response_data] == ['identifier']
    assert response_data[0]['question']['uri'] == question_uri
    assert response_data[0]['question']['attribute_uri'] == attribute_uri
    assert response_data[0]['question']['widget_type'] == 'text'
    assert response_data[0]['question']['optionsets'] == []


def test_fields_no_project_fields(db, client, login):
    login('owner')

    response = client.get(reverse(urlnames['fields']))
    assert response.status_code == 200
    assert response.json() == []


def test_fields_anonymous(db, client):
    response = client.get(reverse(urlnames['fields']))
    assert response.status_code == 401


def test_create(db, client, login, settings):
    settings.PROJECT_FIELDS = project_fields
    login('owner')

    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'catalog': catalog_id,
        'identifier': {
            'text': 'new identifier'
        }
    }
    response = client.post(reverse(urlnames['list']), data, content_type='application/json')
    assert response.status_code == 201

    response_data = response.json()
    value = Value.objects.get(project_id=response_data['id'], attribute__uri=attribute_uri)
    assert value.text == 'new identifier'
    assert value.value_type == 'text'
    assert response_data['identifier']['id'] == value.id
    assert response_data['identifier']['text'] == 'new identifier'


def test_create_without_field(db, client, login, settings):
    settings.PROJECT_FIELDS = project_fields
    login('owner')

    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'catalog': catalog_id
    }
    response = client.post(reverse(urlnames['list']), data, content_type='application/json')
    assert response.status_code == 201

    response_data = response.json()
    assert not Value.objects.filter(project_id=response_data['id'], attribute__uri=attribute_uri).exists()
    assert response_data['identifier'] is None


def test_create_value_type_invalid(db, client, login, settings):
    settings.PROJECT_FIELDS = project_fields
    settings.PROJECT_VALUES_VALIDATION = True
    settings.PROJECT_VALUES_VALIDATION_INTEGER = True
    Question.objects.filter(uri=question_uri).update(value_type='integer')
    login('owner')

    project_count = Project.objects.count()

    data = {
        'title': 'Lorem ipsum dolor sit amet',
        'catalog': catalog_id,
        'identifier': {
            'text': 'not an integer',
            'value_type': 'text'  # will be ignored, the value_type of the question is used
        }
    }
    response = client.post(reverse(urlnames['list']), data, content_type='application/json')
    assert response.status_code == 400
    assert 'text' in response.json()['identifier']

    # the project is not created
    assert Project.objects.count() == project_count


def test_update(db, client, login, project_fields_settings):
    value = Value.objects.get(project_id=project_id, attribute__uri=attribute_uri)
    login('owner')

    data = {
        'identifier': {
            'text': 'updated identifier'
        }
    }
    response = client.patch(reverse(urlnames['detail'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 200

    # the existing value is updated
    value.refresh_from_db()
    assert value.text == 'updated identifier'
    assert response.json()['identifier']['id'] == value.id
    assert response.json()['identifier']['text'] == 'updated identifier'
    assert Value.objects.filter(project_id=project_id, attribute__uri=attribute_uri).count() == 1


def test_update_create_value(db, client, login, project_fields_settings):
    Value.objects.filter(project_id=project_id, attribute__uri=attribute_uri).delete()
    login('owner')

    data = {
        'identifier': {
            'text': 'new identifier'
        }
    }
    response = client.patch(reverse(urlnames['detail'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 200

    value = Value.objects.get(project_id=project_id, attribute__uri=attribute_uri)
    assert value.text == 'new identifier'
    assert value.snapshot is None
    assert value.set_prefix == ''
    assert value.set_index == 0
    assert value.collection_index == 0


def test_update_null(db, client, login, project_fields_settings):
    login('owner')

    data = {
        'identifier': None
    }
    response = client.patch(reverse(urlnames['detail'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 200
    assert response.json()['identifier'] is None
    assert not Value.objects.filter(project_id=project_id, snapshot=None, attribute__uri=attribute_uri).exists()


def test_update_without_field(db, client, login, project_fields_settings):
    login('owner')

    data = {
        'title': 'New title'
    }
    response = client.patch(reverse(urlnames['detail'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 200
    assert response.json()['identifier']['text'] == f'identifier-{project_id}'


def test_update_option(db, client, login, project_fields_settings):
    optionset = OptionSet.objects.get(id=1)
    option = optionset.elements[0]
    Question.objects.get(uri=question_uri).optionsets.add(optionset)
    login('owner')

    data = {
        'identifier': {
            'option': option.id
        }
    }
    response = client.patch(reverse(urlnames['detail'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 200
    assert response.json()['identifier']['option'] == option.id

    value = Value.objects.get(project_id=project_id, attribute__uri=attribute_uri)
    assert value.option == option
    assert value.text == ''


def test_update_option_invalid(db, client, login, project_fields_settings):
    # the option does not belong to an optionset of the question
    option = OptionSet.objects.get(id=1).elements[0]
    login('owner')

    data = {
        'identifier': {
            'option': option.id
        }
    }
    response = client.patch(reverse(urlnames['detail'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 400
    assert 'option' in response.json()['identifier']

    value = Value.objects.get(project_id=project_id, attribute__uri=attribute_uri)
    assert value.option is None


def test_update_option_missing(db, client, login, project_fields_settings):
    login('owner')

    data = {
        'identifier': {
            'option': 999999
        }
    }
    response = client.patch(reverse(urlnames['detail'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 400
    assert 'option' in response.json()['identifier']


def test_update_value_type_invalid(db, client, login, project_fields_settings):
    project_fields_settings.PROJECT_VALUES_VALIDATION = True
    project_fields_settings.PROJECT_VALUES_VALIDATION_INTEGER = True
    Question.objects.filter(uri=question_uri).update(value_type='integer')
    login('owner')

    data = {
        'identifier': {
            'text': 'not an integer'
        }
    }
    response = client.patch(reverse(urlnames['detail'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 400
    assert 'text' in response.json()['identifier']

    value = Value.objects.get(project_id=project_id, attribute__uri=attribute_uri)
    assert value.text == f'identifier-{project_id}'


def test_update_missing_question(db, client, login, settings, identifier_values):
    settings.PROJECT_FIELDS = {
        **project_fields,
        'missing': 'http://example.com/terms/questions/missing'
    }
    login('owner')

    data = {
        'missing': {
            'text': 'ignored'
        }
    }
    response = client.patch(reverse(urlnames['detail'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 200
    assert response.json()['missing'] is None


def test_copy(db, files, client, login, project_fields_settings):
    login('owner')

    project = Project.objects.get(id=project_id)
    data = {
        'title': 'New title',
        'catalog': project.catalog.id,
        'identifier': {
            'text': 'copied identifier'
        }
    }
    response = client.post(reverse(urlnames['copy'], args=[project_id]), data, content_type='application/json')
    assert response.status_code == 201

    response_data = response.json()
    value = Value.objects.get(project_id=response_data['id'], snapshot=None, attribute__uri=attribute_uri)
    assert value.text == 'copied identifier'
    assert response_data['identifier']['id'] == value.id
    assert response_data['identifier']['text'] == 'copied identifier'

    # the original project is not changed
    original_value = Value.objects.get(project_id=project_id, snapshot=None, attribute__uri=attribute_uri)
    assert original_value.text == f'identifier-{project_id}'
