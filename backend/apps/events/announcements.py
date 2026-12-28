"""Telling people who bookmarked an event that it changed or was removed.

Bookmarks are private. Do not log who is told or how many.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import TYPE_CHECKING, Any

from django.db import transaction
from django.utils import timezone

from apps.events.locations import serialize_event_location
from apps.events.models import Event
from apps.notifications.services import (
    event_change_notify,
    event_facts_equal,
    event_removal_notify,
)

if TYPE_CHECKING:
    from django.contrib.auth.models import AnonymousUser

    from apps.users.models import CustomUser


def event_snapshot(*, event: Event) -> dict[str, Any]:
    """Copy the tracked fields of an event as it is now."""

    return {
        "title": event.title,
        "start_at": event.start_at.isoformat(),
        "end_at": event.end_at.isoformat(),
        # How to show the times. A new one alone is not a change.
        "timezone": event.timezone,
        "location": json.loads(serialize_event_location(event=event)),
    }


def event_change_announce(
    *, event_id: int, old: dict[str, Any], actor: CustomUser | AnonymousUser
) -> None:
    """Tell everyone who bookmarked the event, except the actor, what changed.

    Call it in the transaction of the change, with a snapshot that was taken from the
    locked event before saving. Says nothing when no tracked field differs, or when
    the event was over before and after the change.
    """

    event = Event.objects.get(pk=event_id)
    new = event_snapshot(event=event)
    now = timezone.now()
    was_over = datetime.fromisoformat(old["end_at"]) <= now
    if event_facts_equal(old, new) or (was_over and event.end_at <= now):
        return
    holders = event.bookmarks.exclude(user_id=actor.pk)
    event_change_notify(
        recipient_ids=list(holders.values_list("user_id", flat=True)),
        event=event,
        old=old,
        new=new,
    )


def event_removal_announce(*, event: Event) -> None:
    """Tell everyone who bookmarked an upcoming event that it is removed.

    Call it before the deletion, while the bookmarks exist. People are told after the
    commit, because the same deletion can remove some of them: a notification for a
    user who is being deleted breaks the foreign key and stops the whole deletion.
    """

    if event.end_at <= timezone.now():
        return
    owner_id = event.organization.owner_id if event.organization else event.owner_id
    holders = event.bookmarks.exclude(user_id=owner_id)
    recipient_ids = list(holders.values_list("user_id", flat=True))
    if not recipient_ids:
        return
    old = event_snapshot(event=event)
    # The place is not needed any more, so it is not kept.
    del old["location"]

    def notify() -> None:
        event_removal_notify(recipient_ids=recipient_ids, old=old)

    # `robust`: if it fails, the error is logged and the event stays deleted.
    transaction.on_commit(notify, robust=True)
