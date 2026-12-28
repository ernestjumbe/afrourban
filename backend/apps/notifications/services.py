"""Creating, reading and deleting notifications (design 7.4)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from django.db import transaction
from django.utils import timezone

from apps.members.selectors import member_queryset
from apps.notifications.models import Notification, NotificationKind
from apps.users.models import CustomUser

if TYPE_CHECKING:
    from apps.quizzes.models import QuizGame

REPEAT_AFTER = timedelta(hours=24)
KEPT_FOR = timedelta(days=90)
_BATCH_SIZE = 500


@transaction.atomic
def notification_create(
    *,
    recipient: CustomUser,
    actor: CustomUser,
    kind: str,
    game: QuizGame | None = None,
) -> None:
    """Tell the recipient what the actor did. Call it with the change that caused it.

    Does nothing when the recipient was told the same in the last 24 hours (FR-39),
    or has no profile page. Each game counts by itself. The caller holds the lock on
    both profiles, so two calls at once cannot both miss the earlier row.
    """

    if not member_queryset().filter(pk=recipient.pk).exists():
        return
    if Notification.objects.filter(
        recipient=recipient,
        actor=actor,
        kind=kind,
        game=game,
        created_at__gt=timezone.now() - REPEAT_AFTER,
    ).exists():
        return
    Notification.objects.create(recipient=recipient, actor=actor, kind=kind, game=game)


def event_facts_equal(old: dict[str, Any], new: dict[str, Any]) -> bool:
    """Whether two snapshots of an event say the same.

    The time zone only says how to show the times. It does not count, also because
    snapshots from before events had one would all look changed.
    """

    return {**old, "timezone": None} == {**new, "timezone": None}


@transaction.atomic
def event_change_notify(
    *,
    recipient_ids: Iterable[int],
    event: Any,
    old: dict[str, Any],
    new: dict[str, Any],
) -> None:
    """Tell people that an event changed, with one unread notification each.

    Unread news about the event is deleted and made again, never updated: reading
    marks every ID up to the newest one shown, so a changed row with its old ID would
    be marked as read before the person saw the change. The caller holds the lock on
    the event. Do not log who is told or how many: bookmarks are private.
    """

    unread = Notification.objects.filter(
        event=event, kind=NotificationKind.EVENT_CHANGED, read_at__isnull=True
    )
    rows = list(
        unread.select_for_update()
        .order_by("pk")
        .values_list("pk", "recipient_id", "event_old")
    )
    Notification.objects.filter(pk__in=[pk for pk, _, _ in rows]).delete()

    # What each person last knew.
    known = {recipient_id: facts for _, recipient_id, facts in rows}
    Notification.objects.bulk_create(
        [
            Notification(
                recipient_id=recipient_id,
                kind=NotificationKind.EVENT_CHANGED,
                event=event,
                event_old=known.get(recipient_id, old),
                event_new=new,
            )
            for recipient_id in recipient_ids
            if not event_facts_equal(known.get(recipient_id, old), new)
        ],
        batch_size=_BATCH_SIZE,
    )


@transaction.atomic
def event_removal_notify(*, recipient_ids: Iterable[int], old: dict[str, Any]) -> None:
    """Tell people that an event is not on the site any more.

    Leaves out users who are gone too: one deletion can remove an event and people
    who bookmarked it. Do not log who is told or how many.
    """

    # The lock keeps them there until the rows are saved.
    existing = (
        CustomUser.objects.select_for_update(no_key=True)
        .filter(pk__in=list(recipient_ids))
        .order_by("pk")
    )
    Notification.objects.bulk_create(
        [
            Notification(
                recipient_id=recipient_id,
                kind=NotificationKind.EVENT_REMOVED,
                event_old=old,
            )
            for recipient_id in existing.values_list("pk", flat=True)
        ],
        batch_size=_BATCH_SIZE,
    )


def notifications_mark_read(*, user: CustomUser, up_to_id: int) -> None:
    """Mark this notification and older ones as read. Later ones stay unread."""

    user.notifications.filter(pk__lte=up_to_id, read_at__isnull=True).update(
        read_at=timezone.now()
    )


def notifications_delete_old(*, now: datetime) -> int:
    """Delete notifications older than 90 days (FR-41). Returns how many."""

    deleted, _ = Notification.objects.filter(created_at__lt=now - KEPT_FOR).delete()
    return deleted
