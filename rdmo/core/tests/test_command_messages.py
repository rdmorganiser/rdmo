from pathlib import Path

import pytest

from django.core.management import call_command

from rdmo.core.management.commands import messages


@pytest.fixture
def rdmo_dir(tmp_path, monkeypatch):
    rdmo_dir = tmp_path / 'rdmo'
    rdmo_dir.mkdir()

    monkeypatch.chdir(tmp_path)

    return rdmo_dir


@pytest.mark.parametrize(
    'locale,expected_options',
    [
        (None, {'all': True}),
        ('de', {'locale': ['de']}),
    ],
)
def test_messages_make(mocker, rdmo_dir, locale, expected_options):
    cwds = []
    commands = mocker.patch.object(
        messages, 'call_command', side_effect=lambda *args, **kwargs: cwds.append(Path.cwd())
    )

    args = ['make'] if locale is None else ['make', '--locale', locale]
    call_command(messages.Command(), *args)

    expected_options = {
        **expected_options,
        'no_obsolete': True,
        'ignore_patterns': ['static'],
    }

    assert commands.call_args_list == [
        mocker.call(mocker.ANY, **expected_options),
        mocker.call(mocker.ANY, domain='djangojs', **expected_options),
    ]
    assert all(isinstance(call.args[0], messages.MakeMessagesCommand) for call in commands.call_args_list)

    # makemessages runs inside the rdmo directory, and the working directory is restored afterwards
    assert cwds == [rdmo_dir, rdmo_dir]
    assert Path.cwd() == rdmo_dir.parent


def test_messages_make_restores_cwd_on_error(mocker, rdmo_dir):
    mocker.patch.object(messages, 'call_command', side_effect=RuntimeError)

    with pytest.raises(RuntimeError):
        call_command(messages.Command(), 'make')

    assert Path.cwd() == rdmo_dir.parent


def test_messages_make_no_fuzzy_matching():
    assert '--no-fuzzy-matching' in messages.MakeMessagesCommand.msgmerge_options


@pytest.mark.parametrize(
    'locale,expected_options',
    [
        (None, {}),
        ('de', {'locale': ['de']}),
    ],
)
def test_messages_compile(mocker, rdmo_dir, locale, expected_options):
    cwds = []
    commands = mocker.patch.object(
        messages, 'call_command', side_effect=lambda *args, **kwargs: cwds.append(Path.cwd())
    )

    args = ['compile'] if locale is None else ['compile', '--locale', locale]
    call_command(messages.Command(), *args)

    assert commands.call_args_list == [mocker.call('compilemessages', **expected_options)]

    # compilemessages runs inside the rdmo directory, and the working directory is restored afterwards
    assert cwds == [rdmo_dir]
    assert Path.cwd() == rdmo_dir.parent
