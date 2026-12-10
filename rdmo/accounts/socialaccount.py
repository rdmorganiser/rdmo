from collections.abc import Callable

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser, Group
from django.forms import BooleanField

from allauth.account import app_settings
from allauth.account.internal.userkit import unicode_ci_compare
from allauth.account.models import EmailAddress
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.forms import SignupForm as AllauthSocialSignupForm
from allauth.socialaccount.models import SocialLogin

from rdmo.accounts.forms import ProfileForm
from rdmo.accounts.models import ConsentFieldValue


class SocialAccountAdapter(DefaultSocialAccountAdapter):

    def authenticate_by_email(
        self, sociallogin: SocialLogin
    ) -> tuple[AbstractUser, str] | None:
        """
        Attempts to authenticate an existing user by matching verified email
        addresses from the social login against local accounts.

        Returns a tuple of ``(user, email)`` if a match is found, or ``None``
        if authentication by email is not possible.
        """
        emails = [e.email for e in sociallogin.email_addresses if e.verified]
        for email in emails:
            if not self.can_authenticate_by_email(sociallogin, email):
                continue
            users = self._filter_users_by_email(email, prefer_verified=True, for_login=True)
            if users:
                return users[0], email
        return None

    def _filter_users_by_email(
        self,
        email: str,
        *,
        is_active: bool | None = None,
        prefer_verified: bool = False,
        for_login: bool = False,
    ) -> list:
        """Return list of users by email address

        Typically one, at most just a few in length.  First we look through
        EmailAddress table, than customisable User model table. Add results
        together avoiding SQL joins and deduplicate.

        `prefer_verified`: When looking up users by email, there can be cases where
        users with verified email addresses are preferable above users who did not
        verify their email address. The password reset is such a use case -- if
        there is a user with a verified email than that user should be returned, not
        one of the other users.
        """
        compare: Callable[[str, str], bool]
        compare = (lambda a, b: a.lower() == b.lower()) if for_login else unicode_ci_compare

        User = get_user_model()
        email = email.lower()
        mails = list(EmailAddress.objects.filter(
            email=email, user__role__member__id=settings.SITE_ID
        ).select_related("user"))
        mails = [e for e in mails if compare(e.email, email)]
        is_verified = False
        if prefer_verified:
            verified_mails = list(filter(lambda e: e.verified, mails))
            if verified_mails:
                mails = verified_mails
                is_verified = True
        users = []
        for e in mails:
            users.append(e.user)
        if app_settings.USER_MODEL_EMAIL_FIELD and not is_verified:
            q_dict = {app_settings.USER_MODEL_EMAIL_FIELD: email}
            user_qs = User.objects.filter(**q_dict, role__member__id=settings.SITE_ID)
            for user in user_qs.iterator(2000):
                user_email = getattr(user, app_settings.USER_MODEL_EMAIL_FIELD)
                if compare(user_email, email):
                    users.append(user)
        if is_active is not None:
            users = [u for u in set(users) if u.is_active == is_active]
        return list(set(users))

    def is_open_for_signup(self, request, sociallogin):
        return settings.SOCIALACCOUNT_SIGNUP

    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)

        if settings.SOCIALACCOUNT_GROUPS:
            provider = str(sociallogin.account.provider)
            groups = Group.objects.filter(name__in=settings.SOCIALACCOUNT_GROUPS.get(provider, []))
            user.groups.set(groups)

        return user


class SocialSignupForm(AllauthSocialSignupForm, ProfileForm):

    use_required_attribute = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # add a consent field, the label is added in the template
        if settings.ACCOUNT_TERMS_OF_USE:
            self.fields['consent'] = BooleanField(required=True)

    def signup(self, request, user):
        # store the consent field
        if settings.ACCOUNT_TERMS_OF_USE:
            if self.cleaned_data['consent']:
                ConsentFieldValue.create_consent(user=user, session=request.session)
