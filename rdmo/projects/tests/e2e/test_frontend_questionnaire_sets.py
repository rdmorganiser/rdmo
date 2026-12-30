import pytest

from playwright.sync_api import expect

from rdmo.projects.models import Value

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
    with page.expect_response(lambda r: '/values/' in r.url and r.request.method == method) as response:
        page.get_by_role('dialog').get_by_role('button', name=operation, exact=True).click()
    assert response.value.ok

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
