from io import StringIO

import pytest

from django.contrib.auth.models import User
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.urls import reverse

from rdmo.questions.models import Catalog
from rdmo.tasks.constants import TaskTypes
from rdmo.tasks.models import Task

from ..models import Integration, Issue, IssueResource, Membership, Project, Snapshot
from ..serializers.exports import ProjectSerializer, SnapshotSerializer


@pytest.fixture
def closed_issue(db, settings):
    settings.MULTISITE = False
    site = Site.objects.get_current()
    catalog = Catalog.objects.create(uri_prefix='https://example.com', uri_path='issue-catalog')
    project = Project.objects.create(title='Project with issue history', site=site, catalog=catalog)
    Membership.objects.create(project=project, user=User.objects.get(username='owner'), role='owner')
    task = Task.objects.create(
        uri_prefix='https://example.com', uri_path='issue-task', task_type=TaskTypes.RECOMMENDATION
    )
    task.catalogs.add(catalog)
    task.sites.add(site)

    issue = project.issues.get(task=task)
    issue.status = Issue.ISSUE_STATUS_CLOSED
    issue.save(update_fields=['status'])
    integration = Integration.objects.create(project=project, title='Sync integration', provider_key='oauth')
    IssueResource.objects.create(issue=issue, integration=integration, url='https://example.com/issues/closed')
    return issue


def issue_detail_urls(issue):
    return (
        reverse('v1-projects:issue-detail', args=[issue.pk]),
        reverse('v1-projects:project-issue-detail', args=[issue.project_id, issue.pk]),
    )


def assert_issue_is_hidden(client, issue):
    list_urls = (
        reverse('v1-projects:issue-list'),
        reverse('v1-projects:project-issue-list', args=[issue.project_id]),
    )
    for url in list_urls:
        response = client.get(url)
        assert response.status_code == 200
        assert issue.pk not in {item['id'] for item in response.json()}

    issue_url, project_issue_url = issue_detail_urls(issue)
    assert client.get(issue_url).status_code == 404
    assert client.get(project_issue_url).status_code == 404
    assert client.patch(project_issue_url, {'status': 'open'}, content_type='application/json').status_code == 404
    send_url = reverse('v1-projects:project-issue-send-content', args=[issue.project_id, issue.pk])
    assert client.get(send_url).status_code == 404


def test_new_assignments_create_issues_in_both_directions(db, settings):
    settings.MULTISITE = True
    site = Site.objects.create(name='Issue sync site', domain='issue-sync.example.com')
    existing_task = Task.objects.create(uri_prefix='https://example.com', uri_path='existing-task')
    existing_task.sites.add(site)

    project = Project.objects.create(title='New project', site=site)
    assert list(project.issues.values_list('task_id', flat=True)) == [existing_task.pk]

    new_task = Task.objects.create(uri_prefix='https://example.com', uri_path='new-task')
    new_task.sites.add(site)
    issue = project.issues.get(task=new_task)
    assert issue.available
    assert issue.status == Issue.ISSUE_STATUS_OPEN


def test_deleting_a_task_preserves_and_hides_its_issue(client, login, closed_issue):
    login('owner')
    task, resource = closed_issue.task, closed_issue.resources.get()
    task_id = task.pk
    assert closed_issue.resolve
    for url in issue_detail_urls(closed_issue):
        assert client.get(url).status_code == 200

    task.delete()

    closed_issue.refresh_from_db()
    assert closed_issue.task is None
    assert not closed_issue.available
    assert not closed_issue.resolve
    assert closed_issue.status == Issue.ISSUE_STATUS_CLOSED
    assert closed_issue.resources.get() == resource
    assert closed_issue.questions == []
    assert closed_issue.dates == []
    assert not closed_issue.project.tasks.filter(pk=task_id).exists()
    assert_issue_is_hidden(client, closed_issue)


@pytest.mark.parametrize('change', ['catalog', 'availability'])
def test_temporary_ineligibility_preserves_and_restores_issue(client, login, closed_issue, change):
    login('owner')
    project, task = closed_issue.project, closed_issue.task
    resource = closed_issue.resources.get()
    original_catalog = project.catalog
    assert closed_issue.resolve

    if change == 'catalog':
        project.catalog = Catalog.objects.create(uri_prefix='https://example.com', uri_path='issue-other-catalog')
        project.save(update_fields=['catalog'])
    else:
        task.available = False
        task.save(update_fields=['available'])

    closed_issue.refresh_from_db()
    assert closed_issue.task == task
    assert not closed_issue.available
    assert not closed_issue.resolve
    assert closed_issue.status == Issue.ISSUE_STATUS_CLOSED
    assert closed_issue.resources.get() == resource
    assert not project.active_tasks.filter(pk=task.pk).exists()
    assert project.tasks.filter(pk=task.pk).exists()
    assert task.projects.filter(pk=project.pk).exists()
    assert_issue_is_hidden(client, closed_issue)

    if change == 'catalog':
        project.catalog = original_catalog
        project.save(update_fields=['catalog'])
    else:
        task.available = True
        task.save(update_fields=['available'])

    restored_issue = project.issues.get(task=task)
    assert restored_issue == closed_issue
    assert restored_issue.available
    assert restored_issue.resolve
    assert restored_issue.status == Issue.ISSUE_STATUS_CLOSED
    assert restored_issue.resources.get() == resource
    for url in issue_detail_urls(restored_issue):
        assert client.get(url).status_code == 200


def test_sync_projects_reuses_existing_issues(closed_issue):
    project, task = closed_issue.project, closed_issue.task
    resource = closed_issue.resources.get()
    closed_issue.available = False
    closed_issue.save(update_fields=['available'])
    assert not closed_issue.available

    for _ in range(2):
        call_command('sync_projects', '--tasks', stdout=StringIO())
        restored_issue = project.issues.get(task=task)
        assert restored_issue == closed_issue
        assert restored_issue.available
        assert restored_issue.status == Issue.ISSUE_STATUS_CLOSED
        assert restored_issue.resources.get() == resource


def test_sync_projects_creates_a_missing_issue(closed_issue):
    project, task = closed_issue.project, closed_issue.task
    old_id = closed_issue.pk
    closed_issue.delete()

    for _ in range(2):
        call_command('sync_projects', '--tasks', stdout=StringIO())
        new_issue = project.issues.get(task=task)
        assert new_issue.pk != old_id
        assert new_issue.available
        assert new_issue.status == Issue.ISSUE_STATUS_OPEN


def test_exports_and_command_show_use_only_active_issues(closed_issue):
    project, task = closed_issue.project, closed_issue.task
    other_project = Project.objects.create(title='Other project with the same task', site=project.site,
                                           catalog=project.catalog)
    snapshot = Snapshot.objects.create(project=project, title='Snapshot with issue history')

    closed_issue.available = False
    closed_issue.save(update_fields=['available'])

    assert task.uri not in ProjectSerializer(project).data['tasks']
    assert task.uri not in SnapshotSerializer(snapshot).data['tasks']
    assert task.uri in ProjectSerializer(other_project).data['tasks']

    output = StringIO()
    call_command('sync_projects', '--show', stdout=output)
    project_header = f'Project "{project.title}" [id={project.pk}]:\n'
    project_output = output.getvalue().split(project_header, 1)[1].split('\n\n', 1)[0]
    assert task.uri not in project_output
    closed_issue.refresh_from_db()
    assert not closed_issue.available
