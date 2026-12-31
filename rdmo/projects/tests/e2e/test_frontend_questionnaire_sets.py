import pytest

from playwright.sync_api import expect

from rdmo.projects.models import Value
from rdmo.questions.models import Question

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]


@pytest.mark.parametrize('operation', ['Remove', 'Copy'])
def test_nested_blocks(page, operation):
    # Page 87 contains collection 90 and its nested collection 89.
    values = Value.objects.filter(project_id=1, snapshot=None)
    values.filter(attribute_id__in=[108, 109, 110, 112], set_prefix__startswith='0').delete()
    for index in (1, 10, 11):
        for attribute, prefix, text in [(108, '0', 'block'), (112, f'0|{index}', 'nested')]:
            Value.objects.create(
                project_id=1,
                attribute_id=attribute,
                set_prefix=prefix,
                set_index=index,
                set_collection=True,
                text=f'{text} {index}',
            )

    page.goto('/projects/1/questionnaire/87/')
    block = page.locator('.project-questionnaire-block').filter(has=page.locator('input[value="block 1"]'))
    block.get_by_role('button', name=f'{operation} block').first.click()
    method = 'DELETE' if operation == 'Remove' else 'POST'
    mutations = []
    page.on('request', lambda r: mutations.append(r.url) if '/values/' in r.url and r.method != 'GET' else None)
    with (
        page.expect_response(lambda r: '/values/?' in r.url and r.request.method == 'GET'),
        page.expect_response(lambda r: '/values/set/' in r.url and r.request.method == method) as response,
    ):
        page.get_by_role('dialog').get_by_role('button', name=operation, exact=True).click()
    assert response.value.ok
    assert mutations == [response.value.url]

    def check_blocks():
        for index in (10, 11):
            expect(page.locator(f'input[value="block {index}"]')).to_be_visible()
            assert values.filter(attribute_id=112, set_prefix=f'0|{index}', text=f'nested {index}').exists()
        expect(page.locator('input[value="block 1"]')).to_have_count(0 if operation == 'Remove' else 2)
        assert values.filter(attribute_id=108, set_prefix='0', set_index=1).exists() == (operation == 'Copy')
        assert values.filter(attribute_id=112, set_prefix='0|1').exists() == (operation == 'Copy')
        if operation == 'Copy':
            assert list(values.filter(attribute_id=112, set_prefix='0|12').values_list('text', flat=True)) == [
                'nested 1'
            ]

    check_blocks()
    page.reload()
    check_blocks()


def test_refresh_preserves_local_block(page):
    from rdmo.projects.signals import value_set_copied

    def plugin(created_value_ids, **kwargs):
        Value.objects.filter(pk__in=created_value_ids, attribute_id=108).update(text='from receiver')

    page.goto('/projects/1/questionnaire/87/')
    collection = page.locator('.project-questionnaire-questionset').first
    blocks = collection.locator(':scope > div > .project-questionnaire-block')
    expect(blocks).to_have_count(2)
    mutations = []
    page.on('request', lambda r: mutations.append(r.url) if '/values/' in r.url and r.method != 'GET' else None)
    collection.get_by_role('button', name='Add block').last.click()
    expect(blocks).to_have_count(3)
    blocks.last.get_by_role('button', name='Copy block').first.click()
    page.get_by_role('dialog').get_by_role('button', name='Copy', exact=True).click()
    expect(blocks).to_have_count(4)
    blocks.last.get_by_role('button', name='Remove block').first.click()
    page.get_by_role('dialog').get_by_role('button', name='Remove', exact=True).click()
    expect(blocks).to_have_count(3)
    assert not mutations

    value_set_copied.connect(plugin)
    try:
        blocks.first.get_by_role('button', name='Copy block').first.click()
        with page.expect_response(lambda r: '/values/set/' in r.url) as response:
            page.get_by_role('dialog').get_by_role('button', name='Copy', exact=True).click()
        assert response.value.json()['set_index'] == 3
        expect(page.locator('input[value="from receiver"]')).to_be_visible()
        expect(blocks).to_have_count(4)
        assert mutations == [response.value.url]
    finally:
        value_set_copied.disconnect(plugin)


def test_failed_delete_keeps_block(authenticated_context):
    from rdmo.questions.models import PageQuestionSet

    # Expect an HTTP error here, which the normal page fixture treats as a test failure.
    page = authenticated_context.new_page()
    page.goto('/projects/1/questionnaire/87/')
    block = page.locator('.project-questionnaire-block').filter(has=page.locator('input[value="a1"]'))
    block.get_by_role('button', name='Remove block').first.click()
    PageQuestionSet.objects.create(page_id=108, questionset_id=90)
    pending = []
    page.route('**/values/set/**', lambda route: pending.append(route))
    with page.expect_request(lambda r: '/values/set/' in r.url):
        page.get_by_role('dialog').get_by_role('button', name='Remove', exact=True).click()
    expect(block).to_have_js_property('inert', True)
    expect(page.locator('input[value="a0"]')).to_be_editable()
    with page.expect_response(lambda r: '/values/set/' in r.url) as response:
        pending[0].continue_()
    assert response.value.status == 409
    expect(block).to_have_js_property('inert', False)
    expect(block).to_be_visible()
    assert Value.objects.filter(pk=439, text='a1').exists()
    page.close()


def test_refresh_preserves_empty_checkbox_block(page):
    # This nested collection has only one question and no checkbox placeholders.
    Question.objects.filter(pk=98).update(widget_type='checkbox')
    page.goto('/projects/1/questionnaire/87/')
    outer_block = page.locator('.project-questionnaire-block').filter(has=page.locator('input[value="a0"]'))
    nested = outer_block.locator('.project-questionnaire-questionset').first
    blocks = nested.locator(':scope > div > .project-questionnaire-block')
    expect(blocks).to_have_count(1)
    nested.get_by_role('button', name='Add block').click()
    expect(blocks).to_have_count(2)
    expect(blocks.last.get_by_role('checkbox').first).not_to_be_checked()

    blocks.first.get_by_role('button', name='Copy block').click()
    with page.expect_response(lambda r: '/values/set/' in r.url) as response:
        page.get_by_role('dialog').get_by_role('button', name='Copy', exact=True).click()
    assert response.value.status == 201
    assert response.value.json()['set_index'] == 2
    expect(blocks).to_have_count(3)
    expect(blocks.nth(1).get_by_role('checkbox', checked=True)).to_have_count(0)
    expect(blocks.last.get_by_role('checkbox', checked=True)).to_have_count(1)


def test_copy_tab_without_dedicated_value(page):
    Value.objects.filter(pk=84).delete()
    page.goto('/projects/1/questionnaire/87/')
    expect(page.locator('input[value="a0"]')).to_be_visible()
    page.get_by_title('Copy tab').click()
    dialog = page.get_by_role('dialog')
    dialog.get_by_role('textbox').first.fill('Named copy')
    with page.expect_response(lambda r: '/values/set/' in r.url) as response:
        dialog.get_by_role('button', name='Copy', exact=True).click()
    assert response.value.status == 201
    expect(page.get_by_role('button', name='Named copy', exact=True)).to_be_visible()
    assert Value.objects.filter(project_id=1, attribute_id=79, set_index=2, text='Named copy').exists()
    assert Value.objects.filter(project_id=1, attribute_id=108, set_prefix='2', text='a0').exists()


def test_copy_stored_empty_block(page):
    empty = Value.objects.create(project_id=1, attribute_id=108, set_prefix='0', set_index=2)
    page.goto('/projects/1/questionnaire/87/')
    blocks = page.locator('.project-questionnaire-questionset').first.locator(
        ':scope > div > .project-questionnaire-block'
    )
    expect(blocks).to_have_count(3)
    blocks.last.get_by_role('button', name='Copy block').first.click()
    with page.expect_response(lambda r: '/values/set/' in r.url) as response:
        page.get_by_role('dialog').get_by_role('button', name='Copy', exact=True).click()
    assert response.value.json()['values'] == []
    expect(blocks).to_have_count(4)
    assert Value.objects.filter(pk=empty.pk).exists()
    page.reload()
    expect(blocks).to_have_count(3)


@pytest.mark.parametrize('operation', ['Copy', 'Remove'])
def test_checkbox_save_blocks_set_operation(page, operation):
    Question.objects.filter(pk=98).update(widget_type='checkbox')
    page.goto('/projects/1/questionnaire/87/')
    outer = page.locator('.project-questionnaire-block').filter(has=page.locator('input[value="a0"]'))
    nested = outer.locator('.project-questionnaire-questionset').first
    nested.get_by_role('button', name='Add block').click()
    block = nested.locator(':scope > div > .project-questionnaire-block').last
    pending = []
    page.route('**/values/', lambda route: pending.append(route))
    with page.expect_request(lambda r: r.url.endswith('/values/') and r.method == 'POST'):
        block.get_by_role('checkbox').first.click()
    block.get_by_role('button', name=f'{operation} block').click()
    dialog = page.get_by_role('dialog')
    dialog.get_by_role('button', name=operation, exact=True).click()
    expect(dialog).to_be_visible()
    with page.expect_response(lambda r: r.url.endswith('/values/') and r.request.method == 'POST') as response:
        pending[0].continue_()
    assert response.value.ok
