"""POST /api/events: admins add new events."""

import uuid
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


# --- Validation -------------------------------------------------------------


def assert_rejected_field(response, field):
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert any(detail["field"] == field for detail in error["details"])


INVALID_VALUES = [
    ("code", ""),
    ("code", "   "),
    ("code", "ROCK 2027"),
    ("code", "ROCK!"),
    ("code", "X" * 33),
    ("name", ""),
    ("name", "   "),
    ("name", "N" * 201),
    ("venue", ""),
    ("venue", "V" * 201),
    ("category", "festival"),
    ("category", ""),
    ("starts_at", "not-a-date"),
    ("starts_at", "2027-06-08T19:30:00"),  # no offset: ambiguous between UTC and IST
    ("price_paise", -1),
    ("price_paise", 10.5),
    ("price_paise", "100"),
    ("price_paise", True),
    ("price_paise", 1_000_000_001),
    ("total_seats", 0),
    ("total_seats", -5),
    ("total_seats", 2.5),
    ("total_seats", "10"),
    ("total_seats", 1_000_001),
]


@pytest.mark.parametrize(("field", "value"), INVALID_VALUES)
def test_an_invalid_field_is_rejected(client, admin_headers, payload, field, value):
    payload[field] = value

    assert_rejected_field(client.post(EVENTS_URL, json=payload, headers=admin_headers), field)


@pytest.mark.parametrize(
    "field", ["code", "name", "venue", "category", "starts_at", "price_paise", "total_seats"]
)
def test_a_missing_field_is_rejected(client, admin_headers, payload, field):
    del payload[field]

    assert_rejected_field(client.post(EVENTS_URL, json=payload, headers=admin_headers), field)


@pytest.mark.parametrize("category", ["concert", "conference", "sports", "theatre", "other"])
def test_every_listed_category_is_accepted(client, admin_headers, payload, category):
    payload["category"] = category

    assert client.post(EVENTS_URL, json=payload, headers=admin_headers).status_code == 201


@pytest.mark.parametrize("offset", [timedelta(minutes=-1), timedelta(0)])
def test_an_event_cannot_start_in_the_past_or_right_now(
    client, admin_headers, payload, now, offset, db_session
):
    payload["starts_at"] = (now + offset).isoformat()

    response = client.post(EVENTS_URL, json=payload, headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "START_TIME_NOT_IN_FUTURE"
    assert db_session.scalars(select(Event)).all() == []


def test_an_event_one_minute_ahead_is_accepted(client, admin_headers, payload, now):
    payload["starts_at"] = (now + timedelta(minutes=1)).isoformat()

    assert client.post(EVENTS_URL, json=payload, headers=admin_headers).status_code == 201


# --- Unique event code ------------------------------------------------------


@pytest.mark.parametrize("second_code", ["ROCK-2027", "rock-2027", "  Rock-2027 "])
def test_a_code_already_in_use_is_rejected(
    client, admin_headers, payload, db_session, second_code
):
    client.post(EVENTS_URL, json=payload, headers=admin_headers)

    response = client.post(EVENTS_URL, json={**payload, "code": second_code}, headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_CODE_TAKEN"
    assert len(db_session.scalars(select(Event)).all()) == 1


def test_the_code_of_a_deleted_event_stays_reserved(
    client, admin_headers, payload, db_session, now
):
    event_id = client.post(EVENTS_URL, json=payload, headers=admin_headers).json()["id"]
    deleted = db_session.get(Event, uuid.UUID(event_id))
    deleted.deleted_at = now
    db_session.commit()

    response = client.post(EVENTS_URL, json=payload, headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_CODE_TAKEN"
