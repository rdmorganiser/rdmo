import pytest

from rest_framework.exceptions import ValidationError as RestFrameworkValidationError

from rdmo.options.models import OptionSet
from rdmo.questions.models import Question

from ..utils import get_project_fields
from ..validators import ProjectFieldsValidator

question_uri = 'http://example.com/terms/questions/identifier'

project_fields = {
    'identifier': question_uri,
}


class MockedProjectFieldsSerializer:
    def __init__(self):
        self.context = {'project_fields': get_project_fields()}


@pytest.fixture
def project_fields_settings(settings):
    settings.PROJECT_FIELDS = project_fields
    return settings


def test_validator(db, project_fields_settings):
    validator = ProjectFieldsValidator()
    validator(
        {
            'identifier': {
                'text': 'identifier',
            },
        },
        MockedProjectFieldsSerializer(),
    )


def test_validator_no_field(db, project_fields_settings):
    validator = ProjectFieldsValidator()
    validator(
        {
            'title': 'Lorem ipsum dolor sit amet',
        },
        MockedProjectFieldsSerializer(),
    )


def test_validator_null(db, project_fields_settings):
    validator = ProjectFieldsValidator()
    validator(
        {
            'identifier': None,
        },
        MockedProjectFieldsSerializer(),
    )


def test_validator_no_project_fields(db, settings):
    settings.PROJECT_FIELDS = {}

    validator = ProjectFieldsValidator()
    validator(
        {
            'identifier': {
                'option': 999999,
            },
        },
        MockedProjectFieldsSerializer(),
    )


def test_validator_missing_question(db, settings):
    settings.PROJECT_FIELDS = {
        'missing': 'http://example.com/terms/questions/missing',
    }

    validator = ProjectFieldsValidator()
    validator(
        {
            'missing': {
                'option': 999999,
            },
        },
        MockedProjectFieldsSerializer(),
    )


def test_validator_option(db, project_fields_settings):
    optionset = OptionSet.objects.get(id=1)
    Question.objects.get(uri=question_uri).optionsets.add(optionset)

    validator = ProjectFieldsValidator()
    validator(
        {
            'identifier': {
                'option': optionset.elements[0].id,
            },
        },
        MockedProjectFieldsSerializer(),
    )


def test_validator_option_error(db, project_fields_settings):
    # the option does not belong to an optionset of the question
    option = OptionSet.objects.get(id=1).elements[0]

    validator = ProjectFieldsValidator()
    with pytest.raises(RestFrameworkValidationError) as excinfo:
        validator(
            {
                'identifier': {
                    'option': option.id,
                },
            },
            MockedProjectFieldsSerializer(),
        )

    assert 'option' in excinfo.value.detail['identifier']


def test_validator_value_type(db, project_fields_settings):
    project_fields_settings.PROJECT_VALUES_VALIDATION = True
    project_fields_settings.PROJECT_VALUES_VALIDATION_INTEGER = True
    Question.objects.filter(uri=question_uri).update(value_type='integer')

    validator = ProjectFieldsValidator()
    validator(
        {
            'identifier': {
                'text': '1',
            },
        },
        MockedProjectFieldsSerializer(),
    )


def test_validator_value_type_error(db, project_fields_settings):
    project_fields_settings.PROJECT_VALUES_VALIDATION = True
    project_fields_settings.PROJECT_VALUES_VALIDATION_INTEGER = True
    Question.objects.filter(uri=question_uri).update(value_type='integer')

    validator = ProjectFieldsValidator()
    with pytest.raises(RestFrameworkValidationError) as excinfo:
        validator(
            {
                'identifier': {
                    'text': 'not an integer',
                },
            },
            MockedProjectFieldsSerializer(),
        )

    assert 'text' in excinfo.value.detail['identifier']


@pytest.mark.parametrize('text', ['0', '5', '10', 'not a number'])
def test_validator_range(db, project_fields_settings, text):
    Question.objects.filter(uri=question_uri).update(minimum=0, maximum=10)

    validator = ProjectFieldsValidator()
    validator(
        {
            'identifier': {
                'text': text,
            },
        },
        MockedProjectFieldsSerializer(),
    )


@pytest.mark.parametrize('text', ['-1', '11'])
def test_validator_range_error(db, project_fields_settings, text):
    Question.objects.filter(uri=question_uri).update(minimum=0, maximum=10)

    validator = ProjectFieldsValidator()
    with pytest.raises(RestFrameworkValidationError) as excinfo:
        validator(
            {
                'identifier': {
                    'text': text,
                },
            },
            MockedProjectFieldsSerializer(),
        )

    assert 'text' in excinfo.value.detail['identifier']


@pytest.mark.parametrize('text', ['-1', '101'])
def test_validator_range_widget_error(db, project_fields_settings, text):
    # the range widget has a default range of 0 to 100
    Question.objects.filter(uri=question_uri).update(widget_type='range', minimum=None, maximum=None)

    validator = ProjectFieldsValidator()
    with pytest.raises(RestFrameworkValidationError) as excinfo:
        validator(
            {
                'identifier': {
                    'text': text,
                },
            },
            MockedProjectFieldsSerializer(),
        )

    assert 'text' in excinfo.value.detail['identifier']
