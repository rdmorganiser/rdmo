from datetime import date

from rdmo.conditions.constants import RelationTypes
from rdmo.conditions.models import Condition
from rdmo.tasks.constants import TaskTypes

from ..issues import annotate_issues, compute_dates, compute_resolve
from ..models import Integration, Issue, IssueResource, Value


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


def test_issue_is_kept_and_inactive_when_task_is_deleted(db):
    issue = Issue.objects.filter(task__isnull=False).first()

    # use a non-default status and add a resource, to check that both survive the deletion of the task
    issue.status = Issue.ISSUE_STATUS_IN_PROGRESS
    issue.save()
    integration = Integration.objects.create(project=issue.project, title='Test', provider_key='github')
    IssueResource.objects.create(issue=issue, integration=integration, url='https://example.com/issues/1')
    resources = list(issue.resources.order_by('pk').values_list('pk', 'integration_id', 'url'))

    issue.task.delete()

    issue = Issue.objects.get(pk=issue.pk)
    assert issue.task is None
    assert issue.status == Issue.ISSUE_STATUS_IN_PROGRESS
    assert list(issue.resources.order_by('pk').values_list('pk', 'integration_id', 'url')) == resources
    assert issue.active is False
    assert issue.resolve is False
    assert issue.dates == []
    assert issue.questions == []

    assert not Issue.objects.filter(pk=issue.pk).filter_active().exists()
    assert Issue.objects.filter(pk=issue.pk).exclude_active().exists()

    issues = list(Issue.objects.filter(pk=issue.pk).annotate_active())
    annotate_issues(issues)
    annotated_issue = issues[0]
    assert annotated_issue.active is False
    assert annotated_issue.resolve is False
    assert annotated_issue.dates == []
