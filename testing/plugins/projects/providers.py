import json

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.utils.translation import gettext_lazy as _

from rdmo.core.plugins import PluginSession
from rdmo.projects.models import Integration, Issue, IssueResource
from rdmo.projects.providers import IssueProvider
from rdmo.services.client import OauthClient
from rdmo.services.exceptions import OauthAuthorizationRequired, OauthRequestError


class OauthIssueProvider(IssueProvider):
    label = _('OAuth provider')
    add_label = _('Add service integration')
    send_label = _('Send to service')
    description = _('This integration creates issues in an external service using OAuth.')
    webhook_description = _(
        'Use the Payload URL and the configured secret to receive updates from the external service.',
    )

    fields = [
        {
            'key': 'project_url',
            'placeholder': 'https://example.com/projects/<name>',
            'help': _('The URL of the project to send tasks to.'),
        },
        {
            'key': 'secret',
            'placeholder': 'Secret (random) string',
            'help': _('The secret for a webhook to close a task (optional).'),
            'required': False,
            'secret': True,
        },
    ]

    @property
    def session(self):
        return PluginSession(self)

    @property
    def client(self):
        return OauthClient(self, **settings.OAUTH_PROVIDER)

    def send_issue(self, issue, subject, message, attachments):
        # store the request in the session, so that it can be sent after the authorization
        self.session.set(
            'issue',
            {
                'issue_id': issue.id,
                'integration_id': self.integration.id,
                'url': self.integration.get_option_value('project_url'),
                'data': {
                    'title': subject,
                    'body': message,
                },
            },
        )

        return self.send()

    def send(self):
        issue_data = self.session.get('issue')

        try:
            response = self.client.post(issue_data['url'], json=issue_data['data'])
            remote_url = response.json()['url']
        except OauthAuthorizationRequired:
            # after the authorization, the client calls send again
            return HttpResponseRedirect(self.client.authorize(next_method='send'))
        except OauthRequestError as e:
            self.session.pop('issue')
            return self.client.render_error(_('Integration error'), e.message)
        except (ValueError, KeyError):
            self.session.pop('issue')
            return self.client.render_error(_('Integration error'), _('The service returned an invalid response.'))

        self.session.pop('issue')

        # update the issue in rdmo and redirect to the issue in the external service
        try:
            issue = Issue.objects.get(pk=issue_data['issue_id'])
            issue.status = Issue.ISSUE_STATUS_IN_PROGRESS
            issue.save()

            integration = Integration.objects.get(pk=issue_data['integration_id'])
            IssueResource.objects.create(issue=issue, integration=integration, url=remote_url)
        except ObjectDoesNotExist:
            pass

        return HttpResponseRedirect(remote_url)

    def webhook(self):
        secret = self.integration.get_option_value('secret')
        header_signature = self.request.headers.get('X-Secret')
        if secret == header_signature:
            try:
                payload = json.loads(self.request.body.decode())
            except json.decoder.JSONDecodeError as e:
                return HttpResponse(e, status=400)

            action = payload.get('action')
            url = payload.get('url')

            try:
                issue_resource = self.integration.resources.get(url=url)
                if action == 'closed':
                    issue_resource.issue.status = issue_resource.issue.ISSUE_STATUS_CLOSED
                else:
                    issue_resource.issue.status = issue_resource.issue.ISSUE_STATUS_IN_PROGRESS

                issue_resource.issue.save()
            except ObjectDoesNotExist:
                pass

            return HttpResponse(status=200)

        raise Http404
