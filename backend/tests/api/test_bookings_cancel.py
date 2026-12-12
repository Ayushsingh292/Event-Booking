"""POST /api/bookings/{id}/cancel: users cancel their own bookings."""

import uuid
from datetime import timedelta

import pytest

from app.models import ROLE_ADMIN, Booking, Event


def cancel_url(booking_id):
    return f"/api/bookings/{booking_id}/cancel"


@pytest.fixture
def user(create_user):
    return create_user(email="fan@example.com")


@pytest.fixture
def headers(auth_headers, user):
    return auth_headers(user)


@pytest.fixture
def event(create_event, now):
    # 4 of 10 seats are held by the booking below.
    return create_event(starts_at=now + timedelta(days=2), total_seats=10, available_seats=6)


@pytest.fixture
def booking(create_booking, user, event):
    return create_booking(user, event, tickets=4)


def stored(db_session, model, row_id):
    db_session.expire_all()
    return db_session.get(model, row_id)


def test_a_user_cancels_their_booking(client, headers, booking):
    response = client.post(cancel_url(booking.id), headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(booking.id)
    assert body["status"] == "cancelled"
    assert body["cancellation_reason"] == "user"
    assert body["cancelled_at"] == "2027-06-01T12:00:00Z"


def test_the_seats_are_given_back(client, headers, booking, event, db_session):
    client.post(cancel_url(booking.id), headers=headers)

    assert stored(db_session, Event, event.id).available_seats == 10


def test_the_cancellation_is_stored(client, headers, booking, db_session, now):
    client.post(cancel_url(booking.id), headers=headers)

    cancelled = stored(db_session, Booking, booking.id)
    assert (cancelled.status, cancelled.cancellation_reason) == ("cancelled", "user")
    assert cancelled.cancelled_at == now


def test_only_that_booking_is_cancelled(
    client, headers, user, event, booking, create_booking, db_session
):
    other = create_booking(user, event, tickets=1)

    client.post(cancel_url(booking.id), headers=headers)

    assert stored(db_session, Booking, other.id).status == "confirmed"


def test_an_event_starting_in_a_minute_can_still_be_cancelled(
    client, headers, user, create_event, create_booking, now
):
    soon = create_event(starts_at=now + timedelta(minutes=1), total_seats=5, available_seats=3)
    booking = create_booking(user, soon, tickets=2)

    response = client.post(cancel_url(booking.id), headers=headers)

    assert response.status_code == 200


def test_login_is_required(client, booking):
    response = client.post(cancel_url(booking.id))

    assert response.status_code == 401


def test_another_users_booking_is_not_found(
    client, auth_headers, create_user, booking, event, db_session
):
    response = client.post(cancel_url(booking.id), headers=auth_headers(create_user()))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "BOOKING_NOT_FOUND"
    assert stored(db_session, Booking, booking.id).status == "confirmed"
    assert stored(db_session, Event, event.id).available_seats == 6


def test_admins_cannot_cancel_other_peoples_bookings(client, auth_headers, create_user, booking):
    admin_headers = auth_headers(create_user(role=ROLE_ADMIN))

    response = client.post(cancel_url(booking.id), headers=admin_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "BOOKING_NOT_FOUND"


def test_an_unknown_booking_is_not_found(client, headers):
    response = client.post(cancel_url(uuid.uuid4()), headers=headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "BOOKING_NOT_FOUND"


def test_a_malformed_id_is_a_validation_error(client, headers):
    response = client.post(cancel_url("not-a-uuid"), headers=headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "booking_id"
