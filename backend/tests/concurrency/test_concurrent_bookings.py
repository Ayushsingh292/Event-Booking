"""Parallel booking requests never oversell an event."""

from functools import partial

from sqlalchemy import func, select

from app.models import Booking, Event
from tests.concurrency.conftest import all_at_once, bearer, make_event, make_users


def book_all_at_once(client, event, users, tickets_for):
    url = f"/api/events/{event.id}/bookings"
    calls = [
        partial(client.post, url, json={"tickets": tickets_for(i)}, headers=bearer(user))
        for i, user in enumerate(users)
    ]
    return all_at_once(calls)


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
