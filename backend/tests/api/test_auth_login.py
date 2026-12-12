"""POST /api/auth/login: exchanging credentials for a token."""

import os

import jwt
import pytest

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
