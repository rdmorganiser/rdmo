from collections import defaultdict

from django.utils.timezone import now

from ..models import Project, Snapshot, Value
from .utils import save_project


def copy_project(instance, site, owners):
    # build an unsaved project from the instance, like the import plugins do, and save it using
    # save_project, note that the title, description, catalog and parent of the instance might
    # have been changed (but not saved) by the caller
    project_copy = Project(
        title=instance.title,
        description=instance.description,
        catalog=instance.catalog,
        created=now(),
    )

    # fetch the values of the project and of all snapshots with one query, and group them by
    # their snapshot, the values of the project itself have snapshot_id None
    values = defaultdict(list)
    for value in instance.values.select_related('attribute', 'option'):
        values[value.snapshot_id].append(get_value_copy(value))

    project_copy._values = values[None]
    project_copy._snapshots = []
    for index, snapshot in enumerate(instance.snapshots.order_by('created')):
        snapshot_copy = Snapshot(
            title=snapshot.title,
            description=snapshot.description,
            created=snapshot.created,
        )
        snapshot_copy._index = index
        snapshot_copy._values = values[snapshot.id]
        project_copy._snapshots.append(snapshot_copy)

    return save_project(project_copy, site=site, parent=instance.parent, owners=owners)


def get_value_copy(value):
    # create an unsaved copy of the value, which can be saved using imports.utils.save_value,
    # the file is stored in value_copy._file, a FieldFile without a file is falsy
    value_copy = Value(
        attribute=value.attribute,
        set_prefix=value.set_prefix,
        set_index=value.set_index,
        set_collection=value.set_collection,
        collection_index=value.collection_index,
        text=value.text,
        option=value.option,
        external_id=value.external_id,
        value_type=value.value_type,
        unit=value.unit,
        disabled=value.disabled,
        created=value.created,
    )
    value_copy._file_name, value_copy._file = value.file_name, value.file
    return value_copy
