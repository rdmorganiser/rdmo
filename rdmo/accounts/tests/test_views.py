import re
from datetime import timedelta

import pytest

from django.contrib.auth import SESSION_KEY
from django.core import mail
from django.db.models import ObjectDoesNotExist
from django.urls import reverse
from django.urls.exceptions import NoReverseMatch
from django.utils import timezone

from pytest_django.asserts import (
    assertContains,
    assertNotContains,
    assertRedirects,
    assertTemplateNotUsed,
    assertTemplateUsed,
)

from rdmo.accounts.models import CONSENT_SESSION_DATE_KEY, CONSENT_SESSION_KEY, ConsentFieldValue

from .helpers import override_account_settings, reload_urls

users = (
    ('editor', 'editor'),
    ('reviewer', 'reviewer'),
    ('user', 'user'),
    ('site', 'site'),
    ('api', 'api'),
    ('anonymous', None),
)

other_site_users = (
    'foo-user',
    'foo-manager',
    'foo-editor',
    'foo-reviewer',
    'bar-user',
    'bar-manager',
    'bar-editor',
    'bar-reviewer',
)

users += tuple(zip(other_site_users, other_site_users, strict=True))  # add (other site users and passwords)

boolean_toggle = (True, False)


@pytest.fixture(autouse=True, scope='module')
def _reload_urls_at_teardown():
    '''Clear the url cache after the test function.'''
    yield
    reload_urls('rdmo.accounts.urls')


@pytest.mark.parametrize('profile_update', boolean_toggle)
def test_get_profile_update(db, client, settings, django_user_model, profile_update):
    """
    An authorized GET request to the profile update form returns the form.
    """
    settings.PROFILE_UPDATE = profile_update
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')

    url = reverse('profile_update')
    response = client.get(url)
    assert response.status_code == 200
    if settings.PROFILE_UPDATE:
        assertTemplateUsed(response, 'profile/profile_update_form.html')
    else:
        assertTemplateUsed(response, 'profile/profile_update_closed.html')


@pytest.mark.parametrize('profile_update', boolean_toggle)
def test_get_profile_update_redirect(db, client, settings, django_user_model, profile_update):
    """
    An unauthorized GET request to the profile update form gets
    redirected to login.
    """
    settings.PROFILE_UPDATE = profile_update
    reload_urls('rdmo.accounts.urls')

    client.logout()
    # anynoumous user will be redirected to login in any case
    url = reverse('profile_update')
    response = client.get(url)
    assert response.status_code == 302
    assert response.url == reverse('account_login') + '?next=' + url


@pytest.mark.parametrize('profile_update', boolean_toggle)
def test_post_profile_update(db, client, settings, django_user_model, profile_update):
    """
    An authorized POST request to the profile update form updates the
    user and redirects to home.
    """
    settings.PROFILE_UPDATE = profile_update
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')

    user = django_user_model.objects.get(username='user')
    original_name = (user.first_name, user.last_name)
    original_email = user.email

    url = reverse('profile_update')
    data = {
        'email': 'test@example.com',
        'first_name': 'Albert',
        'last_name': 'Admin',
    }
    response = client.post(url, data)
    user.refresh_from_db()

    assert user.email == original_email
    if settings.PROFILE_UPDATE:
        assert response.status_code == 302
        assert response.url == reverse('home')
        assert (user.first_name, user.last_name) == (data['first_name'], data['last_name'])
    else:
        assert response.status_code == 200
        assert (user.first_name, user.last_name) == original_name


@pytest.mark.parametrize('profile_update', boolean_toggle)
def test_post_profile_update_cancel(db, client, settings, django_user_model, profile_update):
    """
    An authorized POST request to the profile update form updates with
    cancel redirects to home.
    """
    settings.PROFILE_UPDATE = profile_update
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')

    url = reverse('profile_update')
    data = {
        'email': 'test@example.com',
        'first_name': 'Albert',
        'last_name': 'Admin',
        'cancel': 'cancel',
    }
    response = client.post(url, data)

    if settings.PROFILE_UPDATE:
        assert response.status_code == 302
        assert response.url == reverse('home')
    else:
        assert response.status_code == 200


@pytest.mark.parametrize('profile_update', boolean_toggle)
def test_post_profile_update_cancel2(db, client, settings, django_user_model, profile_update):
    """
    An authorized POST request to the profile update form updates with
    cancel and the next field redirects to the given url.
    """
    settings.PROFILE_UPDATE = profile_update
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')

    url = reverse('profile_update')
    data = {
        'email': 'test@example.com',
        'first_name': 'Albert',
        'last_name': 'Admin',
        'cancel': 'cancel',
        'next': reverse('projects'),
    }
    response = client.post(url, data)

    if settings.PROFILE_UPDATE:
        assert response.status_code == 302
        assert response.url == reverse('projects')
    else:
        assert response.status_code == 200


@pytest.mark.parametrize('profile_update', boolean_toggle)
def test_post_profile_update_next(db, client, settings, django_user_model, profile_update):
    """
    An authorized POST request to the profile update form with next field
    updates the user and redirects to the given url.
    """
    settings.PROFILE_UPDATE = profile_update
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')

    user = django_user_model.objects.get(username='user')
    original_name = (user.first_name, user.last_name)
    original_email = user.email

    url = reverse('profile_update')
    data = {
        'email': 'test@example.com',
        'first_name': 'Albert',
        'last_name': 'Admin',
        'next': reverse('projects'),
    }
    response = client.post(url, data)
    user.refresh_from_db()

    assert user.email == original_email
    if settings.PROFILE_UPDATE:
        assert response.status_code == 302
        assert response.url == reverse('projects')
        assert (user.first_name, user.last_name) == (data['first_name'], data['last_name'])
    else:
        assert response.status_code == 200
        assert (user.first_name, user.last_name) == original_name


@pytest.mark.parametrize('profile_update', boolean_toggle)
def test_post_profile_update_next2(db, client, settings, django_user_model, profile_update):
    """
    An authorized POST request to the profile update form with next
    field set to profile_update updates the user and redirects to home.
    """
    settings.PROFILE_UPDATE = profile_update
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')

    user = django_user_model.objects.get(username='user')
    original_name = (user.first_name, user.last_name)
    original_email = user.email

    url = reverse('profile_update')
    data = {
        'email': 'test@example.com',
        'first_name': 'Albert',
        'last_name': 'Admin',
        'next': reverse('profile_update'),
    }
    response = client.post(url, data)
    user.refresh_from_db()

    assert user.email == original_email
    if settings.PROFILE_UPDATE:
        assert response.status_code == 302
        assert response.url == reverse('home')
        assert (user.first_name, user.last_name) == (data['first_name'], data['last_name'])
    else:
        assert response.status_code == 200
        assert (user.first_name, user.last_name) == original_name


@pytest.mark.parametrize('account', boolean_toggle)
def test_password_change_get(db, client, settings, account):
    """
    An authorized GET request to the password change form returns the form.
    """
    settings.ACCOUNT = account
    reload_urls('rdmo.accounts.urls')

    # independent of the setting, the reverse url exists
    client.login(username='user', password='user')

    if settings.ACCOUNT:
        url = reverse('account_change_password')
        response = client.get(url)
        assert response.status_code == 200
    else:
        with pytest.raises(NoReverseMatch):
            reverse('account_change_password')


@pytest.mark.parametrize('account', boolean_toggle)
def test_password_change_post(db, client, settings, account):
    """
    An authorized POST request to the password change form updates the
    password and redirects to home.
    """
    settings.ACCOUNT = account
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')
    if settings.ACCOUNT:
        url = reverse('account_change_password')
        data = {
            'old_password': 'user',
            'new_password1': 'resu',
            'new_password2': 'resu',
        }
        response = client.post(url, data)
        assert response.status_code == 200
    else:
        with pytest.raises(NoReverseMatch):
            reverse('account_change_password')


@pytest.mark.parametrize('account', boolean_toggle)
def test_password_reset_get(db, client, settings, account):
    """
    A GET request to the password reset form returns the form.
    """
    settings.ACCOUNT = account
    reload_urls('rdmo.accounts.urls')

    if settings.ACCOUNT:
        url = reverse('account_reset_password')
        response = client.get(url)
        assert response.status_code == 200
    else:
        with pytest.raises(NoReverseMatch):
            reverse('account_reset_password')


@pytest.mark.parametrize('account', boolean_toggle)
def test_password_reset_post_invalid(db, client, settings, account):
    """
    A POST request to the password reset form with an invalid mail address
    sends no mail.
    """
    settings.ACCOUNT = account
    reload_urls('rdmo.accounts.urls')

    if settings.ACCOUNT:
        url = reverse('account_reset_password')
        data = {'email': 'wrong@example.com'}
        response = client.post(url, data)
        assert response.status_code == 200
        assert len(mail.outbox) == 0
    else:
        with pytest.raises(NoReverseMatch):
            reverse('account_reset_password')


@pytest.mark.urls('rdmo.accounts.urls')
@pytest.mark.parametrize('account', boolean_toggle)
def test_password_reset_post_valid(db, client, settings, account):
    """
    A POST request to the password reset form with an invalid mail address
    sends a mail with a correct link.
    """
    settings.ACCOUNT = account
    reload_urls('rdmo.accounts.urls')

    if settings.ACCOUNT:
        url = reverse('account_reset_password')
        data = {'email': 'user@example.com'}
        response = client.post(url, data)
        assert response.status_code == 302
        assert response.url == reverse('account_reset_password_done')
        assert len(mail.outbox) == 1

        # get the link from the mail
        complicated_regex = r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\(\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
        urls = re.findall(complicated_regex, mail.outbox[0].body)
        assert len(urls) == 1

        # get the password_reset page
        response = client.get(urls[0])
        assert response.status_code == 302
        assert response.url == reverse('account_reset_password_from_key', args=['4', 'set-password'])
    else:
        with pytest.raises(NoReverseMatch):
            reverse('account_reset_password')


@pytest.mark.parametrize('profile_delete', boolean_toggle)
def test_remove_user_get(db, client, settings, django_user_model, profile_delete):
    settings.PROFILE_DELETE = profile_delete
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')
    url = reverse('profile_remove')
    response = client.get(url)

    assert response.status_code == 200
    if settings.PROFILE_DELETE:
        assertTemplateUsed(response, 'profile/profile_remove_form.html')
    else:
        assertTemplateUsed(response, 'profile/profile_remove_closed.html')


@pytest.mark.parametrize('profile_delete', boolean_toggle)
def test_remove_user_post(db, client, settings, django_user_model, profile_delete):
    settings.PROFILE_DELETE = profile_delete
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')
    url = reverse('profile_remove')
    data = {
        'email': 'user@example.com',
        'password': 'user',
        'consent': True,
    }
    response = client.post(url, data)

    assert response.status_code == 200
    if settings.PROFILE_DELETE:
        assertTemplateUsed(response, 'profile/profile_remove_success.html')
        with pytest.raises(ObjectDoesNotExist):
            django_user_model.objects.get(username='user')
    else:
        assertTemplateUsed(response, 'profile/profile_remove_closed.html')
        assert django_user_model.objects.get(username='user')


@pytest.mark.parametrize('profile_delete', boolean_toggle)
def test_remove_user_post_invalid_email(db, client, settings, django_user_model, profile_delete):
    settings.PROFILE_DELETE = profile_delete
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')
    url = reverse('profile_remove')
    data = {
        'email': 'invalid',
        'password': 'user',
        'consent': True,
    }
    response = client.post(url, data)

    assert response.status_code == 200
    assert django_user_model.objects.get(username='user')
    if settings.PROFILE_DELETE:
        assertTemplateUsed(response, 'profile/profile_remove_failed.html')
    else:
        assertTemplateUsed(response, 'profile/profile_remove_closed.html')


@pytest.mark.parametrize('profile_delete', boolean_toggle)
def test_remove_user_post_invalid_password(db, client, settings, django_user_model, profile_delete):
    settings.PROFILE_DELETE = profile_delete
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')
    url = reverse('profile_remove')
    data = {
        'email': 'user@example.com',
        'password': 'invalid',
        'consent': True,
    }
    response = client.post(url, data)

    assert response.status_code == 200
    assert django_user_model.objects.get(username='user')
    if settings.PROFILE_DELETE:
        assertTemplateUsed(response, 'profile/profile_remove_failed.html')
    else:
        assertTemplateUsed(response, 'profile/profile_remove_closed.html')


@pytest.mark.parametrize('profile_delete', boolean_toggle)
def test_remove_user_post_invalid_consent(db, client, settings, django_user_model, profile_delete):
    settings.PROFILE_DELETE = profile_delete
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')
    url = reverse('profile_remove')
    data = {
        'email': 'user@example.com',
        'password': 'user',
        'consent': False,
    }

    response = client.post(url, data)
    assert response.status_code == 200
    if settings.PROFILE_DELETE:
        assertTemplateUsed(response, 'profile/profile_remove_form.html')
        assert response.context['form'].errors['consent'] == ['This field is required.']  # check if consent is required
    else:
        assertTemplateUsed(response, 'profile/profile_remove_closed.html')


@pytest.mark.parametrize('profile_delete', boolean_toggle)
def test_remove_a_user_without_usable_password_post(db, client, settings, django_user_model, profile_delete):
    settings.PROFILE_DELETE = profile_delete
    reload_urls('rdmo.accounts.urls')

    user = django_user_model.objects.get(username='user', email='user@example.com')
    user.set_unusable_password()
    user.save()

    client.force_login(user=user)  # login without password
    url = reverse('profile_remove')
    data = {
        'email': user.email,
        'consent': True,
    }
    response = client.post(url, data)

    assert response.status_code == 200
    if settings.PROFILE_DELETE:
        assertTemplateUsed(response, 'profile/profile_remove_success.html')
        with pytest.raises(ObjectDoesNotExist):
            django_user_model.objects.get(pk=user.pk)
    else:
        assertTemplateUsed(response, 'profile/profile_remove_closed.html')
    client.logout()


@pytest.mark.parametrize('profile_delete', boolean_toggle)
def test_remove_a_user_without_usable_password_post_invalid_email(db, client, settings,
                                                                  django_user_model, profile_delete):
    settings.PROFILE_DELETE = profile_delete
    reload_urls('rdmo.accounts.urls')

    user = django_user_model.objects.get(username='user', email='user@example.com')
    user.set_unusable_password()
    user.save()

    client.force_login(user=user)  # login without password
    url = reverse('profile_remove')
    data = {
        'email': 'invalid',
        'consent': True,
    }
    response = client.post(url, data)

    assert response.status_code == 200
    django_user_model.objects.get(pk=user.pk)
    if settings.PROFILE_DELETE:
        assertTemplateUsed(response, 'profile/profile_remove_failed.html')
    else:
        assertTemplateUsed(response, 'profile/profile_remove_closed.html')
    client.logout()


@pytest.mark.parametrize('profile_delete', boolean_toggle)
def test_remove_a_user_without_usable_password_post_empty_email(db, client, settings,
                                                                django_user_model, profile_delete):
    settings.PROFILE_DELETE = profile_delete
    reload_urls('rdmo.accounts.urls')

    user = django_user_model.objects.get(username='user', email='user@example.com')
    user.set_unusable_password()
    user.save()

    client.force_login(user=user)  # login without password
    url = reverse('profile_remove')
    data = {
        'email': '',
        'consent': True,
    }
    response = client.post(url, data)

    assert response.status_code == 200
    assert django_user_model.objects.get(pk=user.pk)
    if settings.PROFILE_DELETE:
        assertTemplateUsed(response, 'profile/profile_remove_form.html')
        assert response.context['form'].errors['email'] == ['This field is required.']  # check if email is required
    else:
        assertTemplateUsed(response, 'profile/profile_remove_closed.html')
    client.logout()


@pytest.mark.parametrize('profile_delete', boolean_toggle)
def test_remove_a_user_without_usable_password_post_invalid_consent(db, client, settings,
                                                                    django_user_model, profile_delete):
    settings.PROFILE_DELETE = profile_delete
    reload_urls('rdmo.accounts.urls')

    user = django_user_model.objects.get(username='user', email='user@example.com')
    user.set_unusable_password()
    user.save()

    client.force_login(user=user)  # login without password
    url = reverse('profile_remove')
    data = {
        'email': user.email,
        'consent': False,
    }
    response = client.post(url, data)

    assert response.status_code == 200
    assert django_user_model.objects.get(pk=user.pk)
    if settings.PROFILE_DELETE:
        assertTemplateUsed(response, 'profile/profile_remove_form.html')
        assert response.context['form'].errors['consent'] == ['This field is required.']  # check if consent is required
    else:
        assertTemplateUsed(response, 'profile/profile_remove_closed.html')
    client.logout()


@pytest.mark.parametrize('account_signup', boolean_toggle)
def test_signup(db, client, settings, account_signup):
    settings.ACCOUNT_SIGNUP = account_signup
    reload_urls('rdmo.accounts.urls')

    url = reverse('account_signup')

    response = client.post(url, {
        'email': 'test@example.com',
        'username': 'test',
        'first_name': 'test',
        'last_name': 'test',
        'password1': 'test',
        'password2': 'test',
    })

    if settings.ACCOUNT_SIGNUP:
        assert response.status_code == 302
        assert response.url == '/'
    else:
        assert response.status_code == 200


@pytest.mark.parametrize('account_signup', boolean_toggle)
def test_signup_next(db, client, settings, account_signup):
    settings.ACCOUNT_SIGNUP = account_signup
    reload_urls('rdmo.accounts.urls')

    url = reverse('account_signup') + '?next=/about/'
    response = client.post(url, {
        'email': 'test@example.com',
        'username': 'test',
        'first_name': 'test',
        'last_name': 'test',
        'password1': 'test',
        'password2': 'test',
    })

    if settings.ACCOUNT_SIGNUP:
        assert response.status_code == 302
        assert response.url == '/about/'
    else:
        assert response.status_code == 200


@pytest.mark.parametrize('account_terms_of_use', boolean_toggle)
@pytest.mark.parametrize('username,password', users)
def test_view_terms_of_use(db, client, settings, username, password, account_terms_of_use):
    settings.ACCOUNT_TERMS_OF_USE = account_terms_of_use
    reload_urls('rdmo.accounts.urls')

    client.login(username=username, password=password)
    if settings.ACCOUNT_TERMS_OF_USE:
        url = reverse('terms_of_use')
        response = client.get(url)
        assert response.status_code == 200
        assertTemplateUsed(response, 'account/terms_of_use.html')
    else:
        with pytest.raises(NoReverseMatch):
            reverse('terms_of_use')


@pytest.mark.parametrize('account_allow_user_token', boolean_toggle)
def test_token_get_for_user(db, client, settings, account_allow_user_token):
    settings.ACCOUNT_ALLOW_USER_TOKEN = account_allow_user_token
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')

    if settings.ACCOUNT_ALLOW_USER_TOKEN:
        url = reverse('account_token')
        response = client.get(url)
        assert response.status_code == 200
    else:
        with pytest.raises(NoReverseMatch):
            reverse('account_token')


@pytest.mark.parametrize('account_allow_user_token', boolean_toggle)
def test_token_get_for_anonymous(db, client, settings, account_allow_user_token):
    settings.ACCOUNT_ALLOW_USER_TOKEN = account_allow_user_token
    reload_urls('rdmo.accounts.urls')
    client.login(username='anonymous', password=None)

    if settings.ACCOUNT_ALLOW_USER_TOKEN:
        url = reverse('account_token')
        response = client.get(url)
        assert response.status_code == 302
        assert response.url == reverse('account_login') + '?next=' + url
    else:
        with pytest.raises(NoReverseMatch):
            reverse('account_token')


@pytest.mark.parametrize('account_allow_user_token', boolean_toggle)
def test_token_post_for_user(db, client, settings, account_allow_user_token):
    settings.ACCOUNT_ALLOW_USER_TOKEN = account_allow_user_token
    reload_urls('rdmo.accounts.urls')
    client.login(username='user', password='user')

    if settings.ACCOUNT_ALLOW_USER_TOKEN:
        url = reverse('account_token')
        response = client.post(url)
        assert response.status_code == 200
    else:
        with pytest.raises(NoReverseMatch):
            reverse('account_token')


@pytest.mark.parametrize('account_allow_user_token', boolean_toggle)
def test_token_post_for_anonymous(db, client, settings, account_allow_user_token):
    settings.ACCOUNT_ALLOW_USER_TOKEN = account_allow_user_token
    reload_urls('rdmo.accounts.urls')
    client.login(username='anonymous', password=None)

    if settings.ACCOUNT_ALLOW_USER_TOKEN:
        url = reverse('account_token')
        response = client.post(url)
        assert response.status_code == 302
        assert response.url == reverse('account_login') + '?next=' + url
    else:
        with pytest.raises(NoReverseMatch):
            reverse('account_token')


@pytest.mark.parametrize('login_form', boolean_toggle)
@pytest.mark.parametrize('username,password', users)
def test_home_login_form(db, client, settings, login_form, username, password):
    settings.LOGIN_FORM = login_form
    reload_urls('rdmo.accounts.urls')
    # Anonymous user lands on home
    client.login(username='anonymous', password=None)
    url = reverse('home')
    response = client.get(url)

    assert response.status_code == 200
    if settings.LOGIN_FORM:
        assertContains(response, f'<form method="post" action="{reverse("account_login")}"')
    else:
        assertNotContains(response, f'<form method="post" action="{reverse("account_login")}"')


@pytest.mark.parametrize('shibboleth', boolean_toggle)
@pytest.mark.parametrize('username,password', users)
def test_shibboleth_for_home_url(db, client, settings, shibboleth, username, password):
    settings.SHIBBOLETH = shibboleth
    settings.ACCOUNT = False
    reload_urls('rdmo.accounts.urls')
    # Anonymous user lands on home
    client.login(username='anonymous', password=None)
    url = reverse('home')
    response = client.get(url)

    if settings.SHIBBOLETH:
        # Anyonymous user is redirected to login
        assert response.status_code == 200
        assertContains(response, 'href="' + reverse('shibboleth_login'))


def test_shibboleth_login_view(db, client, login):
    shibboleth_login_url = '/shibboleth/login'
    with override_account_settings(SHIBBOLETH=True, SHIBBOLETH_LOGIN_URL=shibboleth_login_url):
        url = reverse('shibboleth_login')
        response = client.get(url)
        assertRedirects(response, f'{shibboleth_login_url}?target={url}', fetch_redirect_response=False)

        login('user')
        response = client.get(url)
        assertRedirects(response, reverse('projects'))


def test_shibboleth_for_projects_url(db, client, login):
    with override_account_settings(
        SHIBBOLETH=True,
        ACCOUNT=False,
        SOCIALACCOUNT=False,
        LOGIN_FORM=False,
    ):
        projects_url = reverse('projects')
        login_url = reverse('account_login')
        response = client.get(projects_url)
        assertRedirects(response, f'{login_url}?next={projects_url}', fetch_redirect_response=False)

        response = client.get(response.url)
        assertContains(response, f'href="{reverse("shibboleth_login")}"')
        assertTemplateNotUsed(response, 'account/login_form.html')

        login('user')
        assert client.get(projects_url).status_code == 200


@pytest.mark.parametrize('account', boolean_toggle)
def test_shibboleth_logout(db, client, settings, account):
    settings.SHIBBOLETH = True
    settings.ACCOUNT = account
    settings.SOCIALACCOUNT = False
    settings.SHIBBOLETH_USERNAME_PATTERN = None
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')
    url = reverse('shibboleth_logout')

    assert client.get(url).status_code == 405

    response = client.post(url)
    assertTemplateUsed(response, 'account/shibboleth_logout.html')
    logout_url = f'{reverse("account_logout")}?next={settings.SHIBBOLETH_LOGOUT_URL}'
    assertContains(response, f'<form id="logout-form" method="post" action="{logout_url}">')
    assert SESSION_KEY in client.session

    response = client.post(logout_url)
    assertRedirects(response, settings.SHIBBOLETH_LOGOUT_URL, fetch_redirect_response=False)
    assert SESSION_KEY not in client.session


def test_shibboleth_logout_username_pattern_does_not_match(db, client, settings):
    settings.SHIBBOLETH = True
    settings.ACCOUNT = False
    settings.SOCIALACCOUNT = False
    settings.SHIBBOLETH_USERNAME_PATTERN = r'@example.com$'
    reload_urls('rdmo.accounts.urls')

    client.login(username='user', password='user')
    response = client.post(reverse('shibboleth_logout'), follow=True)

    assert response.redirect_chain == [
        (reverse('account_logout'), 307),
        (settings.LOGIN_REDIRECT_URL, 302),
    ]
    assert SESSION_KEY not in client.session


def test_navigation_uses_logout_form_without_allauth(db, client, settings):
    settings.ACCOUNT = False
    settings.SOCIALACCOUNT = False

    client.login(username='user', password='user')
    response = client.get(reverse('about'))

    assertContains(response, f'<form class="d-inline" action="{settings.LOGOUT_URL}" method="POST">')


@pytest.mark.parametrize('username,password', users)
@pytest.mark.usefixtures('enable_terms_of_use')
def test_terms_of_use_middleware_redirect_and_accept(db, client, django_user_model, username, password):
    # Arrange with enable_terms_of_use

    # Ensure there are no existing consent entries for the user
    user = django_user_model.objects.get(username=username) if password else None
    if user:
        ConsentFieldValue.objects.filter(user=user).delete()

    # Act - Access the home page
    client.login(username=username, password=password)
    response = client.get(reverse('projects'))

    # Assert - Middleware should redirect to terms_of_use_accept
    if password is not None:
        assertRedirects(response, reverse('terms_of_use_accept'))

        # Session should not yet have consent
        assert not client.session.get(CONSENT_SESSION_KEY, False)
    else:
        # Anonymous user is redirected to login
        assertRedirects(response, reverse('account_login') + '?next=' + reverse('projects'))
        return  # Exit test for anonymous users

    # Act - Make a POST request to terms_of_use_accept
    response = client.post(reverse('terms_of_use_accept'), {'consent': True}, follow=True)
    assertRedirects(response, reverse('projects'))

    # Assert POST behavior, ToU accepted
    # Consent should be stored in the session and database
    assert client.session[CONSENT_SESSION_KEY] is True
    assert client.session[CONSENT_SESSION_DATE_KEY] is None
    assert ConsentFieldValue.objects.filter(user=user).exists()

    response = client.get(reverse('projects'))
    assert response.status_code == 200

    response = client.get(reverse('terms_of_use_accept'))
    assertContains(response, 'You have already accepted the terms of use.')
    assertNotContains(response, 'name="consent"')


@pytest.mark.usefixtures('enable_terms_of_use')
def test_terms_of_use_middleware_invalidate_terms_version(db, client, settings, django_user_model):
    # Arrange constants, settings and user
    today = timezone.now().date()
    past_date = (today - timedelta(days=10)).isoformat()
    future_date = (today + timedelta(days=10)).isoformat()

    # Arrange user object
    username = password = 'user'
    user = django_user_model.objects.get(username=username)
    ConsentFieldValue.objects.create(user=user, consent=True)

    # Assert - Access the home page, user has a valid consent
    # settings.ACCOUNT_TERMS_OF_USE_DATE is not set
    client.login(username=username, password=password)
    response = client.get(reverse('projects'))
    assert response.status_code == 200
    assert client.session[CONSENT_SESSION_KEY] is True
    assert client.session[CONSENT_SESSION_DATE_KEY] is None

    # Act - change the version date setting to a distant future
    settings.ACCOUNT_TERMS_OF_USE_DATE = future_date
    response = client.get(reverse('projects'))

    # Assert - consent is now invalid and should redirect to terms_of_use_accept
    terms_accept_url = reverse('terms_of_use_accept')
    assertRedirects(response, terms_accept_url)
    assert client.session[CONSENT_SESSION_KEY] is False
    assert client.session[CONSENT_SESSION_DATE_KEY] == future_date

    # The accept page must offer renewal rather than treating the outdated row as accepted.
    response = client.get(terms_accept_url)
    assertContains(response, 'name="consent"')
    assertNotContains(response, 'You have already accepted the terms of use.')

    # Act - Try to make a POST request to terms_of_use_accept
    response = client.post(terms_accept_url, {'consent': True})
    # Assert - consent was not saved because version date is in the future
    assert not ConsentFieldValue.objects.filter(user=user).exists()
    assert response.context['has_consented'] is False
    assert response.context['form'].is_bound
    assertContains(response, 'name="consent"')
    assertContains(response, 'could not be saved')

    # Act - change the version date setting to a past date
    settings.ACCOUNT_TERMS_OF_USE_DATE = past_date
    response = client.get(reverse('projects'))
    assertRedirects(response, terms_accept_url)

    # Act - post the consent
    response = client.post(terms_accept_url, {'consent': True}, follow=True)
    # Assert - the consent should now be updated since the version date is valid
    assert ConsentFieldValue.objects.filter(user=user).exists()
    assert client.session[CONSENT_SESSION_KEY] is True
    assert client.session[CONSENT_SESSION_DATE_KEY] == past_date
    assertRedirects(response, reverse('projects'))


@pytest.mark.usefixtures('enable_terms_of_use')
def test_terms_of_use_accept_renews_outdated_consent(db, client, settings, django_user_model):
    user = django_user_model.objects.get(username='user')
    consent = ConsentFieldValue.objects.create(user=user, consent=True)
    now = timezone.now()
    ConsentFieldValue.objects.filter(pk=consent.pk).update(updated=now - timedelta(days=1))
    settings.ACCOUNT_TERMS_OF_USE_DATE = now.date().isoformat()
    client.login(username='user', password='user')

    response = client.get(reverse('terms_of_use_accept'))

    assertContains(response, 'name="consent"')
    assertNotContains(response, 'You have already accepted the terms of use.')

    response = client.post(reverse('terms_of_use_accept'), {'consent': True}, follow=True)

    consent.refresh_from_db()
    assert consent.consent is True
    assert client.session[CONSENT_SESSION_KEY] is True
    assert client.session[CONSENT_SESSION_DATE_KEY] == settings.ACCOUNT_TERMS_OF_USE_DATE
    assertRedirects(response, reverse('projects'))


@pytest.mark.usefixtures('enable_terms_of_use')
def test_terms_of_use_accept_requires_consent(db, client, django_user_model):
    user = django_user_model.objects.get(username='user')
    ConsentFieldValue.objects.filter(user=user).delete()
    client.login(username='user', password='user')

    response = client.post(reverse('terms_of_use_accept'), {})

    assertTemplateUsed(response, 'account/terms_of_use_accept.html')
    assert response.context['has_consented'] is False
    assert response.context['form'].is_bound
    assert 'consent' in response.context['form'].errors
    assertContains(response, 'name="consent"')
    assertContains(response, 'You need to agree to the terms of use to proceed.')
    assert not ConsentFieldValue.objects.filter(user=user).exists()
    assert not client.session.get(CONSENT_SESSION_KEY, False)
