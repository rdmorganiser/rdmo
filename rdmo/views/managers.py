from django.db.models import Manager, QuerySet

from rdmo.core.managers import (
    AvailabilityManagerMixin,
    AvailabilityQuerySetMixin,
    ProjectFilterManagerMixin,
    ProjectFilterQuerySetMixin,
)


class ViewQuerySet(AvailabilityQuerySetMixin, ProjectFilterQuerySetMixin, QuerySet):
    pass


class ViewManager(AvailabilityManagerMixin, ProjectFilterManagerMixin, Manager):
    def get_queryset(self) -> ViewQuerySet:
        return ViewQuerySet(self.model, using=self._db)
