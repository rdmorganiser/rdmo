import hashlib
import re
from pathlib import Path

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import Http404
from django.utils.dateparse import parse_datetime
from django.utils.html import format_html
from django.utils.text import capfirst
from django.utils.timezone import is_naive, make_aware
from django.utils.translation import gettext_lazy as _

from rest_framework.exceptions import MethodNotAllowed, ValidationError

from rdmo.core.constants import VALUE_TYPE_CHOICES, VALUE_TYPE_TEXT
from rdmo.core.imports import handle_uploaded_file
from rdmo.core.plugins import get_plugin, get_plugins
from rdmo.core.utils import get_file_size, human2bytes
from rdmo.questions.models import Question

from ..models import Membership, Project, Snapshot, Value
from ..progress import compute_progress
from ..validators import ValueTypeValidator


def handle_import(request, plugin_key, current_project=None):
    plugin = get_plugin('PROJECT_IMPORTS', plugin_key, request=request, current_project=current_project)
    if plugin is None:
        raise Http404

    if not (plugin.create if current_project is None else plugin.update):
        raise Http404

    if request.method in ('GET', 'HEAD'):
        if not plugin.implements('render'):
            raise Http404

        return plugin.render()
    elif request.method == 'POST':
        if not plugin.implements('submit'):
            raise Http404

        return plugin.submit()
    else:
        raise MethodNotAllowed(request.method)


def handle_upload(request, current_project=None):
    if request.method != 'POST':
        raise MethodNotAllowed(request.method)

    try:
        uploaded_file = request.FILES['uploaded_file']
    except KeyError as e:
        raise ValidationError({'uploaded_file': [_('This field may not be blank.')]}) from e

    max_size = human2bytes(settings.PROJECT_IMPORT_MAX_SIZE)
    if get_file_size(uploaded_file, default=0) > max_size:
        raise ValidationError(
            {
                'uploaded_file': [
                    _('The file exceeds the maximum size of %s.') % settings.PROJECT_IMPORT_MAX_SIZE,
                ]
            }
        )

    tmp_file_name = handle_uploaded_file(uploaded_file)

    try:
        plugin = find_import_plugin(request, uploaded_file.name, tmp_file_name, current_project)
        if plugin is None:
            raise ValidationError({'uploaded_file': [_('Files of this type cannot be imported.')]})

        return plugin.upload()
    except Exception:
        Path(tmp_file_name).unlink(missing_ok=True)
        raise


def find_import_plugin(request, file_name, tmp_file_name, current_project=None):
    plugins = get_plugins(
        'PROJECT_IMPORTS',
        request=request,
        current_project=current_project,
        file_name=file_name,
        tmp_file_name=tmp_file_name,
    )
    for plugin in plugins.values():
        if (
            plugin.implements('upload')
            and (plugin.create if current_project is None else plugin.update)
            and plugin.implements('check')
            and plugin.check()
        ):
            return plugin


def get_imports(request=None, current_project=None):
    return {
        key: {
            'label': plugin.label,
            'description': plugin.description,
            'create': plugin.create,
            'update': plugin.update,
            'upload': plugin.implements('upload'),
            'accept': plugin.accept,
            'execute_script_tags': plugin.execute_script_tags,
        }
        for key, plugin in get_plugins('PROJECT_IMPORTS', request=request, current_project=current_project).items()
    }


def get_import_token(*parts):
    # identifies the preview of an import, without exposing the parts (e.g. the path of an uploaded file)
    return hashlib.sha256(' '.join(str(part) for part in parts).encode()).hexdigest()


def get_datetime(text):
    value = parse_datetime(text) if text else None  # raises a ValueError for well formatted, but invalid dates
    if value is None:
        raise ValueError(f'"{text}" is not a valid datetime.')

    if settings.USE_TZ and is_naive(value):
        value = make_aware(value)

    return value


def get_set_prefix(text):
    if not text:
        return ''

    if not re.fullmatch(r'[0-9]+(\|[0-9]+)*', text):
        raise ValueError(f'"{text}" is not a valid set prefix.')

    if len(text) > Value._meta.get_field('set_prefix').max_length:
        raise ValueError(f'"{text}" is too long for a set prefix.')

    return text


def get_value_type(text):
    if not text:
        return VALUE_TYPE_TEXT

    if text not in dict(VALUE_TYPE_CHOICES):
        raise ValueError(f'"{text}" is not a valid value type.')

    return text


def fetch_labels(project):
    questions_by_attribute = {}
    parents_by_question = {}
    pages_by_question = {}
    pages_by_attribute = {}

    # without a catalog, there are no questions and sets, but the values still get a label
    if project.catalog is not None:
        project.catalog.prefetch_elements()

        for question in project.catalog.questions:
            if question.attribute_id is not None:
                questions_by_attribute.setdefault(question.attribute_id, question)

        for parent in [*project.catalog.pages, *project.catalog.questionsets]:
            for element in parent.elements:
                if isinstance(element, Question):
                    parents_by_question.setdefault(element.id, parent)

        for page in project.catalog.pages:
            if page.is_collection:
                if page.attribute_id is not None:
                    pages_by_attribute.setdefault(page.attribute_id, page)

                for descendant in page.descendants:
                    if isinstance(descendant, Question):
                        pages_by_question.setdefault(descendant.id, page)

    # add the label (as html) to each (unsaved) value of the project and of the snapshots
    for values in [project._values, *[snapshot._values for snapshot in project._snapshots]]:
        # the texts of the values, which can be the id of a set, by their attribute and set_index
        ids_by_set = {
            (value.attribute_id, value.set_index): value.text
            for value in values
            if value.attribute_id is not None and value.set_prefix == '' and value.text
        }

        for value in values:
            value._label = get_label(
                value,
                questions_by_attribute,
                parents_by_question,
                pages_by_question,
                pages_by_attribute,
                ids_by_set,
            )


def get_label(value, questions_by_attribute, parents_by_question, pages_by_question, pages_by_attribute, ids_by_set):
    question = questions_by_attribute.get(value.attribute_id)

    if question is not None:
        question_label = get_question_label(question, parents_by_question)
        set_id = get_set_id(value, question, pages_by_question, ids_by_set)
        set_name = get_set_name(value, question, pages_by_question, pages_by_attribute)
        position = []

        # the set of the value, named after its page, e.g. "Dataset: Dataset A"
        if set_id:
            position.append(f'{capfirst(set_name) or _("Set")}: {set_id}')

        # the index of the value in a collection, named after its question, e.g. "Keyword: 2"
        if question.is_collection:
            position.append(f'{capfirst(question.verbose_name) or _("Item")}: {value.collection_index + 1}')

        if position:
            return format_html('{}<span class="text-secondary">({})</span>', question_label, ', '.join(position))
        else:
            return question_label

    elif is_set_id(value, question, pages_by_attribute):
        set_name = get_set_name(value, question, pages_by_question, pages_by_attribute)
        return format_html('<i>{}</i>', _('%s title') % capfirst(set_name) if set_name else _('Set title'))

    else:
        return format_html('<i class="bi bi-ban"></i><i>{}</i>', _('Not available in this catalogue.'))


def get_question_label(question, parents_by_question):
    if question.text:
        return format_html('{}', question.text)

    # questions without a text are named after their page or questionset, e.g. "Unnamed question from Dataset"
    parent = parents_by_question.get(question.id)
    if parent is not None and parent.title:
        return format_html('<i>{}</i>', _('Unnamed question from %s') % parent.title)
    else:
        return format_html('<i>{}</i>', _('Unnamed question'))


def is_set_id(value, question, pages_by_attribute):
    # the value contains the id of a set
    return question is None and value.set_prefix == '' and value.attribute_id in pages_by_attribute


def get_set_name(value, question, pages_by_question, pages_by_attribute):
    # the name of the set is the verbose name of its page, e.g. "Dataset"
    if question is not None:
        page = pages_by_question.get(question.id)
    elif is_set_id(value, question, pages_by_attribute):
        page = pages_by_attribute[value.attribute_id]
    else:
        page = None

    return (page.verbose_name or None) if page else None


def get_set_id(value, question, pages_by_question, ids_by_set):
    if question is None:
        return None

    page = pages_by_question.get(question.id)
    if page is None:
        return None

    # the index of the set of the page is the first part of the set_prefix for values in
    # questionsets of the page, or the set_index for values directly in the page
    set_index = int(value.set_prefix.split('|')[0]) if value.set_prefix else value.set_index

    # the id of the set is the text of the value for the attribute of the page, like in the questionnaire,
    # without such a value (or without an attribute for the page), the sets are numbered
    return ids_by_set.get((page.attribute_id, set_index)) or f'#{set_index + 1}'


def fetch_current_project(project, current_project):
    if current_project is None:
        # without a current project, the project, the snapshots and the values are compared to empty ones
        project._changed = get_project_changes(project)
        for value in project._values:
            value._changed = value_has_changed(value)
        for snapshot in project._snapshots:
            snapshot._changed = get_snapshot_changes(snapshot)
            for value in snapshot._values:
                value._changed = value_has_changed(value)
        return

    # add the current project to the (unsaved) project, and the current values to its values
    project._current = current_project
    project._changed = get_project_changes(project, current_project)
    fetch_current_values(project._values, current_project)
    fetch_current_snapshots(project._snapshots, current_project)


def fetch_current_snapshots(snapshots, current_project):
    # match the snapshots by their index, which counts from the oldest snapshot
    current_snapshots = list(current_project.snapshots.order_by('created'))

    # add the matching current snapshot to each (unsaved) snapshot, or None if there is no such snapshot
    # (it will be created as a new snapshot), and the current values of this snapshot to its values
    for snapshot in snapshots:
        if snapshot._index < len(current_snapshots):
            current_snapshot = current_snapshots[snapshot._index]
            snapshot._current = current_snapshot
            snapshot._changed = get_snapshot_changes(snapshot, current_snapshot)
            fetch_current_values(snapshot._values, current_project, snapshot=current_snapshot)
        else:
            snapshot._current = None
            snapshot._changed = get_snapshot_changes(snapshot)
            for value in snapshot._values:
                value._changed = value_has_changed(value)


def fetch_current_values(values, current_project, snapshot=None):
    # map the values of the current project to their attribute/set_prefix/set_index/collection_index
    current_values = {
        (value.attribute_id, value.set_prefix, value.set_index, value.collection_index): value
        for value in current_project.values.filter(snapshot=snapshot).select_related('attribute', 'option')
    }

    # add the matching current value to each (unsaved) value, or None if there is no such value,
    # and if the value would change the current value
    for value in values:
        if value.attribute_id is not None:
            value._current = current_values.get(
                (value.attribute_id, value.set_prefix, value.set_index, value.collection_index),
            )
        value._changed = value_has_changed(value, getattr(value, '_current', None))


def get_project_changes(import_project, current_project=None):
    return {
        'title': field_has_changed(import_project.title, getattr(current_project, 'title', None)),
        'description': field_has_changed(import_project.description, getattr(current_project, 'description', None)),
        'catalog': field_has_changed(import_project.catalog_id, getattr(current_project, 'catalog_id', None)),
    }


def get_snapshot_changes(import_snapshot, current_snapshot=None):
    return {
        'title': field_has_changed(import_snapshot.title, getattr(current_snapshot, 'title', None)),
        'description': field_has_changed(import_snapshot.description, getattr(current_snapshot, 'description', None)),
    }


def field_has_changed(import_field, current_field=None):
    return (import_field or '') != (current_field or '')


def value_has_changed(import_value, current_value=None):
    # without a current value, the value is changed if it is not empty, note that the imported
    # (unsaved) values store their file in import_value._file and not in import_value.file
    if current_value is None:
        return bool(
            import_value.text
            or import_value.option_id
            or import_value.external_id
            or getattr(import_value, '_file', None),
        )

    # the plugins might set None instead of an empty string, e.g. for missing nodes in the xml
    return (
        any(
            (getattr(import_value, field) or '') != (getattr(current_value, field) or '')
            for field in ('text', 'external_id', 'value_type', 'unit')
        )
        or import_value.option_id != current_value.option_id
        or import_value.disabled != current_value.disabled
        or file_has_changed(import_value, current_value)
    )


def file_has_changed(import_value, current_value):
    # without an imported file, the file of the current value is kept (see save_value)
    import_file = getattr(import_value, '_file', None)
    if not import_file:
        return False

    if not current_value.file:
        return True

    # the files are only compared by their name and size, the name is cleaned like when the file is saved
    current_size = get_file_size(current_value.file)
    if current_size is None:
        return True  # the current file is missing in the storage

    import_file_name = getattr(import_value, '_file_name', None) or ''
    valid_file_name = current_value.file.storage.get_valid_name(import_file_name)
    return valid_file_name != current_value.file_name or get_file_size(import_file, default=0) != current_size


def is_included(include, field):
    return include is None or field in include


def validate_project(import_project, current_project=None, include=None):
    # validates the project as it would be saved by save_project with the same arguments, the errors
    # are added to the imported instances, returns True if the project is valid
    if include is not None:
        include = set(include)

    import_project._errors = getattr(import_project, '_errors', {})

    # errors which were added by the plugin make the project invalid, if their field is included
    valid = not any(
        messages and (key == 'non_field_errors' or is_included(include, key))
        for key, messages in import_project._errors.items()
    )

    # the project needs a title, either imported or from the current project
    title = import_project.title if is_included(include, 'title') else getattr(current_project, 'title', '')
    if not title:
        import_project._errors.setdefault('title', []).append(_('The project needs a title.'))
        valid = False

    # the project needs a catalog, either imported or from the current project
    catalog = import_project.catalog if is_included(include, 'catalog') else getattr(current_project, 'catalog', None)
    if catalog is None:
        import_project._errors.setdefault('catalog', []).append(_('The project needs a catalogue.'))
        valid = False

    # the file size of the project after the import, only the values of the project count for the quota
    file_size = current_project.file_size if current_project else 0

    values = getattr(import_project, '_values', [])
    for index, import_value in enumerate(values):
        if is_included(include, f'values.{index}'):
            valid = validate_value(import_value) and valid

            import_file = getattr(import_value, '_file', None)
            if import_value.attribute is not None and import_file:
                file_size += get_file_size(import_file, default=0)

                # the file of the current value is replaced
                current_value = getattr(import_value, '_current', None)
                if current_value is not None:
                    file_size -= get_file_size(current_value.file, default=0)

    snapshots = getattr(import_project, '_snapshots', [])
    for index, import_snapshot in enumerate(snapshots):
        valid = validate_snapshot(import_snapshot, f'snapshots.{index}', include) and valid

    if file_size > human2bytes(settings.PROJECT_FILE_QUOTA):
        import_project._errors.setdefault('non_field_errors', []).append(
            _('The file quota for this project would be exceeded.'),
        )
        valid = False

    return valid


def validate_snapshot(import_snapshot, field, include=None):
    current_snapshot = getattr(import_snapshot, '_current', None)

    # a new snapshot is only created, if at least one of its fields is included (see save_snapshot)
    if (
        current_snapshot is None
        and include is not None
        and not any(included_field.startswith(f'{field}.') for included_field in include)
    ):
        return True

    import_snapshot._errors = getattr(import_snapshot, '_errors', {})

    # errors which were added by the plugin make the snapshot invalid, if their field is included
    valid = not any(
        messages and (key == 'non_field_errors' or is_included(include, f'{field}.{key}'))
        for key, messages in import_snapshot._errors.items()
    )

    # the snapshot needs a title, either imported or from the current snapshot
    title = import_snapshot.title if is_included(include, f'{field}.title') else getattr(current_snapshot, 'title', '')
    if not title:
        import_snapshot._errors.setdefault('title', []).append(_('The snapshot needs a title.'))
        valid = False

    values = getattr(import_snapshot, '_values', [])
    for index, import_value in enumerate(values):
        if is_included(include, f'{field}.values.{index}'):
            valid = validate_value(import_value) and valid

    return valid


def validate_value(import_value):
    if import_value.attribute is None:
        return True  # values for attributes, which are not in the database, are not saved

    import_value._errors = getattr(import_value, '_errors', {})

    # errors which were added by the plugin make the value invalid
    valid = not any(import_value._errors.values())

    try:
        ValueTypeValidator().validate(import_value.text, import_value.value_type)
    except DjangoValidationError as e:
        import_value._errors.setdefault('text', []).extend(e.messages)
        valid = False

    return valid


@transaction.atomic
def save_project(
    import_project,
    current_project=None,
    site=None,
    parent=None,
    owners=None,
    managers=None,
    authors=None,
    guests=None,
    include=None,
):
    # include contains the ids of the checked fields in the import preview, e.g. "title", "values.0",
    # "snapshots.0.title" or "snapshots.0.values.1", only these fields are copied from the imported
    # project to the current project (or a new project), all other fields keep their current state,
    # if include is not set, all fields are imported
    if import_project.pk is not None:
        raise RuntimeError(f'Imported project {import_project.pk} is already saved.')

    if include is not None:
        include = set(include)

    if current_project is None:
        project = Project(created=import_project.created, site=site or Site.objects.get_current(), parent=parent)
    else:
        project = current_project

    for field in ('title', 'description', 'catalog'):
        if is_included(include, field):
            setattr(project, field, getattr(import_project, field))

    # save the project
    project.save()

    # add the members to a new project
    if current_project is None:
        for role, users in (('owner', owners), ('manager', managers), ('author', authors), ('guest', guests)):
            for user in users or []:
                Membership.objects.create(project=project, user=user, role=role)

    # loop over project._values and import the values (if they are included)
    values = getattr(import_project, '_values', [])
    for index, import_value in enumerate(values):
        if is_included(include, f'values.{index}'):
            save_value(import_value, project)

    # loop over project._snapshots import the snapshots and their values (if they are included)
    snapshots = getattr(import_project, '_snapshots', [])
    for index, import_snapshot in enumerate(snapshots):
        save_snapshot(import_snapshot, f'snapshots.{index}', project, include)

    # update the progress, since the values (or the catalog) might have changed, a copied project
    # might not have a catalog (e.g. if the catalog was deleted), then there is no progress to compute
    if project.catalog is not None:
        project.catalog.prefetch_elements()
        project.progress_count, project.progress_total = compute_progress(project)
        project.save()

    # create the issues for the tasks of the project, the catalog and the members might have changed
    project.sync_issues()

    return project


@transaction.atomic
def save_snapshot(import_snapshot, field, project, include=None):
    if import_snapshot.pk is not None:
        raise RuntimeError(f'Imported snapshot {import_snapshot.pk} is already saved.')

    current_snapshot = getattr(import_snapshot, '_current', None)

    # a new snapshot is only created, if at least one of its fields is included
    if (
        current_snapshot is None
        and include is not None
        and not any(included_field.startswith(f'{field}.') for included_field in include)
    ):
        return

    if current_snapshot is None:
        snapshot = Snapshot(project=project, created=import_snapshot.created)
    else:
        if current_snapshot.pk is None or current_snapshot.project_id != project.id:
            raise RuntimeError(f'Current snapshot {current_snapshot.pk} does not match the imported snapshot.')

        snapshot = current_snapshot

    for name in ('title', 'description'):
        if is_included(include, f'{field}.{name}'):
            setattr(snapshot, name, getattr(import_snapshot, name))

    # save the snapshot, but do not copy the current values of the project
    snapshot.save(copy_values=False)

    # loop over snapshot._values and import the values (if they are included)
    values = getattr(import_snapshot, '_values', [])
    for index, import_value in enumerate(values):
        if is_included(include, f'{field}.values.{index}'):
            save_value(import_value, project, snapshot)


def save_value(import_value, project, snapshot=None):
    if import_value.pk is not None:
        raise RuntimeError(f'Imported value {import_value.pk} is already saved.')

    if import_value.attribute is None:
        return  # skip values for attributes, which are not in the database

    current_value = getattr(import_value, '_current', None)

    if current_value is None:
        value = Value(
            project=project,
            snapshot=snapshot,
            attribute=import_value.attribute,
            set_prefix=import_value.set_prefix,
            set_index=import_value.set_index,
            collection_index=import_value.collection_index,
            created=import_value.created,
        )
    else:
        if (
            current_value.pk is None
            or current_value.project_id != project.id
            or current_value.snapshot_id != (snapshot.id if snapshot else None)
            or current_value.attribute_id != import_value.attribute_id
            or current_value.set_prefix != import_value.set_prefix
            or current_value.set_index != import_value.set_index
            or current_value.collection_index != import_value.collection_index
        ):
            raise RuntimeError(f'Current value {current_value.pk} does not match the imported value.')

        value = current_value

    # the plugins might set None for set_collection, e.g. for older xml exports without this node,
    # then the set_collection of the current value is kept
    if import_value.set_collection is not None or current_value is None:
        value.set_collection = import_value.set_collection

    value.text = import_value.text
    value.option = import_value.option
    value.external_id = import_value.external_id
    value.value_type = import_value.value_type
    value.unit = import_value.unit
    value.disabled = import_value.disabled

    # save the value
    value.save()

    # import the file, note that the file operations are not part of the database transaction
    # of save_project or save_snapshot: if the import fails, deleted files are not restored
    # and new files are not removed
    import_file = getattr(import_value, '_file', None)
    if import_file:
        if current_value is not None:
            value.file.delete()
        import_file_name = getattr(import_value, '_file_name', None)
        value.copy_file(import_file_name, import_file)
