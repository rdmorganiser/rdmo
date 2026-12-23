import pytest

from django.core import mail
from django.db import connection
from django.http import HttpResponse, HttpResponseRedirect
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from rdmo.conditions.models import Condition
from rdmo.core.constants import VALUE_TYPE_DATETIME, VALUE_TYPE_FILE
from rdmo.questions.models import (
    Catalog,
    CatalogSection,
    Page,
    PageQuestion,
    PageQuestionSet,
    Question,
    QuestionSet,
    Section,
    SectionPage,
)
from rdmo.tasks.constants import TaskTypes
from rdmo.tasks.models import Task

from ..models import Issue, IssueResource, Project, Value

users = (
    ('owner', 'owner'),
    ('manager', 'manager'),
    ('author', 'author'),
    ('guest', 'guest'),
    ('api', 'api'),
    ('user', 'user'),
    ('site', 'site'),
    ('anonymous', None),
)

view_issue_permission_map = {
    'owner': [1, 2, 3, 4, 5, 12],
    'manager': [1, 3, 5, 12],
    'author': [1, 3, 5, 12],
    'guest': [1, 3, 5, 12],
    'user': [12],
    'api': [1, 2, 3, 4, 5, 12],
    'site': [1, 2, 3, 4, 5, 12],
}

delete_issue_permission_map = {
    'owner': [1, 2, 3, 4, 5, 12],
    'manager': [1, 3, 5],
    'api': [1, 2, 3, 4, 5, 12],
    'site': [1, 2, 3, 4, 5, 12],
}

change_issue_permission_map = {
    'owner': [1, 2, 3, 4, 5, 12],
    'manager': [1, 3, 5],
    'author': [1, 3, 5],
    'api': [1, 2, 3, 4, 5, 12],
    'site': [1, 2, 3, 4, 5, 12],
}

urlnames = {
    'list': 'v1-projects:project-issue-list',
    'detail': 'v1-projects:project-issue-detail',
    'send-content': 'v1-projects:project-issue-send-content',
    'send-email': 'v1-projects:project-issue-send-email',
    'send-integration': 'v1-projects:project-issue-send-integration',
}

projects = [1, 2, 3, 4, 5, 12]
issues = [1, 2, 3, 4, 9]
issues_visible = [8, 9, 21, 33, 55, 67, 79]

issue_status = ('open', 'in_progress', 'closed')


@pytest.fixture
def issue_with_dates_and_questions(db):
    issue = Issue.objects.select_related('project', 'task').get(pk=1)
    issue.project.issues.exclude(pk=issue.pk).update(status=Issue.ISSUE_STATUS_CLOSED)

    task = issue.task
    task.days_before = 2
    task.days_after = 3
    task.title_lang1 = '**Issue**'
    task.save(update_fields=('days_before', 'days_after', 'title_lang1'))
    task.conditions.set([Condition.objects.get(uri_path='options_equal_one')])

    for attribute_id, texts in (
        (task.start_attribute_id, ('2026-01-10', 'invalid', '2026-01-30')),
        (task.end_attribute_id, ('2026-01-12', '2026-01-22', '2026-02-01')),
    ):
        for index, value in enumerate(texts):
            issue.project.values.update_or_create(
                snapshot=None,
                attribute_id=attribute_id,
                set_prefix='',
                set_index=0,
                collection_index=index,
                defaults={'text': value, 'value_type': VALUE_TYPE_DATETIME},
            )

    return issue


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_list(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    response = client.get(url)

    if project_id in view_issue_permission_map.get(username, []):
        assert response.status_code == 200

        response_items = response.json()
        if username == 'user':
            assert sorted([item['id'] for item in response_items]) == issues_visible
        else:
            values_list = Issue.objects.filter(project_id=project_id).order_by('id').values_list('id', flat=True)
            assert sorted([item['id'] for item in response_items]) == list(values_list)

        assert all(isinstance(item['active'], bool) for item in response_items)
        assert all(isinstance(item['resolve'], bool) for item in response_items)
        assert all(isinstance(item['dates'], list) for item in response_items)
    else:
        assert response.status_code == 404


def test_list_dates_and_detail_agree(client, issue_with_dates_and_questions):
    issue = issue_with_dates_and_questions
    task = issue.task
    Value.objects.create(
        project_id=2,
        attribute=task.start_attribute,
        text='2026-03-01',
        value_type=VALUE_TYPE_DATETIME,
        collection_index=3,
    )

    assert client.login(username='owner', password='owner')
    list_url = reverse(urlnames['list'], args=[issue.project_id])
    detail_url = reverse(urlnames['detail'], args=[issue.project_id, issue.id])
    response = client.get(list_url, {'task': task.id})
    assert response.status_code == 200
    (item,) = response.json()
    assert item['resolve'] is True
    assert item['dates'] == [
        {'start_date': '2026-01-08', 'end_date': '2026-01-15'},
        {'end_date': '2026-01-23'},
        {'start_date': '2026-01-28', 'end_date': '2026-02-04'},
    ]
    assert item['task']['conditions'][0]['target_option_text'] == 'One'
    assert '<strong>Issue</strong>' in item['task']['title']
    assert client.get(detail_url).json() == item

    expected = {**item, 'status': 'closed'}
    response = client.patch(detail_url, {'status': 'closed'}, content_type='application/json')
    assert response.status_code == 200
    assert response.json() == expected
    assert client.get(detail_url).json() == expected
    assert client.get(list_url, {'task': task.id}).json() == [expected]

    issue.refresh_from_db()
    assert issue.status == Issue.ISSUE_STATUS_CLOSED


def test_list_preserves_question_and_page_occurrences(db, client):
    issue = Issue.objects.select_related('project', 'task').get(pk=44)
    project = issue.project
    project.catalog_id = 2  # The empty catalog from the shared fixtures.
    project.save(update_fields=('catalog',))

    section = Section.objects.get(pk=5)
    CatalogSection.objects.filter(catalog_id=1, section=section).update(catalog_id=project.catalog_id)
    first_page = Page.objects.get(pk=71)
    second_page = Page.objects.get(pk=72)
    section.section_pages.exclude(page__in=(first_page, second_page)).delete()
    SectionPage.objects.create(section=section, page=first_page, order=12)

    direct_question = Question.objects.get(pk=71)
    PageQuestion.objects.create(page=first_page, question=direct_question, order=1)
    PageQuestion.objects.create(page=second_page, question=direct_question, order=-1)
    null_attribute_question = Question.objects.get(pk=72)
    null_attribute_question.attribute = None
    null_attribute_question.save(update_fields=('attribute',))

    questionset = QuestionSet.objects.get(pk=90)
    nested_question = Question.objects.get(pk=95)
    PageQuestionSet.objects.create(page=first_page, questionset=questionset, order=-1)

    nested_condition = Condition.objects.get(uri_path='text_not_empty')
    nested_condition.source_id = nested_question.attribute_id
    nested_condition.save(update_fields=('source',))
    null_source_condition = Condition.objects.get(uri_path='text_empty')
    null_source_condition.source = None
    null_source_condition.save(update_fields=('source',))

    task = issue.task
    task.conditions.set(
        [Condition.objects.get(uri_path='options_not_equal_one'), nested_condition, null_source_condition]
    )

    assert client.login(username='owner', password='owner')
    response = client.get(reverse(urlnames['list'], args=[issue.project_id]), {'task': task.id})
    assert response.status_code == 200
    (item,) = response.json()
    assert item['resolve'] is True
    direct = (direct_question.id, [first_page.id, second_page.id, first_page.id])
    nested = (nested_question.id, [])
    assert [(question['id'], [page['id'] for page in question['pages']]) for question in item['questions']] == [
        nested,
        direct,
        direct,
        direct,
        nested,
        direct,
        direct,
    ]
    assert client.get(reverse(urlnames['detail'], args=[issue.project_id, issue.id])).json() == item


def test_list_resolves_conditions_without_live_values(client, issue_with_dates_and_questions):
    issue = issue_with_dates_and_questions
    equal_condition = Condition.objects.get(uri_path='text_equal_test')
    empty_condition = Condition.objects.get(uri_path='text_empty')
    null_source_condition = Condition.objects.get(uri_path='options_empty')
    null_source_condition.source = None
    null_source_condition.save(update_fields=('source',))
    # Keep the fixture's matching snapshot answer and move its matching live answer to another project.
    issue.project.values.filter(snapshot=None, attribute_id=equal_condition.source_id).update(project_id=2)

    expected = {issue.id: True}
    other_issues = issue.project.issues.exclude(pk=issue.pk).select_related('task').order_by('pk')[:4]
    cases = (([], False), ([null_source_condition], False), ([empty_condition], True), ([equal_condition], False))
    for other_issue, (conditions, resolve) in zip(other_issues, cases, strict=True):
        other_issue.task.task_type = TaskTypes.TASK
        other_issue.task.save(update_fields=('task_type',))
        other_issue.task.conditions.set(conditions)
        other_issue.status = Issue.ISSUE_STATUS_OPEN
        other_issue.save(update_fields=('status',))
        expected[other_issue.id] = resolve

    assert client.login(username='owner', password='owner')
    response = client.get(reverse(urlnames['list'], args=[issue.project_id]), {'status': Issue.ISSUE_STATUS_OPEN})
    assert response.status_code == 200
    items = {item['id']: item for item in response.json()}
    assert {issue_id: item['resolve'] for issue_id, item in items.items()} == expected
    assert items[other_issues[1].id]['questions'] == []


@pytest.mark.performance
def test_list_prepares_only_filtered_issues(
    client,
    issue_with_dates_and_questions,
    mocker,
    django_assert_max_num_queries,
):
    issue = issue_with_dates_and_questions
    condition_resolve = mocker.spy(Condition, 'resolve')
    catalog_prefetch = mocker.spy(Catalog, 'prefetch_elements')

    assert client.login(username='owner', password='owner')
    url = reverse(urlnames['list'], args=[issue.project_id])
    with CaptureQueriesContext(connection) as populated_queries:
        response = client.get(url, {'status': Issue.ISSUE_STATUS_OPEN})
    assert response.status_code == 200
    assert [item['id'] for item in response.json()] == [issue.id]
    condition_resolve.assert_called_once()
    assert condition_resolve.call_args.args[0].source_id == issue.task.conditions.get().source_id
    catalog_prefetch.assert_called_once()
    catalog_prefetch.reset_mock()

    with django_assert_max_num_queries(len(populated_queries)) as queries:
        response = client.get(url, {'status': Issue.ISSUE_STATUS_IN_PROGRESS})

    assert response.status_code == 200
    assert response.json() == []
    assert not any(Value._meta.db_table in query['sql'] for query in queries)
    catalog_prefetch.assert_not_called()


@pytest.mark.performance
def test_list_queries(client, issue_with_dates_and_questions, django_assert_num_queries):
    issue = issue_with_dates_and_questions
    condition = issue.task.conditions.get()
    integration_id = issue.resources.get().integration_id
    # An option-backed date value also exercises the option join during conversion.
    Value.objects.create(
        project=issue.project, attribute=issue.task.start_attribute, option=condition.target_option, collection_index=3
    )
    assert client.login(username='owner', password='owner')
    url = reverse(urlnames['list'], args=[issue.project_id])
    filters = {'status': Issue.ISSUE_STATUS_OPEN}

    with CaptureQueriesContext(connection) as single_queries:
        response = client.get(url, filters)

    assert response.status_code == 200
    (first_item,) = response.json()
    assert first_item['resolve'] is True
    assert first_item['dates']
    assert first_item['questions']
    assert first_item['resources']

    other_issues = issue.project.issues.exclude(pk=issue.pk).select_related('task').order_by('pk')[:5]
    for other_issue in other_issues:
        task = other_issue.task
        task.task_type = TaskTypes.TASK
        task.start_attribute_id = issue.task.start_attribute_id
        task.end_attribute_id = issue.task.end_attribute_id
        task.save(update_fields=('task_type', 'start_attribute', 'end_attribute'))
        task.conditions.set([condition])
        other_issue.status = Issue.ISSUE_STATUS_OPEN
        other_issue.save(update_fields=('status',))
        IssueResource.objects.create(
            issue=other_issue, integration_id=integration_id, url=f'https://example.com/issues/{other_issue.pk}'
        )

    with django_assert_num_queries(len(single_queries)) as multiple_queries:
        response = client.get(url, filters)

    assert response.status_code == 200
    items = {item['id']: item for item in response.json()}
    assert len(items) == 6
    assert items[issue.id] == first_item
    assert all(item['resolve'] and item['dates'] and item['questions'] and item['resources'] for item in items.values())
    for table in (Value._meta.db_table, IssueResource._meta.db_table, Task.conditions.through._meta.db_table):
        assert sum(table in query['sql'] for query in multiple_queries) == 1


@pytest.mark.parametrize('username,password', [('owner', 'owner'), ('guest', 'guest')])
def test_list_without_catalog(db, client, username, password):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username=username, password=password)
    url = reverse(urlnames['list'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 200
    assert project.issues.exists()
    assert response.json()
    assert all(issue['questions'] == [] for issue in response.json())


@pytest.mark.parametrize('username,password', [('user', 'user'), ('anonymous', None)])
def test_list_without_catalog_forbidden(db, client, username, password):
    project = Project.objects.get(pk=1)
    project.catalog.delete()
    project.refresh_from_db()

    client.login(username=username, password=password)
    url = reverse(urlnames['list'], args=[project.pk])
    response = client.get(url)

    assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('issue_id', issues)
def test_detail(db, client, username, password, issue_id):
    client.login(username=username, password=password)
    issue = Issue.objects.get(id=issue_id)

    url = reverse(urlnames['detail'], args=[issue.project_id, issue_id])
    response = client.get(url)

    if issue.project_id in view_issue_permission_map.get(username, []):
        assert response.status_code == 200
        response_data = response.json()
        assert isinstance(response_data, dict)
        assert response_data['id'] == issue_id
        assert isinstance(response_data['active'], bool)
        assert isinstance(response_data['resolve'], bool)
        assert isinstance(response_data['dates'], list)
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('project_id', projects)
def test_create(db, client, username, password, project_id):
    client.login(username=username, password=password)

    url = reverse(urlnames['list'], args=[project_id])
    response = client.post(url)

    if project_id in view_issue_permission_map.get(username, []):
        assert response.status_code == 200

        project = Project.objects.get(id=project_id)
        task_ids = set(project.tasks.values_list('id', flat=True))

        # every task of the project has exactly one issue, which is active
        issues = list(project.issues.filter(task_id__in=task_ids))
        assert sorted(issue.task_id for issue in issues) == sorted(task_ids)
        assert all(issue.active for issue in issues)

        response_items = response.json()
        assert sorted(item['id'] for item in response_items) == sorted(project.issues.values_list('id', flat=True))
        assert all(isinstance(item['resolve'], bool) for item in response_items)
        assert all(isinstance(item['dates'], list) for item in response_items)
    else:
        assert response.status_code == 404


def test_create_missing_issues(db, client):
    project = Project.objects.get(id=1)
    task_ids = set(project.tasks.values_list('id', flat=True))
    project.issues.all().delete()

    client.login(username='owner', password='owner')
    url = reverse(urlnames['list'], args=[project.id])
    response = client.post(url)

    assert response.status_code == 200
    assert {item['task']['id'] for item in response.json()} == task_ids
    assert set(project.issues.values_list('task_id', flat=True)) == task_ids
    assert all(issue.status == Issue.ISSUE_STATUS_OPEN and issue.active for issue in project.issues.all())

    # a second request does not create any new issues
    issue_ids = set(project.issues.values_list('id', flat=True))
    response = client.post(url)

    assert response.status_code == 200
    assert set(project.issues.values_list('id', flat=True)) == issue_ids


def test_create_keeps_issues_of_unused_tasks(db, client):
    # a guidance task without catalogs, which always resolves
    issue = Issue.objects.get(id=10)
    assert issue.task.task_type == TaskTypes.GUIDANCE
    issue.status = Issue.ISSUE_STATUS_CLOSED
    issue.save()

    client.login(username='owner', password='owner')
    url = reverse(urlnames['list'], args=[issue.project_id])

    # the task is not used for the project anymore, but the issue is kept
    issue.task.catalogs.set([Catalog.objects.get(id=2)])

    response = client.post(url)
    assert response.status_code == 200
    assert next(item for item in response.json() if item['id'] == issue.id)['resolve'] is False

    # fetch the issue again, since Issue.active is a cached_property
    issue = Issue.objects.get(id=issue.id)
    assert issue.active is False
    assert issue.resolve is False
    assert issue.status == Issue.ISSUE_STATUS_CLOSED

    # the task is used for the project again
    issue.task.catalogs.clear()

    response = client.post(url)
    assert response.status_code == 200
    assert next(item for item in response.json() if item['id'] == issue.id)['resolve'] is True

    issue = Issue.objects.get(id=issue.id)
    assert issue.active is True
    assert issue.status == Issue.ISSUE_STATUS_CLOSED
    assert Issue.objects.filter(project=issue.project, task=issue.task).count() == 1


def test_project_catalog_change(db, client):
    # the task of this issue is only used for the catalog of the project
    issue = Issue.objects.get(id=1)
    project = issue.project
    catalog = project.catalog
    assert list(issue.task.catalogs.all()) == [catalog]

    issue.status = Issue.ISSUE_STATUS_IN_PROGRESS
    issue.save()
    resource_ids = set(issue.resources.values_list('id', flat=True))
    assert resource_ids

    client.login(username='owner', password='owner')
    list_url = reverse(urlnames['list'], args=[project.id])
    detail_urls = (
        reverse(urlnames['detail'], args=[project.id, issue.id]),
        reverse('v1-projects:issue-detail', args=[issue.id]),
    )

    # change the catalog of the project to another catalog and back again, the issue is
    # inactive in between, but kept with its status and resources, and not duplicated
    for catalog_id, active in ((2, False), (catalog.id, True)):
        project.catalog = Catalog.objects.get(id=catalog_id)
        project.save()

        response = client.post(list_url)
        assert response.status_code == 200
        assert next(item for item in response.json() if item['id'] == issue.id)['active'] is active

        for detail_url in detail_urls:
            response = client.get(detail_url)
            assert response.status_code == 200
            assert response.json()['active'] is active
            assert response.json()['status'] == Issue.ISSUE_STATUS_IN_PROGRESS
            assert {resource['id'] for resource in response.json()['resources']} == resource_ids

        assert set(IssueResource.objects.filter(issue=issue).values_list('id', flat=True)) == resource_ids
        assert Issue.objects.filter(project=project, task=issue.task).count() == 1


def test_list_filter_active(db, client):
    # the task of this issue is not used for the project anymore
    issue = Issue.objects.get(id=10)
    issue.task.catalogs.set([Catalog.objects.get(id=2)])
    issue_ids = set(issue.project.issues.values_list('id', flat=True))

    client.login(username='owner', password='owner')
    url = reverse(urlnames['list'], args=[issue.project_id])

    response = client.get(url, {'active': 'true'})
    assert response.status_code == 200
    assert {item['id'] for item in response.json()} == issue_ids - {issue.id}
    assert all(item['active'] for item in response.json())

    response = client.get(url, {'active': 'false'})
    assert response.status_code == 200
    assert [item['id'] for item in response.json()] == [issue.id]
    assert response.json()[0]['active'] is False

    response = client.get(url)
    assert response.status_code == 200
    assert {item['id'] for item in response.json()} == issue_ids


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('issue_id', issues)
@pytest.mark.parametrize('status', issue_status)
def test_update(db, client, username, password, issue_id, status):
    client.login(username=username, password=password)
    issue = Issue.objects.get(id=issue_id)

    url = reverse(urlnames['detail'], args=[issue.project_id, issue_id])
    data = {
        'status': status,
    }
    response = client.put(url, data, content_type='application/json')

    if issue.project_id in change_issue_permission_map.get(username, []):
        assert response.status_code == 200
        assert response.json().get('status') == status
    elif issue.project_id in view_issue_permission_map.get(username, []):
        assert response.status_code == 403
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
@pytest.mark.parametrize('issue_id', issues)
def test_delete(db, client, username, password, issue_id):
    client.login(username=username, password=password)
    issue = Issue.objects.get(id=issue_id)

    url = reverse(urlnames['detail'], args=[issue.project_id, issue_id])
    response = client.delete(url)

    if issue.project_id in delete_issue_permission_map.get(username, []):
        assert response.status_code == 405
    elif issue.project_id in view_issue_permission_map.get(username, []):
        assert response.status_code == 405
    else:
        assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
def test_send_content(db, client, username, password):
    client.login(username=username, password=password)
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-content'], args=[issue.project_id, issue.id])
    response = client.get(url)

    if issue.project_id in view_issue_permission_map.get(username, []):
        assert response.status_code == 200
        response_data = response.json()
        assert response_data['subject'].strip() == issue.task.title
        assert f'The following task was identified in the project "{issue.project.title}"' in response_data['message']
    else:
        assert response.status_code == 404


def test_send_content_disabled(db, client, settings):
    settings.PROJECT_SEND_ISSUE = False
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-content'], args=[issue.project_id, issue.id])
    response = client.get(url)

    assert response.status_code == 404


@pytest.mark.parametrize('username,password', users)
def test_send_email(db, client, settings, username, password):
    client.login(username=username, password=password)
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-email'], args=[issue.project_id, issue.id])
    data = {
        'subject': 'Subject',
        'message': 'Message',
        'recipients': [settings.EMAIL_RECIPIENTS_CHOICES[0][0]],
    }
    response = client.post(url, data, content_type='application/json')

    if issue.project_id in change_issue_permission_map.get(username, []):
        assert response.status_code == 204
        assert len(mail.outbox) == 1
        assert mail.outbox[0].subject == '[RDMO] Subject'
        assert mail.outbox[0].body == 'Message'
        assert mail.outbox[0].to == ['email@example.com']
        assert mail.outbox[0].cc == [f'{username}@example.com']
        assert mail.outbox[0].reply_to == [f'{username}@example.com']

        issue.refresh_from_db()
        assert issue.status == Issue.ISSUE_STATUS_IN_PROGRESS
    else:
        if issue.project_id in view_issue_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        assert len(mail.outbox) == 0
        issue.refresh_from_db()
        assert issue.status == Issue.ISSUE_STATUS_OPEN


def test_send_email_attachments(db, client, settings, files):
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)
    view = issue.project.views.first()
    file = issue.project.values.filter(snapshot=None, value_type=VALUE_TYPE_FILE).first()

    url = reverse(urlnames['send-email'], args=[issue.project_id, issue.id])
    data = {
        'subject': 'Subject',
        'message': 'Message',
        'recipients': [settings.EMAIL_RECIPIENTS_CHOICES[0][0]],
        'attachments_answers': ['project_answers'],
        'attachments_views': [view.id],
        'attachments_files': [file.id],
        'attachments_snapshot': 'current',
        'attachments_format': 'html',
    }
    response = client.post(url, data, content_type='application/json')

    assert response.status_code == 204
    assert len(mail.outbox) == 1

    attachments = mail.outbox[0].attachments
    assert len(attachments) == 3
    assert attachments[0][0] == f'{issue.project.title}-answers.html'
    assert attachments[0][2] == 'text/html'
    assert attachments[1][0] == f'{issue.project.title}-{view.title}.html'
    assert attachments[1][2] == 'text/html'
    assert attachments[2][0] == 'test.txt'
    assert attachments[2][2] == 'text/plain'


def test_send_email_attachments_files(db, client, settings, files):
    # file values in the attached answers and views are rendered with their file name, so that pandoc can find them
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-email'], args=[issue.project_id, issue.id])
    data = {
        'subject': 'Subject',
        'message': 'Message',
        'recipients': [settings.EMAIL_RECIPIENTS_CHOICES[0][0]],
        'attachments_answers': ['project_answers'],
        'attachments_views': [1],
        'attachments_snapshot': 'current',
        'attachments_format': 'html',
    }
    response = client.post(url, data, content_type='application/json')

    assert response.status_code == 204
    assert len(mail.outbox) == 1

    attachments = mail.outbox[0].attachments
    assert len(attachments) == 2
    for _, content, _ in attachments:
        html = content.decode() if isinstance(content, bytes) else content
        assert '<img src="rdmo-logo.svg" alt="rdmo-logo.svg" />' in html
        assert '<a href="test.txt">test.txt</a>' in html
        assert '/api/v1/projects/values/' not in html


def test_send_email_snapshot_file(db, client, settings, files):
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)
    snapshot = issue.project.snapshots.get(pk=7)
    file = issue.project.values.filter(snapshot=snapshot, value_type=VALUE_TYPE_FILE).first()

    url = reverse(urlnames['send-email'], args=[issue.project_id, issue.id])
    data = {
        'subject': 'Subject',
        'message': 'Message',
        'recipients': [settings.EMAIL_RECIPIENTS_CHOICES[0][0]],
        'attachments_files': [file.id],
        'attachments_snapshot': snapshot.id,
    }
    response = client.post(url, data, content_type='application/json')

    assert response.status_code == 204
    assert len(mail.outbox) == 1
    assert len(mail.outbox[0].attachments) == 1
    assert mail.outbox[0].attachments[0][0] == 'test.txt'
    assert mail.outbox[0].attachments[0][2] == 'text/plain'


@pytest.mark.parametrize(
    'data,error_field',
    [
        ({}, 'recipients'),
        ({'attachments_answers': ['project_answers']}, 'attachments_format'),
        ({'attachments_views': [3], 'attachments_format': 'html'}, 'attachments_views'),  # unavailable view
        ({'attachments_files': [338], 'attachments_snapshot': 'current'}, 'attachments_files'),
    ],
)
def test_send_email_error(db, client, settings, data, error_field):
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-email'], args=[issue.project_id, issue.id])
    request_data = {
        'subject': 'Subject',
        'message': 'Message',
        'recipients': [settings.EMAIL_RECIPIENTS_CHOICES[0][0]],
        **data,
    }
    if error_field == 'recipients':
        request_data['recipients'] = []

    response = client.post(url, request_data, content_type='application/json')

    assert response.status_code == 400
    assert error_field in response.json()
    assert len(mail.outbox) == 0


def test_send_email_mail_error(db, client, mocker, settings):
    mocker.patch('rdmo.core.mail.EmailMessage.send', side_effect=OSError('Test error'))
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-email'], args=[issue.project_id, issue.id])
    data = {
        'subject': 'Subject',
        'message': 'Message',
        'recipients': [settings.EMAIL_RECIPIENTS_CHOICES[0][0]],
    }
    response = client.post(url, data, content_type='application/json')

    assert response.status_code == 400
    assert response.json() == {
        'non_field_errors': ['Could not send email: Test error'],
    }
    assert len(mail.outbox) == 0
    issue.refresh_from_db()
    assert issue.status == Issue.ISSUE_STATUS_OPEN


def test_send_email_template_error(db, client, settings):
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)
    view = issue.project.views.first()
    view.template = '{% invalid_tag %}'
    view.save(update_fields=('template',))

    url = reverse(urlnames['send-email'], args=[issue.project_id, issue.id])
    data = {
        'subject': 'Subject',
        'message': 'Message',
        'recipients': [settings.EMAIL_RECIPIENTS_CHOICES[0][0]],
        'attachments_views': [view.id],
        'attachments_format': 'html',
    }
    response = client.post(url, data, content_type='application/json')

    assert response.status_code == 400
    assert response.json()['non_field_errors'][0].startswith('Could not render attachment:')
    assert len(mail.outbox) == 0
    issue.refresh_from_db()
    assert issue.status == Issue.ISSUE_STATUS_OPEN


def test_send_email_disabled(db, client, settings):
    settings.PROJECT_SEND_ISSUE = False
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-email'], args=[issue.project_id, issue.id])
    response = client.post(url, {}, content_type='application/json')

    assert response.status_code == 404
    assert len(mail.outbox) == 0


@pytest.mark.parametrize('username,password', users)
def test_send_integration(db, client, mocker, username, password):
    mocked_send_issue = mocker.patch(
        'plugins.projects.providers.OauthIssueProvider.send_issue',
        return_value=HttpResponseRedirect('https://example.com/login/oauth/authorize'),
    )
    client.login(username=username, password=password)
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-integration'], args=[issue.project_id, issue.id])
    data = {
        'subject': 'Subject',
        'message': 'Message',
        'integration': 1,
    }
    response = client.post(url, data, content_type='application/json')

    if issue.project_id in change_issue_permission_map.get(username, []):
        assert response.status_code == 200
        assert response.json() == {
            'redirect_url': 'https://example.com/login/oauth/authorize',
        }
        mocked_send_issue.assert_called_once()
    else:
        if issue.project_id in view_issue_permission_map.get(username, []):
            assert response.status_code == 403
        else:
            assert response.status_code == 404

        mocked_send_issue.assert_not_called()


@pytest.mark.parametrize(
    'data',
    [
        {},
        {'integration': 2},
    ],
)
def test_send_integration_error(db, client, data):
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-integration'], args=[issue.project_id, issue.id])
    request_data = {
        'subject': 'Subject',
        'message': 'Message',
        **data,
    }
    response = client.post(url, request_data, content_type='application/json')

    assert response.status_code == 400
    assert 'integration' in response.json()


def test_send_integration_provider_error(db, client, mocker):
    mocked_send_issue = mocker.patch(
        'plugins.projects.providers.OauthIssueProvider.send_issue',
        return_value=HttpResponse('Integration error'),
    )
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-integration'], args=[issue.project_id, issue.id])
    data = {
        'subject': 'Subject',
        'message': 'Message',
        'integration': 1,
    }
    response = client.post(url, data, content_type='application/json')

    assert response.status_code == 400
    assert response.json() == {
        'integration': ['The integration could not send this task.'],
    }
    mocked_send_issue.assert_called_once()


def test_send_integration_template_error(db, client, mocker):
    mocked_send_issue = mocker.patch('plugins.projects.providers.OauthIssueProvider.send_issue')
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)
    view = issue.project.views.first()
    view.template = '{% invalid_tag %}'
    view.save(update_fields=('template',))

    url = reverse(urlnames['send-integration'], args=[issue.project_id, issue.id])
    data = {
        'subject': 'Subject',
        'message': 'Message',
        'integration': 1,
        'attachments_views': [view.id],
        'attachments_format': 'html',
    }
    response = client.post(url, data, content_type='application/json')

    assert response.status_code == 400
    assert response.json()['non_field_errors'][0].startswith('Could not render attachment:')
    mocked_send_issue.assert_not_called()


def test_send_integration_disabled(db, client, settings):
    settings.PROJECT_SEND_ISSUE = False
    client.login(username='owner', password='owner')
    issue = Issue.objects.get(pk=1)

    url = reverse(urlnames['send-integration'], args=[issue.project_id, issue.id])
    response = client.post(url, {}, content_type='application/json')

    assert response.status_code == 404
