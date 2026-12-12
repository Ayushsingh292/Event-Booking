"""GET /api/bookings/me: a user's own bookings, newest first."""

from datetime import timedelta

import pytest

MY_BOOKINGS_URL = "/api/bookings/me"


@pytest.fixture
def user(create_user):
    return create_user(email="fan@example.com")


@pytest.fixture
def headers(auth_headers, user):
    return auth_headers(user)


def test_login_is_required(client):
    response = client.get(MY_BOOKINGS_URL)

    assert response.status_code == 401


def test_no_bookings_is_an_empty_list(client, headers):
    response = client.get(MY_BOOKINGS_URL, headers=headers)

    assert response.status_code == 200
    assert response.json() == []


def test_a_booking_is_shown_with_its_event(
    client, headers, user, create_event, create_booking, now
):
    event = create_event(
        code="JAZZ-1",
        name="Jazz Evening",
        venue="Blue Frog",
        price_paise=50_000,
        starts_at=now + timedelta(days=3),
    )
    booking = create_booking(user, event, tickets=2, created_at=now - timedelta(hours=1))

    response = client.get(MY_BOOKINGS_URL, headers=headers)

    assert response.json() == [
        {
            "id": str(booking.id),
            "tickets": 2,
            "unit_price_paise": 50_000,
            "total_price_paise": 100_000,
            "status": "confirmed",
            "cancellation_reason": None,
            "created_at": "2027-06-01T11:00:00Z",
            "cancelled_at": None,
            "event": {
                "id": str(event.id),
                "code": "JAZZ-1",
                "name": "Jazz Evening",
                "venue": "Blue Frog",
                "starts_at": "2027-06-04T12:00:00Z",
            },
        }
    ]


def test_only_the_users_own_bookings_are_shown(
    client, headers, user, create_user, create_event, create_booking
):
    event = create_event()
    mine = create_booking(user, event)
    create_booking(create_user(), event)

    response = client.get(MY_BOOKINGS_URL, headers=headers)

    assert [booking["id"] for booking in response.json()] == [str(mine.id)]


def test_newest_bookings_come_first(client, headers, user, create_event, create_booking, now):
    event = create_event()
    oldest = create_booking(user, event, created_at=now - timedelta(days=3))
    newest = create_booking(user, event, created_at=now - timedelta(minutes=1))
    middle = create_booking(user, event, created_at=now - timedelta(days=1))

    response = client.get(MY_BOOKINGS_URL, headers=headers)

    assert [booking["id"] for booking in response.json()] == [
        str(newest.id),
        str(middle.id),
        str(oldest.id),
    ]


def test_cancelled_bookings_and_past_or_deleted_events_are_included(
    client, headers, user, create_event, create_booking, now
):
    past = create_booking(user, create_event(starts_at=now - timedelta(days=5)))
    by_user = create_booking(user, create_event(), cancelled_reason="user")
    with_event = create_booking(
        user, create_event(deleted=True), cancelled_reason="event_cancelled"
    )

    response = client.get(MY_BOOKINGS_URL, headers=headers)

    shown = {booking["id"]: booking for booking in response.json()}
    assert set(shown) == {str(past.id), str(by_user.id), str(with_event.id)}
    assert shown[str(by_user.id)]["status"] == "cancelled"
    assert shown[str(by_user.id)]["cancellation_reason"] == "user"
    assert shown[str(by_user.id)]["cancelled_at"] == "2027-05-31T12:00:00Z"
    assert shown[str(with_event.id)]["cancellation_reason"] == "event_cancelled"
