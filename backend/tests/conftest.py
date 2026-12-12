"""Shared pytest fixtures.

Tests run against a real PostgreSQL database. DATABASE_URL is forced to the
test database before the app reads its settings, so a developer's dev
database is never touched.
"""

import itertools
import os
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

LOCAL_TEST_DATABASE_URL = (
    "postgresql+psycopg://event_booking:event_booking@localhost:5432/event_booking_test"
)
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or LOCAL_TEST_DATABASE_URL
os.environ.pop("DIRECT_DATABASE_URL", None)
os.environ["JWT_SECRET"] = "test-secret-at-least-32-bytes-long-for-hs256"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.api.deps import get_now  # noqa: E402
from app.db import get_engine, get_session  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import (  # noqa: E402
    BOOKING_CANCELLED,
    ROLE_ADMIN,
    ROLE_USER,
    Booking,
    Event,
    User,
)
from app.security import create_access_token, hash_password  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent

# The application's clock is frozen here so time-based rules are deterministic.
NOW = datetime(2027, 6, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="session")
def engine() -> Engine:
    """The test database engine, with the schema rebuilt from migrations once per run."""
    alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    return get_engine()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    """A session whose work is rolled back after each test.

    Commits made by application code become savepoint releases inside one
    outer transaction, which is discarded at the end of the test.
    """
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def app(db_session: Session) -> FastAPI:
    """The application, wired to the test's rolled-back session."""
    application = create_app()
    application.dependency_overrides[get_session] = lambda: db_session
    application.dependency_overrides[get_now] = lambda: NOW
    return application


@pytest.fixture
def now() -> datetime:
    """The frozen "current time" the application sees during tests."""
    return NOW


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


@pytest.fixture
def create_user(db_session: Session) -> Callable[..., User]:
    """Factory that inserts a user directly, e.g. create_user(role=ROLE_ADMIN)."""
    counter = itertools.count(1)

    def _create_user(email: str | None = None, role: str = ROLE_USER) -> User:
        user = User(
            email=email or f"user{next(counter)}@example.com",
            password_hash=hash_password("s3cure-pass"),
            role=role,
        )
        db_session.add(user)
        db_session.commit()
        return user

    return _create_user


@pytest.fixture
def create_event(db_session: Session) -> Callable[..., Event]:
    """Factory that inserts an event directly, bypassing API rules, so tests
    can set up past or deleted events, e.g. create_event(starts_at=..., deleted=True)."""
    counter = itertools.count(1)

    def _create_event(
        starts_at: datetime | None = None,
        deleted: bool = False,
        total_seats: int = 100,
        **fields,
    ) -> Event:
        number = next(counter)
        event = Event(
            code=fields.pop("code", f"EVT-{number}"),
            name=fields.pop("name", f"Event {number}"),
            venue=fields.pop("venue", "Town Hall, Pune"),
            category=fields.pop("category", "other"),
            starts_at=starts_at or NOW + timedelta(days=number),
            price_paise=fields.pop("price_paise", 50_000),
            total_seats=total_seats,
            available_seats=fields.pop("available_seats", total_seats),
            deleted_at=NOW - timedelta(hours=1) if deleted else None,
            **fields,
        )
        db_session.add(event)
        db_session.commit()
        return event

    return _create_event



@pytest.fixture
def create_booking(db_session: Session) -> Callable[..., Booking]:
    """Factory that inserts a booking directly, without touching seat counts,
    e.g. create_booking(user, event, tickets=2, cancelled_reason="user")."""

    def _create_booking(
        user: User,
        event: Event,
        tickets: int = 2,
        cancelled_reason: str | None = None,
        created_at: datetime | None = None,
    ) -> Booking:
        booking = Booking(
            user_id=user.id,
            event_id=event.id,
            tickets=tickets,
            unit_price_paise=event.price_paise,
            total_price_paise=tickets * event.price_paise,
            created_at=created_at or NOW - timedelta(days=2),
        )
        if cancelled_reason:
            booking.status = BOOKING_CANCELLED
            booking.cancellation_reason = cancelled_reason
            booking.cancelled_at = NOW - timedelta(days=1)
        db_session.add(booking)
        db_session.commit()
        return booking

    return _create_booking

@pytest.fixture
def auth_headers() -> Callable[[User], dict[str, str]]:
    """Builds an Authorization header carrying a valid token for the user."""

    def _auth_headers(user: User) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(user.id)}"}

    return _auth_headers


@pytest.fixture
def admin_headers(create_user, auth_headers) -> dict[str, str]:
    return auth_headers(create_user(role=ROLE_ADMIN))


@pytest.fixture
def user_headers(create_user, auth_headers) -> dict[str, str]:
    return auth_headers(create_user())
