from contextlib import chdir

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.core.management.commands import makemessages


class MakeMessagesCommand(makemessages.Command):
    # do not create fuzzy translations for new messages, which are similar to existing ones
    msgmerge_options = [*makemessages.Command.msgmerge_options, '--no-fuzzy-matching']


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument('command', choices=['make', 'compile'])
        parser.add_argument('-l', '--locale')

    def handle(self, *args, **options):
        if options['command'] == 'make':
            self.handle_make(*args, **options)
        elif options['command'] == 'compile':
            self.handle_compile(*args, **options)

    def handle_make(self, *args, **options):
        call_kwargs = {
            # remove obsolete messages, which are no longer used in the code, from the po files
            'no_obsolete': True,
            # ignore the static directories, which contain the built front end, and use only the sources
            'ignore_patterns': ['static'],
        }

        if options['locale'] is None:
            call_kwargs['all'] = True
        else:
            call_kwargs['locale'] = [options['locale']]

        # makemessages needs to run inside the rdmo package, where the locale directory is located
        with chdir('rdmo'):
            call_command(MakeMessagesCommand(), **call_kwargs)
            call_command(MakeMessagesCommand(), domain='djangojs', **call_kwargs)

    def handle_compile(self, *args, **options):
        call_kwargs = {} if options['locale'] is None else {'locale': [options['locale']]}

        # compilemessages runs inside the rdmo package as well, so that only rdmo's locale directory is compiled
        with chdir('rdmo'):
            call_command('compilemessages', **call_kwargs)
