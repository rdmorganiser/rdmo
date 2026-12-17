from django.urls import reverse

from ..models import Issue


def test_project_assignments_are_server_managed(db, client, login):
    login('admin')
    response = client.get(reverse('admin:projects_project_change', args=[1]))
    assert response.status_code == 200
    admin_form = response.context['adminform']
    assert {'tasks', 'views'}.isdisjoint(admin_form.form.fields)
    assert 'views' in admin_form.readonly_fields
    assert b'http://example.com/terms/views/view_a' in response.content

    response = client.get(reverse('admin:projects_project_add'))
    assert response.status_code == 200


def test_hidden_issue_and_resource_are_inaccessible(db, client, login):
    login('admin')
    issue = Issue.objects.get(pk=1)
    resource = issue.resources.get()
    issue.available = False
    issue.save(update_fields=['available'])

    for model, pk in [('issue', issue.pk), ('issueresource', resource.pk)]:
        response = client.get(reverse(f'admin:projects_{model}_change', args=[pk]))
        assert response.status_code == 302
    response = client.get(reverse('admin:projects_issueresource_add'))
    assert not response.context['adminform'].form.fields['issue'].queryset.filter(pk=issue.pk).exists()


def test_project_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_project_changelist')

    for params in ({'q': 'test'}, {'site__id__exact': 1}, {'catalog__id__exact': 1}):
        response = client.get(url, params)

        assert response.status_code == 200


def test_membership_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_membership_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200


def test_continuation_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_continuation_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200


def test_visibility_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_visibility_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200


def test_integration_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_integration_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200


def test_integrationoption_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_integrationoption_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200


def test_invite_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_invite_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200


def test_issue_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_issue_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200


def test_issueresource_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_issueresource_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200


def test_snapshot_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_snapshot_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200


def test_value_search(db, client):
    client.login(username='admin', password='admin')

    url = reverse('admin:projects_value_changelist') + '?q=test'
    response = client.get(url)

    assert response.status_code == 200
