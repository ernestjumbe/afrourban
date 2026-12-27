"""Services for multiplayer quiz games: the lobby, and the entry point for the rest.

Playing is in ``game_play``, reporting names in ``game_reports`` and inviting followers in
``game_invites``.

Expired games are closed before the transaction of a change starts, so the closing
stays even when the change itself is refused.
"""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING, NoReturn

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.quizzes.exceptions import Conflict
from apps.quizzes.game_invites import game_invite_create, game_invitees
from apps.quizzes.game_play import (
    game_advance_if_due,
    game_answer,
    game_finish,
    game_leave_while_playing,
    game_start,
    game_sync,
)
from apps.quizzes.game_reports import game_name_report
from apps.quizzes.game_rules import (
    CODE_ALPHABET,
    MAX_PLAYERS,
    game_close,
    game_id_for_code,
    game_player_get,
    game_require_host,
    lock_game,
)
from apps.quizzes.models import (
    GameClosedReason,
    GamePlayerStatus,
    GameStatus,
    Quiz,
    QuizGame,
    QuizGamePlayer,
)
from apps.quizzes.selectors import quiz_eligible_question_ids
from apps.quizzes.services import log_quiz_outcome

if TYPE_CHECKING:
    from apps.users.models import CustomUser

__all__ = [
    "game_advance_if_due",
    "game_answer",
    "game_close",
    "game_create",
    "game_finish",
    "game_id_for_code",
    "game_invite_create",
    "game_invitees",
    "game_join",
    "game_leave",
    "game_name_report",
    "game_player_remove",
    "game_start",
    "game_sync",
]

CREATE_ATTEMPTS = 5


def _make_code() -> str:
    """Return a random code that is hard to guess."""

    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(QuizGame.CODE_LENGTH))


def _game_create_once(*, user: CustomUser, quiz_id: int) -> QuizGame:
    with transaction.atomic():
        now = timezone.now()
        quiz = Quiz.objects.filter(pk=quiz_id).first()
        if (
            quiz is None
            or not quiz.is_published
            or len(quiz_eligible_question_ids(quiz=quiz)) <= quiz.question_count
        ):
            log_quiz_outcome(
                outcome="game_create_rejected",
                quiz_id=quiz_id,
                reason="quiz_unavailable",
            )
            raise Conflict(
                "The quiz is not available right now.", code="quiz_unavailable"
            )

        open_lobby = (
            QuizGame.objects.select_for_update()
            .filter(host=user, status=GameStatus.LOBBY)
            .first()
        )
        if open_lobby is not None:
            game_close(game=open_lobby, reason=str(GameClosedReason.REPLACED), now=now)

        game = QuizGame.objects.create(
            quiz=quiz,
            host=user,
            code=_make_code(),
            total_questions=quiz.question_count,
            last_activity_at=now,
        )
        QuizGamePlayer.objects.create(game=game, user=user, seat=1, last_seen_at=now)

    log_quiz_outcome(outcome="game_created", game_id=game.pk)
    return game


def game_create(*, user: CustomUser, quiz: Quiz) -> QuizGame:
    """Open a lobby with the user as host, closing their earlier open lobby."""

    for _ in range(CREATE_ATTEMPTS):
        try:
            return _game_create_once(user=user, quiz_id=quiz.pk)
        except IntegrityError:
            # The code is taken, or the user created another lobby just now.
            continue

    log_quiz_outcome(
        outcome="game_create_rejected", quiz_id=quiz.pk, reason="concurrent_create"
    )
    raise Conflict("The game could not be created. Try again.")


def _join_refuse(*, game: QuizGame, message: str, code: str) -> NoReturn:
    log_quiz_outcome(outcome="game_join_rejected", game_id=game.pk, reason=code)
    raise Conflict(message, code=code)


def game_join(*, user: CustomUser, code: str) -> QuizGame:
    """Give the user the lowest free seat. Joining again changes nothing."""

    now = timezone.now()
    game_id = game_id_for_code(code=code, now=now)
    with transaction.atomic():
        game = lock_game(game_id)
        if game.players.filter(user=user).exists():
            # Refuses people who left or were removed.
            game_player_get(game=game, user=user)
            return game

        if game.status in (GameStatus.CLOSED, GameStatus.FINISHED):
            _join_refuse(game=game, message="This game is over.", code="game_closed")
        if game.status == GameStatus.PLAYING:
            _join_refuse(
                game=game,
                message="This game has already started.",
                code="game_already_started",
            )

        taken = set(game.players.values_list("seat", flat=True))
        seat = next((s for s in range(1, MAX_PLAYERS + 1) if s not in taken), None)
        if seat is None:
            _join_refuse(game=game, message="This game is full.", code="game_full")

        QuizGamePlayer.objects.create(game=game, user=user, seat=seat, last_seen_at=now)
        game.last_activity_at = now
        game.save(update_fields=["last_activity_at"])

    log_quiz_outcome(outcome="game_joined", game_id=game.pk)
    return game


def game_player_remove(*, user: CustomUser, code: str, player_id: int) -> QuizGame:
    """Let the host remove a player from the lobby for good."""

    game_id = game_id_for_code(code=code, now=timezone.now())
    with transaction.atomic():
        game = lock_game(game_id)
        caller = game_player_get(game=game, user=user)
        game_require_host(game=game, user=user)
        if game.status != GameStatus.LOBBY:
            log_quiz_outcome(
                outcome="game_player_remove_rejected",
                game_id=game.pk,
                reason="game_not_in_lobby",
            )
            raise Conflict(
                "Players can only be removed before the game starts.",
                code="game_not_in_lobby",
            )
        if player_id == caller.pk:
            raise ValidationError(
                "You cannot remove yourself. Leave the game to close it."
            )

        player = game.players.exclude(status=GamePlayerStatus.LEFT).get(pk=player_id)
        if player.status == GamePlayerStatus.REMOVED:
            return game
        player.status = GamePlayerStatus.REMOVED
        player.seat = None
        player.save(update_fields=["status", "seat"])
        # Otherwise their notification would still lead to the game.
        game.invites.filter(user=player.user_id).delete()

    log_quiz_outcome(outcome="game_player_removed", game_id=game.pk)
    return game


def game_leave(*, user: CustomUser, code: str) -> None:
    """Leave a game. The lobby closes when its host leaves."""

    now = timezone.now()
    game_id = game_id_for_code(code=code, now=now)
    was_playing = False
    with transaction.atomic():
        game = lock_game(game_id)
        player = game_player_get(game=game, user=user)
        if game.status == GameStatus.PLAYING:
            was_playing = True
            game_leave_while_playing(game=game, player=player, now=now)
        elif game.status != GameStatus.LOBBY:
            return
        elif game.host_id == user.pk:
            player.status = GamePlayerStatus.LEFT
            player.save(update_fields=["status"])
            game_close(game=game, reason=str(GameClosedReason.HOST_LEFT), now=now)
        else:
            # Without the row, the seat is free and the player can join again.
            player.delete()

    log_quiz_outcome(outcome="game_left", game_id=game.pk)
    if was_playing:
        # The others may only have been waiting for this player.
        game_advance_if_due(game_id=game_id, now=now)
