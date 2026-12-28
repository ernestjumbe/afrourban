"""A notification is there only while it is true (FR-37)."""

from __future__ import annotations

from typing import Any

import pytest

from apps.events.tests.factories import EventBookmarkFactory, EventFactory
from apps.members.block_services import member_block
from apps.members.services import (
    follow_create,
    follow_delete,
    follower_remove,
    request_accept,
    request_decline,
)
from apps.members.tests.factories import MemberFactory, PrivateMemberFactory
from apps.notifications.models import Notification, NotificationKind
from apps.notifications.selectors import (
    notification_list_for,
    notification_unread_count,
)
from apps.quizzes.game_services import game_invite_create
from apps.quizzes.tests.factories import QuizGameFactory, QuizGamePlayerFactory
from apps.users.models import CustomUser

pytestmark = pytest.mark.django_db


def _kinds(user: CustomUser) -> list[str]:
    notifications = notification_list_for(user=user)
    assert notification_unread_count(user=user) == len(notifications)
    return [notification.kind for notification in notifications]


def _deactivate(user: CustomUser) -> None:
    CustomUser.objects.filter(pk=user.pk).update(is_active=False)


def test_a_new_follower() -> None:
    user, actor = MemberFactory.create(), MemberFactory.create()

    follow_create(user=actor, username=user.username)
    assert _kinds(user) == ["new_follower"]
    follow_delete(user=actor, username=user.username)
    assert _kinds(user) == []
    follow_create(user=actor, username=user.username)
    assert _kinds(user) == ["new_follower"]
    follower_remove(user=user, username=actor.username)
    assert _kinds(user) == []


@pytest.mark.parametrize("answer", [request_accept, request_decline])
def test_a_request_goes_when_it_is_answered(answer: Any) -> None:
    user, actor = PrivateMemberFactory.create(), MemberFactory.create()

    follow_create(user=actor, username=user.username)
    assert _kinds(user) == ["follow_request"]
    answer(user=user, username=actor.username)
    assert _kinds(user) == []


def test_a_withdrawn_request_goes() -> None:
    user, actor = PrivateMemberFactory.create(), MemberFactory.create()
    follow_create(user=actor, username=user.username)
    follow_delete(user=actor, username=user.username)

    assert _kinds(user) == []


def test_an_accepted_request_goes_when_the_follow_ends() -> None:
    member, user = PrivateMemberFactory.create(), MemberFactory.create()
    follow_create(user=user, username=member.username)
    request_accept(user=member, username=user.username)

    assert _kinds(user) == ["request_accepted"]
    follower_remove(user=member, username=user.username)
    assert _kinds(user) == []


@pytest.fixture
def invited() -> tuple[CustomUser, CustomUser]:
    """A guest with a new follower and an invite, both from the host."""

    host, guest = MemberFactory.create(), MemberFactory.create()
    follow_create(user=host, username=guest.username)
    follow_create(user=guest, username=host.username)
    game = QuizGameFactory(host=host)
    QuizGamePlayerFactory(game=game, user=host)
    game_invite_create(user=host, code=game.code, username=guest.username)
    assert _kinds(guest) == ["quiz_invite", "new_follower"]
    return host, guest


def test_an_invite_goes_with_its_row(invited: Any) -> None:
    _, guest = invited
    guest.quiz_game_invites.all().delete()

    assert _kinds(guest) == ["new_follower"]


@pytest.mark.parametrize("guest_blocks", [True, False])
def test_everything_goes_when_either_blocks(invited: Any, guest_blocks: bool) -> None:
    host, guest = invited
    blocker, blocked = (guest, host) if guest_blocks else (host, guest)
    member_block(user=blocker, username=blocked.username)

    assert _kinds(guest) == []
    assert _kinds(host) == []


def test_everything_goes_with_the_account_behind_it(invited: Any) -> None:
    host, guest = invited
    _deactivate(host)
    assert _kinds(guest) == []
    assert Notification.objects.filter(recipient=guest).count() == 2


def test_a_changed_event_shows_only_while_it_is_bookmarked() -> None:
    user = MemberFactory.create()
    event, other = EventFactory.create(), EventFactory.create()
    bookmark = EventBookmarkFactory.create(user=user, event=event)
    EventBookmarkFactory.create(event=other)
    for changed in (event, other):
        Notification.objects.create(
            recipient=user, kind=NotificationKind.EVENT_CHANGED, event=changed
        )

    assert [n.event for n in notification_list_for(user=user)] == [event]
    assert _kinds(user) == ["event_changed"]
    bookmark.delete()
    assert _kinds(user) == []


def test_a_removed_event_needs_no_bookmark() -> None:
    user = MemberFactory.create()
    Notification.objects.create(recipient=user, kind=NotificationKind.EVENT_REMOVED)

    assert _kinds(user) == ["event_removed"]
    assert _kinds(MemberFactory.create()) == []


def test_blocking_the_organizer_does_not_hide_event_news(invited: Any) -> None:
    host, guest = invited
    event = EventFactory.create(owner=host)
    EventBookmarkFactory.create(user=guest, event=event)
    Notification.objects.create(
        recipient=guest, kind=NotificationKind.EVENT_CHANGED, event=event
    )
    member_block(user=guest, username=host.username)

    assert _kinds(guest) == ["event_changed"]


def test_an_account_without_a_profile_page_has_only_event_news(invited: Any) -> None:
    _, guest = invited
    guest.is_staff = True
    guest.save()
    assert _kinds(guest) == []

    event = EventBookmarkFactory.create(user=guest).event
    for kind, about in (
        (NotificationKind.EVENT_CHANGED, event),
        (NotificationKind.EVENT_REMOVED, None),
    ):
        Notification.objects.create(recipient=guest, kind=kind, event=about)
    assert _kinds(guest) == ["event_removed", "event_changed"]
