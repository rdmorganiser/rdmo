from django import forms
from django.conf import settings
from django.urls import reverse
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _

from rest_framework.exceptions import ValidationError

from rdmo.core.plugins import PluginResponse, PluginSession
from rdmo.projects.imports import Import
from rdmo.projects.imports.utils import save_project
from rdmo.projects.models import Project
from rdmo.projects.plugins import ProjectValues
from rdmo.services.client import OauthClient
from rdmo.services.exceptions import OauthAuthorizationRequired, OauthRequestError


class SetImport(Import):
    label = _('Import set')
    description = _('Import into single dataset, which can be selected in a form.')
    create = False

    class Form(forms.Form):
        dataset = forms.CharField(label=_('Select dataset of your project'))

        def __init__(self, *args, **kwargs):
            dataset_choices = kwargs.pop('dataset_choices')
            super().__init__(*args, **kwargs)

            self.fields['dataset'].widget = forms.RadioSelect(choices=dataset_choices)

    @property
    def session(self):
        return PluginSession(self)

    @property
    def response(self):
        return PluginResponse(self)

    @cached_property
    def values(self):
        return ProjectValues(self.current_project)

    def render(self):
        datasets = self.values.get_set('set/id') if self.current_project else []
        dataset_choices = [(dataset.set_index, dataset.value) for dataset in datasets]
        self.session.set('dataset_choices', dataset_choices)

        form = self.Form(dataset_choices=dataset_choices)

        return self.render_form(form)

    def submit(self):
        dataset_choices = self.session.get('dataset_choices', [])
        form = self.Form(self.request.POST, dataset_choices=dataset_choices)

        if 'cancel' in self.request.POST:
            return self.response.cancel()

        if form.is_valid():
            return self.render_success()

        return self.render_form(form)

    def render_form(self, form):
        return self.response.html(
            'projects/project_plugin_form.html',
            {
                'form': form,
                'submit_label': _('Import'),
            },
        )

    def render_success(self):
        return self.response.html(
            'projects/project_plugin_success.html',
            {
                'message': _('Your export was successful.'),
            },
        )


class URLImport(Import):
    label = _('Import from URL')
    description = _('Import answers from an URL.')

    mock_title = 'Imported project'
    mock_description = 'This project was imported from {url} using the mock URLImport.'
    mock_catalog_uri = 'http://example.com/terms/questions/catalog'

    class Form(forms.Form):
        url = forms.URLField(label=_('Import answers from this URL'), required=True)

    @property
    def response(self):
        return PluginResponse(self)

    def render(self):
        form = self.Form()
        return self.render_form(form)

    def submit(self):
        form = self.Form(self.request.POST)

        if 'cancel' in self.request.POST:
            return self.response.cancel()

        if form.is_valid():
            if self.current_project is None:
                created_project = save_project(
                    Project(
                        title=self.mock_title,
                        description=self.mock_description.format(**form.cleaned_data),
                        catalog=self.find_available_catalog(self.mock_catalog_uri),
                    ),
                    owners=[self.request.user],
                )
                return self.response.redirect(reverse('project', args=[created_project.id]))
            return self.response.success()

        return self.render_form(form)

    def render_form(self, form):
        return self.response.html(
            'projects/project_plugin_form.html',
            {
                'form': form,
                'submit_label': _('Import'),
            },
        )


class OAuthImport(Import):
    label = _('Import from external service')
    description = _('Import the title and description of the project from an external service.')

    @property
    def client(self):
        return OauthClient(self, **settings.OAUTH_PROVIDER)

    @property
    def session(self):
        return PluginSession(self)

    @property
    def response(self):
        return PluginResponse(self)

    def render(self):
        try:
            project = self.fetch_project()
        except OauthAuthorizationRequired:
            return self.client.redirect(self.next_url)
        except OauthRequestError as e:
            raise ValidationError({'external_service': [e]}) from e
        except ValueError as e:
            raise ValidationError(
                {
                    'external_service': [_('The external service returned an invalid response.')],
                }
            ) from e

        self.session.set('project', project)

        return self.response.html(
            'projects/project_plugin_form.html',
            {
                'project': project,
                'submit_label': _('Import'),
            },
        )

    def submit(self):
        if 'cancel' in self.request.POST:
            self.session.pop('project')
            return self.response.cancel()

        project = self.session.pop('project')
        if project is None:
            return self.response.html(
                'projects/project_plugin_form.html',
                {
                    'errors': [_('Please fetch the data from the service first.')],
                    'submit_label': _('Import'),
                },
            )

        if self.current_project is None:
            new_project = save_project(
                Project(
                    title=project.get('title') or _('Imported project'),
                    description=project.get('description') or '',
                    catalog=self.find_available_catalog(project.get('catalog')),
                ),
                owners=[self.request.user],
            )
            return self.response.redirect(reverse('project', args=[new_project.id]))

        # keep the current values, if the service does not provide them
        self.current_project.title = project.get('title') or self.current_project.title
        self.current_project.description = project.get('description') or self.current_project.description
        self.current_project.save()

        return self.response.success()

    def fetch_project(self):
        response = self.client.get(settings.OAUTH_PROVIDER_URL)

        project = response.json().get('project')
        return project if isinstance(project, dict) else {}
