from django.urls import reverse

from rdmo.core.plugins import Plugin


class Export(Plugin):
    snapshots = False
    export_format = None

    def __init__(self, *args, project=None, snapshot=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.project = project
        self.snapshot = snapshot

    @property
    def next_url(self):
        if self.snapshot:
            return reverse('project_snapshot_export', args=[self.project.id, self.snapshot.id, self.key])
        else:
            return reverse('project_export', args=[self.project.id, self.key])

    def download(self):
        # returns the exported file directly, exports which implement this method are downloaded
        # from the documents area, the other exports use render and submit in the transfer area
        raise NotImplementedError

    def render(self):
        # handles GET requests to the export in the transfer area, e.g. returns the html of a form
        # (using PluginResponse.html), which is shown in the frontend
        raise NotImplementedError

    def submit(self):
        # handles POST requests to the export, e.g. the submitted form, returns the form again (with
        # errors), or a success, cancel or redirect response (see PluginResponse)
        raise NotImplementedError
