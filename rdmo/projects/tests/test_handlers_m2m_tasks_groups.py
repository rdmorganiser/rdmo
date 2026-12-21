import pytest

from rdmo.projects.models import Membership, Project
from rdmo.projects.tests.helpers.sync.arrange_project_tasks import arrange_projects_groups_and_tasks
from rdmo.projects.tests.helpers.sync.arrange_project_views import arrange_projects_groups_and_views
from rdmo.projects.tests.helpers.sync.assert_project_views_or_tasks import (
    assert_all_projects_are_synced_with_instance_m2m_field,
)


@pytest.mark.django_db
def test_project_tasks_sync_when_updating_task_groups(settings):
    settings.PROJECT_TASKS_SYNC = True

    P, T, G = arrange_projects_groups_and_tasks()
    # === Initial state ===
    # P1 (with C1) has V1, etc...
    assert set(P[1].tasks.all()) == {T[1]}
    assert set(P[2].tasks.all()) == {T[2]}
    assert set(P[3].tasks.all()) == {T[3]}

    # === Update: V1 has no catalogs → it should appear in all projects ===
    T[1].groups.clear()
    assert set(P[1].tasks.all()) == {T[1]}  # should remain unchanged
    assert set(P[2].tasks.all()) == {T[2], T[1]}
    assert set(P[3].tasks.all()) == {T[3], T[1]}
    # additionally, all of the projects should have T1
    assert Project.objects.filter(tasks=T[1]).count() == Project.objects.all().count()
    assert_all_projects_are_synced_with_instance_m2m_field(T[1], 'groups')

    # === Update: (from empty) add C1 to V1 → it should appear in P1 only again ===
    T[1].groups.add(G[1])  # V1 → [C1]

    assert set(P[1].tasks.all()) == {T[1]}
    assert set(P[2].tasks.all()) == {T[2]}
    assert set(P[3].tasks.all()) == {T[3]}
    # TODO check or fix test
    assert_all_projects_are_synced_with_instance_m2m_field(T[1], 'groups')

    # === Update: set [C1, C2] to V1 → it should appear in P1, P2 ===
    T[1].groups.set([G[1], G[2]])  # V1 → [C1, C2]

    assert set(P[1].tasks.all()) == {T[1]}  # should remain unchanged
    assert set(P[2].tasks.all()) == {T[2], T[1]}
    assert set(P[3].tasks.all()) == {T[3]}

    # === Update: set V1 to [C2] → should be removed from P1 ===
    T[1].groups.set([G[2]])
    assert set(P[1].tasks.all()) == set()  # removed
    assert set(P[2].tasks.all()) == {T[2], T[1]}  # stays
    assert set(P[3].tasks.all()) == {T[3]}
    assert_all_projects_are_synced_with_instance_m2m_field(T[1], 'groups')

    # === Update: remove C2 and add C3 to V1 → it should appear in P1 and P3 ===
    T[1].groups.remove(G[2])  # V1 → []
    T[1].groups.add(G[3])  # V1 → [C3]

    assert set(P[1].tasks.all()) == set()
    assert set(P[2].tasks.all()) == {T[2]}
    assert set(P[3].tasks.all()) == {T[3], T[1]}  # got V1
    assert_all_projects_are_synced_with_instance_m2m_field(T[3], 'groups')


@pytest.mark.django_db
@pytest.mark.parametrize(
    'arrange,field',
    [
        (arrange_projects_groups_and_tasks, 'tasks'),
        (arrange_projects_groups_and_views, 'views'),
    ],
)
def test_project_sync_with_any_owner_group_overlap(settings, arrange, field):
    setattr(settings, f'PROJECT_{field.upper()}_SYNC', True)
    settings.MULTISITE = False
    projects, instances, groups = arrange()
    owner = Membership.objects.get(project=projects[1], role='owner').user
    owner.groups.add(groups[2])

    instances[1].groups.clear()
    instances[1].groups.add(groups[1])

    assert set(instances[1].projects.all()) == {projects[1]}
    assert_all_projects_are_synced_with_instance_m2m_field(instances[1], 'groups')
