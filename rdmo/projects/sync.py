import logging

from rdmo.tasks.models import Task

from .models import Project

logger = logging.getLogger(__name__)


def sync_task_or_view_to_projects(instance):
    # views are not synced anymore, but computed dynamically using View.objects.filter_project
    if not isinstance(instance, Task):
        raise RuntimeError('instance needs to be a Task')
    field = 'tasks'

    target_projects = filter_projects_for_task_or_view(instance)
    current_projects = Project.objects.filter(**{field: instance})

    to_remove = current_projects.exclude(pk__in=target_projects)
    to_add = target_projects.exclude(pk__in=current_projects)

    if not to_remove and not to_add:
        logger.debug('No projects to change for %s(id=%s)', type(instance).__name__, instance.id)
        return

    if to_remove:
        logger.debug(
            'Removing %s(id=%s) from Projects: %s',
            type(instance).__name__,
            instance.id,
            to_remove.values_list('id', flat=True),
        )
        instance.projects.remove(*to_remove)

    if to_add:
        logger.debug(
            'Adding %s(id=%s) to Projects: %s',
            type(instance).__name__,
            instance.id,
            to_add.values_list('id', flat=True),
        )
        instance.projects.add(*to_add)


def sync_tasks_or_views_for_project(model, project):
    # views are not synced anymore, but computed dynamically using View.objects.filter_project
    if model != Task:
        raise RuntimeError('model needs to be Task')
    field = 'tasks'

    desired_instances = filter_tasks_or_views_for_project(model, project)
    current_instances = getattr(project, field).all()

    to_remove = current_instances.exclude(pk__in=desired_instances)
    to_add = desired_instances.exclude(pk__in=current_instances)

    if not to_remove and not to_add:
        logger.debug(
            'No %s to change for Project(id=%s)',
            model,
            project.id,
        )
        return

    if to_remove:
        logger.debug(
            'Removing %s %s from Project(id=%s)',
            model,
            to_remove.values_list('id', flat=True),
            project.id,
        )
        getattr(project, field).remove(*to_remove)

    if to_add:
        logger.debug(
            'Adding %s %s to Project(id=%s)',
            model,
            to_add.values_list('id', flat=True),
            project.id,
        )
        getattr(project, field).add(*to_add)


def filter_tasks_or_views_for_project(model, project):
    return model.objects.filter_project(project)


def filter_projects_for_task_or_view(instance):
    return Project.objects.filter_projects_for_task_or_view(instance)
