"""Selectors for multiplayer quiz games."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from django.db.models import Prefetch, QuerySet

from apps.members.selectors import follow_states, members_visible_to
from apps.profiles.names import member_name
from apps.profiles.selectors import profile_is_private
from apps.quizzes.models import (
    AttemptQuestionOutcome,
    GamePlayerStatus,
    GameStatus,
    QuizAttemptQuestion,
    QuizGame,
    QuizGamePlayer,
)

if TYPE_CHECKING:
    from apps.users.models import CustomUser

FORMER_PLAYER = "Former player"

AWAY_AFTER_SECONDS = 15


def normalize_game_code(text: str) -> str:
    """Return a typed code in upper case, without spaces and hyphens."""

    return re.sub(r"[\s\-]+", "", text).upper()


def player_name(player: QuizGamePlayer) -> str:
    """Return the player's name. It never contains an email address."""

    if player.user is None or not player.user.is_active:
        return FORMER_PLAYER
    return member_name(player.user) or f"Player {player.seat}"


def player_can_be_reported(player: QuizGamePlayer) -> bool:
    """Whether the shown name was chosen by the player."""

    return (
        player.user is not None
        and player.user.is_active
        and member_name(player.user) is not None
    )


def _game_queryset() -> QuerySet[QuizGame]:
    """Games with the quiz, its tags, and players with their names loaded."""

    return QuizGame.objects.select_related("quiz", "host__profile").prefetch_related(
        "quiz__tags",
        Prefetch(
            "players",
            queryset=QuizGamePlayer.objects.select_related("user__profile").order_by(
                "seat", "id"
            ),
        ),
    )


def game_get_by_code(*, code: str) -> QuizGame:
    """Return a game or raise ``QuizGame.DoesNotExist``."""

    return _game_queryset().get(code=normalize_game_code(code))


def game_get_for_player(*, user: Any, code: str) -> QuizGame:
    """Return a game the user has a player row in, or raise ``DoesNotExist``."""

    return (
        _game_queryset()
        .filter(pk__in=QuizGamePlayer.objects.filter(user=user).values("game_id"))
        .get(code=normalize_game_code(code))
    )


def player_is_away(*, player: QuizGamePlayer, now: datetime) -> bool:
    """Whether the player has not contacted the game for a while."""

    return now - player.last_seen_at > timedelta(seconds=AWAY_AFTER_SECONDS)


def _quiz_summary(game: QuizGame) -> dict[str, Any]:
    return {
        "id": game.quiz_id,
        "title": game.quiz.title,
        "question_count": game.total_questions,
        "tags": game.quiz.tags.all(),
    }


def _game_preview(
    *, game: QuizGame, user: CustomUser, me: QuizGamePlayer | None
) -> dict[str, Any]:
    """What someone outside the game sees. Names only while it is a lobby (FR-34)."""

    in_lobby = game.status == GameStatus.LOBBY
    active = [p for p in game.players.all() if p.status == GamePlayerStatus.ACTIVE]
    host = next((p for p in active if _is_host(game=game, player=p)), None)
    return {
        "view": "preview",
        "code": game.code,
        "status": game.status,
        "quiz": _quiz_summary(game),
        "host_name": player_name(host) if in_lobby and host else None,
        "player_count": len(active) if in_lobby else None,
        "max_players": QuizGamePlayer.MAX_SEATS,
        "can_join": in_lobby and me is None and len(active) < QuizGamePlayer.MAX_SEATS,
        "my_status": me.status if me else None,
        "my_name": member_name(user) if in_lobby else None,
    }


def _is_host(*, game: QuizGame, player: QuizGamePlayer) -> bool:
    return player.user_id is not None and player.user_id == game.host_id


def _phase(*, game: QuizGame, now: datetime) -> tuple[str, int | None]:
    """Return the phase and how many milliseconds of it are left."""

    if game.status != GameStatus.PLAYING:
        return game.status, None
    assert game.opens_at is not None and game.deadline_at is not None
    phase, ends_at = (
        ("countdown", game.opens_at)
        if now < game.opens_at
        else ("question", game.deadline_at)
    )
    return phase, max(0, (ends_at - now) // timedelta(milliseconds=1))


def _members_to_follow(
    *, players: list[QuizGamePlayer], user: CustomUser
) -> dict[int, dict[str, Any]]:
    """Return the profiles of the others that this user may see (FR-29).

    This is the only place where a game shows usernames, and only after the end.
    """

    ids = [p.user_id for p in players if p.user_id and p.user_id != user.pk]
    states = follow_states(viewer=user, user_ids=ids)
    if not states:
        return {}
    return {
        member.pk: {
            "username": member.username,
            "is_private": profile_is_private(member.profile),
            "follow_state": states[member.pk],
        }
        for member in members_visible_to(user).filter(pk__in=ids)
    }


def _results(
    *, players: list[QuizGamePlayer], user: CustomUser
) -> list[dict[str, Any]]:
    """The ranking. Whoever left comes last, without a score."""

    members = _members_to_follow(players=players, user=user)

    return [
        {
            "player_id": player.pk,
            "name": player_name(player),
            "place": player.place,
            "correct_count": player.correct_count,
            "answer_time_ms": player.answer_time_ms,
            "has_left": player.place is None,
            "member": members.get(player.user_id) if player.user_id else None,
        }
        for player in sorted(
            players, key=lambda p: (p.place is None, p.place or 0, p.seat or 0)
        )
    ]


def game_state(*, game: QuizGame, user: CustomUser, now: datetime) -> dict[str, Any]:
    """Return what the user may see of the game right now. Reads only.

    Players get the ``player`` view and everyone else the ``preview``. While a game
    is being played, nothing here says which answer is right, how anyone answered,
    or what a later question is.
    """

    rows = list(game.players.all())
    me = next((player for player in rows if player.user_id == user.pk), None)
    if me is None or me.status != GamePlayerStatus.ACTIVE:
        return _game_preview(game=game, user=user, me=me)

    is_finished = game.status == GameStatus.FINISHED
    shown = [
        player
        for player in rows
        if player.status == GamePlayerStatus.ACTIVE
        or (is_finished and player.status == GamePlayerStatus.LEFT)
    ]
    phase, phase_ends_in_ms = _phase(game=game, now=now)

    answers: dict[int, QuizAttemptQuestion] = {}
    if game.current_position is not None:
        answers = {
            item.attempt.user_id: item
            for item in QuizAttemptQuestion.objects.filter(
                attempt__game=game, position=game.current_position
            ).select_related("attempt")
        }
    my_item = answers.get(user.pk)

    def has_answered(player: QuizGamePlayer) -> bool:
        item = answers.get(player.user_id) if player.user_id else None
        return (
            phase == "question"
            and item is not None
            and item.outcome != AttemptQuestionOutcome.PENDING
        )

    is_host = _is_host(game=game, player=me)
    is_live = game.status in (GameStatus.LOBBY, GameStatus.PLAYING)
    question = None
    if phase == "question" and my_item is not None:
        question = {
            "id": my_item.question_id,
            "text": my_item.question.text,
            "image": my_item.question.image,
            "image_description": my_item.question.image_description,
            "time_limit_seconds": my_item.time_limit_seconds,
            "choices": my_item.question.choices.all(),
        }

    return {
        "view": "player",
        "code": game.code,
        "status": game.status,
        "closed_reason": game.closed_reason,
        "phase": phase,
        "phase_ends_in_ms": phase_ends_in_ms,
        "quiz": _quiz_summary(game),
        "position": game.current_position,
        "total_questions": game.total_questions,
        "max_players": QuizGamePlayer.MAX_SEATS,
        "me": {
            "player_id": me.pk,
            "is_host": is_host,
            "has_answered": has_answered(me),
            "selected_choice_id": my_item.selected_choice_id
            if my_item is not None and phase == "question"
            else None,
            "attempt_id": my_item.attempt_id if my_item is not None else None,
        },
        "players": [
            {
                "id": player.pk,
                "name": player_name(player),
                "seat": player.seat,
                "is_host": _is_host(game=game, player=player),
                "is_away": is_live and player_is_away(player=player, now=now),
                "has_answered": has_answered(player),
                "can_be_reported": is_host
                and player.pk != me.pk
                and player_can_be_reported(player),
            }
            for player in shown
        ],
        "question": question,
        "results": _results(players=shown, user=user) if is_finished else None,
    }
