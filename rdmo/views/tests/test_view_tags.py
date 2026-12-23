import pytest

from django.template import Context
from django.template.loader import render_to_string

from rdmo.projects.models import Project, Value
from rdmo.views.templatetags.view_tags import get_set_value, get_set_values, get_sets, get_value, get_values
from rdmo.views.utils import ProjectWrapper

project_pk = 1

empty_sets = ['', {}, []]


def assertListEqual(value_list, queryset):
    assert [value['id'] for value in value_list] == list(queryset.values_list('id', flat=True))


@pytest.fixture
def context(db):
    return Context(
        {
            'project': ProjectWrapper(Project.objects.get(pk=project_pk)),
        }
    )


@pytest.fixture
def values(db):
    return (
        Project.objects.get(pk=project_pk)
        .values.filter(snapshot=None)
        .order_by('set_index')
        .order_by('collection_index')
    )


def test_get_value_project_title(context):
    project = Project.objects.get(pk=project_pk)
    assert get_value(context, 'project/title')['value'] == project.title


def test_get_value_project_description(context):
    project = Project.objects.get(pk=project_pk)
    assert get_value(context, 'project/description')['value'] == project.description


def test_get_value_project_created(context):
    project = Project.objects.get(pk=project_pk)
    assert get_value(context, 'project/created')['value'] == project.created


def test_get_value_project_updated(context):
    project = Project.objects.get(pk=project_pk)
    assert get_value(context, 'project/updated')['value'] == project.updated


def test_get_values_uri(context, values):
    uri = 'http://example.com/terms/domain/individual/collection/text'
    assertListEqual(get_values(context, uri), values.filter(attribute__uri=uri))


def test_get_values_without_catalog(db):
    project = Project.objects.get(pk=project_pk)
    project.catalog.delete()
    project.refresh_from_db()

    project_wrapper = ProjectWrapper(project)
    assert project_wrapper.catalog is None
    assert project_wrapper.questions == []

    context = Context({'project': project_wrapper})
    value = project.values.filter(snapshot=None, attribute__isnull=False).first()
    assert value is not None
    assertListEqual(
        get_values(context, value.attribute.uri),
        project.values.filter(
            snapshot=None,
            attribute=value.attribute,
        ),
    )


def test_get_values(context, values):
    path = 'individual/collection/text'
    assertListEqual(get_values(context, path), values.filter(attribute__path=path))


def test_get_values_empty(context):
    assert get_values(context, 'individual') == []


def test_get_values_wrong(context):
    assert get_values(context, 'wrong') == []


def test_get_values_set_index(context, values):
    path = 'set/single/text'
    assertListEqual(get_values(context, path, set_index=1), values.filter(attribute__path=path, set_index=1))


def test_get_values_collection_index(context, values):
    path = 'individual/collection/text'
    assertListEqual(get_values(context, path, index=1), values.filter(attribute__path=path, collection_index=1))


def test_get_value(context, values):
    path = 'individual/collection/text'
    assert get_value(context, path)['id'] == values.filter(attribute__path=path).first().id


def test_get_set_values(context, values):
    path = 'set/single/text'
    for value_set in get_sets(context, 'set'):
        assertListEqual(
            get_set_values(context, value_set, path),
            values.filter(attribute__path=path, set_index=value_set['set_index']),
        )


def test_get_set_value(context, values):
    path = 'set/single/text'
    for value_set in get_sets(context, 'set'):
        assert (
            get_set_value(context, value_set, path)['id']
            == values.filter(attribute__path=path, set_index=value_set['set_index']).first().id
        )


@pytest.mark.parametrize('empty_set', empty_sets)
def test_get_set_values_empty(context, empty_set):
    assert get_set_values(context, empty_set, 'set/single/text') is None


@pytest.mark.parametrize('empty_set', empty_sets)
def test_get_set_value_empty(context, empty_set):
    assert get_set_value(context, empty_set, 'set/single/text') is None


value_file_formats = (
    # on screen, the files are linked to the api
    (
        None,
        '<img class="inline_image" src="/api/v1/projects/values/238/file/" alt="rdmo-logo.svg" />',
        '<a href="/api/v1/projects/values/240/file/" target="blank">test.txt</a>',
    ),
    # in the html export, only the file name is used
    ('html', '<img src="rdmo-logo.svg" alt="rdmo-logo.svg" />', '<a href="test.txt">test.txt</a>'),
    # for pandoc, images use the path relative to the resource path of the project
    ('docx', '<img src="238/rdmo-logo.svg" alt="rdmo-logo.svg" />', '[file: test.txt]'),
    ('odt', '<img src="238/rdmo-logo.svg" alt="rdmo-logo.svg" />', '[file: test.txt]'),
    ('rtf', '<img src="238/rdmo-logo.svg" alt="rdmo-logo.svg" />', '[file: test.txt]'),
    ('pdf', '<img src="238/rdmo-logo.svg" alt="rdmo-logo.svg" />', '[file: test.txt]'),
    # pandoc does not embed the images in tex, so only the file name is used
    ('tex', '<img src="rdmo-logo.svg" alt="rdmo-logo.svg" />', '[file: test.txt]'),
)


@pytest.mark.parametrize('export_format,image,file', value_file_formats)
def test_value_file(db, export_format, image, file):
    image_value = Value.objects.get(pk=238)  # rdmo-logo.svg
    file_value = Value.objects.get(pk=240)  # test.txt

    assert (
        render_to_string('views/tags/value_file.html', {'value': image_value, 'format': export_format}).strip() == image
    )
    assert (
        render_to_string('views/tags/value_file.html', {'value': file_value, 'format': export_format}).strip() == file
    )
