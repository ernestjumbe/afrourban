"""Telling bookmark holders that an event changed (event change FR-1 to FR-6)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest import mock

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.events.announcements import event_snapshot
from apps.events.models import Event
from apps.events.seeds import SEED_EVENTS, seed_events
from apps.events.services import event_cover_set, event_update
from apps.events.tests.factories import (
    EventBookmarkFactory,
    EventFactory,
)
from apps.events.tests.test_places import _admin_data
from apps.images.tests.factories import ready_upload
from apps.notifications.models import Notification
from apps.places.tests.factories import make_place
from apps.users.models import CustomUser

pytestmark = pytest.mark.django_db

HOUR = timedelta(hours=1)
LAGOS = {
    "type": "physical",
    "city": "Lagos",
    "country": "Nigeria",
    "state": "Lagos",
    "postcode": "100001",
    "venue": "The Shrine",
}


@pytest.fixture
def event() -> Event:
    """An upcoming event that one person bookmarked."""

    make_place("Lagos", "NG", region="Lagos", timezone="Africa/Lagos")
    # As in the database, so that comparing it with a stored snapshot is fair.
    start = (timezone.now() + timedelta(days=7)).replace(microsecond=0)
    event = EventFactory.create(title="Afrobeat Night", start_at=start)
    EventBookmarkFactory.create(event=event)
    return event


def _update(event: Event, **changes: Any) -> None:
    event_update(event=event, actor=event.owner, **changes)


def _move(event: Event, by: timedelta) -> None:
    _update(event, start_at=event.start_at + by, end_at=event.end_at + by)


@pytest.mark.parametrize("fact", ["title", "start_at", "end_at", "location"])
def test_each_tracked_field_is_told(event: Event, fact: str) -> None:
    before = event_snapshot(event=event)
    value = {
        "title": "Afrobeats Night",
        "start_at": event.start_at - HOUR,
        "end_at": event.end_at + HOUR,
        "location": LAGOS,
    }[fact]

    _update(event, **{fact: value})

    row = Notification.objects.get()
    assert row.recipient == event.bookmarks.get().user
    assert row.event == event
    assert row.event_old == before
    assert row.event_new == event_snapshot(event=Event.objects.get(pk=event.pk))
    changed = {key for key in before if before[key] != row.event_new[key]}
    assert changed - {"timezone"} == {fact}


def test_other_fields_and_equal_values_are_not_told(
    event: Event, image_folders: Any
) -> None:
    _update(
        event,
        description="New words.",
        category="music",
        tickets_url="https://example.com/t",
    )
    event_cover_set(
        event=event,
        actor=event.owner,
        upload_id=ready_upload(owner=event.owner, kind="event_cover").pk,
    )
    _update(event, title=f" {event.title} ", start_at=event.start_at)

    assert not Notification.objects.exists()


def test_the_editor_is_not_told(event: Event) -> None:
    EventBookmarkFactory.create(event=event, user=event.owner)

    _update(event, title="Afrobeats Night")

    assert Notification.objects.get().recipient != event.owner


def test_events_that_are_over(event: Event) -> None:
    ago = timedelta(days=30)
    Event.objects.filter(pk=event.pk).update(
        start_at=event.start_at - ago, end_at=event.end_at - ago
    )
    event.refresh_from_db()

    _update(event, title="Afrobeats Night")
    _move(event, -HOUR)
    assert not Notification.objects.exists()

    _move(event, ago)
    assert Notification.objects.count() == 1


def test_an_event_moved_to_the_past_is_told(event: Event) -> None:
    _move(event, -timedelta(days=30))

    assert Notification.objects.count() == 1


def test_an_edit_is_undone_when_telling_fails(event: Event) -> None:
    with (
        mock.patch(
            "apps.events.announcements.event_change_notify", side_effect=RuntimeError
        ),
        pytest.raises(RuntimeError),
    ):
        _update(event, title="Afrobeats Night")

    assert Event.objects.get().title == "Afrobeat Night"
    assert not event.audit_entries.exists()


def test_the_old_facts_come_from_the_database(event: Event) -> None:
    """Somebody else can have changed the event since it was loaded."""

    stale = Event.objects.get(pk=event.pk)
    _update(event, title="Afrobeats Night")
    Notification.objects.all().delete()

    _update(stale, end_at=stale.end_at + HOUR)

    row = Notification.objects.get()
    assert row.event_old["title"] == row.event_new["title"] == "Afrobeats Night"


def test_commands_that_tidy_data_tell_nobody(event: Event) -> None:
    Event.objects.filter(pk=event.pk).update(location_city="Kobenhavn")
    call_command("places_link")
    event.refresh_from_db()
    assert event.location_city == "Copenhagen"

    # An event that was seeded before venues existed gets one now.
    spec = next(s for s in SEED_EVENTS if s.location.get("venue"))
    Event.objects.filter(pk=event.pk).update(
        title=spec.title, location_city=spec.location["city"]
    )
    with mock.patch("apps.events.seeds.SEED_EVENTS", [spec]):
        seed_events(users={}, organizations={})
    event.refresh_from_db()
    assert event.location_venue == spec.location["venue"]

    assert not Notification.objects.exists()


def _patch(event: Event, user: CustomUser, **changes: Any) -> Any:
    client = APIClient()
    client.force_authenticate(user=user)
    return client.patch(f"/api/v1/events/{event.pk}/", changes, format="json")


def test_the_api_tells_and_its_answer_says_nothing_about_it(event: Event) -> None:
    alone = EventFactory.create(start_at=event.start_at, owner=event.owner)

    response = _patch(event, event.owner, title="Afrobeats Night")
    other = _patch(alone, event.owner, title="Afrobeats Night")

    assert response.status_code == 200
    assert Notification.objects.count() == 1
    assert response.json()["is_bookmarked"] is False
    # Nothing shows that one of the two events is bookmarked.
    differs = {k for k, v in response.json().items() if other.json()[k] != v}
    assert differs <= {"id", "description", "created_at", "updated_at"}

    EventBookmarkFactory.create(event=event, user=event.owner)
    assert _patch(event, event.owner, title="Night").json()["is_bookmarked"] is True


# Django admin


def _save(client: Client, event: Event, **changes: Any) -> None:
    url = reverse("admin:events_event_change", args=[event.pk])
    assert client.post(url, _admin_data(event, **changes)).status_code == 302


def test_the_admin_form_tells(
    admin_client: Client, admin_user: CustomUser, event: Event, copenhagen: Any
) -> None:
    Event.objects.filter(pk=event.pk).update(place=copenhagen)
    event.refresh_from_db()
    EventBookmarkFactory.create(event=event, user=admin_user)

    _save(admin_client, event, description="New words.")
    assert not Notification.objects.exists()

    _save(admin_client, event, end_at_1="23:59:59", location_venue="Town hall")
    # Only the other person: the editor is not told.
    row = Notification.objects.get()
    assert row.recipient != admin_user
    assert row.event_new["location"]["venue"] == "Town hall"
    assert row.event_new["end_at"] != row.event_old["end_at"]


def test_adding_an_event_in_the_admin_tells_nobody(
    admin_client: Client, event: Event
) -> None:
    data = _admin_data(event, title="Second night")

    response = admin_client.post(reverse("admin:events_event_add"), data)

    assert response.status_code == 302
    assert Event.objects.filter(title="Second night").exists()
    assert not Notification.objects.exists()
