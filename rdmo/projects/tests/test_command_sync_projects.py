from io import StringIO

import pytest

from django.contrib.auth.models import User
from django.contrib.sites.models import Site
from django.core.management import call_command

from rdmo.questions.models import Catalog
from rdmo.tasks.models import Task
from rdmo.views.models import View

from ..models import Issue, Membership, Project
from .helpers.assignments import assigned_projects


@pytest.fixture
def inconsistent_assignments(db, settings):
    settings.MULTISITE = True
    site = Site.objects.create(name='Command sync site', domain='command-sync.example.com')
    catalog = Catalog.objects.create(uri_prefix='https://example.com', uri_path='command-catalog')
    other_catalog = Catalog.objects.create(uri_prefix='https://example.com', uri_path='command-other-catalog')
    project = Project.objects.create(title='Project with outdated assignments', site=site, catalog=catalog)
    eligible = {}
    ineligible = {}

    for model, relation in ((Task, 'tasks'), (View, 'views')):
        eligible_element = model.objects.create(uri_prefix='https://example.com', uri_path=f'eligible-{relation}')
        eligible_element.catalogs.add(catalog)
        eligible_element.sites.add(site)
        eligible[relation] = eligible_element

        ineligible_element = model.objects.create(uri_prefix='https://example.com', uri_path=f'ineligible-{relation}')
        ineligible_element.catalogs.add(other_catalog)
        ineligible_element.sites.add(site)
        ineligible[relation] = ineligible_element

        if model is Task:
            Issue.objects.filter(project=project, task=eligible_element).update(available=False)
            Issue.objects.update_or_create(project=project, task=ineligible_element, defaults={'available': True})
        else:
            project.views.set([ineligible_element])

    return project, eligible, ineligible


@pytest.mark.parametrize('flags', [('--tasks',), ('--views',), ('--tasks', '--views')], ids=['tasks', 'views', 'both'])
def test_sync_projects_repairs_selected_assignments(inconsistent_assignments, flags):
    project, eligible, ineligible = inconsistent_assignments
    expected_task = eligible['tasks'] if '--tasks' in flags else ineligible['tasks']
    expected_view = eligible['views'] if '--views' in flags else ineligible['views']

    for _ in range(2):
        output = StringIO()
        call_command('sync_projects', *flags, '--show', stdout=output)
        assert set(project.active_tasks) == {expected_task}
        assert set(project.views.all()) == {expected_view}
        assert project_output(project, output.getvalue()) == [
            f'- Catalog: {project.catalog_uri}',
            '- Tasks:',
            f'  - {expected_task.uri}',
            '- Views:',
            f'  - {expected_view.uri}',
        ]


def project_output(project, output):
    header = f'Project "{project.title}" [id={project.pk}]:'
    lines = output.splitlines()
    start = lines.index(header) + 1
    end = lines.index('', start)
    return lines[start:end]


def test_sync_projects_show_reports_stored_assignments(inconsistent_assignments):
    project, _, ineligible = inconsistent_assignments
    output = StringIO()

    call_command('sync_projects', '--show', stdout=output)

    assert project_output(project, output.getvalue()) == [
        f'- Catalog: {project.catalog_uri}',
        '- Tasks:',
        f"  - {ineligible['tasks'].uri}",
        '- Views:',
        f"  - {ineligible['views'].uri}",
    ]
    assert set(project.active_tasks) == {ineligible['tasks']}
    assert set(project.views.all()) == {ineligible['views']}


def test_sync_projects_show_without_catalog(db):
    project = Project.objects.create(title='Project without a catalog')
    output = StringIO()

    call_command('sync_projects', '--show', stdout=output)

    assert project_output(project, output.getvalue())[0] == '- Catalog: None'


@pytest.mark.parametrize('model', [Task, View], ids=['task', 'view'])
def test_sync_projects_repairs_site_mismatch(db, settings, model):
    settings.MULTISITE = True
    matching_site = Site.objects.create(name='Matching site', domain='matching-sync.example.com')
    other_site = Site.objects.create(name='Other site', domain='other-sync.example.com')
    matching_project = Project.objects.create(title='Project on matching site', site=matching_site)
    other_project = Project.objects.create(title='Project on other site', site=other_site)
    element = model.objects.create(uri_prefix='https://example.com', uri_path='site-restricted')
    element.sites.add(matching_site)
    seed_assignments(element, other_project)
    flag = '--tasks' if model is Task else '--views'

    call_command('sync_projects', flag, stdout=StringIO())

    assert assigned_projects(element) == {matching_project}


@pytest.mark.parametrize('model', [Task, View], ids=['task', 'view'])
def test_sync_projects_checks_members_of_projects(db, settings, model):
    settings.MULTISITE = True
    site = Site.objects.create(name='Permission sync site', domain='permission-sync.example.com')
    regular_project = Project.objects.create(title='Project with regular member', site=site)
    privileged_project = Project.objects.create(title='Project with privileged member', site=site)
    empty_project = Project.objects.create(title='Project without members', site=site)
    regular_user = User.objects.create(username='sync-regular-user')
    privileged_user = User.objects.create(username='sync-privileged-user', is_superuser=True)
    Membership.objects.create(project=regular_project, user=regular_user, role='owner')
    Membership.objects.create(project=privileged_project, user=privileged_user, role='owner')

    element = model.objects.create(uri_prefix='https://example.com', uri_path='unavailable', available=False)
    element.sites.add(site)
    seed_assignments(element, regular_project, empty_project)
    flag = '--tasks' if model is Task else '--views'

    call_command('sync_projects', flag, stdout=StringIO())

    assert assigned_projects(element) == {privileged_project}


def seed_assignments(element, *projects):
    if isinstance(element, Task):
        Issue.objects.filter(task=element).update(available=False)
        for project in projects:
            Issue.objects.update_or_create(project=project, task=element, defaults={'available': True})
    else:
        element.projects.set(projects)
