import re

import pytest

from playwright.sync_api import Page, expect

from rdmo.projects.models import Project
from rdmo.questions.models import Catalog

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]


def test_project_detail_page(page: Page):
    project = Project.objects.get(id=1)

    # Assert current page is correct
    expect(page).to_have_url(re.compile(r'/projects/$'))

    # Arrange, click to go to Test project
    expect(page.get_by_role('link', name='Test', exact=True)).to_be_visible()
    page.get_by_role('link', name='Test', exact=True).click()
    expect(page).to_have_url(re.compile(r'/projects/1/?$'))
    page.screenshot(path='screenshots/projects/project-detail.png', full_page=True)

    # Assert project detail page
    expect(page.get_by_role('heading', name='Test')).to_be_visible()

    for issue in project.issues.all():
        if issue.resolve:
            if issue.task.task_type in ['step', 'guidance']:
                expect(page.get_by_role('heading', name=issue.task.title)).to_be_visible()
            else:
                expect(page.get_by_text(issue.task.title)).to_be_visible()


def test_project_edit_and_change_catalog(authenticated_page: Page):
    page = authenticated_page
    Catalog.objects.filter(pk=2).update(available=True)
    page.goto('/projects/1/information/')

    def is_project_update(response):
        return response.request.method == 'PUT' and response.url.endswith('/api/v1/projects/projects/1/')

    with page.expect_response(is_project_update) as update:
        page.locator('#project-form').get_by_label('Title', exact=True).fill('Updated project')
    assert update.value.ok, update.value.text()
    assert {'tasks', 'views'}.isdisjoint(update.value.request.post_data_json)
    assert Project.objects.get(pk=1).title == 'Updated project'

    with page.expect_response(is_project_update) as update:
        page.locator('#project-form-catalog-2').check()
    assert update.value.ok, update.value.text()
    project = Project.objects.get(pk=1)
    assert project.catalog_id == 2
    assert not project.active_tasks.filter(pk=1).exists()
    assert not project.views.filter(pk=1).exists()
