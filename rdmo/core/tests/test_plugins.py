import pytest

from rdmo.options.providers import Provider
from rdmo.projects.exports import CSVExport, XMLExport
from rdmo.projects.imports import Import, XMLImport
from rdmo.projects.providers import IssueProvider


class CheckMixin:
    def check(self):
        return True


class MixinImport(CheckMixin, Import):
    def render(self):
        pass


class SubclassImport(MixinImport):
    pass


class EmptyIssueProvider(IssueProvider):
    pass


class SimpleProvider(Provider):
    def get_options(self, project, search=None, user=None, site=None):
        return []


@pytest.mark.parametrize('plugin_class,method,implements', [
    # the plugins of rdmo, methods which are not implemented only raise NotImplementedError in the base class
    (XMLImport, 'upload', True),
    (XMLImport, 'render', True),
    (XMLImport, 'submit', True),
    (XMLImport, 'check', True),
    (XMLExport, 'download', True),
    (XMLExport, 'render', False),  # the export is downloaded directly
    (XMLExport, 'submit', False),
    (CSVExport, 'download', True),  # download is implemented by CSVExport
    (CSVExport, 'render', False),
    (CSVExport, 'submit', False),
    # methods implemented in a mixin, which does not inherit from Plugin
    (MixinImport, 'upload', False),
    (MixinImport, 'render', True),
    (MixinImport, 'submit', False),
    (MixinImport, 'check', True),
    # methods inherited from another plugin
    (SubclassImport, 'render', True),
    (SubclassImport, 'submit', False),
    (SubclassImport, 'check', True),
    (EmptyIssueProvider, 'send_issue', False),
    (EmptyIssueProvider, 'webhook', False),
    (SimpleProvider, 'get_options', True),
    # methods which do not exist at all
    (XMLImport, 'missing', False),
])
def test_implements(plugin_class, method, implements):
    assert plugin_class.implements(method) is implements


def test_implements_instance():
    # implements is a classmethod, but it is called on the plugin instances, e.g. in handle_import
    plugin = MixinImport('mixin', 'PROJECT_IMPORTS')

    assert plugin.implements('render') is True
    assert plugin.implements('submit') is False
