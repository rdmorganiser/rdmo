from django.db.models.signals import m2m_changed
from django.dispatch import receiver

from rdmo.tasks.models import Task
from rdmo.views.models import View

from ..sync import sync_task_or_view_to_projects


@receiver(m2m_changed, sender=Task.catalogs.through)
@receiver(m2m_changed, sender=Task.sites.through)
@receiver(m2m_changed, sender=Task.groups.through)
@receiver(m2m_changed, sender=View.catalogs.through)
@receiver(m2m_changed, sender=View.sites.through)
@receiver(m2m_changed, sender=View.groups.through)
def m2m_changed_task_or_view_sync_projects(sender, instance, action, reverse, model, pk_set, **kwargs):
    if not reverse:
        if action in {'post_add', 'post_remove', 'post_clear'}:
            sync_task_or_view_to_projects(instance)
        return

    if action == 'pre_clear':
        # Reverse clear signals do not provide the affected IDs after deletion.
        field = next(field for field in model._meta.many_to_many if field.remote_field.through is sender)
        related_id = f'{field.m2m_reverse_field_name()}_id'
        element_id = f'{field.m2m_field_name()}_id'
        cleared = instance.__dict__.setdefault('_sync_cleared_relations', {})
        cleared[sender] = set(
            sender.objects.filter(**{related_id: instance.pk}).values_list(element_id, flat=True)
        )
        return
    if action == 'post_clear':
        pk_set = instance.__dict__.get('_sync_cleared_relations', {}).pop(sender, ())
    elif action not in {'post_add', 'post_remove'}:
        return

    for element in model.objects.filter(pk__in=pk_set).order_by('pk'):
        sync_task_or_view_to_projects(element)
