from functools import cached_property

from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from rdmo.tasks.constants import TaskTypes
from rdmo.tasks.models import Task

from ..issues import compute_dates, compute_resolve
from ..managers import IssueManager
from ..utils import compute_value_maps


class Issue(models.Model):
    ISSUE_STATUS_OPEN = 'open'
    ISSUE_STATUS_IN_PROGRESS = 'in_progress'
    ISSUE_STATUS_CLOSED = 'closed'
    ISSUE_STATUS_CHOICES = (
        (ISSUE_STATUS_OPEN, _('Open')),
        (ISSUE_STATUS_IN_PROGRESS, _('In progress')),
        (ISSUE_STATUS_CLOSED, _('Closed')),
    )

    project = models.ForeignKey(
        'Project',
        on_delete=models.CASCADE,
        related_name='issues',
        verbose_name=_('Project'),
        help_text=_('The project for this issue.'),
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='issues',
        verbose_name=_('Task'),
        help_text=_('The task for this issue.'),
    )
    status = models.CharField(
        max_length=12,
        choices=ISSUE_STATUS_CHOICES,
        default=ISSUE_STATUS_OPEN,
        verbose_name=_('Status'),
        help_text=_('The status for this issue.'),
    )
    objects = IssueManager()

    class Meta:
        ordering = ('project__title', 'task__uri')
        verbose_name = _('Issue')
        verbose_name_plural = _('Issues')
        constraints = (
            models.UniqueConstraint(
                fields=('project', 'task'),
                name='projects_issue_unique_project_task',
            ),
        )

    def __str__(self):
        return f'{self.project.title} / {self.task} / {self.status}'

    def get_absolute_url(self):
        return reverse('project', kwargs={'pk': self.project.pk})

    @cached_property
    def active(self):
        # designates whether the task of this issue is (still) used for the project
        return Issue.objects.filter(pk=self.pk).filter_active().exists()

    @cached_property
    def resolve(self):
        # use annotate_issues() to compute this for many issues at once

        # issues whose task is not (or no longer) used for the project never resolve
        if not self.active:
            return False

        # skip fetching conditions for task types that always resolve.
        conditions = list(self.task.conditions.all()) if self.task.task_type == TaskTypes.TASK else ()
        attribute_values_map = {}
        if conditions:
            source_ids = {condition.source_id for condition in conditions if condition.source_id is not None}
            values = self.project.values.filter(snapshot=None, attribute_id__in=source_ids)
            attribute_values_map, _, _ = compute_value_maps(values)

        return compute_resolve(self.task.task_type, conditions, attribute_values_map)

    @cached_property
    def dates(self):
        # use annotate_issues() to compute this for many issues at once
        if self.task is None:
            return []

        values = self.project.values.filter(snapshot=None)
        start_attribute_id = self.task.start_attribute_id
        end_attribute_id = self.task.end_attribute_id
        start_values = values.filter(attribute_id=start_attribute_id) if start_attribute_id is not None else ()
        end_values = values.filter(attribute_id=end_attribute_id) if end_attribute_id is not None else ()
        return compute_dates(
            [value.value for value in start_values],
            [value.value for value in end_values],
            days_before=self.task.days_before,
            days_after=self.task.days_after,
        )

    @property
    def questions(self):
        if self.task is None or self.project.catalog is None:
            return []

        source_ids = {
            condition.source_id for condition in self.task.conditions.all() if condition.source_id is not None
        }
        if not source_ids:
            return []

        # prefetch the catalog and filter all questions for the source_ids and all pages for those questions
        self.project.catalog.prefetch_elements()
        questions = [question for question in self.project.catalog.questions if question.attribute_id in source_ids]
        for question in questions:
            question.page_list = [page for page in self.project.catalog.pages if question in page.elements]

        return questions


class IssueResource(models.Model):
    issue = models.ForeignKey(
        'Issue',
        on_delete=models.CASCADE,
        related_name='resources',
        verbose_name=_('Issue'),
        help_text=_('The issue for this issue resource.'),
    )
    integration = models.ForeignKey(
        'Integration',
        on_delete=models.CASCADE,
        related_name='resources',
        verbose_name=_('Integration'),
        help_text=_('The integration for this issue resource.'),
    )
    url = models.URLField(
        verbose_name=_('URL'),
        help_text=_('The URL of this issue resource.'),
    )

    class Meta:
        ordering = ('issue__project__title', 'issue')
        verbose_name = _('Issue resource')
        verbose_name_plural = _('Issue resources')

    def __str__(self):
        return f'{self.issue.project.title} / {self.issue} / {self.url}'
