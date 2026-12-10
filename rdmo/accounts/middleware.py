"""Terms and Conditions Middleware"""
# ref: https://github.com/cyface/django-termsandconditions/blob/main/termsandconditions/middleware.py

from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.signals import user_logged_out
from django.dispatch import receiver
from django.http import HttpResponseRedirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.cache import add_never_cache_headers

from .models import ConsentFieldValue


@receiver(user_logged_out)
def mark_logged_out(sender, request, **kwargs):
    request.rdmo_logged_out = True


class LogoutStorageMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not getattr(request, 'rdmo_logged_out', False) or not isinstance(response, HttpResponseRedirect):
            return response

        destination = urlsplit(request.build_absolute_uri(response.url))
        if (
            destination.scheme == request.scheme
            and destination.netloc == request.get_host()
            and destination.path in (reverse('home'), reverse('account_login'))
        ):
            return response

        response.content = render_to_string('account/logout_redirect.html', {'redirect_url': response.url}, request)
        response.status_code = 200
        del response['Location']
        add_never_cache_headers(response)
        return response


class TermsAndConditionsRedirectMiddleware:
    """Middleware to ensure terms and conditions have been accepted."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            settings.ACCOUNT_TERMS_OF_USE  # Terms enforcement enabled
            and request.user.is_authenticated
            and self.is_path_protected(request.path)
            and not ConsentFieldValue.has_accepted_terms(request.user, request.session)
        ):
            return HttpResponseRedirect(reverse("terms_of_use_accept"))

        # Proceed with the response for non-protected paths or accepted terms
        return self.get_response(request)

    @staticmethod
    def is_path_protected(path):
        # all paths should be protected, except what is excluded here
        return not (
                path == reverse("terms_of_use_accept") or
                any(path.startswith(prefix) for prefix in settings.ACCOUNT_TERMS_OF_USE_EXCLUDE_URL_PREFIXES) or
                any(substring in path for substring in settings.ACCOUNT_TERMS_OF_USE_EXCLUDE_URL_CONTAINS) or
                path in settings.ACCOUNT_TERMS_OF_USE_EXCLUDE_URLS
        )
