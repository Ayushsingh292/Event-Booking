"""GET /api/events: logged-in users browse upcoming events."""

from datetime import timedelta

import pytest

EVENTS_URL = "/api/events"


def codes(response):
    return [event["code"] for event in response.json()["items"]]


def test_login_is_required(client):
    response = client.get(EVENTS_URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


def test_a_user_sees_upcoming_events_with_full_details(client, user_headers, create_event, now):
    event = create_event(
        code="JAZZ-1",
        name="Jazz Evening",
        venue="Blue Frog, Mumbai",
        category="concert",
        starts_at=now + timedelta(days=3),
        price_paise=99_900,
        total_seats=200,
        available_seats=150,
    )

    response = client.get(EVENTS_URL, headers=user_headers)

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": str(event.id),
                "code": "JAZZ-1",
                "name": "Jazz Evening",
                "venue": "Blue Frog, Mumbai",
                "category": "concert",
                "starts_at": "2027-06-04T12:00:00Z",
                "price_paise": 99_900,
                "total_seats": 200,
                "available_seats": 150,
            }
        ],
        "total": 1,
        "page": 1,
        "page_size": 20,
    }


def test_an_empty_list_when_there_are_no_events(client, user_headers):
    response = client.get(EVENTS_URL, headers=user_headers)

    assert response.json() == {"items": [], "total": 0, "page": 1, "page_size": 20}


def test_admins_can_list_events_too(client, admin_headers, create_event):
    create_event(code="ADMIN-VIEW")

    response = client.get(EVENTS_URL, headers=admin_headers)

    assert response.status_code == 200
    assert codes(response) == ["ADMIN-VIEW"]


def test_events_are_sorted_by_start_time_soonest_first(client, user_headers, create_event, now):
    create_event(code="LATER", starts_at=now + timedelta(days=10))
    create_event(code="SOONEST", starts_at=now + timedelta(minutes=5))
    create_event(code="MIDDLE", starts_at=now + timedelta(days=2))

    response = client.get(EVENTS_URL, headers=user_headers)

    assert codes(response) == ["SOONEST", "MIDDLE", "LATER"]


def test_events_that_have_started_are_hidden(client, user_headers, create_event, now):
    create_event(code="PAST", starts_at=now - timedelta(days=1))
    create_event(code="STARTING-NOW", starts_at=now)
    create_event(code="UPCOMING", starts_at=now + timedelta(seconds=1))

    response = client.get(EVENTS_URL, headers=user_headers)

    assert codes(response) == ["UPCOMING"]
    assert response.json()["total"] == 1


def test_deleted_events_are_hidden(client, user_headers, create_event):
    create_event(code="CANCELLED", deleted=True)
    create_event(code="ON")

    response = client.get(EVENTS_URL, headers=user_headers)

    assert codes(response) == ["ON"]
    assert response.json()["total"] == 1


def test_sold_out_events_are_still_listed(client, user_headers, create_event):
    create_event(code="SOLD-OUT", total_seats=10, available_seats=0)

    response = client.get(EVENTS_URL, headers=user_headers)

    assert codes(response) == ["SOLD-OUT"]
    assert response.json()["items"][0]["available_seats"] == 0


# Pagination


def test_pages_split_the_list_and_keep_the_total(client, user_headers, create_event):
    for number in range(1, 6):
        create_event(code=f"E{number}")

    pages = [
        client.get(EVENTS_URL, params={"page": page, "page_size": 2}, headers=user_headers).json()
        for page in (1, 2, 3)
    ]

    assert [[event["code"] for event in page["items"]] for page in pages] == [
        ["E1", "E2"],
        ["E3", "E4"],
        ["E5"],
    ]
    assert [(page["page"], page["page_size"], page["total"]) for page in pages] == [
        (1, 2, 5),
        (2, 2, 5),
        (3, 2, 5),
    ]


def test_a_page_past_the_end_is_empty(client, user_headers, create_event):
    create_event()

    response = client.get(EVENTS_URL, params={"page": 2}, headers=user_headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 1, "page": 2, "page_size": 20}


def test_the_default_page_holds_twenty_events(client, user_headers, create_event):
    for _ in range(21):
        create_event()

    response = client.get(EVENTS_URL, headers=user_headers)

    assert len(response.json()["items"]) == 20
    assert response.json()["total"] == 21


def test_page_size_can_be_one_hundred(client, user_headers):
    response = client.get(EVENTS_URL, params={"page_size": 100}, headers=user_headers)

    assert response.status_code == 200
    assert response.json()["page_size"] == 100


def test_events_starting_together_are_not_repeated_across_pages(
    client, user_headers, create_event, now
):
    same_time = now + timedelta(days=1)
    created = {create_event(starts_at=same_time).code for _ in range(4)}

    seen = []
    for page in (1, 2, 3, 4):
        response = client.get(
            EVENTS_URL, params={"page": page, "page_size": 1}, headers=user_headers
        )
        seen += codes(response)

    assert sorted(seen) == sorted(created)


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"page": 0}, "page"),
        ({"page": -1}, "page"),
        ({"page": "two"}, "page"),
        ({"page_size": 0}, "page_size"),
        ({"page_size": 101}, "page_size"),
        ({"page_size": "many"}, "page_size"),
    ],
)
def test_invalid_pagination_is_rejected(client, user_headers, params, field):
    response = client.get(EVENTS_URL, params=params, headers=user_headers)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert [detail["field"] for detail in error["details"]] == [field]


def test_an_absurdly_large_page_is_rejected_rather_than_crashing(client, user_headers):
    response = client.get(EVENTS_URL, params={"page": 10**20}, headers=user_headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "page"
