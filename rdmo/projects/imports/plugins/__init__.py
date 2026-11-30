from pathlib import Path

from django.utils.functional import cached_property
from django.utils.timezone import now

from rdmo.core.plugins import Plugin
from rdmo.domain.models import Attribute
from rdmo.options.models import Option
from rdmo.questions.models import Catalog


class Import(Plugin):
    create = True
    update = True
    upload = False
    accept = {}

    def __init__(self, *args, current_project=None, file_name=None, tmp_file_name=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.current_project = current_project
        self.file_name = file_name
        self.tmp_file_name = tmp_file_name

        self.project = None
        self.now = now()

    def render(self):
        raise NotImplementedError

    def submit(self):
        raise NotImplementedError

    def check(self):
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
