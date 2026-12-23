from collections import defaultdict
from datetime import date, timedelta
from itertools import zip_longest

from rdmo.tasks.constants import TaskTypes

from .utils import compute_value_maps


def compute_resolve(task_type, conditions, attribute_values_map):
    if task_type != TaskTypes.TASK:
        return True

    # An ordinary task needs at least one matching condition to resolve.
    return any(condition.resolve(attribute_values_map.get(condition.source_id, ())) for condition in conditions)


def compute_dates(start_dates, end_dates, *, days_before, days_after):
    before = timedelta(days=days_before or 0)
    after = timedelta(days=days_after or 0)

    dates = []
    for start_date, end_date in zip_longest(start_dates, end_dates):
        has_start_date = isinstance(start_date, date)
        has_end_date = isinstance(end_date, date)

        if has_start_date and has_end_date:
            dates.append(
                {
                    'start_date': start_date - before,
                    'end_date': end_date + after,
                }
            )
        elif has_start_date:
            dates.append(
                {
                    'start_date': start_date - before + after,
                }
            )
        elif has_end_date:
            dates.append(
                {
                    'end_date': end_date - before + after,
                }
            )

    return dates


def annotate_issues(issues):
    # compute resolve and dates for issues of one or more projects with one query for the values,
    # relies on select_related('task'), condition_prefetch('task__conditions') and annotate_active(),
    # issues whose task was deleted are skipped, Issue.resolve and Issue.dates handle them
    from .models import Value

    issues = [issue for issue in issues if issue.task is not None]
    if not issues:
        return

    source_ids = {condition.source_id for issue in issues for condition in issue.task.conditions.all()}
    date_attribute_ids = {
        attribute_id
        for issue in issues
        for attribute_id in (issue.task.start_attribute_id, issue.task.end_attribute_id)
    }

    values = Value.objects.filter(
        project_id__in={issue.project_id for issue in issues},
        snapshot=None,
        attribute_id__in=(source_ids | date_attribute_ids) - {None},
    ).select_related('option')

    # group the values by project, keeping the default value ordering for positional date pairing
    project_values = defaultdict(list)
    for value in values:
        project_values[value.project_id].append(value)

    attribute_values_maps = {project_id: compute_value_maps(values)[0] for project_id, values in project_values.items()}

    for issue in issues:
        attribute_values_map = attribute_values_maps.get(issue.project_id, {})
        conditions = list(issue.task.conditions.all())
        # override the cached_properties Issue.resolve and Issue.dates
        issue.resolve = issue.active and compute_resolve(issue.task.task_type, conditions, attribute_values_map)
        issue.dates = compute_dates(
            [value.value for value in attribute_values_map.get(issue.task.start_attribute_id, ())],
            [value.value for value in attribute_values_map.get(issue.task.end_attribute_id, ())],
            days_before=issue.task.days_before,
            days_after=issue.task.days_after,
        )
