"""POST /api/auth/login: exchanging credentials for a token."""

import os

import jwt
import pytest

from app.services import auth as auth_service

LOGIN_URL = "/api/auth/login"
EMAIL = "alice@example.com"
PASSWORD = "s3cure-pass"


@pytest.fixture
def registered_user(client):
    response = client.post("/api/auth/register", json={"email": EMAIL, "password": PASSWORD})
    return response.json()["user"]


def login(client, email=EMAIL, password=PASSWORD):
    return client.post(LOGIN_URL, json={"email": email, "password": password})


def test_login_with_correct_credentials_returns_a_token_for_the_user(client, registered_user):
    response = login(client)

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"] == registered_user
    claims = jwt.decode(body["access_token"], os.environ["JWT_SECRET"], algorithms=["HS256"])
    assert claims["sub"] == registered_user["id"]


def test_login_email_is_case_insensitive_and_trimmed(client, registered_user):
    response = login(client, email="  ALICE@example.COM ")

    assert response.status_code == 200
    assert response.json()["user"]["id"] == registered_user["id"]


@pytest.mark.parametrize("missing", ["email", "password"])
def test_login_rejects_a_request_missing_a_required_field(client, missing):
    payload = {"email": EMAIL, "password": PASSWORD}
    del payload[missing]

    response = client.post(LOGIN_URL, json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


# --- Invalid credentials ----------------------------------------------------


def test_login_with_a_wrong_password_is_rejected(client, registered_user):
    response = login(client, password="wrong-password")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert "access_token" not in response.json()


def test_login_with_an_unknown_email_is_rejected(client):
    response = login(client, email="nobody@example.com")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_login_gives_the_same_response_for_unknown_email_and_wrong_password(
    client, registered_user
):
    wrong_password = login(client, password="wrong-password")
    unknown_email = login(client, email="nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code
    assert wrong_password.json() == unknown_email.json()


def test_login_does_not_apply_registration_password_rules(client, registered_user):
    """A too-short password is simply wrong at login, not a validation error,
    so the response never hints at what passwords look like."""
    response = login(client, password="short")

    assert response.status_code == 401


def test_login_with_an_unknown_email_still_verifies_a_password_hash(client, monkeypatch):
    """Without a hash check, unknown emails would be answered measurably faster
    than wrong passwords, revealing which emails are registered."""
    verified_hashes = []
    real_verify = auth_service.verify_password

    def spy(password_hash, password):
        verified_hashes.append(password_hash)
        return real_verify(password_hash, password)

    monkeypatch.setattr(auth_service, "verify_password", spy)

    response = login(client, email="nobody@example.com")

    assert response.status_code == 401
    assert len(verified_hashes) == 1
