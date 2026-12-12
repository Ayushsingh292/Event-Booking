"""POST /api/auth/register: creating an account and receiving a token."""

import os

import jwt
import pytest
from argon2 import PasswordHasher
from sqlalchemy import select

from app.models import User

REGISTER_URL = "/api/auth/register"
VALID_PASSWORD = "s3cure-pass"


def register(client, email="alice@example.com", password=VALID_PASSWORD, **extra):
    return client.post(REGISTER_URL, json={"email": email, "password": password, **extra})


def test_register_creates_a_regular_user_and_returns_a_bearer_token(client):
    response = register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and body["access_token"]
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["role"] == "user"
    assert body["user"]["id"]


def test_register_stores_an_argon2_hash_instead_of_the_password(client, db_session):
    register(client)

    user = db_session.scalars(select(User).where(User.email == "alice@example.com")).one()
    assert user.password_hash != VALID_PASSWORD
    assert user.password_hash.startswith("$argon2")
    assert PasswordHasher().verify(user.password_hash, VALID_PASSWORD)


def test_register_ignores_a_role_supplied_in_the_request(client, db_session):
    response = register(client, role="admin")

    assert response.json()["user"]["role"] == "user"
    user = db_session.scalars(select(User).where(User.email == "alice@example.com")).one()
    assert user.role == "user"


def test_register_normalises_email_to_trimmed_lowercase(client):
    response = register(client, email="  Alice@Example.COM ")

    assert response.status_code == 201
    assert response.json()["user"]["email"] == "alice@example.com"


def test_register_token_identifies_the_user_and_expires_after_one_hour(client):
    body = register(client).json()

    claims = jwt.decode(body["access_token"], os.environ["JWT_SECRET"], algorithms=["HS256"])
    assert claims["sub"] == body["user"]["id"]
    assert claims["exp"] - claims["iat"] == 60 * 60


# --- Validation -------------------------------------------------------------

def assert_validation_error(response, field):
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"]
    assert any(detail["field"] == field for detail in error["details"])


@pytest.mark.parametrize(
    "email",
    ["", "   ", "not-an-email", "missing-domain@", "@missing-local.com", "no-dot@example", "two words@example.com"],
)
def test_register_rejects_an_invalid_email(client, email):
    assert_validation_error(register(client, email=email), "email")


def test_register_rejects_a_password_shorter_than_eight_characters(client):
    assert_validation_error(register(client, password="seven77"), "password")


def test_register_accepts_a_password_of_exactly_eight_characters(client):
    assert register(client, password="eight888").status_code == 201


@pytest.mark.parametrize("missing", ["email", "password"])
def test_register_rejects_a_request_missing_a_required_field(client, missing):
    payload = {"email": "alice@example.com", "password": VALID_PASSWORD}
    del payload[missing]

    assert_validation_error(client.post(REGISTER_URL, json=payload), missing)


# --- Duplicate email --------------------------------------------------------


@pytest.mark.parametrize("second_email", ["alice@example.com", "ALICE@Example.com"])
def test_register_rejects_an_email_that_is_already_registered(client, db_session, second_email):
    register(client, email="alice@example.com")

    response = register(client, email=second_email)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"
    assert len(db_session.scalars(select(User)).all()) == 1
