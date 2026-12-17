from rdmo.tasks.models import Task

from ...models import Project


def assigned_projects(element):
    if isinstance(element, Task):
        return set(Project.objects.filter(issues__task=element, issues__available=True).distinct())
    return set(element.projects.all())
