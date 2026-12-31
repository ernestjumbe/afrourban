"""Model constraint and validation tests for quizzes."""

from __future__ import annotations

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError

from apps.quizzes.models import (
    AttemptStatus,
    Choice,
    Question,
    Quiz,
    QuizDifficulty,
    Tag,
    TagKind,
    TopicColour,
)
from apps.quizzes.tests.factories import (
    QuestionFactory,
    QuizAttemptFactory,
    QuizAttemptQuestionFactory,
    QuizFactory,
    QuizQuestionFactory,
    TagFactory,
    TextChoiceFactory,
    TopicFactory,
)
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

IMAGE_NAME = "quizzes/choices/test.png"


# --- Database constraints ---------------------------------------------------


@pytest.mark.usefixtures("no_tags")
def test_only_one_tag_can_be_the_default() -> None:
    TopicFactory(is_default=True)

    with pytest.raises(IntegrityError), transaction.atomic():
        TopicFactory(is_default=True)


@pytest.mark.usefixtures("no_tags")
def test_the_default_has_to_be_a_topic() -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        TagFactory(is_default=True)


@pytest.mark.parametrize("kind", [TagKind.OTHER, TagKind.PERIOD])
def test_only_topics_have_a_colour(kind: str) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        TagFactory(kind=kind, colour=TopicColour.MUSIC)

    assert TopicFactory(colour=TopicColour.MUSIC).pk is not None


def test_a_tag_from_the_previous_release_is_an_other_tag() -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO quizzes_tag (name, slug, created_at, updated_at) "
            "VALUES ('Old', 'old', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )

    tag = Tag.objects.get(slug="old")
    assert (tag.kind, tag.colour, tag.position, tag.is_default) == (
        "other",
        "",
        0,
        False,
    )


@pytest.mark.usefixtures("no_tags")
def test_tag_clean_explains_what_only_topics_can_have() -> None:
    tag = Tag(name="1800s", slug="x", kind=TagKind.PERIOD, colour=TopicColour.FOOD)
    tag.is_default = True

    with pytest.raises(ValidationError) as error:
        tag.full_clean()

    assert set(error.value.message_dict) == {"kind", "colour"}


@pytest.mark.parametrize("seconds", [4, 3601])
def test_question_time_limit_range_rejects_out_of_range(seconds: int) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        QuestionFactory(time_limit_seconds=seconds)


@pytest.mark.parametrize("seconds", [5, 3600])
def test_question_time_limit_range_accepts_bounds(seconds: int) -> None:
    question = QuestionFactory(time_limit_seconds=seconds)

    assert question.pk is not None


def test_choice_requires_text_or_image() -> None:
    question = QuestionFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        Choice.objects.create(question=question)

    with pytest.raises(IntegrityError), transaction.atomic():
        Choice.objects.create(question=question, text="")


def test_choice_rejects_text_and_image_together() -> None:
    question = QuestionFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        Choice.objects.create(question=question, text="Paris", image=IMAGE_NAME)


def test_choice_accepts_text_only_or_image_only() -> None:
    question = QuestionFactory()

    text_choice = Choice.objects.create(question=question, text="Paris")
    image_choice = Choice.objects.create(question=question, image=IMAGE_NAME)

    assert text_choice.pk is not None
    assert image_choice.pk is not None


def test_choice_allows_only_one_correct_per_question() -> None:
    question = QuestionFactory()
    TextChoiceFactory(question=question, is_correct=True)

    with pytest.raises(IntegrityError), transaction.atomic():
        TextChoiceFactory(question=question, is_correct=True)

    TextChoiceFactory(question=question, is_correct=False)
    other_question_choice = TextChoiceFactory(is_correct=True)
    assert other_question_choice.pk is not None


def test_quiz_question_count_minimum_is_two() -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        QuizFactory(question_count=1)

    assert QuizFactory(question_count=2).pk is not None


def test_quiz_question_link_is_unique() -> None:
    quiz = QuizFactory()
    question = QuestionFactory()
    QuizQuestionFactory(quiz=quiz, question=question)

    with pytest.raises(IntegrityError), transaction.atomic():
        QuizQuestionFactory(quiz=quiz, question=question)


def test_attempt_allows_one_in_progress_per_user_and_quiz() -> None:
    user = UserFactory()
    quiz = QuizFactory()
    QuizAttemptFactory(user=user, quiz=quiz)

    with pytest.raises(IntegrityError), transaction.atomic():
        QuizAttemptFactory(user=user, quiz=quiz)


def test_attempt_allows_finished_attempts_next_to_in_progress() -> None:
    user = UserFactory()
    quiz = QuizFactory()
    QuizAttemptFactory(user=user, quiz=quiz, status=AttemptStatus.ABANDONED)
    QuizAttemptFactory(user=user, quiz=quiz, status=AttemptStatus.COMPLETED)
    QuizAttemptFactory(user=user, quiz=quiz, status=AttemptStatus.COMPLETED)

    in_progress = QuizAttemptFactory(user=user, quiz=quiz)

    assert in_progress.status == AttemptStatus.IN_PROGRESS


def test_attempt_in_progress_is_allowed_for_different_user_or_quiz() -> None:
    user = UserFactory()
    quiz = QuizFactory()
    QuizAttemptFactory(user=user, quiz=quiz)

    assert QuizAttemptFactory(user=UserFactory(), quiz=quiz).pk is not None
    assert QuizAttemptFactory(user=user, quiz=QuizFactory()).pk is not None


def test_attempt_question_position_is_unique_per_attempt() -> None:
    attempt = QuizAttemptFactory()
    QuizAttemptQuestionFactory(attempt=attempt, position=1)

    with pytest.raises(IntegrityError), transaction.atomic():
        QuizAttemptQuestionFactory(attempt=attempt, position=1)


def test_attempt_question_question_is_unique_per_attempt() -> None:
    attempt = QuizAttemptFactory()
    question = QuestionFactory()
    QuizAttemptQuestionFactory(attempt=attempt, question=question, position=1)

    with pytest.raises(IntegrityError), transaction.atomic():
        QuizAttemptQuestionFactory(attempt=attempt, question=question, position=2)


def test_attempt_question_position_and_question_may_repeat_across_attempts() -> None:
    question = QuestionFactory()
    QuizAttemptQuestionFactory(question=question, position=1)

    other = QuizAttemptQuestionFactory(question=question, position=1)

    assert other.pk is not None


def test_tag_slug_is_unique() -> None:
    TagFactory(slug="history")

    with pytest.raises(IntegrityError), transaction.atomic():
        TagFactory(slug="history")


# --- clean() ----------------------------------------------------------------


def test_choice_clean_rejects_neither_text_nor_image() -> None:
    choice = Choice(question=QuestionFactory(), text=None)

    with pytest.raises(ValidationError):
        choice.clean()


def test_choice_clean_rejects_blank_text_without_image() -> None:
    choice = Choice(question=QuestionFactory(), text="   ")

    with pytest.raises(ValidationError):
        choice.clean()


def test_choice_clean_rejects_text_and_image_together() -> None:
    choice = Choice(question=QuestionFactory(), text="Paris", image=IMAGE_NAME)

    with pytest.raises(ValidationError):
        choice.clean()


def test_choice_clean_trims_text() -> None:
    choice = Choice(question=QuestionFactory(), text="  Paris  ")

    choice.clean()

    assert choice.text == "Paris"


def test_choice_clean_collapses_blank_text_to_none_when_image_present() -> None:
    choice = Choice(question=QuestionFactory(), text="   ", image=IMAGE_NAME)

    choice.clean()

    assert choice.text is None


def test_question_clean_trims_text() -> None:
    question = Question(text="  What is 2+2?  ", time_limit_seconds=30)

    question.clean()

    assert question.text == "What is 2+2?"


def test_question_clean_rejects_blank_text() -> None:
    question = Question(text="   ", time_limit_seconds=30)

    with pytest.raises(ValidationError) as exc_info:
        question.clean()

    assert "text" in exc_info.value.message_dict


@pytest.mark.parametrize("seconds", [4, 3601])
def test_question_clean_rejects_time_limit_out_of_range(seconds: int) -> None:
    question = Question(text="Valid?", time_limit_seconds=seconds)

    with pytest.raises(ValidationError) as exc_info:
        question.clean()

    assert "time_limit_seconds" in exc_info.value.message_dict


@pytest.mark.parametrize("seconds", [5, 3600])
def test_question_clean_accepts_time_limit_bounds(seconds: int) -> None:
    Question(text="Valid?", time_limit_seconds=seconds).clean()


def test_quiz_clean_trims_title() -> None:
    quiz = Quiz(title="  History  ", difficulty=QuizDifficulty.EASY, question_count=2)

    quiz.clean()

    assert quiz.title == "History"


def test_quiz_clean_rejects_blank_title() -> None:
    quiz = Quiz(title="   ", difficulty=QuizDifficulty.EASY, question_count=2)

    with pytest.raises(ValidationError) as exc_info:
        quiz.clean()

    assert "title" in exc_info.value.message_dict


@pytest.mark.parametrize("count", [0, 1])
def test_quiz_clean_rejects_question_count_below_two(count: int) -> None:
    quiz = Quiz(title="History", difficulty=QuizDifficulty.EASY, question_count=count)

    with pytest.raises(ValidationError) as exc_info:
        quiz.clean()

    assert "question_count" in exc_info.value.message_dict


def test_tag_clean_trims_name() -> None:
    tag = Tag(name="  Music  ", slug="music")

    tag.clean()

    assert tag.name == "Music"


def test_tag_clean_rejects_blank_name() -> None:
    tag = Tag(name="   ", slug="blank")

    with pytest.raises(ValidationError) as exc_info:
        tag.clean()

    assert "name" in exc_info.value.message_dict


# --- Relationships and ordering ---------------------------------------------


def test_deleting_quiz_with_attempt_is_protected() -> None:
    attempt = QuizAttemptFactory()

    with pytest.raises(ProtectedError), transaction.atomic():
        attempt.quiz.delete()


def test_deleting_question_used_in_attempt_is_protected() -> None:
    attempt_question = QuizAttemptQuestionFactory()

    with pytest.raises(ProtectedError), transaction.atomic():
        attempt_question.question.delete()


def test_choices_are_ordered_by_position_then_id() -> None:
    question = QuestionFactory()
    third = TextChoiceFactory(question=question, position=2)
    first = TextChoiceFactory(question=question, position=0)
    second_a = TextChoiceFactory(question=question, position=1)
    second_b = TextChoiceFactory(question=question, position=1)

    assert list(question.choices.all()) == [first, second_a, second_b, third]


# --- Question images --------------------------------------------------------


@pytest.mark.parametrize("description", [None, ""])
def test_the_database_refuses_an_image_without_a_description(description) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        QuestionFactory(image=IMAGE_NAME, image_description=description)


@pytest.mark.parametrize("image", [None, ""])
def test_a_question_without_an_image_needs_no_description(image) -> None:
    question = QuestionFactory(image=image)
    question.full_clean()
    assert not question.image


@pytest.mark.parametrize("description", [None, "", "   "])
def test_question_clean_asks_for_a_description(description) -> None:
    question = QuestionFactory.build(image=IMAGE_NAME, image_description=description)
    with pytest.raises(ValidationError) as error:
        question.full_clean()
    assert error.value.message_dict == {"image_description": ["Describe the image."]}


@pytest.mark.parametrize("field", ["image_description", "image_credit"])
def test_question_clean_refuses_image_texts_without_an_image(field) -> None:
    question = QuestionFactory.build(**{field: "Words"})
    with pytest.raises(ValidationError) as error:
        question.full_clean()
    assert error.value.message_dict == {field: ["Add an image, or leave this empty."]}


def test_question_clean_trims_the_image_texts() -> None:
    question = QuestionFactory.build(
        image=IMAGE_NAME, image_description=" A tower ", image_credit="  "
    )
    question.full_clean()
    assert (question.image_description, question.image_credit) == ("A tower", None)
