from .utils import compute_value_maps


def compute_issues_list(project, issues):
    if not issues:
        return issues

    source_ids = {
        condition.source_id
        for issue in issues
        for condition in issue.task.conditions.all()
    }
    date_attribute_ids = {
        attribute_id
        for issue in issues
        for attribute_id in (issue.task.start_attribute_id, issue.task.end_attribute_id)
    }

    # Keep the default value ordering for positional date pairing.
    values = project.values.filter(
        snapshot=None,
        attribute_id__in=(source_ids | date_attribute_ids) - {None},
    ).select_related('option')
    attribute_values_map, _, _ = compute_value_maps(values)

    # assign the project instance so Issue.questions can reuse the prefetched catalog
    for issue in issues:
        issue.project = project
        issue.prepared_resolve = issue.compute_resolve(attribute_values_map)
        issue.prepared_dates = issue.compute_dates(
            attribute_values_map.get(issue.task.start_attribute_id, ()),
            attribute_values_map.get(issue.task.end_attribute_id, ()),
        )

    return issues
