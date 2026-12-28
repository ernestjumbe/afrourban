"""Local times of events: saving, searching and filling in (address search 4.4)."""

from __future__ import annotations

import io
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from django.core.management import call_command
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.events.models import Event
from apps.events.selectors import event_list
from apps.events.tests.factories import (
    EventBookmarkFactory,
    EventFactory,
    personal_event_payload,
)
from apps.notifications.models import Notification
from apps.places.models import Place
from apps.places.tests.factories import make_place
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/events/"
WEB = {"type": "web", "web_url": "https://example.com/live"}
EVENING = {"start_local": "2090-01-10T18:00", "end_local": "2090-01-10T21:00"}


@pytest.fixture
def lagos() -> Place:
    return make_place("Lagos", "NG", region="Lagos", timezone="Africa/Lagos")


@pytest.fixture
def leeds() -> Place:
    return make_place("Leeds", region="England")


def _at(place: Place) -> dict[str, Any]:
    return {"type": "physical", "place_id": place.pk, "postcode": "1"}


def _client(user: Any = None) -> APIClient:
    client = APIClient()
    client.force_authenticate(user or UserFactory.create())
    return client


def _post(client: APIClient | None = None, **fields: Any) -> Any:
    payload = personal_event_payload()
    del payload["start_at"], payload["end_at"]
    return (client or _client()).post(URL, {**payload, **fields}, format="json")


# Creating


def test_a_local_time_is_the_clock_in_the_town(lagos: Place) -> None:
    # A time zone that is sent for an event at a place does not count.
    response = _post(location=_at(lagos), timezone="Asia/Tokyo", **EVENING)

    assert response.status_code == 201
    data = response.json()
    assert (data["start_at"], data["end_at"], data["timezone"]) == (
        "2090-01-10T17:00:00Z",
        "2090-01-10T20:00:00Z",
        "Africa/Lagos",
    )
    event = Event.objects.get()
    assert event.starts_on == event.ends_on == date(2090, 1, 10)


@pytest.mark.parametrize(
    ("sent", "zone", "start"),
    [
        ({"timezone": "Africa/Lagos"}, "Africa/Lagos", "2090-01-10T17:00:00Z"),
        ({"timezone": None}, "UTC", "2090-01-10T18:00:00Z"),
        ({}, "UTC", "2090-01-10T18:00:00Z"),
    ],
)
def test_an_online_event_uses_the_time_zone_that_was_sent(
    sent: dict[str, Any], zone: str, start: str
) -> None:
    data = _post(location=WEB, **EVENING, **sent).json()

    assert (data["timezone"], data["start_at"]) == (zone, start)


def test_a_town_without_a_time_zone_counts_as_utc() -> None:
    data = _post(location=_at(make_place("Otley", timezone="")), **EVENING).json()

    assert (data["timezone"], data["start_at"]) == ("UTC", "2090-01-10T18:00:00Z")


def test_exact_moments_still_work(lagos: Place) -> None:
    data = _post(
        location=_at(lagos),
        start_at="2090-01-10T23:30:00Z",
        end_at="2090-01-11T01:00:00Z",
    ).json()

    assert (data["start_at"], data["timezone"]) == (
        "2090-01-10T23:30:00Z",
        "Africa/Lagos",
    )
    assert Event.objects.get().starts_on == date(2090, 1, 11)


@pytest.mark.parametrize(
    ("times", "field", "text"),
    [
        ({}, "start_at", "required"),
        ({"start_at": "2090-01-10T18:00:00Z"}, "end_at", "required"),
        ({"start_local": "2090-01-10T18:00"}, "end_local", "together"),
        ({"end_local": "2090-01-10T18:00"}, "start_local", "together"),
        ({**EVENING, "start_at": "2090-01-10T18:00:00Z"}, "start_local", "not both"),
        ({**EVENING, "start_local": "2090-01-10T18:00Z"}, "start_local", "offset"),
        ({**EVENING, "end_local": "2090-01-10T21:00+01:00"}, "end_local", "offset"),
        ({**EVENING, "end_local": "2090-01-10T18:00"}, "end_at", "later than"),
        ({**EVENING, "timezone": "Mars/Base"}, "timezone", "do not know"),
        # The clocks go forward at 01:00 on 26 March 2090.
        (
            {
                "timezone": "Europe/London",
                "start_local": "2090-03-26T01:30",
                "end_local": "2090-03-26T05:00",
            },
            "start_local",
            "does not exist",
        ),
    ],
)
def test_times_that_cannot_work_are_refused(
    times: dict[str, str], field: str, text: str
) -> None:
    response = _post(location=WEB, **times)

    assert response.status_code == 400
    assert field in str(response.json())
    assert text in str(response.json())
    assert not Event.objects.exists()


# Changing


@pytest.fixture
def event(leeds: Place) -> Event:
    """At 18:00 in Leeds, and bookmarked by one person."""

    owner = UserFactory.create()
    assert _post(_client(owner), location=_at(leeds), **EVENING).status_code == 201
    event = Event.objects.get()
    EventBookmarkFactory.create(event=event)
    return event


def _patch(event: Event, **fields: Any) -> Any:
    response = _client(event.owner).patch(f"{URL}{event.pk}/", fields, format="json")
    event.refresh_from_db()
    return response


def test_moving_to_another_time_zone_keeps_the_clock(event: Event, lagos: Place):
    response = _patch(event, location=_at(lagos), **EVENING)

    assert response.json()["start_at"] == "2090-01-10T17:00:00Z"
    [news] = Notification.objects.all()
    assert news.event_old is not None and news.event_new is not None
    assert (news.event_old["timezone"], news.event_new["timezone"]) == (
        "Europe/London",
        "Africa/Lagos",
    )
    fields = event.audit_entries.values_list("field_name", flat=True)
    assert sorted(fields) == ["end_at", "location", "start_at"]


def test_a_new_place_alone_keeps_the_moment(event: Event) -> None:
    singapore = make_place("Singapore", "SG", timezone="Asia/Singapore")

    response = _patch(event, location=_at(singapore))

    assert response.json()["start_at"] == "2090-01-10T18:00:00Z"
    assert (event.timezone, event.starts_on) == ("Asia/Singapore", date(2090, 1, 11))


def test_saving_the_same_times_is_not_a_change(event: Event, leeds: Place) -> None:
    before = event.updated_at

    assert _patch(event, location=_at(leeds), **EVENING).status_code == 200

    assert not Notification.objects.exists()
    assert not event.audit_entries.exists()
    assert event.updated_at == before


def test_an_online_event_keeps_or_changes_its_time_zone(event: Event) -> None:
    _patch(event, location=WEB)
    assert event.timezone == "Europe/London"
    Notification.objects.all().delete()

    _patch(event, timezone="Africa/Lagos")

    assert (event.timezone, event.start_at.hour) == ("Africa/Lagos", 18)
    assert not Notification.objects.exists()


def test_a_change_of_one_exact_time_still_works(event: Event) -> None:
    _patch(event, end_at="2090-01-11T02:00:00Z")

    assert (event.start_at.hour, event.ends_on) == (18, date(2090, 1, 11))


def test_a_skipped_time_changes_nothing(event: Event) -> None:
    response = _patch(
        event, start_local="2090-03-26T01:30", end_local="2090-03-26T05:00"
    )

    assert response.status_code == 400
    assert event.start_at == datetime(2090, 1, 10, 18, tzinfo=UTC)


# The model


def test_saving_other_fields_does_not_touch_the_local_days() -> None:
    event = EventFactory.create()
    Event.objects.filter(pk=event.pk).update(starts_on=None, ends_on=None)
    event.refresh_from_db()

    event.title = "Other"
    event.save(update_fields=["title"])
    event.refresh_from_db()
    assert event.starts_on is None

    event.end_at += timedelta(hours=1)
    event.save(update_fields=["end_at"])
    event.refresh_from_db()
    assert event.starts_on is not None and event.ends_on is not None


def test_the_previous_release_can_still_save_events_and_places() -> None:
    """Its INSERT does not name the new columns."""

    EventFactory.create()
    for table, new in (
        ("events_event", {"timezone", "starts_on", "ends_on"}),
        ("places_place", {"timezone", "latitude", "longitude"}),
    ):
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT * FROM {table} LIMIT 1")
            names = {column[0] for column in cursor.description} - new - {"id"}
            columns = ", ".join(sorted(names))
            cursor.execute(
                f"INSERT INTO {table} ({columns}) SELECT {columns} FROM {table} LIMIT 1"
            )

    event = Event.objects.latest("pk")
    assert (event.timezone, event.starts_on, event.ends_on) == ("UTC", None, None)
    assert Place.objects.latest("pk").timezone == ""


# Searching

SATURDAY = date(2090, 6, 10)


def _titles(day: date) -> list[str]:
    return [event.title for event in event_list(date_from=day, date_to=day)]


def _event(title: str, zone: str, start: datetime, end: datetime) -> Event:
    return EventFactory.create(
        title=title,
        timezone=zone,
        start_at=start.replace(tzinfo=UTC),
        end_at=end.replace(tzinfo=UTC),
    )


def test_a_day_is_the_day_where_the_event_is() -> None:
    # 00:30 to 03:00 on Saturday there, but Friday evening in UTC.
    lagos = _event(
        "Lagos", "Africa/Lagos", datetime(2090, 6, 9, 23, 30), datetime(2090, 6, 10, 2)
    )
    # 20:00 to midnight on Saturday there, but Sunday in UTC.
    _event(
        "Los Angeles",
        "America/Los_Angeles",
        datetime(2090, 6, 11, 3),
        datetime(2090, 6, 11, 7),
    )

    assert _titles(SATURDAY) == ["Lagos", "Los Angeles"]
    assert _titles(SATURDAY - timedelta(days=1)) == []
    assert _titles(SATURDAY + timedelta(days=1)) == []

    # Saved by the previous release: the day in UTC.
    Event.objects.filter(pk=lagos.pk).update(starts_on=None, ends_on=None)
    assert _titles(SATURDAY - timedelta(days=1)) == ["Lagos"]
    assert _titles(SATURDAY) == ["Lagos", "Los Angeles"]


def test_whether_an_event_has_ended_goes_by_the_moment() -> None:
    now = timezone.now()
    _event(
        "Over",
        "Pacific/Pago_Pago",
        (now - timedelta(hours=2)).replace(tzinfo=None),
        (now - timedelta(minutes=1)).replace(tzinfo=None),
    )

    assert not event_list().exists()
    assert event_list(past=True).exists()


# Filling in


def _set_local_days() -> str:
    out = io.StringIO()
    call_command("events_set_local_days", stdout=out)
    return out.getvalue()


def test_older_events_get_the_time_zone_of_their_town(lagos: Place) -> None:
    start, end = datetime(2090, 6, 9, 23, 30), datetime(2090, 6, 10, 2)
    old = _event("Old", "UTC", start, end)
    online = _event("Online", "Asia/Tokyo", start, end)
    unlinked = _event("Unlinked", "UTC", start, end)
    Event.objects.filter(pk=old.pk).update(place=lagos)
    Event.objects.filter(pk=online.pk).update(location_type="web")
    Event.objects.update(starts_on=None, ends_on=None)
    EventBookmarkFactory.create(event=old)
    before = {event.pk: event for event in Event.objects.all()}

    assert " 3 events" in _set_local_days()
    assert " 0 events" in _set_local_days()

    after = {event.pk: event for event in Event.objects.all()}
    assert {pk: (event.timezone, event.starts_on) for pk, event in after.items()} == {
        old.pk: ("Africa/Lagos", date(2090, 6, 10)),
        online.pk: ("Asia/Tokyo", date(2090, 6, 10)),
        unlinked.pk: ("UTC", date(2090, 6, 9)),
    }
    for pk, event in after.items():
        assert event.start_at == before[pk].start_at
        assert event.updated_at == before[pk].updated_at
        assert not event.audit_entries.exists()
    assert not Notification.objects.exists()


def test_days_that_are_out_of_date_are_corrected() -> None:
    event = EventFactory.create()
    days = (event.starts_on, event.ends_on)
    Event.objects.update(starts_on=date(2000, 1, 1), ends_on=date(2000, 1, 1))

    assert " 1 events" in _set_local_days()

    event.refresh_from_db()
    assert (event.starts_on, event.ends_on) == days
