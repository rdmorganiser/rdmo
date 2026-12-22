import pytest

from django.contrib.auth.models import Group, User
from django.contrib.sites.models import Site

from rdmo.projects.models import Membership, Project, Visibility
from rdmo.questions.models import Catalog
from rdmo.tasks.models import Task


@pytest.fixture
def project(db):
    project = Project.objects.create(
        title='Test project',
        catalog=Catalog.objects.get(id=1),
        site=Site.objects.get(id=1),
    )
    Membership.objects.create(project=project, user=User.objects.get(username='user'), role='owner')
    return project


@pytest.fixture
def task(db):
    return Task.objects.create(uri_prefix='http://example.com/terms', uri_path='test-task')


def test_filter_project_catalogs(project, task):
    assert task in project.tasks

    task.catalogs.set([Catalog.objects.get(id=2)])
    assert task not in project.tasks

    task.catalogs.add(project.catalog)
    assert task in project.tasks


def test_filter_project_sites_multisite(settings, project, task):
    settings.MULTISITE = True
    assert task not in project.tasks

    task.sites.set([project.site])
    assert task in project.tasks


def test_filter_project_sites_multisite_without_site(settings, project, task):
    settings.MULTISITE = True
    project.site = None
    project.save()

    # a project without a site gets no tasks, not even the tasks without sites (with MULTISITE)
    assert task not in project.tasks

    task.sites.set([Site.objects.get(id=1)])
    assert task not in project.tasks


def test_filter_project_groups(project, task):
    group = Group.objects.create(name='Test group')

    task.groups.set([group])
    assert task not in project.tasks

    User.objects.get(username='user').groups.add(group)
    assert task in project.tasks


def test_filter_project_availability(project, task):
    task.available = False
    task.save()
    assert task not in project.tasks

    project.memberships.filter(user__username='user').delete()
    Membership.objects.create(project=project, user=User.objects.get(username='admin'), role='owner')
    assert task in project.tasks


def test_filter_project_availability_visibility(project, task):
    task.available = False
    task.save()

    # all members of the project have the view permission
    project.memberships.filter(user__username='user').delete()
    Membership.objects.create(project=project, user=User.objects.get(username='admin'), role='owner')
    assert task in project.tasks

    # unavailable tasks are not used for visible projects
    Visibility.objects.create(project=project)
    assert task not in Project.objects.get(pk=project.pk).tasks


def test_filter_project_availability_without_members(project, task):
    project.memberships.all().delete()
    assert task in project.tasks

    # unavailable tasks are not used for projects without members
    task.available = False
    task.save()
    assert task not in project.tasks


@pytest.mark.parametrize('multisite', [False, True])
def test_filter_task_or_view(db, settings, multisite):
    settings.MULTISITE = multisite

    # without unavailable tasks, the projects are the same as for Task.objects.filter_project
    Task.objects.update(available=True)
    for instance in Task.objects.all():
        projects = {project for project in Project.objects.all() if instance in project.tasks}
        assert set(Project.objects.filter_task_or_view(instance)) == projects


def test_filter_task_or_view_unavailable(project, task):
    assert project in Project.objects.filter_task_or_view(task)

    task.available = False
    task.save()

    # unavailable tasks are not counted for any project, regardless of the permissions of the members
    assert not Project.objects.filter_task_or_view(task).exists()
