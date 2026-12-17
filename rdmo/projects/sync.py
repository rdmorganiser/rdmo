import logging

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, Q

from rdmo.tasks.models import Task
from rdmo.tasks.signals import defer_task_sync
from rdmo.views.models import View

from .models import Issue, Membership, Project

logger = logging.getLogger(__name__)


def sync_task_or_view_to_projects(instance):
    if isinstance(instance, Task):
        if not defer_task_sync(instance):
            sync_task_issues(instance)
        return
    if not isinstance(instance, View):
        raise RuntimeError('instance needs to be a Task or View')

    target_projects = filter_projects_for_task_or_view(instance)
    current_projects = Project.objects.filter(views=instance)

    to_remove = current_projects.exclude(pk__in=target_projects)
    to_add = target_projects.exclude(pk__in=current_projects)

    if not to_remove and not to_add:
        logger.debug('No projects to change for %s(id=%s)', type(instance).__name__, instance.id)
        return

    if to_remove:
        logger.debug('Removing %s(id=%s) from Projects: %s', type(instance).__name__, instance.id,
                     to_remove.values_list('id', flat=True))
        instance.projects.remove(*to_remove)

    if to_add:
        logger.debug('Adding %s(id=%s) to Projects: %s', type(instance).__name__, instance.id,
                     to_add.values_list('id', flat=True))
        instance.projects.add(*to_add)


def sync_tasks_or_views_for_project(model, project):
    if model == Task:
        sync_project_issues(project)
        return
    if model != View:
        raise RuntimeError('model needs to be Task or View')

    desired_instances = filter_tasks_or_views_for_project(model, project)
    current_instances = project.views.all()

    to_remove = current_instances.exclude(pk__in=desired_instances)
    to_add = desired_instances.exclude(pk__in=current_instances)

    if not to_remove and not to_add:
        logger.debug(
            'No %s to change for Project(id=%s)', model, project.id
        )
        return

    if to_remove:
        logger.debug(
            'Removing %s %s from Project(id=%s)', model, to_remove.values_list('id', flat=True), project.id
        )
        project.views.remove(*to_remove)

    if to_add:
        logger.debug(
            'Adding %s %s to Project(id=%s)', model, to_add.values_list('id', flat=True), project.id
        )
        project.views.add(*to_add)


def sync_task_issues(task):
    with transaction.atomic():
        issues = Issue.objects.filter(task_id=task.pk)
        eligible = filter_projects_for_task_or_view(task)
        project_ids = set(eligible.order_by().values_list('pk', flat=True))
        project_ids.update(issues.active().order_by().values_list('project_id', flat=True))

        # Both sync directions lock projects before reconciling their issues.
        locked_ids = list(
            Project.objects.filter(pk__in=project_ids).order_by('pk')
            .select_for_update().values_list('pk', flat=True)
        )
        eligible_ids = set(eligible.filter(pk__in=locked_ids).order_by().values_list('pk', flat=True))
        reconcile_issues(issues.filter(project_id__in=locked_ids), 'project_id', eligible_ids, task_id=task.pk)


def sync_project_issues(project):
    with transaction.atomic():
        project = Project.objects.select_for_update().get(pk=project.pk)
        eligible_ids = set(filter_tasks_or_views_for_project(Task, project).order_by().values_list('pk', flat=True))
        issues = Issue.objects.filter(project_id=project.pk, task__isnull=False)
        reconcile_issues(issues, 'task_id', eligible_ids, project_id=project.pk)


def reconcile_issues(issues, related_field, eligible_ids, **assignment):
    eligibility = {f'{related_field}__in': eligible_ids}
    eligible_issues = issues.filter(**eligibility)
    existing_ids = set(eligible_issues.order_by().values_list(related_field, flat=True))

    issues.filter(available=True).exclude(**eligibility).update(available=False)
    eligible_issues.filter(available=False).update(available=True)
    issues.bulk_create([
        Issue(**assignment, **{related_field: pk}) for pk in eligible_ids - existing_ids
    ])


def filter_tasks_or_views_for_project(model, project):
    if settings.MULTISITE and project.site_id is None:
        return model.objects.none()

    # Include unrestricted tasks and views and those matching the project's catalog and owner groups.
    queryset = (
        model.objects.filter(Q(catalogs=None) | Q(catalogs=project.catalog_id))
        .filter(Q(groups=None) | Q(groups__in=project.groups))
    )

    memberships = Membership.objects.filter(project=project)
    if not memberships.exists() or members_without_view_permission(memberships, model, project.site_id).exists():
        queryset = queryset.filter(available=True)

    if settings.MULTISITE:
        return queryset.filter(sites=project.site_id)
    return queryset.filter(Q(sites=None) | Q(sites=project.site_id))


def filter_projects_for_task_or_view(instance):
    queryset = Project.objects

    if not instance.available:
        members_without_permission = members_without_view_permission(
            Membership.objects.filter(project_id=OuterRef('pk')), type(instance), OuterRef('site_id')
        )
        queryset = queryset.exclude(memberships=None).filter(~Exists(members_without_permission))

    # when View/Task has any catalogs it can be filtered for those
    if instance.catalogs.exists():
        queryset = queryset.filter(catalog__in=instance.catalogs.all())

    # when View/Task has any sites it can be filtered for those
    if instance.sites.exists():
        queryset = queryset.filter(site__in=instance.sites.all())
    elif settings.MULTISITE:
        # when View/Task has no sites in a multi-site, it should not appear at all
        return queryset.none()

    if instance.groups.exists():
        queryset = queryset.filter_groups(instance.groups.all())

    return queryset.distinct()


def members_without_view_permission(memberships, model, site_id):
    app_label = model._meta.app_label
    codename = f'view_{model._meta.model_name}'
    can_view_unavailable = (
        Q(user__is_superuser=True) |
        Q(user__user_permissions__content_type__app_label=app_label, user__user_permissions__codename=codename) |
        Q(user__groups__permissions__content_type__app_label=app_label, user__groups__permissions__codename=codename)
    )
    if site_id is not None:
        can_view_unavailable |= Q(user__role__editor=site_id) | Q(user__role__reviewer=site_id)

    return memberships.exclude(can_view_unavailable)
