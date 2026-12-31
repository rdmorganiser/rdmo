import pytest

from django.contrib.auth.models import User

from rest_framework.authtoken.models import Token

import yaml

pytestmark = pytest.mark.django_db

users = (
    'admin',
    'user',
    'anonymous',
)

n_path = 159


@pytest.mark.parametrize('username', users)
def test_openapi_schema(db, client, login, username):
    login(username)

    response = client.get('/api/v1/schema/')

    if username in ['admin', 'user']:
        assert response.status_code == 200
        schema = yaml.safe_load(response.content)
        assert schema['openapi'] == '3.0.3'
        assert len(schema['paths']) == n_path
        operations = next(value for path, value in schema['paths'].items() if path.endswith('/values/set/'))
        assert '201' in operations['post']['responses']
        assert '204' in operations['delete']['responses']
        assert {'page_id', 'element_id', 'set_prefix', 'set_index', 'expected_value_id'} <= {
            item['name'] for item in operations['delete']['parameters']
        }
        request = operations['post']['requestBody']['content']['application/json']['schema']
        result = operations['post']['responses']['201']['content']['application/json']['schema']
        assert request['$ref'].endswith('/ValueSetCopyRequest')
        assert result['$ref'].endswith('/ValueSetCopyResult')
    else:
        assert response.status_code == 403


def test_openapi_schema_token(db, client):
    user = User.objects.get(username='user')
    token, _ = Token.objects.get_or_create(user=user)

    response = client.get(
        '/api/v1/schema/',
        headers={
            'Authorization': f'Token {token}',
        },
    )

    assert response.status_code == 200


def test_openapi_schema_token_forbidden(db, client, login):
    response = client.get(
        '/api/v1/schema/',
        headers={
            'Authorization': 'Token wrong',
        },
    )

    assert response.status_code == 403


@pytest.mark.parametrize('username', users)
def test_openapi_swagger_ui(client, login, username):
    login(username)

    response = client.get('/api/v1/swagger/')

    if username in ['admin', 'user']:
        assert response.status_code == 200
        assert '<div id="swagger-ui"></div>' in str(response.content)
    else:
        assert response.status_code == 302


@pytest.mark.parametrize('username', users)
def test_openapi_redoc_ui(client, login, username):
    login(username)

    response = client.get('/api/v1/redoc/')

    if username in ['admin', 'user']:
        assert response.status_code == 200
        assert '<redoc spec-url="/api/v1/schema/"></redoc>' in str(response.content)
    else:
        assert response.status_code == 302
