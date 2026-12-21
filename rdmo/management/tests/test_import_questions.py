import copy
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from rdmo.core.imports import ImportElementFields
from rdmo.management.imports import import_elements
from rdmo.questions.models import Catalog, Page, Question, QuestionSet, Section

from .helpers_import_elements import (
    _test_helper_change_fields_elements,
    _test_helper_filter_updated_and_changed,
    parse_xml_and_import_elements,
)

fields_to_be_changed = (('comment',),)

TEST_CATALOG_SECTIONS_URIS = {
    'http://example.com/terms/questions/catalog/individual',
    'http://example.com/terms/questions/catalog/collections',
    'http://example.com/terms/questions/catalog/set',
    'http://example.com/terms/questions/catalog/conditions',
    'http://example.com/terms/questions/catalog/options',
    'http://example.com/terms/questions/catalog/blocks',
    'http://example.com/terms/questions/validation',
}

LEGACY_TEST_CATALOG_SECTIONS_URIS = {
    'http://example.com/terms/questions/catalog/individual',
    'http://example.com/terms/questions/catalog/collections',
    'http://example.com/terms/questions/catalog/set',
    'http://example.com/terms/questions/catalog/conditions',
    'http://example.com/terms/questions/catalog/options',
    'http://example.com/terms/questions/catalog/blocks',
}


@pytest.mark.parametrize('shuffle', [True, False])
def test_create_catalogs(db, settings, shuffle, delete_all_objects):
    delete_all_objects(Catalog, Section, Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'catalogs.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file, shuffle_elements=shuffle)

    assert len(root) == len(imported_elements) == 186
    assert Catalog.objects.count() == 2
    assert Section.objects.count() == 7
    assert Page.objects.count() == 61
    assert QuestionSet.objects.count() == 10
    assert Question.objects.count() == 106
    assert all(element['created'] is True for element in imported_elements)
    assert all(element['updated'] is False for element in imported_elements)

    # check that all elements ended up in the catalog
    catalog = Catalog.objects.prefetch_elements().get(uri='http://example.com/terms/questions/catalog')
    catalog_sections = catalog.sections.all()
    catalog_sections_uris = set(catalog_sections.values_list('uri', flat=True))
    assert catalog_sections_uris == TEST_CATALOG_SECTIONS_URIS

    sections_pages = Section.objects.filter(uri__in=catalog_sections_uris).values_list('pages')
    assert sections_pages.distinct().count() == 61
    sections_pages_questionsets = Page.objects.filter(id__in=sections_pages).values_list('questionsets')
    assert sections_pages_questionsets.distinct().count() == 9
    sections_pages_questions = Page.objects.filter(id__in=sections_pages).values_list('questions')
    assert sections_pages_questions.distinct().count() == 94


@pytest.mark.parametrize('shuffle', [True, False])
def test_create_catalogs_with_duplicate_elements(db, settings, tmp_path, shuffle, delete_all_objects):
    delete_all_objects(Catalog, Section, Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'catalogs.xml'

    # create a copy of catalogs.xml, where every other element appears a second time
    ET.register_namespace('dc', 'http://purl.org/dc/elements/1.1/')
    tree = ET.parse(xml_file)
    xml_root = tree.getroot()
    duplicates = [copy.deepcopy(node) for node in list(xml_root)[::2]]
    xml_root.extend(duplicates)
    duplicate_xml_file = tmp_path / 'catalogs-duplicates.xml'
    tree.write(duplicate_xml_file, encoding='UTF-8', xml_declaration=True)

    _, root, imported_elements = parse_xml_and_import_elements(duplicate_xml_file, shuffle_elements=shuffle)

    # the duplicates are in the xml file, but every element is imported only once
    assert len(root) == 186 + len(duplicates)
    assert len(imported_elements) == 186
    assert len({element['uri'] for element in imported_elements}) == 186
    assert Catalog.objects.count() == 2
    assert Section.objects.count() == 7
    assert Page.objects.count() == 61
    assert QuestionSet.objects.count() == 10
    assert Question.objects.count() == 106
    assert all(element['created'] is True for element in imported_elements)
    assert all(element['updated'] is False for element in imported_elements)

    # check that all elements ended up in the catalog, without duplicate relations
    catalog = Catalog.objects.prefetch_elements().get(uri='http://example.com/terms/questions/catalog')
    catalog_sections = catalog.sections.all()
    catalog_sections_uris = set(catalog_sections.values_list('uri', flat=True))
    assert catalog_sections.count() == len(catalog_sections_uris)
    assert catalog_sections_uris == TEST_CATALOG_SECTIONS_URIS

    sections_pages = Section.objects.filter(uri__in=catalog_sections_uris).values_list('pages')
    assert sections_pages.count() == sections_pages.distinct().count() == 61
    sections_pages_questionsets = Page.objects.filter(id__in=sections_pages).values_list('questionsets')
    assert sections_pages_questionsets.distinct().count() == 9
    sections_pages_questions = Page.objects.filter(id__in=sections_pages).values_list('questions')
    assert sections_pages_questions.distinct().count() == 94


def test_update_catalogs(db, settings):
    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'catalogs.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file)

    assert len(root) == len(imported_elements) == 186

    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)


@pytest.mark.parametrize('updated_fields', fields_to_be_changed)
def test_update_catalogs_with_changed_fields(db, settings, updated_fields, delete_all_objects):
    delete_all_objects(Catalog, Section, Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'catalogs.xml'
    elements, root, imported_elements = parse_xml_and_import_elements(xml_file)
    assert len(root) == len(imported_elements) == 186
    # start test with fresh elements in db
    elements = _test_helper_change_fields_elements(elements, fields_to_update=updated_fields, n=75)
    changed_elements = _test_helper_filter_updated_and_changed(elements.values(), updated_fields=updated_fields)
    imported_elements = import_elements(elements)
    imported_and_changed = _test_helper_filter_updated_and_changed(imported_elements, updated_fields=updated_fields)
    assert len(imported_elements) == 186
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)
    assert len(imported_and_changed) == len(changed_elements)
    # compare two ordered lists with "updated_and_changed" dicts
    for test, imported in zip(changed_elements, imported_and_changed, strict=True):
        assert test[ImportElementFields.DIFF] == imported[ImportElementFields.DIFF]


def test_create_sections(db, settings, delete_all_objects):
    delete_all_objects(Section, Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'sections.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file)

    assert len(root) == len(imported_elements) == 184
    assert Section.objects.count() == 7
    assert Page.objects.count() == 61
    assert QuestionSet.objects.count() == 10
    assert Question.objects.count() == 106
    assert all(element['created'] is True for element in imported_elements)
    assert all(element['updated'] is False for element in imported_elements)


def test_update_sections(db, settings):
    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'sections.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file)

    assert len(root) == len(imported_elements) == 184
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)


@pytest.mark.parametrize('updated_fields', fields_to_be_changed)
def test_update_sections_with_changed_fields(db, settings, updated_fields, delete_all_objects):
    delete_all_objects(Catalog, Section, Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'sections.xml'
    elements, root, imported_elements = parse_xml_and_import_elements(xml_file)
    assert len(root) == len(imported_elements) == 184
    # start test with fresh elements in db

    elements = _test_helper_change_fields_elements(elements, fields_to_update=updated_fields, n=75)
    changed_elements = _test_helper_filter_updated_and_changed(elements.values(), updated_fields=updated_fields)
    imported_elements = import_elements(elements)
    imported_and_changed = _test_helper_filter_updated_and_changed(imported_elements, updated_fields=updated_fields)
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)
    assert len(imported_and_changed) == len(changed_elements)
    # compare two ordered lists with "updated_and_changed" dicts
    for test, imported in zip(changed_elements, imported_and_changed, strict=True):
        assert test[ImportElementFields.DIFF] == imported[ImportElementFields.DIFF]


def test_create_pages(db, settings, delete_all_objects):
    delete_all_objects(Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'pages.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file)

    assert len(root) == len(imported_elements) == 177
    assert Page.objects.count() == 61
    assert QuestionSet.objects.count() == 10
    assert Question.objects.count() == 106
    assert all(element['created'] is True for element in imported_elements)
    assert all(element['updated'] is False for element in imported_elements)


def test_update_pages(db, settings):
    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'pages.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file)

    assert len(root) == len(imported_elements) == 177
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)


@pytest.mark.parametrize('updated_fields', fields_to_be_changed)
def test_update_pages_with_changed_fields(db, settings, updated_fields, delete_all_objects):
    delete_all_objects(Catalog, Section, Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'pages.xml'
    elements, root, imported_elements = parse_xml_and_import_elements(xml_file)
    assert len(root) == len(imported_elements) == 177
    # start test with fresh elements in db
    elements = _test_helper_change_fields_elements(elements, fields_to_update=updated_fields, n=75)
    changed_elements = _test_helper_filter_updated_and_changed(elements.values(), updated_fields=updated_fields)
    imported_elements = import_elements(elements)
    imported_and_changed = _test_helper_filter_updated_and_changed(imported_elements, updated_fields=updated_fields)
    assert len(imported_elements) == 177
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)
    assert len(imported_and_changed) == len(changed_elements)
    # compare two ordered lists with "updated_and_changed" dicts
    for test, imported in zip(changed_elements, imported_and_changed, strict=True):
        assert test[ImportElementFields.DIFF] == imported[ImportElementFields.DIFF]


def test_create_questionsets(db, settings, delete_all_objects):
    delete_all_objects(Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'questionsets.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file)

    assert len(root) == len(imported_elements) == 23
    assert QuestionSet.objects.count() == 10
    assert Question.objects.count() == 13
    assert all(element['created'] is True for element in imported_elements)
    assert all(element['updated'] is False for element in imported_elements)


def test_update_questionsets(db, settings):
    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'questionsets.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file)

    assert len(root) == len(imported_elements) == 23
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)


@pytest.mark.parametrize('updated_fields', fields_to_be_changed)
def test_update_questionsets_with_changed_fields(db, settings, updated_fields, delete_all_objects):
    delete_all_objects(Catalog, Section, Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'questionsets.xml'
    elements, root, imported_elements = parse_xml_and_import_elements(xml_file)
    assert len(root) == len(imported_elements) == 23
    # start test with fresh elements in db
    elements = _test_helper_change_fields_elements(elements, fields_to_update=updated_fields, n=5)
    changed_elements = _test_helper_filter_updated_and_changed(elements.values(), updated_fields=updated_fields)
    imported_elements = import_elements(elements)
    imported_and_changed = _test_helper_filter_updated_and_changed(imported_elements, updated_fields=updated_fields)
    assert len(imported_elements) == 23
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)
    assert len(imported_and_changed) == len(changed_elements)
    # compare two ordered lists with "updated_and_changed" dicts
    for test, imported in zip(changed_elements, imported_and_changed, strict=True):
        assert test[ImportElementFields.DIFF] == imported[ImportElementFields.DIFF]


@pytest.mark.parametrize('shuffle', [True, False])
def test_create_questions(db, settings, shuffle, delete_all_objects):
    delete_all_objects(Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'questions.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file, shuffle_elements=shuffle)

    assert len(root) == len(imported_elements) == 107
    assert Question.objects.count() == 107
    assert all(element['created'] is True for element in imported_elements)
    assert all(element['updated'] is False for element in imported_elements)


def test_update_questions(db, settings):
    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'questions.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file)

    assert len(root) == len(imported_elements) == 107
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)


@pytest.mark.parametrize('updated_fields', fields_to_be_changed)
def test_update_questions_with_changed_fields(db, settings, updated_fields, delete_all_objects):
    delete_all_objects(Catalog, Section, Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'questions.xml'
    elements, root, imported_elements = parse_xml_and_import_elements(xml_file)
    assert len(root) == len(imported_elements) == 107
    # start test with fresh elements in db
    elements = _test_helper_change_fields_elements(elements, fields_to_update=updated_fields, n=45)
    changed_elements = _test_helper_filter_updated_and_changed(elements.values(), updated_fields=updated_fields)
    imported_elements = import_elements(elements)
    imported_and_changed = _test_helper_filter_updated_and_changed(imported_elements, updated_fields=updated_fields)
    assert len(imported_elements) == 107
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)
    assert len(imported_and_changed) == len(changed_elements)
    # compare two ordered lists with "updated_and_changed" dicts
    for test, imported in zip(changed_elements, imported_and_changed, strict=True):
        assert test[ImportElementFields.DIFF] == imported[ImportElementFields.DIFF]


@pytest.mark.parametrize('shuffle', [True, False])
def test_create_legacy_questions(db, settings, shuffle, delete_all_objects):
    delete_all_objects(Catalog, Section, Page, QuestionSet, Question)

    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'legacy' / 'questions.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file, shuffle_elements=shuffle)

    assert len(root) == len(imported_elements) == 147
    assert Catalog.objects.count() == 1
    assert Section.objects.count() == 6
    assert Page.objects.count() == 48
    assert QuestionSet.objects.count() == 3
    assert Question.objects.count() == 89
    assert all(element['created'] is True for element in imported_elements)
    assert all(element['updated'] is False for element in imported_elements)

    # check that all elements ended up in the catalog
    catalog = Catalog.objects.prefetch_elements().first()
    catalog_sections = catalog.sections.all()
    catalog_sections_uris = set(catalog_sections.values_list('uri', flat=True))
    assert catalog_sections_uris == LEGACY_TEST_CATALOG_SECTIONS_URIS
    sections_pages = Section.objects.filter(uri__in=catalog_sections_uris).values_list('pages')
    assert sections_pages.distinct().count() == 48
    sections_pages_questionsets = Page.objects.filter(id__in=sections_pages).values_list('questionsets')
    assert sections_pages_questionsets.distinct().count() == 3
    sections_pages_questions = Page.objects.filter(id__in=sections_pages).values_list('questions')
    assert sections_pages_questions.distinct().count() == 85


def test_update_legacy_questions(db, settings):
    xml_file = Path(settings.BASE_DIR) / 'xml' / 'elements' / 'legacy' / 'questions.xml'

    _, root, imported_elements = parse_xml_and_import_elements(xml_file)

    assert len(root) == len(imported_elements) == 147
    assert all(element['created'] is False for element in imported_elements)
    assert all(element['updated'] is True for element in imported_elements)

    # check that all elements ended up in the catalog
    catalog = Catalog.objects.prefetch_elements().first()
    catalog_sections = catalog.sections.all()
    catalog_sections_uris = set(catalog_sections.values_list('uri', flat=True))
    assert catalog_sections_uris == LEGACY_TEST_CATALOG_SECTIONS_URIS
