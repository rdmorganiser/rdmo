import os
import subprocess
import sys

import django
from django.conf import settings
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils.timezone import now


def test_issue_availability_upgrade():
    # Earlier migrations use the default database alias. Give this test its own default database.
    result = subprocess.run(
        [sys.executable, __file__],
        env={**os.environ, 'PYTHONPATH': os.pathsep.join(sys.path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def check_issue_availability_upgrade():
    settings.DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
    django.setup()

    before = [('projects', '0064_integration_title'), ('tasks', '0040_task_task_area_task_type')]
    old_apps = MigrationExecutor(connection).migrate(before).apps
    project = old_apps.get_model('projects', 'Project').objects.create(
        title='Project with legacy issues', created=now(), updated=now(), tree_id=1, lft=1, rght=2, level=0,
    )
    task = old_apps.get_model('tasks', 'Task').objects.create(
        uri_prefix='https://example.com', uri_path='legacy-task',
    )
    issue_model = old_apps.get_model('projects', 'Issue')
    open_issue = issue_model.objects.create(project=project, task=task, status='open')
    closed_issue = issue_model.objects.create(project=project, task=task, status='closed')
    integration = old_apps.get_model('projects', 'Integration').objects.create(
        project=project, title='Legacy integration', provider_key='oauth',
    )
    resource = old_apps.get_model('projects', 'IssueResource').objects.create(
        issue=closed_issue, integration=integration, url='https://example.com/issues/legacy',
    )

    after = [('projects', '0065_issue_availability')]
    new_apps = MigrationExecutor(connection).migrate(after).apps
    upgraded_project = new_apps.get_model('projects', 'Project').objects.get(pk=project.pk)
    assert set(upgraded_project.tasks.values_list('pk', flat=True)) == {task.pk}
    assert set(upgraded_project.issues.values_list('pk', 'task_id', 'status', 'available')) == {
        (open_issue.pk, task.pk, 'open', True),
        (closed_issue.pk, task.pk, 'closed', True),
    }
    upgraded_resource = new_apps.get_model('projects', 'IssueResource').objects.get(pk=resource.pk)
    assert upgraded_resource.issue_id == closed_issue.pk
    assert upgraded_resource.integration_id == integration.pk
    assert upgraded_resource.url == resource.url


if __name__ == '__main__':
    check_issue_availability_upgrade()
