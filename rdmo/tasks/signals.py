from contextlib import contextmanager
from contextvars import ContextVar

from django.db import transaction
from django.dispatch import Signal

task_restrictions_saved = Signal()

_pending_task_sync = ContextVar('pending_task_sync', default=None)


@contextmanager
def batch_task_sync():
    # Keep the task, its restrictions, and the resulting assignments in one transaction.
    with transaction.atomic():
        pending = {}
        token = _pending_task_sync.set(pending)
        try:
            yield
        finally:
            _pending_task_sync.reset(token)

        for task in pending.values():
            if not defer_task_sync(task):
                task_restrictions_saved.send(sender=type(task), instance=task)


def defer_task_sync(task):
    pending = _pending_task_sync.get()
    if pending is None:
        return False
    pending[task.pk] = task
    return True
