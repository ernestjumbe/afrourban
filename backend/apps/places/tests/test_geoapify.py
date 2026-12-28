"""Tests for the Geoapify client."""

from __future__ import annotations

import io
import logging
from contextlib import redirect_stdout
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
import requests
from django.core.cache import cache

from apps.places import geoapify as client
from apps.places.geoapify import (
    AddressSearchUnavailable,
    GeoapifyAddress,
    address_autocomplete,
)
from apps.places.tests.conftest import FakeGeoapify


def _unavailable(text: str = "12 mare") -> AddressSearchUnavailable:
    with pytest.raises(AddressSearchUnavailable) as caught:
        address_autocomplete(text=text)
    return caught.value


def test_a_venue_a_building_and_a_street_but_no_town(geoapify: FakeGeoapify) -> None:
    geoapify.answer("mixed")

    venue, building, street = address_autocomplete(text="mare street")

    assert venue == GeoapifyAddress(
        venue="Hackney Empire",
        street="291 Mare Street",
        postcode="E8 1EJ",
        city="London",
        state="England",
        country_code="GB",
        latitude=51.545012,
        longitude=-0.0555,
    )
    assert (building.venue, building.street) == (None, "12 Mare Street")
    assert (street.venue, street.street, street.postcode) == (None, "Mare Street", None)


def test_the_number_stands_where_the_country_puts_it(geoapify: FakeGeoapify) -> None:
    geoapify.answer("number_last")

    streets = [address.street for address in address_autocomplete(text="12")]

    assert streets == ["Istedgade 12", "Calle Mayor 12"]


def test_real_answers(geoapify: FakeGeoapify) -> None:
    """Answers that Geoapify gave on 2026-12-28, for public places."""
    geoapify.answer("real")

    addresses = address_autocomplete(text="any")

    assert [(address.venue, address.street, address.city) for address in addresses] == [
        (None, "10 Downing Street", "London"),
        # A comma within the street, and no postcode.
        ("Freedom Park", "1 Hospital Road, Broad Street", "Lagos"),
        # The district has the name of the street.
        (None, "Marechal Hermes 12", "Rio de Janeiro"),
        (None, "109 Rue Oberkampf", "Paris"),
        (None, "36 Nathan Road", "Hong Kong"),
    ]


@pytest.mark.parametrize(
    ("number", "street", "formatted", "expected"),
    [
        ("75", "Rue Lepic", "75 Rue Lepic, 75018 Paris, France", "75 Rue Lepic"),
        ("7", "Rue Lepic", "7, Rue Lepic, 7 Paris, France", "7 Rue Lepic"),
        ("1", "Main Street", "11 Main Street, Main Street 1", "Main Street 1"),
        ("5", "A+B (Weg)", "A+B (Weg) 5, Bonn, Germany", "A+B (Weg) 5"),
    ],
)
def test_the_first_place_of_the_number_counts(
    geoapify: FakeGeoapify, number: str, street: str, formatted: str, expected: str
) -> None:
    geoapify.answer_results(
        {
            "result_type": "building",
            "housenumber": number,
            "street": street,
            "formatted": formatted,
            "country_code": "fr",
            "lat": 48.8,
            "lon": 2.3,
        }
    )

    [address] = address_autocomplete(text="any")

    assert address.street == expected


def test_missing_and_wrong_fields(geoapify: FakeGeoapify) -> None:
    geoapify.answer("missing_fields")

    [address] = address_autocomplete(text="oxford street")

    assert address == GeoapifyAddress(
        venue=None,
        street="Oxford Street 5",
        postcode=None,
        city=None,
        state=None,
        country_code="GH",
        latitude=5.556,
        longitude=-0.182,
    )


def test_at_most_five(geoapify: FakeGeoapify) -> None:
    geoapify.answer_results(
        *(
            {
                "result_type": "street",
                "street": f"Street {number}",
                "country_code": "gb",
                "lat": 51.5,
                "lon": 0,
            }
            for number in range(10)
        )
    )

    addresses = address_autocomplete(text="street")

    assert [address.street for address in addresses] == [
        f"Street {number}" for number in range(5)
    ]


def test_geoapify_gets_only_the_text(geoapify: FakeGeoapify) -> None:
    geoapify.answer("nothing")

    address_autocomplete(text="  12   Mare Street ")

    [request] = geoapify.requests
    url = urlsplit(str(request.url))
    assert (url.scheme, url.netloc, url.path) == (
        "https",
        "api-eu.geoapify.com",
        "/v1/geocode/autocomplete",
    )
    assert parse_qs(url.query) == {
        "text": ["12 Mare Street"],
        "format": ["json"],
        "lang": ["en"],
        "limit": ["10"],
    }
    assert request.body is None
    assert {name.lower() for name in request.headers} == {
        "accept",
        "accept-encoding",
        "connection",
        "user-agent",
        "x-api-key",
    }
    assert request.headers["x-api-key"] == "test-key"
    assert geoapify.options[0]["timeout"] == (3, 6)


def test_no_key_makes_no_request(geoapify: FakeGeoapify, settings) -> None:
    settings.GEOAPIFY_API_KEY = ""

    _unavailable()

    assert geoapify.requests == []


@pytest.mark.parametrize("sample", ["mixed", "nothing"])
def test_the_same_search_is_answered_from_the_cache(
    geoapify: FakeGeoapify, sample: str
) -> None:
    geoapify.answer(sample)
    first = address_autocomplete(text="Mare Street")
    geoapify.fail(500)

    assert address_autocomplete(text=" mare   STREET ") == first
    assert len(geoapify.requests) == 1


def test_the_cache_key_does_not_hold_the_text(
    geoapify: FakeGeoapify, monkeypatch: pytest.MonkeyPatch
) -> None:
    keys: list[str] = []
    monkeypatch.setattr(cache, "set", lambda key, *args: keys.append(key))
    geoapify.answer("mixed")

    address_autocomplete(text="mare")

    [key] = keys
    assert "mare" not in key


@pytest.mark.parametrize(
    "body",
    [
        requests.ConnectTimeout("url with the text"),
        requests.ReadTimeout("url with the text"),
        requests.ConnectionError("url with the text"),
        b"<html>",
        b"[]",
        b"{}",
        b'{"results": null}',
        b"\xff\xfe",
    ],
)
def test_a_failure_is_not_kept(geoapify: FakeGeoapify, body: bytes | Exception) -> None:
    geoapify.body = body
    error = _unavailable()
    # The first error holds what was typed.
    assert (str(error), error.__cause__, error.__context__) == ("", None, None)

    geoapify.answer("mixed")
    assert address_autocomplete(text="12 mare")
    assert len(geoapify.requests) == 2


@pytest.mark.parametrize("status", [302, 400, 403, 500, 503])
def test_other_statuses_do_not_pause(geoapify: FakeGeoapify, status: int) -> None:
    geoapify.fail(status)
    _unavailable()

    geoapify.answer("mixed")
    assert address_autocomplete(text="12 mare")


@pytest.mark.parametrize("status", [401, 429])
def test_a_wrong_key_or_too_many_requests_pause_the_search(
    geoapify: FakeGeoapify, status: int
) -> None:
    geoapify.answer("mixed")
    kept = address_autocomplete(text="kept")
    geoapify.fail(status)
    _unavailable()

    geoapify.answer("mixed")
    _unavailable("another text")
    assert len(geoapify.requests) == 2
    # Saved answers still work.
    assert address_autocomplete(text="kept") == kept

    cache.delete(client.PAUSED_KEY)
    assert address_autocomplete(text="another text")


def test_the_daily_limit(
    geoapify: FakeGeoapify, settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Clock(datetime):
        day = 28

        @classmethod
        def now(cls, tz=None):
            assert tz is UTC
            return cls(2026, 12, cls.day, 23, 59, tzinfo=tz)

    monkeypatch.setattr(client, "datetime", Clock)
    settings.GEOAPIFY_DAILY_LIMIT = 2
    geoapify.answer("mixed")
    address_autocomplete(text="one")
    address_autocomplete(text="one")  # From the cache, so it does not count.
    address_autocomplete(text="two")

    _unavailable("three")
    assert len(geoapify.requests) == 2
    assert address_autocomplete(text="two")

    Clock.day = 29
    assert address_autocomplete(text="three")


def test_a_failed_request_counts(geoapify: FakeGeoapify, settings) -> None:
    settings.GEOAPIFY_DAILY_LIMIT = 1
    geoapify.fail(500)
    _unavailable()

    geoapify.answer("mixed")
    _unavailable()
    assert len(geoapify.requests) == 1


def test_logs_hold_neither_the_text_nor_the_key(
    geoapify: FakeGeoapify, settings, caplog: pytest.LogCaptureFixture
) -> None:
    settings.GEOAPIFY_DAILY_LIMIT = 4
    settings.GEOAPIFY_API_KEY = "secret-key"
    output = io.StringIO()
    # structlog prints; other libraries use `logging`.
    with redirect_stdout(output), caplog.at_level(logging.INFO):
        geoapify.body = requests.ConnectTimeout("/autocomplete?text=private-text")
        _unavailable("private-text")
        geoapify.fail(500, b"private-text")
        _unavailable("private-text")
        geoapify.answer("mixed")
        address_autocomplete(text="private-text again")
        geoapify.fail(429)
        _unavailable("private-text")
        cache.delete(client.PAUSED_KEY)
        _unavailable("private-text")

    log = output.getvalue() + caplog.text
    for word in ("timeout", "refused", "500", "429", "daily_limit"):
        assert word in log
    for word in ("private-text", "secret-key", "Mare"):
        assert word not in log
