"""Output serializers for multiplayer quiz games.

They render the dictionaries from ``game_selectors.game_state``.
"""

from __future__ import annotations

from drf_spectacular.utils import PolymorphicProxySerializer
from rest_framework import serializers

from apps.members.serializers import FOLLOW_STATES
from apps.quizzes.serializers import (
    ChoiceOptionSerializer,
    QuestionImageSerializer,
    TagSummarySerializer,
)


class GameQuizSerializer(serializers.Serializer):
    """The quiz of a game."""

    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    question_count = serializers.IntegerField(read_only=True)
    tags = TagSummarySerializer(many=True, read_only=True)


class GamePreviewSerializer(serializers.Serializer):
    """The game as seen by someone who is not playing in it."""

    view = serializers.ChoiceField(choices=["preview"], read_only=True)
    code = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    quiz = GameQuizSerializer(read_only=True)
    host_name = serializers.CharField(read_only=True, allow_null=True)
    player_count = serializers.IntegerField(read_only=True, allow_null=True)
    max_players = serializers.IntegerField(read_only=True)
    can_join = serializers.BooleanField(read_only=True)
    my_status = serializers.CharField(read_only=True, allow_null=True)
    my_name = serializers.CharField(read_only=True, allow_null=True)


class GameMeSerializer(serializers.Serializer):
    """The caller's own place in the game."""

    player_id = serializers.IntegerField(read_only=True)
    is_host = serializers.BooleanField(read_only=True)
    has_answered = serializers.BooleanField(read_only=True)
    selected_choice_id = serializers.IntegerField(read_only=True, allow_null=True)
    attempt_id = serializers.IntegerField(read_only=True, allow_null=True)


class GamePlayerSerializer(serializers.Serializer):
    """A player as shown to the others."""

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    seat = serializers.IntegerField(read_only=True)
    is_host = serializers.BooleanField(read_only=True)
    is_away = serializers.BooleanField(read_only=True)
    has_answered = serializers.BooleanField(read_only=True)
    can_be_reported = serializers.BooleanField(read_only=True)


class GameQuestionSerializer(QuestionImageSerializer):
    """The open question. It never says which choice is right."""

    id = serializers.IntegerField(read_only=True)
    text = serializers.CharField(read_only=True)
    time_limit_seconds = serializers.IntegerField(read_only=True)
    choices = ChoiceOptionSerializer(many=True, read_only=True)


class GameResultMemberSerializer(serializers.Serializer):
    """The profile of someone you played with, for following them."""

    username = serializers.CharField(read_only=True)
    is_private = serializers.BooleanField(read_only=True)
    follow_state = serializers.ChoiceField(choices=FOLLOW_STATES, read_only=True)


class GameResultSerializer(serializers.Serializer):
    """One row of the ranking."""

    player_id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    place = serializers.IntegerField(read_only=True, allow_null=True)
    correct_count = serializers.IntegerField(read_only=True, allow_null=True)
    answer_time_ms = serializers.IntegerField(read_only=True, allow_null=True)
    has_left = serializers.BooleanField(read_only=True)
    member = GameResultMemberSerializer(
        read_only=True,
        allow_null=True,
        help_text=(
            "Null for the caller, former players, people without a profile page and "
            "anyone blocked, and always for staff."
        ),
    )


class GameStateSerializer(serializers.Serializer):
    """The game as seen by one of its players."""

    view = serializers.ChoiceField(choices=["player"], read_only=True)
    code = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    closed_reason = serializers.CharField(read_only=True, allow_blank=True)
    phase = serializers.ChoiceField(
        choices=["lobby", "countdown", "question", "finished", "closed"],
        read_only=True,
    )
    phase_ends_in_ms = serializers.IntegerField(read_only=True, allow_null=True)
    quiz = GameQuizSerializer(read_only=True)
    position = serializers.IntegerField(read_only=True, allow_null=True)
    total_questions = serializers.IntegerField(read_only=True)
    max_players = serializers.IntegerField(read_only=True)
    me = GameMeSerializer(read_only=True)
    players = GamePlayerSerializer(many=True, read_only=True)
    question = GameQuestionSerializer(read_only=True, allow_null=True)
    results = GameResultSerializer(many=True, read_only=True, allow_null=True)


GAME_VIEW_SCHEMA = PolymorphicProxySerializer(
    component_name="GameView",
    serializers={"preview": GamePreviewSerializer, "player": GameStateSerializer},
    resource_type_field_name="view",
)
