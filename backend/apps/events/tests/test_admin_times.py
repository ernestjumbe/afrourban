"""Time zones and local days in the Django admin."""

from __future__ import annotations

from datetime import date, datetime

import pytest
from django.test import Client
from django.urls import reverse

from apps.events.models import Event
from apps.events.services import event_create
from apps.events.tests.test_places import _admin_data
from apps.places.models import Place
from apps.places.tests.factories import make_place
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def event(copenhagen: Place) -> Event:
    return event_create(
        owner=UserFactory.create(),
        title="Night",
        description="Music.",
        start_local=datetime(2090, 1, 10, 18),
        end_local=datetime(2090, 1, 10, 21),
        location={"type": "physical", "postcode": "1", "place_id": copenhagen.pk},
    )


def _save(client: Client, event: Event, **changes: object) -> int:
    url = reverse("admin:events_event_change", args=[event.pk])
    status = client.post(url, _admin_data(event, **changes)).status_code
    event.refresh_from_db()
    return status


def test_the_pages_say_that_times_are_in_utc(admin_client: Client, event: Event):
    page = admin_client.get(reverse("admin:events_event_change", args=[event.pk]))
    listed = admin_client.get(reverse("admin:events_event_changelist"))

    for text in ("Start (UTC)", "End (UTC)", "Jan. 10, 2090"):
        assert text in page.content.decode()
    assert "start (utc)" in listed.content.decode().lower()


def test_an_event_at_a_place_takes_the_time_zone_of_its_town(
    admin_client: Client, event: Event
):
    singapore = make_place("Singapore", "SG", timezone="Asia/Singapore")

    assert _save(admin_client, event, timezone="Africa/Lagos") == 302
    assert event.timezone == "Europe/Copenhagen"

    assert _save(admin_client, event, place=singapore.pk) == 302
    assert (event.timezone, event.starts_on) == ("Asia/Singapore", date(2090, 1, 11))


def test_staff_choose_the_time_zone_of_an_online_event(
    admin_client: Client, event: Event
):
    names = ("country", "state", "city", "postcode")
    online = {
        **{f"location_{name}": "" for name in names},
        "location_type": "web",
        "location_web_url": "https://example.com",
    }

    assert _save(admin_client, event, **online, timezone="Africa/Lagos") == 302
    assert event.timezone == "Africa/Lagos"
    assert _save(admin_client, event, **online, timezone="") == 302
    assert event.timezone == "UTC"
    assert _save(admin_client, event, **online, timezone="Mars/Base") == 200
