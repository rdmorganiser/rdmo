import os
import sys
from types import ModuleType

import pytest

from django.core.management import call_command
from django.core.management.base import CommandError

from rdmo.core.management.commands import build


@pytest.mark.parametrize(
    'uv_path,expected_command',
    [
        ('/usr/bin/uv', ['/usr/bin/uv', 'build']),
        (None, [sys.executable, '-m', 'build']),
    ],
)
def test_build(mocker, monkeypatch, uv_path, expected_command):
    monkeypatch.setitem(
        sys.modules,
        'build',
        None if uv_path else ModuleType('build'),
    )
    monkeypatch.setenv('SETUPTOOLS_SCM_PRETEND_VERSION', '')

    mocker.patch.object(build.shutil, 'which', return_value=uv_path)
    commands = mocker.patch.object(build, 'call_command')
    subprocess_call = mocker.patch.object(build.subprocess, 'check_call')

    call_command(build.Command(), '3.0.0')

    assert commands.call_args_list == [
        mocker.call('clean', 'build'),
        mocker.call('clean', 'git'),
        mocker.call('npm', 'ci'),
        mocker.call('npm', 'run', 'build:dist'),
    ]
    subprocess_call.assert_called_once_with(expected_command)
    assert os.environ['SETUPTOOLS_SCM_PRETEND_VERSION'] == '3.0.0'


def test_build_without_build_tools(mocker, monkeypatch):
    monkeypatch.setitem(sys.modules, 'build', None)

    mocker.patch.object(build.shutil, 'which', return_value=None)
    commands = mocker.patch.object(build, 'call_command')
    subprocess_call = mocker.patch.object(build.subprocess, 'check_call')

    with pytest.raises(CommandError, match='Neither uv nor build is installed'):
        call_command(build.Command())

    commands.assert_not_called()
    subprocess_call.assert_not_called()


def test_build_without_version(mocker, monkeypatch):
    monkeypatch.delenv('SETUPTOOLS_SCM_PRETEND_VERSION', raising=False)

    mocker.patch.object(build.shutil, 'which', return_value='/usr/bin/uv')
    mocker.patch.object(build, 'call_command')
    subprocess_call = mocker.patch.object(build.subprocess, 'check_call')

    call_command(build.Command())

    subprocess_call.assert_called_once_with(['/usr/bin/uv', 'build'])
    assert 'SETUPTOOLS_SCM_PRETEND_VERSION' not in os.environ


@pytest.mark.parametrize(
    'version,expected_version',
    [
        ('3.0.0', '3.0.0'),
        ('v3.0.0', '3.0.0'),
        ('3.0.0-rc.1', '3.0.0rc1'),
        ('3.0.0.dev1', '3.0.0.dev1'),
    ],
)
def test_build_version_normalization(mocker, monkeypatch, version, expected_version):
    monkeypatch.delenv('SETUPTOOLS_SCM_PRETEND_VERSION', raising=False)

    mocker.patch.object(build.shutil, 'which', return_value='/usr/bin/uv')
    mocker.patch.object(build, 'call_command')
    mocker.patch.object(build.subprocess, 'check_call')

    call_command(build.Command(), version)

    assert os.environ['SETUPTOOLS_SCM_PRETEND_VERSION'] == expected_version


def test_build_invalid_version(mocker, monkeypatch):
    monkeypatch.delenv('SETUPTOOLS_SCM_PRETEND_VERSION', raising=False)

    mocker.patch.object(build.shutil, 'which', return_value='/usr/bin/uv')
    commands = mocker.patch.object(build, 'call_command')
    subprocess_call = mocker.patch.object(build.subprocess, 'check_call')

    with pytest.raises(CommandError):
        call_command(build.Command(), 'foo')

    commands.assert_not_called()
    subprocess_call.assert_not_called()
    assert 'SETUPTOOLS_SCM_PRETEND_VERSION' not in os.environ
