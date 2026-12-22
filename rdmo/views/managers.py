from django.db.models import Manager, QuerySet

from rdmo.core.managers import (
    AvailabilityManagerMixin,
    AvailabilityQuerySetMixin,
    EligibilityManagerMixin,
    EligibilityQuerySetMixin,
)


class ViewQuerySet(AvailabilityQuerySetMixin, EligibilityQuerySetMixin, QuerySet):
    pass


class ViewManager(AvailabilityManagerMixin, EligibilityManagerMixin, Manager):
    def get_queryset(self) -> ViewQuerySet:
        return ViewQuerySet(self.model, using=self._db)
