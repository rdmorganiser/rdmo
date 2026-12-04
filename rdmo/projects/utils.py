import logging
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.exceptions import ObjectDoesNotExist
from django.template.defaultfilters import filesizeformat
from django.template.loader import render_to_string
from django.urls import reverse

from rdmo.core.mail import send_mail
from rdmo.core.utils import get_file_size, remove_double_newlines, render_to_format
from rdmo.tasks.constants import TaskTypes
from rdmo.views.utils import ProjectWrapper

logger = logging.getLogger(__name__)


def get_value_path(project, snapshot=None):
    if snapshot is None:
        return Path('projects') / str(project.id) / 'values'
    else:
        return Path('projects') / str(project.id) / 'snapshots' / str(snapshot.id) / 'values'


def get_value_display(value, file_name, file):
    # like Value.value_and_unit, but with the information which is compared in the import preview
    # (see imports.utils.value_has_changed), the order is the same as in Value.value (option, file, text):
    # - values with an option or a text are shown like in Value.value_and_unit
    # - files are shown with their name and size, since the files are compared by their name and size
    #   (see imports.utils.file_has_changed), e.g. "data.csv (1.2 KB)"
    # - the external_id is appended in brackets, e.g. "Some label [ext-123]", unless it is already
    #   part of the display, or shown on its own, e.g. "[ext-123]", if there is nothing else to show
    if value.option is None and file:
        file_size = get_file_size(file)
        if file_size is None:
            display = file_name  # the file is missing in the storage
        else:
            display = f'{file_name} ({filesizeformat(file_size)})'

        display = f'{display} {value.unit}' if value.unit else display
    else:
        display = str(value.value_and_unit)

    if value.external_id and value.external_id not in display:
        display = f'{display} [{value.external_id}]' if display else f'[{value.external_id}]'

    return display


def render_attachments(request, project, data):
    snapshot = data.get('attachments_snapshot')
    attachments_format = data.get('attachments_format')
    attachments = []

    if data['attachments_answers'] or data['attachments_views']:
        project.prefetch_catalog()

    if data['attachments_answers']:
        response = render_to_format(
            request, attachments_format, project.title, 'projects/project_answers_export.html', {
                'project': project,
                'snapshot': snapshot,
                'project_wrapper': ProjectWrapper(project, snapshot)
            }
        )
        attachments.append((
            f'{project.title}-answers.{attachments_format}', response.content, response['Content-Type']
        ))

    for view in data['attachments_views']:
        response = render_to_format(
            request, attachments_format, project.title, 'projects/project_view_export.html', {
                'project': project,
                'snapshot': snapshot,
                'html': view.render(project, snapshot),
                'resource_path': get_value_path(project, snapshot)
            }
        )
        attachments.append((
            f'{project.title}-{view.title}.{attachments_format}', response.content, response['Content-Type']
        ))

    for value in data['attachments_files']:
        with value.file.open('rb') as file:
            attachments.append((value.file_name, file.read(), value.file_type))

    return attachments


def is_last_owner(project, user):
    # check if user is owner
    if user in project.owners:
        # check if the user is the last owner
        return project.owners.count() <= 1
    else:
        return False


def compute_value_maps(values):
    attribute_values_map = defaultdict(list)
    attribute_sets_map = defaultdict(set)
    attribute_set_values_map = defaultdict(list)

    for value in values:
        attribute_values_map[value.attribute_id].append(value)
        attribute_sets_map[value.attribute_id].add((value.set_prefix, value.set_index))
        attribute_set_values_map[(value.attribute_id, value.set_prefix, value.set_index)].append(value)

    return attribute_values_map, attribute_sets_map, attribute_set_values_map


def check_conditions(conditions, attribute_values_map, set_prefix=None, set_index=None, resolved_conditions=None):
    if not conditions:
        return True

    if resolved_conditions is None:
        resolved_conditions = {}

    for condition in conditions:
        condition_key = (condition.id, set_prefix, set_index)

        if condition_key not in resolved_conditions:
            values = attribute_values_map.get(condition.source_id, ())
            resolved_conditions[condition_key] = condition.resolve(values, set_prefix, set_index)

        if resolved_conditions[condition_key]:
            return True

    return False


def prepare_list_issues(project, issues):
    # collect the prefetched task conditions and the attributes needed for resolution and dates
    tasks = {issue.task_id: issue.task for issue in issues}
    conditions_by_task = {task_id: list(task.conditions.all()) for task_id, task in tasks.items()}
    resolution_source_ids = {
        condition.source_id
        for task_id, task in tasks.items() if task.task_type == TaskTypes.TASK
        for condition in conditions_by_task[task_id]
    }
    date_attribute_ids = {
        attribute_id for task in tasks.values() for attribute_id in (task.start_attribute_id, task.end_attribute_id)
    }
    value_attribute_ids = (resolution_source_ids | date_attribute_ids) - {None}
    attribute_values_map = {}
    if value_attribute_ids:
        # keep the default value ordering for positional date pairing
        values = project.values.filter(snapshot=None, attribute_id__in=value_attribute_ids)
        attribute_values_map, _, _ = compute_value_maps(values.select_related('option'))

    # all task types can link to questions, including conditions with a null source
    question_sources_by_task = {
        task_id: frozenset(condition.source_id for condition in conditions)
        for task_id, conditions in conditions_by_task.items()
    }
    questions_by_sources = compute_list_questions(project, set(question_sources_by_task.values()))

    # reuse condition results across issues and populate the fields read by the list serializer
    resolved_conditions = {}
    for issue in issues:
        task = issue.task
        conditions = conditions_by_task[task.id]
        issue.prepared_resolve = task.task_type != TaskTypes.TASK or (
            bool(conditions) and check_conditions(conditions, attribute_values_map,
                                                  resolved_conditions=resolved_conditions)
        )
        issue.prepared_dates = issue.compute_dates(
            attribute_values_map.get(task.start_attribute_id, ()),
            attribute_values_map.get(task.end_attribute_id, ()),
        )
        issue.prepared_questions = questions_by_sources.get(question_sources_by_task[task.id], ())


def compute_list_questions(project, source_sets):
    question_source_ids = set().union(*source_sets)
    if not question_source_ids or project.catalog is None:
        return {}

    # A future catalog traversal shared with AnswerTree could yield these placements before
    # visibility checks and answer-set expansion. Issues also link to questions under hidden
    # elements and unanswered collections, once per catalog placement.
    catalog = project.catalog
    catalog.prefetch_elements()
    pages_by_question = defaultdict(list)
    for page in catalog.pages:
        # Only direct questions count, once for each occurrence of the page in the catalog.
        for question_id in {link.question_id for link in page.page_questions.all()}:
            pages_by_question[question_id].append(page)

    questions_by_attribute = defaultdict(list)
    for index, question in enumerate(catalog.questions):
        if question.attribute_id in question_source_ids:
            question.page_list = pages_by_question.get(question.id, [])
            questions_by_attribute[question.attribute_id].append((index, question))

    # restore catalog order after gathering matches from different attributes
    questions_by_sources = {}
    for source_ids in source_sets:
        question_occurrences = []
        for source_id in source_ids:
            question_occurrences.extend(questions_by_attribute.get(source_id, ()))
        question_occurrences.sort(key=lambda occurrence: occurrence[0])
        questions_by_sources[source_ids] = [question for _, question in question_occurrences]

    return questions_by_sources


def check_options(catalog, value):
    # loop over all values of a question and check if value.option matches the optionsets of the question
    for question in filter(lambda q: q.attribute == value.attribute, catalog.questions):
        question_options = [
            option.id
            for optionset in question.optionsets.all()
            for option in optionset.options.all()
        ]

        # fail if question requires an option but value has none
        if question_options and value.option is None:
            return False

        # fail if the value's option is not allowed for this question
        if value.option is not None and value.option.id not in question_options:
            return False

    return True


def get_invite_email_project_path(request, invite):
    project_invite_path = reverse('project_join', args=[invite.token])

    if settings.PROJECT_INVITE_USE_PROJECT_SITE:
        return f'{request.scheme}://{invite.project.site.domain}{project_invite_path}'

    elif settings.MULTISITE and invite.user is not None:
        current_site = Site.objects.get_current()

        if not invite.user.role.member.filter(id=current_site.id).exists():
            # take users first site
            user_first_site = invite.user.role.member.first()
            if user_first_site:
                return f'{request.scheme}://{user_first_site.domain}{project_invite_path}'

    return request.build_absolute_uri(project_invite_path)


def send_invite_email(request, invite):
    context = {
        'invite_url': get_invite_email_project_path(request, invite),
        'invite_user': invite.user,
        'invite_email': invite.email,
        'project': invite.project,
        'user': request.user,
        'site': Site.objects.get_current()
    }

    subject = render_to_string('projects/email/project_invite_subject.txt', context)
    message = render_to_string('projects/email/project_invite_message.txt', context)

    # send the email
    send_mail(subject, message, to=[invite.email])


def compute_set_prefix_from_set_value(set_value, value):
    set_prefix_length = len(set_value.set_prefix.split('|')) if set_value.set_prefix else 0
    return '|'.join([
        str(set_value.set_index) if (index == set_prefix_length) else value
        for index, value in enumerate(value.set_prefix.split('|'))
    ])


def get_contact_message(request, project):
    project_url = project.get_absolute_url()

    context = {
        'user': request.user,
        'site': Site.objects.get_current(),
        'project': project,
        'project_url': request.build_absolute_uri(project_url)
    }

    page = None
    page_id = request.GET.get('page')
    if page_id and project.catalog is not None:
        page = project.catalog.get_page(page_id)
        if page:
            context.update({
                'page': page,
                'page_url': request.build_absolute_uri(f'{project_url}interview/{page_id}/')
            })

    questionset_id = request.GET.get('questionset')
    if questionset_id and project.catalog is not None:
        context['questionset'] = project.catalog.get_questionset(questionset_id)

    question_id = request.GET.get('question')
    if question_id and project.catalog is not None:
        context['question'] = project.catalog.get_question(question_id)

    value_ids = request.GET.getlist('values')
    if value_ids:
        values = project.values.filter(snapshot=None).filter(id__in=value_ids)
        context['values'] = values

        if page_id and page and page.is_collection and page.attribute is not None:
            value = values.filter(set_prefix='').first()
            if value:
                try:
                    context['set_value'] = project.values.filter(snapshot=None).get(
                        attribute=page.attribute,
                        set_prefix='',
                        set_index=value.set_index,
                        collection_index=0
                    )
                except ObjectDoesNotExist:
                    pass

    subject = render_to_string('projects/email/project_contact_subject.txt', context)
    message = render_to_string('projects/email/project_contact_message.txt', context)

    return {
        'subject': subject,
        'message': remove_double_newlines(message)
    }


def get_issue_send_content(request, issue):
    project = issue.project
    context = {
        'issue': issue,
        'project': project,
        'project_url': request.build_absolute_uri(project.get_absolute_url()),
        'site': Site.objects.get_current(),
        'site_url': request.build_absolute_uri(reverse('home')),
        'user': request.user
    }

    return {
        'subject': render_to_string('projects/issue_send_subject.txt', context, request=request),
        'message': render_to_string('projects/issue_send_message.txt', context, request=request)
    }


def send_contact_message(request, subject, message):
    send_mail(subject, message,
              to=settings.PROJECT_CONTACT_RECIPIENTS,
              cc=[request.user.email], reply_to=[request.user.email])
