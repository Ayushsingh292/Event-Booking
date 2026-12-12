"""Parallel booking requests against a real, committed database.

Unlike the other tests, these commit for real: each request runs in its own
thread with its own connection, exactly as concurrent users would. Tables are
truncated afterwards.
"""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.deps import get_now
from app.main import create_app
from app.models import Booking, Event, User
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


def make_users(session, count):
    users = [User(email=f"buyer{n}@example.com", password_hash="unused") for n in range(count)]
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


def book_all_at_once(client, event, users, tickets_for):
    """Every user requests at the same instant; returns the HTTP responses.

    Ids are read up front: the test's session is not thread-safe, and touching
    an expired ORM object from a worker thread would make it query the database.
    """
    url = f"/api/events/{event.id}/bookings"
    tokens = [create_access_token(user.id) for user in users]
    start = threading.Barrier(len(users), timeout=30)

    def book(index):
        start.wait()
        return client.post(
            url,
            json={"tickets": tickets_for(index)},
            headers={"Authorization": f"Bearer {tokens[index]}"},
        )

    with ThreadPoolExecutor(max_workers=len(users)) as pool:
        return list(pool.map(book, range(len(users))))


def seat_accounting(session, event):
    session.expire_all()
    available = session.get(Event, event.id).available_seats
    booked = session.scalar(
        select(func.coalesce(func.sum(Booking.tickets), 0)).where(Booking.event_id == event.id)
    )
    return available, booked


def test_twenty_buyers_for_five_seats_sell_exactly_five(committed, client):
    event = make_event(committed, seats=5)
    users = make_users(committed, 20)

    responses = book_all_at_once(client, event, users, tickets_for=lambda _: 1)

    statuses = sorted(response.status_code for response in responses)
    assert statuses == [201] * 5 + [409] * 15
    assert {r.json()["error"]["code"] for r in responses if r.status_code == 409} == {
        "NOT_ENOUGH_SEATS"
    }
    assert seat_accounting(committed, event) == (0, 5)


def test_mixed_ticket_counts_never_oversell(committed, client):
    event = make_event(committed, seats=10)
    users = make_users(committed, 12)

    responses = book_all_at_once(client, event, users, tickets_for=lambda i: i % 3 + 1)

    available, booked = seat_accounting(committed, event)
    assert available >= 0
    assert available + booked == 10
    assert booked == sum(r.json()["tickets"] for r in responses if r.status_code == 201)
    assert all(r.status_code in (201, 409) for r in responses)
