from django.conf import settings
from django.db import models

from .constants import PERMISSIONS


class CurrentSiteQuerySetMixin:
    def filter_current_site(self):
        if settings.MULTISITE:
            return self.filter(sites=settings.SITE_ID)
        else:
            return self.filter(models.Q(sites=None) | models.Q(sites=settings.SITE_ID))


class GroupsQuerySetMixin:
    def filter_group(self, user):
        groups = user.groups.all()
        return self.filter(models.Q(groups=None) | models.Q(groups__in=groups))


class AvailabilityQuerySetMixin:
    def filter_availability(self, user):
        if user.has_perms(PERMISSIONS[self.model._meta.label_lower]):
            return self
        else:
            return self.filter(available=True)


class EligibilityQuerySetMixin:
    def filter_project(self, project):
        # get all instances which have no catalog/group or the catalog/group of the project
        queryset = self.filter(models.Q(catalogs=None) | models.Q(catalogs=project.catalog)).filter(
            models.Q(groups=None) | models.Q(groups__in=project.groups)
        )

        # unavailable instances are only included if the project is not visible, has members,
        # and all members have the view permission for the model (e.g. tasks.view_task or views.view_view)
        if project.has_visibility:
            queryset = queryset.filter(available=True)
        else:
            members_with_permission = project.memberships.filter_view_permission(self.model)
            members_without_permission = project.memberships.exclude(pk__in=members_with_permission)
            queryset = queryset.filter(
                models.Q(available=True)
                | (models.Exists(project.memberships.all()) & ~models.Exists(members_without_permission))
            )

        if settings.MULTISITE:
            if project.site_id is None:
                return self.none()
            queryset = queryset.filter(sites=project.site_id)
        else:
            queryset = queryset.filter(models.Q(sites=None) | models.Q(sites=project.site_id))

        return queryset.distinct()


class CurrentSiteManagerMixin:
    def filter_current_site(self):
        return self.get_queryset().filter_current_site()


class GroupsManagerMixin:
    def filter_group(self, user):
        return self.get_queryset().filter_group(user)


class AvailabilityManagerMixin:
    def filter_availability(self, user):
        return self.get_queryset().filter_availability(user)


class EligibilityManagerMixin:
    def filter_project(self, project):
        return self.get_queryset().filter_project(project)
