from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver

from rdmo.tasks.models import Task
from rdmo.tasks.signals import task_restrictions_saved

from ..models import Issue
from ..sync import sync_task_or_view_to_projects


@receiver(post_save, sender=Task)
@receiver(task_restrictions_saved, sender=Task)
def sync_changed_task(sender, instance, raw=False, **kwargs):
    if not raw:
        sync_task_or_view_to_projects(instance)


@receiver(pre_delete, sender=Task)
def deactivate_issues_for_deleted_task(sender, instance, **kwargs):
    Issue.objects.filter(task_id=instance.pk, available=True).update(available=False)
