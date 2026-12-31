import pytest

from django.db import transaction
from django.urls import reverse

from ..models import Project, Value
from ..set_operations import copy_value_set, delete_value_set, reuse_value_set
from ..signals import value_created, value_deleted, value_set_copied, value_set_deleted, value_updated

pytestmark = pytest.mark.django_db


@pytest.fixture
def events():
    received = []

    def record(sender, signal, **kwargs):
        received.append((sender, signal, kwargs))

    signals = [value_created, value_updated, value_deleted, value_set_copied, value_set_deleted]
    for signal in signals:
        signal.connect(record, sender=Value)
    yield received
    for signal in signals:
        signal.disconnect(record, sender=Value)


selector = {'page_id': 87, 'element_type': 'questionset', 'element_id': 90, 'set_prefix': '0', 'set_index': 1}


@pytest.fixture
def project():
    return Project.objects.get(pk=1)


def test_block_events(project, events, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        result = copy_value_set(project, selector)
        assert not events

    ids = tuple(v.pk for v in result.created)
    assert ids
    assert [signal for _, signal, _ in events] == [value_created] * len(ids) + [value_set_copied]
    assert tuple(data['instance'].pk for _, _, data in events[:-1]) == ids
    assert events[-1][2] == {
        'project': project,
        'source_project': project,
        'source_snapshot': None,
        'element': result.source.element,
        'source_set_prefix': '0',
        'source_set_index': 1,
        'destination_set_prefix': '0',
        'destination_set_index': 2,
        'created_value_ids': ids,
        'updated_value_ids': (),
        'deleted_value_ids': (),
        'is_reuse': False,
    }
    events.clear()
    with django_capture_on_commit_callbacks(execute=True):
        delete_value_set(project, selector | {'set_index': 2})
        assert not events
    assert [signal for _, signal, _ in events] == [value_deleted] * len(ids) + [value_set_deleted]
    assert set(events[-1][2]['deleted_value_ids']) == set(ids)
    assert events[-1][2]['destination_set_index'] is None
    assert not Value.objects.filter(pk__in=ids).exists()


def test_no_changes(project, events, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        delete_value_set(project, selector)
    events.clear()
    with django_capture_on_commit_callbacks(execute=True):
        delete_value_set(project, selector)
    assert not events


def test_outer_rollback(project, events, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True), transaction.atomic():
        delete_value_set(project, selector)
        transaction.set_rollback(True)
    assert not events
    assert project.values.filter(pk=439).exists()


def test_receiver_failure(project, events, django_capture_on_commit_callbacks, caplog):
    def fail(**kwargs):
        raise RuntimeError('plugin failure')

    value_created.connect(fail)
    value_set_copied.connect(fail)
    try:
        with django_capture_on_commit_callbacks(execute=True):
            result = copy_value_set(project, selector)
    finally:
        value_created.disconnect(fail)
        value_set_copied.disconnect(fail)
    assert 'plugin failure' in caplog.text
    assert events[-1][1] == value_set_copied
    assert project.values.filter(
        snapshot=None, attribute_id=108, set_prefix='0', set_index=result.destination.set_index
    ).exists()


def test_tab_api(client, login, events, django_capture_on_commit_callbacks):
    login('owner')
    url = reverse('v1-projects:project-value-copy-set', args=[1])
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(url, {'copy_set_value': 84, 'attribute': 79, 'set_prefix': '', 'set_index': 2})
        assert response.status_code == 201
    assert len(events) == 1
    assert events[0][1] == value_set_copied
    assert events[0][2]['created_value_ids'] == tuple(v['id'] for v in response.json())
    with django_capture_on_commit_callbacks(execute=True):
        client.delete(reverse('v1-projects:project-value-delete-set', args=[1, response.json()[0]['id']]))
    assert [event[1] for event in events] == [value_set_copied, value_set_deleted]


def test_snapshot_reuse(events, django_capture_on_commit_callbacks):
    original = Value.objects.get(pk=148)
    Value.objects.create(project_id=1, snapshot_id=1, attribute_id=108, set_prefix='1', text='snapshot')
    marker = Value.objects.create(project_id=11, attribute_id=79)
    empty = Value.objects.create(project_id=11, attribute_id=108, set_prefix='0')
    with django_capture_on_commit_callbacks(execute=True):
        result = reuse_value_set(original, marker)
    assert len(events) == 1
    data = events[0][2]
    assert data['is_reuse']
    assert data['source_snapshot'] == original.snapshot
    assert data['project'] == marker.project
    assert data['source_project'] == original.project
    assert data['updated_value_ids'] == (empty.pk,)
    assert data['created_value_ids'] == tuple(v.pk for v in result.created)


def test_copy_rolls_back_with_outer_transaction(project, events, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True), transaction.atomic():
        result = copy_value_set(project, selector)
        assert not events
        transaction.set_rollback(True)
    assert not events
    assert not project.values.filter(
        snapshot=None, attribute_id=108, set_prefix='0', set_index=result.destination.set_index
    ).exists()


def test_reuse_without_changes(events, django_capture_on_commit_callbacks):
    source = Value.objects.get(pk=84)
    marker = Value.objects.create(project_id=11, attribute_id=79)
    with django_capture_on_commit_callbacks(execute=True):
        reuse_value_set(source, marker)
    assert len(events) == 1
    events.clear()
    with django_capture_on_commit_callbacks(execute=True):
        result = reuse_value_set(source, marker)
    assert not result.created
    assert not result.updated
    assert not events
