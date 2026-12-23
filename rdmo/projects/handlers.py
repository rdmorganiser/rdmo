from django.db.models.signals import pre_delete
from django.dispatch import receiver

from rdmo.questions.models import Catalog

from .models import Project


@receiver(pre_delete, sender=Catalog)
def clear_progress_for_deleted_catalog(sender, instance, **kwargs):
    # Find affected projects before SET_NULL clears their catalog IDs without calling Project.save().
    Project.objects.filter(catalog_id=instance.id).update(progress_count=None, progress_total=None)
