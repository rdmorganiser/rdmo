from django import forms
from django.conf import settings
from django.http import Http404
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _

from rest_framework.exceptions import ValidationError

from rdmo.core.plugins import PluginResponse, PluginSession

from ...models import Project
from ...serializers.imports import ProjectSerializer
from ..copy import get_value_copy
from ..utils import fetch_current_project, fetch_labels, get_import_token, save_project, validate_project
from . import Import


class ParentImportForm(forms.Form):
    ancestor = forms.TypedChoiceField(
        label=_('Import answers from'),
        coerce=int,
        widget=forms.RadioSelect,
    )

    def __init__(self, *args, ancestors=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['ancestor'].choices = [(ancestor.id, ancestor.title) for ancestor in ancestors or []]


class ParentImport(Import):
    label = _('Parent project')
    description = _('Import answers from the parent or another ancestor project of this project.')

    create = False

    template_name = 'projects/project_import_parent.html'

    @property
    def session(self):
        return PluginSession(self, scope=self.current_project.id)

    @property
    def response(self):
        return PluginResponse(self)

    @property
    def update(self):
        return bool(self.ancestors)

    @cached_property
    def ancestors(self):
        # the parent and the other ancestors of the current project, which can be viewed by the user
        if not settings.NESTED_PROJECTS or self.current_project is None:
            return []

        return [
            ancestor
            for ancestor in self.current_project.get_ancestors(ascending=True)
            if (
                self.request.user.has_perm('projects.view_project')
                or self.request.user.has_perm('projects.view_project_object', ancestor)
            )
        ]

    def render(self):
        self.session.drop()

        if 'ancestor' in self.request.GET:
            # the ancestor is given in the query string (e.g. after the project was created with a parent)
            return self.select_ancestor(ParentImportForm(self.request.GET, ancestors=self.ancestors))

        return self.render_form(ParentImportForm(ancestors=self.ancestors))

    def submit(self):
        if 'cancel' in self.request.POST:
            self.session.drop()
            return self.response.cancel()

        if 'import' in self.request.POST:
            # the preview was confirmed (with the import button), the checked fields
            # are imported from the selected project
            self.ancestor = self.get_ancestor()
            if self.ancestor is None:
                raise Http404

            self.project = self.get_project()

            if self.request.POST.get('token') != self.get_token():
                raise ValidationError({'non_field_errors': [_('The import was changed in the meantime.')]})

            fetch_current_project(self.project, self.current_project)

            fields = self.request.POST.getlist('fields')

            if not validate_project(self.project, self.current_project, include=fields):
                fetch_labels(self.project)
                return self.render_preview()

            save_project(self.project, self.current_project, include=fields)

            self.session.drop()

            return self.response.success()

        # the form was submitted, the ancestor is selected and the preview is shown
        return self.select_ancestor(ParentImportForm(self.request.POST, ancestors=self.ancestors))

    def select_ancestor(self, form):
        # the selected project is stored in the session and the preview is shown
        if not form.is_valid():
            return self.render_form(form)

        self.session.set('ancestor', form.cleaned_data['ancestor'])
        self.ancestor = self.get_ancestor()
        self.project = self.get_project()

        fetch_current_project(self.project, self.current_project)
        fetch_labels(self.project)

        return self.render_preview()

    def render_form(self, form):
        return self.response.html(
            self.template_name,
            {
                'form': form,
                'submit_label': _('Show preview'),
            },
        )

    def render_preview(self):
        return self.response.json(
            {
                'file_name': self.ancestor.title,
                'token': self.get_token(),
                **ProjectSerializer(self.project).data,
            }
        )

    def get_ancestor(self):
        # the selected project is looked up in the ancestors again, since the session might be outdated
        ancestor_id = self.session.get('ancestor')
        return next((ancestor for ancestor in self.ancestors if ancestor.id == ancestor_id), None)

    def get_project(self):
        # the title, the description and the catalog are taken from the current project, so that only
        # the values of the selected project are imported, snapshots of the selected project are not imported
        project = Project(
            title=self.current_project.title,
            description=self.current_project.description,
            catalog=self.current_project.catalog,
            created=self.now,
            updated=self.now,
        )
        project._snapshots = []
        project._values = [
            get_value_copy(value)
            for value in self.ancestor.values.filter(snapshot=None).select_related('attribute', 'option')
        ]

        if self.ancestor.catalog_id != self.current_project.catalog_id:
            project._warnings = {
                'non_field_warnings': [
                    _('The selected project uses a different catalogue, so some answers might not be shown.'),
                ],
            }

        return project

    def get_token(self):
        # the checked fields refer to the position of the values in the list, so the token changes
        # if a different project is selected or if values are added or removed
        return get_import_token(
            self.current_project.id,
            self.ancestor.id,
            *(
                f'{value.attribute_id}/{value.set_prefix}/{value.set_index}/{value.collection_index}'
                for value in self.project._values
            ),
        )
