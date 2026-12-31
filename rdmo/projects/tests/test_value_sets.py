from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import urlencode

import pytest

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import connection, connections, transaction
from django.db.models.signals import post_delete
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from rdmo.questions.models import Page, PageQuestionSet, Question, QuestionSet

from ..exceptions import SetConflict
from ..models import Project, Value
from ..set_operations import copy_value_set, delete_value_set, reuse_value_set
from ..sets import ValueSets

pytestmark = pytest.mark.django_db

selector = {'page_id': 87, 'element_type': 'questionset', 'element_id': 90, 'set_prefix': '0', 'set_index': 1}


def block(**kwargs):
    sets = ValueSets(Project.objects.get(pk=1))
    return sets.get_values(sets.get_by_element(**(selector | kwargs)))


def answer(attribute, prefix, index, **kwargs):
    return Value.objects.create(project_id=1, attribute_id=attribute, set_prefix=prefix, set_index=index, **kwargs)


@pytest.mark.parametrize('index', [1, 10, 11])
def test_filter_block(index):
    direct = answer(108, '0', index, text='direct', collection_index=3)
    nested = answer(112, f'0|{index}', 1, text='nested')
    answer(108, f'0|{index}', 1, text='wrong depth')
    answer(112, '0', index, text='wrong depth')
    answer(112, f'0|{index}0', 1, text='sibling')
    answer(1, '0', index, text='unrelated')
    values = block(set_index=index)
    assert {v for v in values if v.pk >= direct.pk} == {direct, nested}


def test_filter_shared_tabs():
    tab = block(element_type='page', element_id=87, set_prefix='', set_index=0)
    marker = Value.objects.get(pk=84)
    answers = Value.objects.all().filter_set(marker, marker.project.catalog)
    assert answers.count() == 33
    assert set(tab) == {marker, *answers}


def test_reused_block():
    PageQuestionSet.objects.create(page_id=87, questionset_id=90)
    with pytest.raises(SetConflict):
        block()


def test_indistinguishable_answers():
    PageQuestionSet.objects.create(page_id=108, questionset_id=90)
    original = set(Value.objects.values_list('pk', flat=True))
    with pytest.raises(SetConflict):
        delete_value_set(Project.objects.get(pk=1), selector)
    assert set(Value.objects.values_list('pk', flat=True)) == original


def test_nested_copy_and_delete():
    answer(112, '0|11', 0, text='sibling with no direct answers')
    answer(112, '0|1', 10, option_id=3, text='nested', collection_index=1)
    answer(112, '0|1', 10, option_id=3, text='another', collection_index=2)
    result = copy_value_set(Project.objects.get(pk=1), selector)
    assert result.destination.set_index == 12
    assert {(v.text, v.collection_index) for v in result.created if v.set_index == 10} == {
        ('nested', 1),
        ('another', 2),
    }
    child = selector | {'element_id': 89, 'ancestor_ids': [90], 'set_prefix': '0|12', 'set_index': 10}
    assert len(delete_value_set(Project.objects.get(pk=1), child).deleted) == 2
    assert Value.objects.filter(set_prefix='0|11', text='sibling with no direct answers').exists()
    assert Value.objects.filter(set_prefix='0|1', text='nested').exists()


def test_snapshot_source():
    value = Value.objects.get(pk=148)
    result = copy_value_set(value.project, value)
    assert result.created
    assert all(v.snapshot is None for v in result.created)
    with pytest.raises(ValidationError):
        delete_value_set(value.project, value)
    assert Value.objects.filter(pk=value.pk).exists()


@pytest.fixture
def attachment(files):
    value = answer(108, '0', 1, collection_index=4, value_type='file')
    value.file.save('example.txt', ContentFile(b'original'))
    return value


def test_copy_file(attachment, django_capture_on_commit_callbacks):
    result = copy_value_set(Project.objects.get(pk=1), selector)
    (copied,) = [v for v in result.created if v.file]
    assert copied.file.name != attachment.file.name
    assert copied.file.read() == b'original'
    with django_capture_on_commit_callbacks(execute=True):
        delete_value_set(result.destination.project, selector | {'set_index': result.destination.set_index})
    assert not copied.file.storage.exists(copied.file.name)
    assert attachment.file.read() == b'original'


def test_shared_file(attachment, django_capture_on_commit_callbacks):
    answer(108, '0', 11, file=attachment.file.name)
    with django_capture_on_commit_callbacks(execute=True):
        delete_value_set(Project.objects.get(pk=1), selector | {'set_index': 11})
    assert attachment.file.read() == b'original'


def test_file_quota(attachment, settings):
    settings.PROJECT_FILE_QUOTA = '1 B'
    before = Value.objects.count()
    with pytest.raises(ValidationError):
        copy_value_set(Project.objects.get(pk=1), selector)
    assert Value.objects.count() == before


def test_file_rollback(attachment, files, monkeypatch, django_capture_on_commit_callbacks):
    original = Value.save
    before = set(files.rglob('*.txt'))
    count = Value.objects.count()

    def fail_after_write(value, *args, **kwargs):
        if value.file:
            raise OSError('database save failed')
        original(value, *args, **kwargs)

    monkeypatch.setattr(Value, 'save', fail_after_write)
    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks,
        pytest.raises(OSError, match='database save failed'),
    ):
        copy_value_set(Project.objects.get(pk=1), selector)
    assert not callbacks
    assert set(files.rglob('*.txt')) == before
    assert Value.objects.count() == count
    assert attachment.file.read() == b'original'


def test_delete_rollback(attachment, django_capture_on_commit_callbacks):
    before = set(Value.objects.values_list('pk', flat=True))

    def fail(**kwargs):
        raise RuntimeError

    post_delete.connect(fail, sender=Value)
    try:
        with django_capture_on_commit_callbacks(execute=True) as callbacks, pytest.raises(RuntimeError):
            delete_value_set(Project.objects.get(pk=1), selector)
    finally:
        post_delete.disconnect(fail, sender=Value)
    assert not callbacks
    assert set(Value.objects.values_list('pk', flat=True)) == before
    assert attachment.file.read() == b'original'


@pytest.mark.parametrize('opposite_directions', [False, True])
def test_concurrent_copy(opposite_directions):
    if not connection.features.has_select_for_update:
        pytest.skip('Requires row locking')
    barrier = Barrier(2)

    # Worker transactions need committed data. Use a separate project on a
    # separate connection without flushing the session fixtures used by xdist.
    def exercise():
        projects = [
            Project.objects.create(title='Concurrent set copies', catalog_id=1)
            for _ in range(2 if opposite_directions else 1)
        ]
        try:
            for project in projects:
                Value.objects.create(project=project, attribute_id=79, text='tab')
                Value.objects.create(project=project, attribute_id=112, option_id=3, set_prefix='0|1')
            first, last = projects[0].pk, projects[-1].pk
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(copy, first, last), pool.submit(copy, last, first)]
                indices = sorted(f.result(timeout=30) for f in futures)
            if opposite_directions:
                assert indices == [1, 1]
                for project in projects:
                    assert project.values.filter(attribute_id=112, set_prefix='1|1').count() == 1
            else:
                assert indices == [2, 3]
                assert sorted(projects[0].values.filter(attribute_id=112).values_list('set_prefix', flat=True)) == [
                    '0|1',
                    '0|2',
                    '0|3',
                ]
        finally:
            for project in projects:
                project.delete()
            connections.close_all()

    def copy(project_id, target_id):
        try:
            project = Project.objects.get(pk=project_id)
            barrier.wait(timeout=15)
            if opposite_directions:
                source = project.values.get(attribute_id=79, set_index=0)
                marker = Value(project_id=target_id, attribute_id=79, set_index=1)
                return copy_value_set(project, source, new_set_value=marker).destination.set_index
            return copy_value_set(project, selector).destination.set_index
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(exercise).result(timeout=60)


@pytest.fixture
def url():
    return reverse('v1-projects:project-value-copy-set', args=[1])


def test_element_copy_delete(client, login, url):
    login('owner')
    response = client.post(
        url, selector | {'minimum_set_index': 12, 'expected_value_id': 439}, content_type='application/json'
    )
    assert response.status_code == 201
    data = response.json()
    assert data['set_prefix'] == '0'
    assert data['set_index'] == 12
    ids = {v['id'] for v in data['values']}
    assert ids == {v.pk for v in block(set_index=12)}
    assert Value.objects.filter(pk__in=ids, set_prefix='0|12').exists()
    query = urlencode(selector | {'set_index': 12, 'expected_value_id': min(ids)})
    assert client.delete(f'{url}?{query}').status_code == 204
    assert not Value.objects.filter(pk__in=ids).exists()


@pytest.mark.parametrize(
    'invalid',
    [
        {'element_type': 'question'},
        {'page_id': 97},
        {'element_id': 9999},
        {'set_index': -1},
        {'set_prefix': '0|1'},
        {'set_prefix': '00'},
        {'set_prefix': '-1'},
        {'ancestor_ids': [90]},
        {'element_id': 102, 'set_prefix': '0|1'},
        {'snapshot': 1},
        {'project': 11},
        {'copy_set_value': 84},
    ],
)
def test_invalid_selector(client, login, url, invalid):
    login('owner')
    before = set(Value.objects.values_list('pk', flat=True))
    data = selector | {'expected_value_id': 439} | invalid
    assert client.post(url, data, content_type='application/json').status_code == 400
    assert client.delete(f'{url}?{urlencode(data, doseq=True)}').status_code == 400
    assert set(Value.objects.values_list('pk', flat=True)) == before


@pytest.mark.parametrize('username', ['guest', 'user', 'anonymous', 'example-manager'])
def test_permission(client, login, url, username, settings):
    settings.MULTISITE = True
    if username == 'example-manager':
        Project.objects.filter(pk=1).update(site_id=2)
    login(username)
    before = set(Value.objects.values_list('pk', flat=True))
    data = selector | {'expected_value_id': 439}
    assert client.post(url, data, content_type='application/json').status_code in (401, 403, 404)
    assert client.delete(f'{url}?{urlencode(data)}').status_code in (401, 403, 404)
    assert set(Value.objects.values_list('pk', flat=True)) == before


def test_reuse_collection():
    source = Value.objects.get(pk=84)
    marker = Value.objects.create(project_id=11, attribute_id=79)
    placeholder = Value.objects.create(project_id=11, attribute_id=110, set_prefix='0')
    Value.objects.create(project_id=11, attribute_id=110, set_prefix='0', set_index=1, external_id='keep')
    result = reuse_value_set(source, marker)
    assert placeholder in result.updated
    assert {v.collection_index for v in marker.project.values.all() if v.attribute_id == 110 and v.set_index == 0} == {
        0,
        1,
    }
    protected = [v for v in marker.project.values.all() if v.attribute_id == 110 and v.set_index == 1]
    assert [v.external_id for v in protected] == ['keep']


def test_missing_source_file(attachment, django_capture_on_commit_callbacks):
    attachment.file.storage.delete(attachment.file.name)
    before = Value.objects.count()
    with django_capture_on_commit_callbacks(execute=True) as callbacks, pytest.raises(FileNotFoundError):
        copy_value_set(Project.objects.get(pk=1), selector)
    assert not callbacks
    assert Value.objects.count() == before


def test_nested_delete_parameters(client, login, url):
    login('owner')
    query = urlencode(
        selector
        | {'element_id': 89, 'set_prefix': '0|1', 'ancestor_ids': [90], 'set_index': 0, 'expected_value_id': 461},
        doseq=True,
    )
    assert client.delete(f'{url}?{query}&set_index=1').status_code == 400
    assert client.delete(f'{url}?{query}').status_code == 204
    assert not Value.objects.filter(pk=461).exists()
    assert Value.objects.filter(pk=439).exists()


def test_stale_destination(client, login, url):
    login('owner')
    answer(112, '2|0', 0, text='orphan')
    before = Value.objects.count()
    data = {'copy_set_value': 84, 'attribute': 79, 'set_prefix': '', 'set_index': 2}
    assert client.post(url, data, content_type='application/json').status_code == 409
    assert Value.objects.count() == before


def test_tab_element_api(client, login, url):
    login('owner')
    data = selector | {'element_type': 'page', 'element_id': 87, 'set_prefix': '', 'expected_value_id': 85}
    response = client.post(url, data, content_type='application/json')
    assert response.status_code == 201
    assert len(response.json()['values']) == 35
    assert response.json()['set_index'] == 2
    copied_id = response.json()['values'][0]['id']
    assert (
        client.delete(f'{url}?{urlencode(data | {"set_index": 2, "expected_value_id": copied_id})}').status_code == 204
    )
    assert Value.objects.filter(pk=85).exists()


def test_snapshot_set_value_rejected_for_reuse_and_deletion(client, login, url):
    login('owner')
    data = {'copy_set_value': 84, 'id': 148}
    assert client.post(url, data, content_type='application/json').status_code == 404
    assert client.delete(reverse('v1-projects:project-value-delete-set', args=[1, 148])).status_code == 404
    assert Value.objects.filter(pk=148).exists()


def test_failure_on_second_file(attachment, files, monkeypatch, django_capture_on_commit_callbacks):
    second = answer(108, '0', 1, collection_index=5, value_type='file')
    second.file.save('second.txt', ContentFile(b'second'))
    before = set(files.rglob('*.txt'))
    count = Value.objects.count()
    storage = attachment.file.storage
    save = storage.save

    def fail_second(name, content, **kwargs):
        if name.endswith('second.txt'):
            raise OSError('storage unavailable')
        return save(name, content, **kwargs)

    monkeypatch.setattr(storage, 'save', fail_second)
    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks,
        pytest.raises(OSError, match='storage unavailable'),
    ):
        copy_value_set(Project.objects.get(pk=1), selector)
    assert not callbacks
    assert set(files.rglob('*.txt')) == before
    assert Value.objects.count() == count
    assert attachment.file.read() == b'original'
    assert second.file.read() == b'second'


def test_different_site_source(client, login, url, settings):
    settings.MULTISITE = True
    login('example-manager')
    other = Project.objects.create(site_id=2, catalog_id=1, title='Different site')
    source = Value.objects.create(project=other, attribute_id=79)
    count = Value.objects.count()
    data = {'copy_set_value': source.pk, 'attribute': 79, 'set_prefix': '', 'set_index': 2}
    assert client.post(url, data, content_type='application/json').status_code == 404
    assert Value.objects.count() == count


def test_stale_source_does_not_affect_replacement(client, login, url):
    login('owner')
    stale = selector | {'expected_value_id': 439}
    delete_url = f'{url}?{urlencode(stale)}'
    assert client.delete(delete_url).status_code == 204
    response = client.post(url, selector | {'set_index': 0, 'expected_value_id': 437}, content_type='application/json')
    assert response.status_code == 201
    assert response.json()['set_index'] == stale['set_index']
    ids = {value['id'] for value in response.json()['values']}
    assert ids

    assert client.delete(delete_url).status_code == 409
    assert client.post(url, stale, content_type='application/json').status_code == 409
    assert set(Value.objects.filter(pk__in=ids).values_list('pk', flat=True)) == ids


@pytest.mark.parametrize('source', [84, 148, None], ids=['tab', 'snapshot', 'page'])
def test_copy_tab_skips_removed_options(client, login, url, source):
    login('owner')
    # Question 47 has saved answers in both the current project and its snapshot.
    Question.objects.get(pk=47).optionsets.clear()
    if source is None:
        data = selector | {
            'element_type': 'page',
            'element_id': 87,
            'set_prefix': '',
            'set_index': 0,
            'expected_value_id': 84,
        }
    else:
        data = {'copy_set_value': source, 'attribute': 79, 'set_prefix': '', 'set_index': 2}
    response = client.post(url, data, content_type='application/json')
    assert response.status_code == 201
    copied = Value.objects.filter(project_id=1, snapshot=None, set_prefix='', set_index=2)
    assert copied.filter(attribute_id=79).exists()
    assert not copied.filter(attribute_id=74).exists()


def test_copy_custom_option(client, login, url):
    login('owner')
    # Question 98 accepts custom text even with a static optionset.
    Value.objects.filter(pk=461).update(option=None, text='Custom answer')
    response = client.post(url, selector | {'expected_value_id': 461}, content_type='application/json')
    assert response.status_code == 201
    assert Value.objects.filter(project_id=1, set_prefix='0|2', text='Custom answer', option=None).exists()


def test_reuse_preserves_destination_metadata(client, login):
    login('owner')
    marker = Value.objects.create(project_id=1, attribute_id=79, set_index=2)
    placeholder = answer(108, '2', 0, disabled=True, unit='kg', set_collection=False)
    response = client.post(
        reverse('v1-projects:project-value-copy-set', args=[1]),
        {'copy_set_value': 84, 'id': marker.pk},
        content_type='application/json',
    )
    assert response.status_code == 201
    placeholder.refresh_from_db()
    assert placeholder.text == 'a0'
    assert placeholder.disabled
    assert placeholder.unit == 'kg'
    assert placeholder.set_collection is False


def test_copy_inside_atomic_request(client, login, url, monkeypatch, django_capture_on_commit_callbacks, attachment):
    monkeypatch.setitem(connection.settings_dict, 'ATOMIC_REQUESTS', True)
    login('owner')
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(url, selector | {'expected_value_id': attachment.pk}, content_type='application/json')
    assert response.status_code == 201
    assert Value.objects.exclude(pk=attachment.pk).filter(set_prefix='0', set_index=2, value_type='file').exists()


def test_filter_set_keeps_queryset_lazy(django_assert_num_queries):
    value = Value.objects.select_related('project__catalog').get(pk=84)
    value.project.catalog.prefetch_elements()
    with django_assert_num_queries(0):
        values = Value.objects.filter(attribute_id=108).filter_set(value, value.project.catalog)
    assert set(values.values_list('attribute_id', flat=True)) == {108}


def test_copy_tab_by_set_value_query_count(client, login, url):
    login('owner')
    with CaptureQueriesContext(connection) as queries:
        response = client.post(
            url, {'copy_set_value': 84, 'attribute': 79, 'set_index': 2}, content_type='application/json'
        )
    assert response.status_code == 201
    assert len(response.json()) == 34
    assert sum(query['sql'].lstrip().upper().startswith('SELECT') for query in queries) <= 75


def test_copy_tab_with_answers_and_no_marker(client, login, url):
    login('owner')
    Value.objects.filter(pk=84).delete()
    response = client.post(
        url,
        selector
        | {
            'element_type': 'page',
            'element_id': 87,
            'set_prefix': '',
            'set_index': 0,
            'expected_value_id': 437,
            'title': 'Named copy',
        },
        content_type='application/json',
    )
    assert response.status_code == 201
    assert len(response.json()['values']) == 34
    assert Value.objects.filter(project_id=1, attribute_id=79, set_index=2, text='Named copy').exists()
    assert Value.objects.filter(project_id=1, attribute_id=108, set_prefix='2', text='a0').exists()


def test_descendant_only_with_non_collection_ancestors():
    Page.objects.filter(pk=87).update(is_collection=False)
    QuestionSet.objects.filter(pk=90).update(is_collection=False)
    nested = answer(112, '0|0', 2, text='only evidence')
    sets = ValueSets(nested.project)
    child = sets.get_by_element(page_id=87, element_type='questionset', element_id=89, set_prefix='0|0', set_index=2)
    assert sets.get_values(child) == [nested]
    assert not sets.resolve_owners(112, '0|1', 2)


def test_prefix_with_leading_zero_is_distinct():
    imported = answer(112, '0|01', 0, text='imported')
    canonical = answer(112, '0|1', 0, text='canonical')
    assert canonical in block()
    with pytest.raises(SetConflict):
        delete_value_set(imported.project, Value.objects.get(pk=84))
    imported.refresh_from_db()
    assert imported.set_prefix == '0|01'
    assert Value.objects.filter(pk=canonical.pk).exists()


@pytest.mark.parametrize('dynamic', [False, True])
def test_checkbox_collection(dynamic):
    Question.objects.filter(pk=95).update(widget_type='checkbox')
    Value.objects.filter(project_id=1, snapshot=None, attribute_id=108, set_prefix='0', set_index=1).delete()
    choices = [{'external_id': 'a'}, {'external_id': 'b'}] if dynamic else [{'option_id': 1}, {'option_id': 2}]
    original = [answer(108, '0', 1, collection_index=7, **choice) for choice in choices]
    result = copy_value_set(original[0].project, selector)
    copied = [v for v in result.created if v.attribute_id == 108]
    assert [(v.option_id, v.external_id, v.collection_index) for v in copied] == [
        (v.option_id, v.external_id, 7) for v in original
    ]
    assert [v for v in block() if v.attribute_id == 108] == original


def test_repeated_attachments_within_tab():
    PageQuestionSet.objects.create(page_id=87, questionset_id=90)
    values = block(element_type='page', element_id=87, set_prefix='', set_index=0)
    assert [v.pk for v in values].count(439) == 1
    result = delete_value_set(Project.objects.get(pk=1), Value.objects.get(pk=84))
    assert {v.pk for v in result.deleted} == {v.pk for v in values}


def test_additional_owner_only_at_destination():
    # The non-collection Page can own the proposed '0' answers but never the '1' source.
    PageQuestionSet.objects.create(page_id=108, questionset_id=90)
    source = Value.objects.get(pk=85)
    marker = Value(project_id=11, attribute_id=79, set_index=0)
    before = set(marker.project.values.values_list('pk', flat=True))
    with pytest.raises(SetConflict, match='another collection'):
        copy_value_set(source.project, source, new_set_value=marker)
    assert set(marker.project.values.values_list('pk', flat=True)) == before


def test_ambiguous_marker():
    marker = Value.objects.get(pk=84)
    duplicate = answer(79, '', 0, text='second marker')
    with pytest.raises(SetConflict, match='Multiple values'):
        delete_value_set(marker.project, marker)
    assert Value.objects.filter(pk__in=[marker.pk, duplicate.pk]).count() == 2


def test_ambiguous_empty_destination():
    marker = Value.objects.create(project_id=11, attribute_id=79)
    for unit in ('a', 'b'):
        Value.objects.create(project=marker.project, attribute_id=108, set_prefix='0', unit=unit)
    before = list(marker.project.values.values())
    with pytest.raises(SetConflict, match='Multiple empty'):
        reuse_value_set(Value.objects.get(pk=84), marker)
    assert list(marker.project.values.values()) == before


def test_file_copy_outer_rollback(attachment, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True) as callbacks, transaction.atomic():
        result = copy_value_set(attachment.project, selector)
        (copied,) = [v for v in result.created if v.file]
        transaction.set_rollback(True)
    assert not callbacks
    assert not Value.objects.filter(pk=copied.pk).exists()
    assert attachment.file.read() == b'original'
    # Django has no rollback callback for a transaction owned by the caller.
    assert copied.file.name != attachment.file.name
    # Known limitation (#1949). A future storage cleanup may remove this orphan.
    if copied.file.storage.exists(copied.file.name):
        pytest.xfail('Enclosing transaction rollback can leave a copied file (#1949)')


def test_sibling_with_only_non_collection_descendants():
    QuestionSet.objects.filter(pk=89).update(is_collection=False)
    nested = answer(112, '0|11', 0, text='only evidence')
    stray = answer(112, '0|11', 5, text='invalid non-collection index')
    result = copy_value_set(nested.project, selector)
    assert result.destination.set_index == 12
    assert block(set_index=11) == [nested]
    assert Value.objects.filter(pk=stray.pk).exists()
