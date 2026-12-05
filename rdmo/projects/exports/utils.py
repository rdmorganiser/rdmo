from django.http import Http404

from rdmo.core.plugins import get_plugin, get_plugins


def handle_export(request, plugin_key, project, snapshot=None):
    plugin = get_plugin('PROJECT_EXPORTS', plugin_key, request=request, project=project, snapshot=snapshot)
    if plugin is None:
        raise Http404

    if snapshot and not plugin.snapshots:
        raise Http404

    if request.method == 'GET':
        if not plugin.implements('render'):
            raise Http404

        return plugin.render()
    else:
        if not plugin.implements('submit'):
            raise Http404

        return plugin.submit()


def get_exports(request=None, project=None):
    return {
        key: {
            'label': plugin.label,
            'description': plugin.description,
            'download': plugin.download,
            'snapshots': plugin.snapshots,
            'execute_script_tags': plugin.execute_script_tags
        }
        for key, plugin in get_plugins('PROJECT_EXPORTS', request=request, project=project).items()
    }
