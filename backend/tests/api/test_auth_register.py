"""POST /api/auth/register: creating an account and receiving a token."""

import os

import jwt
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
