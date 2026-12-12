import pytest

from rest_framework.exceptions import MethodNotAllowed

from rdmo.projects.exports.utils import handle_download, handle_export
from rdmo.projects.models import Project

project_id = 1


@pytest.mark.parametrize('method', ['put', 'patch', 'delete', 'options'])
def test_handle_export_method_not_allowed(db, rf, method):
    project = Project.objects.get(id=project_id)

    with pytest.raises(MethodNotAllowed):
        handle_export(getattr(rf, method)('/'), 'set', project)


@pytest.mark.parametrize('method', ['head', 'post', 'put', 'patch', 'delete', 'options'])
def test_handle_download_method_not_allowed(db, rf, method):
    project = Project.objects.get(id=project_id)

    with pytest.raises(MethodNotAllowed):
        handle_download(getattr(rf, method)('/'), 'xml', project)
