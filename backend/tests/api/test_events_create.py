"""POST /api/events: admins add new events."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import Event

EVENTS_URL = "/api/events"


@pytest.fixture
def payload(now):
    """A valid event, one week after the frozen current time."""
    return {
        "code": "ROCK-2027",
        "name": "Rock Night",
        "venue": "Phoenix Arena, Mumbai",
        "category": "concert",
        "starts_at": (now + timedelta(days=7)).isoformat(),
        "price_paise": 149_900,
        "total_seats": 500,
    }


def test_an_admin_creates_an_event_with_all_seats_available(client, admin_headers, payload, now):
    response = client.post(EVENTS_URL, json=payload, headers=admin_headers)

    assert response.status_code == 201
    event = response.json()
    assert event["id"]
    assert event["code"] == "ROCK-2027"
    assert event["name"] == "Rock Night"
    assert event["venue"] == "Phoenix Arena, Mumbai"
    assert event["category"] == "concert"
    assert event["price_paise"] == 149_900
    assert event["total_seats"] == 500
    assert event["available_seats"] == 500


def test_the_event_is_stored(client, admin_headers, payload, db_session):
    event_id = client.post(EVENTS_URL, json=payload, headers=admin_headers).json()["id"]

    stored = db_session.scalars(select(Event).where(Event.code == "ROCK-2027")).one()
    assert str(stored.id) == event_id
    assert stored.deleted_at is None


def test_the_code_is_stored_trimmed_and_uppercase(client, admin_headers, payload):
    payload["code"] = "  rock-2027 "

    response = client.post(EVENTS_URL, json=payload, headers=admin_headers)

    assert response.json()["code"] == "ROCK-2027"


def test_name_and_venue_are_trimmed(client, admin_headers, payload):
    payload["name"] = "  Rock Night  "
    payload["venue"] = " Phoenix Arena, Mumbai "

    event = client.post(EVENTS_URL, json=payload, headers=admin_headers).json()

    assert event["name"] == "Rock Night"
    assert event["venue"] == "Phoenix Arena, Mumbai"


def test_a_start_time_given_in_ist_is_returned_in_utc(client, admin_headers, payload):
    payload["starts_at"] = "2027-06-08T19:30:00+05:30"

    event = client.post(EVENTS_URL, json=payload, headers=admin_headers).json()

    assert event["starts_at"] == "2027-06-08T14:00:00Z"


def test_a_free_event_is_allowed(client, admin_headers, payload):
    payload["price_paise"] = 0

    assert client.post(EVENTS_URL, json=payload, headers=admin_headers).status_code == 201


def test_creating_an_event_requires_authentication(client, payload):
    assert client.post(EVENTS_URL, json=payload).status_code == 401


def test_a_regular_user_cannot_create_events(client, user_headers, payload):
    response = client.post(EVENTS_URL, json=payload, headers=user_headers)

    assert response.status_code == 403
