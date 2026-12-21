import os
import shutil
import subprocess
import sys

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from packaging.version import parse


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument('version', nargs='?', type=parse)

    def handle(self, *args, **options):
        # use uv to build the package if it is available, otherwise fall back to the build package
        uv = shutil.which('uv')
        if uv is None:
            try:
                import build  # noqa: F401
            except ImportError as e:
                raise CommandError('Neither uv nor build is installed.') from e

        if options['version'] is not None:
            os.environ['SETUPTOOLS_SCM_PRETEND_VERSION'] = str(options['version'])

        # delete dist and rdmo.egg-info
        call_command('clean', 'build')

        # delete already build static files and __pycache__ dirs
        call_command('clean', 'git')

        # build the front end
        call_command('npm', 'ci')
        call_command('npm', 'run', 'build:dist')

        # build the python package
        if uv is not None:
            subprocess.check_call([uv, 'build'])
        else:
            subprocess.check_call([sys.executable, '-m', 'build'])
