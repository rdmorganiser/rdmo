from django.conf import settings
from django.db import models
from django.db.models import Q

from mptt.models import TreeManager
from mptt.querysets import TreeQuerySet

from rdmo.core.managers import CurrentSiteManagerMixin
from rdmo.tasks.models import Task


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

                # combine all three filters and find the matching projects among the ancestors of each
                # project (including the project itself), so that descendant projects are included as well
                ancestors = self.model.objects.filter(
                    user_filter | visibility_filter | current_site_filter,
                    tree_id=models.OuterRef('tree_id'),
                    lft__lte=models.OuterRef('lft'),
                    rght__gte=models.OuterRef('rght'),
                )
                return self.filter(models.Exists(ancestors))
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

    def filter_task_or_view(self, instance):
        # the reverse of EligibilityManagerMixin.filter_project, but unavailable instances are not
        # used for any project, the permissions of the project members are not considered here
        if not instance.available:
            return self.none()

        queryset = self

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

    def filter_view_permission(self, model):
        # memberships whose user has the view permission for the model (e.g. tasks.view_task),
        # as superuser, directly or through a group, or as editor/reviewer for the site of the project
        app_label, codename = model._meta.app_label, f'view_{model._meta.model_name}'
        return self.filter(
            Q(user__is_superuser=True)
            | Q(
                user__user_permissions__content_type__app_label=app_label,
                user__user_permissions__codename=codename,
            )
            | Q(
                user__groups__permissions__content_type__app_label=app_label,
                user__groups__permissions__codename=codename,
            )
            | Q(user__role__editor=models.F('project__site_id'))
            | Q(user__role__reviewer=models.F('project__site_id'))
        ).distinct()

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

    def filter_eligible(self):
        # mirrors EligibilityQuerySetMixin.filter_project, but for the task and project
        # of each issue, so that it can be evaluated for many issues in a single query
        from .models import Membership

        memberships = Membership.objects.filter(project_id=models.OuterRef('project_id'))
        owner_groups = memberships.filter(role='owner').order_by().values('user__groups')

        queryset = self.filter(
            Q(task__isnull=False),
            Q(task__catalogs=None) | Q(task__catalogs=models.F('project__catalog_id')),
            Q(task__groups=None) | Q(task__groups__in=owner_groups),
            Q(task__available=True)
            | (
                Q(project__visibility=None)
                & models.Exists(memberships)
                & ~models.Exists(memberships.exclude(pk__in=Membership.objects.filter_view_permission(Task)))
            ),
        )

        if settings.MULTISITE:
            return queryset.filter(task__sites=models.F('project__site_id'))
        else:
            return queryset.filter(Q(task__sites=None) | Q(task__sites=models.F('project__site_id')))

    def exists_active(self):
        # use a correlated subquery, so that the joins on the m2m fields of the task
        # do not duplicate the rows of the outer queryset (and no distinct is needed)
        return models.Exists(self.model.objects.filter(pk=models.OuterRef('pk')).filter_eligible())

    def filter_active(self):
        return self.filter(self.exists_active())

    def exclude_active(self):
        return self.exclude(self.exists_active())

    def annotate_active(self):
        # the annotation overrides the cached_property Issue.active
        return self.annotate(active=self.exists_active())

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

    def filter_task_or_view(self, instance):
        return self.get_queryset().filter_task_or_view(instance)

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

    def filter_view_permission(self, model):
        return self.get_queryset().filter_view_permission(model)


class IssueManager(CurrentSiteManagerMixin, models.Manager):
    def get_queryset(self):
        return IssueQuerySet(self.model, using=self._db)

    def filter_user(self, user):
        return self.get_queryset().filter_user(user)

    def filter_active(self):
        return self.get_queryset().filter_active()

    def exclude_active(self):
        return self.get_queryset().exclude_active()

    def annotate_active(self):
        return self.get_queryset().annotate_active()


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
