"""Database rules of follows, blocks, reports, invites and notifications."""

from __future__ import annotations

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.members.models import Block, Follow, ProfileReport
from apps.members.tests.factories import (
    BlockFactory,
    FollowFactory,
    MemberFactory,
    YoungMemberFactory,
    request_follow,
)
from apps.notifications.models import Notification, NotificationKind
from apps.quizzes.models import QuizGameInvite
from apps.quizzes.tests.factories import make_game_lobby

pytestmark = pytest.mark.django_db


def _report(**kwargs) -> ProfileReport:
    return ProfileReport.objects.create(
        reason="name", reported_name="x", reported_username="x", **kwargs
    )


def test_a_pair_has_one_follow_but_each_can_follow_the_other() -> None:
    follow = FollowFactory.create()
    FollowFactory.create(follower=follow.followed, followed=follow.follower)

    with pytest.raises(IntegrityError), transaction.atomic():
        request_follow(follower=follow.follower, followed=follow.followed)


def test_nobody_can_follow_or_block_themselves() -> None:
    user = MemberFactory.create()

    with pytest.raises(IntegrityError), transaction.atomic():
        FollowFactory.create(follower=user, followed=user)
    with pytest.raises(IntegrityError), transaction.atomic():
        BlockFactory.create(blocker=user, blocked=user)


def test_a_pair_has_one_block() -> None:
    block = BlockFactory.create()

    with pytest.raises(IntegrityError), transaction.atomic():
        BlockFactory.create(blocker=block.blocker, blocked=block.blocked)


def test_one_open_report_for_each_pair_and_a_new_one_after_handling() -> None:
    reported, reporter = MemberFactory.create(), MemberFactory.create()
    first = _report(reported_user=reported, reported_by=reporter)

    with pytest.raises(IntegrityError), transaction.atomic():
        _report(reported_user=reported, reported_by=reporter)

    first.handled_at = timezone.now()
    first.save()
    _report(reported_user=reported, reported_by=reporter)
    assert ProfileReport.objects.count() == 2


def test_a_member_is_invited_to_a_game_once() -> None:
    game = make_game_lobby(player_count=1)
    user = MemberFactory.create()
    QuizGameInvite.objects.create(game=game, user=user)

    with pytest.raises(IntegrityError), transaction.atomic():
        QuizGameInvite.objects.create(game=game, user=user)


def test_deleting_an_account_removes_its_rows_but_keeps_the_reports_it_made() -> None:
    user, other = MemberFactory.create(), MemberFactory.create()
    game = make_game_lobby(player_count=1)
    FollowFactory.create(follower=user, followed=other)
    FollowFactory.create(follower=other, followed=user)
    BlockFactory.create(blocker=user, blocked=other)
    BlockFactory.create(blocker=other, blocked=user)
    QuizGameInvite.objects.create(game=game, user=user)
    for recipient, actor in ((user, other), (other, user)):
        Notification.objects.create(
            recipient=recipient, actor=actor, kind=NotificationKind.NEW_FOLLOWER
        )
    made = _report(reported_user=other, reported_by=user)
    _report(reported_user=user, reported_by=other)

    user.delete()

    for model in (Follow, Block, QuizGameInvite, Notification):
        assert not model.objects.exists(), model
    made.refresh_from_db()
    assert list(ProfileReport.objects.all()) == [made]
    assert made.reported_by is None


def test_the_young_member_of_the_factories_is_sixteen() -> None:
    assert YoungMemberFactory.create().profile.age == 16
