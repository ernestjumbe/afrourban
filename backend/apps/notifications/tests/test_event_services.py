"""Telling people about changed and removed events (FR-7 to FR-11)."""

from __future__ import annotations

from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.events.models import Event
from apps.events.tests.factories import EventFactory
from apps.notifications.models import Notification, NotificationKind
from apps.notifications.services import (
    event_change_notify,
    event_removal_notify,
    notifications_mark_read,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _facts(title: str) -> dict[str, Any]:
    return {
        "title": title,
        "start_at": "2090-01-09T19:00:00+00:00",
        "end_at": "2090-01-09T23:00:00+00:00",
        "location": {"type": "physical", "city": "Lagos", "country": "Nigeria"},
    }


A, B, C = _facts("A"), _facts("B"), _facts("C")


def _change(
    event: Event, old: dict[str, Any], new: dict[str, Any], *users: CustomUser
) -> None:
    event_change_notify(
        recipient_ids=[user.pk for user in users], event=event, old=old, new=new
    )


def _news(user: CustomUser) -> list[tuple[Any, Any]]:
    return list(user.notifications.order_by("pk").values_list("event_old", "event_new"))


def test_a_change_makes_one_unread_row_without_an_actor() -> None:
    event, user = EventFactory.create(), UserFactory.create()

    _change(event, A, B, user)

    row = Notification.objects.get()
    assert (row.recipient, row.event, row.kind) == (user, event, "event_changed")
    assert (row.actor, row.read_at) == (None, None)
    assert _news(user) == [(A, B)]


def test_two_changes_give_the_first_old_and_the_last_new_facts() -> None:
    event, user = EventFactory.create(), UserFactory.create()

    _change(event, A, B, user)
    _change(event, B, C, user)

    assert _news(user) == [(A, C)]


def test_a_change_that_is_undone_leaves_nothing() -> None:
    event = EventFactory.create()
    user, late = UserFactory.create(), UserFactory.create()

    _change(event, A, B, user)
    # The second person bookmarked after the first change, so B is what they knew.
    _change(event, B, A, user, late)

    assert _news(user) == []
    assert _news(late) == [(B, A)]


def test_the_time_zone_alone_is_not_a_change() -> None:
    event, user = EventFactory.create(), UserFactory.create()
    here, there = {**A, "timezone": "Europe/London"}, {**A, "timezone": "Africa/Lagos"}

    # From before events had a time zone, and between two zones.
    _change(event, A, here, user)
    _change(event, here, there, user)
    assert _news(user) == []

    _change(event, here, {**B, "timezone": "Africa/Lagos"}, user)
    assert _news(user) == [(here, {**B, "timezone": "Africa/Lagos"})]
    # Undone, but in another zone.
    _change(event, {**B, "timezone": "Africa/Lagos"}, there, user)
    assert _news(user) == []


def test_a_row_that_was_read_stays_and_a_second_one_is_made() -> None:
    event, user = EventFactory.create(), UserFactory.create()
    _change(event, A, B, user)
    first = Notification.objects.get()
    notifications_mark_read(user=user, up_to_id=first.pk)

    _change(event, B, A, user)

    assert _news(user) == [(A, B), (B, A)]
    first.refresh_from_db()
    assert first.read_at is not None


def test_a_change_after_the_page_was_loaded_stays_unread() -> None:
    """FR-10. The page marks the newest ID it shows, which is the old row's."""

    event, user = EventFactory.create(), UserFactory.create()
    _change(event, A, B, user)
    shown = Notification.objects.get().pk

    _change(event, B, C, user)
    notifications_mark_read(user=user, up_to_id=shown)

    row = Notification.objects.get()
    assert row.pk > shown
    assert row.read_at is None
    assert _news(user) == [(A, C)]


def test_other_events_and_people_are_untouched() -> None:
    event, other_event = EventFactory.create(), EventFactory.create()
    user, other = UserFactory.create(), UserFactory.create()
    _change(other_event, A, B, user, other)
    before = set(Notification.objects.values_list("pk", flat=True))

    _change(event, A, C, user)

    assert _news(other) == [(A, B)]
    assert _news(user) == [(A, B), (A, C)]
    assert before < set(Notification.objects.values_list("pk", flat=True))


def test_somebody_who_removed_the_bookmark_loses_the_unread_row() -> None:
    event = EventFactory.create()
    user, gone = UserFactory.create(), UserFactory.create()
    _change(event, A, B, user, gone)

    _change(event, B, C, user)

    assert _news(user) == [(A, C)]
    assert _news(gone) == []


def test_a_removal_is_told_to_those_who_still_exist() -> None:
    user, gone = UserFactory.create(), UserFactory.create()
    gone_id = gone.pk
    gone.delete()

    event_removal_notify(recipient_ids=[user.pk, gone_id], old=A)

    row = Notification.objects.get()
    assert (row.recipient, row.kind) == (user, NotificationKind.EVENT_REMOVED)
    assert (row.actor, row.event, row.event_old, row.event_new) == (None, None, A, None)


def test_the_number_of_people_does_not_change_the_number_of_queries() -> None:
    event = EventFactory.create()
    counts: list[tuple[int, ...]] = []
    for number in (1, 20):
        users = UserFactory.create_batch(number)
        Notification.objects.all().delete()
        seen = []
        with CaptureQueriesContext(connection) as queries:
            _change(event, A, B, *users)
        seen.append(len(queries))
        with CaptureQueriesContext(connection) as queries:
            _change(event, B, C, *users)
        seen.append(len(queries))
        with CaptureQueriesContext(connection) as queries:
            event_removal_notify(recipient_ids=[user.pk for user in users], old=A)
        seen.append(len(queries))
        counts.append(tuple(seen))

    assert counts[0] == counts[1]
