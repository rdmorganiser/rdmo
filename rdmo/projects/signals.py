from django.db import transaction
from django.dispatch import Signal

value_created = Signal()
value_updated = Signal()
value_deleted = Signal()

# Sent after commit, once for each operation that changed persisted Values.
value_set_copied = Signal()
value_set_deleted = Signal()


def notify_value_set(sender, result):
    """Send individual block events first and one set event after the outer commit."""
    if not (result.created or result.updated or result.deleted):
        return

    source, destination = result.source, result.destination
    signal = value_set_copied if destination else value_set_deleted
    payload = {
        'project': (destination or source).project,
        'source_project': source.project,
        'source_snapshot': source.snapshot,
        'element': (destination or source).element,
        'source_set_prefix': source.set_prefix,
        'source_set_index': source.set_index,
        'destination_set_prefix': destination.set_prefix if destination else None,
        'destination_set_index': destination.set_index if destination else None,
        'created_value_ids': tuple(v.pk for v in result.created),
        'updated_value_ids': tuple(v.pk for v in result.updated),
        'deleted_value_ids': tuple(v.pk for v in result.deleted),
        'is_reuse': result.is_reuse,
    }

    def notify():
        # send_robust logs individual receiver failures and continues dispatch.
        if source.is_block:
            for event, values in (
                (value_created, result.created),
                (value_updated, result.updated),
                (value_deleted, result.deleted),
            ):
                for value in values:
                    event.send_robust(sender=sender, instance=value)
        signal.send_robust(sender=sender, **payload)

    transaction.on_commit(notify, robust=True)
