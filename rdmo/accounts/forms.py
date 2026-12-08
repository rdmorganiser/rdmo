import logging

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

from .models import ConsentFieldValue

log = logging.getLogger(__name__)


class ProfileForm(forms.ModelForm):

    use_required_attribute = False

    class Meta:
        model = get_user_model()
        if settings.ACCOUNT:
            fields = ('first_name', 'last_name')
        else:
            fields = ('first_name', 'last_name', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['first_name'].widget = forms.TextInput(attrs={'placeholder': _('First name')})
        self.fields['last_name'].widget = forms.TextInput(attrs={'placeholder': _('Last name')})


class RemoveForm(forms.Form):

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user')

        super().__init__(*args, **kwargs)
        if not self.user.has_usable_password():
            self.fields.pop('password')

    email = forms.CharField(widget=forms.TextInput(attrs={'required': 'false'}))
    email.label = _('Email')

    password = forms.CharField(widget=forms.PasswordInput)
    password.label = _('Password')

    consent = forms.BooleanField(required=True)
    consent.label = _("I confirm that I want my profile to be permanently deleted. This cannot be undone!")


class AcceptConsentForm(forms.Form):

    consent = forms.BooleanField(
        label="I agree to the terms of use",
        required=True,
    )

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

        if not self.user:
            raise ValueError("A user instance is required to initialize the form.")

    def save(self, session) -> bool:
        if self.cleaned_data['consent']:
            success = ConsentFieldValue.create_consent(user=self.user, session=session)
            if not success:
                self.add_error(None, _("Your consent could not be saved. Please try again."))  # Add non-field error
            return success
        return False
