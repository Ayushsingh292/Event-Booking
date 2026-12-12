"""Seeding the first admin from ADMIN_EMAIL and ADMIN_PASSWORD."""

import pytest
from sqlalchemy import select

from app import seed_admin
from app.models import ROLE_ADMIN, ROLE_USER, User
from app.security import verify_password
from app.services.auth import ensure_admin

EMAIL = "admin@example.com"
PASSWORD = "admin-pass-123"


def find_user(db_session, email=EMAIL):
    return db_session.scalars(select(User).where(User.email == email)).one_or_none()


def test_creates_an_admin_when_the_email_is_new(db_session):
    outcome = ensure_admin(db_session, "  Admin@Example.com ", PASSWORD)

    assert outcome == "created"
    admin = find_user(db_session)
    assert admin.role == ROLE_ADMIN
    assert verify_password(admin.password_hash, PASSWORD)


def test_promotes_an_existing_regular_user_without_changing_their_password(
    db_session, create_user
):
    user = create_user(email=EMAIL, role=ROLE_USER)
    original_hash = user.password_hash

    outcome = ensure_admin(db_session, EMAIL, "a-different-password")

    assert outcome == "promoted"
    db_session.refresh(user)
    assert user.role == ROLE_ADMIN
    assert user.password_hash == original_hash


def test_leaves_an_existing_admin_unchanged(db_session, create_user):
    create_user(email=EMAIL, role=ROLE_ADMIN)

    outcome = ensure_admin(db_session, EMAIL, PASSWORD)

    assert outcome == "unchanged"
    assert len(db_session.scalars(select(User)).all()) == 1


@pytest.mark.parametrize(
    ("email", "password"),
    [("not-an-email", PASSWORD), (EMAIL, "short")],
)
def test_rejects_an_invalid_email_or_password(db_session, email, password):
    with pytest.raises(ValueError):
        ensure_admin(db_session, email, password)

    assert find_user(db_session, email) is None


def test_a_seeded_admin_can_log_in_and_is_an_admin(client, db_session):
    ensure_admin(db_session, EMAIL, PASSWORD)

    response = client.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 200
    assert response.json()["user"]["role"] == ROLE_ADMIN


@pytest.mark.parametrize("missing", ["ADMIN_EMAIL", "ADMIN_PASSWORD"])
def test_the_command_fails_clearly_when_a_variable_is_missing(capsys, missing):
    environ = {"ADMIN_EMAIL": EMAIL, "ADMIN_PASSWORD": PASSWORD}
    del environ[missing]

    exit_code = seed_admin.main(environ)

    assert exit_code == 1
    assert missing in capsys.readouterr().err


def test_the_command_reports_invalid_credentials_field_by_field(capsys):
    exit_code = seed_admin.main({"ADMIN_EMAIL": EMAIL, "ADMIN_PASSWORD": "short"})

    assert exit_code == 1
    error_output = capsys.readouterr().err
    assert "password: " in error_output
    assert "RegisterRequest" not in error_output
