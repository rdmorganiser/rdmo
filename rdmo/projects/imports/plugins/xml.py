import base64
import io
import mimetypes

from django.core.files import File
from django.http import Http404
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from rest_framework.exceptions import ValidationError

from rdmo.core.plugins import PluginResponse, PluginSession
from rdmo.core.xml import get_ns_map, get_uri, read_xml_file

from ...models import Project, Snapshot, Value
from ...serializers.imports import ProjectSerializer
from ..utils import (
    fetch_current_project,
    fetch_labels,
    get_datetime,
    get_import_token,
    get_set_prefix,
    get_value_type,
    save_project,
    validate_project,
)
from . import Import


class XMLImportMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.root = None
        self.ns_map = None

    def get_project(self):
        project = Project()
        project.title = self.get_title()
        project.description = self.get_description()
        project.created = self.get_created()
        project.updated = self.get_updated()
        project._values = self.get_values()
        project._snapshots = self.get_snapshots()

        catalog_uri = self.get_catalog_uri()
        project.catalog = self.find_available_catalog(catalog_uri)

        if project.catalog is None:
            project._errors = {
                'catalog': [
                    _('No catalogue is available for this project.'),
                ],
            }
        elif catalog_uri is None:
            project._warnings = {
                'catalog': [
                    _('The file does not contain a catalogue. The first available catalogue will be used instead.'),
                ],
            }
        elif project.catalog.uri != catalog_uri:
            project._warnings = {
                'catalog': [
                    _('The catalogue %s is not available. The first available catalogue will be used instead.')
                    % catalog_uri,
                ],
            }

        return project

    def get_title(self):
        return self.root.find('title').text or ''

    def get_description(self):
        return self.root.find('description').text or ''

    def get_created(self):
        return get_datetime(self.root.findtext('created'))

    def get_updated(self):
        return self.now

    def get_catalog_uri(self):
        return get_uri(self.root.find('catalog'), self.ns_map)

    def get_values(self):
        values_node = self.root.find('values')
        if values_node is not None:
            return [self.get_value(value_node) for value_node in values_node.findall('value')]
        else:
            return []

    def get_snapshots(self):
        snapshots_node = self.root.find('snapshots')
        if snapshots_node is not None:
            # the export orders the snapshots by -created (newest first), they are reversed, so that
            # the index counts from the oldest snapshot (see fetch_current_snapshots)
            snapshot_nodes = reversed(snapshots_node.findall('snapshot'))
            return [
                self.get_snapshot(snapshot_index, snapshot_node)
                for snapshot_index, snapshot_node in enumerate(snapshot_nodes)
            ]
        else:
            return []

    def get_snapshot(self, snapshot_index, snapshot_node):
        snapshot = Snapshot()
        snapshot.title = self.get_snapshot_title(snapshot_node)
        snapshot.description = self.get_snapshot_description(snapshot_node)
        snapshot.created = self.get_snapshot_created(snapshot_node)
        snapshot.updated = self.get_snapshot_updated(snapshot_node)

        snapshot._index = snapshot_index
        snapshot._values = self.get_snapshot_values(snapshot_node)

        return snapshot

    def get_snapshot_title(self, snapshot_node):
        return snapshot_node.find('title').text or ''

    def get_snapshot_description(self, snapshot_node):
        return snapshot_node.find('description').text or ''

    def get_snapshot_created(self, snapshot_node):
        return get_datetime(snapshot_node.findtext('created'))

    def get_snapshot_updated(self, snapshot_node):
        return self.now

    def get_snapshot_values(self, snapshot_node):
        snapshot_values_node = snapshot_node.find('values')
        if snapshot_values_node is not None:
            return [self.get_value(value_node) for value_node in snapshot_values_node.findall('value')]
        else:
            return []

    def get_value(self, value_node):
        value = Value()
        value.attribute = self.get_value_attribute(value_node)
        value.set_prefix = self.get_value_set_prefix(value_node)
        value.set_index = self.get_value_set_index(value_node)
        value.set_collection = self.get_value_set_collection(value_node)
        value.collection_index = self.get_value_collection_index(value_node)
        value.text = self.get_value_text(value_node)
        value.option = self.get_value_option(value_node)
        value.external_id = self.get_value_external_id(value_node)
        value._file_name, value._file = self.get_value_file(value_node)
        value.value_type = self.get_value_value_type(value_node)
        value.unit = self.get_value_unit(value_node)
        value.disabled = self.get_value_disabled(value_node)
        value.created = self.get_value_created(value_node)
        value.updated = self.get_value_updated(value_node)
        return value

    def get_value_attribute(self, value_node):
        attribute_uri = get_uri(value_node.find('attribute'), self.ns_map)
        if attribute_uri is not None:
            return self.find_attribute(attribute_uri)

    def get_value_set_prefix(self, value_node):
        return get_set_prefix(value_node.findtext('set_prefix'))

    def get_value_set_index(self, value_node):
        return int(value_node.find('set_index').text)

    def get_value_set_collection(self, value_node):
        try:
            set_collection_text = value_node.find('set_collection').text
            if set_collection_text == 'True':
                return True
            elif set_collection_text == 'False':
                return False
            else:
                return None
        except AttributeError:
            return None

    def get_value_collection_index(self, value_node):
        return int(value_node.find('collection_index').text)

    def get_value_text(self, value_node):
        return value_node.find('text').text or ''

    def get_value_option(self, value_node):
        option_uri = get_uri(value_node.find('option'), self.ns_map)
        if option_uri:
            return self.find_option(option_uri)

    def get_value_file(self, value_node):
        file_node = value_node.find('file')
        if file_node is not None:
            file_string = file_node.text
            if file_string is not None:
                file_name = file_node.attrib.get('name', 'file.dat')
                return file_name, File(io.BytesIO(base64.b64decode(file_string)), name=file_name)
        return (None, None)

    def get_value_external_id(self, value_node):
        return value_node.findtext('external_id') or ''

    def get_value_value_type(self, value_node):
        return get_value_type(value_node.findtext('value_type'))

    def get_value_unit(self, value_node):
        return value_node.findtext('unit') or ''

    def get_value_disabled(self, value_node):
        return value_node.findtext('disabled') == 'True'

    def get_value_created(self, value_node):
        return get_datetime(value_node.findtext('created'))

    def get_value_updated(self, value_node):
        return get_datetime(value_node.findtext('updated'))


class XMLImport(XMLImportMixin, Import):
    label = _('RDMO XML')
    description = _('Import a project from an RDMO XML file.')

    accept = {
        'application/xml': ['.xml'],
        'text/xml': ['.xml'],
    }

    @property
    def session(self):
        return PluginSession(self, scope=self.current_project.id if self.current_project else None)

    @property
    def response(self):
        return PluginResponse(self)

    def upload(self):
        self.session.pop_file('tmp_file_name')  # remove the file of a possible previous upload
        self.session.set('file_name', self.file_name)
        self.session.set('tmp_file_name', self.tmp_file_name)
        return self.response.json({'key': self.key})

    def render(self):
        self.tmp_file_name = self.session.get('tmp_file_name')
        if not self.tmp_file_name or not self.check():
            raise Http404

        try:
            self.project = self.get_project()
        except (AttributeError, TypeError, ValueError) as e:
            raise ValidationError({'uploaded_file': [_('The file is not a valid RDMO XML file.')]}) from e

        fetch_current_project(self.project, self.current_project)
        fetch_labels(self.project)

        serializer = ProjectSerializer(self.project)
        return self.response.json(
            {
                'file_name': self.session.get('file_name'),
                'token': get_import_token(self.tmp_file_name),
                **serializer.data,
            }
        )

    def submit(self):
        self.tmp_file_name = self.session.get('tmp_file_name')
        if not self.tmp_file_name:
            raise Http404

        if self.request.POST.get('token') != get_import_token(self.tmp_file_name):
            raise ValidationError({'uploaded_file': [_('The import was changed in the meantime.')]})

        if 'cancel' in self.request.POST:
            self.cleanup()
            return self.response.cancel()

        if not self.check():
            raise Http404

        try:
            self.project = self.get_project()
        except (AttributeError, TypeError, ValueError) as e:
            raise ValidationError({'uploaded_file': [_('The file is not a valid RDMO XML file.')]}) from e

        fetch_current_project(self.project, self.current_project)

        fields = self.request.POST.getlist('fields')

        if not validate_project(self.project, self.current_project, include=fields):
            fetch_labels(self.project)

            serializer = ProjectSerializer(self.project)
            return self.response.json(
                {
                    'file_name': self.session.get('file_name'),
                    'token': get_import_token(self.tmp_file_name),
                    **serializer.data,
                }
            )

        project = save_project(
            self.project,
            self.current_project,
            owners=[self.request.user],
            include=fields,
        )

        self.cleanup()

        if self.current_project is None:
            return self.response.redirect(reverse('project', args=[project.id]))
        else:
            return self.response.success()

    def cleanup(self):
        super().cleanup()
        self.session.drop()

    def check(self):
        file_type, _encoding = mimetypes.guess_type(self.tmp_file_name)
        if self.accept and file_type in self.accept:
            # read_xml_file returns None (and logs the error) if the file cannot be parsed
            self.root = read_xml_file(self.tmp_file_name)
            if self.root is not None and self.root.tag == 'project':
                self.ns_map = get_ns_map(self.root)
                return True
        return False
