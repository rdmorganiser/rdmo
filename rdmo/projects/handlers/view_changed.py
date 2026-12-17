from django.db.models.signals import post_save
from django.dispatch import receiver

from rdmo.views.models import View

from ..sync import sync_task_or_view_to_projects


@receiver(post_save, sender=View)
def view_changed_availability_handler(sender, instance, created, raw, update_fields, **kwargs):
    if not raw:
        sync_task_or_view_to_projects(instance)
