"""Which notifications are still true (FR-37). The list and the count both ask here."""

from __future__ import annotations

from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.members.models import Follow, FollowStatus
from apps.members.selectors import is_member, members_visible_to
from apps.notifications.models import Notification, NotificationKind
from apps.users.models import CustomUser


def notification_list_for(*, user: CustomUser) -> QuerySet[Notification]:
    """Return the user's notifications whose cause still exists, the newest first.

    A notification disappears when the follow, request, invite or account behind it is
    gone, or when either person blocks the other.
    """

    notifications = (
        Notification.objects.filter(recipient=user)
        .select_related("actor__profile", "game__quiz")
        .order_by("-created_at", "-pk")
    )
    if not is_member(user):
        return notifications.none()

    from_actor = Follow.objects.filter(follower=OuterRef("actor"), followed=user)
    to_actor = Follow.objects.filter(follower=user, followed=OuterRef("actor"))
    # Through the reverse relation, because this app must not import `quizzes`.
    invites = user.quiz_game_invites.filter(game=OuterRef("game"))
    accepted, requested = FollowStatus.ACCEPTED, FollowStatus.REQUESTED
    kind = NotificationKind
    return notifications.filter(
        Q(kind=kind.NEW_FOLLOWER) & Q(Exists(from_actor.filter(status=accepted)))
        | Q(kind=kind.FOLLOW_REQUEST) & Q(Exists(from_actor.filter(status=requested)))
        | Q(kind=kind.REQUEST_ACCEPTED) & Q(Exists(to_actor.filter(status=accepted)))
        | Q(kind=kind.QUIZ_INVITE) & Q(Exists(invites)),
        actor__in=members_visible_to(user).values("pk"),
    )


def notification_unread_count(*, user: CustomUser) -> int:
    """Return how many of the listed notifications are unread."""

    return notification_list_for(user=user).filter(read_at__isnull=True).count()
