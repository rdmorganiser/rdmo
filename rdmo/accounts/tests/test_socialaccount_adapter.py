import pytest

from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site

from allauth.account.internal.userkit import filter_users_by_email
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount, SocialApp, SocialLogin
from allauth.socialaccount.providers.dummy.provider import DummyProvider

from rdmo.accounts.socialaccount import SocialAccountAdapter

pytestmark = pytest.mark.django_db


@pytest.fixture
def email_login(settings, rf):
    settings.SOCIALACCOUNT_EMAIL_AUTHENTICATION = False
    settings.SOCIALACCOUNT_PROVIDERS = {'dummy': {'EMAIL_AUTHENTICATION': True}}
    return SocialLogin(
        user=get_user_model()(),
        account=SocialAccount(provider='dummy', uid='email-match-test'),
        provider=DummyProvider(rf.get('/')),
        email_addresses=[EmailAddress(email='shared@example.test', verified=True)],
    )


@pytest.fixture
def site_user(settings):
    current = Site.objects.create(domain='matching.example.test', name='Current')
    other = Site.objects.create(domain='other.example.test', name='Other')
    settings.SITE_ID = current.pk

    def create(username, *, current_site=True, email='shared@example.test', address=None, verified=False):
        user = get_user_model().objects.create_user(username=f'email-match-{username}', email=email)
        user.role.member.set([current if current_site else other])
        if address:
            EmailAddress.objects.create(user=user, email=address, verified=verified)
        return user

    return create


@pytest.mark.parametrize('source', ['user', 'address', 'both'])
def test_unique_match(email_login, site_user, source):
    user = site_user(
        'candidate',
        email='shared@example.test' if source != 'address' else '',
        address='shared@example.test' if source != 'user' else None,
    )
    if source == 'both':
        EmailAddress.objects.create(user=user, email='secondary@example.test')
    assert SocialAccountAdapter().authenticate_by_email(email_login) == (user, 'shared@example.test')


def test_other_site_only(email_login, site_user):
    site_user('other', current_site=False, address='shared@example.test', verified=True)
    assert SocialAccountAdapter().authenticate_by_email(email_login) is None


def test_no_match(email_login, site_user):
    site_user('different', email='different@example.test')
    assert SocialAccountAdapter().authenticate_by_email(email_login) is None


def test_other_site_verified_match_does_not_hide_current_site(email_login, site_user):
    site_user('other', current_site=False, address='shared@example.test', verified=True)
    user = site_user('current')
    assert SocialAccountAdapter().authenticate_by_email(email_login) == (user, 'shared@example.test')


@pytest.mark.parametrize('verified', [False, True])
def test_current_site_selection_preserves_allauth(email_login, site_user, verified):
    site_user('first')
    site_user('second', email='', address='shared@example.test', verified=verified)
    expected = filter_users_by_email('shared@example.test', prefer_verified=True, for_login=True)[0]
    assert SocialAccountAdapter().authenticate_by_email(email_login) == (expected, 'shared@example.test')


@pytest.mark.parametrize('email', ['shared@example.test', 'SHARED@Example.Test'])
@pytest.mark.parametrize('source', ['user', 'address'])
def test_email_matching_preserves_allauth(email_login, site_user, email, source):
    user = site_user('candidate', email=email if source == 'user' else '',
                     address=email if source == 'address' else None)
    EmailAddress.objects.filter(user=user).update(email=email)
    expected = filter_users_by_email('shared@example.test', prefer_verified=True, for_login=True)
    assert SocialAccountAdapter()._filter_users_by_email(
        'shared@example.test', prefer_verified=True, for_login=True
    ) == expected


def test_unverified_incoming_email(email_login, site_user):
    site_user('candidate')
    email_login.email_addresses[0].verified = False
    assert SocialAccountAdapter().authenticate_by_email(email_login) is None


@pytest.mark.parametrize('level', ['provider', 'app'])
def test_disabled_provider_email_authentication(settings, email_login, site_user, level):
    site_user('candidate')
    if level == 'provider':
        settings.SOCIALACCOUNT_PROVIDERS = {'dummy': {'EMAIL_AUTHENTICATION': False}}
    else:
        email_login.provider.app = SocialApp(settings={'email_authentication': False})
    assert SocialAccountAdapter().authenticate_by_email(email_login) is None


def test_site_id_is_read_dynamically(settings, email_login, site_user):
    first = site_user('first')
    second = site_user('second', current_site=False)
    adapter = SocialAccountAdapter()
    assert adapter.authenticate_by_email(email_login) == (first, 'shared@example.test')
    settings.SITE_ID = second.role.member.get().pk
    assert adapter.authenticate_by_email(email_login) == (second, 'shared@example.test')


def test_lookup_uses_adapter(email_login, site_user):
    site_user('other', current_site=False, address='shared@example.test', verified=True)
    user = site_user('current')
    email_login.lookup()
    assert email_login.user == user


def test_connected_identity_bypasses_email_matching(email_login, site_user, mocker):
    user = site_user('connected', current_site=False, email='connected@example.test')
    SocialAccount.objects.create(user=user, provider='dummy', uid=email_login.account.uid)
    authenticate = mocker.spy(SocialAccountAdapter, 'authenticate_by_email')
    email_login.lookup()
    assert email_login.user == user
    authenticate.assert_not_called()
