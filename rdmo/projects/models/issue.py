from datetime import date, timedelta
from itertools import zip_longest

from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from rdmo.tasks.constants import TaskTypes
from rdmo.tasks.models import Task

from ..managers import IssueManager
from ..utils import compute_value_maps


class Issue(models.Model):

    ISSUE_STATUS_OPEN = 'open'
    ISSUE_STATUS_IN_PROGRESS = 'in_progress'
    ISSUE_STATUS_CLOSED = 'closed'
    ISSUE_STATUS_CHOICES = (
        (ISSUE_STATUS_OPEN, _('open')),
        (ISSUE_STATUS_IN_PROGRESS, _('in progress')),
        (ISSUE_STATUS_CLOSED, _('closed'))
    )

    project = models.ForeignKey(
        'Project', on_delete=models.CASCADE, related_name='issues',
        verbose_name=_('Project'),
        help_text=_('The project for this issue.')
    )
    task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name='issues',
        verbose_name=_('Task'),
        help_text=_('The task for this issue.')
    )
    status = models.CharField(
        max_length=12, choices=ISSUE_STATUS_CHOICES, default=ISSUE_STATUS_OPEN,
        verbose_name=_('Status'),
        help_text=_('The status for this issue.')
    )

    objects = IssueManager()
    class Meta:
        ordering = ('project__title', 'task__uri')
        verbose_name = _('Issue')
        verbose_name_plural = _('Issues')

    def __str__(self):
        return f'{self.project.title} / {self.task} / {self.status}'

    def get_absolute_url(self):
        return reverse('project', kwargs={'pk': self.project.pk})

    @property
    def resolve(self):
        return self.compute_resolve()

    def compute_resolve(self, attribute_values_map=None):
        if self.task.task_type != TaskTypes.TASK:
            return True

        # an ordinary task needs at least one matching condition to resolve
        conditions = list(self.task.conditions.all())
        if not conditions:
            return False

        if attribute_values_map is None:
            source_ids = {condition.source_id for condition in conditions} - {None}
            values = self.project.values.filter(snapshot=None, attribute_id__in=source_ids).select_related('option')
            attribute_values_map, _, _ = compute_value_maps(values)

        return any(
            condition.resolve(attribute_values_map.get(condition.source_id, ()))
            for condition in conditions
        )

    @property
    def dates(self):
        values = self.project.values.filter(snapshot=None)
        start_attribute_id = self.task.start_attribute_id
        end_attribute_id = self.task.end_attribute_id
        start_values = values.filter(attribute_id=start_attribute_id) if start_attribute_id is not None else ()
        end_values = values.filter(attribute_id=end_attribute_id) if end_attribute_id is not None else ()
        return self.compute_dates(start_values, end_values)

    def compute_dates(self, start_values, end_values):
        days_before = timedelta(self.task.days_before) if self.task.days_before else timedelta()
        days_after = timedelta(self.task.days_after) if self.task.days_after else timedelta()

        dates = []
        for start_value, end_value in zip_longest(start_values, end_values):
            start_date = start_value.value if start_value is not None else None
            end_date = end_value.value if end_value is not None else None
            has_start_date = isinstance(start_date, date)
            has_end_date = isinstance(end_date, date)

            if has_start_date and has_end_date:
                dates.append({
                    'start_date': start_date - days_before,
                    'end_date': end_date + days_after,
                })
            elif has_start_date:
                dates.append({
                    'start_date': start_date - days_before + days_after,
                })
            elif has_end_date:
                dates.append({
                    'end_date': end_date - days_before + days_after,
                })

        return dates

    @property
    def questions(self):
        catalog = self.project.catalog
        if catalog is None:
            return []

        # collect all source_ids from all conditions of the task of this issue
        source_ids = {condition.source_id for condition in self.task.conditions.all()}
        if not source_ids:
            return []

        # prefetch the catalog and filter all questions for the source_ids and all pages for those questions
        catalog.prefetch_elements()
        questions = [question for question in catalog.questions if question.attribute_id in source_ids]
        for question in questions:
            question.page_list = [page for page in catalog.pages if question in page.elements]

        return questions


class IssueResource(models.Model):

    issue = models.ForeignKey(
        'Issue', on_delete=models.CASCADE, related_name='resources',
        verbose_name=_('Issue'),
        help_text=_('The issue for this issue resource.')
    )
    integration = models.ForeignKey(
        'Integration', on_delete=models.CASCADE, related_name='resources',
        verbose_name=_('Integration'),
        help_text=_('The integration for this issue resource.')
    )
    url = models.URLField(
        verbose_name=_('URL'),
        help_text=_('The URL of this issue resource.')
    )

    class Meta:
        ordering = ('issue__project__title', 'issue')
        verbose_name = _('Issue resource')
        verbose_name_plural = _('Issue resources')

    def __str__(self):
        return f'{self.issue.project.title} / {self.issue} / {self.url}'
