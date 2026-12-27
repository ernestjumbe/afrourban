"""Services for event bookmarks.

Bookmarks are private. Do not log who bookmarked what.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from apps.events.models import Event, EventBookmark

if TYPE_CHECKING:
    from apps.users.models import CustomUser


def event_bookmark_add(*, user: CustomUser, event: Event) -> None:
    """Bookmark an event. Does nothing when the user already did."""

    EventBookmark.objects.get_or_create(user=user, event=event)


def event_bookmark_remove(*, user: CustomUser, event_id: int) -> None:
    """Remove the user's bookmark, if there is one."""

    # Asking for the event by its key also copes with a number too large to store.
    EventBookmark.objects.filter(
        user=user, event__in=Event.objects.filter(pk=event_id)
    ).delete()
