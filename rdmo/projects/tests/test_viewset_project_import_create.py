import shutil
import tempfile
from pathlib import Path

import pytest

from django.core.files.uploadedfile import SimpleUploadedFile
from django.template.defaultfilters import filesizeformat
from django.urls import reverse

from rdmo.core.constants import VALUE_TYPE_TEXT
from rdmo.projects.imports.utils import get_import_token
from rdmo.projects.models import Project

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

plugin_keys = [
    'xml',
    'url',
]

plugin_upload = [
    'xml',
]

urlnames = {
    'import': 'v1-projects:project-create-import',
    'upload': 'v1-projects:project-create-imports',
}

xml_file = 'testing/xml/projects/project.xml'
xml_file_with_file = 'testing/xml/projects/file.xml'
xml_file_missing_nodes = 'testing/xml/projects/missing_nodes.xml'
xml_file_malformed = 'testing/xml/projects/malformed.xml'
media_file = 'testing/media/projects/1/values/240/test.txt'

progress = (0, 62)


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_import_get(db, client, login, username, plugin_key):
    login(username)

    url = reverse(urlnames['import'], args=[plugin_key])
    response = client.get(url)

    if username == 'anonymous':
        assert response.status_code == 401
    else:
        assert response.status_code == (404 if plugin_key in plugin_upload else 200)


@pytest.mark.parametrize('username', users)
@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_import_post(db, client, login, username, plugin_key):
    login(username)

    url = reverse(urlnames['import'], args=[plugin_key])
    response = client.post(url)

    if username == 'anonymous':
        assert response.status_code == 401
    else:
        assert response.status_code == (404 if plugin_key in plugin_upload else 200)


@pytest.mark.parametrize('plugin_key', plugin_keys)
def test_import_head(db, client, login, plugin_key):
    login('user')

    url = reverse(urlnames['import'], args=[plugin_key])
    response = client.head(url)

    assert response.status_code == (404 if plugin_key in plugin_upload else 200)


@pytest.mark.parametrize('method', ['put', 'patch', 'delete'])
def test_import_method_not_allowed(db, client, login, method):
    login('user')

    url = reverse(urlnames['import'], args=['url'])
    response = getattr(client, method)(url)

    assert response.status_code == 405


@pytest.mark.parametrize('method', ['put', 'patch', 'delete'])
def test_upload_method_not_allowed(db, client, login, method):
    login('user')

    url = reverse(urlnames['upload'])
    response = getattr(client, method)(url)

    assert response.status_code == 405


@pytest.mark.parametrize('username', users)
def test_upload_render(db, client, login, monkeypatch, tmp_path, username):
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    login(username)

    url = reverse(urlnames['upload'])
    with open(xml_file, 'rb') as fp:
        response = client.post(url, {'uploaded_file': fp})

    if username == 'anonymous':
        assert response.status_code == 401
    else:
        assert response.status_code == 200
        assert response.json().get('key') == 'xml'
        assert client.session.get('project_imports.xml.tmp_file_name')


@pytest.mark.parametrize('username', users)
def test_upload_post_submit(db, client, login, username, tmp_path):
    login(username)

    file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.tmp_file_name'] = str(file_name)
    session.save()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'fields': ['title', 'catalog'], 'token': get_import_token(file_name)})

    if username == 'anonymous':
        assert response.status_code == 401
    else:
        assert response.status_code == 200


def test_import_post_submit_create(db, client, login, tmp_path):
    login('user')

    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    project_count = Project.objects.count()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'fields': ['title', 'catalog'], 'token': get_import_token(tmp_file_name)})

    assert response.status_code == 200
    assert Project.objects.count() == project_count + 1

    # the user is redirected to the new project, which is owned by the user
    project = Project.objects.order_by('-id').first()
    assert response.json() == {'redirect_url': reverse('project', args=[project.id])}
    assert project.title
    assert project.catalog is not None
    assert project.memberships.filter(user__username='user', role='owner').exists()

    # The XML lists only task 1 and view 1. The imported project gets all eligible assignments.
    assert set(project.active_tasks.values_list('pk', flat=True)) == {1, 2, 5, 6, 7, 8, 9}
    assert set(project.views.values_list('pk', flat=True)) == {1, 2, 3}

    # the progress was computed
    assert (project.progress_count, project.progress_total) == progress

    # no values were checked, so no values are imported
    assert not project.values.exists()

    # the uploaded file and the data in the session are removed
    assert not Path(tmp_file_name).exists()
    assert client.session.get('project_imports.xml.tmp_file_name') is None


def test_import_post_submit_create_missing_nodes(db, client, login, tmp_path):
    login('user')

    # the values in this file have no external_id, value_type and unit nodes, like in files from
    # older RDMO versions, since the fields are not nullable, the defaults need to be used
    tmp_file_name = shutil.copy(xml_file_missing_nodes, tmp_path)

    session = client.session
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    # check all values of the project
    fields = ['title', 'catalog', 'values.0', 'values.1', 'values.2']

    project_count = Project.objects.count()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'fields': fields, 'token': get_import_token(tmp_file_name)})

    assert response.status_code == 200
    assert Project.objects.count() == project_count + 1

    project = Project.objects.order_by('-id').first()
    assert response.json() == {'redirect_url': reverse('project', args=[project.id])}

    # the values are imported with the default value type and empty unit and external_id
    values = project.values.filter(snapshot=None)
    assert values.count() == 3
    assert set(values.values_list('value_type', flat=True)) == {VALUE_TYPE_TEXT}
    assert set(values.values_list('unit', flat=True)) == {''}
    assert set(values.values_list('external_id', flat=True)) == {''}


@pytest.mark.parametrize('fields', [[], ['title'], ['catalog']])
def test_import_post_submit_invalid(db, client, login, tmp_path, fields):
    login('user')

    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.file_name'] = 'project.xml'
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    project_count = Project.objects.count()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'fields': fields, 'token': get_import_token(tmp_file_name)})

    # a new project needs a title and a catalog, the preview is returned again with the errors
    assert response.status_code == 200
    assert response.json()['file_name'] == 'project.xml'
    assert response.json()['token'] == get_import_token(tmp_file_name)
    assert ('title' in response.json()['errors']) == ('title' not in fields)
    assert ('catalog' in response.json()['errors']) == ('catalog' not in fields)
    assert Project.objects.count() == project_count

    # the uploaded file is kept, so that the import can be submitted again
    assert Path(tmp_file_name).exists()
    assert client.session.get('project_imports.xml.tmp_file_name') == str(tmp_file_name)


def test_import_get_preview_catalog_warning(db, client, login, tmp_path):
    login('user')

    # replace the catalog in the xml file with a catalog, which does not exist
    tmp_file_name = tmp_path / 'project.xml'
    tmp_file_name.write_text(Path(xml_file).read_text().replace(
        'http://example.com/terms/questions/catalog"',
        'http://example.com/terms/questions/missing"'
    ))

    session = client.session
    session['project_imports.xml.file_name'] = 'project.xml'
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.get(url)

    # the first available catalog is used, and a warning is shown next to the catalog
    assert response.status_code == 200
    assert response.json()['catalog'] is not None
    assert list(response.json()['warnings'].keys()) == ['catalog']


def test_import_post_cancel(db, client, login, tmp_path):
    login('user')

    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.file_name'] = 'project.xml'
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'cancel': '', 'token': get_import_token(tmp_file_name)})

    assert response.status_code == 200
    assert response.json() == {'cancel': True}

    # the uploaded file and the data in the session are removed
    assert not Path(tmp_file_name).exists()
    assert client.session.get('project_imports.xml.file_name') is None
    assert client.session.get('project_imports.xml.tmp_file_name') is None


def test_import_post_submit_no_token(db, client, login, tmp_path):
    login('user')

    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    project_count = Project.objects.count()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'fields': ['title', 'catalog']})

    # the preview cannot be submitted without the token, nothing is imported and the upload is kept
    assert response.status_code == 400
    assert 'uploaded_file' in response.json()
    assert Project.objects.count() == project_count
    assert Path(tmp_file_name).exists()


def test_import_post_submit_outdated_token(db, client, login, tmp_path):
    login('user')

    # the preview was shown for the previous file, which was then replaced by a newer upload
    previous_tmp_file_name = tmp_path / 'previous.xml'
    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    project_count = Project.objects.count()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'fields': ['title', 'catalog'], 'token': get_import_token(previous_tmp_file_name)})

    # the newer upload is not imported and kept
    assert response.status_code == 400
    assert 'uploaded_file' in response.json()
    assert Project.objects.count() == project_count
    assert Path(tmp_file_name).exists()
    assert client.session.get('project_imports.xml.tmp_file_name') == str(tmp_file_name)


def test_import_get_preview(db, client, login, tmp_path):
    login('user')

    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.file_name'] = 'project.xml'
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.get(url)

    assert response.status_code == 200
    data = response.json()

    # a new project is created, so there is nothing to compare with
    assert data['file_name'] == 'project.xml'
    assert data['token'] == get_import_token(tmp_file_name)
    assert data['current'] is None
    assert all(snapshot['current'] is None for snapshot in data['snapshots'])
    assert all(snapshot['changed']['title'] for snapshot in data['snapshots'])

    values = data['values'] + [value for snapshot in data['snapshots'] for value in snapshot['values']]
    assert values
    assert all(value['current'] is None for value in values)
    assert all('value_display' in value for value in values)
    assert all(value['label'] for value in values)
    assert any('bi-ban' not in value['label'] for value in values)


def test_upload_post_no_file(db, client, login):
    login('user')

    url = reverse(urlnames['upload'])
    response = client.post(url)

    assert response.status_code == 400
    assert 'uploaded_file' in response.json()


def test_upload_post_unknown_file(db, client, login):
    login('user')

    url = reverse(urlnames['upload'])
    response = client.post(url, {'uploaded_file': SimpleUploadedFile('project.txt', b'not a project')})

    assert response.status_code == 400
    assert 'uploaded_file' in response.json()


def test_upload_post_invalid_xml(db, client, login, monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    login('user')

    url = reverse(urlnames['upload'])
    response = client.post(url, {'uploaded_file': SimpleUploadedFile('project.xml', b'<project>')})

    assert response.status_code == 400
    assert response.json() == {'uploaded_file': ['Files of this type cannot be imported.']}

    # the temporary file was removed
    assert not list(tmp_path.iterdir())


def test_import_get_preview_malformed_xml(db, client, login, tmp_path):
    login('user')

    tmp_file_name = shutil.copy(xml_file_malformed, tmp_path)

    session = client.session
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.get(url)

    assert response.status_code == 400
    assert response.json() == {'uploaded_file': ['The file is not a valid RDMO XML file.']}


def test_import_post_submit_malformed_xml(db, client, login, tmp_path):
    login('user')

    tmp_file_name = shutil.copy(xml_file_malformed, tmp_path)

    session = client.session
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    project_count = Project.objects.count()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'fields': ['title', 'catalog'], 'token': get_import_token(tmp_file_name)})

    assert response.status_code == 400
    assert response.json() == {'uploaded_file': ['The file is not a valid RDMO XML file.']}
    assert Project.objects.count() == project_count


@pytest.mark.parametrize('max_size', ['10b', '0'])
def test_upload_post_too_large(db, client, login, settings, max_size):
    settings.PROJECT_IMPORT_MAX_SIZE = max_size
    login('user')

    url = reverse(urlnames['upload'])
    with open(xml_file, 'rb') as fp:
        response = client.post(url, {'uploaded_file': fp})

    assert response.status_code == 400
    assert 'uploaded_file' in response.json()


def test_upload_post_restricted(db, client, login, settings):
    settings.PROJECT_CREATE_RESTRICTED = True
    login('user')

    url = reverse(urlnames['upload'])
    with open(xml_file, 'rb') as fp:
        response = client.post(url, {'uploaded_file': fp})

    assert response.status_code == 403


def test_import_get_preview_file(db, client, login, tmp_path):
    login('user')

    tmp_file_name = shutil.copy(xml_file_with_file, tmp_path)

    session = client.session
    session['project_imports.xml.file_name'] = 'file.xml'
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.get(url)

    assert response.status_code == 200
    data = response.json()

    # the file contains a title, a description and a catalog, which are all new
    assert data['changed'] == {'title': True, 'description': True, 'catalog': True}

    # the imported file is shown with its name, and since there is no current value, the value is changed
    assert len(data['values']) == 1
    value = data['values'][0]
    assert value['file_name'] == 'test.txt'
    assert value['value_display'] == f'test.txt ({filesizeformat(891)})'
    assert value['current'] is None
    assert value['changed'] is True


def test_import_post_submit_file(db, client, files, login, tmp_path):
    login('user')

    tmp_file_name = shutil.copy(xml_file_with_file, tmp_path)

    session = client.session
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    project_count = Project.objects.count()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'fields': ['title', 'catalog', 'values.0'], 'token': get_import_token(tmp_file_name)})

    assert response.status_code == 200
    assert Project.objects.count() == project_count + 1

    # the new project contains the value with the imported file
    project = Project.objects.order_by('-id').first()
    assert response.json() == {'redirect_url': reverse('project', args=[project.id])}
    assert project.values.count() == 1
    value = project.values.get()
    assert value.file_name == 'test.txt'
    with value.file.open('rb') as fp:
        assert fp.read() == Path(media_file).read_bytes()
