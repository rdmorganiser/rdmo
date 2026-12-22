import pytest

from django.contrib.auth.models import Permission

from rdmo.domain.models import Attribute
from rdmo.tasks.models import Task

from ..models import Issue, Project, Value, Visibility


def assert_active_equals_tasks(project_id):
    # Issue.objects.annotate_active() gives the same result as project.tasks (filter_project)
    project = Project.objects.get(pk=project_id)
    task_ids = set(project.tasks.values_list('id', flat=True))
    issues = Issue.objects.filter(project=project).annotate_active()
    assert {issue.task_id for issue in issues if issue.active} == {
        issue.task_id for issue in issues if issue.task_id in task_ids
    }
    return {issue.task_id for issue in issues if issue.active}


@pytest.mark.parametrize('set_value_id', [85, 148])  # current values and snapshot 1
@pytest.mark.parametrize('set_prefix', ['10', '11'])
def test_filter_set_excludes_sibling_prefix(db, set_value_id, set_prefix):
    # Arrange: tab 2 has index 1; sibling answers use prefixes 10 or 11.
    set_value = Value.objects.get(id=set_value_id)
    attribute = Attribute.objects.get(uri='http://example.com/terms/domain/blocks/a')
    sibling_value = Value.objects.create(
        project=set_value.project,
        snapshot=set_value.snapshot,
        attribute=attribute,
        set_prefix=set_prefix,
        text='Sibling answer',
    )

    # Act: collect the selected tab's answers.
    values = Value.objects.all().filter_set(set_value, set_value.project.catalog)

    # Assert: a matching string prefix must not include a sibling's answer.
    assert not values.filter(id=sibling_value.id).exists()


@pytest.mark.parametrize('multisite', [False, True])
def test_issue_active(db, settings, multisite):
    settings.MULTISITE = multisite

    for project_id in Issue.objects.values_list('project_id', flat=True).distinct():
        assert assert_active_equals_tasks(project_id)


def test_issue_active_unavailable(db):
    project = Project.objects.get(pk=1)
    Task.objects.update(available=False)

    # the members of the project do not have the view permission
    assert not assert_active_equals_tasks(project.id)

    # all members of the project have the view permission
    permission = Permission.objects.get(codename='view_task')
    for membership in project.memberships.all():
        membership.user.user_permissions.add(permission)
    assert assert_active_equals_tasks(project.id)

    # unavailable tasks are not used for visible projects
    visibility = Visibility.objects.create(project=project)
    assert not assert_active_equals_tasks(project.id)
    visibility.delete()

    # unavailable tasks are not used for projects without members
    project.memberships.all().delete()
    assert not assert_active_equals_tasks(project.id)


@pytest.mark.parametrize('multisite', [False, True])
def test_issue_active_without_site(db, settings, multisite):
    settings.MULTISITE = multisite
    Project.objects.filter(pk=1).update(site=None)

    # with MULTISITE, a project without a site gets no tasks (not even the tasks without sites)
    Task.objects.get(pk=1).sites.clear()
    active_task_ids = assert_active_equals_tasks(1)
    if multisite:
        assert not active_task_ids
    else:
        assert active_task_ids == {1}
