from django.utils.translation import gettext_lazy as _

from rdmo.options.providers import Provider


class SimpleProvider(Provider):
    label = _('OptionSet provider')
    refresh = True

    def get_options(self, project, search=None, user=None, site=None):
        return [
            {
                'id': 'simple_1',
                'text': 'Simple answer 1',
                'help': 'One',
            },
            {
                'id': 'simple_2',
                'text': 'Simple answer 2',
                'help': 'Two',
            },
            {
                'id': 'simple_3',
                'text': 'Simple answer 3',
                'help': 'Three',
            },
        ]
