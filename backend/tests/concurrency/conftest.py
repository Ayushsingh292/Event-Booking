"""Fixtures and helpers for tests that commit for real.

Each request runs in its own thread with its own connection, exactly as
concurrent users would. Tables are truncated after every test.
"""

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_now
from app.main import create_app
from app.models import Event, User
from app.security import create_access_token
from tests.conftest import NOW


@pytest.fixture
def committed(engine):
    """A session that commits for real; every table is emptied afterwards."""
    with Session(engine) as session:
        yield session
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE bookings, events, users"))


@pytest.fixture
def client():
    """The app with its real database sessions; only the clock is frozen."""
    app = create_app()
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app)


def make_users(session, count, prefix="buyer"):
    users = [User(email=f"{prefix}{n}@example.com", password_hash="unused") for n in range(count)]
    session.add_all(users)
    session.commit()
    return users


def make_event(session, seats):
    event = Event(
        code="HOT-TICKET",
        name="Hot Ticket",
        venue="Arena",
        category="concert",
        starts_at=NOW + timedelta(days=1),
        price_paise=1_000,
        total_seats=seats,
        available_seats=seats,
    )
    session.add(event)
    session.commit()
    return event


def bearer(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def all_at_once(calls: list[Callable]):
    """Run every call in its own thread, released together; returns the results.

    Build the calls from plain values (ids, tokens) before calling this: the
    test's session is not thread-safe, and touching an expired ORM object from
    a worker thread would make it query the database.
    """
    start = threading.Barrier(len(calls), timeout=30)

    def run(call):
        start.wait()
        return call()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(run, calls))
