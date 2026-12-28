"""Tests for POST /api/v1/places/addresses/."""

from __future__ import annotations

from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.places.tests.conftest import FakeGeoapify
from apps.places.tests.factories import make_country, make_place
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/places/addresses/"


@pytest.fixture
def client() -> APIClient:
    client = APIClient()
    client.force_authenticate(user=UserFactory())
    return client


def _search(client: APIClient, search: Any = "mare street") -> Any:
    return client.post(URL, {"search": search}, format="json")


def _result(**changes: Any) -> dict[str, Any]:
    return {
        "result_type": "street",
        "street": "Main Street",
        "city": "Little Village",
        "country_code": "gb",
        "lat": 51.5,
        "lon": 0,
        **changes,
    }


def test_signed_out_callers_are_refused(geoapify: FakeGeoapify) -> None:
    assert _search(APIClient()).status_code == 401
    assert geoapify.requests == []


def test_find_an_address(client: APIClient, geoapify: FakeGeoapify) -> None:
    london = make_place("London", region="England")
    geoapify.answer("mixed")

    response = _search(client)

    assert response.status_code == 200
    data = response.json()
    assert data["available"] is True
    assert [address["label"] for address in data["results"]] == [
        "291 Mare Street, London, E8 1EJ, United Kingdom",
        "12 Mare Street, London, E8 4RP, United Kingdom",
        "Mare Street, London, United Kingdom",
    ]
    assert data["results"][0]["venue"] == "Hackney Empire"
    assert data["results"][1] == {
        "label": "12 Mare Street, London, E8 4RP, United Kingdom",
        "venue": None,
        "street": "12 Mare Street",
        "postcode": "E8 4RP",
        "state": "England",
        "place": {
            "id": london.pk,
            "name": "London",
            "region": "England",
            "country": "United Kingdom",
        },
        "place_is_nearest": False,
        "latitude": 51.5361,
        "longitude": -0.0573,
    }


@pytest.mark.parametrize("search", ["", "ab", "  ab  ", "a" * 201, None])
def test_the_text_has_3_to_200_characters(
    client: APIClient, geoapify: FakeGeoapify, search: Any
) -> None:
    response = _search(client, search)

    assert response.status_code == 400
    assert list(response.json()["errors"]) == ["search"]
    assert geoapify.requests == []


@pytest.mark.parametrize("search", ["abc", "a" * 200, " abc "])
def test_the_shortest_and_longest_text(
    client: APIClient, geoapify: FakeGeoapify, search: str
) -> None:
    geoapify.answer("nothing")

    assert _search(client, search).json() == {"available": True, "results": []}


def test_not_available_is_not_an_error(
    client: APIClient, geoapify: FakeGeoapify, settings: Any
) -> None:
    geoapify.fail(500)
    failed = _search(client)
    settings.GEOAPIFY_API_KEY = ""
    without_key = _search(client)

    for response in (failed, without_key):
        assert response.status_code == 200
        assert response.json() == {"available": False, "results": []}


def test_the_town_from_each_rule(client: APIClient, geoapify: FakeGeoapify) -> None:
    only = make_place("Leeds", latitude=53.8, longitude=-1.55)
    make_place("Newport", latitude=51.58, longitude=-3.0)
    close = make_place("Newport", latitude=50.7, longitude=-1.29)
    nearest = make_place("Town", latitude=51.4, longitude=0)
    make_country("GH")
    geoapify.answer_results(
        _result(city="Leeds"),
        _result(city="Newport", lat=50.71, lon=-1.3),
        _result(),
        _result(country_code="gh", city="Accra", lat=5.55, lon=-0.2),
        _result(country_code="xx", city="Nowhere"),
    )

    results = _search(client).json()["results"]

    assert [
        (address["place"] and address["place"]["id"], address["place_is_nearest"])
        for address in results
    ] == [
        (only.pk, False),
        (close.pk, False),
        (nearest.pk, True),
        (None, False),
        (None, False),
    ]
    assert [address["label"] for address in results[2:]] == [
        # Not the nearest town, or people would not know their own address.
        "Main Street, Little Village, United Kingdom",
        "Main Street, Accra, Ghana",
        "Main Street, Nowhere",
    ]


def test_thirty_searches_a_minute(client: APIClient, geoapify: FakeGeoapify) -> None:
    geoapify.answer("nothing")

    assert {_search(client).status_code for _ in range(30)} == {200}
    assert _search(client).status_code == 429

    # Each person has their own limit.
    other = APIClient()
    other.force_authenticate(user=UserFactory())
    assert _search(other).status_code == 200


def test_the_text_is_not_accepted_in_the_web_address(
    client: APIClient, geoapify: FakeGeoapify
) -> None:
    assert client.get(URL, {"search": "mare street"}).status_code == 405
    assert client.post(f"{URL}?search=mare+street").status_code == 400
    assert geoapify.requests == []
