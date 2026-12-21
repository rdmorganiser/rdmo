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
from rdmo.core.utils import get_file_size, markdown2html, remove_double_newlines, render_to_format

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


def get_answer_tree_verbose(include_answers=False, include_help=False):
    verbose = ('catalog', 'section', 'page', 'questionset', 'question', 'title')

    if include_answers:
        verbose = (*verbose, 'set', 'value')
    if include_help:
        verbose = (*verbose, 'help')

    return verbose


def compute_answers_document_nodes(project, snapshot, include_answers, include_help):
    if not project.catalog:
        return []
    elif include_answers:
        return flatten_answer_tree_data(
            project.get_answer_tree(
                snapshot=snapshot,
                verbose=get_answer_tree_verbose(include_answers=include_answers, include_help=include_help),
            )
        )
    else:
        return flatten_catalog_nodes(project.catalog, include_help)


def flatten_catalog_nodes(node, include_help=False):
    # compute flat list of nodes from model node tree, ordered by depth-first-traversal
    # fields follow `rdmo/projects/answers.py::compute_element_node` and `rdmo/projects/answers.py::get_verbose_fields`
    yield {
        'model': node._meta.label_lower,
        'title': markdown2html(getattr(node, 'title', '')),
        'text': markdown2html(getattr(node, 'text', '')),
        'help': markdown2html(getattr(node, 'help', '')) if include_help else '',
    }

    if hasattr(node, 'elements'):
        for child_node in node.elements:
            yield from flatten_catalog_nodes(child_node, include_help)


def flatten_answer_tree_data(node):
    # compute flat list of nodes from tree, ordered by depth-first-traversal
    if 'model' in node and ('show' not in node or node['show']):
        copy_fields = ('title', 'help', 'text', 'values', 'model')
        yield {
            **{field: node[field] for field in copy_fields if field in node},
        }

    # for catalog, section, valueset from page and questionset
    if 'elements' in node:
        for child_node in node['elements']:
            yield from flatten_answer_tree_data(child_node)

    # for page, questionset
    if 'sets' in node:
        for child_node in node['sets']:
            # add name to data for named collections
            if 'set_label' in child_node:
                yield {
                    'model': 'set',
                    'label': child_node['set_label'],
                    'name': child_node.get('set_name', ''),
                }
            yield from flatten_answer_tree_data(child_node)


def get_mimetype(response):
    # strip parameters like "; charset=utf-8" from the content type, since EmailMessage.attach
    # expects a bare mimetype and adds the charset of text attachments itself
    return response['Content-Type'].split(';')[0].strip()


def render_attachments(request, project, data):
    snapshot = data.get('attachments_snapshot')
    attachments_format = data.get('attachments_format')
    attachments = []

    if data['attachments_answers'] or data['attachments_views']:
        project.prefetch_catalog()

    if data['attachments_answers']:
        nodes = compute_answers_document_nodes(project, snapshot, include_answers=True, include_help=False)
        response = render_to_format(
            request,
            attachments_format,
            project.title,
            'projects/project_answers_export.html',
            {
                'project': project,
                'snapshot': snapshot,
                'answer_tree_nodes': nodes,
                'include_answers': True,
                'format': attachments_format,
                'resource_path': get_value_path(project, snapshot),
            },
        )
        attachments.append(
            (
                f'{project.title}-answers.{attachments_format}',
                response.content,
                get_mimetype(response),
            )
        )

    for view in data['attachments_views']:
        response = render_to_format(
            request,
            attachments_format,
            project.title,
            'projects/project_view_export.html',
            {
                'project': project,
                'snapshot': snapshot,
                'html': view.render(project, snapshot, export_format=attachments_format),
                'resource_path': get_value_path(project, snapshot),
            },
        )
        attachments.append(
            (
                f'{project.title}-{view.title}.{attachments_format}',
                response.content,
                get_mimetype(response),
            )
        )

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


def check_options(catalog, value):
    # loop over all values of a question and check if value.option matches the optionsets of the question
    for question in filter(lambda q: q.attribute == value.attribute, catalog.questions):
        question_options = [option.id for optionset in question.optionsets.all() for option in optionset.options.all()]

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
        'site': Site.objects.get_current(),
    }

    subject = render_to_string('projects/email/project_invite_subject.txt', context)
    message = render_to_string('projects/email/project_invite_message.txt', context)

    # send the email
    send_mail(subject, message, to=[invite.email])


def compute_set_prefix_from_set_value(set_value, value):
    set_prefix_length = len(set_value.set_prefix.split('|')) if set_value.set_prefix else 0
    return '|'.join(
        [
            str(set_value.set_index) if (index == set_prefix_length) else value
            for index, value in enumerate(value.set_prefix.split('|'))
        ]
    )


def get_contact_message(request, project):
    project_url = project.get_absolute_url()

    context = {
        'user': request.user,
        'site': Site.objects.get_current(),
        'project': project,
        'project_url': request.build_absolute_uri(project_url),
    }

    page = None
    page_id = request.GET.get('page')
    if page_id and project.catalog is not None:
        page = project.catalog.get_page(page_id)
        if page:
            context.update(
                {
                    'page': page,
                    'page_url': request.build_absolute_uri(f'{project_url}questionnaire/{page_id}/'),
                }
            )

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
                        collection_index=0,
                    )
                except ObjectDoesNotExist:
                    pass

    subject = render_to_string('projects/email/project_contact_subject.txt', context)
    message = render_to_string('projects/email/project_contact_message.txt', context)

    return {
        'subject': subject,
        'message': remove_double_newlines(message),
    }


def get_issue_send_content(request, issue):
    project = issue.project
    context = {
        'issue': issue,
        'project': project,
        'project_url': request.build_absolute_uri(project.get_absolute_url()),
        'site': Site.objects.get_current(),
        'site_url': request.build_absolute_uri(reverse('home')),
        'user': request.user,
    }

    return {
        'subject': render_to_string('projects/email/project_issue_send_subject.txt', context, request=request),
        'message': render_to_string('projects/email/project_issue_send_message.txt', context, request=request),
    }


def send_contact_message(request, subject, message):
    send_mail(
        subject,
        message,
        to=settings.PROJECT_CONTACT_RECIPIENTS,
        cc=[request.user.email],
        reply_to=[request.user.email],
    )


def get_project_fields():
    from rdmo.questions.models import Question

    if not settings.PROJECT_FIELDS:
        return {}

    questions_by_uri = {
        question.uri: question
        for question in Question.objects.filter(
            uri__in=settings.PROJECT_FIELDS.values(),
            attribute__isnull=False,
        )
        .select_related('attribute')
        .prefetch_related(
            'conditions',
            'optionsets__optionset_options__option',
            'optionsets__conditions',
        )
    }

    return {
        field: questions_by_uri[question_uri]
        for field, question_uri in settings.PROJECT_FIELDS.items()
        if question_uri in questions_by_uri
    }


def save_project_fields(project_fields, project, data):
    from .models import Value
    from .signals import value_created, value_deleted, value_updated

    for field, question in project_fields.items():
        if field not in data:
            continue

        values = Value.objects.filter(
            project=project,
            snapshot=None,
            attribute=question.attribute,
            set_prefix='',
            set_index=0,
            collection_index=0,
        )

        field_data = data[field]
        if field_data is None:
            for value in values:
                value.delete()
                value_deleted.send(sender=Value, instance=value)
            continue

        value = values.first() or Value(project=project, attribute=question.attribute)
        created = value.pk is None

        value.text = field_data.get('text') or ''
        value.option_id = field_data.get('option')
        value.external_id = field_data.get('external_id') or ''
        value.unit = field_data.get('unit') or ''
        value.value_type = question.value_type
        value.set_collection = False
        value.save()

        if created:
            value_created.send(sender=Value, instance=value)
        else:
            value_updated.send(sender=Value, instance=value)
