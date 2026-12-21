from django.db.models import Manager, QuerySet

from rdmo.core.managers import AvailabilityQuerySetMixin, ProjectFilterManagerMixin, ProjectFilterQuerySetMixin


class TaskQuerySet(AvailabilityQuerySetMixin, ProjectFilterQuerySetMixin, QuerySet):
    pass


class TaskManager(ProjectFilterManagerMixin, Manager):
    def get_queryset(self) -> TaskQuerySet:
        return TaskQuerySet(self.model, using=self._db)

    def filter_availability(self, user) -> QuerySet:
        return self.get_queryset().filter_availability(user)
