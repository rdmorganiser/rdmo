from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils.http import content_disposition_header

from rest_framework.response import Response

from .utils import import_class


class Plugin:
    label = None
    description = None

    # overrides settings.TEMPLATES_EXECUTE_SCRIPT_TAGS for the html rendered by this plugin
    # in the frontend, None means that the setting is used
    execute_script_tags = None

    def __init__(self, key, plugin_type, request=None):
        # the plugin_type is the name of the setting, e.g. PROJECT_EXPORTS
        self.key = key
        self.plugin_type = plugin_type
        self.label = self.label or key
        self.request = request

    @classmethod
    def implements(cls, method):
        # find the base class of the plugin, i.e. the class in the mro which directly inherits from Plugin
        plugin_base_class = next(parent for parent in reversed(cls.__mro__) if Plugin in parent.__bases__)

        # the method is implemented, if it is not the method of the base class
        return getattr(cls, method, None) is not getattr(plugin_base_class, method, None)


class PluginSession:
    '''
    Stores data for a plugin in the session of the current request, the keys are prefixed with
    the type and the key of the plugin (or the given prefix), e.g. project_exports.xml, so that
    different plugins do not interfere:

        class ExamplePlugin(Plugin):
            @property
            def session(self):
                return PluginSession(self)

    An optional scope (e.g. the id of the current project) is added to the prefix, e.g.
    project_imports.xml[1], so that the same plugin used in different contexts (e.g. in two
    browser tabs for different projects) does not interfere either:

        class ExamplePlugin(Plugin):
            @property
            def session(self):
                return PluginSession(self, scope=self.current_project.id)
    '''

    def __init__(self, plugin, prefix=None, scope=None):
        self.plugin = plugin
        self.prefix = prefix or f'{plugin.plugin_type.lower()}.{plugin.key}'
        self.scope = scope

        if self.scope is not None:
            self.prefix = f'{self.prefix}[{self.scope}]'

    @property
    def session(self):
        return self.plugin.request.session

    def get_session_key(self, key):
        return f'{self.prefix}.{key}'

    def get(self, key, default=None):
        return self.session.get(self.get_session_key(key), default)

    def set(self, key, value):
        self.session[self.get_session_key(key)] = value

    def pop(self, key, default=None):
        return self.session.pop(self.get_session_key(key), default)

    def pop_file(self, key):
        if file_path := self.pop(key):
            Path(file_path).unlink(missing_ok=True)

    def drop(self):
        # remove all keys of this plugin from the session
        prefix = self.get_session_key('')
        for session_key in [session_key for session_key in self.session.keys() if session_key.startswith(prefix)]:
            del self.session[session_key]


class PluginResponse:
    '''
    Creates the responses of a plugin, which are understood by the frontend:

        class ExamplePlugin(Plugin):
            @property
            def response(self):
                return PluginResponse(self)
    '''

    def __init__(self, plugin):
        self.plugin = plugin

    def json(self, data):
        return Response(data)

    def html(self, template_name, context=None):
        return Response({
            'html': render_to_string(template_name, context, request=self.plugin.request)
        })

    def success(self):
        return Response({'success': True})

    def cancel(self):
        return Response({'cancel': True})

    def redirect(self, url):
        return Response({'redirect_url': url})

    def location(self, location):
        return Response({'location': location})

    def http(self, content, content_type=None, filename=None):
        # returns the content directly, e.g. for exports
        response = HttpResponse(content, content_type=content_type)
        if filename:
            # quotes and non-ascii characters are handled by content_disposition_header, slashes are replaced,
            # since the name might be used as a path, e.g. by the export_projects management command
            response['Content-Disposition'] = content_disposition_header(
                settings.EXPORT_CONTENT_DISPOSITION == 'attachment',
                filename.replace('/', '_')
            )
        return response


def get_plugins(plugin_type, **kwargs):
    return {
        key: get_plugin(plugin_type, key, **kwargs)
        for key in getattr(settings, plugin_type)
    }


def get_plugin(plugin_type, plugin_key, **kwargs):
    class_path = getattr(settings, plugin_type).get(plugin_key)
    if class_path is not None:
        return import_class(class_path)(plugin_key, plugin_type, **kwargs)
