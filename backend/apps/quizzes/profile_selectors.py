"""The quizzes on a member's profile page (FR-11 to FR-15).

Who may see them is decided in ``members/selectors.py``. The rows hold no attempt ID,
game code, answers or names of other players.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from fractions import Fraction
from typing import TYPE_CHECKING, Any, Literal

from django.db.models import Count, Max, Q, QuerySet

from apps.quizzes.models import (
    AttemptStatus,
    Quiz,
    QuizAttempt,
    QuizGame,
    QuizGamePlayer,
)

if TYPE_CHECKING:
    from apps.users.models import CustomUser

QuizKind = Literal["solo", "together"]


def _completed_attempts(*, user: CustomUser, kind: QuizKind) -> QuerySet[QuizAttempt]:
    # Leaving a game abandons the attempt, so those games are left out here too.
    return QuizAttempt.objects.filter(
        user=user,
        status=AttemptStatus.COMPLETED,
        quiz__is_published=True,
        game__isnull=kind == "solo",
    )


def _share_then_latest(attempt: QuizAttempt) -> tuple[Fraction, datetime | None]:
    """Order attempts by the exact share of right answers, then by date."""

    share = Fraction(attempt.correct_count or 0, attempt.total_questions or 1)
    return share, attempt.ended_at


def _best_places(
    *, user: CustomUser, game_ids: list[int]
) -> dict[int, tuple[int, int]]:
    """Return the place and the number of players who finished, by game."""

    finished = dict(
        QuizGame.objects.filter(pk__in=game_ids)
        .annotate(finished=Count("players", filter=Q(players__place__isnull=False)))
        .values_list("pk", "finished")
    )
    places = QuizGamePlayer.objects.filter(
        user=user, game__in=game_ids, place__isnull=False
    )
    return {
        game_id: (place, finished[game_id])
        for game_id, place in places.values_list("game_id", "place")
        if place is not None
    }


def profile_quiz_page(
    *, user: CustomUser, kind: QuizKind, offset: int, limit: int
) -> tuple[int, list[dict[str, Any]]]:
    """Return how many quizzes the member played, and one page of rows.

    The last played quiz comes first. Takes the same number of queries for any page.
    """

    attempts = _completed_attempts(user=user, kind=kind)
    played = (
        attempts.order_by()
        .values("quiz_id")
        .annotate(last_played_at=Max("ended_at"))
        .order_by("-last_played_at", "-quiz_id")
    )
    count = played.count()
    page = {
        row["quiz_id"]: row["last_played_at"] for row in played[offset : offset + limit]
    }
    if not page:
        return count, []

    by_quiz: dict[int, list[QuizAttempt]] = defaultdict(list)
    for attempt in attempts.filter(quiz__in=page):
        by_quiz[attempt.quiz_id].append(attempt)
    quizzes = Quiz.objects.prefetch_related("tags").in_bulk(page)
    places = (
        _best_places(
            user=user,
            game_ids=[
                a.game_id for rows in by_quiz.values() for a in rows if a.game_id
            ],
        )
        if kind == "together"
        else {}
    )

    rows = []
    for quiz_id, last_played_at in page.items():
        quiz = quizzes[quiz_id]
        best = max(by_quiz[quiz_id], key=_share_then_latest)
        # The lowest place, and of those the game with most players.
        place, place_of = min(
            (places[a.game_id] for a in by_quiz[quiz_id] if a.game_id in places),
            key=lambda pair: (pair[0], -pair[1]),
            default=(None, None),
        )
        rows.append(
            {
                "quiz_id": quiz_id,
                "title": quiz.title,
                "tags": quiz.tags.all(),
                "best_correct": best.correct_count or 0,
                "best_total": best.total_questions,
                "last_played_at": last_played_at,
                "best_place": place,
                "best_place_of": place_of,
            }
        )
    return count, rows
