from django.utils.translation import gettext_lazy as _

from rdmo.core.exports import prettify_xml
from rdmo.core.plugins import PluginResponse

from ...renderers import XMLRenderer
from ...serializers.exports import ProjectSerializer, SnapshotSerializer
from . import Export


class XMLExportMixin:
    def get_serializer(self):
        if self.snapshot:
            return SnapshotSerializer(self.snapshot)
        else:
            return ProjectSerializer(self.project)

    def get_file_name(self):
        title = self.snapshot.title if self.snapshot else self.project.title
        return f'{title}.xml'


class XMLExport(XMLExportMixin, Export):
    label = _('RDMO XML')
    description = _(
        'Export the project including its snapshots as an RDMO XML file, '
        'which can be imported into this or another RDMO instance.'
    )
    snapshots = True
    export_format = 'xml'

    @property
    def response(self):
        return PluginResponse(self)

    def download(self):
        serializer = self.get_serializer()
        xml = XMLRenderer().render(serializer.data)
        return self.response.http(
            prettify_xml(xml),
            content_type='application/xml',
            filename=self.get_file_name(),
        )
