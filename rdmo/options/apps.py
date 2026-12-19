from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class OptionsConfig(AppConfig):
    name = 'rdmo.options'
    verbose_name = _('Options')

    def ready(self):
        from . import checks  # noqa: F401
