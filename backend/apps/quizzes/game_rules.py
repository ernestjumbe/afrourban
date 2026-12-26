"""Constants and shared building blocks of multiplayer quiz games.

Every change to a game first locks its row with ``lock_game``. Attempts are only
touched after that, so two requests can never wait for each other.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from apps.quizzes.exceptions import Conflict
from apps.quizzes.game_selectors import normalize_game_code
from apps.quizzes.models import (
    AttemptStatus,
    GameClosedReason,
    GamePlayerStatus,
    GameStatus,
    QuizAttempt,
    QuizGame,
    QuizGamePlayer,
)
from apps.quizzes.services import log_quiz_outcome

if TYPE_CHECKING:
    from apps.users.models import CustomUser

MAX_PLAYERS = QuizGamePlayer.MAX_SEATS
MIN_PLAYERS = 2
FIRST_COUNTDOWN_SECONDS = 5
NEXT_COUNTDOWN_SECONDS = 4
SEEN_WRITE_SECONDS = 5
LOBBY_LIFETIME = timedelta(hours=2)
IDLE_LIFETIME = timedelta(minutes=30)

# No letters or digits that look alike.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTVWXYZ23456789"


def lock_game(game_id: int) -> QuizGame:
    """Lock and return the game. Must be called inside a transaction."""

    return QuizGame.objects.select_for_update().get(pk=game_id)


def game_is_expired(*, game: QuizGame, now: datetime) -> bool:
    """Whether a lobby is too old or a game has stood still for too long."""

    if game.status == GameStatus.LOBBY:
        return now >= game.created_at + LOBBY_LIFETIME
    if game.status == GameStatus.PLAYING:
        return now >= game.last_activity_at + IDLE_LIFETIME
    return False


def game_close(*, game: QuizGame, reason: str, now: datetime) -> None:
    """Close a locked game and abandon its unfinished attempts."""

    game.status = GameStatus.CLOSED
    game.closed_reason = reason
    game.ended_at = now
    game.save(update_fields=["status", "closed_reason", "ended_at"])
    QuizAttempt.objects.filter(game=game, status=AttemptStatus.IN_PROGRESS).update(
        status=AttemptStatus.ABANDONED, ended_at=now
    )
    log_quiz_outcome(outcome="game_closed", game_id=game.pk, reason=str(reason))


def game_expire_if_due(*, game_id: int, now: datetime) -> None:
    """Close the game if it has expired.

    This has its own transaction and must run before the caller's. A caller that
    then refuses the request rolls back its own changes, but not the closing.
    """

    if not game_is_expired(game=QuizGame.objects.get(pk=game_id), now=now):
        return
    with transaction.atomic():
        game = lock_game(game_id)
        if game_is_expired(game=game, now=now):
            game_close(game=game, reason=str(GameClosedReason.EXPIRED), now=now)


def game_id_for_code(*, code: str, now: datetime) -> int:
    """Return the game's ID after closing it if it has expired.

    Raises ``QuizGame.DoesNotExist`` for an unknown code.
    """

    game_id = QuizGame.objects.values_list("pk", flat=True).get(
        code=normalize_game_code(code)
    )
    game_expire_if_due(game_id=game_id, now=now)
    return game_id


def game_player_get(*, game: QuizGame, user: CustomUser) -> QuizGamePlayer:
    """Return the user's active player row.

    Raises ``QuizGamePlayer.DoesNotExist`` for someone who was never a player,
    ``409 left_game`` after leaving and ``403 removed_from_game`` after removal.
    """

    player = QuizGamePlayer.objects.get(game=game, user=user)
    if player.status == GamePlayerStatus.LEFT:
        raise Conflict("You left this game.", code="left_game")
    if player.status == GamePlayerStatus.REMOVED:
        raise PermissionDenied(
            "The host removed you from this game.", code="removed_from_game"
        )
    return player


def game_require_host(*, game: QuizGame, user: CustomUser) -> None:
    """Raise ``403 not_host`` unless the user created the game."""

    if game.host_id != user.pk:
        raise PermissionDenied("Only the host can do this.", code="not_host")
