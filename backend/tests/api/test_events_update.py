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
