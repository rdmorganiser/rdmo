import logging
import mimetypes
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.exceptions import ObjectDoesNotExist
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.timezone import now

from rdmo.core.mail import send_mail
from rdmo.core.plugins import get_plugins
from rdmo.core.utils import markdown2html, remove_double_newlines, render_to_format

logger = logging.getLogger(__name__)


def get_value_path(project, snapshot=None):
    if snapshot is None:
        return Path('projects') / str(project.id) / 'values'
    else:
        return Path('projects') / str(project.id) / 'snapshots' / str(snapshot.id) / 'values'


def get_answer_tree_verbose(include_answers=False, include_help=False):
    verbose = ('catalog', 'section', 'page', 'questionset', 'question')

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
            project.get_answer_tree(snapshot=snapshot,
                verbose=get_answer_tree_verbose(include_answers=include_answers, include_help=include_help)))
    else:
        return flatten_catalog_nodes(project.catalog, include_help)


def flatten_catalog_nodes(node, include_help=False):
    # compute flat list of nodes from model node tree, ordered by depth-first-traversal
    # fields follow `rdmo/projects/answers.py::compute_element_node` and `rdmo/projects/answers.py::get_verbose_fields`
    yield {
        'model': node._meta.label_lower,
        'title': markdown2html(getattr(node,'short_title', '')) or markdown2html(getattr(node,'title', '')),
        'text': markdown2html(getattr(node,'text', '')),
        'help': markdown2html(getattr(node,'help', '')) if include_help else '',
    }

    if hasattr(node, "elements"):
        for child_node in node.elements:
            yield from flatten_catalog_nodes(child_node, include_help)


def flatten_answer_tree_data(node, prefix=''):
    # compute flat list of nodes from tree, ordered by depth-first-traversal
    if 'model' in node and ('show' not in node or node['show']):
        copy_fields = ('title', 'help', 'text', 'values', 'model')
        yield {
            'prefix': prefix,
            **{field: node[field] for field in copy_fields if field in node}
        }

    # for catalog, section, valueset from page and questionset
    if 'elements' in node:
        for child_node in node['elements']:
            yield from flatten_answer_tree_data(child_node, prefix)

    # for page, questionset
    if 'sets' in node:
        for child_node in node['sets']:
            # add name to data for named collections
            if 'set_name' in child_node:
                yield from flatten_answer_tree_data(child_node, prefix=f"[{child_node['set_name']}] {prefix}")
            else:
                yield from flatten_answer_tree_data(child_node, prefix)


def render_attachments(request, project, data):
    snapshot = data.get('attachments_snapshot')
    attachments_format = data.get('attachments_format')
    attachments = []

    if data['attachments_answers'] or data['attachments_views']:
        project.prefetch_catalog()

    if data['attachments_answers']:
        nodes = compute_answers_document_nodes(project, snapshot, include_answers=True, include_help=False),
        response = render_to_format(
            request, attachments_format, project.title, 'projects/project_answers_export.html', {
                'project': project,
                'snapshot': snapshot,
                'answer_tree_nodes': nodes,
                'include_answers': True,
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


def copy_project(instance, site, owners):
    from .models import Membership, Project, Value  # to prevent circular inclusion

    timestamp = now()

    tasks = instance.tasks.all()
    views = instance.views.all()

    values = instance.values.filter(snapshot=None)
    snapshots = {
        snapshot: instance.values.filter(snapshot=snapshot)
        for snapshot in instance.snapshots.all()
    }

    # a completely new project instance needs to be created in order for mptt to work
    project = Project.objects.create(
        parent=instance.parent,
        site=site,
        title=instance.title,
        description=instance.description,
        catalog=instance.catalog,
        created=timestamp
    )

    # save project tasks
    for task in tasks:
        project.tasks.add(task)

    # save project views
    for view in views:
        project.views.add(view)

    # save current project values
    project_values = []
    for value in values:
        value.id = None
        value.project = project
        value.updated = timestamp

        if value.file:
            # file values cannot be bulk created since we need their id and only postgres provides that (reliably)
            # https://docs.djangoproject.com/en/4.2/ref/models/querysets/#bulk-create
            value.save()
            value.copy_file(value.file_name, value.file)
        else:
            project_values.append(value)

    # insert the new values using bulk_create
    Value.objects.bulk_create(project_values)

    # save project snapshots
    for snapshot, snapshot_values in snapshots.items():
        snapshot.id = None
        snapshot.project = project
        snapshot.save(copy_values=False)

        project_snapshot_values = []
        for value in snapshot_values:
            value.id = None
            value.project = project
            value.snapshot = snapshot
            value.updated = timestamp

            if value.file:
                value.save()
                value.copy_file(value.file_name, value.file)
            else:
                project_snapshot_values.append(value)

        # insert the new snapshot values using bulk_create
        Value.objects.bulk_create(project_snapshot_values)

    for owner in owners:
        membership = Membership(project=project, user=owner, role='owner')
        membership.save()

    return project


def save_import_values(project, values, checked):
    for value in values:
        if value.attribute:
            value_key = f'{value.attribute.uri}[{value.set_prefix}][{value.set_index}][{value.collection_index}]'

            if value_key in checked:
                current_value = value.current
                if current_value is None:
                    # assert that this is a new value
                    assert value.pk is None

                    value.project = project
                    value.save()

                    if value.file:
                        value.copy_file(value.file_name, value.file)
                    else:
                        try:
                            name = value.file_import.get('name')
                            file = value.file_import.get('file')
                            value.file.save(name, file)
                        except AttributeError:
                            pass

                else:
                    # make sure we have the correct value
                    assert current_value.snapshot is None
                    assert current_value.attribute == value.attribute
                    assert current_value.set_prefix == value.set_prefix
                    assert current_value.set_index == value.set_index
                    assert current_value.collection_index == value.collection_index

                    # assert that this is an new value
                    assert current_value.pk is not None

                    current_value.text = value.text
                    current_value.option = value.option
                    current_value.value_type = value.value_type
                    current_value.unit = value.unit
                    current_value.save()

                    if value.file:
                        current_value.file.delete()
                        current_value.copy_file(value.file_name, value.file)
                    else:
                        try:
                            name = value.file_import.get('name')
                            file = value.file_import.get('file')
                            current_value.file.delete()
                            current_value.file.save(name, file)
                        except AttributeError:
                            pass


def save_import_snapshot_values(project, snapshots, checked):
    for snapshot in snapshots:
        # assert that this is a new snapshot
        assert snapshot.pk is None

        snapshot.project = project
        snapshot.save(copy_values=False)

        for value in snapshot.snapshot_values:
            if value.attribute:
                value_key = f"{value.attribute.uri}[{snapshot.snapshot_index}][{value.set_prefix}][{value.set_index}][{value.collection_index}]" # noqa: E501

                if value_key in checked:
                    # assert that this is a new value
                    assert value.pk is None

                    value.project = project
                    value.snapshot = snapshot
                    value.save()

                    if value.file:
                        value.copy_file(value.file_name, value.file)
                    else:
                        try:
                            name = value.file_import.get('name')
                            file = value.file_import.get('file')
                            value.file.save(name, file)
                        except AttributeError:
                            pass


def save_import_tasks(project, tasks):
    for task in tasks:
        project.tasks.add(task)


def save_import_views(project, views):
    for view in views:
        project.views.add(view)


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


def get_upload_accept():
    accept = defaultdict(set)
    for import_plugin in get_plugins('PROJECT_IMPORTS').values():
        if isinstance(import_plugin.accept, dict):
            for mime_type, suffixes in import_plugin.accept.items():
                accept[mime_type].update(suffixes)

        elif isinstance(import_plugin.accept, str):
            # legacy fallback for pre 2.3.0 RDMO, e.g. `accept = '.xml'`
            suffix = import_plugin.accept
            mime_type, _encoding = mimetypes.guess_type(f'example{suffix}')
            if mime_type:
                accept[mime_type].update([suffix])

        elif import_plugin.upload is True:
            # if one of the plugins does not have the accept field, but is marked as upload plugin
            # all file types are allowed
            return {}

    return accept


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
