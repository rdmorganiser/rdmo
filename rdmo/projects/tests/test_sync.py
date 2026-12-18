import pytest

from django.contrib.auth.models import Group, Permission, User
from django.contrib.sites.models import Site
from django.urls import reverse

from rdmo.management.imports import import_element
from rdmo.projects import sync
from rdmo.projects.sync import sync_task_or_view_to_projects, sync_tasks_or_views_for_project
from rdmo.questions.models import Catalog
from rdmo.tasks.constants import TaskTypes
from rdmo.tasks.models import Task
from rdmo.views.models import View

from ..models import Membership, Project
from .helpers.assignments import assigned_projects


@pytest.fixture(params=[pytest.param((Task, 'active_tasks'), id='task'), pytest.param((View, 'views'), id='view')])
def element_kind(request, settings):
    settings.MULTISITE = False
    return request.param


@pytest.fixture
def site(db):
    return Site.objects.create(name='Sync site', domain='sync.example.com')


@pytest.fixture
def catalogs(db):
    catalog = Catalog.objects.create(uri_prefix='https://example.com', uri_path='sync-catalog')
    other_catalog = Catalog.objects.create(uri_prefix='https://example.com', uri_path='sync-other-catalog')
    return catalog, other_catalog


def create_element(model, site, name, **kwargs):
    element = model.objects.create(uri_prefix='https://example.com', uri_path=name, **kwargs)
    element.sites.add(site)
    return element


def assert_assigned_projects(element, *projects):
    if isinstance(element, Task):
        assigned_ids = element.issues.active().values_list('project_id', flat=True)
    else:
        assigned_ids = element.projects.values_list('pk', flat=True)
    # Comparing rows also checks for duplicate active issues.
    assert sorted(assigned_ids) == sorted(project.pk for project in projects)


@pytest.mark.parametrize('source', ['api', 'admin', 'import'])
def test_saving_task_restrictions_reconciles_once(client, login, mocker, settings, site, catalogs, source):
    settings.MULTISITE = False
    catalog, other_catalog = catalogs
    original_project = Project.objects.create(title='Original assignment', site=site, catalog=catalog)
    new_project = Project.objects.create(title='New assignment', site=site, catalog=other_catalog)
    Project.objects.create(title='Unrelated project', site=site)
    login('admin')
    sync_issues = mocker.spy(sync, 'sync_task_issues')
    data = {
        'uri_prefix': 'https://example.com',
        'uri_path': 'batched-task',
        'task_type': TaskTypes.TASK,
        'available': True,
    }
    uri = Task.build_uri(data['uri_prefix'], data['uri_path'])

    def save_task(task_catalog, task=None):
        restrictions = {'catalogs': [task_catalog.pk], 'sites': [site.pk]}
        if source == 'api':
            if task is None:
                url = reverse('v1-tasks:task-list')
                response = client.post(url, {**data, **restrictions}, content_type='application/json')
                assert response.status_code == 201, response.json()
            else:
                url = reverse('v1-tasks:task-detail', args=[task.pk])
                response = client.patch(url, restrictions, content_type='application/json')
                assert response.status_code == 200, response.json()
        elif source == 'admin':
            if task is None:
                url = reverse('admin:tasks_task_add')
            else:
                url = reverse('admin:tasks_task_change', args=[task.pk])
            response = client.post(url, {**data, **restrictions})
            assert response.status_code == 302, response.context['adminform'].form.errors
        else:
            element = import_element({
                **data, 'model': 'tasks.task', 'uri': uri, 'catalogs': [{'uri': task_catalog.uri}],
            }, current_site=site)
            assert not element['errors']

    save_task(catalog)
    sync_issues.assert_called_once()
    task = Task.objects.get(uri=uri)
    issue = task.issues.get()
    assert issue.project == original_project
    assert issue.available

    sync_issues.reset_mock()
    save_task(other_catalog, task)
    sync_issues.assert_called_once()
    assert set(task.issues.values_list('project_id', 'available')) == {
        (original_project.pk, False), (new_project.pk, True),
    }
    assert task.issues.get(project=original_project) == issue


def test_project_creation_and_catalog_replacement(element_kind, site, catalogs):
    model, relation = element_kind
    catalog, other_catalog = catalogs
    original_element = create_element(model, site, 'original')
    original_element.catalogs.add(catalog)
    replacement_element = create_element(model, site, 'replacement')
    replacement_element.catalogs.add(other_catalog)
    unrestricted_element = create_element(model, site, 'unrestricted')

    project = Project.objects.create(title='Project switching catalogs', site=site, catalog=catalog)
    other_project = Project.objects.create(title='Project keeping its catalog', site=site, catalog=catalog)
    assert set(getattr(project, relation).all()) == {original_element, unrestricted_element}
    assert set(getattr(other_project, relation).all()) == {original_element, unrestricted_element}

    project.catalog = other_catalog
    project.save(update_fields=['catalog'])

    assert set(getattr(project, relation).all()) == {replacement_element, unrestricted_element}
    assert set(getattr(other_project, relation).all()) == {original_element, unrestricted_element}


def test_catalog_edits_sync_assignments(element_kind, site, catalogs):
    model, _ = element_kind
    catalog, other_catalog = catalogs
    unmatched_catalog = Catalog.objects.create(uri_prefix='https://example.com', uri_path='sync-unmatched-catalog')
    matching_project = Project.objects.create(title='Matching catalog', site=site, catalog=catalog)
    other_project = Project.objects.create(title='Other catalog', site=site, catalog=other_catalog)
    unmatched_project = Project.objects.create(title='Unmatched catalog', site=site, catalog=unmatched_catalog)
    unchanged_element = create_element(model, site, 'unchanged-catalog')
    unchanged_element.catalogs.add(catalog)
    element = create_element(model, site, 'catalog-restricted')
    assert_assigned_projects(unchanged_element, matching_project)

    element.catalogs.add(catalog)
    assert_assigned_projects(element, matching_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.catalogs.set([catalog, other_catalog])
    assert_assigned_projects(element, matching_project, other_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.catalogs.remove(catalog)
    assert_assigned_projects(element, other_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.catalogs.clear()
    assert_assigned_projects(element, matching_project, other_project, unmatched_project)
    assert_assigned_projects(unchanged_element, matching_project)


@pytest.mark.parametrize('multisite', [False, True], ids=['single-site', 'multisite'])
def test_site_edits_sync_assignments(element_kind, site, catalogs, settings, multisite):
    settings.MULTISITE = multisite
    model, _ = element_kind
    catalog, _ = catalogs
    other_site = Site.objects.create(name='Other sync site', domain='other-sync.example.com')
    unmatched_site = Site.objects.create(name='Unmatched sync site', domain='unmatched-sync.example.com')
    matching_project = Project.objects.create(title='Matching site', site=site, catalog=catalog)
    other_project = Project.objects.create(title='Other site', site=other_site, catalog=catalog)
    unmatched_project = Project.objects.create(title='Unmatched site', site=unmatched_site, catalog=catalog)
    unchanged_element = create_element(model, site, 'unchanged-site')
    unchanged_element.catalogs.add(catalog)
    element = model.objects.create(uri_prefix='https://example.com', uri_path='site-restricted')
    element.catalogs.add(catalog)
    projects_without_site_restrictions = () if multisite else (matching_project, other_project, unmatched_project)
    assert_assigned_projects(element, *projects_without_site_restrictions)
    assert_assigned_projects(unchanged_element, matching_project)

    element.sites.add(site)
    assert_assigned_projects(element, matching_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.sites.set([site, other_site])
    assert_assigned_projects(element, matching_project, other_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.sites.set([other_site])
    assert_assigned_projects(element, other_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.sites.remove(other_site)
    assert_assigned_projects(element, *projects_without_site_restrictions)
    assert_assigned_projects(unchanged_element, matching_project)

    element.sites.add(unmatched_site)
    assert_assigned_projects(element, unmatched_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.sites.clear()
    assert_assigned_projects(element, *projects_without_site_restrictions)
    assert_assigned_projects(unchanged_element, matching_project)


def test_group_restriction_matches_only_owner_groups(element_kind, site):
    model, _ = element_kind
    shared_group = Group.objects.create(name='Sync restriction')
    other_group = Group.objects.create(name='Other sync group')
    matching_project = Project.objects.create(title='Project with a matching owner', site=site)
    other_project = Project.objects.create(title='Project with a matching guest', site=site)
    unmatched_project = Project.objects.create(title='Project with an unrelated owner group', site=site)
    create_owner_group(unmatched_project, 'unmatched')
    matching_owner = User.objects.create(username='sync-matching-owner')
    matching_owner.groups.add(shared_group, other_group)
    other_owner = User.objects.create(username='sync-other-owner')
    other_owner.groups.add(other_group)
    Membership.objects.create(project=matching_project, user=matching_owner, role='owner')
    Membership.objects.create(project=other_project, user=other_owner, role='owner')
    Membership.objects.create(project=other_project, user=matching_owner, role='guest')
    unchanged_element = create_element(model, site, 'unchanged-group')
    unchanged_element.groups.add(shared_group)
    element = create_element(model, site, 'group-restricted')
    assert_assigned_projects(unchanged_element, matching_project)

    element.groups.add(shared_group)
    assert_assigned_projects(element, matching_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.groups.set([shared_group, other_group])
    assert_assigned_projects(element, matching_project, other_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.groups.remove(other_group)
    assert_assigned_projects(element, matching_project)
    assert_assigned_projects(unchanged_element, matching_project)

    element.groups.clear()
    assert_assigned_projects(element, matching_project, other_project, unmatched_project)
    assert_assigned_projects(unchanged_element, matching_project)


def test_saving_availability_updates_assignments(element_kind, site):
    model, _ = element_kind
    project = Project.objects.create(title='Project with a regular owner', site=site)
    owner = User.objects.create(username='sync-regular-owner')
    Membership.objects.create(project=project, user=owner, role='owner')
    element = create_element(model, site, 'availability')
    assert assigned_projects(element) == {project}

    element.available = False
    element.save(update_fields=['available'])
    assert not assigned_projects(element)

    element.available = True
    element.save(update_fields=['available'])
    assert assigned_projects(element) == {project}


@pytest.mark.parametrize('access', ['user-permission', 'group-permission', 'editor', 'reviewer'])
def test_adding_a_member_without_permission_removes_unavailable_elements(element_kind, site, access):
    model, _ = element_kind
    project = Project.objects.create(title='Project with a privileged owner', site=site)
    owner = User.objects.create(username='sync-privileged-owner')
    if access in ('editor', 'reviewer'):
        getattr(owner.role, access).add(site)
    else:
        permission = Permission.objects.get(
            content_type__app_label=model._meta.app_label,
            codename=f'view_{model._meta.model_name}',
        )
        if access == 'group-permission':
            group = Group.objects.create(name='Sync view permission')
            group.permissions.add(permission)
            owner.groups.add(group)
        else:
            owner.user_permissions.add(permission)

    Membership.objects.create(project=project, user=owner, role='owner')
    element = create_element(model, site, 'privileged-only', available=False)
    assert assigned_projects(element) == {project}

    sync_tasks_or_views_for_project(model, project)
    assert assigned_projects(element) == {project}

    guest = User.objects.create(username='sync-unprivileged-guest')
    if access in ('editor', 'reviewer'):
        other_site = Site.objects.create(name='Other permission site', domain='other-permissions.example.com')
        getattr(guest.role, access).add(other_site)
    Membership.objects.create(project=project, user=guest, role='guest')
    assert not assigned_projects(element)

    sync_task_or_view_to_projects(element)
    assert not assigned_projects(element)


@pytest.mark.parametrize('restriction', ['catalogs', 'sites', 'groups'])
def test_reverse_restriction_edits_sync_assignments(element_kind, site, catalogs, settings, restriction):
    model, _ = element_kind
    catalog, other_catalog = catalogs
    other_site = site
    if restriction == 'sites':
        settings.MULTISITE = True
        other_site = Site.objects.create(name='Reverse sync site', domain='reverse-sync.example.com')
    matching_project = Project.objects.create(title='Matching restriction', site=site, catalog=catalog)
    other_project = Project.objects.create(title='Other restriction', site=other_site, catalog=other_catalog)
    element = model.objects.create(uri_prefix='https://example.com', uri_path='reverse-restricted')

    if restriction == 'sites':
        matching_restriction, other_restriction = site, other_site
    else:
        element.sites.add(site)
        if restriction == 'catalogs':
            matching_restriction, other_restriction = catalog, other_catalog
        else:
            matching_restriction = create_owner_group(matching_project, 'matching')
            other_restriction = create_owner_group(other_project, 'other')

    getattr(element, restriction).add(other_restriction)
    assert assigned_projects(element) == {other_project}

    reverse_relation = getattr(matching_restriction, f'{model._meta.model_name}_set')
    reverse_relation.add(element)
    assert assigned_projects(element) == {matching_project, other_project}

    reverse_relation.remove(element)
    assert assigned_projects(element) == {other_project}

    reverse_relation.add(element)
    reverse_relation.clear()
    assert assigned_projects(element) == {other_project}


def create_owner_group(project, name):
    group = Group.objects.create(name=f'Sync owner group {name}')
    owner = User.objects.create(username=f'sync-owner-{name}')
    owner.groups.add(group)
    Membership.objects.create(project=project, user=owner, role='owner')
    return group


def test_unavailable_elements_require_a_project_member(element_kind, site):
    model, _ = element_kind
    project = Project.objects.create(title='Project without members', site=site)
    element = create_element(model, site, 'requires-members', available=False)
    assert not assigned_projects(element)

    sync_tasks_or_views_for_project(model, project)

    assert not assigned_projects(element)


def test_multisite_projects_without_a_site_have_no_assignments(db, element_kind, settings):
    settings.MULTISITE = True
    model, relation = element_kind
    model.objects.create(uri_prefix='https://example.com', uri_path='unsited-element')
    project = Project.objects.create(title='Project without a site')

    assert not getattr(project, relation).exists()
