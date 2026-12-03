import io
from collections import Counter

import pytest

from django.contrib.auth.models import User
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.core.management.base import CommandError

from defusedxml import ElementTree

from rdmo.projects.models import Membership, Project
from rdmo.questions.models import Catalog

roles = ['owner', 'manager', 'author', 'guest']

# (min_role, roles printed by the command), the command prunes all projects without
# a member with min_role or a higher role
prune_assignments = [
    ('guest', ['owner', 'guest', 'author', 'manager']),
    ('author', ['owner', 'author', 'manager']),
    ('manager', ['owner', 'manager']),
    ('owner', ['owner'])
]

catalog_id = 1
site_id = 1
other_id = 11


@pytest.fixture
def prune_projects(db):
    catalog = Catalog.objects.get(pk=catalog_id)
    site = Site.objects.get(pk=site_id)

    projects = {
        'other': Project.objects.get(pk=other_id),  # existing project without members
    }

    for role in [None, *roles]:
        project = Project.objects.create(title=f'Prune Test - {role or "no members"}', catalog=catalog, site=site)
        if role is not None:
            Membership.objects.create(project=project, user=User.objects.get(username=role), role=role)
        projects[role] = project

    return projects


def get_prune_output(projects, remove=False):
    project_output = ""
    for proj in projects:
        project_output += f'{proj.title} (id={proj.id})\n'
        if remove:
            project_output += "...removing...OK\n"
    return project_output


def test_prune_projects_error(db, settings):
    stdout, stderr = io.StringIO(), io.StringIO()

    with pytest.raises(CommandError) as e:
        call_command('prune_projects', '--min_role', 'unknown', stdout=stdout, stderr=stderr)

    assert str(e.value) == 'Role "unknown" does not exist'


@pytest.mark.parametrize('min_role,role_list', prune_assignments)
def test_prune_projects_output(db, settings, prune_projects, min_role, role_list):
    stdout, stderr = io.StringIO(), io.StringIO()

    existing_project_ids = set(Project.objects.values_list('id', flat=True))
    prune_project_ids = {project.id for role, project in prune_projects.items() if role not in role_list}

    instances = list(Project.objects.filter(id__in=prune_project_ids))
    call_command('prune_projects', '--min_role', min_role, stdout=stdout, stderr=stderr)

    assert stdout.getvalue() == \
        f"Found projects without {role_list}:\n{get_prune_output(instances)}"
    assert not stderr.getvalue()

    assert set(Project.objects.values_list('id', flat=True)) == existing_project_ids


def test_prune_projects_default_role(db, settings, prune_projects):
    stdout, stderr = io.StringIO(), io.StringIO()

    existing_project_ids = set(Project.objects.values_list('id', flat=True))
    prune_project_ids = {project.id for role, project in prune_projects.items() if role != 'owner'}

    instances = list(Project.objects.filter(id__in=prune_project_ids))
    call_command('prune_projects', stdout=stdout, stderr=stderr)

    assert stdout.getvalue() == \
        f"Found projects without ['owner']:\n{get_prune_output(instances)}"
    assert not stderr.getvalue()

    assert set(Project.objects.values_list('id', flat=True)) == existing_project_ids


def test_prune_projects_remove(db, settings, prune_projects):
    stdout, stderr = io.StringIO(), io.StringIO()

    existing_project_ids = set(Project.objects.values_list('id', flat=True))
    prune_project_ids = {project.id for role, project in prune_projects.items() if role != 'owner'}

    instances = list(Project.objects.filter(id__in=prune_project_ids))

    call_command('prune_projects', '--remove', stdout=stdout, stderr=stderr)

    std_output = stdout.getvalue()
    prune_output = f"Found projects without ['owner']:\n{get_prune_output(instances, True)}"

    assert std_output == prune_output
    assert not stderr.getvalue()
    assert not Project.objects.filter(id__in=prune_project_ids).exists()
    assert set(Project.objects.values_list('id', flat=True)) == existing_project_ids - prune_project_ids

    stdout, stderr = io.StringIO(), io.StringIO()
    call_command('prune_projects', '--remove', stdout=stdout, stderr=stderr)

    assert stdout.getvalue() == "No projects without ['owner']\n"
    assert not stderr.getvalue()


def test_export_projects_without_catalog_preserves_values(db, files, tmp_path):
    project = Project.objects.get(pk=1)

    live_values = Counter(
        text or '' for text in project.values.filter(snapshot=None).values_list('text', flat=True)
    )
    snapshot_value_rows = project.values.filter(snapshot__isnull=False).values_list('snapshot__title', 'text')
    snapshot_values = Counter((title, text or '') for title, text in snapshot_value_rows)
    assert live_values
    assert snapshot_values
    snapshot_count = project.snapshots.count()

    project.catalog.delete()
    call_command('export_projects', path=str(tmp_path), stdout=io.StringIO())

    (exported,) = (tmp_path / str(project.pk)).glob('*.xml')
    root = ElementTree.fromstring(exported.read_bytes())
    assert root.find('catalog').attrib == {}
    assert Counter(value.findtext('text') for value in root.findall('./values/value')) == live_values
    snapshots = root.findall('./snapshots/snapshot')
    assert len(snapshots) == snapshot_count
    assert Counter(
        (snapshot.findtext('title'), value.findtext('text'))
        for snapshot in snapshots for value in snapshot.findall('./values/value')
    ) == snapshot_values
