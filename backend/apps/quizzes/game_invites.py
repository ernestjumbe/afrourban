"""Inviting followers to a game (FR-30 to FR-34).

An invite never holds a seat and never joins: it only leads to the join page.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from django.db import transaction
from django.db.models import Case, CharField, Exists, OuterRef, QuerySet, Value, When
from django.utils import timezone

from apps.members.locks import lock_profiles
from apps.members.selectors import (
    member_get,
    member_list_for,
    members_matching,
)
from apps.members.services import require_member
from apps.notifications.models import NotificationKind
from apps.notifications.services import notification_create
from apps.quizzes.exceptions import Conflict
from apps.quizzes.game_rules import (
    game_id_for_code,
    game_player_get,
    game_require_host,
    lock_game,
)
from apps.quizzes.models import (
    GamePlayerStatus,
    GameStatus,
    QuizGame,
    QuizGameInvite,
    QuizGamePlayer,
)
from apps.quizzes.services import log_quiz_outcome

if TYPE_CHECKING:
    from apps.users.models import CustomUser

MAX_INVITES = 20
InviteState = Literal["can_invite", "invited", "in_game"]


def _refuse(*, game: QuizGame, message: str, code: str) -> Conflict:
    log_quiz_outcome(outcome="game_invite_rejected", game_id=game.pk, reason=code)
    return Conflict(message, code=code)


def _require_can_invite(*, game: QuizGame, user: CustomUser) -> None:
    """Only the host, only in the lobby, and only with a member profile (FR-31)."""

    game_player_get(game=game, user=user)
    game_require_host(game=game, user=user)
    if game.status != GameStatus.LOBBY:
        raise _refuse(
            game=game,
            message="You can only invite people before the game starts.",
            code="game_not_in_lobby",
        )
    require_member(user)


def game_invitees(
    *, user: CustomUser, code: str, search: str = ""
) -> QuerySet[CustomUser]:
    """Return the host's followers with `invite_state`, the newest follower first.

    People whom the host removed from this game are left out.
    """

    game = QuizGame.objects.get(pk=game_id_for_code(code=code, now=timezone.now()))
    _require_can_invite(game=game, user=user)

    players = QuizGamePlayer.objects.filter(game=game, user=OuterRef("pk"))
    invites = QuizGameInvite.objects.filter(game=game, user=OuterRef("pk"))
    return (
        members_matching(
            member_list_for(viewer=user, member=user, direction="followers"),
            search=search,
        )
        .filter(~Exists(players.filter(status=GamePlayerStatus.REMOVED)))
        .annotate(
            invite_state=Case(
                When(Exists(players), then=Value("in_game")),
                When(Exists(invites), then=Value("invited")),
                default=Value("can_invite"),
                output_field=CharField(),
            )
        )
    )


def game_invite_create(*, user: CustomUser, code: str, username: str) -> InviteState:
    """Invite a follower and tell them. Inviting twice changes nothing.

    Raises ``CustomUser.DoesNotExist`` for someone the host cannot see.
    """

    game_id = game_id_for_code(code=code, now=timezone.now())
    with transaction.atomic():
        # The game's lock always comes before those of the profiles.
        game = lock_game(game_id)
        _require_can_invite(game=game, user=user)
        guest = member_get(viewer=user, username=username)
        lock_profiles(user.pk, guest.pk)

        # Read again under the lock: a block or an unfollow may have come first.
        followers = member_list_for(viewer=user, member=user, direction="followers")
        if not followers.filter(pk=guest.pk).exists():
            raise _refuse(
                game=game,
                message="You can only invite people who follow you.",
                code="not_a_follower",
            )
        player = game.players.filter(user=guest).first()
        if player is not None and player.status == GamePlayerStatus.REMOVED:
            raise _refuse(
                game=game,
                message="You removed this person from the game.",
                code="removed_from_game",
            )
        if player is not None:
            return "in_game"
        if game.invites.filter(user=guest).exists():
            return "invited"
        if game.invites.count() >= MAX_INVITES:
            raise _refuse(
                game=game,
                message=f"You can invite at most {MAX_INVITES} people to a game.",
                code="too_many_invites",
            )
        QuizGameInvite.objects.create(game=game, user=guest)
        notification_create(
            recipient=guest, actor=user, kind=NotificationKind.QUIZ_INVITE, game=game
        )

    log_quiz_outcome(outcome="game_invited", game_id=game_id)
    return "invited"
