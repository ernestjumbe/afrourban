"""Creating, reading and deleting notifications (design 7.4)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone

from apps.members.selectors import member_queryset
from apps.notifications.models import Notification

if TYPE_CHECKING:
    from apps.quizzes.models import QuizGame
    from apps.users.models import CustomUser

REPEAT_AFTER = timedelta(hours=24)
KEPT_FOR = timedelta(days=90)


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


def notifications_mark_read(*, user: CustomUser, up_to_id: int) -> None:
    """Mark this notification and older ones as read. Later ones stay unread."""

    user.notifications.filter(pk__lte=up_to_id, read_at__isnull=True).update(
        read_at=timezone.now()
    )


def notifications_delete_old(*, now: datetime) -> int:
    """Delete notifications older than 90 days (FR-41). Returns how many."""

    deleted, _ = Notification.objects.filter(created_at__lt=now - KEPT_FOR).delete()
    return deleted
