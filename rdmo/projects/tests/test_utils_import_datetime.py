from datetime import datetime, timedelta, timezone

import pytest

from django.utils.timezone import make_aware

from rdmo.projects.imports.utils import get_datetime

cest = timezone(timedelta(hours=2))

valid_dates = [
    # like RDMO exports them
    ('2018-07-23T13:29:20.935000+02:00', datetime(2018, 7, 23, 13, 29, 20, 935000, tzinfo=cest)),
    ('2018-07-23T11:29:20Z', datetime(2018, 7, 23, 11, 29, 20, tzinfo=timezone.utc)),
    # without a timezone, the date is interpreted in the current timezone
    ('2018-07-23T13:29:20', make_aware(datetime(2018, 7, 23, 13, 29, 20))),
    ('2018-07-23', make_aware(datetime(2018, 7, 23))),
]

invalid_dates = [
    None,          # missing
    '',            # empty
    'not a date',  # malformed
]


@pytest.mark.parametrize('text,value', valid_dates)
def test_get_datetime(text, value):
    assert get_datetime(text) == value


@pytest.mark.parametrize('text', invalid_dates)
def test_get_datetime_invalid(text):
    with pytest.raises(ValueError, match='is not a valid datetime'):
        get_datetime(text)


def test_get_datetime_well_formatted_but_invalid():
    # the ValueError is raised by parse_datetime
    with pytest.raises(ValueError, match=r'month must be in 1\.\.12'):
        get_datetime('2018-13-23T13:29:20.935000+02:00')
