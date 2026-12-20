import pytest

from django.contrib.auth.models import User

from ..models import Invite, Project, Value
from ..utils import (
    compute_set_prefix_from_set_value,
    compute_value_maps,
    get_invite_email_project_path,
    render_attachments,
)


def test_compute_value_maps():
    first = Value(attribute_id=1, set_prefix='', set_index=0, collection_index=2)
    second = Value(attribute_id=1, set_prefix='', set_index=0, collection_index=1)
    nested = Value(attribute_id=1, set_prefix='0', set_index=1)
    other = Value(attribute_id=2, set_prefix='', set_index=0)

    attribute_values, attribute_sets, attribute_set_values = compute_value_maps(iter((first, nested, other, second)))

    assert attribute_values == {1: [first, nested, second], 2: [other]}
    assert attribute_sets == {
        1: {('', 0), ('0', 1)},
        2: {('', 0)},
    }
    assert attribute_set_values == {
        (1, '', 0): [first, second],
        (1, '0', 1): [nested],
        (2, '', 0): [other],
    }


def test_compute_value_maps_empty():
    assert compute_value_maps(iter(())) == ({}, {}, {})


GET_queries = [
    'page=2&title=project',
    'page=2',
    'title=project',
    '',
]

SET_VALUES = [
    ({'set_prefix': '', 'set_index': 1}, {'set_prefix': '0'}, '1'),
    ({'set_prefix': '', 'set_index': 1}, {'set_prefix': '0|0'}, '1|0'),
    ({'set_prefix': '', 'set_index': 1}, {'set_prefix': '0|0|0'}, '1|0|0'),
    ({'set_prefix': '', 'set_index': 2}, {'set_prefix': '0'}, '2'),
    ({'set_prefix': '', 'set_index': 2}, {'set_prefix': '0|0'}, '2|0'),
    ({'set_prefix': '', 'set_index': 2}, {'set_prefix': '0|0|0'}, '2|0|0'),
    ({'set_prefix': '0', 'set_index': 1}, {'set_prefix': '0|0'}, '0|1'),
    ({'set_prefix': '0', 'set_index': 1}, {'set_prefix': '0|0|0'}, '0|1|0'),
    ({'set_prefix': '0|0', 'set_index': 1}, {'set_prefix': '0|0|0'}, '0|0|1'),
]


@pytest.mark.parametrize('set_value, value, result', SET_VALUES)
def test_compute_set_prefix_from_set_value(set_value, value, result):
    assert compute_set_prefix_from_set_value(Value(**set_value), Value(**value)) == result


INVITE_EMAIL_PROJECT_PATHS = [
    (
        {
            'MULTISITE': False,
            'PROJECT_INVITE_USE_PROJECT_SITE': False,
            'user': 'current',
        },
        'http://testserver/projects/join/test-token/',
    ),
    (
        {
            'MULTISITE': False,
            'PROJECT_INVITE_USE_PROJECT_SITE': False,
            'user': None,
        },
        'http://testserver/projects/join/test-token/',
    ),
    (
        {
            'MULTISITE': False,
            'PROJECT_INVITE_USE_PROJECT_SITE': True,
            'user': 'current',
        },
        'http://example.com/projects/join/test-token/',
    ),
    (
        {
            'MULTISITE': False,
            'PROJECT_INVITE_USE_PROJECT_SITE': True,
            'user': None,
        },
        'http://example.com/projects/join/test-token/',
    ),
    (
        {
            'MULTISITE': True,
            'PROJECT_INVITE_USE_PROJECT_SITE': False,
            'user': 'current',
        },
        'http://testserver/projects/join/test-token/',
    ),
    (
        {
            'MULTISITE': True,
            'PROJECT_INVITE_USE_PROJECT_SITE': False,
            'user': 'other',
        },
        'http://foo.example.com/projects/join/test-token/',
    ),
    (
        {
            'MULTISITE': True,
            'PROJECT_INVITE_USE_PROJECT_SITE': False,
            'user': None,
        },
        'http://testserver/projects/join/test-token/',
    ),
    (
        {
            'MULTISITE': True,
            'PROJECT_INVITE_USE_PROJECT_SITE': True,
            'user': 'current',
        },
        'http://example.com/projects/join/test-token/',
    ),
    (
        {
            'MULTISITE': True,
            'PROJECT_INVITE_USE_PROJECT_SITE': True,
            'user': 'other',
        },
        'http://example.com/projects/join/test-token/',
    ),
    (
        {
            'MULTISITE': True,
            'PROJECT_INVITE_USE_PROJECT_SITE': True,
            'user': None,
        },
        'http://example.com/projects/join/test-token/',
    ),
]


@pytest.mark.parametrize('config, expected', INVITE_EMAIL_PROJECT_PATHS)
def test_get_invite_email_project_path(rf, db, settings, config, expected):
    settings.MULTISITE = config['MULTISITE']
    settings.PROJECT_INVITE_USE_PROJECT_SITE = config['PROJECT_INVITE_USE_PROJECT_SITE']

    # this is where testserver comes from:
    request = rf.get('/')

    project = Project.objects.get(pk=1)
    project.site.domain = 'example.com'

    invite_kwargs = {
        'project': project,
        'role': 'author',
    }

    if config['user'] is not None:
        if config['user'] == 'current':
            user = User.objects.get(username='user')
        else:
            user = User.objects.get(username='foo-user')

        invite_kwargs['user'] = user

    else:
        invite_kwargs['email'] = 'invite@example.com'

    invite = Invite(**invite_kwargs)
    invite.token = 'test-token'

    assert get_invite_email_project_path(request, invite) == expected


def test_render_attachments_without_catalog(db, rf):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    attachments = render_attachments(
        rf.get('/'),
        project,
        {
            'attachments_snapshot': None,
            'attachments_format': 'html',
            'attachments_answers': True,
            'attachments_views': [],
            'attachments_files': [],
        },
    )
    assert len(attachments) == 1
    assert b'This project has no catalogue.' in attachments[0][1]
    assert attachments[0][2] == 'text/html'
