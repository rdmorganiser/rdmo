from django.conf import settings
from django.contrib.sites.models import Site
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _

from rdmo.core.models import Model as RDMOTimeStampedModel
from rdmo.core.utils import parse_date_from_string

CONSENT_SESSION_KEY = 'user_has_consented'
CONSENT_SESSION_DATE_KEY = 'user_has_consented_for_date'


class ConsentFieldValue(RDMOTimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    consent = models.BooleanField(
        default=False,
        help_text=_('Designates whether the user has agreed to the terms of use.'),
        verbose_name=_('Consent'),
    )

    class Meta:
        ordering = ('user',)
        verbose_name = _('Consent field value')
        verbose_name_plural = _('Consent field values')

    def __str__(self):
        return self.user.username

    @classmethod
    def create_consent(cls, user, session=None) -> bool:
        obj, _created = cls.objects.update_or_create(user=user, defaults={'consent': True})

        # Validate consent before storing in session
        has_valid_consent = (
            obj.is_consent_valid()
            if settings.ACCOUNT_TERMS_OF_USE_DATE is not None
            else True  # If terms update date is not enforced, any consent is valid
        )

        if has_valid_consent:
            if session is not None:
                session[CONSENT_SESSION_KEY] = True
                session[CONSENT_SESSION_DATE_KEY] = settings.ACCOUNT_TERMS_OF_USE_DATE
            return True

        obj.delete()  # Remove when consent is outdated
        return False

    @classmethod
    def has_accepted_terms(cls, user, session) -> bool:
        if not settings.ACCOUNT_TERMS_OF_USE:
            return True  # If terms are disabled, assume accepted.

        # Only use a cached result for the terms version for which it was computed.
        # Existing sessions without the date key are deliberately recalculated once.
        if (
            CONSENT_SESSION_KEY in session
            and CONSENT_SESSION_DATE_KEY in session
            and session[CONSENT_SESSION_DATE_KEY] == settings.ACCOUNT_TERMS_OF_USE_DATE
        ):
            return session[CONSENT_SESSION_KEY]

        consent = cls.objects.filter(user=user).only('updated').first()
        has_valid_consent = (
            consent.is_consent_valid() if consent and settings.ACCOUNT_TERMS_OF_USE_DATE is not None else bool(consent)
        )

        session[CONSENT_SESSION_KEY] = has_valid_consent  # Cache result
        session[CONSENT_SESSION_DATE_KEY] = settings.ACCOUNT_TERMS_OF_USE_DATE
        return has_valid_consent

    def is_consent_valid(self) -> bool:
        # optionally check if the terms are outdated
        latest_terms_version_date = parse_date_from_string(settings.ACCOUNT_TERMS_OF_USE_DATE)
        # Compare only dates (ignores time)
        return self.updated and (self.updated.date() >= latest_terms_version_date)


class Role(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    member = models.ManyToManyField(
        Site,
        related_name='members',
        blank=True,
        verbose_name=_('Member'),
        help_text=_('The sites for which this user is a member.'),
    )
    manager = models.ManyToManyField(
        Site,
        related_name='managers',
        blank=True,
        verbose_name=_('Manager'),
        help_text=_('The sites for which this user is a manager.'),
    )
    editor = models.ManyToManyField(
        Site,
        related_name='editors',
        blank=True,
        verbose_name=_('Editor'),
        help_text=_('The sites for which this user is an editor.'),
    )
    reviewer = models.ManyToManyField(
        Site,
        related_name='reviewers',
        blank=True,
        verbose_name=_('Reviewer'),
        help_text=_('The sites for which this user is a reviewer.'),
    )

    class Meta:
        ordering = ('user',)
        verbose_name = _('Role')
        verbose_name_plural = _('Roles')

    def __str__(self):
        return self.user.username

    @cached_property
    def is_editor(self):
        return self.editor.filter(id=settings.SITE_ID).exists()

    @cached_property
    def is_reviewer(self):
        return self.reviewer.filter(id=settings.SITE_ID).exists()

    @cached_property
    def is_site_manager(self):
        return self.manager.filter(id=settings.SITE_ID).exists()

    @cached_property
    def manager_set(self):
        return {site.id for site in self.manager.all()}


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def post_save_user(sender, **kwargs):
    if not kwargs.get('raw', False):
        user = kwargs['instance']
        current_site = Site.objects.get_current()

        try:
            role = user.role
        except Role.DoesNotExist:
            role = Role(user=user)
            role.save()

        if current_site not in role.member.all():
            role.member.add(current_site)
