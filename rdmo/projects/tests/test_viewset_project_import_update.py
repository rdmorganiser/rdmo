import shutil
import tempfile
from pathlib import Path

import pytest

from django.core.files.uploadedfile import SimpleUploadedFile
from django.template.defaultfilters import filesizeformat
from django.urls import reverse
from django.utils.html import escape

from rdmo.projects.imports.utils import get_import_token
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
    'upload': 'v1-projects:project-update-imports',
}

xml_file = 'testing/xml/projects/project.xml'
xml_file_with_file = 'testing/xml/projects/file.xml'
media_file = 'testing/media/projects/1/values/240/test.txt'

project_id = 1
value_id = 240
progress = (84, 136)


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


@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_import_head(db, client, login, plugin_key):
    login('owner')

    url = reverse(urlnames['import'], args=[project_id, plugin_key])
    response = client.head(url)

    assert response.status_code == (404 if plugin_key in plugin_upload else 200)


@pytest.mark.parametrize('method', ['put', 'patch', 'delete'])
def test_import_method_not_allowed(db, client, login, method):
    login('owner')

    url = reverse(urlnames['import'], args=[project_id, 'url'])
    response = getattr(client, method)(url)

    assert response.status_code == 405


@pytest.mark.parametrize('method', ['put', 'patch', 'delete'])
def test_upload_method_not_allowed(db, client, login, method):
    login('owner')

    url = reverse(urlnames['upload'], args=[project_id])
    response = getattr(client, method)(url)

    assert response.status_code == 405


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
        assert client.session.get(f'project_imports.xml[{project_id}].tmp_file_name')
    elif project_id in view_project_permission_map.get(username, []):
        # the user can view the project (and list the imports), but cannot upload
        assert response.status_code == 403
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('project_id', projects)
def test_import_post_submit(db, client, files, login, username, project_id, tmp_path):
    login(username)

    file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session[f'project_imports.xml[{project_id}].tmp_file_name'] = str(file_name)
    session.save()

    url = reverse(urlnames['import'], args=[project_id, 'xml'])
    response = client.post(url, {'token': get_import_token(file_name)})

    if username == 'anonymous':
        assert response.status_code == 401
    elif project_id in import_project_permission_map.get(username, []):
        assert response.status_code == 200
    else:
        assert response.status_code == 404


def test_import_get_preview(db, client, files, login, tmp_path):
    login('owner')
    project = Project.objects.get(id=1)

    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session[f'project_imports.xml[{project_id}].file_name'] = 'project.xml'
    session[f'project_imports.xml[{project_id}].tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=[project.id, 'xml'])
    response = client.get(url)

    assert response.status_code == 200
    data = response.json()

    # the name of the uploaded file and the current project
    assert data['file_name'] == 'project.xml'
    assert data['token'] == get_import_token(tmp_file_name)
    assert data['current']['id'] == project.id
    assert data['current']['title'] == project.title
    assert data['current']['catalog']['uri'] == project.catalog.uri

    # the snapshots are matched to the current snapshots by their index (counted from the oldest),
    # project.xml contains the two snapshots of project 1 (newest first), they are reversed by the import
    assert [snapshot['current']['id'] for snapshot in data['snapshots']] == [1, 7]

    # the first question of the catalog for each attribute, like in fetch_labels
    catalog = Catalog.objects.get(uri=data['catalog']['uri'])
    catalog.prefetch_elements()
    questions_by_attribute = {}
    for question in catalog.questions:
        if question.attribute is not None:
            questions_by_attribute.setdefault(question.attribute.uri, question)

    # the attributes of the pages, which are collections, contain the ids of the sets
    set_id_attributes = {
        page.attribute.uri for page in catalog.pages if page.is_collection and page.attribute is not None
    }

    values = data['values'] + [value for snapshot in data['snapshots'] for value in snapshot['values']]
    for value in values:
        assert 'value_display' in value

        if value['attribute'] is None:
            # the attribute is not available in this instance
            assert 'bi-ban' in value['label']
            continue

        assert value['attribute']['key']
        assert value['attribute']['path']

        # the label is html, which starts with the text of the question for the attribute, or which
        # marks the value as the id of a set, or as not available in this catalog
        question = questions_by_attribute.get(value['attribute']['uri'])
        if question is not None:
            assert value['label'].startswith(escape(question.text))
        elif value['set_prefix'] == '' and value['attribute']['uri'] in set_id_attributes:
            assert value['label'].startswith('<i>')
        else:
            assert 'bi-ban' in value['label']

        # the current value is shown with its value_display, files are shown with their size
        if value['current'] is not None:
            current_value = Value.objects.get(id=value['current']['id'])
            if current_value.file and current_value.option is None:
                assert (
                    value['current']['value_display']
                    == f'{current_value.file_name} ({filesizeformat(current_value.file.size)})'
                )
            else:
                assert value['current']['value_display'] == str(current_value.value_and_unit)

    # the test file contains values with questions and values, which already exist in the project
    assert any('bi-ban' not in value['label'] for value in data['values'])
    assert any(value['current'] for value in data['values'])

    # the comparison with the current values is done on the server
    assert all(isinstance(value['changed'], bool) for value in data['values'])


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


def test_upload_post_invalid_xml(db, client, login, monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    login('owner')

    url = reverse(urlnames['upload'], args=[1])
    response = client.post(url, {'uploaded_file': SimpleUploadedFile('project.xml', b'<project>')})

    assert response.status_code == 400
    assert response.json() == {'uploaded_file': ['Files of this type cannot be imported.']}

    # the temporary file was removed
    assert not list(tmp_path.iterdir())


def test_import_get_preview_file(db, client, files, login, tmp_path):
    login('owner')

    # the file contains one value with the file test.txt, which is the same as the file of value 240 of project 1
    tmp_file_name = shutil.copy(xml_file_with_file, tmp_path)

    session = client.session
    session[f'project_imports.xml[{project_id}].file_name'] = 'file.xml'
    session[f'project_imports.xml[{project_id}].tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=[1, 'xml'])
    response = client.get(url)

    assert response.status_code == 200
    data = response.json()

    # the title, description and catalog are the same as in project 1
    assert data['changed'] == {'title': False, 'description': False, 'catalog': False}

    # the imported file is shown with its name, and since it is the same file, the value is not changed
    assert len(data['values']) == 1
    value = data['values'][0]
    assert value['file_name'] == 'test.txt'
    assert value['value_display'] == f'test.txt ({filesizeformat(891)})'
    assert value['current']['id'] == 240
    assert value['current']['value_display'] == f'test.txt ({filesizeformat(891)})'
    assert value['changed'] is False


def test_import_post_submit_file(db, client, files, login, tmp_path):
    login('owner')

    tmp_file_name = shutil.copy(xml_file_with_file, tmp_path)

    session = client.session
    session[f'project_imports.xml[{project_id}].tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=[project_id, 'xml'])
    Project.objects.filter(id=project_id).update(progress_count=None, progress_total=None)

    response = client.post(url, {'fields': ['values.0'], 'token': get_import_token(tmp_file_name)})

    assert response.status_code == 200
    assert response.json() == {'success': True}

    # the progress was computed
    project = Project.objects.get(id=project_id)
    assert (project.progress_count, project.progress_total) == progress

    # the file of the current value is replaced by the imported file
    value = Value.objects.get(id=value_id)
    assert value.file_name == 'test.txt'
    with value.file.open('rb') as fp:
        assert fp.read() == Path(media_file).read_bytes()


def test_import_post_submit_outdated_token(db, client, files, login, tmp_path):
    login('owner')

    # the preview was shown for the previous file, which was then replaced by a newer upload
    previous_tmp_file_name = tmp_path / 'previous.xml'
    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session[f'project_imports.xml[{project_id}].tmp_file_name'] = str(tmp_file_name)
    session.save()

    project = Project.objects.get(id=project_id)
    title = project.title
    values = set(project.values.values_list('id', 'text'))

    url = reverse(urlnames['import'], args=[project.id, 'xml'])
    response = client.post(
        url,
        {
            'fields': ['title', 'values.0', 'values.1'],
            'token': get_import_token(previous_tmp_file_name),
        },
    )

    # the newer upload is not imported, and the project is not changed
    assert response.status_code == 400
    assert 'uploaded_file' in response.json()
    project.refresh_from_db()
    assert project.title == title
    assert set(project.values.values_list('id', 'text')) == values

    # the newer upload is kept
    assert Path(tmp_file_name).exists()
    assert client.session.get(f'project_imports.xml[{project_id}].tmp_file_name') == str(tmp_file_name)


def test_import_post_cancel_outdated_token(db, client, files, login, tmp_path):
    login('owner')

    # the preview was shown for the previous file, which was then replaced by a newer upload
    previous_tmp_file_name = tmp_path / 'previous.xml'
    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session[f'project_imports.xml[{project_id}].tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=[project_id, 'xml'])
    response = client.post(url, {'cancel': '', 'token': get_import_token(previous_tmp_file_name)})

    # cancelling the outdated preview does not remove the newer upload
    assert response.status_code == 400
    assert 'uploaded_file' in response.json()
    assert Path(tmp_file_name).exists()
    assert client.session.get(f'project_imports.xml[{project_id}].tmp_file_name') == str(tmp_file_name)


def test_upload_post_removes_previous_upload(db, client, files, login, monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    login('owner')

    previous_tmp_file_name = shutil.copy(xml_file, tmp_path / 'previous.xml')

    # a previous upload for the same project, which was neither imported nor cancelled
    session = client.session
    session[f'project_imports.xml[{project_id}].file_name'] = 'previous.xml'
    session[f'project_imports.xml[{project_id}].tmp_file_name'] = str(previous_tmp_file_name)
    session.save()

    url = reverse(urlnames['upload'], args=[project_id])
    with open(xml_file, 'rb') as fp:
        response = client.post(url, {'uploaded_file': fp})

    assert response.status_code == 200
    assert response.json() == {'key': 'xml'}

    # the file of the previous upload is removed, and the new upload is stored instead
    tmp_file_name = client.session.get(f'project_imports.xml[{project_id}].tmp_file_name')
    assert not Path(previous_tmp_file_name).exists()
    assert Path(tmp_file_name).exists()
    assert tmp_file_name != str(previous_tmp_file_name)
    assert client.session.get(f'project_imports.xml[{project_id}].file_name') == 'project.xml'


def test_upload_post_keeps_upload_of_other_project(db, client, files, login, monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    login('owner')

    other_project_id = 2
    other_tmp_file_name = shutil.copy(xml_file, tmp_path / 'other.xml')
    create_tmp_file_name = shutil.copy(xml_file, tmp_path / 'create.xml')

    # pending uploads for another project and for a new project (e.g. in other browser tabs)
    session = client.session
    session[f'project_imports.xml[{other_project_id}].file_name'] = 'other.xml'
    session[f'project_imports.xml[{other_project_id}].tmp_file_name'] = str(other_tmp_file_name)
    session['project_imports.xml.file_name'] = 'create.xml'
    session['project_imports.xml.tmp_file_name'] = str(create_tmp_file_name)
    session.save()

    url = reverse(urlnames['upload'], args=[project_id])
    with open(xml_file, 'rb') as fp:
        response = client.post(url, {'uploaded_file': fp})

    assert response.status_code == 200

    # the upload is stored for this project
    tmp_file_name = client.session.get(f'project_imports.xml[{project_id}].tmp_file_name')
    assert Path(tmp_file_name).exists()

    # cancelling the import for this project
    url = reverse(urlnames['import'], args=[project_id, 'xml'])
    response = client.post(url, {'cancel': '', 'token': get_import_token(tmp_file_name)})

    assert response.status_code == 200
    assert response.json() == {'cancel': True}
    assert not Path(tmp_file_name).exists()
    assert client.session.get(f'project_imports.xml[{project_id}].tmp_file_name') is None

    # the uploads for the other project and for the new project are not affected
    assert Path(other_tmp_file_name).exists()
    assert client.session.get(f'project_imports.xml[{other_project_id}].file_name') == 'other.xml'
    assert client.session.get(f'project_imports.xml[{other_project_id}].tmp_file_name') == str(other_tmp_file_name)
    assert Path(create_tmp_file_name).exists()
    assert client.session.get('project_imports.xml.file_name') == 'create.xml'
    assert client.session.get('project_imports.xml.tmp_file_name') == str(create_tmp_file_name)
