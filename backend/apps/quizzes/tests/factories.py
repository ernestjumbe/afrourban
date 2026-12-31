"""Test factories and helpers for quizzes."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Generic, TypeVar

import factory
from django.utils import timezone

from apps.images.tests.factories import stored_image
from apps.quizzes.models import (
    AttemptQuestionOutcome,
    AttemptStatus,
    Choice,
    GameStatus,
    Question,
    Quiz,
    QuizAttempt,
    QuizAttemptQuestion,
    QuizBookmark,
    QuizDifficulty,
    QuizGame,
    QuizGamePlayer,
    QuizQuestion,
    Tag,
    TagKind,
)
from apps.users.tests.factories import UserFactory


_T = TypeVar("_T")


class _TypedFactory(factory.django.DjangoModelFactory[_T], Generic[_T]):
    """Base factory whose calls are typed as the created model instance."""

    class Meta:
        abstract = True

    if TYPE_CHECKING:

        def __new__(cls, *args: Any, **kwargs: Any) -> _T: ...  # type: ignore[misc]


class TagFactory(_TypedFactory[Tag]):
    """Factory for creating Tag instances in tests."""

    class Meta:
        model = Tag

    name = factory.Sequence(lambda n: f"Tag {n}")
    slug = factory.Sequence(lambda n: f"tag-{n}")


class TopicFactory(TagFactory):
    """Factory for topics without a colour."""

    kind = TagKind.TOPIC


class PeriodFactory(TagFactory):
    """Factory for time periods."""

    kind = TagKind.PERIOD


class QuestionFactory(_TypedFactory[Question]):
    """Factory for creating Question instances (without choices) in tests."""

    class Meta:
        model = Question

    text = factory.Sequence(lambda n: f"Question {n}?")
    time_limit_seconds = 30
    is_active = False
    created_by = None


class TextChoiceFactory(_TypedFactory[Choice]):
    """Factory for creating text Choice instances in tests."""

    class Meta:
        model = Choice

    question = factory.SubFactory(QuestionFactory)
    text = factory.Sequence(lambda n: f"Choice {n}")
    is_correct = False
    position = 0


class QuizFactory(_TypedFactory[Quiz]):
    """Factory for creating Quiz instances in tests."""

    class Meta:
        model = Quiz

    title = factory.Sequence(lambda n: f"Quiz {n}")
    difficulty = QuizDifficulty.EASY
    question_count = 3
    is_published = False
    created_by = None


class QuizQuestionFactory(_TypedFactory[QuizQuestion]):
    """Factory for linking a question to a quiz pool in tests."""

    class Meta:
        model = QuizQuestion

    quiz = factory.SubFactory(QuizFactory)
    question = factory.SubFactory(QuestionFactory)


class QuizAttemptFactory(_TypedFactory[QuizAttempt]):
    """Factory for creating in-progress QuizAttempt instances in tests."""

    class Meta:
        model = QuizAttempt

    quiz = factory.SubFactory(QuizFactory)
    user = factory.SubFactory(UserFactory)
    status = AttemptStatus.IN_PROGRESS
    total_questions = factory.LazyAttribute(lambda obj: obj.quiz.question_count)


class QuizAttemptQuestionFactory(_TypedFactory[QuizAttemptQuestion]):
    """Factory for creating QuizAttemptQuestion instances in tests."""

    class Meta:
        model = QuizAttemptQuestion

    attempt = factory.SubFactory(QuizAttemptFactory)
    question = factory.SubFactory(QuestionFactory)
    position = factory.Sequence(lambda n: n + 1)
    time_limit_seconds = factory.LazyAttribute(
        lambda obj: obj.question.time_limit_seconds
    )
    outcome = AttemptQuestionOutcome.PENDING


class QuizBookmarkFactory(_TypedFactory[QuizBookmark]):
    """Factory for creating QuizBookmark instances in tests."""

    class Meta:
        model = QuizBookmark

    user = factory.SubFactory(UserFactory)
    quiz = factory.SubFactory(QuizFactory, is_published=True)


def make_ready_question(
    *,
    choice_count: int = 4,
    active: bool = True,
    time_limit_seconds: int = 30,
    **question_kwargs: Any,
) -> Question:
    """Create a question with text choices where only the first is correct."""

    question = QuestionFactory(
        is_active=active,
        time_limit_seconds=time_limit_seconds,
        **question_kwargs,
    )
    for position in range(choice_count):
        TextChoiceFactory(
            question=question,
            text=f"Choice {position}",
            is_correct=position == 0,
            position=position,
        )
    return question


def make_published_quiz(
    *,
    question_count: int = 3,
    pool_size: int = 5,
    **quiz_kwargs: Any,
) -> Quiz:
    """Create a published quiz whose pool has ``pool_size`` ready questions."""

    if pool_size <= question_count:
        raise ValueError("pool_size must be greater than question_count.")

    quiz = QuizFactory(
        question_count=question_count,
        is_published=True,
        **quiz_kwargs,
    )
    for _ in range(pool_size):
        QuizQuestionFactory(quiz=quiz, question=make_ready_question())
    return quiz


class QuizGameFactory(_TypedFactory[QuizGame]):
    """Factory for creating an open lobby without players in tests."""

    class Meta:
        model = QuizGame

    quiz = factory.SubFactory(QuizFactory)
    host = factory.SubFactory(UserFactory)
    code = factory.Sequence(lambda n: f"T{n:05d}")
    status = GameStatus.LOBBY
    total_questions = factory.LazyAttribute(lambda obj: obj.quiz.question_count)


class QuizGamePlayerFactory(_TypedFactory[QuizGamePlayer]):
    """Factory for seating a player in a game in tests."""

    class Meta:
        model = QuizGamePlayer

    game = factory.SubFactory(QuizGameFactory)
    user = factory.SubFactory(UserFactory)
    seat = 1


def make_game_lobby(
    *, player_count: int = 2, quiz: Quiz | None = None, **game_kwargs: Any
) -> QuizGame:
    """Create a lobby of a published quiz. The host has seat 1."""

    game = QuizGameFactory(quiz=quiz or make_published_quiz(), **game_kwargs)
    QuizGamePlayerFactory(game=game, user=game.host, seat=1)
    for seat in range(2, player_count + 1):
        QuizGamePlayerFactory(game=game, seat=seat)
    return game


def make_game_playing(
    *,
    player_count: int = 2,
    quiz: Quiz | None = None,
    time_limit_seconds: int = 25,
    **game_kwargs: Any,
) -> QuizGame:
    """Create a game whose first question has been open for one second."""

    now = timezone.now()
    game = make_game_lobby(player_count=player_count, quiz=quiz, **game_kwargs)
    opens_at = now - timedelta(seconds=1)
    deadline_at = opens_at + timedelta(seconds=time_limit_seconds)
    game.status = GameStatus.PLAYING
    game.started_at = opens_at - timedelta(seconds=5)
    game.current_position = 1
    game.opens_at = opens_at
    game.deadline_at = deadline_at
    game.save()
    question_ids = list(
        game.quiz.quiz_questions.order_by("pk").values_list("question_id", flat=True)
    )[: game.total_questions]
    for player in game.players.all():
        attempt = QuizAttemptFactory(quiz=game.quiz, user=player.user, game=game)
        for position, question_id in enumerate(question_ids, start=1):
            is_open = position == 1
            QuizAttemptQuestion.objects.create(
                attempt=attempt,
                question_id=question_id,
                position=position,
                time_limit_seconds=time_limit_seconds,
                served_at=opens_at if is_open else None,
                deadline_at=deadline_at if is_open else None,
            )
    return game


def make_game_finished(*, player_count: int = 2, quiz: Quiz | None = None) -> QuizGame:
    """Create a finished game. Seat 1 has every answer right, the others none."""

    game = make_game_playing(player_count=player_count, quiz=quiz)
    now = timezone.now()
    for player in game.players.all():
        won = player.seat == 1
        attempt = QuizAttempt.objects.get(game=game, user=player.user)
        attempt.attempt_questions.update(
            outcome=AttemptQuestionOutcome.CORRECT
            if won
            else AttemptQuestionOutcome.TIMED_OUT
        )
        attempt.status = AttemptStatus.COMPLETED
        attempt.correct_count = game.total_questions if won else 0
        attempt.ended_at = now
        attempt.save()
        player.correct_count = attempt.correct_count
        player.answer_time_ms = 3000 if won else 25000 * game.total_questions
        player.place = 1 if won else 2
        player.save()
    game.status = GameStatus.FINISHED
    game.ended_at = now
    game.save()
    return game


def make_question_image(**fields: Any) -> dict[str, Any]:
    """Return the image fields of a question. Use the ``image_folders`` fixture."""

    return {
        "image": stored_image(kind="quiz_question"),
        "image_description": "A tower beside a river",
        "image_credit": "Photo: Ama Mensah",
        **fields,
    }


def make_image_question(**fields: Any) -> Question:
    """Create a question with a stored image. Use the ``image_folders`` fixture."""

    return QuestionFactory.create(**{**make_question_image(), **fields})


def make_image_choice(*, question: Question | None = None, **fields: Any) -> Choice:
    """Create a choice with a stored picture. Use the ``image_folders`` fixture."""

    return Choice.objects.create(
        question=question or QuestionFactory.create(),
        text=None,
        image=stored_image(kind="quiz_choice"),
        **fields,
    )
