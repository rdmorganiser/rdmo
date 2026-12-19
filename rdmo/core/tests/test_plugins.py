import pytest

from rdmo.core.plugins import PluginResponse
from rdmo.options.providers import Provider
from rdmo.projects.exports import CSVExport, Export, XMLExport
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


@pytest.mark.parametrize(
    'plugin_class,method,implements',
    [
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
    ],
)
def test_implements(plugin_class, method, implements):
    assert plugin_class.implements(method) is implements


def test_implements_instance():
    # implements is a classmethod, but it is called on the plugin instances, e.g. in handle_import
    plugin = MixinImport('mixin', 'PROJECT_IMPORTS')

    assert plugin.implements('render') is True
    assert plugin.implements('submit') is False


@pytest.mark.parametrize(
    'display,disposition',
    [
        (['pdf', 'xml'], 'inline'),
        (['pdf'], 'attachment'),
    ],
)
def test_plugin_response_http(settings, display, disposition):
    # the export_format of the plugin (here "xml") is checked against EXPORT_DISPLAY
    settings.EXPORT_DISPLAY = display
    plugin = XMLExport('xml', 'PROJECT_EXPORTS')

    response = PluginResponse(plugin).http('content', content_type='application/xml', filename='Test.xml')
    assert response['Content-Type'] == 'application/xml'
    assert response['Content-Disposition'] == f'{disposition}; filename="Test.xml"'


@pytest.mark.parametrize(
    'display,disposition',
    [
        (['pdf', 'csv'], 'inline'),
        (['pdf'], 'attachment'),
    ],
)
def test_plugin_response_http_csv(settings, display, disposition):
    settings.EXPORT_DISPLAY = display
    plugin = CSVExport('csv', 'PROJECT_EXPORTS')

    response = PluginResponse(plugin).http('content', content_type='text/csv', filename='Test.csv')
    assert response['Content-Disposition'] == f'{disposition}; filename="Test.csv"'


def test_plugin_response_http_no_export_format(settings):
    # plugins without an export_format are always downloaded
    settings.EXPORT_DISPLAY = ['pdf', 'csv']
    plugin = Export('export', 'PROJECT_EXPORTS')

    response = PluginResponse(plugin).http('content', content_type='text/csv', filename='Test.csv')
    assert response['Content-Disposition'] == 'attachment; filename="Test.csv"'


def test_plugin_response_http_no_filename():
    plugin = XMLExport('xml', 'PROJECT_EXPORTS')

    response = PluginResponse(plugin).http('content', content_type='application/xml')
    assert 'Content-Disposition' not in response
