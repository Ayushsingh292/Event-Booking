"""Parallel cancellations give seats back exactly once."""

from functools import partial

from sqlalchemy import func, select

from app.models import BOOKING_CONFIRMED, Booking, Event
from tests.concurrency.conftest import all_at_once, bearer, make_event, make_users


def confirmed_tickets(session, event_id):
    return session.scalar(
        select(func.coalesce(func.sum(Booking.tickets), 0)).where(
            Booking.event_id == event_id, Booking.status == BOOKING_CONFIRMED
        )
    )


def test_ten_simultaneous_cancels_restore_the_seats_once(committed, client):
    event = make_event(committed, seats=10)
    [user] = make_users(committed, 1)
    headers = bearer(user)
    booking_id = client.post(
        f"/api/events/{event.id}/bookings", json={"tickets": 4}, headers=headers
    ).json()["id"]
    url = f"/api/bookings/{booking_id}/cancel"

    responses = all_at_once([partial(client.post, url, headers=headers) for _ in range(10)])

    statuses = sorted(response.status_code for response in responses)
    assert statuses == [200] + [409] * 9
    assert {r.json()["error"]["code"] for r in responses if r.status_code == 409} == {
        "BOOKING_ALREADY_CANCELLED"
    }
    committed.expire_all()
    assert committed.get(Event, event.id).available_seats == 10


def test_bookings_and_cancellations_together_keep_every_seat_accounted_for(committed, client):
    event = make_event(committed, seats=6)
    holders = make_users(committed, 6)
    buyers = make_users(committed, 10, prefix="late")
    booking_url = f"/api/events/{event.id}/bookings"
    held = []
    for user in holders:
        headers = bearer(user)
        booking = client.post(booking_url, json={"tickets": 1}, headers=headers).json()
        held.append((headers, booking))

    cancels = [
        partial(client.post, f"/api/bookings/{booking['id']}/cancel", headers=headers)
        for headers, booking in held
    ]
    purchases = [
        partial(client.post, booking_url, json={"tickets": 1}, headers=bearer(user))
        for user in buyers
    ]
    all_at_once(cancels + purchases)

    committed.expire_all()
    available = committed.get(Event, event.id).available_seats
    assert available >= 0
    assert available + confirmed_tickets(committed, event.id) == 6

