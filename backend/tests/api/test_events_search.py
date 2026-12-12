"""GET /api/events/search: logged-in users filter events."""

from datetime import timedelta

import pytest

SEARCH_URL = "/api/events/search"


def codes(response):
    return [event["code"] for event in response.json()["items"]]


def search(client, headers, **params):
    return client.get(SEARCH_URL, params=params, headers=headers)


def test_login_is_required(client):
    response = client.get(SEARCH_URL, params={"name": "rock"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


def test_without_filters_it_returns_upcoming_events_like_the_list(
    client, user_headers, create_event, now
):
    create_event(code="SOON", starts_at=now + timedelta(days=1))
    create_event(code="LATER", starts_at=now + timedelta(days=2))

    response = search(client, user_headers)

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["page"] == 1
    assert response.json()["page_size"] == 20
    assert codes(response) == ["SOON", "LATER"]


# Name and venue


def test_name_matches_part_of_the_name_ignoring_case(client, user_headers, create_event):
    create_event(code="ROCK", name="Sunburn Rock Night")
    create_event(code="JAZZ", name="Jazz by the Bay")

    response = search(client, user_headers, name="rOcK")

    assert codes(response) == ["ROCK"]
    assert response.json()["total"] == 1


def test_venue_matches_part_of_the_venue_ignoring_case(client, user_headers, create_event):
    create_event(code="MUM", venue="NSCI Dome, Mumbai")
    create_event(code="BLR", venue="Palace Grounds, Bengaluru")

    response = search(client, user_headers, venue="mumbai")

    assert codes(response) == ["MUM"]


def test_filters_combine_so_every_one_must_match(client, user_headers, create_event):
    create_event(code="BOTH", name="Rock Night", venue="Mumbai Arena")
    create_event(code="NAME-ONLY", name="Rock Night", venue="Delhi Stadium")
    create_event(code="VENUE-ONLY", name="Jazz Night", venue="Mumbai Arena")

    response = search(client, user_headers, name="rock", venue="mumbai")

    assert codes(response) == ["BOTH"]


def test_search_terms_are_trimmed(client, user_headers, create_event):
    create_event(code="ROCK", name="Rock Night")

    response = search(client, user_headers, name="  rock night  ")

    assert codes(response) == ["ROCK"]


def test_a_blank_term_is_ignored(client, user_headers, create_event):
    create_event(code="ANY")

    response = search(client, user_headers, name="   ", venue="")

    assert codes(response) == ["ANY"]


@pytest.mark.parametrize("term", ["%", "_", "\\"])
def test_wildcard_characters_match_literally(client, user_headers, create_event, term):
    create_event(code="PLAIN", name="Plain Show")
    create_event(code="SPECIAL", name=f"100{term} Fun")

    response = search(client, user_headers, name=term)

    assert codes(response) == ["SPECIAL"]


def test_a_term_longer_than_any_name_is_rejected(client, user_headers):
    response = search(client, user_headers, name="x" * 201)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "name"


def test_deleted_and_started_events_are_not_found(client, user_headers, create_event, now):
    create_event(code="DELETED", name="Rock Gone", deleted=True)
    create_event(code="STARTED", name="Rock Past", starts_at=now - timedelta(hours=1))
    create_event(code="UPCOMING", name="Rock Ahead")

    response = search(client, user_headers, name="rock")

    assert codes(response) == ["UPCOMING"]


def test_results_are_paginated(client, user_headers, create_event):
    for number in range(1, 4):
        create_event(code=f"R{number}", name="Rock")

    response = search(client, user_headers, name="rock", page=2, page_size=2)

    assert response.json() == {
        "items": response.json()["items"],
        "total": 3,
        "page": 2,
        "page_size": 2,
    }
    assert codes(response) == ["R3"]


def test_pagination_limits_match_the_list(client, user_headers):
    response = search(client, user_headers, page_size=101)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "page_size"
