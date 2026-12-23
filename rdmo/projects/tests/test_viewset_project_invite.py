import pytest

from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse

from rdmo.core.exceptions import SendMailException

from ..models import Invite, Membership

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

view_invite_permission_map = {
    'owner': [1],
    'manager': [],
    'author': [],
    'guest': [],
    'api': [1, 11],
    'site': [1, 11],
}

add_invite_permission_map = change_invite_permission_map = delete_invite_permission_map = {
    'owner': [1],
    'api': [1, 11],
    'site': [1, 11],
}

urlnames = {
    'list': 'v1-projects:project-invite-list',
    'detail': 'v1-projects:project-invite-detail',
    'lookup': 'v1-projects:project-invite-lookup',
}

projects = [1, 11]
invites = [1, 2]
excluded_invite_ids = [1, 2]


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_list(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    response = client.get(url)

    if project_id in view_invite_permission_map.get(username, []):
        assert response.status_code == 200

        if username == 'user':
            assert sorted([item['id'] for item in response.json()]) == []
        else:
            values_list = Invite.objects.filter(project_id=project_id).order_by('id').values_list('id', flat=True)
            assert sorted([item['id'] for item in response.json()]) == list(values_list)
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('invite_id', invites)
def test_detail(db, client, username, password, project_id, invite_id):
    client.login(username=username, password=password)
    invite = Invite.objects.filter(project_id=project_id, id=invite_id).first()

    url = reverse(urlnames['detail'], args=[project_id, invite_id])
    response = client.get(url)

    if invite and project_id in view_invite_permission_map.get(username, []):
        assert response.status_code == 200

        response_data = response.json()

        assert response_data['id'] == invite_id
        assert response_data['user']['first_name']
        assert response_data['user']['last_name']

    else:
        assert response.status_code == 404


@pytest.mark.parametrize('project_send_invite', [True, False])
@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_user(db, client, settings, project_send_invite, username, password, project_id):
    settings.PROJECT_SEND_INVITE = project_send_invite

    Invite.objects.all().delete()

    client.login(username=username, password=password)

    user = get_user_model().objects.get(username='user')

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'user': user.pk,
        'role': 'guest',
    }
    response = client.post(url, data)

    if project_id in add_invite_permission_map.get(username, []):
        assert response.status_code == 201

        assert Invite.objects.get(project_id=project_id, user=user, role='guest')
        assert not Membership.objects.filter(project_id=project_id, user=user, role='guest').exists()
        assert len(mail.outbox) == (1 if project_send_invite else 0)
    else:
        if project_id in view_invite_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        assert not Invite.objects.exists()
        assert len(mail.outbox) == 0


@pytest.mark.parametrize('project_send_invite', [True, False])
@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_email(db, client, settings, project_send_invite, username, password, project_id):
    settings.PROJECT_SEND_INVITE = project_send_invite

    Invite.objects.all().delete()

    client.login(username=username, password=password)

    user = get_user_model().objects.get(username='user')

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'email': user.email,
        'role': 'guest',
    }
    response = client.post(url, data)

    if project_id in add_invite_permission_map.get(username, []):
        assert response.status_code == 201

        assert Invite.objects.get(project_id=project_id, user=user, role='guest')
        assert not Membership.objects.filter(project_id=project_id, user=user, role='guest').exists()
        assert len(mail.outbox) == (1 if project_send_invite else 0)
    else:
        if project_id in view_invite_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        assert not Invite.objects.exists()
        assert len(mail.outbox) == 0


@pytest.mark.parametrize('project_send_invite', [True, False])
@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_with_lookup_as_username(db, client, settings, project_send_invite, username, password, project_id):
    settings.PROJECT_SEND_INVITE = project_send_invite

    Invite.objects.all().delete()

    client.login(username=username, password=password)

    user = get_user_model().objects.get(username='user')

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'lookup': user.username,
        'role': 'guest',
    }
    response = client.post(url, data)

    if project_id in add_invite_permission_map.get(username, []):
        assert response.status_code == 201

        response_data = response.json()

        assert response_data['user']['first_name']
        assert response_data['user']['last_name']
        assert response_data['user']['email']

        assert Invite.objects.get(project_id=project_id, user=user, role='guest')
        assert not Membership.objects.filter(project_id=project_id, user=user, role='guest').exists()
        assert len(mail.outbox) == (1 if project_send_invite else 0)
    else:
        if project_id in view_invite_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        assert not Invite.objects.exists()
        assert len(mail.outbox) == 0


@pytest.mark.parametrize('project_send_invite', [True, False])
@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_with_lookup_as_email_on_existing_user(
    db,
    client,
    settings,
    project_send_invite,
    username,
    password,
    project_id,
):
    settings.PROJECT_SEND_INVITE = project_send_invite

    Invite.objects.all().delete()

    client.login(username=username, password=password)

    user = get_user_model().objects.get(username='user')

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'lookup': 'user@example.com',
        'role': 'guest',
    }
    response = client.post(url, data)

    if project_id in add_invite_permission_map.get(username, []):
        assert response.status_code == 201

        response_data = response.json()

        assert response_data['user']['first_name']
        assert response_data['user']['last_name']
        assert response_data['user']['email']

        assert Invite.objects.get(project_id=project_id, user=user, role='guest')
        assert not Membership.objects.filter(project_id=project_id, user=user, role='guest').exists()
        assert len(mail.outbox) == (1 if project_send_invite else 0)

    else:
        if project_id in view_invite_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        assert not Invite.objects.exists()
        assert len(mail.outbox) == 0


@pytest.mark.parametrize('project_send_invite', [True, False])
@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create_with_lookup_as_email_on_non_existing_user(
    db,
    client,
    settings,
    project_send_invite,
    username,
    password,
    project_id,
):
    settings.PROJECT_SEND_INVITE = project_send_invite

    Invite.objects.all().delete()

    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    data = {
        'lookup': 'nosuchuser@example.com',
        'role': 'guest',
    }
    response = client.post(url, data)

    if project_id in add_invite_permission_map.get(username, []):
        if project_send_invite:
            assert response.status_code == 201
            assert 'id' in response.json()
            assert 'timestamp' in response.json()
            assert response.json()['user'] is None
            assert response.json()['email'] == data['lookup']
            assert response.json()['role'] == data['role']

            assert Invite.objects.get(project_id=project_id, email='nosuchuser@example.com', role='guest')
            assert len(mail.outbox) == 1

        else:
            assert response.status_code == 400
            assert response.json()['lookup'][0] == 'No user account found.'

            assert not Invite.objects.exists()
            assert len(mail.outbox) == 0
    else:
        if project_id in view_invite_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        assert not Invite.objects.exists()
        assert len(mail.outbox) == 0


@pytest.mark.parametrize('is_member', [True, False])
def test_create_lookup_username_shared_email(db, client, is_member):
    # a different account uses the same email address, and might already be a member of the project
    user = get_user_model().objects.get(username='user')
    other_user = get_user_model().objects.create_user(username='same-email', email=user.email)
    if is_member:
        Membership.objects.create(project_id=1, user=other_user, role='guest')

    client.login(username='owner', password='owner')
    url = reverse(urlnames['list'], args=[1])
    response = client.post(url, {'lookup': 'user', 'role': 'guest'})

    assert response.status_code == 201
    invite = Invite.objects.exclude(id__in=excluded_invite_ids).get()
    assert invite.user == user
    assert invite.email == user.email


@pytest.mark.parametrize('field', ['email', 'lookup'])
def test_create_error_shared_email(db, client, field):
    user = get_user_model().objects.get(username='user')
    get_user_model().objects.create_user(username='same-email', email=user.email)

    client.login(username='owner', password='owner')
    url = reverse(urlnames['list'], args=[1])
    response = client.post(url, {field: user.email, 'role': 'guest'})

    assert response.status_code == 400
    assert response.json()[field] == ['Multiple user accounts found with that email address.']
    assert not Invite.objects.exclude(id__in=excluded_invite_ids).exists()


def test_create_email_mail_send_error(db, client, settings, mocker):
    settings.PROJECT_SEND_INVITE = True
    client.login(username='owner', password='owner')

    reason = "{'name@non-existent-domain.abc': (550, b'Domain not found')}"
    mocker.patch(
        'rdmo.projects.utils.send_mail',
        side_effect=SendMailException(reason),
    )

    url = reverse(urlnames['list'], args=[1])
    response = client.post(
        url,
        {
            'email': 'name@non-existent-domain.abc',
            'role': 'guest',
        },
    )

    assert response.status_code == 400
    assert response.json()['non_field_errors'][0] == f'Could not send email: {reason}'
    assert not Invite.objects.exclude(id__in=excluded_invite_ids).exists()


def test_create_error(db, client):
    client.login(username='owner', password='owner')

    url = reverse(urlnames['list'], args=[1])
    data = {
        'role': 'guest',
    }
    response = client.post(url, data)
    assert response.status_code == 400
    assert response.json()['non_field_errors'][0] == (
        'Either a user account, an email address or a lookup must be provided.'
    )


def test_create_error_user(db, client):
    client.login(username='owner', password='owner')

    url = reverse(urlnames['list'], args=[1])
    data = {
        'user': 800,
        'role': 'guest',
    }
    response = client.post(url, data)
    assert response.status_code == 400
    assert 'Invalid pk' in response.json()['user'][0]


def test_create_error_user_and_email(db, client):
    client.login(username='owner', password='owner')

    url = reverse(urlnames['list'], args=[1])
    data = {
        'user': 1,
        'email': 'user@example.com',
        'role': 'guest',
    }
    response = client.post(url, data)
    assert response.status_code == 400
    assert response.json()['non_field_errors'][0] == 'User account and email address are mutually exclusive.'


@pytest.mark.parametrize('project_send_invite', [True, False])
@pytest.mark.parametrize(
    'lookup,expected_error',
    [
        ('nosuchuser', 'No user account found.'),
        ('bad@mail', 'Enter a valid email address.'),
    ],
)
def test_create_lookup_error_invalid(db, client, settings, lookup, expected_error, project_send_invite):
    settings.PROJECT_SEND_INVITE = project_send_invite
    client.login(username='owner', password='owner')
    url = reverse(urlnames['list'], args=[1])

    data = {
        'lookup': lookup,
        'role': 'guest',
    }
    response = client.post(url, data)
    assert response.status_code == 400
    err = response.json()
    assert 'lookup' in err
    assert err['lookup'][0] == expected_error


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('invite_id', invites)
def test_update(db, client, username, password, project_id, invite_id):
    client.login(username=username, password=password)
    invite = Invite.objects.filter(project_id=project_id, id=invite_id).first()

    url = reverse(urlnames['detail'], args=[project_id, invite_id])
    data = {
        'role': 'guest',
    }
    response = client.put(url, data, content_type='application/json')

    if invite and project_id in change_invite_permission_map.get(username, []):
        assert response.status_code == 200
    elif invite and project_id in view_invite_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
@pytest.mark.parametrize('invite_id', invites)
def test_delete(db, client, username, password, project_id, invite_id):
    client.login(username=username, password=password)
    invite = Invite.objects.filter(project_id=project_id, id=invite_id).first()

    url = reverse(urlnames['detail'], args=[project_id, invite_id])
    response = client.delete(url)

    if invite and project_id in delete_invite_permission_map.get(username, []):
        assert response.status_code == 204
    elif invite and project_id in view_invite_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404
