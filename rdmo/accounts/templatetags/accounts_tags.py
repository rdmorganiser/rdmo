from django import template
from django.utils.translation import gettext_lazy as _

from ..utils import get_full_name

register = template.Library()


@register.simple_tag()
def full_name(user):
    return get_full_name(user)


@register.simple_tag(takes_context=True)
def get_inactive_providers(context=None):
    from allauth.socialaccount.templatetags.socialaccount import get_providers

    context = context or {}

    if 'form' in context:
        accounts = context['form'].accounts
        providers = [account.provider for account in accounts]
        return [
            provider
            for provider in get_providers(context)
            if provider.id not in providers
        ]


@register.simple_tag(takes_context=True)
def get_current_provider_ids(context=None):

    context = context or {}

    if 'form' in context:
        try:
            return [account.provider for account in context['form'].accounts]
        except (KeyError, AttributeError):
            return []


@register.simple_tag()
def sign_in_text(provider_name):
    return _('Sign in with %s') % provider_name
