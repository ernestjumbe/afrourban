"""Service for reporting a player's name to staff (design 4.9)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone

from apps.quizzes.exceptions import Conflict
from apps.quizzes.game_rules import (
    game_id_for_code,
    game_player_get,
    game_require_host,
    lock_game,
)
from apps.quizzes.game_selectors import player_can_be_reported, player_name
from apps.quizzes.models import (
    GamePlayerStatus,
    GameStatus,
    QuizGamePlayer,
    QuizNameReport,
)
from apps.quizzes.services import log_quiz_outcome

if TYPE_CHECKING:
    from apps.users.models import CustomUser


def game_name_report(*, user: CustomUser, code: str, player_id: int) -> None:
    """Store the host's report. Reporting the same player again changes nothing."""

    game_id = game_id_for_code(code=code, now=timezone.now())
    with transaction.atomic():
        game = lock_game(game_id)
        game_player_get(game=game, user=user)
        game_require_host(game=game, user=user)
        player = (
            QuizGamePlayer.objects.select_related("user__profile")
            .exclude(status=GamePlayerStatus.REMOVED)
            .get(pk=player_id, game=game)
        )
        if (
            game.status not in (GameStatus.LOBBY, GameStatus.FINISHED)
            or player.user_id == user.pk
            or not player_can_be_reported(player)
        ):
            log_quiz_outcome(
                outcome="game_name_report_rejected",
                game_id=game_id,
                reason="report_not_available",
            )
            raise Conflict(
                "This name cannot be reported now.", code="report_not_available"
            )
        _, created = QuizNameReport.objects.get_or_create(
            game=game,
            reported_user=player.user,
            defaults={"reported_by": user, "reported_name": player_name(player)},
        )
    if created:
        log_quiz_outcome(outcome="game_name_reported", game_id=game_id)
