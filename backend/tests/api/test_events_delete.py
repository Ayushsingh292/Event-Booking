"""DELETE /api/events/{id}: admins cancel an event (soft delete)."""

import uuid
from datetime import timedelta

import pytest

from app.models import Booking, Event


def event_url(event_id):
    return f"/api/events/{event_id}"


@pytest.fixture
def event(create_event):
    return create_event(code="ROCK-2027", name="Rock Night", total_seats=100, available_seats=60)


def test_an_admin_deletes_an_event(client, admin_headers, event):
    response = client.delete(event_url(event.id), headers=admin_headers)

    assert response.status_code == 204
    assert response.content == b""


def test_the_event_is_kept_but_marked_deleted(client, admin_headers, event, db_session, now):
    client.delete(event_url(event.id), headers=admin_headers)

    db_session.expire_all()
    stored = db_session.get(Event, event.id)
    assert stored is not None
    assert stored.deleted_at == now


def test_a_deleted_event_disappears_from_listing_and_search(
    client, admin_headers, user_headers, event
):
    client.delete(event_url(event.id), headers=admin_headers)

    listing = client.get("/api/events", headers=user_headers).json()
    search = client.get(
        "/api/events/search", params={"name": "rock", "date_from": "2000-01-01"},
        headers=user_headers,
    ).json()
    assert listing["items"] == [] and listing["total"] == 0
    assert search["items"] == [] and search["total"] == 0


def test_login_is_required(client, event):
    response = client.delete(event_url(event.id))

    assert response.status_code == 401


def test_users_cannot_delete_events(client, user_headers, event, db_session):
    response = client.delete(event_url(event.id), headers=user_headers)

    assert response.status_code == 403
    db_session.expire_all()
    assert db_session.get(Event, event.id).deleted_at is None


def test_an_unknown_event_is_not_found(client, admin_headers):
    response = client.delete(event_url(uuid.uuid4()), headers=admin_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_deleting_twice_is_not_found_the_second_time(client, admin_headers, event):
    client.delete(event_url(event.id), headers=admin_headers)

    response = client.delete(event_url(event.id), headers=admin_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


@pytest.mark.parametrize("started", [timedelta(0), timedelta(hours=2)])
def test_an_event_that_has_started_cannot_be_deleted(
    client, admin_headers, create_event, now, started, db_session
):
    running = create_event(starts_at=now - started)

    response = client.delete(event_url(running.id), headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_ALREADY_STARTED"
    db_session.expire_all()
    assert db_session.get(Event, running.id).deleted_at is None


def test_a_malformed_id_is_a_validation_error(client, admin_headers):
    response = client.delete(event_url("not-a-uuid"), headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "event_id"


# Bookings of a deleted event


def test_confirmed_bookings_are_cancelled_with_the_event(
    client, admin_headers, event, create_user, create_booking, db_session, now
):
    first = create_booking(create_user(), event, tickets=2)
    second = create_booking(create_user(), event, tickets=3)

    client.delete(event_url(event.id), headers=admin_headers)

    db_session.expire_all()
    for booking in (first, second):
        stored = db_session.get(Booking, booking.id)
        assert stored.status == "cancelled"
        assert stored.cancellation_reason == "event_cancelled"
        assert stored.cancelled_at == now


def test_seats_are_not_restored(
    client, admin_headers, event, create_user, create_booking, db_session
):
    create_booking(create_user(), event, tickets=5)

    client.delete(event_url(event.id), headers=admin_headers)

    db_session.expire_all()
    assert db_session.get(Event, event.id).available_seats == 60


def test_bookings_the_user_already_cancelled_keep_their_reason(
    client, admin_headers, event, create_user, create_booking, db_session, now
):
    earlier = create_booking(create_user(), event, cancelled_reason="user")

    client.delete(event_url(event.id), headers=admin_headers)

    db_session.expire_all()
    stored = db_session.get(Booking, earlier.id)
    assert stored.cancellation_reason == "user"
    assert stored.cancelled_at == now - timedelta(days=1)


def test_bookings_for_other_events_are_untouched(
    client, admin_headers, event, create_event, create_user, create_booking, db_session
):
    other = create_booking(create_user(), create_event(code="OTHER"))

    client.delete(event_url(event.id), headers=admin_headers)

    db_session.expire_all()
    assert db_session.get(Booking, other.id).status == "confirmed"


def test_a_refused_delete_leaves_bookings_confirmed(
    client, admin_headers, create_event, create_user, create_booking, db_session, now
):
    running = create_event(starts_at=now - timedelta(hours=1))
    booking = create_booking(create_user(), running)

    client.delete(event_url(running.id), headers=admin_headers)

    db_session.expire_all()
    assert db_session.get(Booking, booking.id).status == "confirmed"
