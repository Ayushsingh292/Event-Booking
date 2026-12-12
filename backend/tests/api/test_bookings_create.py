"""POST /api/events/{id}/bookings: logged-in users book tickets."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.models import Booking, Event


def bookings_url(event_id):
    return f"/api/events/{event_id}/bookings"


@pytest.fixture
def event(create_event, now):
    return create_event(
        code="ROCK-2027",
        name="Rock Night",
        venue="Phoenix Arena, Mumbai",
        starts_at=now + timedelta(days=7),
        price_paise=149_900,
        total_seats=100,
        available_seats=10,
    )


@pytest.fixture
def user(create_user):
    return create_user(email="fan@example.com")


@pytest.fixture
def headers(auth_headers, user):
    return auth_headers(user)


def booking_count(db_session):
    return db_session.scalar(select(func.count()).select_from(Booking))


def test_a_user_books_tickets(client, headers, event):
    response = client.post(bookings_url(event.id), json={"tickets": 3}, headers=headers)

    assert response.status_code == 201
    booking = response.json()
    assert uuid.UUID(booking["id"])
    assert booking == {
        "id": booking["id"],
        "tickets": 3,
        "unit_price_paise": 149_900,
        "total_price_paise": 449_700,
        "status": "confirmed",
        "cancellation_reason": None,
        "created_at": "2027-06-01T12:00:00Z",
        "cancelled_at": None,
        "event": {
            "id": str(event.id),
            "code": "ROCK-2027",
            "name": "Rock Night",
            "venue": "Phoenix Arena, Mumbai",
            "starts_at": "2027-06-08T12:00:00Z",
        },
    }


def test_booked_seats_are_taken_from_the_event(client, headers, event, db_session):
    client.post(bookings_url(event.id), json={"tickets": 3}, headers=headers)

    db_session.expire_all()
    stored = db_session.get(Event, event.id)
    assert (stored.total_seats, stored.available_seats) == (100, 7)


def test_the_booking_is_stored_for_the_user(client, headers, event, user, db_session):
    booking_id = client.post(bookings_url(event.id), json={"tickets": 3}, headers=headers).json()[
        "id"
    ]

    stored = db_session.get(Booking, uuid.UUID(booking_id))
    assert stored.user_id == user.id
    assert stored.event_id == event.id
    assert stored.total_price_paise == 449_700


def test_the_price_is_a_snapshot_taken_at_booking_time(client, headers, event, db_session):
    booking_id = client.post(bookings_url(event.id), json={"tickets": 1}, headers=headers).json()[
        "id"
    ]

    event.price_paise = 999_900
    db_session.commit()

    stored = db_session.get(Booking, uuid.UUID(booking_id))
    assert stored.unit_price_paise == 149_900


def test_a_free_event_can_be_booked(client, headers, create_event):
    free = create_event(price_paise=0)

    response = client.post(bookings_url(free.id), json={"tickets": 2}, headers=headers)

    assert response.status_code == 201
    assert response.json()["total_price_paise"] == 0


def test_the_last_seats_can_be_booked(client, headers, event, db_session):
    response = client.post(bookings_url(event.id), json={"tickets": 10}, headers=headers)

    assert response.status_code == 201
    db_session.expire_all()
    assert db_session.get(Event, event.id).available_seats == 0


def test_a_user_may_book_the_same_event_again(client, headers, event, db_session):
    client.post(bookings_url(event.id), json={"tickets": 2}, headers=headers)

    response = client.post(bookings_url(event.id), json={"tickets": 2}, headers=headers)

    assert response.status_code == 201
    assert booking_count(db_session) == 2
    db_session.expire_all()
    assert db_session.get(Event, event.id).available_seats == 6


def test_admins_can_book_too(client, admin_headers, event):
    response = client.post(bookings_url(event.id), json={"tickets": 1}, headers=admin_headers)

    assert response.status_code == 201


def test_login_is_required(client, event, db_session):
    response = client.post(bookings_url(event.id), json={"tickets": 1})

    assert response.status_code == 401
    assert booking_count(db_session) == 0


# Validation


@pytest.mark.parametrize("tickets", [0, -1, 2.5, "2", True, None, 1_000_001])
def test_tickets_must_be_a_positive_whole_number(client, headers, event, tickets, db_session):
    response = client.post(bookings_url(event.id), json={"tickets": tickets}, headers=headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "tickets"
    assert booking_count(db_session) == 0


def test_tickets_are_required(client, headers, event):
    response = client.post(bookings_url(event.id), json={}, headers=headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "tickets"


def test_a_malformed_event_id_is_a_validation_error(client, headers):
    response = client.post(bookings_url("not-a-uuid"), json={"tickets": 1}, headers=headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "event_id"


# Refusals: nothing is booked and no seats move


def assert_nothing_changed(db_session, event, available_seats):
    db_session.expire_all()
    assert booking_count(db_session) == 0
    assert db_session.get(Event, event.id).available_seats == available_seats


def test_more_tickets_than_seats_left_is_refused(client, headers, event, db_session):
    response = client.post(bookings_url(event.id), json={"tickets": 11}, headers=headers)

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "NOT_ENOUGH_SEATS"
    assert "10" in error["message"]
    assert_nothing_changed(db_session, event, 10)


def test_a_sold_out_event_is_refused(client, headers, create_event, db_session):
    sold_out = create_event(total_seats=50, available_seats=0)

    response = client.post(bookings_url(sold_out.id), json={"tickets": 1}, headers=headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "NOT_ENOUGH_SEATS"
    assert_nothing_changed(db_session, sold_out, 0)


@pytest.mark.parametrize("started", [timedelta(0), timedelta(hours=2)])
def test_an_event_that_has_started_is_refused(
    client, headers, create_event, now, started, db_session
):
    running = create_event(starts_at=now - started, total_seats=10, available_seats=10)

    response = client.post(bookings_url(running.id), json={"tickets": 1}, headers=headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_ALREADY_STARTED"
    assert_nothing_changed(db_session, running, 10)


def test_a_deleted_event_is_not_found(client, headers, create_event, db_session):
    deleted = create_event(deleted=True, total_seats=10, available_seats=10)

    response = client.post(bookings_url(deleted.id), json={"tickets": 1}, headers=headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"
    assert_nothing_changed(db_session, deleted, 10)


def test_an_unknown_event_is_not_found(client, headers):
    response = client.post(bookings_url(uuid.uuid4()), json={"tickets": 1}, headers=headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"
