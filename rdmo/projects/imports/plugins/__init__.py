from pathlib import Path

from django.urls import reverse
from django.utils.functional import cached_property
from django.utils.timezone import now

from rdmo.core.plugins import Plugin
from rdmo.domain.models import Attribute
from rdmo.options.models import Option
from rdmo.questions.models import Catalog


class Import(Plugin):
    create = True
    update = True
    accept = {}

    def __init__(self, *args, current_project=None, file_name=None, tmp_file_name=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.current_project = current_project
        self.file_name = file_name
        self.tmp_file_name = tmp_file_name

        self.project = None
        self.now = now()

    @property
    def next_url(self):
        if self.current_project is None:
            return reverse('projects_import', args=[self.key])
        else:
            return reverse('project_import', args=[self.current_project.id, self.key])

    def upload(self):
        # handles an uploaded file (self.file_name, self.tmp_file_name) after check returned True, e.g. stores
        # the file in the session, and returns the key of the plugin, so that the frontend can show the import,
        # imports which implement this method are used for uploaded files with the types in self.accept
        raise NotImplementedError

    def check(self):
        # checks if the uploaded file can be imported by this plugin, returns True or False
        raise NotImplementedError

    def render(self):
        # handles GET requests to the import, e.g. returns the html of a form (using PluginResponse.html),
        # or the preview of the imported project (using PluginResponse.json and the ProjectSerializer)
        raise NotImplementedError

    def submit(self):
        # handles POST requests to the import, e.g. the submitted form or the confirmed preview, returns the
        # form or preview again (with errors), or a success, cancel or redirect response (see PluginResponse)
        raise NotImplementedError

    def cleanup(self):
        if self.tmp_file_name:
            Path(self.tmp_file_name).unlink(missing_ok=True)

    def find_available_catalog(self, catalog_uri=None):
        available_catalogs = Catalog.objects.filter_for_user(self.request.user)

        catalog = available_catalogs.filter(uri=catalog_uri).first()
        if catalog is None:
            catalog = available_catalogs.first()

        return catalog

    def find_attribute(self, attribute_uri):
        return self.attributes.get(attribute_uri)

    def find_option(self, option_uri):
        return self.options.get(option_uri)

    @cached_property
    def attributes(self):
        return {attribute.uri: attribute for attribute in Attribute.objects.all()}

    @cached_property
    def options(self):
        return {option.uri: option for option in Option.objects.all()}
