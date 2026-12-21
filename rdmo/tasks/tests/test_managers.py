import pytest

from django.contrib.auth.models import Group, User
from django.contrib.sites.models import Site

from rdmo.projects.models import Membership, Project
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
