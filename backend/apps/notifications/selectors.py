"""Which notifications are still true (FR-37). The list and the count both ask here."""

from __future__ import annotations

from django.conf import settings
from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.members.models import Follow, FollowStatus
from apps.members.selectors import is_member, members_visible_to
from apps.notifications.models import EVENT_KINDS, Notification, NotificationKind
from apps.users.models import CustomUser


def notification_list_for(*, user: CustomUser) -> QuerySet[Notification]:
    """Return the user's notifications whose cause still exists, the newest first.

    News about people disappears when the follow, request, invite or account behind it
    is gone, or when either person blocks the other. Users without a profile page get
    none. News about a changed event shows while the user's bookmark exists, and news
    about a removed one always. While events are switched off there is no news about them.
    """

    notifications = (
        Notification.objects.filter(recipient=user)
        .select_related("actor__profile", "game__quiz", "event")
        .order_by("-created_at", "-pk")
    )
    if not settings.EVENTS_AND_BRAND_SPACES_ENABLED:
        notifications = notifications.exclude(kind__in=EVENT_KINDS)
    # Through the reverse relations, because this app must not import `events` or
    # `quizzes`.
    bookmarks = user.event_bookmarks.filter(event=OuterRef("event"))
    invites = user.quiz_game_invites.filter(game=OuterRef("game"))
    kind = NotificationKind
    about_events = Q(kind=kind.EVENT_REMOVED) | (
        Q(kind=kind.EVENT_CHANGED) & Q(Exists(bookmarks))
    )
    if not is_member(user):
        return notifications.filter(about_events)

    from_actor = Follow.objects.filter(follower=OuterRef("actor"), followed=user)
    to_actor = Follow.objects.filter(follower=user, followed=OuterRef("actor"))
    accepted, requested = FollowStatus.ACCEPTED, FollowStatus.REQUESTED
    about_people = (
        Q(kind=kind.NEW_FOLLOWER) & Q(Exists(from_actor.filter(status=accepted)))
        | Q(kind=kind.FOLLOW_REQUEST) & Q(Exists(from_actor.filter(status=requested)))
        | Q(kind=kind.REQUEST_ACCEPTED) & Q(Exists(to_actor.filter(status=accepted)))
        | Q(kind=kind.QUIZ_INVITE) & Q(Exists(invites))
    )
    visible = Q(actor__in=members_visible_to(user).values("pk"))
    return notifications.filter(about_events | (about_people & visible))


def notification_unread_count(*, user: CustomUser) -> int:
    """Return how many of the listed notifications are unread."""

    return notification_list_for(user=user).filter(read_at__isnull=True).count()
