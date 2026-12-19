import pytest

from rdmo.core.constants import VALUE_TYPE_CHOICES, VALUE_TYPE_TEXT
from rdmo.projects.imports.utils import get_value_type

valid_value_types = [value_type for value_type, _label in VALUE_TYPE_CHOICES]

missing_value_types = [
    None,  # missing, e.g. in files from older RDMO versions
    '',    # empty
]

invalid_value_types = [
    'unknown',  # unknown
    'Text',     # wrong case
    ' text ',   # whitespace
]


@pytest.mark.parametrize('text', valid_value_types)
def test_get_value_type(text):
    assert get_value_type(text) == text


@pytest.mark.parametrize('text', missing_value_types)
def test_get_value_type_missing(text):
    assert get_value_type(text) == VALUE_TYPE_TEXT


@pytest.mark.parametrize('text', invalid_value_types)
def test_get_value_type_invalid(text):
    with pytest.raises(ValueError, match='is not a valid value type'):
        get_value_type(text)
