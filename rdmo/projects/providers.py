from django.urls import reverse

from rdmo.core.plugins import Plugin


class IssueProvider(Plugin):

    add_label = None
    send_label = None
    webhook_description = None

    fields = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.request = None
        self.integration = None

    def send_issue(self, issue, subject, message, attachments):
        raise NotImplementedError

    def webhook(self):
        raise NotImplementedError

    def get_webhook_data(self):
        path = reverse('integration_webhook', args=[self.integration.project_id, self.integration.id])
        webhook_data = {
            'url': self.request.build_absolute_uri(path) if self.request else path
        }

        if self.webhook_description is not None:
            webhook_data['description'] = self.webhook_description

        return webhook_data
