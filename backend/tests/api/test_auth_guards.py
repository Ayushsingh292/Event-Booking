"""Token authentication (401) and the admin-only guard (403).

The spec's protected endpoints arrive in later slices, so these tests mount
two probe routes on the test app that use the real dependencies.
"""

import os
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import Depends

from app.api.deps import get_current_user, require_admin
from app.models import ROLE_ADMIN, User

PROTECTED_URL = "/api/_probe/protected"
ADMIN_URL = "/api/_probe/admin"


@pytest.fixture(autouse=True)
def probe_routes(app):
    @app.get(PROTECTED_URL)
    def protected(user: User = Depends(get_current_user)):
        return {"id": str(user.id)}

    @app.get(ADMIN_URL)
    def admin_only(user: User = Depends(require_admin)):
        return {"id": str(user.id)}


def token(sub: str, *, expires_in: timedelta = timedelta(hours=1), secret: str | None = None):
    now = datetime.now(UTC)
    claims = {"sub": sub, "iat": now, "exp": now + expires_in}
    return jwt.encode(claims, secret or os.environ["JWT_SECRET"], algorithm="HS256")


def assert_not_authenticated(response):
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"
    assert response.headers["WWW-Authenticate"] == "Bearer"


# --- Authentication (401) ----------------------------------------------------


def test_a_valid_token_authenticates_the_user(client, create_user, auth_headers):
    user = create_user()

    response = client.get(PROTECTED_URL, headers=auth_headers(user))

    assert response.status_code == 200
    assert response.json() == {"id": str(user.id)}


def test_a_request_without_a_token_is_rejected(client):
    assert_not_authenticated(client.get(PROTECTED_URL))


@pytest.mark.parametrize(
    "authorization",
    ["Bearer", "Bearer not-a-jwt", "Basic dXNlcjpwYXNz", "Token abc"],
)
def test_a_malformed_authorization_header_is_rejected(client, authorization):
    assert_not_authenticated(client.get(PROTECTED_URL, headers={"Authorization": authorization}))


def test_an_expired_token_is_rejected(client, create_user):
    user = create_user()
    expired = token(str(user.id), expires_in=timedelta(seconds=-1))

    response = client.get(PROTECTED_URL, headers={"Authorization": f"Bearer {expired}"})

    assert_not_authenticated(response)


def test_a_token_signed_with_another_secret_is_rejected(client, create_user):
    user = create_user()
    forged = token(str(user.id), secret="some-other-secret-that-is-32-bytes-long")

    response = client.get(PROTECTED_URL, headers={"Authorization": f"Bearer {forged}"})

    assert_not_authenticated(response)


@pytest.mark.parametrize("sub", [str(uuid.uuid4()), "not-a-uuid"])
def test_a_token_for_a_user_that_does_not_exist_is_rejected(client, sub):
    response = client.get(PROTECTED_URL, headers={"Authorization": f"Bearer {token(sub)}"})

    assert_not_authenticated(response)


# --- Authorisation (403) -----------------------------------------------------


def test_a_regular_user_is_forbidden_from_admin_routes(client, create_user, auth_headers):
    user = create_user()

    response = client.get(ADMIN_URL, headers=auth_headers(user))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_an_admin_can_use_admin_routes(client, create_user, auth_headers):
    admin = create_user(role=ROLE_ADMIN)

    response = client.get(ADMIN_URL, headers=auth_headers(admin))

    assert response.status_code == 200


def test_admin_routes_still_require_authentication(client):
    assert_not_authenticated(client.get(ADMIN_URL))


def test_a_role_change_takes_effect_without_a_new_token(
    client, db_session, create_user, auth_headers
):
    """The role is read from the database on every request, not from the token."""
    user = create_user()
    headers = auth_headers(user)

    user.role = ROLE_ADMIN
    db_session.commit()

    assert client.get(ADMIN_URL, headers=headers).status_code == 200
