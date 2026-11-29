import shutil

import pytest

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from rdmo.projects.models import Project, Value
from rdmo.questions.models import Catalog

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
    'manager': [1, 3, 5, 7],
    'admin': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    'api': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    'site': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
}

projects = [1, 2, 3, 4, 5, 12]

plugin_keys = [
    'xml',
    'set',
    'url',
]

plugin_upload = [
    'xml',
]

urlnames = {
    'import': 'v1-projects:project-update-import',
    'upload': 'v1-projects:project-update-upload',
}

xml_file = 'testing/xml/project.xml'


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_import_get(db, client, login, username, project_id, plugin_key):
    login(username)

    url = reverse(urlnames['import'], args=[project_id, plugin_key])
    response = client.get(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in import_project_permission_map.get(username, []):
        assert response.status_code == (404 if plugin_key in plugin_upload else 200)
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_import_post(db, client, login, username, project_id, plugin_key):
    login(username)

    url = reverse(urlnames['import'], args=[project_id, plugin_key])
    response = client.post(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in import_project_permission_map.get(username, []):
        assert response.status_code == (404 if plugin_key in plugin_upload else 200)
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
def test_upload_post(db, client, login, username, project_id):
    login(username)

    url = reverse(urlnames['upload'], args=[project_id])
    with open(xml_file, 'rb') as fp:
        response = client.post(url, {'uploaded_file': fp})

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in import_project_permission_map.get(username, []):
        assert response.status_code == 200
        assert response.json().get('key') == 'xml'
        assert client.session.get('project_imports.xml.tmp_file_name')
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
def test_import_post_submit(db, client, files, login, username, project_id, tmp_path):
    login(username)

    file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.tmp_file_name'] = str(file_name)
    session.save()

    url = reverse(urlnames['import'], args=[project_id, 'xml'])
    response = client.post(url)

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in import_project_permission_map.get(username, []):
        assert response.status_code == 200
    else:
        assert response.status_code == 404



def test_import_get_preview(db, client, login, tmp_path):
    login('owner')
    project = Project.objects.get(id=1)

    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.file_name'] = 'project.xml'
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=[project.id, 'xml'])
    response = client.get(url)

    assert response.status_code == 200
    data = response.json()

    # the name of the uploaded file and the current project
    assert data['file_name'] == 'project.xml'
    assert data['current']['id'] == project.id
    assert data['current']['title'] == project.title
    assert data['current']['catalog']['uri'] == project.catalog.uri

    # the snapshots are matched to the current snapshots by their index
    current_snapshots = list(project.snapshots.all())
    for index, snapshot in enumerate(data['snapshots']):
        if index < len(current_snapshots):
            assert snapshot['current']['id'] == current_snapshots[index].id
        else:
            assert snapshot['current'] is None

    # the first question of the catalog for each attribute, like in fetch_catalog
    catalog = Catalog.objects.get(uri=data['catalog']['uri'])
    catalog.prefetch_elements()
    questions = {}
    for question in catalog.questions:
        if question.attribute is not None:
            questions.setdefault(question.attribute.uri, question)

    values = data['values'] + [value for snapshot in data['snapshots'] for value in snapshot['values']]
    for value in values:
        assert 'value_and_unit' in value

        if value['attribute'] is None:
            # the attribute is not available in this instance
            assert value['question'] is None
            continue

        assert value['attribute']['key']
        assert value['attribute']['path']

        # the question for the attribute, or none if the attribute is not used in the catalog
        question = questions.get(value['attribute']['uri'])
        assert (value['question'] or {}).get('id') == (question.id if question else None)

        # the current value is shown with its value_and_unit
        if value['current'] is not None:
            current_value = Value.objects.get(id=value['current']['id'])
            assert value['current']['value_and_unit'] == str(current_value.value_and_unit)

    # the test file contains values with questions and values, which already exist in the project
    assert any(value['question'] for value in data['values'])
    assert any(value['current'] for value in data['values'])

def test_upload_post_no_file(db, client, login):
    login('owner')

    url = reverse(urlnames['upload'], args=[1])
    response = client.post(url)

    assert response.status_code == 400
    assert 'uploaded_file' in response.json()


def test_upload_post_unknown_file(db, client, login):
    login('owner')

    url = reverse(urlnames['upload'], args=[1])
    response = client.post(url, {'uploaded_file': SimpleUploadedFile('project.txt', b'not a project')})

    assert response.status_code == 400
    assert 'uploaded_file' in response.json()
