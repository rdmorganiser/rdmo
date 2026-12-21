from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from rdmo.projects.models import Project
from rdmo.projects.sync import sync_task_or_view_to_projects
from rdmo.tasks.models import Task


class Command(BaseCommand):
    help = 'Synchronize tasks to projects based on their conditions'

    def add_arguments(self, parser):
        parser.add_argument('--tasks', action='store_true', help='Sync all tasks to projects')
        parser.add_argument('--show', action='store_true', help='Display tasks and views per project.')

    def handle(self, *args, **options):
        if not options['tasks'] and not options['show']:
            raise CommandError('You must specify at least one of --tasks or --show')

        if options['tasks']:
            if not settings.PROJECT_TASKS_SYNC:
                raise CommandError('PROJECT_TASKS_SYNC is disabled in settings.')
            self.sync_all_tasks_to_projects()

        if options['show']:
            self.show_project_tasks_and_views()

    def sync_all_tasks_to_projects(self):
        queryset = Task.objects.all()
        model_name = Task._meta.verbose_name_plural
        qs_count = queryset.count()

        self.stdout.write(self.style.SUCCESS(f'Starting sync for {qs_count} {model_name}...'))
        for instance in queryset:
            self.stdout.write(f'- Syncing: {instance}')
            sync_task_or_view_to_projects(instance)

        self.stdout.write(self.style.SUCCESS(f'Finished sync for {model_name}.\n'))

    def show_project_tasks_and_views(self):
        self.stdout.write(self.style.SUCCESS('Displaying tasks and views for each project...'))

        for project in Project.objects.all():
            task_uris = sorted(project.tasks.values_list('uri', flat=True))
            view_uris = sorted(project.views.values_list('uri', flat=True))

            self.stdout.write(f'Project "{project.title}" [id={project.id}]:')
            self.stdout.write(f'- Catalog: {project.catalog_uri}')

            if task_uris:
                self.stdout.write('- Tasks:')
                for task_uri in task_uris:
                    self.stdout.write(f'  - {task_uri}')

            if view_uris:
                self.stdout.write('- Views:')
                for view_uri in view_uris:
                    self.stdout.write(f'  - {view_uri}')

            self.stdout.write()  # add an empty line for spacing between projects

        self.stdout.write('')
