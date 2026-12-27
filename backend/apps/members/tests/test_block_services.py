"""Blocking and unblocking (FR-46 to FR-48)."""

from __future__ import annotations

import pytest
from rest_framework.exceptions import APIException

from apps.common.exceptions import Conflict
from apps.members.block_services import member_block, member_unblock
from apps.members.models import Block, Follow
from apps.members.selectors import members_visible_to
from apps.members.tests.factories import (
    BlockFactory,
    FollowFactory,
    MemberFactory,
    request_follow,
)
from apps.notifications.models import Notification
from apps.quizzes.game_services import game_create, game_join
from apps.quizzes.models import QuizGameInvite
from apps.quizzes.tests.factories import QuizGameFactory, make_published_quiz
from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db


def test_blocking_ends_everything_between_the_two() -> None:
    user, member, third = (MemberFactory.create() for _ in range(3))
    FollowFactory.create(follower=user, followed=member)
    request_follow(follower=member, followed=user)
    kept = FollowFactory.create(follower=third, followed=user)
    for host, guest in ((user, member), (member, user)):
        QuizGameInvite.objects.create(
            game=QuizGameFactory.create(host=host), user=guest
        )
    kept_invites = [
        QuizGameInvite.objects.create(
            game=QuizGameFactory.create(host=third), user=member
        ),
        QuizGameInvite.objects.create(
            game=QuizGameFactory.create(host=user, status="finished"), user=member
        ),
    ]

    for _ in range(2):
        member_block(user=user, username=member.username.upper())

    assert Block.objects.get().blocker == user
    assert list(Follow.objects.all()) == [kept]
    assert list(QuizGameInvite.objects.all()) == kept_invites
    assert not Notification.objects.exists()


def test_someone_who_blocked_the_user_looks_unknown() -> None:
    user, member = MemberFactory.create(), MemberFactory.create()
    BlockFactory.create(blocker=member, blocked=user)

    for username in (member.username, "nobody"):
        with pytest.raises(CustomUser.DoesNotExist):
            member_block(user=user, username=username)


def test_nobody_blocks_themselves_and_staff_block_nobody() -> None:
    user = MemberFactory.create()

    with pytest.raises(APIException) as error:
        member_block(user=user, username=user.username)
    assert error.value.get_codes() == ["cannot_block_self"]
    with pytest.raises(Conflict):
        member_block(user=StaffUserFactory.create(), username=user.username)


def test_unblocking_brings_no_follow_back() -> None:
    user, member = MemberFactory.create(), MemberFactory.create()
    FollowFactory.create(follower=user, followed=member)
    member_block(user=user, username=member.username)

    for username in (member.username.upper(), member.username, "nobody"):
        member_unblock(user=user, username=username)

    assert not Block.objects.exists() and not Follow.objects.exists()
    assert member in members_visible_to(user)


def test_unblocking_does_not_touch_the_others_block() -> None:
    block = BlockFactory.create()

    member_unblock(user=block.blocked, username=block.blocker.username)

    assert Block.objects.exists()


def test_both_can_still_join_the_same_game() -> None:
    host, user, member = (MemberFactory.create() for _ in range(3))
    member_block(user=user, username=member.username)
    member_block(user=host, username=member.username)
    game = game_create(user=host, quiz=make_published_quiz())

    game_join(user=user, code=game.code)
    game_join(user=member, code=game.code)

    assert game.players.count() == 3
