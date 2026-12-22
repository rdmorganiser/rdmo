from django.db.models import Manager, QuerySet

from rdmo.core.managers import (
    AvailabilityManagerMixin,
    AvailabilityQuerySetMixin,
    EligibilityManagerMixin,
    EligibilityQuerySetMixin,
)


class TaskQuerySet(AvailabilityQuerySetMixin, EligibilityQuerySetMixin, QuerySet):
    pass


class TaskManager(AvailabilityManagerMixin, EligibilityManagerMixin, Manager):
    def get_queryset(self) -> TaskQuerySet:
        return TaskQuerySet(self.model, using=self._db)
