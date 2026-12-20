from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy


class TaskTypes(models.TextChoices):
    TASK = 'task', _('Task')
    RECOMMENDATION = 'recommendation', _('Recommendation')
    STEP = 'step', pgettext_lazy('task type', 'Step')
    GUIDANCE = 'guidance', _('Guidance')


class TaskAreas(models.TextChoices):
    QUESTIONNAIRE = 'questionnaire', _('Questionnaire')
    DOCUMENTS = 'documents', _('Documents')
    SNAPSHOTS = 'snapshots', _('Snapshots')
    INFORMATION = 'information', _('Information')
    MEMBERS = 'members', _('Members')
