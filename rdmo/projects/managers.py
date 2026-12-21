from django.conf import settings
from django.db import models
from django.db.models import Exists, OuterRef, Q

from mptt.models import TreeManager
from mptt.querysets import TreeQuerySet

from rdmo.core.managers import CurrentSiteManagerMixin


class ProjectQuerySet(TreeQuerySet):
    def around(self, project_id):
        page_size = settings.PROJECT_TABLE_PAGE_SIZE
        offset = 0
        project = self.filter(pk=project_id).values('id', 'title').first()
        if project:
            before = Q(title__lt=project['title']) | Q(title=project['title'], id__lt=project['id'])
            # Leave a few preceding options visible above the selected project in the menu.
            offset = max(0, self.filter(before).count() - min(3, page_size // 2))

        return self.order_by('title', 'id')[offset : offset + page_size]

    def filter_user(self, user, filter_for_user=False):
        if user.is_authenticated:
            if user.has_perm('projects.view_project') and not filter_for_user:
                # return all projects for admins or users with model permissions (unless filter_for_user is set)
                return self.all()
            else:
                # create a filter for all project where this user is a member
                user_filter = Q(user=user)

                # create a filter for all projects which are visible for this user
                groups = user.groups.all()
                sites_filter = Q(visibility__sites=None) | Q(visibility__sites=settings.SITE_ID)
                groups_filter = Q(visibility__groups=None) | Q(visibility__groups__in=groups)
                visibility_filter = Q(visibility__isnull=False) & sites_filter & groups_filter

                # create a filter for all projects of this site (unless filter_for_user is set)
                if (user.has_perm('projects.view_project') or user.role.is_site_manager) and not filter_for_user:
                    current_site_filter = Q(site=settings.SITE_ID)
                else:
                    current_site_filter = Q()

                # create queryset by combining all three filters
                queryset = self.filter(user_filter | visibility_filter | current_site_filter)

                # add descendant projects
                for instance in queryset:
                    queryset |= instance.get_descendants()
                return queryset.distinct()
        else:
            return self.none()

    def filter_groups(self, groups):
        if not groups:
            return self

        # need to import here to prevent circular import
        # queryset methods need to be refactored in modules otherwise
        from django.contrib.auth import get_user_model

        from rdmo.projects.models import Membership

        # users in the given groups
        users = get_user_model().objects.filter(groups__in=groups)
        # memberships for those users with role 'owner'
        memberships = Membership.objects.filter(role='owner', user__in=users)
        # projects that have those memberships
        return self.filter(memberships__in=memberships).distinct()

    def filter_projects_for_task_or_view(self, instance):
        # need to import here to prevent circular import
        from rdmo.projects.models import Membership

        queryset = self

        if not instance.available:
            # perform a subquery to check if the project has any users which do not have
            # the view permission for the instance
            users_without_permissions_subquery = Membership.objects.filter(project_id=OuterRef('pk')).exclude(
                Q(user__is_superuser=True)
                | Q(
                    user__user_permissions__content_type__app_label=instance._meta.app_label,
                    user__user_permissions__codename=f'view_{instance._meta.model_name}',
                )
                | Q(
                    user__groups__permissions__content_type__app_label=instance._meta.app_label,
                    user__groups__permissions__codename=f'view_{instance._meta.model_name}',
                )
                | Q(user__role__editor=OuterRef('site_id'))
                | Q(user__role__reviewer=OuterRef('site_id')),
            )

            queryset = (
                queryset.exclude(memberships=None)
                .annotate(has_users_without_permissions=Exists(users_without_permissions_subquery))
                .exclude(has_users_without_permissions=True)
            )

        # when the instance has any catalogs it can be filtered for those
        if instance.catalogs.exists():
            queryset = queryset.filter(catalog__in=instance.catalogs.all())

        # when the instance has any sites it can be filtered for those
        if instance.sites.exists():
            queryset = queryset.filter(site__in=instance.sites.all())
        elif settings.MULTISITE:
            # when the instance has no sites in a multi-site, it should not appear at all
            return queryset.none()

        # when the instance has any groups it can be filtered for those
        if instance.groups.exists():
            queryset = queryset.filter_groups(instance.groups.all())

        return queryset.distinct()


class MembershipQuerySet(models.QuerySet):
    def filter_current_site(self):
        return self.filter(project__site=settings.SITE_ID)

    def filter_user(self, user):
        if user.is_authenticated:
            if user.has_perm('projects.view_membership'):
                return self.all()
            elif user.role.is_site_manager:
                return self.filter_current_site()
            else:
                from .models import Project

                projects = Project.objects.filter_user(user)
                return self.filter(project__in=projects)
        else:
            return self.none()


class IssueQuerySet(models.QuerySet):
    def filter_current_site(self):
        return self.filter(project__site=settings.SITE_ID)

    def filter_user(self, user):
        if user.is_authenticated:
            if user.has_perm('projects.view_issue'):
                return self.all()
            elif user.role.is_site_manager:
                return self.filter_current_site()
            else:
                from .models import Project

                projects = Project.objects.filter_user(user)
                return self.filter(project__in=projects)
        else:
            return self.none()


class IntegrationQuerySet(models.QuerySet):
    def filter_current_site(self):
        return self.filter(project__site=settings.SITE_ID)

    def filter_user(self, user):
        if user.is_authenticated:
            if user.has_perm('projects.view_integration'):
                return self.all()
            elif user.role.is_site_manager:
                return self.filter_current_site()
            else:
                from .models import Project

                projects = Project.objects.filter_user(user)
                return self.filter(project__in=projects)
        else:
            return self.none()


class InviteQuerySet(models.QuerySet):
    def filter_current_site(self):
        return self.filter(project__site=settings.SITE_ID)

    def filter_user(self, user):
        if user.is_authenticated:
            if user.has_perm('projects.view_invite'):
                return self.all()
            elif user.role.is_site_manager:
                return self.filter_current_site()
            else:
                from .models import Project

                projects = Project.objects.filter(memberships__user=user, memberships__role='owner')
                return self.filter(project__in=projects)
        else:
            return self.none()


class SnapshotQuerySet(models.QuerySet):
    def filter_current_site(self):
        return self.filter(project__site=settings.SITE_ID)

    def filter_user(self, user):
        if user.is_authenticated:
            if user.has_perm('projects.view_snapshot'):
                return self.all()
            elif user.role.is_site_manager:
                return self.filter_current_site()
            else:
                from .models import Project

                projects = Project.objects.filter_user(user)
                return self.filter(project__in=projects)
        else:
            return self.none()


class ValueQuerySet(models.QuerySet):
    def filter_current_site(self):
        return self.filter(project__site=settings.SITE_ID)

    def filter_user(self, user):
        if user.is_authenticated:
            if user.has_perm('projects.view_value'):
                return self.all()
            elif user.role.is_site_manager:
                return self.filter_current_site()
            else:
                from .models import Project

                projects = Project.objects.filter_user(user)
                return self.filter(project__in=projects)
        else:
            return self.none()

    def filter_empty(self):
        return self.filter((Q(text='') | Q(text=None)) & Q(option=None) & (Q(file='') | Q(file=None)))

    def exclude_empty(self):
        return self.exclude((Q(text='') | Q(text=None)) & Q(option=None) & (Q(file='') | Q(file=None)))

    def exclude_empty_optional(self, catalog):
        optional_values = self.filter(attribute__in=[q.attribute for q in catalog.optional_questions])
        return self.exclude(id__in=optional_values.filter_empty().values_list('id', flat=True))

    def filter_set(self, set_value, catalog):
        catalog.prefetch_elements()

        # Get all attributes from matching elements and their descendants
        attributes = {
            descendant.attribute
            for element in (catalog.pages + catalog.questions)
            if element.attribute == set_value.attribute
            for descendant in element.descendants
        }

        # construct the set_prefix for descendants for this set
        descendants_set_prefix = (
            f'{set_value.set_prefix}|{set_value.set_index}' if set_value.set_prefix else str(set_value.set_index)
        )

        # collect all values for this set and all descendants
        return self.filter(project=set_value.project, snapshot=set_value.snapshot, attribute__in=attributes).filter(
            Q(set_prefix=set_value.set_prefix, set_index=set_value.set_index)
            | Q(set_prefix=descendants_set_prefix)
            | Q(set_prefix__startswith=f'{descendants_set_prefix}|'),
        )


class ProjectManager(CurrentSiteManagerMixin, TreeManager):
    def get_queryset(self):
        return ProjectQuerySet(self.model, using=self._db)

    def filter_user(self, user, filter_for_user=False):
        return self.get_queryset().filter_user(user, filter_for_user)

    def filter_groups(self, groups):
        return self.get_queryset().filter_groups(groups)

    def filter_projects_for_task_or_view(self, instance):
        return self.get_queryset().filter_projects_for_task_or_view(instance)

    def prefetch_ancestors(self, projects):
        # collect the constraints for all projects
        filters = Q()
        for project in projects:
            filters |= Q(tree_id=project.tree_id) & Q(lft__lt=project.lft) & Q(rght__gt=project.rght)

        # Fetch all ancestors in one query
        ancestors = self.filter(filters).order_by('tree_id', 'lft')

        # Index by descendant id
        prefetched_ancestors = {project.id: [] for project in projects}
        for ancestor in ancestors:
            for project in projects:
                if ancestor.tree_id == project.tree_id and ancestor.lft < project.lft and ancestor.rght > project.rght:
                    prefetched_ancestors[project.id].append(ancestor)

        # add the project as last ancestor
        for project in projects:
            prefetched_ancestors[project.id].append(project)

        return prefetched_ancestors


class MembershipManager(CurrentSiteManagerMixin, models.Manager):
    def get_queryset(self):
        return MembershipQuerySet(self.model, using=self._db)

    def filter_user(self, user):
        return self.get_queryset().filter_user(user)


class IssueManager(CurrentSiteManagerMixin, models.Manager):
    def get_queryset(self):
        return IssueQuerySet(self.model, using=self._db)

    def filter_user(self, user):
        return self.get_queryset().filter_user(user)

    def active(self):
        return self.get_queryset().active()


class IntegrationManager(CurrentSiteManagerMixin, models.Manager):
    def get_queryset(self):
        return IntegrationQuerySet(self.model, using=self._db)

    def filter_user(self, user):
        return self.get_queryset().filter_user(user)


class InviteManager(CurrentSiteManagerMixin, models.Manager):
    def get_queryset(self):
        return InviteQuerySet(self.model, using=self._db)

    def filter_user(self, user):
        return self.get_queryset().filter_user(user)


class SnapshotManager(CurrentSiteManagerMixin, models.Manager):
    def get_queryset(self):
        return SnapshotQuerySet(self.model, using=self._db)

    def filter_user(self, user):
        return self.get_queryset().filter_user(user)


class ValueManager(CurrentSiteManagerMixin, models.Manager):
    def get_queryset(self):
        return ValueQuerySet(self.model, using=self._db)

    def filter_user(self, user):
        return self.get_queryset().filter_user(user)
