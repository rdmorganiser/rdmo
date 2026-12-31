import logging
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils.timezone import now
from django.utils.translation import gettext_lazy as _

from rdmo.core.utils import human2bytes

from .exceptions import SetConflict
from .imports.copy import get_value_copy
from .models import Project, Value
from .sets import ValueSet, ValueSets
from .signals import notify_value_set

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SetResult:
    source: ValueSet
    destination: ValueSet | None = None
    created: tuple = ()
    updated: tuple = ()
    deleted: tuple = ()
    is_reuse: bool = False


def lock_projects(*projects):
    ids = {p.pk for p in projects}
    locked = {p.pk: p for p in Project.objects.select_for_update().filter(pk__in=ids).order_by('pk')}
    if any(p.pk not in locked or locked[p.pk].catalog_id != p.catalog_id for p in projects):
        raise SetConflict(_('The project catalogue has changed.'))
    return locked


@contextmanager
def value_set_copy_transaction():
    # Only new or empty targets enter this list. A storage write can succeed
    # before the corresponding Value.save() fails, leaving a name on the target.
    files = []
    try:
        with transaction.atomic():
            transaction.on_commit(files.clear)
            yield files
    except Exception:
        for source, target in files:
            if target.file and target.file.name != source.file.name:
                try:
                    target.file.storage.delete(target.file.name)
                except Exception:
                    logger.exception('Could not remove copied file %s', target.file.name)
        raise


def copy_value_set(project, selector, *, expected_value_id=None, minimum_set_index=0, title=None, new_set_value=None):
    """Duplicate a collection and its descendants, optionally with a supplied set value."""
    target = new_set_value.project if new_set_value is not None else project
    with value_set_copy_transaction() as files:
        locked = lock_projects(project, target)
        snapshot = selector.snapshot if isinstance(selector, Value) else None
        # A tab can contain answers to options removed since the answer was saved.
        check_options = isinstance(selector, Value) or selector['element_type'] == 'page'
        sets = ValueSets(locked[project.pk], snapshot, check_options=check_options and project == target)
        source, values = sets.get_set_and_values(selector, expected_value_id)
        if not values:
            raise SetConflict(_('The source set no longer exists.'))

        if source.snapshot or project != target:
            sets = ValueSets(locked[target.pk], check_options=True)

        marker = new_set_value
        if marker is not None:
            if marker.pk or marker.snapshot_id or marker.attribute_id != source.element.attribute_id:
                raise ValidationError(_('Invalid destination set value.'))
            destination = sets.get_by_marker(marker)
        else:
            destination = sets.get_next_set(source, minimum_set_index)
            if title is not None:
                marker = destination.new_marker(title)

        if marker is not None:
            owners = sets.resolve_owners(marker.attribute_id, marker.set_prefix, marker.set_index)
            if not destination.includes(owners):
                raise SetConflict(_('Invalid destination set value.'))
        if sets.get_values(destination):
            raise SetConflict(_('The destination set already exists.'))
        return copy_set_values(sets, source, destination, values, files, marker=marker)


def reuse_value_set(source_value, marker):
    """Fill compatible, unoccupied answers in an existing live tab."""
    if marker.snapshot_id or marker.attribute_id != source_value.attribute_id:
        raise ValidationError(_('Invalid destination set value.'))
    with value_set_copy_transaction() as files:
        locked = lock_projects(source_value.project, marker.project)
        source_sets = ValueSets(locked[source_value.project_id], source_value.snapshot)
        source, values = source_sets.get_set_and_values(source_value)
        sets = ValueSets(locked[marker.project_id], check_options=True)
        destination, existing = sets.get_set_and_values(marker)
        return copy_set_values(sets, source, destination, values, files, existing=existing)


def compute_reuse_targets(existing):
    occupied = set()
    empty = defaultdict(list)
    for value in existing:
        key = (value.attribute_id, value.set_prefix, value.set_index)
        if value.is_empty:
            empty[(*key, value.collection_index)].append(value)
        else:
            # Ignore collection_index so we don't import into partially filled checkboxes.
            occupied.add(key)
    return occupied, empty


def copy_set_values(sets, source, destination, values, files, *, marker=None, existing=None):
    reuse = existing is not None
    occupied, empty = compute_reuse_targets(existing or ())
    created = [marker] if marker is not None else []
    updated = []

    source_marker = source.marker(values)
    for value in values:
        if (marker is not None or reuse) and value == source_marker:
            continue
        if source.is_block and value.is_empty:
            continue

        prefix, index = destination.set_prefix, destination.set_index
        if value.set_prefix != source.set_prefix:
            # For descendants, replace only the part of the prefix identifying the copied set.
            prefix = destination.child_prefix + value.set_prefix[len(source.child_prefix) :]
            index = value.set_index
        key = (value.attribute_id, prefix, index)
        if key in occupied or not sets.accepts_value(destination, value, prefix, index):
            continue

        placeholders = empty.get((*key, value.collection_index))
        if placeholders:
            if value.is_empty:
                continue
            if len(placeholders) > 1:
                raise SetConflict(_('Multiple empty values match the same answer.'))
            # Fill the matching empty value in place, preserving its id and metadata.
            answer = placeholders.pop()
            answer.text, answer.option, answer.external_id = value.text, value.option, value.external_id
            updated.append(answer)
        else:
            answer = get_value_copy(value)
            answer.project = destination.project
            answer.set_prefix, answer.set_index = prefix, index
            answer.created = None
            created.append(answer)
        if value.file:
            files.append((value, answer))

    result = SetResult(source, destination, tuple(created), tuple(updated), is_reuse=reuse)
    save_set_values(result, files)
    notify_value_set(Value, result)
    return result


def save_set_values(result, files):
    # Keep individual saves for blocks. For tabs we can bulk create if the
    # database returns the ids needed for the response and set signal.
    if not result.source.is_block and connection.features.can_return_rows_from_bulk_insert:
        timestamp = now()
        for answer in result.created:
            answer.created = answer.updated = timestamp
        Value.objects.bulk_create(result.created)
    else:
        for answer in result.created:
            answer.save()
    file_targets = {target.pk for _, target in files}
    for answer in result.updated:
        if answer.pk not in file_targets:
            answer.save()
    if files:
        size = sum(source.file.size for source, _target in files)
        if result.destination.project.file_size + size > human2bytes(settings.PROJECT_FILE_QUOTA):
            raise ValidationError(_('You have reached the file quota for this project.'))
        for source, target in files:
            with source.file.open('rb') as content:
                target.copy_file(source.file_name, content)


@transaction.atomic
def delete_value_set(project, selector, *, expected_value_id=None):
    if isinstance(selector, Value) and selector.snapshot_id:
        raise ValidationError(_('Snapshot values cannot be deleted.'))
    locked = lock_projects(project)
    # Collect the set value, its answers and all descendants before deleting any of them.
    source, answers = ValueSets(locked[project.pk]).get_set_and_values(selector, expected_value_id)
    deleted = tuple(answers)
    ids = [value.pk for value in deleted]
    values = Value.objects.filter(project=source.project, snapshot=None, pk__in=ids)
    names = {v.file.name for v in deleted if v.file}
    if names:
        # Historical copies may still share the original path.
        shared = Value.objects.filter(file__in=names).exclude(pk__in=ids).values_list('file', flat=True)
        values.filter(file__in=list(shared)).update(file='')
    values.delete()
    result = SetResult(source, deleted=deleted)
    notify_value_set(Value, result)
    return result
