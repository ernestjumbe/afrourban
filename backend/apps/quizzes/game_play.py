"""Services for playing a multiplayer game: start, sync, answer and finish.

Nothing runs in the background. The stored times say which phase a game is in, and
the next sync or answer moves it forward when that is due (design 7.3).
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.quizzes.exceptions import Conflict
from apps.quizzes.game_rules import (
    FIRST_COUNTDOWN_SECONDS,
    MIN_PLAYERS,
    NEXT_COUNTDOWN_SECONDS,
    SEEN_WRITE_SECONDS,
    game_close,
    game_id_for_code,
    game_player_get,
    game_require_host,
    lock_game,
)
from apps.quizzes.game_selectors import AWAY_AFTER_SECONDS, game_get_by_code
from apps.quizzes.models import (
    AttemptQuestionOutcome,
    AttemptStatus,
    Choice,
    GameClosedReason,
    GamePlayerStatus,
    GameStatus,
    Quiz,
    QuizAttempt,
    QuizAttemptQuestion,
    QuizGame,
    QuizGamePlayer,
)
from apps.quizzes.selectors import quiz_eligible_question_ids
from apps.quizzes.services import _answer_grace, _attempt_complete, log_quiz_outcome

if TYPE_CHECKING:
    from apps.users.models import CustomUser


def _reject(*, game: QuizGame, action: str, code: str, message: str) -> Conflict:
    """Log a refused action and return the error to raise."""

    log_quiz_outcome(outcome=f"game_{action}_rejected", game_id=game.pk, reason=code)
    return Conflict(message, code=code)


def _mark_seen(*, game: QuizGame, player: QuizGamePlayer, now: datetime) -> None:
    """Record that the player is here. Writes at most every few seconds."""

    interval = timedelta(seconds=SEEN_WRITE_SECONDS)
    if now - player.last_seen_at >= interval:
        QuizGamePlayer.objects.filter(pk=player.pk).update(last_seen_at=now)
    if now - game.last_activity_at >= interval:
        QuizGame.objects.filter(pk=game.pk).update(last_activity_at=now)


def _question_is_due_to_close(*, game: QuizGame, now: datetime) -> bool:
    """Whether time is up, or every player who is here has answered."""

    if (
        game.status != GameStatus.PLAYING
        or game.opens_at is None
        or game.deadline_at is None
        or now < game.opens_at
    ):
        return False
    if now > game.deadline_at + _answer_grace():
        return True

    present = set(
        game.players.filter(
            status=GamePlayerStatus.ACTIVE,
            user__isnull=False,
            last_seen_at__gte=now - timedelta(seconds=AWAY_AFTER_SECONDS),
        ).values_list("user_id", flat=True)
    )
    waiting_for = set(
        QuizAttemptQuestion.objects.filter(
            attempt__game=game,
            position=game.current_position,
            outcome=AttemptQuestionOutcome.PENDING,
        ).values_list("attempt__user_id", flat=True)
    )
    return bool(present) and not present & waiting_for


def _open_question(*, game: QuizGame, position: int, opens_at: datetime) -> None:
    """Schedule a question for everyone. The game must be locked."""

    questions = QuizAttemptQuestion.objects.filter(
        attempt__game=game,
        attempt__status=AttemptStatus.IN_PROGRESS,
        position=position,
    )
    own_limit = questions.values_list("question__time_limit_seconds", flat=True)[0]
    limit = min(own_limit, settings.QUIZZES_GAME_MAX_TIME_LIMIT_SECONDS)
    deadline_at = opens_at + timedelta(seconds=limit)
    questions.update(
        time_limit_seconds=limit, served_at=opens_at, deadline_at=deadline_at
    )
    game.current_position = position
    game.opens_at = opens_at
    game.deadline_at = deadline_at
    game.save(update_fields=["current_position", "opens_at", "deadline_at"])


def _answer_time_ms(*, attempt: QuizAttempt) -> int:
    """Return the total answer time, rounded to tenths of a second (FR-31)."""

    total = timedelta()
    for item in attempt.attempt_questions.all():
        limit = timedelta(seconds=item.time_limit_seconds or 0)
        if item.answered_at is None or item.served_at is None:
            total += limit
        else:
            total += min(max(item.answered_at - item.served_at, timedelta()), limit)
    milliseconds = total // timedelta(milliseconds=1)
    return (milliseconds + 50) // 100 * 100


def game_finish(*, game: QuizGame, now: datetime) -> None:
    """Complete every remaining attempt and store the ranking.

    The game must be locked, so that all results appear at the same moment.
    """

    attempts = {
        attempt.user_id: attempt
        for attempt in game.attempts.filter(
            status=AttemptStatus.IN_PROGRESS
        ).prefetch_related("attempt_questions")
    }
    ranked: list[tuple[int, int, QuizGamePlayer]] = []
    for player in game.players.filter(status=GamePlayerStatus.ACTIVE):
        attempt = attempts.get(player.user_id) if player.user_id else None
        if attempt is None:
            continue  # The account was deleted during the game.
        _attempt_complete(attempt=attempt, now=now)
        ranked.append(
            (attempt.correct_count or 0, _answer_time_ms(attempt=attempt), player)
        )

    ranked.sort(key=lambda row: (-row[0], row[1]))
    place = 0
    previous: tuple[int, int] | None = None
    for index, (correct_count, answer_time_ms, player) in enumerate(ranked, start=1):
        if (correct_count, answer_time_ms) != previous:
            place = index
            previous = (correct_count, answer_time_ms)
        player.correct_count = correct_count
        player.answer_time_ms = answer_time_ms
        player.place = place
        player.save(update_fields=["correct_count", "answer_time_ms", "place"])

    game.status = GameStatus.FINISHED
    game.ended_at = now
    game.save(update_fields=["status", "ended_at"])
    log_quiz_outcome(outcome="game_finished", game_id=game.pk, player_count=len(ranked))


def game_advance_if_due(*, game_id: int, now: datetime) -> None:
    """Close the open question if it is due, then open the next one or finish.

    One call closes at most one question.
    """

    if not _question_is_due_to_close(game=QuizGame.objects.get(pk=game_id), now=now):
        return

    with transaction.atomic():
        game = lock_game(game_id)
        # Another request may have closed the question while this one waited.
        if not _question_is_due_to_close(game=game, now=now):
            return
        assert game.current_position is not None
        QuizAttemptQuestion.objects.filter(
            attempt__game=game,
            attempt__status=AttemptStatus.IN_PROGRESS,
            position=game.current_position,
            outcome=AttemptQuestionOutcome.PENDING,
        ).update(outcome=AttemptQuestionOutcome.TIMED_OUT)

        if not game.attempts.filter(status=AttemptStatus.IN_PROGRESS).exists():
            game_close(game=game, reason=str(GameClosedReason.EVERYONE_LEFT), now=now)
        elif game.current_position < game.total_questions:
            _open_question(
                game=game,
                position=game.current_position + 1,
                opens_at=now + timedelta(seconds=NEXT_COUNTDOWN_SECONDS),
            )
        else:
            game_finish(game=game, now=now)


def game_start(
    *, user: CustomUser, code: str, rng: random.Random | None = None
) -> QuizGame:
    """Start the game: draw one set of questions for all players."""

    rng = rng if rng is not None else random.Random()
    now = timezone.now()
    game_id = game_id_for_code(code=code, now=now)

    with transaction.atomic():
        game = lock_game(game_id)
        game_player_get(game=game, user=user)
        game_require_host(game=game, user=user)
        if game.status != GameStatus.LOBBY:
            raise _reject(
                game=game,
                action="start",
                code="game_not_in_lobby",
                message="This game is no longer waiting to start.",
            )
        players = list(
            game.players.filter(status=GamePlayerStatus.ACTIVE, user__isnull=False)
        )
        if len(players) < MIN_PLAYERS:
            raise _reject(
                game=game,
                action="start",
                code="not_enough_players",
                message=f"You need at least {MIN_PLAYERS} players to start.",
            )
        quiz = Quiz.objects.get(pk=game.quiz_id)
        eligible_ids = quiz_eligible_question_ids(quiz=quiz)
        if not quiz.is_published or len(eligible_ids) <= quiz.question_count:
            raise _reject(
                game=game,
                action="start",
                code="quiz_unavailable",
                message="The quiz is not available right now.",
            )

        question_ids = rng.sample(eligible_ids, quiz.question_count)
        attempts = QuizAttempt.objects.bulk_create(
            QuizAttempt(
                quiz=quiz,
                user_id=player.user_id,
                game=game,
                total_questions=quiz.question_count,
            )
            for player in players
        )
        QuizAttemptQuestion.objects.bulk_create(
            QuizAttemptQuestion(
                attempt=attempt, question_id=question_id, position=position
            )
            for attempt in attempts
            for position, question_id in enumerate(question_ids, start=1)
        )
        game.status = GameStatus.PLAYING
        game.total_questions = quiz.question_count
        game.started_at = now
        game.last_activity_at = now
        game.save(
            update_fields=[
                "status",
                "total_questions",
                "started_at",
                "last_activity_at",
            ]
        )
        _open_question(
            game=game,
            position=1,
            opens_at=now + timedelta(seconds=FIRST_COUNTDOWN_SECONDS),
        )

    log_quiz_outcome(
        outcome="game_started",
        game_id=game_id,
        quiz_id=quiz.pk,
        player_count=len(players),
    )
    return game_get_by_code(code=code)


def game_sync(*, user: CustomUser, code: str) -> QuizGame:
    """Record that the player is here and move the game on if that is due."""

    now = timezone.now()
    game_id = game_id_for_code(code=code, now=now)
    game = QuizGame.objects.get(pk=game_id)
    player = game_player_get(game=game, user=user)
    if game.status in (GameStatus.LOBBY, GameStatus.PLAYING):
        # First, so that a returning player counts as present below.
        _mark_seen(game=game, player=player, now=now)
        game_advance_if_due(game_id=game_id, now=now)
    return game_get_by_code(code=code)


def game_answer(
    *, user: CustomUser, code: str, question_id: int, choice_id: int
) -> QuizGame:
    """Record the player's answer to the open question."""

    now = timezone.now()
    game_id = game_id_for_code(code=code, now=now)
    game = QuizGame.objects.get(pk=game_id)
    _mark_seen(game=game, player=game_player_get(game=game, user=user), now=now)
    # Closes the question if this answer comes too late. The refusal below must not
    # undo that, so it has its own transaction.
    game_advance_if_due(game_id=game_id, now=now)

    with transaction.atomic():
        game = lock_game(game_id)
        game_player_get(game=game, user=user)
        if game.status == GameStatus.CLOSED:
            raise _reject(
                game=game,
                action="answer",
                code="game_closed",
                message="This game is over.",
            )
        item = (
            QuizAttemptQuestion.objects.filter(
                attempt__game=game,
                attempt__user=user,
                position=game.current_position,
                question_id=question_id,
            ).first()
            if game.status == GameStatus.PLAYING
            and game.opens_at is not None
            and now >= game.opens_at
            else None
        )
        if item is None:
            raise _reject(
                game=game,
                action="answer",
                code="not_current_question",
                message="That question is not open.",
            )
        if item.outcome != AttemptQuestionOutcome.PENDING:
            raise _reject(
                game=game,
                action="answer",
                code="already_answered",
                message="You have already answered this question.",
            )
        choice = Choice.objects.filter(pk=choice_id, question_id=question_id).first()
        if choice is None:
            raise ValidationError(
                {"choice_id": ["The choice does not belong to this question."]}
            )
        item.selected_choice = choice
        item.answered_at = now
        item.outcome = (
            AttemptQuestionOutcome.CORRECT
            if choice.is_correct
            else AttemptQuestionOutcome.INCORRECT
        )
        item.save(update_fields=["selected_choice", "answered_at", "outcome"])

    game_advance_if_due(game_id=game_id, now=now)
    return game_get_by_code(code=code)


def game_leave_while_playing(
    *, game: QuizGame, player: QuizGamePlayer, now: datetime
) -> None:
    """Take a player out of a locked game that is being played (FR-28).

    The caller runs ``game_advance_if_due`` afterwards, because the others may only
    have been waiting for this player.
    """

    game.attempts.filter(
        user_id=player.user_id, status=AttemptStatus.IN_PROGRESS
    ).update(status=AttemptStatus.ABANDONED, ended_at=now)
    player.status = GamePlayerStatus.LEFT
    player.save(update_fields=["status"])
    if not game.players.filter(
        status=GamePlayerStatus.ACTIVE, user__isnull=False
    ).exists():
        game_close(game=game, reason=str(GameClosedReason.EVERYONE_LEFT), now=now)
