"""Changes to a bookmarked event at the same moment (event change design 7.3).

SQLite ignores row locks, so these only run on PostgreSQL. See `docs/testing.md`.
"""

from __future__ import annotations

from datetime import timedelta
from functools import partial

import pytest
from django.db import connection
from django.utils import timezone

from apps.events.announcements import event_snapshot
from apps.events.models import Event
from apps.events.services import event_update
from apps.events.tests.factories import EventBookmarkFactory, EventFactory
from apps.notifications.models import Notification
from apps.notifications.services import notifications_mark_read
from apps.quizzes.tests.test_game_concurrency import run_together
from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="Needs PostgreSQL row locks."
    ),
]

# A race shows only sometimes, so each one is run several times.
ROUNDS = range(8)
HOUR = timedelta(hours=1)


def _bookmarked() -> tuple[Event, CustomUser]:
    event = EventFactory.create(start_at=timezone.now() + timedelta(days=7))
    return event, EventBookmarkFactory.create(event=event).user


@pytest.mark.parametrize("_round", ROUNDS)
def test_edits_at_once_leave_one_row_with_the_saved_facts(_round: int) -> None:
    event, user = _bookmarked()
    before = event_snapshot(event=Event.objects.get())
    # Each editor loaded the event before the others saved.
    first, second, third = (Event.objects.get() for _ in range(3))
    edit = partial(event_update, actor=event.owner)

    run_together(
        [
            partial(edit, event=first, title="Afrobeats Night"),
            partial(edit, event=second, end_at=second.end_at + HOUR),
            partial(edit, event=third, title="Highlife Night"),
        ]
    )

    row = Notification.objects.get()
    assert (row.recipient, row.read_at) == (user, None)
    assert row.event_old == before
    assert row.event_new == event_snapshot(event=Event.objects.get())


@pytest.mark.parametrize("_round", ROUNDS)
def test_marking_as_read_during_an_edit_never_hides_the_edit(_round: int) -> None:
    event, user = _bookmarked()
    event_update(event=event, actor=event.owner, title="Afrobeats Night")
    shown = Notification.objects.get().pk

    run_together(
        [
            partial(
                event_update, event=event, actor=event.owner, title="Highlife Night"
            ),
            partial(notifications_mark_read, user=user, up_to_id=shown),
        ]
    )

    row = Notification.objects.get(read_at=None)
    assert row.event_new["title"] == "Highlife Night"
    read = Notification.objects.exclude(read_at=None)
    assert {r.event_new["title"] for r in read} <= {"Afrobeats Night"}


@pytest.mark.parametrize("_round", ROUNDS)
def test_nobody_is_told_about_their_own_edit_made_at_the_same_time(_round: int) -> None:
    """The old facts of the second edit must include what the first one saved."""

    event, _ = _bookmarked()
    owner, staff = event.owner, StaffUserFactory.create()
    assert owner is not None
    EventBookmarkFactory.create(event=event, user=owner)
    first, second = Event.objects.get(), Event.objects.get()

    run_together(
        [
            partial(event_update, event=first, actor=owner, title="Afrobeats Night"),
            partial(
                event_update, event=second, actor=staff, end_at=second.end_at + HOUR
            ),
        ]
    )

    # No row when the owner was second: then the owner saw the new time already.
    for row in Notification.objects.filter(recipient=owner):
        assert row.event_old["title"] == row.event_new["title"] == "Afrobeats Night"
        assert row.event_old["end_at"] != row.event_new["end_at"]
