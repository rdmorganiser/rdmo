import pytest

from django.contrib.auth.models import Group, User
from django.contrib.sites.models import Site

from rdmo.projects.models import Membership, Project, Visibility
from rdmo.questions.models import Catalog
from rdmo.views.models import View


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
def view(db):
    return View.objects.create(uri_prefix='http://example.com/terms', uri_path='test-view')


def test_filter_project_catalogs(project, view):
    # no catalogs -> the view is used for all projects
    assert view in project.views

    view.catalogs.set([Catalog.objects.get(id=2)])
    assert view not in project.views

    view.catalogs.add(project.catalog)
    assert view in project.views


def test_filter_project_sites(settings, project, view):
    settings.MULTISITE = False

    # no sites -> the view is used for all projects (without MULTISITE)
    assert view in project.views

    view.sites.set([Site.objects.get(id=2)])
    assert view not in project.views

    view.sites.add(project.site)
    assert view in project.views


def test_filter_project_sites_multisite(settings, project, view):
    settings.MULTISITE = True

    # no sites -> the view is used for no project (with MULTISITE)
    assert view not in project.views

    view.sites.set([project.site])
    assert view in project.views


def test_filter_project_sites_multisite_without_site(settings, project, view):
    settings.MULTISITE = True
    project.site = None
    project.save()

    # a project without a site gets no views, not even the views without sites (with MULTISITE)
    assert view not in project.views

    view.sites.set([Site.objects.get(id=1)])
    assert view not in project.views


def test_filter_project_groups(project, view):
    group = Group.objects.create(name='Test group')

    view.groups.set([group])
    assert view not in project.views

    # the groups of the project are the groups of its owners
    User.objects.get(username='user').groups.add(group)
    assert view in project.views


def test_filter_project_availability(project, view):
    view.available = False
    view.save()

    # the project has a member without the views.view_view permission
    assert view not in project.views

    # a superuser does not change that
    Membership.objects.create(project=project, user=User.objects.get(username='admin'), role='guest')
    assert view not in project.views

    # without the member, all members have the permission
    project.memberships.filter(user__username='user').delete()
    assert view in project.views


def test_filter_project_availability_visibility(project, view):
    view.available = False
    view.save()

    # all members of the project have the view permission
    project.memberships.filter(user__username='user').delete()
    Membership.objects.create(project=project, user=User.objects.get(username='admin'), role='owner')
    assert view in project.views

    # unavailable views are not used for visible projects
    Visibility.objects.create(project=project)
    assert view not in Project.objects.get(pk=project.pk).views


def test_filter_project_availability_without_members(project, view):
    project.memberships.all().delete()
    assert view in project.views

    # unavailable views are not used for projects without members
    view.available = False
    view.save()
    assert view not in project.views


def test_filter_project_no_duplicates(project, view):
    view.catalogs.set([project.catalog, Catalog.objects.get(id=2)])
    view.sites.set([project.site, Site.objects.get(id=2)])

    assert list(project.views).count(view) == 1


def test_filter_project_equals_manager(project):
    assert set(project.views) == set(View.objects.filter_project(project))


@pytest.mark.parametrize('multisite', [False, True])
def test_filter_task_or_view(db, settings, multisite):
    settings.MULTISITE = multisite

    # without unavailable views, the projects are the same as for View.objects.filter_project
    View.objects.update(available=True)
    for instance in View.objects.all():
        projects = {project for project in Project.objects.all() if instance in project.views}
        assert set(Project.objects.filter_task_or_view(instance)) == projects


def test_filter_task_or_view_unavailable(project, view):
    assert project in Project.objects.filter_task_or_view(view)

    view.available = False
    view.save()

    # unavailable views are not counted for any project, regardless of the permissions of the members
    assert not Project.objects.filter_task_or_view(view).exists()
