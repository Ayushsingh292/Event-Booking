"""POST /api/events/{id}/add-seats: admins add capacity to an event."""

import uuid
from datetime import timedelta

import pytest

from app.models import Event


def add_seats_url(event_id):
    return f"/api/events/{event_id}/add-seats"


@pytest.fixture
def event(create_event):
    return create_event(code="ROCK-2027", total_seats=100, available_seats=40)


def test_an_admin_adds_seats_to_total_and_available(client, admin_headers, event):
    response = client.post(add_seats_url(event.id), json={"seats": 25}, headers=admin_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(event.id)
    assert body["total_seats"] == 125
    assert body["available_seats"] == 65


def test_the_new_counts_are_stored(client, admin_headers, event, db_session):
    client.post(add_seats_url(event.id), json={"seats": 25}, headers=admin_headers)

    db_session.expire_all()
    stored = db_session.get(Event, event.id)
    assert (stored.total_seats, stored.available_seats) == (125, 65)


def test_a_sold_out_event_can_be_reopened(client, admin_headers, create_event):
    sold_out = create_event(total_seats=50, available_seats=0)

    response = client.post(add_seats_url(sold_out.id), json={"seats": 10}, headers=admin_headers)

    assert response.json()["available_seats"] == 10


def test_login_is_required(client, event):
    response = client.post(add_seats_url(event.id), json={"seats": 1})

    assert response.status_code == 401


def test_users_cannot_add_seats(client, user_headers, event):
    response = client.post(add_seats_url(event.id), json={"seats": 1}, headers=user_headers)

    assert response.status_code == 403


def test_an_unknown_event_is_not_found(client, admin_headers):
    response = client.post(add_seats_url(uuid.uuid4()), json={"seats": 1}, headers=admin_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_a_deleted_event_is_not_found(client, admin_headers, create_event):
    deleted = create_event(deleted=True)

    response = client.post(add_seats_url(deleted.id), json={"seats": 1}, headers=admin_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "EVENT_NOT_FOUND"


@pytest.mark.parametrize("started", [timedelta(0), timedelta(hours=2)])
def test_an_event_that_has_started_gets_no_more_seats(
    client, admin_headers, create_event, now, started, db_session
):
    running = create_event(starts_at=now - started, total_seats=10, available_seats=10)

    response = client.post(add_seats_url(running.id), json={"seats": 5}, headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVENT_ALREADY_STARTED"
    db_session.expire_all()
    assert db_session.get(Event, running.id).total_seats == 10


@pytest.mark.parametrize("seats", [0, -5, 2.5, "10", True, None])
def test_seats_must_be_a_positive_whole_number(client, admin_headers, event, seats):
    response = client.post(add_seats_url(event.id), json={"seats": seats}, headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "seats"


def test_seats_are_required(client, admin_headers, event):
    response = client.post(add_seats_url(event.id), json={}, headers=admin_headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "seats"
