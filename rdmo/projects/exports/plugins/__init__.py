from rdmo.core.plugins import Plugin


class Export(Plugin):
    download = False
    snapshots = False

    def __init__(self, *args, project=None, snapshot=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.project = project
        self.snapshot = snapshot

    def render(self):
        raise NotImplementedError

    def submit(self):
        raise NotImplementedError
