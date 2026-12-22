from django.db.models import Manager, QuerySet

from rdmo.core.managers import (
    AvailabilityManagerMixin,
    AvailabilityQuerySetMixin,
    ProjectFilterManagerMixin,
    ProjectFilterQuerySetMixin,
)


class TaskQuerySet(AvailabilityQuerySetMixin, ProjectFilterQuerySetMixin, QuerySet):
    pass


class TaskManager(AvailabilityManagerMixin, ProjectFilterManagerMixin, Manager):
    def get_queryset(self) -> TaskQuerySet:
        return TaskQuerySet(self.model, using=self._db)
