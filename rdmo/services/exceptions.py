from django.utils.translation import gettext_lazy as _


class OauthAuthorizationRequired(Exception):
    pass


class OauthRequestError(Exception):
    def __init__(self, message=None, response=None):
        status_code = response.status_code if response is not None else None

        if message is None:
            if response is not None:
                status = f'{status_code} {response.reason or ""}'.strip()
                message = _('The service returned an error (%s).') % status
            else:
                message = _('The request to the service failed.')

        super().__init__(message)
        self.message = message
        self.response = response
        self.status_code = status_code
