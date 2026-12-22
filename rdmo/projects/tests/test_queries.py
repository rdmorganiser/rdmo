import pytest

from django.urls import reverse

from rdmo.conditions.constants import RelationTypes
from rdmo.conditions.models import Condition
from rdmo.options.models import OptionSet
from rdmo.questions.models import Question, QuestionSet

from ..models import Value

urlnames = {
    'answers': 'v1-projects:project-answers',
    'catalogs': 'v1-projects:catalog-list',
    'hierarchy': 'v1-projects:project-hierarchy',
    'integration_detail': 'v1-projects:integration-detail',
    'integrations': 'v1-projects:integration-list',
    'invite_detail': 'v1-projects:invite-detail',
    'invite_user': 'v1-projects:invite-user',
    'invites': 'v1-projects:invite-list',
    'issue_detail': 'v1-projects:issue-detail',
    'issues': 'v1-projects:issue-list',
    'membership_detail': 'v1-projects:membership-detail',
    'memberships': 'v1-projects:membership-list',
    'navigation': 'v1-projects:project-navigation',
    'page_detail': 'v1-projects:project-page-detail',
    'progress': 'v1-projects:project-progress',
    'project_answers': 'project_answers',
    'project_answers_export': 'project_answers_export',
    'project_answers_snapshot': 'v1-projects:project-answers-snapshot',
    'project_answers_tree': 'v1-projects:project-answers-tree',
    'project_create_imports': 'v1-projects:project-create-imports',
    'project_detail': 'v1-projects:project-detail',
    'project_exports': 'v1-projects:project-exports',
    'project_fields': 'v1-projects:project-fields',
    'project_files': 'v1-projects:project-files',
    'project_index': 'v1-projects:project-index',
    'project_integration_detail': 'v1-projects:project-integration-detail',
    'project_integrations': 'v1-projects:project-integration-list',
    'project_invite_detail': 'v1-projects:project-invite-detail',
    'project_invites': 'v1-projects:project-invite-list',
    'project_issue_detail': 'v1-projects:project-issue-detail',
    'project_issues': 'v1-projects:project-issue-list',
    'project_membership_detail': 'v1-projects:project-membership-detail',
    'project_membership_hierarchy': 'v1-projects:project-membership-hierarchy',
    'project_memberships': 'v1-projects:project-membership-list',
    'project_overview': 'v1-projects:project-overview',
    'project_page_continue': 'v1-projects:project-page-get-continue',
    'project_providers': 'v1-projects:project-providers',
    'project_questions': 'v1-projects:project-questions',
    'project_snapshot_detail': 'v1-projects:project-snapshot-detail',
    'project_snapshots': 'v1-projects:project-snapshot-list',
    'project_update_imports': 'v1-projects:project-update-imports',
    'project_user': 'v1-projects:project-user',
    'project_value_detail': 'v1-projects:project-value-detail',
    'project_values': 'v1-projects:project-value-list',
    'project_view': 'v1-projects:project-view',
    'project_views': 'v1-projects:project-views',
    'projects': 'v1-projects:project-list',
    'resolve': 'v1-projects:project-resolve',
    'roles': 'v1-projects:role-list',
    'snapshot_detail': 'v1-projects:snapshot-detail',
    'snapshots': 'v1-projects:snapshot-list',
    'value_detail': 'v1-projects:value-detail',
    'value_search': 'v1-projects:value-search',
    'values': 'v1-projects:value-list',
}

max_queries = [
    # action, max_queries, url_kwargs
    ('answers', 36, {'pk': 1}),
    ('catalogs', 7, {}),
    ('hierarchy', 13, {'pk': 2}),
    ('hierarchy', 13, {'pk': 3}),
    ('integration_detail', 14, {'pk': 1}),
    ('integrations', 11, {}),
    ('invite_detail', 9, {'pk': 1}),
    ('invite_user', 3, {}),
    ('invites', 7, {}),
    ('issue_detail', 33, {'pk': 1}),
    ('issues', 28, {}),
    ('membership_detail', 13, {'pk': 1}),
    ('memberships', 9, {}),
    ('navigation', 36, {'pk': 1, 'section_id': 1}),
    ('navigation', 36, {'pk': 1}),
    ('page_detail', 38, {'parent_lookup_project': 1, 'pk': 1}),
    ('page_detail', 41, {'parent_lookup_project': 1, 'pk': 42}),
    ('page_detail', 50, {'parent_lookup_project': 1, 'pk': 87}),
    ('progress', 37, {'pk': 1}),
    ('project_answers_snapshot', 26, {'pk': 1, 'snapshot_id': 1}),
    ('project_answers_tree', 24, {'pk': 1}),
    ('project_create_imports', 7, {}),
    ('project_detail', 11, {'pk': 1}),
    ('project_exports', 12, {'pk': 1}),
    ('project_fields', 2, {}),
    ('project_files', 10, {'pk': 1}),
    ('project_index', 8, {}),
    ('project_integration_detail', 11, {'parent_lookup_project': 1, 'pk': 1}),
    ('project_integrations', 11, {'parent_lookup_project': 1}),
    ('project_invite_detail', 11, {'parent_lookup_project': 1, 'pk': 1}),
    ('project_invites', 11, {'parent_lookup_project': 1}),
    ('project_issue_detail', 30, {'parent_lookup_project': 1, 'pk': 1}),
    ('project_issues', 28, {'parent_lookup_project': 1}),
    ('project_membership_detail', 10, {'parent_lookup_project': 1, 'pk': 1}),
    ('project_membership_hierarchy', 9, {'parent_lookup_project': 1}),
    ('project_memberships', 10, {'parent_lookup_project': 1}),
    ('project_overview', 11, {'pk': 1}),
    ('project_page_continue', 44, {'parent_lookup_project': 1}),
    ('project_providers', 2, {}),
    ('project_questions', 23, {'pk': 1}),
    ('project_snapshot_detail', 10, {'parent_lookup_project': 1, 'pk': 1}),
    ('project_snapshots', 10, {'parent_lookup_project': 1}),
    ('project_update_imports', 12, {'pk': 1}),
    ('project_user', 15, {}),
    ('project_value_detail', 10, {'parent_lookup_project': 1, 'pk': 1}),
    ('project_values', 10, {'parent_lookup_project': 1}),
    ('project_view', 28, {'pk': 1, 'view_id': 1}),
    ('project_views', 11, {'pk': 1}),
    ('projects', 15, {}),
    ('roles', 2, {}),
    ('snapshot_detail', 13, {'pk': 1}),
    ('snapshots', 9, {}),
    ('value_detail', 13, {'pk': 1}),
    ('value_search', 9, {}),
    ('values', 9, {}),
]

use_post = {'progress'}


@pytest.mark.performance
@pytest.mark.parametrize('action,max_queries,url_kwargs', max_queries)
def test_queries(db, client, django_assert_max_num_queries, action, max_queries, url_kwargs):
    client.login(username='owner', password='owner')
    url = reverse(urlnames[action], kwargs=url_kwargs)

    request_func = client.post if action in use_post else client.get

    with django_assert_max_num_queries(max_queries):
        response = request_func(url)

    assert response.status_code == 200


@pytest.mark.performance
@pytest.mark.parametrize(
    'params,result,max_queries',
    [
        ({}, False, 15),
        ({'page': -1}, False, 16),
        ({'page': 1}, True, 17),
    ],
)
def test_resolve_get_without_values_queries(db, client, django_assert_max_num_queries, params, result, max_queries):
    client.login(username='owner', password='owner')

    with django_assert_max_num_queries(max_queries) as queries:
        response = client.get(reverse(urlnames['resolve'], kwargs={'pk': 1}), params)

    assert response.status_code == 200
    assert response.json() == {'result': result}
    assert not any(Value._meta.db_table in query['sql'] for query in queries)


@pytest.mark.performance
def test_resolve_queries(db, client, django_assert_max_num_queries):
    client.login(username='owner', password='owner')
    url = reverse(urlnames['resolve'], kwargs={'pk': 1})
    questionset = QuestionSet.objects.get(
        uri='http://example.com/terms/questions/catalog/conditions/set_set/set',
    )
    question = Question.objects.get(uri='http://example.com/terms/questions/catalog/conditions/set/text')
    optionset = OptionSet.objects.get(uri='http://example.com/terms/options/condition')
    params = [
        {
            'set_prefix': '',
            'set_index': 0,
            'element_type': 'questionsets',
            'element_id': questionset.id,
        },
        {
            'set_prefix': '',
            'set_index': 0,
            'element_type': 'questions',
            'element_id': question.id,
        },
        {
            'set_prefix': '',
            'set_index': 0,
            'element_type': 'optionsets',
            'element_id': optionset.id,
        },
    ]

    with django_assert_max_num_queries(19):
        response = client.post(url, params, content_type='application/json')

    assert response.status_code == 200
    results = response.json()
    assert len(results) == 3
    assert [result['result'] for result in results] == [False, False, False]


@pytest.mark.performance
def test_resolve_empty_queries(db, client, django_assert_max_num_queries):
    client.login(username='owner', password='owner')
    url = reverse(urlnames['resolve'], kwargs={'pk': 1})

    with django_assert_max_num_queries(14) as queries:
        response = client.post(url, [], content_type='application/json')

    assert response.status_code == 200
    assert response.json() == []
    assert not any(Value._meta.db_table in query['sql'] for query in queries)


@pytest.mark.performance
def test_resolve_visible_project_queries(db, client, django_assert_max_num_queries):
    client.login(username='user', password='user')

    with django_assert_max_num_queries(14) as queries:
        response = client.post(
            reverse(urlnames['resolve'], kwargs={'pk': 12}),
            [],
            content_type='application/json',
        )

    assert response.status_code == 200
    assert response.json() == []
    assert not any(Value._meta.db_table in query['sql'] for query in queries)


@pytest.mark.performance
def test_resolve_without_sources_queries(db, client, django_assert_max_num_queries):
    client.login(username='owner', password='owner')
    condition = Condition.objects.create(
        uri_prefix='http://example.com/terms',
        uri_path='resolve-without-source',
        source=None,
        relation=RelationTypes.RELATION_EMPTY,
    )
    params = [
        {
            'set_prefix': '',
            'set_index': 0,
            'element_type': 'conditions',
            'element_id': condition.id,
        }
    ]

    with django_assert_max_num_queries(15) as queries:
        response = client.post(
            reverse(urlnames['resolve'], kwargs={'pk': 1}),
            params,
            content_type='application/json',
        )

    assert response.status_code == 200
    assert response.json() == [{**params[0], 'result': False}]
    assert not any(Value._meta.db_table in query['sql'] for query in queries)


@pytest.mark.performance
@pytest.mark.parametrize('element_type', ['pages', 'questionsets', 'questions', 'optionsets', 'conditions'])
def test_resolve_missing_element_queries(db, client, django_assert_max_num_queries, element_type):
    client.login(username='owner', password='owner')
    params = [
        {
            'set_prefix': '',
            'set_index': 0,
            'element_type': element_type,
            'element_id': -1,
        }
    ]

    with django_assert_max_num_queries(15) as queries:
        response = client.post(
            reverse(urlnames['resolve'], kwargs={'pk': 1}),
            params,
            content_type='application/json',
        )

    assert response.status_code == 200
    assert response.json()[0]['result'] is False
    assert not any(Value._meta.db_table in query['sql'] for query in queries)
