"""Creating, reading and deleting notifications (FR-38, FR-39, FR-41)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.members.tests.factories import MemberFactory
from apps.notifications.models import Notification, NotificationKind
from apps.notifications.services import notification_create, notifications_mark_read
from apps.notifications.tasks import delete_old_notifications
from apps.quizzes.tests.factories import make_game_lobby
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

FOLLOWER = NotificationKind.NEW_FOLLOWER


def _age(notification: Notification, **ago: int) -> None:
    Notification.objects.filter(pk=notification.pk).update(
        created_at=timezone.now() - timedelta(**ago)
    )


def test_the_same_news_is_told_once_in_24_hours() -> None:
    recipient, actor = MemberFactory.create(), MemberFactory.create()
    notification_create(recipient=recipient, actor=actor, kind=FOLLOWER)
    notification_create(recipient=recipient, actor=actor, kind=FOLLOWER)
    assert Notification.objects.count() == 1

    _age(Notification.objects.get(), hours=25)
    notification_create(recipient=recipient, actor=actor, kind=FOLLOWER)
    assert Notification.objects.count() == 2


def test_other_people_kinds_and_games_count_by_themselves() -> None:
    recipient, actor = MemberFactory.create(), MemberFactory.create()
    invite = NotificationKind.QUIZ_INVITE
    notification_create(recipient=recipient, actor=actor, kind=FOLLOWER)
    notification_create(recipient=actor, actor=recipient, kind=FOLLOWER)
    notification_create(
        recipient=recipient, actor=actor, kind=NotificationKind.FOLLOW_REQUEST
    )
    for _ in range(2):
        game = make_game_lobby(player_count=1)
        notification_create(recipient=recipient, actor=actor, kind=invite, game=game)
        notification_create(recipient=recipient, actor=actor, kind=invite, game=game)

    assert Notification.objects.count() == 5


def test_people_without_a_profile_page_are_not_told() -> None:
    actor = MemberFactory.create()
    for recipient in (UserFactory.create(), StaffUserFactory.create()):
        notification_create(recipient=recipient, actor=actor, kind=FOLLOWER)

    assert not Notification.objects.exists()


def test_reading_leaves_later_and_other_peoples_notifications() -> None:
    user, other = MemberFactory.create(), MemberFactory.create()
    mine = [
        Notification.objects.create(
            recipient=user, actor=MemberFactory.create(), kind=FOLLOWER
        )
        for _ in range(3)
    ]
    Notification.objects.create(recipient=other, actor=user, kind=FOLLOWER)
    first_read = timezone.now() - timedelta(days=1)
    Notification.objects.filter(pk=mine[0].pk).update(read_at=first_read)

    notifications_mark_read(user=user, up_to_id=mine[1].pk)

    for notification in mine:
        notification.refresh_from_db()
    assert mine[0].read_at == first_read
    assert mine[1].read_at is not None
    assert mine[2].read_at is None
    assert not other.notifications.filter(read_at__isnull=False).exists()


def test_notifications_go_after_90_days() -> None:
    user = MemberFactory.create()
    old, kept = (
        Notification.objects.create(
            recipient=user, actor=MemberFactory.create(), kind=FOLLOWER
        )
        for _ in range(2)
    )
    _age(old, days=91)
    _age(kept, days=89)

    assert delete_old_notifications() == 1
    assert list(Notification.objects.all()) == [kept]
