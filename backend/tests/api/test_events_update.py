"""PUT /api/events/{id}: admins edit an event's details (never its seats)."""

import uuid
from datetime import timedelta

import pytest

from app.models import Event


def event_url(event_id):
    return f"/api/events/{event_id}"


@pytest.fixture
def event(create_event, now):
    return create_event(
        code="ROCK-2027",
        name="Rock Night",
        venue="Phoenix Arena, Mumbai",
        category="concert",
        starts_at=now + timedelta(days=7),
        price_paise=149_900,
        total_seats=500,
        available_seats=420,
    )


@pytest.fixture
def changes(now):
    """A complete, valid replacement for the event's editable fields."""
    return {
        "code": "ROCK-2027-B",
        "name": "Rock Night Reloaded",
        "venue": "NSCI Dome, Mumbai",
        "category": "theatre",
        "starts_at": (now + timedelta(days=14)).isoformat(),
        "price_paise": 199_900,
    }


def test_an_admin_updates_every_editable_field(client, admin_headers, event, changes):
    response = client.put(event_url(event.id), json=changes, headers=admin_headers)

    assert response.status_code == 200
    assert response.json() == {
        "id": str(event.id),
        "code": "ROCK-2027-B",
        "name": "Rock Night Reloaded",
        "venue": "NSCI Dome, Mumbai",
        "category": "theatre",
        "starts_at": "2027-06-15T12:00:00Z",
        "price_paise": 199_900,
        "total_seats": 500,
        "available_seats": 420,
    }


def test_the_changes_are_stored(client, admin_headers, event, changes, db_session):
    client.put(event_url(event.id), json=changes, headers=admin_headers)

    db_session.expire_all()
    stored = db_session.get(Event, event.id)
    assert stored.code == "ROCK-2027-B"
    assert stored.price_paise == 199_900
    assert stored.total_seats == 500
    assert stored.available_seats == 420


def test_the_event_can_keep_its_own_code(client, admin_headers, event, changes):
    changes["code"] = "rock-2027"

    response = client.put(event_url(event.id), json=changes, headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["code"] == "ROCK-2027"


def test_login_is_required(client, event, changes):
    response = client.put(event_url(event.id), json=changes)

    assert response.status_code == 401


def test_users_cannot_update_events(client, user_headers, event, changes):
    response = client.put(event_url(event.id), json=changes, headers=user_headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_an_unknown_event_is_not_found(client, admin_headers, changes):
    response = client.put(event_url(uuid.uuid4()), json=changes, headers=admin_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_a_deleted_event_is_not_found(client, admin_headers, create_event, changes):
    deleted = create_event(deleted=True)

    response = client.put(event_url(deleted.id), json=changes, headers=admin_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_a_malformed_id_is_a_validation_error(client, admin_headers, changes):
    response = client.put(event_url("not-a-uuid"), json=changes, headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "event_id"


# Validation


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("code", "has space"),
        ("code", "X" * 33),
        ("name", "   "),
        ("venue", "v" * 201),
        ("category", "music"),
        ("starts_at", "2027-07-01T19:30:00"),
        ("price_paise", -1),
        ("price_paise", "100"),
    ],
)
def test_invalid_values_are_rejected(client, admin_headers, event, changes, field, value):
    changes[field] = value

    response = client.put(event_url(event.id), json=changes, headers=admin_headers)

    assert response.status_code == 422
    assert [detail["field"] for detail in response.json()["error"]["details"]] == [field]


@pytest.mark.parametrize(
    "field", ["code", "name", "venue", "category", "starts_at", "price_paise"]
)
def test_every_editable_field_is_required(client, admin_headers, event, changes, field):
    del changes[field]

    response = client.put(event_url(event.id), json=changes, headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


@pytest.mark.parametrize("field", ["total_seats", "available_seats", "deleted_at"])
def test_seats_and_other_fields_cannot_be_sent(client, admin_headers, event, changes, field):
    changes[field] = 1000

    response = client.put(event_url(event.id), json=changes, headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == field


@pytest.mark.parametrize("offset", [timedelta(0), -timedelta(days=1)])
def test_the_start_time_cannot_move_to_now_or_the_past(
    client, admin_headers, event, changes, now, offset
):
    changes["starts_at"] = (now + offset).isoformat()

    response = client.put(event_url(event.id), json=changes, headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "START_TIME_NOT_IN_FUTURE"


def test_a_rejected_update_changes_nothing(client, admin_headers, event, changes, now, db_session):
    changes["starts_at"] = (now - timedelta(days=1)).isoformat()

    client.put(event_url(event.id), json=changes, headers=admin_headers)

    db_session.expire_all()
    stored = db_session.get(Event, event.id)
    assert stored.code == "ROCK-2027"
    assert stored.starts_at == now + timedelta(days=7)


# Conflicts


@pytest.mark.parametrize("started", [timedelta(0), timedelta(hours=2)])
def test_an_event_that_has_started_cannot_be_edited(
    client, admin_headers, create_event, changes, now, started, db_session
):
    running = create_event(code="RUNNING", starts_at=now - started)

    response = client.put(event_url(running.id), json=changes, headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_ALREADY_STARTED"
    db_session.expire_all()
    assert db_session.get(Event, running.id).code == "RUNNING"


@pytest.mark.parametrize("taken", ["OTHER-1", "other-1", "  Other-1 "])
def test_the_code_cannot_change_to_another_events_code(
    client, admin_headers, create_event, event, changes, taken, db_session
):
    create_event(code="OTHER-1")
    changes["code"] = taken

    response = client.put(event_url(event.id), json=changes, headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_CODE_TAKEN"
    db_session.expire_all()
    assert db_session.get(Event, event.id).code == "ROCK-2027"


def test_a_deleted_events_code_stays_reserved(client, admin_headers, create_event, event, changes):
    create_event(code="RETIRED", deleted=True)
    changes["code"] = "RETIRED"

    response = client.put(event_url(event.id), json=changes, headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_CODE_TAKEN"
