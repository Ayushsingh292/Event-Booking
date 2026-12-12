"""GET /api/events/search: logged-in users filter events."""

from datetime import datetime, timedelta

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


# Category and price


def test_category_matches_exactly(client, user_headers, create_event):
    create_event(code="GIG", category="concert")
    create_event(code="TALK", category="conference")

    response = search(client, user_headers, category="conference")

    assert codes(response) == ["TALK"]


@pytest.mark.parametrize("category", ["Concert", "music", ""])
def test_an_unknown_category_is_rejected(client, user_headers, category):
    response = search(client, user_headers, category=category)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "category"


def test_price_range_includes_both_ends(client, user_headers, create_event):
    create_event(code="P99", price_paise=99_99)
    create_event(code="P100", price_paise=100_00)
    create_event(code="P200", price_paise=200_00)
    create_event(code="P201", price_paise=200_01)

    response = search(client, user_headers, min_price=100_00, max_price=200_00)

    assert codes(response) == ["P100", "P200"]


def test_min_price_alone_sets_a_floor(client, user_headers, create_event):
    create_event(code="FREE", price_paise=0)
    create_event(code="PAID", price_paise=500)

    response = search(client, user_headers, min_price=1)

    assert codes(response) == ["PAID"]


def test_max_price_zero_finds_free_events(client, user_headers, create_event):
    create_event(code="FREE", price_paise=0)
    create_event(code="PAID", price_paise=500)

    response = search(client, user_headers, max_price=0)

    assert codes(response) == ["FREE"]


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"min_price": -1}, "min_price"),
        ({"max_price": -1}, "max_price"),
        ({"min_price": "cheap"}, "min_price"),
        ({"max_price": 10.5}, "max_price"),
        ({"min_price": 501, "max_price": 500}, "max_price"),
    ],
)
def test_invalid_prices_are_rejected(client, user_headers, params, field):
    response = search(client, user_headers, **params)

    assert response.status_code == 422
    assert [detail["field"] for detail in response.json()["error"]["details"]] == [field]


def test_an_equal_min_and_max_price_is_allowed(client, user_headers, create_event):
    create_event(code="EXACT", price_paise=500)

    response = search(client, user_headers, min_price=500, max_price=500)

    assert codes(response) == ["EXACT"]


def test_every_kind_of_filter_combines(client, user_headers, create_event):
    create_event(code="MATCH", name="Rock", venue="Pune", category="concert", price_paise=100)
    create_event(code="WRONG-CAT", name="Rock", venue="Pune", category="sports", price_paise=100)
    create_event(code="TOO-DEAR", name="Rock", venue="Pune", category="concert", price_paise=999)

    response = search(
        client, user_headers, name="rock", venue="pune", category="concert", max_price=500
    )

    assert codes(response) == ["MATCH"]


# Dates are calendar days in India Standard Time (UTC+05:30), the zone the
# app displays. The frozen "now" is 2027-06-01 17:30 IST.


def at(utc_text):
    return datetime.fromisoformat(utc_text)


def test_date_from_includes_events_that_have_already_happened(
    client, user_headers, create_event, now
):
    create_event(code="LAST-WEEK", starts_at=now - timedelta(days=7))
    create_event(code="EARLIER-TODAY", starts_at=now - timedelta(hours=1))
    create_event(code="TOMORROW", starts_at=now + timedelta(days=1))

    response = search(client, user_headers, date_from="2027-05-25")

    assert codes(response) == ["LAST-WEEK", "EARLIER-TODAY", "TOMORROW"]


def test_date_from_starts_at_midnight_ist(client, user_headers, create_event):
    create_event(code="BEFORE", starts_at=at("2027-05-29T18:29:59+00:00"))  # 23:59:59 IST, 29th
    create_event(code="MIDNIGHT", starts_at=at("2027-05-29T18:30:00+00:00"))  # 00:00 IST, 30th

    response = search(client, user_headers, date_from="2027-05-30")

    assert codes(response) == ["MIDNIGHT"]


def test_date_to_includes_the_whole_day_in_ist(client, user_headers, create_event):
    create_event(code="LAST-SECOND", starts_at=at("2027-06-05T18:29:59+00:00"))  # 23:59:59 IST
    create_event(code="NEXT-DAY", starts_at=at("2027-06-05T18:30:00+00:00"))  # 00:00 IST, 6th

    response = search(client, user_headers, date_to="2027-06-05")

    assert codes(response) == ["LAST-SECOND"]


def test_date_to_alone_still_hides_events_that_have_started(
    client, user_headers, create_event, now
):
    create_event(code="STARTED", starts_at=now - timedelta(hours=1))
    create_event(code="UPCOMING", starts_at=now + timedelta(hours=1))

    response = search(client, user_headers, date_to="2027-06-01")

    assert codes(response) == ["UPCOMING"]


def test_a_single_day_range(client, user_headers, create_event):
    create_event(code="ON-THE-DAY", starts_at=at("2027-06-03T10:00:00+00:00"))
    create_event(code="DAY-AFTER", starts_at=at("2027-06-04T10:00:00+00:00"))

    response = search(client, user_headers, date_from="2027-06-03", date_to="2027-06-03")

    assert codes(response) == ["ON-THE-DAY"]


def test_deleted_events_stay_hidden_in_past_searches(client, user_headers, create_event, now):
    create_event(code="DELETED-PAST", starts_at=now - timedelta(days=1), deleted=True)

    response = search(client, user_headers, date_from="2027-01-01")

    assert codes(response) == []


def test_the_widest_possible_dates_work(client, user_headers, create_event):
    create_event(code="ANY")

    response = search(client, user_headers, date_from="0001-01-01", date_to="9999-12-31")

    assert response.status_code == 200
    assert codes(response) == ["ANY"]


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"date_from": "tomorrow"}, "date_from"),
        ({"date_from": "01/06/2027"}, "date_from"),
        ({"date_to": "2027-13-01"}, "date_to"),
        ({"date_to": "2027-06-05T10:00:00"}, "date_to"),
        ({"date_from": "2027-06-06", "date_to": "2027-06-05"}, "date_to"),
    ],
)
def test_invalid_dates_are_rejected(client, user_headers, params, field):
    response = search(client, user_headers, **params)

    assert response.status_code == 422
    assert [detail["field"] for detail in response.json()["error"]["details"]] == [field]
