import pytest

from rest_framework.exceptions import ValidationError as RestFrameworkValidationError

from rdmo.options.models import OptionSet
from rdmo.questions.models import Question

from ..validators import ProjectFieldsValidator

question_uri = 'http://example.com/terms/questions/identifier'

project_fields = {
    'identifier': question_uri
}


@pytest.fixture
def project_fields_settings(settings):
    settings.PROJECT_FIELDS = project_fields
    return settings


def test_validator(db, project_fields_settings):
    validator = ProjectFieldsValidator()
    validator({
        'identifier': {
            'text': 'identifier'
        }
    })


def test_validator_no_field(db, project_fields_settings):
    validator = ProjectFieldsValidator()
    validator({
        'title': 'Lorem ipsum dolor sit amet'
    })


def test_validator_null(db, project_fields_settings):
    validator = ProjectFieldsValidator()
    validator({
        'identifier': None
    })


def test_validator_no_project_fields(db, settings):
    settings.PROJECT_FIELDS = {}

    validator = ProjectFieldsValidator()
    validator({
        'identifier': {
            'option': 999999
        }
    })


def test_validator_missing_question(db, settings):
    settings.PROJECT_FIELDS = {
        'missing': 'http://example.com/terms/questions/missing'
    }

    validator = ProjectFieldsValidator()
    validator({
        'missing': {
            'option': 999999
        }
    })


def test_validator_option(db, project_fields_settings):
    optionset = OptionSet.objects.get(id=1)
    Question.objects.get(uri=question_uri).optionsets.add(optionset)

    validator = ProjectFieldsValidator()
    validator({
        'identifier': {
            'option': optionset.elements[0].id
        }
    })


def test_validator_option_error(db, project_fields_settings):
    # the option does not belong to an optionset of the question
    option = OptionSet.objects.get(id=1).elements[0]

    validator = ProjectFieldsValidator()
    with pytest.raises(RestFrameworkValidationError) as excinfo:
        validator({
            'identifier': {
                'option': option.id
            }
        })

    assert 'option' in excinfo.value.detail['identifier']


def test_validator_value_type(db, project_fields_settings):
    project_fields_settings.PROJECT_VALUES_VALIDATION = True
    project_fields_settings.PROJECT_VALUES_VALIDATION_INTEGER = True
    Question.objects.filter(uri=question_uri).update(value_type='integer')

    validator = ProjectFieldsValidator()
    validator({
        'identifier': {
            'text': '1'
        }
    })


def test_validator_value_type_error(db, project_fields_settings):
    project_fields_settings.PROJECT_VALUES_VALIDATION = True
    project_fields_settings.PROJECT_VALUES_VALIDATION_INTEGER = True
    Question.objects.filter(uri=question_uri).update(value_type='integer')

    validator = ProjectFieldsValidator()
    with pytest.raises(RestFrameworkValidationError) as excinfo:
        validator({
            'identifier': {
                'text': 'not an integer'
            }
        })

    assert 'text' in excinfo.value.detail['identifier']
