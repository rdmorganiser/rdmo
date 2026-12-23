import io
from pathlib import Path
from types import SimpleNamespace

import pytest

from django.core.files import File
from django.template.defaultfilters import filesizeformat

from rest_framework.exceptions import MethodNotAllowed

from rdmo.domain.models import Attribute
from rdmo.options.models import Option
from rdmo.projects.imports.utils import (
    fetch_current_project,
    field_has_changed,
    file_has_changed,
    get_label,
    get_project_changes,
    get_question_label,
    get_set_id,
    get_set_name,
    get_set_prefix,
    get_snapshot_changes,
    handle_import,
    handle_upload,
    is_set_id,
    save_project,
    validate_project,
    value_has_changed,
)
from rdmo.projects.models import Project, Snapshot, Value
from rdmo.projects.serializers.imports import ProjectSerializer
from rdmo.projects.utils import get_value_display
from rdmo.questions.models import Catalog

# value 240 of project 1 contains the file test.txt (891 bytes), which is also in testing/xml/projects/file.xml
value_id = 240
media_file = Path(__file__).parents[3] / 'testing' / 'media' / 'projects' / '1' / 'values' / '240' / 'test.txt'

# a page with the attribute 1 for the set ids, which contains the question 2
set_page = SimpleNamespace(attribute_id=1)
set_question = SimpleNamespace(id=2)
ids_by_set = {(1, 0): 'Dataset A', (1, 1): 'Dataset B'}


@pytest.mark.parametrize(
    'text,set_prefix',
    [
        (None, ''),  # e.g. a missing node in the xml
        ('', ''),
        ('0', '0'),
        ('0|1', '0|1'),
        ('10|20|30', '10|20|30'),
        ('0|0|0|0|0|0|0|0', '0|0|0|0|0|0|0|0'),  # 15 characters, within the max_length of 16
    ],
)
def test_get_set_prefix(text, set_prefix):
    assert get_set_prefix(text) == set_prefix


@pytest.mark.parametrize(
    'text',
    [
        'a',
        'a|1',
        '0|',
        '|0',
        '0||1',
        ' 1',
        '1 ',
        '-1',
        '1.0',
        '１',  # a fullwidth digit, which int() would accept  # noqa: RUF001
    ],
)
def test_get_set_prefix_invalid(text):
    with pytest.raises(ValueError, match='is not a valid set prefix'):
        get_set_prefix(text)


def test_get_set_prefix_too_long():
    # 17 characters, longer than the max_length of 16
    with pytest.raises(ValueError, match='is too long for a set prefix'):
        get_set_prefix('0|0|0|0|0|0|0|0|0')


@pytest.mark.parametrize(
    'set_prefix,set_index,set_id',
    [
        ('', 0, 'Dataset A'),  # value directly in the page
        ('', 1, 'Dataset B'),
        ('1', 0, 'Dataset B'),  # value in a questionset of the page
        ('1|2', 3, 'Dataset B'),  # value in a nested questionset of the page
        ('', 2, '#3'),  # no id for this set
    ],
)
def test_get_set_id(set_prefix, set_index, set_id):
    value = SimpleNamespace(set_prefix=set_prefix, set_index=set_index)
    assert get_set_id(value, set_question, {set_question.id: set_page}, ids_by_set) == set_id


def test_get_set_id_no_page_attribute():
    value = SimpleNamespace(set_prefix='', set_index=0)
    assert get_set_id(value, set_question, {set_question.id: SimpleNamespace(attribute_id=None)}, ids_by_set) == '#1'


def test_get_set_id_no_set():
    value = SimpleNamespace(set_prefix='', set_index=0)
    assert get_set_id(value, set_question, {}, ids_by_set) is None


def test_get_set_id_no_question():
    value = SimpleNamespace(set_prefix='', set_index=0)
    assert get_set_id(value, None, {set_question.id: set_page}, ids_by_set) is None


@pytest.mark.parametrize(
    'verbose_name,set_name',
    [
        ('dataset', 'dataset'),
        ('', None),
    ],
)
def test_get_set_name(verbose_name, set_name):
    value = SimpleNamespace(attribute_id=3, set_prefix='')
    page = SimpleNamespace(attribute_id=1, verbose_name=verbose_name)
    assert get_set_name(value, set_question, {set_question.id: page}, {}) == set_name


@pytest.mark.parametrize(
    'verbose_name,set_name',
    [
        ('dataset', 'dataset'),
        ('', None),
    ],
)
def test_get_set_name_set_id(verbose_name, set_name):
    value = SimpleNamespace(attribute_id=1, set_prefix='')
    page = SimpleNamespace(attribute_id=1, verbose_name=verbose_name)
    assert get_set_name(value, None, {}, {1: page}) == set_name


def test_get_set_name_no_set():
    value = SimpleNamespace(attribute_id=3, set_prefix='')
    assert get_set_name(value, set_question, {}, {}) is None
    assert get_set_name(value, None, {}, {}) is None


@pytest.mark.parametrize(
    'question,attribute_id,set_prefix,result',
    [
        (None, 1, '', True),  # value for the attribute of the page
        (set_question, 1, '', False),  # there is a question for the attribute
        (None, 1, '0', False),  # value in a questionset of the page
        (None, 3, '', False),  # other attribute, e.g. an attribute with the key "id" of another page
        (None, None, '', False),  # the attribute is not available in this instance
    ],
)
def test_is_set_id(question, attribute_id, set_prefix, result):
    value = SimpleNamespace(attribute_id=attribute_id, set_prefix=set_prefix)
    assert is_set_id(value, question, {1: set_page}) == result


def test_is_set_id_no_pages():
    # without collection pages (with an attribute), there are no set ids
    value = SimpleNamespace(attribute_id=1, set_prefix='')
    assert is_set_id(value, None, {}) is False


@pytest.mark.parametrize(
    'is_collection,verbose_name,set_page,set_index,label',
    [
        (False, '', None, 0, 'Question?'),  # not part of a set
        (
            False,
            '',
            SimpleNamespace(attribute_id=1, verbose_name='dataset'),
            0,
            'Question?<span class="text-secondary">(Dataset: Dataset A)</span>',
        ),
        (
            False,
            '',
            SimpleNamespace(attribute_id=1, verbose_name=''),
            1,
            'Question?<span class="text-secondary">(Set: Dataset B)</span>',
        ),
        (
            False,
            '',
            SimpleNamespace(attribute_id=1, verbose_name='dataset'),
            2,  # no id for this set
            'Question?<span class="text-secondary">(Dataset: #3)</span>',
        ),
        (True, 'keyword', None, 0, 'Question?<span class="text-secondary">(Keyword: 2)</span>'),
        (True, '', None, 0, 'Question?<span class="text-secondary">(Item: 2)</span>'),
        (
            True,
            'keyword',
            SimpleNamespace(attribute_id=1, verbose_name='dataset'),
            0,
            'Question?<span class="text-secondary">(Dataset: Dataset A, Keyword: 2)</span>',
        ),
    ],
)
def test_get_label_question(is_collection, verbose_name, set_page, set_index, label):
    question = SimpleNamespace(id=2, text='Question?', is_collection=is_collection, verbose_name=verbose_name)
    value = SimpleNamespace(attribute_id=3, set_prefix='', set_index=set_index, collection_index=1)
    pages_by_question = {question.id: set_page} if set_page else {}
    assert get_label(value, {value.attribute_id: question}, {}, pages_by_question, {}, ids_by_set) == label


def test_get_label_escape():
    # the texts come from the imported file and are escaped
    question = SimpleNamespace(id=2, text='<b>Question?</b>', is_collection=False, verbose_name='')
    page = SimpleNamespace(attribute_id=1, verbose_name='dataset')
    value = SimpleNamespace(attribute_id=3, set_prefix='', set_index=0, collection_index=0)
    set_ids = {(1, 0): '<script>alert(1)</script>'}
    label = get_label(value, {value.attribute_id: question}, {}, {question.id: page}, {}, set_ids)
    assert '<script>' not in label
    assert '<b>' not in label
    assert '&lt;script&gt;' in label


def test_get_label_unnamed_question():
    # the fallback for questions without a text is used with the position of the value as well
    question = SimpleNamespace(id=2, text='', is_collection=True, verbose_name='keyword')
    value = SimpleNamespace(attribute_id=3, set_prefix='', set_index=0, collection_index=1)
    parents_by_question = {question.id: SimpleNamespace(title='General')}
    label = get_label(value, {value.attribute_id: question}, parents_by_question, {}, {}, ids_by_set)
    assert label == '<i>Unnamed question from General</i><span class="text-secondary">(Keyword: 2)</span>'


@pytest.mark.parametrize(
    'text,parent,label',
    [
        ('Question?', None, 'Question?'),
        ('Question?', SimpleNamespace(title='General'), 'Question?'),  # the parent is only used without a text
        ('', SimpleNamespace(title='General'), '<i>Unnamed question from General</i>'),
        ('', SimpleNamespace(title=''), '<i>Unnamed question</i>'),  # the parent has no title
        ('', None, '<i>Unnamed question</i>'),  # no parent was found
    ],
)
def test_get_question_label(text, parent, label):
    question = SimpleNamespace(id=2, text=text)
    parents_by_question = {question.id: parent} if parent else {}
    assert get_question_label(question, parents_by_question) == label


def test_get_question_label_escape():
    # the texts of the question and its parent are escaped
    question = SimpleNamespace(id=2, text='<b>Question?</b>')
    assert get_question_label(question, {}) == '&lt;b&gt;Question?&lt;/b&gt;'

    question = SimpleNamespace(id=2, text='')
    parents_by_question = {question.id: SimpleNamespace(title='<script>alert(1)</script>')}
    label = get_question_label(question, parents_by_question)
    assert '<script>' not in label
    assert label == '<i>Unnamed question from &lt;script&gt;alert(1)&lt;/script&gt;</i>'


@pytest.mark.parametrize(
    'verbose_name,label',
    [
        ('dataset', '<i>Dataset title</i>'),
        ('', '<i>Set title</i>'),
    ],
)
def test_get_label_set_id(verbose_name, label):
    page = SimpleNamespace(attribute_id=1, verbose_name=verbose_name)
    value = SimpleNamespace(attribute_id=1, set_prefix='', set_index=0)
    assert get_label(value, {}, {}, {}, {1: page}, ids_by_set) == label


def test_get_label_not_available():
    value = SimpleNamespace(attribute_id=3, set_prefix='', set_index=0)
    label = get_label(value, {}, {}, {}, {1: set_page}, ids_by_set)
    assert 'bi-ban' in label
    assert 'Not available in this catalogue.' in label


@pytest.mark.parametrize('method', ['put', 'patch', 'delete', 'options'])
def test_handle_import_method_not_allowed(db, rf, method):
    with pytest.raises(MethodNotAllowed):
        handle_import(getattr(rf, method)('/'), 'url')


@pytest.mark.parametrize('method', ['put', 'patch', 'delete', 'options'])
def test_handle_import_current_project_method_not_allowed(db, rf, method):
    with pytest.raises(MethodNotAllowed):
        handle_import(getattr(rf, method)('/'), 'url', Project.objects.get(id=1))


@pytest.mark.parametrize('method', ['get', 'head', 'put', 'patch', 'delete', 'options'])
def test_handle_upload_method_not_allowed(rf, method):
    with pytest.raises(MethodNotAllowed):
        handle_upload(getattr(rf, method)('/'))


def get_import_value(file_name=None, file_content=None, **kwargs):
    # like the values created by XMLImport.get_value
    value = Value(**{'text': '', 'external_id': '', 'value_type': 'file', 'unit': '', **kwargs})
    value._file_name = file_name
    value._file = None if file_content is None else File(io.BytesIO(file_content), name=file_name)
    return value


def test_file_has_changed_same_file(db, files):
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('test.txt', media_file.read_bytes())

    assert not file_has_changed(import_value, current_value)


def test_file_has_changed_name(db, files):
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('other.txt', media_file.read_bytes())

    assert file_has_changed(import_value, current_value)


def test_file_has_changed_size(db, files):
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('test.txt', media_file.read_bytes() + b'more')

    assert file_has_changed(import_value, current_value)


def test_file_has_changed_no_import_file(db, files):
    # without an imported file, the current file is kept
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value()

    assert not file_has_changed(import_value, current_value)


def test_file_has_changed_no_current_file(db):
    current_value = Value(text='', external_id='', value_type='file', unit='')
    import_value = get_import_value('test.txt', b'content')

    assert file_has_changed(import_value, current_value)


def test_file_has_changed_missing_current_file(db, settings, tmp_path):
    # the current file is in the database, but not in the (empty) storage
    settings.MEDIA_ROOT = tmp_path
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('test.txt', media_file.read_bytes())

    assert file_has_changed(import_value, current_value)


def test_value_has_changed_no_current_value_empty(db):
    assert not value_has_changed(get_import_value(value_type='text'))


def test_value_has_changed_no_current_value_text(db):
    assert value_has_changed(get_import_value(text='Lorem ipsum', value_type='text'))


def test_value_has_changed_no_current_value_option(db):
    assert value_has_changed(get_import_value(option=Option.objects.first(), value_type='option'))


def test_value_has_changed_no_current_value_file(db):
    assert value_has_changed(get_import_value('test.txt', b'content'))


def test_value_has_changed_same_value(db, files):
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('test.txt', media_file.read_bytes())

    assert not value_has_changed(import_value, current_value)


def test_value_has_changed_none(db, files):
    # the plugins might set None instead of an empty string
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('test.txt', media_file.read_bytes(), external_id=None, unit=None)

    assert not value_has_changed(import_value, current_value)


def test_value_has_changed_text(db, files):
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('test.txt', media_file.read_bytes(), text='Lorem ipsum')

    assert value_has_changed(import_value, current_value)


def test_value_has_changed_external_id(db, files):
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('test.txt', media_file.read_bytes(), external_id='1')

    assert value_has_changed(import_value, current_value)


def test_value_has_changed_option(db, files):
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('test.txt', media_file.read_bytes(), option=Option.objects.first())

    assert value_has_changed(import_value, current_value)


def test_value_has_changed_file(db, files):
    current_value = Value.objects.get(id=value_id)
    import_value = get_import_value('other.txt', media_file.read_bytes())

    assert value_has_changed(import_value, current_value)


def get_import_value_display(value):
    # like ProjectValueSerializer.get_value_display
    return get_value_display(value, value._file_name or '', value._file)


@pytest.mark.parametrize(
    'text,unit,external_id,display',
    [
        ('', '', '', ''),
        ('Lorem ipsum', '', '', 'Lorem ipsum'),
        ('42', 'm', '', '42 m'),
        ('Lorem ipsum', '', 'ext-1', 'Lorem ipsum [ext-1]'),
        ('42', 'm', 'ext-1', '42 m [ext-1]'),
        ('', '', 'ext-1', '[ext-1]'),  # only the external_id
        ('ext-1', '', 'ext-1', 'ext-1'),  # the external_id is already part of the text
        ('Lorem ipsum (ext-1)', 'm', 'ext-1', 'Lorem ipsum (ext-1) m'),
    ],
)
def test_get_value_display_text(text, unit, external_id, display):
    value = get_import_value(text=text, unit=unit, external_id=external_id, value_type='text')
    assert get_import_value_display(value) == display


@pytest.mark.parametrize(
    'external_id,suffix',
    [
        ('', ''),
        ('ext-1', ' [ext-1]'),
    ],
)
def test_get_value_display_option(db, external_id, suffix):
    option = Option.objects.first()
    value = get_import_value(option=option, external_id=external_id, value_type='option')
    assert get_import_value_display(value) == (option.view_text or option.text) + suffix


@pytest.mark.parametrize(
    'unit,external_id,suffix',
    [
        ('', '', ''),
        ('m', '', ' m'),
        ('', 'ext-1', ' [ext-1]'),
        ('m', 'ext-1', ' m [ext-1]'),
    ],
)
def test_get_value_display_file(unit, external_id, suffix):
    # files are shown with their name and size
    value = get_import_value('test.txt', b'content', unit=unit, external_id=external_id)
    assert get_import_value_display(value) == f'test.txt ({filesizeformat(7)}){suffix}'


def test_get_value_display_current_file(db, files):
    current_value = Value.objects.get(id=value_id)
    display = get_value_display(current_value, current_value.file_name, current_value.file)
    assert display == f'test.txt ({filesizeformat(media_file.stat().st_size)})'


def test_get_value_display_missing_current_file(db, settings, tmp_path):
    # the current file is in the database, but not in the (empty) storage, only its name is shown
    settings.MEDIA_ROOT = tmp_path
    current_value = Value.objects.get(id=value_id)
    assert get_value_display(current_value, current_value.file_name, current_value.file) == 'test.txt'


@pytest.mark.parametrize(
    'import_field,current_field,changed',
    [
        ('Test', 'Other', True),
        ('Test', None, True),
        ('Test', 'Test', False),
        ('', None, False),  # a missing field is treated like an empty one
        (None, None, False),
        (1, 2, True),  # e.g. the catalog_id
        (1, 1, False),
    ],
)
def test_field_has_changed(import_field, current_field, changed):
    assert field_has_changed(import_field, current_field) == changed


def test_get_project_changes_same(db):
    current_project = Project.objects.get(id=1)
    import_project = Project(
        title=current_project.title,
        description=current_project.description,
        catalog=current_project.catalog,
    )

    assert get_project_changes(import_project, current_project) == {
        'title': False,
        'description': False,
        'catalog': False,
    }


def test_get_project_changes(db):
    current_project = Project.objects.get(id=1)
    import_project = Project(
        title='Other',
        description=current_project.description,
        catalog=Catalog.objects.exclude(id=current_project.catalog_id).first(),
    )

    assert get_project_changes(import_project, current_project) == {
        'title': True,
        'description': False,
        'catalog': True,
    }


def test_get_project_changes_no_current_project(db):
    import_project = Project(title='Test', description='', catalog=Project.objects.get(id=1).catalog)

    assert get_project_changes(import_project) == {
        'title': True,
        'description': False,
        'catalog': True,
    }


def test_get_snapshot_changes_same(db):
    current_snapshot = Snapshot.objects.get(id=1)
    import_snapshot = Snapshot(title=current_snapshot.title, description=current_snapshot.description)

    assert get_snapshot_changes(import_snapshot, current_snapshot) == {
        'title': False,
        'description': False,
    }


def test_get_snapshot_changes(db):
    current_snapshot = Snapshot.objects.get(id=1)
    import_snapshot = Snapshot(title='Other', description=current_snapshot.description)

    assert get_snapshot_changes(import_snapshot, current_snapshot) == {
        'title': True,
        'description': False,
    }


def test_get_snapshot_changes_no_current_snapshot(db):
    import_snapshot = Snapshot(title='Test', description='')

    assert get_snapshot_changes(import_snapshot) == {
        'title': True,
        'description': False,
    }


def test_fetch_current_snapshots_by_index(db, files):
    # the snapshots are matched by their index, which counts from the oldest snapshot, so that a snapshot
    # which was added to the current project after the export does not shift the matching
    current_project = Project.objects.get(id=1)
    first_snapshot, second_snapshot = Snapshot.objects.get(id=1), Snapshot.objects.get(id=7)
    new_snapshot = Snapshot.objects.create(project=current_project, title='New')

    import_project = Project(title=current_project.title, catalog=current_project.catalog)
    import_project._values = []
    import_project._snapshots = [
        Snapshot(title=first_snapshot.title),
        Snapshot(title=second_snapshot.title),
    ]
    for index, snapshot in enumerate(import_project._snapshots):
        snapshot._index = index
        snapshot._values = []

    fetch_current_project(import_project, current_project)

    assert [snapshot._current.id for snapshot in import_project._snapshots] == [
        first_snapshot.id,
        second_snapshot.id,
    ]
    assert import_project._snapshots[0]._changed['title'] is False
    assert import_project._snapshots[1]._changed['title'] is False

    # no snapshot is created, the new snapshot of the current project is not changed
    project = save_project(
        import_project,
        current_project,
        include=[
            'snapshots.0.title',
            'snapshots.1.title',
        ],
    )
    assert project.snapshots.count() == 3
    assert Snapshot.objects.get(id=new_snapshot.id).title == 'New'


def test_fetch_current_snapshots_by_index_new_snapshot(db):
    # the imported snapshots without a matching current snapshot are created
    current_project = Project.objects.get(id=1)
    first_snapshot, second_snapshot = Snapshot.objects.get(id=1), Snapshot.objects.get(id=7)

    import_project = Project(title=current_project.title, catalog=current_project.catalog)
    import_project._values = []
    import_project._snapshots = [
        Snapshot(title=first_snapshot.title),
        Snapshot(title=second_snapshot.title),
        Snapshot(title='Newer'),
    ]
    for index, snapshot in enumerate(import_project._snapshots):
        snapshot._index = index
        snapshot._values = []

    fetch_current_project(import_project, current_project)

    assert [getattr(snapshot._current, 'id', None) for snapshot in import_project._snapshots] == [
        first_snapshot.id,
        second_snapshot.id,
        None,
    ]
    assert import_project._snapshots[2]._changed['title'] is True

    project = save_project(
        import_project,
        current_project,
        include=[
            'snapshots.0.title',
            'snapshots.1.title',
            'snapshots.2.title',
        ],
    )
    assert project.snapshots.count() == 3
    assert project.snapshots.filter(title='Newer').exists()


def test_import_values_without_file_attributes(db):
    # plugins can create plain values, without setting value._file and value._file_name
    current_project = Project.objects.get(id=1)
    attribute = Attribute.objects.get(id=3)  # has a text value in project 1, which is updated

    import_project = Project(title=current_project.title, catalog=current_project.catalog)
    import_project._values = [
        Value(attribute=attribute, set_prefix='', set_index=0, collection_index=0, text='Imported', value_type='text'),
    ]
    import_project._snapshots = []

    fetch_current_project(import_project, current_project)

    data = ProjectSerializer(import_project).data
    assert data['values'][0]['file_name'] is None
    assert data['values'][0]['value_display'] == 'Imported'

    assert validate_project(import_project, current_project, include=['values.0'])

    project = save_project(import_project, current_project, include=['values.0'])
    value = project.values.get(snapshot=None, attribute=attribute, set_prefix='', set_index=0, collection_index=0)
    assert value.text == 'Imported'


def test_save_project_creates_issues(db):
    # a new project gets the issues for its tasks
    import_project = Project(title='Imported', catalog=Catalog.objects.get(id=1))
    import_project._values = []
    import_project._snapshots = []

    project = save_project(import_project)
    assert project.issues.exists()
    assert {i.task_id for i in project.issues.all()} == {t.id for t in project.tasks.all()}


def test_save_project_updates_issues(db):
    # an updated project gets the missing issues for its tasks
    current_project = Project.objects.get(id=1)
    current_project.issues.all().delete()

    import_project = Project(title=current_project.title, catalog=current_project.catalog)
    import_project._values = []
    import_project._snapshots = []

    fetch_current_project(import_project, current_project)
    project = save_project(import_project, current_project, include=[])
    assert project.issues.exists()
    assert {i.task_id for i in project.issues.all()} == {t.id for t in project.tasks.all()}
