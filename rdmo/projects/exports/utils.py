from django.http import Http404

from rest_framework.exceptions import MethodNotAllowed

from rdmo.core.plugins import get_plugin, get_plugins


def handle_export(request, plugin_key, project, snapshot=None):
    plugin = get_export_plugin(request, plugin_key, project, snapshot)

    if request.method in ('GET', 'HEAD'):
        if not plugin.implements('render'):
            raise Http404

        return plugin.render()
    elif request.method == 'POST':
        if not plugin.implements('submit'):
            raise Http404

        return plugin.submit()
    else:
        raise MethodNotAllowed(request.method)


def handle_download(request, plugin_key, project, snapshot=None):
    if request.method != 'GET':
        raise MethodNotAllowed(request.method)

    plugin = get_export_plugin(request, plugin_key, project, snapshot)

    if not plugin.implements('download'):
        raise Http404

    return plugin.download()


def get_export_plugin(request, plugin_key, project, snapshot=None):
    plugin = get_plugin('PROJECT_EXPORTS', plugin_key, request=request, project=project, snapshot=snapshot)
    if plugin is None:
        raise Http404

    if snapshot and not plugin.snapshots:
        raise Http404

    return plugin


def get_exports(request=None, project=None):
    return {
        key: {
            'label': plugin.label,
            'description': plugin.description,
            'download': plugin.implements('download'),
            'snapshots': plugin.snapshots,
            'export_format': plugin.export_format,
            'execute_script_tags': plugin.execute_script_tags,
        }
        for key, plugin in get_plugins('PROJECT_EXPORTS', request=request, project=project).items()
    }
