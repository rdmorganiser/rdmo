from types import SimpleNamespace

import pytest

from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.exceptions import ValidationError as RestFrameworkValidationError

from rdmo.domain.models import Attribute
from rdmo.questions.models import Question

from ..models import Project
from ..validators import ValueRangeValidator

project_id = 1

# the attribute is used by the range questions 6 and 35 in catalog 1 (the catalog of project 1),
# both with a minimum of 0 and a maximum of 120
range_attribute_path = 'individual/single/range'
range_question_ids = [6, 35]

# the attribute is used by questions without minimum and maximum
text_attribute_path = 'individual/single/text'


class MockedValueSerializer:
    def __init__(self, project, instance=None):
        self.context = {'view': SimpleNamespace(project=project)}
        self.instance = instance


@pytest.fixture
def project(db):
    return Project.objects.get(id=project_id)


@pytest.fixture
def range_attribute(db):
    return Attribute.objects.get(path=range_attribute_path)


@pytest.fixture
def text_attribute(db):
    return Attribute.objects.get(path=text_attribute_path)


@pytest.mark.parametrize('text', ['0', '60', '60.5', '120', '1.2e2'])
def test_validator(project, range_attribute, text):
    validator = ValueRangeValidator()
    validator({'attribute': range_attribute, 'text': text}, MockedValueSerializer(project))


@pytest.mark.parametrize('text', ['-1', '-0.1', '120.1', '121', '1e3'])
def test_validator_error(project, range_attribute, text):
    validator = ValueRangeValidator()
    with pytest.raises(RestFrameworkValidationError) as excinfo:
        validator({'attribute': range_attribute, 'text': text}, MockedValueSerializer(project))

    assert 'text' in excinfo.value.detail


@pytest.mark.parametrize('text', [None, '', 'not a number', 'inf', '-inf', 'nan'])
def test_validator_not_a_number(project, range_attribute, text):
    # texts which are not finite numbers are not checked
    validator = ValueRangeValidator()
    validator({'attribute': range_attribute, 'text': text}, MockedValueSerializer(project))


def test_validator_instance(project, range_attribute):
    # on update, the attribute is taken from the instance
    validator = ValueRangeValidator()
    with pytest.raises(RestFrameworkValidationError):
        validator({'text': '121'}, MockedValueSerializer(project, instance=SimpleNamespace(attribute=range_attribute)))


def test_validator_no_attribute(project):
    validator = ValueRangeValidator()
    validator({'text': '121'}, MockedValueSerializer(project))


def test_validator_no_catalog(project, range_attribute):
    project.catalog = None

    validator = ValueRangeValidator()
    validator({'attribute': range_attribute, 'text': '121'}, MockedValueSerializer(project))


def test_validator_no_bounds(project, text_attribute):
    # the questions of the attribute have no minimum and maximum
    validator = ValueRangeValidator()
    validator({'attribute': text_attribute, 'text': '-1000'}, MockedValueSerializer(project))


def test_validator_range_widget_default(project, range_attribute):
    # the range widget has a default range of 0 to 100
    Question.objects.filter(id__in=range_question_ids).update(minimum=None, maximum=None)

    validator = ValueRangeValidator()
    validator({'attribute': range_attribute, 'text': '100'}, MockedValueSerializer(project))
    with pytest.raises(RestFrameworkValidationError):
        validator({'attribute': range_attribute, 'text': '101'}, MockedValueSerializer(project))


def test_validator_minimum_only(project, text_attribute):
    Question.objects.filter(attribute=text_attribute).update(minimum=10)

    validator = ValueRangeValidator()
    validator({'attribute': text_attribute, 'text': '1000'}, MockedValueSerializer(project))
    with pytest.raises(RestFrameworkValidationError):
        validator({'attribute': text_attribute, 'text': '9'}, MockedValueSerializer(project))


def test_validator_maximum_only(project, text_attribute):
    Question.objects.filter(attribute=text_attribute).update(maximum=10)

    validator = ValueRangeValidator()
    validator({'attribute': text_attribute, 'text': '-1000'}, MockedValueSerializer(project))
    with pytest.raises(RestFrameworkValidationError):
        validator({'attribute': text_attribute, 'text': '11'}, MockedValueSerializer(project))


def test_validator_conflicting_bounds(project, range_attribute):
    # the questions of the attribute have different bounds, so the value is not checked
    Question.objects.filter(id=range_question_ids[1]).update(maximum=50)

    validator = ValueRangeValidator()
    validator({'attribute': range_attribute, 'text': '121'}, MockedValueSerializer(project))


def test_validator_same_bounds(project, range_attribute):
    # the questions of the attribute have the same (changed) bounds
    Question.objects.filter(id__in=range_question_ids).update(maximum=50)

    validator = ValueRangeValidator()
    with pytest.raises(RestFrameworkValidationError):
        validator({'attribute': range_attribute, 'text': '51'}, MockedValueSerializer(project))


@pytest.mark.parametrize(
    'text,number',
    [
        ('1', 1.0),
        ('-1.5', -1.5),
        ('1e2', 100.0),
        (None, None),
        ('', None),
        ('not a number', None),
        ('inf', None),
        ('nan', None),
    ],
)
def test_get_number(text, number):
    assert ValueRangeValidator.get_number(text) == number


@pytest.mark.parametrize(
    'widget_type,minimum,maximum,bounds',
    [
        ('text', None, None, (None, None)),
        ('text', 1, None, (1, None)),
        ('text', None, 10, (None, 10)),
        ('range', None, None, (0, 100)),
        ('range', 10, None, (10, 100)),
        ('range', None, 50, (0, 50)),
        ('range', 10, 50, (10, 50)),
    ],
)
def test_get_bounds(widget_type, minimum, maximum, bounds):
    question = SimpleNamespace(widget_type=widget_type, minimum=minimum, maximum=maximum)
    assert ValueRangeValidator.get_bounds(question) == bounds


@pytest.mark.parametrize('number', [0, 5, 10])
def test_validate_bounds(number):
    ValueRangeValidator.validate_bounds(number, 0, 10)


@pytest.mark.parametrize('number', [-1, 11])
def test_validate_bounds_error(number):
    with pytest.raises(DjangoValidationError):
        ValueRangeValidator.validate_bounds(number, 0, 10)


def test_validate_bounds_none():
    ValueRangeValidator.validate_bounds(-1000, None, None)
