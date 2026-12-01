"""Test factories and helpers for quizzes."""

from __future__ import annotations

import base64
from typing import TYPE_CHECKING, Any, Generic, TypeVar

import factory
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.quizzes.models import (
    AttemptQuestionOutcome,
    AttemptStatus,
    Choice,
    Question,
    Quiz,
    QuizAttempt,
    QuizAttemptQuestion,
    QuizDifficulty,
    QuizQuestion,
    Tag,
)
from apps.users.tests.factories import UserFactory

_PNG_1X1_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+c4Z8AAAAASUVORK5CYII="
)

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


def choice_uploaded_image(
    *,
    name: str = "choice.png",
    content_type: str = "image/png",
) -> SimpleUploadedFile:
    """Create a minimal valid uploaded choice image for tests."""

    return SimpleUploadedFile(
        name=name,
        content=_PNG_1X1_BYTES,
        content_type=content_type,
    )
