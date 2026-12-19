import pytest

from django.urls import reverse

urlname = 'v1-projects:project-hierarchy'

projects = [2, 3, 4, 5]

hierarchy_full = (2, [(3, [(5, [])]), (4, [])])

hierarchy_family = {
    2: hierarchy_full,
    3: (2, [(3, [(5, [])])]),
    4: (2, [(4, [])]),
    5: (2, [(3, [(5, [])])]),
}


def get_tree(node):
    # reduce a hierarchy node to (id, [children]), children are ordered by title
    return (node['id'], [get_tree(child) for child in node['children']])


def get_nodes(node):
    # flatten the hierarchy, i.e. yield all nodes depth-first (parents before their children)
    yield node
    for child in node['children']:
        yield from get_nodes(child)


@pytest.mark.parametrize('project_id', projects)
def test_hierarchy_full(db, client, settings, project_id):
    settings.PROJECT_HIERARCHY_FULL = True

    client.login(username='owner', password='owner')
    response = client.get(reverse(urlname, args=[project_id]))

    assert response.status_code == 200
    assert get_tree(response.json()) == hierarchy_full
    assert [node['id'] for node in get_nodes(response.json()) if node['current']] == [project_id]


@pytest.mark.parametrize('project_id', projects)
def test_hierarchy_family(db, client, settings, project_id):
    settings.PROJECT_HIERARCHY_FULL = False

    client.login(username='owner', password='owner')
    response = client.get(reverse(urlname, args=[project_id]))

    assert response.status_code == 200
    assert get_tree(response.json()) == hierarchy_family[project_id]
    assert [node['id'] for node in get_nodes(response.json()) if node['current']] == [project_id]


@pytest.mark.parametrize('hierarchy_full', [True, False])
def test_hierarchy_permissions(db, client, settings, hierarchy_full):
    settings.PROJECT_HIERARCHY_FULL = hierarchy_full

    # manager is a member of Child1 (3) only, the membership is inherited by Child11 (5)
    client.login(username='manager', password='manager')
    response = client.get(reverse(urlname, args=[5]))

    assert response.status_code == 200
    permissions = {
        node['id']: node['permissions']['can_view_project']
        for node in get_nodes(response.json())
    }
    if hierarchy_full:
        assert permissions == {2: False, 3: True, 4: False, 5: True}
    else:
        assert permissions == {2: False, 3: True, 5: True}
