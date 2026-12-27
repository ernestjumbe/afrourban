"""Changes between two people at the same moment (design 7.4).

SQLite ignores row locks, so these only run on PostgreSQL. See `docs/testing.md`.
"""

from __future__ import annotations

from functools import partial

import pytest
from django.db import connection

from apps.members.block_services import member_block
from apps.members.models import Block, Follow, FollowStatus
from apps.members.services import follow_create, privacy_update
from apps.members.tests.factories import (
    FollowFactory,
    MemberFactory,
    PrivateMemberFactory,
)
from apps.notifications.models import Notification
from apps.quizzes.game_services import game_invite_create
from apps.quizzes.models import QuizGameInvite
from apps.quizzes.tests.factories import make_game_lobby
from apps.quizzes.tests.test_game_concurrency import run_together

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="Needs PostgreSQL row locks."
    ),
]

# A race shows only sometimes, so each one is run several times.
ROUNDS = range(8)
# What a service raises when the other person is no longer visible.
GONE = "DoesNotExist"


def _guard(call: partial) -> object:
    """Return the name of a "not found" error. `run_together` raises such errors."""

    try:
        return call()
    except Exception as error:
        if type(error).__name__ != GONE:
            raise
        return GONE


def _together(*calls: partial) -> list[object]:
    return run_together([partial(_guard, call) for call in calls])


@pytest.mark.parametrize("_round", ROUNDS)
def test_a_follow_and_a_block_never_leave_a_follow(_round: int) -> None:
    user, member = MemberFactory.create(), MemberFactory.create()

    _together(
        partial(follow_create, user=user, username=member.username),
        partial(follow_create, user=member, username=user.username),
        partial(member_block, user=member, username=user.username),
    )

    assert Block.objects.count() == 1
    assert not Follow.objects.exists()


def test_following_many_times_at_once_makes_one_follow() -> None:
    user, member = MemberFactory.create(), MemberFactory.create()

    states = _together(
        *[partial(follow_create, user=user, username=member.username)] * 5
    )

    assert states == ["following"] * 5
    assert Follow.objects.count() == 1
    assert Notification.objects.count() == 1


@pytest.mark.parametrize("_round", ROUNDS)
def test_going_public_never_leaves_a_request(_round: int) -> None:
    member = PrivateMemberFactory.create()
    users = [MemberFactory.create() for _ in range(3)]

    _together(
        *[partial(follow_create, user=u, username=member.username) for u in users],
        partial(privacy_update, user=member, is_private=False),
    )

    assert Follow.objects.filter(status=FollowStatus.ACCEPTED).count() == 3


@pytest.mark.parametrize("_round", ROUNDS)
def test_two_people_blocking_each_other_do_not_wait_for_ever(_round: int) -> None:
    user, member = MemberFactory.create(), MemberFactory.create()

    results = _together(
        partial(member_block, user=user, username=member.username),
        partial(member_block, user=member, username=user.username),
    )

    # The second one no longer sees the first.
    assert sorted(results, key=str) == [GONE, None]
    assert Block.objects.count() == 1


@pytest.mark.parametrize("_round", ROUNDS)
def test_an_invite_and_a_block_never_leave_an_invite(_round: int) -> None:
    host, guest = MemberFactory.create(), MemberFactory.create()
    FollowFactory.create(follower=guest, followed=host)
    game = make_game_lobby(player_count=1, host=host)

    _together(
        partial(game_invite_create, user=host, code=game.code, username=guest.username),
        partial(member_block, user=guest, username=host.username),
    )

    assert Block.objects.count() == 1
    assert not QuizGameInvite.objects.exists()


def test_inviting_many_times_at_once_makes_one_invite() -> None:
    host, guest = MemberFactory.create(), MemberFactory.create()
    FollowFactory.create(follower=guest, followed=host)
    game = make_game_lobby(player_count=1, host=host)
    invite = partial(
        game_invite_create, user=host, code=game.code, username=guest.username
    )

    assert _together(*[invite] * 5) == ["invited"] * 5
    assert QuizGameInvite.objects.count() == 1
    assert Notification.objects.count() == 1
