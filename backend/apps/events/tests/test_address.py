"""Tests for the coordinates and the optional parts of an event's address."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.events.models import Event, EventAuditEntry, EventBookmark
from apps.events.tests.factories import EventBookmarkFactory
from apps.events.tests.test_places import _admin_data
from apps.notifications.models import Notification
from apps.places.models import Place
from apps.places.tests.factories import make_place
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/events/"


@pytest.fixture
def owner() -> Any:
    return UserFactory()


@pytest.fixture
def client(owner: Any) -> APIClient:
    client = APIClient()
    client.force_authenticate(owner)
    return client


def _create(client: APIClient, location: dict[str, Any]) -> Any:
    start = timezone.now() + timedelta(days=7)
    return client.post(
        URL,
        {
            "title": "Night",
            "description": "Music.",
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(hours=2)).isoformat(),
            "location": {"type": "physical", **location},
        },
        format="json",
    )


@pytest.fixture
def address(copenhagen: Place) -> dict[str, Any]:
    return {
        "type": "physical",
        "place_id": copenhagen.pk,
        "street": "Istedgade 12",
        "postcode": "1650",
    }


@pytest.fixture
def event(client: APIClient, address: dict[str, Any]) -> Event:
    """An event with coordinates that one person bookmarked."""

    response = _create(client, {**address, "latitude": 55.67, "longitude": 12.56})
    event = Event.objects.get(pk=response.json()["id"])
    EventBookmarkFactory.create(event=event)
    return event


def _patch(client: APIClient, event: Event, location: dict[str, Any]) -> Any:
    return client.patch(f"{URL}{event.pk}/", {"location": location}, format="json")


def _position(response: Any) -> tuple[Any, Any]:
    location = response.json()["location"]
    return location["latitude"], location["longitude"]


@pytest.mark.parametrize("by_id", [True, False])
def test_an_event_in_ghana_without_a_postcode(client: APIClient, by_id: bool) -> None:
    accra = make_place("Accra", "GH", region="Greater Accra")
    town = {"place_id": accra.pk} if by_id else {"city": "accra", "country": "Ghana"}

    response = _create(client, {**town, "street": "Oxford Street"})

    assert response.status_code == 201, response.json()
    assert response.json()["location"] == {
        "type": "physical",
        "web_url": None,
        "country": "Ghana",
        "state": "Greater Accra",
        "city": "Accra",
        "postcode": None,
        "venue": None,
        "street": "Oxford Street",
        "place": {
            "id": accra.pk,
            "name": "Accra",
            "region": "Greater Accra",
            "country": "Ghana",
        },
        "latitude": None,
        "longitude": None,
    }


def test_a_town_without_a_region_is_its_own_state(client: APIClient) -> None:
    make_place("Singapore", "SG")

    response = _create(client, {"city": "Singapore", "country": "Singapore"})

    assert response.json()["location"]["state"] == "Singapore"


def test_only_new_coordinates_tell_nobody(
    client: APIClient, event: Event, address: dict[str, Any]
) -> None:
    response = _patch(client, event, {**address, "latitude": 55.68, "longitude": 12.5})

    assert _position(response) == (55.68, 12.5)
    assert not EventAuditEntry.objects.exists()
    assert not Notification.objects.exists()


def test_the_same_address_keeps_its_coordinates(
    client: APIClient, event: Event, address: dict[str, Any]
) -> None:
    same = _patch(client, event, {**address, "venue": "Vega", "street": "Istedgade 12 "})
    assert _position(same) == (55.67, 12.56)

    title = client.patch(f"{URL}{event.pk}/", {"title": "Late"}, format="json")
    assert _position(title) == (55.67, 12.56)

    removed = _patch(client, event, {**address, "latitude": None, "longitude": None})
    assert _position(removed) == (None, None)


@pytest.mark.parametrize("change", ["street", "postcode", "place_id"])
def test_a_changed_address_removes_the_coordinates(
    client: APIClient, event: Event, address: dict[str, Any], change: str
) -> None:
    value = make_place("Aarhus", "DK").pk if change == "place_id" else "2"

    response = _patch(client, event, {**address, change: value})

    assert response.status_code == 200
    assert _position(response) == (None, None)
    event.refresh_from_db()
    assert (event.latitude, event.longitude) == (None, None)


def test_an_online_event_has_no_coordinates(client: APIClient, event: Event) -> None:
    response = _patch(
        client,
        event,
        {
            "type": "web",
            "web_url": "https://example.com/live",
            "latitude": 1,
            "longitude": 1,
        },
    )

    assert _position(response) == (None, None)
    assert response.json()["location"]["place"] is None


@pytest.mark.parametrize(
    "coordinates",
    [
        {"latitude": 1},
        {"longitude": 1},
        {"latitude": 91, "longitude": 1},
        {"latitude": 1, "longitude": "nan"},
    ],
)
def test_wrong_coordinates(
    client: APIClient, event: Event, address: dict[str, Any], coordinates: Any
) -> None:
    assert _patch(client, event, {**address, **coordinates}).status_code == 400
    event.refresh_from_db()
    assert float(event.latitude or 0) == 55.67


def test_the_public_summary_has_no_address(event: Event) -> None:
    summary = APIClient().get(f"{URL}{event.pk}/summary/").json()

    assert summary["city"] == "Copenhagen"
    assert not {"location", "place", "latitude", "longitude", "street"} & set(summary)


def test_lists_load_the_towns_with_the_events(
    client: APIClient,
    owner: Any,
    address: dict[str, Any],
    django_assert_num_queries: Any,
) -> None:
    for _ in range(3):
        _create(client, address)
    for event in Event.objects.all():
        EventBookmark.objects.create(event=event, user=owner)

    for path in ("", "bookmarks/"):
        # The count and the rows.
        with django_assert_num_queries(2):
            results = client.get(URL + path).json()["results"]
        assert [item["location"]["place"]["name"] for item in results] == [
            "Copenhagen"
        ] * 3


def test_the_database_refuses_half_a_position(event: Event) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Event.objects.filter(pk=event.pk).update(longitude=None)


def _admin_save(admin_client: Client, event: Event, **changes: Any) -> None:
    data = {
        **_admin_data(event),
        "location_street": event.location_street or "",
        "timezone": event.timezone,
        **changes,
    }
    response = admin_client.post(
        reverse("admin:events_event_change", args=[event.pk]),
        {name: "" if value is None else value for name, value in data.items()},
    )
    assert response.status_code == 302, response.context["adminform"].form.errors
    event.refresh_from_db()


def test_admin_keeps_or_removes_the_coordinates(
    admin_client: Client, event: Event
) -> None:
    _admin_save(admin_client, event, title="Late night")
    assert float(event.latitude or 0) == 55.67

    _admin_save(admin_client, event, location_street="Istedgade 14")
    assert (event.latitude, event.longitude) == (None, None)


def test_admin_new_town_removes_the_coordinates(
    admin_client: Client, event: Event
) -> None:
    aarhus = make_place("Aarhus", "DK", region="Central Denmark")

    _admin_save(admin_client, event, place=aarhus.pk)

    assert (event.place, event.latitude) == (aarhus, None)


def test_admin_postcode_and_state_can_be_empty(
    admin_client: Client, event: Event, copenhagen: Place
) -> None:
    # The name alone would not say which one it is.
    make_place("Copenhagen", "DK", region="Elsewhere")

    _admin_save(admin_client, event, location_postcode="", location_state="")

    assert event.location_postcode is None
    assert event.location_state == "Capital Region"
    assert event.place == copenhagen
