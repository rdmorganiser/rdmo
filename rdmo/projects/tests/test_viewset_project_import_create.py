import shutil
from pathlib import Path

import pytest

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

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
    'upload': 'v1-projects:project-create-upload',
}

xml_file = 'testing/xml/project.xml'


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


@pytest.mark.parametrize('username', users)
def test_upload_render(db, client, login, username):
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
    response = client.post(url)

    if username == 'anonymous':
        assert response.status_code == 401
    else:
        assert response.status_code == 200



def test_import_post_cancel(db, client, login, tmp_path):
    login('user')

    tmp_file_name = shutil.copy(xml_file, tmp_path)

    session = client.session
    session['project_imports.xml.file_name'] = 'project.xml'
    session['project_imports.xml.tmp_file_name'] = str(tmp_file_name)
    session.save()

    url = reverse(urlnames['import'], args=['xml'])
    response = client.post(url, {'cancel': ''})

    assert response.status_code == 200
    assert response.json() == {'cancel': True}

    # the uploaded file and the data in the session are removed
    assert not Path(tmp_file_name).exists()
    assert client.session.get('project_imports.xml.file_name') is None
    assert client.session.get('project_imports.xml.tmp_file_name') is None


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
    assert data['current'] is None
    assert all(snapshot['current'] is None for snapshot in data['snapshots'])

    values = data['values'] + [value for snapshot in data['snapshots'] for value in snapshot['values']]
    assert values
    assert all(value['current'] is None for value in values)
    assert all('value_and_unit' in value for value in values)
    assert any(value['question'] for value in values)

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


def test_upload_post_restricted(db, client, login, settings):
    settings.PROJECT_CREATE_RESTRICTED = True
    login('user')

    url = reverse(urlnames['upload'])
    with open(xml_file, 'rb') as fp:
        response = client.post(url, {'uploaded_file': fp})

    assert response.status_code == 403
