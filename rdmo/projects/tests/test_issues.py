from datetime import date

from rdmo.conditions.constants import RelationTypes
from rdmo.conditions.models import Condition
from rdmo.tasks.constants import TaskTypes

from ..issues import compute_dates, compute_resolve
from ..models import Value


def test_compute_resolution_task_without_conditions():
    assert compute_resolve(TaskTypes.TASK, (), {}) is False


def test_compute_resolution_evaluates_empty_values():
    condition = Condition(source_id=1, relation=RelationTypes.RELATION_EMPTY)
    value = Value(attribute_id=condition.source_id, text='answer')

    assert compute_resolve(TaskTypes.TASK, [condition], {}) is True
    assert compute_resolve(TaskTypes.TASK, [condition], {value.attribute_id: [value]}) is False


def test_compute_resolution_recommendation():
    condition = Condition(source_id=1, relation=RelationTypes.RELATION_NOT_EMPTY)

    assert compute_resolve(TaskTypes.RECOMMENDATION, [condition], {}) is True


def test_compute_dates_preserves_positions_and_offsets():
    start_dates = [date(2026, 1, 10), 'invalid', date(2026, 1, 30)]
    end_dates = [date(2026, 1, 12), date(2026, 1, 22)]

    assert compute_dates(start_dates, end_dates, days_before=2, days_after=3) == [
        {'start_date': date(2026, 1, 8), 'end_date': date(2026, 1, 15)},
        {'end_date': date(2026, 1, 23)},
        {'start_date': date(2026, 1, 31)},
    ]


def test_compute_dates_without_offsets():
    start_date = date(2026, 1, 10)

    assert compute_dates([start_date], [], days_before=None, days_after=None) == [
        {'start_date': start_date},
    ]
