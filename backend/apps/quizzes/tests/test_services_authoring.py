"""Service tests for quiz authoring (FR-1 to FR-17)."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from rest_framework.exceptions import ValidationError

from apps.images.models import ImageDeletion
from apps.images.tests.factories import ready_upload
from apps.quizzes.exceptions import Conflict
from apps.places.tests.factories import make_country
from apps.quizzes.models import Choice, Question, Quiz, QuizQuestion, Tag
from apps.quizzes.services import (
    choice_create,
    choice_delete,
    choice_update,
    default_topic_get,
    question_activate,
    question_create,
    question_deactivate,
    question_delete,
    question_update,
    quiz_create,
    quiz_delete,
    quiz_publish,
    quiz_question_detach,
    quiz_questions_attach,
    quiz_unpublish,
    quiz_update,
    tag_create,
    tag_delete,
    tag_update,
)
from apps.quizzes.tests.factories import (
    QuestionFactory,
    QuizAttemptFactory,
    QuizAttemptQuestionFactory,
    QuizFactory,
    QuizQuestionFactory,
    TagFactory,
    TopicFactory,
    TextChoiceFactory,
    make_image_choice,
    make_image_question,
    make_published_quiz,
    make_ready_question,
)
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    settings.MEDIA_URL = "/media/"
    return tmp_path


def _listed() -> list[str]:
    return list(ImageDeletion.objects.values_list("file_name", flat=True))


def _stored_files(media_root) -> list[str]:
    return sorted(name for _root, _dirs, names in os.walk(media_root) for name in names)


def _error_code(exc: pytest.ExceptionInfo) -> str:
    return exc.value.get_codes()


def _quiz_with_pool(*, pool_size: int, question_count: int = 2, **kwargs) -> Quiz:
    quiz = QuizFactory(question_count=question_count, **kwargs)
    for _ in range(pool_size):
        QuizQuestionFactory(quiz=quiz, question=make_ready_question())
    return quiz


# FR-1 / FR-2: tags


def test_tag_create_trims_name_and_generates_slug():
    tag = tag_create(name="  West African Music  ")

    assert tag.name == "West African Music"
    assert tag.slug == "west-african-music"


def test_tag_create_truncates_slug_to_max_length():
    tag = tag_create(name="a" * Tag.NAME_MAX_LENGTH)

    assert len(tag.slug) <= Tag.SLUG_MAX_LENGTH


def test_tag_create_rejects_duplicate_slug_on_name():
    tag_create(name="Food & Drink")

    with pytest.raises(ValidationError) as exc:
        tag_create(name="food drink")

    assert "name" in exc.value.detail


@pytest.mark.usefixtures("no_tags")
@pytest.mark.parametrize("name", ["   ", "!!!", "x" * (Tag.NAME_MAX_LENGTH + 1)])
def test_tag_create_rejects_blank_symbol_only_or_too_long_name(name):
    with pytest.raises(ValidationError) as exc:
        tag_create(name=name)

    assert "name" in exc.value.detail
    assert Tag.objects.count() == 0


def test_tag_update_regenerates_slug():
    tag = tag_create(name="Old")

    tag_update(tag=tag, name="New Name")

    tag.refresh_from_db()
    assert (tag.name, tag.slug) == ("New Name", "new-name")


def test_tag_update_allows_name_change_that_keeps_own_slug():
    tag = tag_create(name="Food")

    tag_update(tag=tag, name="food!")

    tag.refresh_from_db()
    assert (tag.name, tag.slug) == ("food!", "food")


def test_tag_update_rejects_slug_of_another_tag():
    tag_create(name="Taken")
    tag = tag_create(name="Free")

    with pytest.raises(ValidationError) as exc:
        tag_update(tag=tag, name="taken")

    assert "name" in exc.value.detail
    tag.refresh_from_db()
    assert tag.slug == "free"


def test_tags_can_be_shared_by_questions_and_quizzes(django_user_model):
    actor = StaffUserFactory()
    tags = [TagFactory(), TagFactory()]
    ids = [tag.pk for tag in tags]

    question = question_create(
        actor=actor, text="Q?", time_limit_seconds=30, tag_ids=ids
    )
    quiz = quiz_create(
        actor=actor, title="T", difficulty="easy", question_count=2, tag_ids=ids[:1]
    )

    assert set(question.tags.all()) == set(tags)
    assert list(quiz.tags.all()) == tags[:1]


# FR-3: tag deletion


def test_tag_delete_removes_links_but_keeps_quizzes_and_questions():
    tag = TagFactory()
    question = QuestionFactory()
    quiz = QuizFactory()
    question.tags.add(tag)
    quiz.tags.add(tag)

    tag_delete(tag=tag)

    assert not Tag.objects.filter(pk=tag.pk).exists()
    assert Question.objects.filter(pk=question.pk).exists()
    assert Quiz.objects.filter(pk=quiz.pk).exists()
    assert question.tags.count() == 0
    assert quiz.tags.count() == 0


# FR-4: questions


def test_question_create_is_inactive_with_creator_tags_and_trimmed_text():
    actor = StaffUserFactory()
    tag = TagFactory()

    question = question_create(
        actor=actor,
        text="  Capital of Ghana?  ",
        time_limit_seconds=20,
        tag_ids=[tag.pk],
    )

    assert question.is_active is False
    assert question.created_by == actor
    assert question.text == "Capital of Ghana?"
    assert list(question.tags.all()) == [tag]


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [
        ({"text": "   ", "time_limit_seconds": 30}, "text"),
        ({"text": "Q?", "time_limit_seconds": 4}, "time_limit_seconds"),
        ({"text": "Q?", "time_limit_seconds": 3601}, "time_limit_seconds"),
        ({"text": "x" * 1001, "time_limit_seconds": 30}, "text"),
        ({"text": "Q?", "time_limit_seconds": 30, "tag_ids": [999999]}, "tag_ids"),
    ],
)
def test_question_create_rejects_invalid_input(kwargs, field):
    with pytest.raises(ValidationError) as exc:
        question_create(actor=StaffUserFactory(), **kwargs)

    assert field in exc.value.detail
    assert Question.objects.count() == 0


def test_question_update_changes_only_supplied_fields_and_replaces_tags():
    old_tag, new_tag = TagFactory(), TagFactory()
    question = QuestionFactory(text="Old?", time_limit_seconds=30)
    question.tags.add(old_tag)

    question_update(question=question, text=" New? ", tag_ids=[new_tag.pk])

    question.refresh_from_db()
    assert question.text == "New?"
    assert question.time_limit_seconds == 30
    assert list(question.tags.all()) == [new_tag]


def test_question_update_leaves_tags_when_not_supplied_and_rejects_bad_values():
    tag = TagFactory()
    question = QuestionFactory()
    question.tags.add(tag)

    question_update(question=question, time_limit_seconds=60)
    assert list(question.tags.all()) == [tag]

    with pytest.raises(ValidationError) as exc:
        question_update(question=question, time_limit_seconds=1)
    assert "time_limit_seconds" in exc.value.detail

    with pytest.raises(ValidationError) as exc:
        question_update(question=question, tag_ids=[999999])
    assert "tag_ids" in exc.value.detail
    assert list(question.tags.all()) == [tag]


def test_question_create_defaults_difficulty_and_review_notes_to_none():
    question = question_create(
        actor=StaffUserFactory(), text="Why?", time_limit_seconds=30
    )

    question.refresh_from_db()
    assert question.difficulty is None
    assert question.review_notes is None


def test_question_create_sets_difficulty_and_trimmed_review_notes():
    question = question_create(
        actor=StaffUserFactory(),
        text="Why?",
        time_limit_seconds=30,
        difficulty="difficult",
        review_notes="  Source: archive.  ",
    )

    question.refresh_from_db()
    assert question.difficulty == "difficult"
    assert question.review_notes == "Source: archive."


def test_question_create_turns_blank_difficulty_and_review_notes_into_none():
    question = question_create(
        actor=StaffUserFactory(),
        text="Why?",
        time_limit_seconds=30,
        difficulty="",
        review_notes="   ",
    )

    question.refresh_from_db()
    assert question.difficulty is None
    assert question.review_notes is None


def test_question_update_changes_keeps_and_clears_difficulty_and_review_notes():
    question = QuestionFactory(difficulty="easy", review_notes="Old note")

    question_update(question=question, text="New?")
    question.refresh_from_db()
    assert question.difficulty == "easy"
    assert question.review_notes == "Old note"

    question_update(
        question=question, difficulty="intermediate", review_notes="New note"
    )
    question.refresh_from_db()
    assert question.difficulty == "intermediate"
    assert question.review_notes == "New note"

    question_update(question=question, difficulty=None)
    question.refresh_from_db()
    assert question.difficulty is None
    assert question.review_notes == "New note"

    question_update(question=question, review_notes=None)
    question.refresh_from_db()
    assert question.review_notes is None


def test_question_update_turns_blank_review_notes_into_none():
    question = QuestionFactory(review_notes="Old note")

    question_update(question=question, review_notes="  ")

    question.refresh_from_db()
    assert question.review_notes is None


def test_question_difficulty_rejects_unknown_level():
    with pytest.raises(ValidationError) as create_exc:
        question_create(
            actor=StaffUserFactory(),
            text="Why?",
            time_limit_seconds=30,
            difficulty="impossible",
        )
    assert set(create_exc.value.detail) == {"difficulty"}
    assert not Question.objects.exists()

    question = QuestionFactory(difficulty="easy")
    with pytest.raises(ValidationError) as update_exc:
        question_update(question=question, difficulty="impossible")
    assert set(update_exc.value.detail) == {"difficulty"}
    question.refresh_from_db()
    assert question.difficulty == "easy"


def test_question_review_notes_are_limited_to_4000_characters():
    actor = StaffUserFactory()
    question = question_create(
        actor=actor, text="Why?", time_limit_seconds=30, review_notes="x" * 4000
    )
    question.refresh_from_db()
    assert question.review_notes == "x" * 4000

    with pytest.raises(ValidationError) as create_exc:
        question_create(
            actor=actor, text="Why?", time_limit_seconds=30, review_notes="x" * 4001
        )
    assert set(create_exc.value.detail) == {"review_notes"}
    assert Question.objects.count() == 1

    with pytest.raises(ValidationError) as update_exc:
        question_update(question=question, review_notes="y" * 4001)
    assert set(update_exc.value.detail) == {"review_notes"}
    question.refresh_from_db()
    assert question.review_notes == "x" * 4000


# FR-5 / FR-6: choices and images


def test_choice_create_text_is_trimmed():
    question = QuestionFactory()

    choice = choice_create(question=question, text="  Accra  ", position=2)

    assert (choice.text, choice.position, choice.is_correct) == ("Accra", 2, False)
    assert not choice.image


@pytest.mark.parametrize("text", [None, "   "])
def test_choice_create_rejects_neither_text_nor_image(text):
    question = QuestionFactory()

    with pytest.raises(ValidationError):
        choice_create(question=question, text=text)

    assert question.choices.count() == 0


def test_choice_create_rejects_both_text_and_image(media_root):
    question = QuestionFactory()

    with pytest.raises(ValidationError):
        choice_create(question=question, text="A", image_upload_id=uuid4())

    assert question.choices.count() == 0
    assert _stored_files(media_root) == []


def test_choice_create_rejects_text_over_255_characters():
    with pytest.raises(ValidationError) as exc:
        choice_create(question=QuestionFactory(), text="x" * 256)

    assert "text" in exc.value.detail


def test_choice_create_uses_an_upload(media_root):
    actor = UserFactory()
    upload = ready_upload(owner=actor, kind="quiz_choice")

    choice = choice_create(
        question=QuestionFactory(), actor=actor, image_upload_id=upload.pk
    )

    choice.refresh_from_db()
    assert choice.text is None
    assert choice.image.name == upload.file_name


def test_an_upload_stays_usable_when_the_choice_is_not_saved(media_root):
    actor = UserFactory()
    upload = ready_upload(owner=actor, kind="quiz_choice")
    question = QuestionFactory()

    with pytest.raises(ValidationError):
        choice_create(
            question=question, actor=actor, image_upload_id=upload.pk, position=-1
        )
    choice = choice_create(question=question, text="A")
    with pytest.raises(ValidationError):
        choice_update(
            actor=actor, choice=choice, image_upload_id=upload.pk, position=-1
        )

    upload.refresh_from_db()
    assert upload.status == "ready"
    assert Choice.objects.get().text == "A"


def test_choice_update_text_clears_and_lists_the_image(media_root):
    choice = make_image_choice()

    choice_update(actor=None, choice=choice, text="  Now text ")

    choice.refresh_from_db()
    assert choice.text == "Now text"
    assert not choice.image
    assert len(_listed()) == 1


def test_choice_update_image_clears_text(media_root):
    actor = UserFactory()
    upload = ready_upload(owner=actor, kind="quiz_choice")
    choice = choice_create(question=QuestionFactory(), text="Text")

    choice_update(actor=actor, choice=choice, image_upload_id=upload.pk)

    choice.refresh_from_db()
    assert choice.text is None
    assert choice.image.name == upload.file_name


def test_choice_update_removing_only_content_is_rejected(media_root):
    choice = make_image_choice()

    with pytest.raises(ValidationError):
        choice_update(actor=None, choice=choice, image_upload_id=None)

    assert _listed() == []
    assert Choice.objects.get(pk=choice.pk).image


def test_choice_update_removing_image_with_text_succeeds(media_root):
    choice = make_image_choice()

    choice_update(actor=None, choice=choice, image_upload_id=None, text="Replacement")

    choice.refresh_from_db()
    assert choice.text == "Replacement" and not choice.image
    assert len(_listed()) == 1


def test_choice_update_position_and_blank_text_rejected():
    choice = choice_create(question=QuestionFactory(), text="A")

    choice_update(actor=None, choice=choice, position=5)
    assert Choice.objects.get(pk=choice.pk).position == 5

    with pytest.raises(ValidationError):
        choice_update(actor=None, choice=choice, text="  ")
    assert Choice.objects.get(pk=choice.pk).text == "A"


def test_choice_delete_removes_row_and_lists_the_image(media_root):
    choice = make_image_choice()

    choice_delete(choice=choice)

    assert not Choice.objects.filter(pk=choice.pk).exists()
    assert len(_listed()) == 1


# FR-7: single correct choice


def test_choice_create_correct_unmarks_previous_correct_choice():
    question = QuestionFactory()
    first = choice_create(question=question, text="A", is_correct=True)

    second = choice_create(question=question, text="B", is_correct=True)

    first.refresh_from_db()
    assert first.is_correct is False
    assert second.is_correct is True


def test_choice_update_marking_correct_unmarks_previous_correct_choice():
    question = QuestionFactory()
    first = choice_create(question=question, text="A", is_correct=True)
    second = choice_create(question=question, text="B")

    choice_update(actor=None, choice=second, is_correct=True)

    first.refresh_from_db()
    assert (first.is_correct, Choice.objects.get(pk=second.pk).is_correct) == (
        False,
        True,
    )


def test_failed_correct_switch_keeps_previous_correct_choice():
    question = QuestionFactory()
    first = choice_create(question=question, text="A", is_correct=True)
    second = choice_create(question=question, text="B")

    with pytest.raises(ValidationError):
        choice_update(actor=None, choice=second, is_correct=True, text="x" * 256)

    first.refresh_from_db()
    assert first.is_correct is True


# FR-8 / FR-9: activation and keeping an active question valid


def test_question_activate_with_two_choices_and_one_correct():
    question = make_ready_question(choice_count=2, active=False)

    question_activate(question=question)

    question.refresh_from_db()
    assert question.is_active is True


@pytest.mark.parametrize(
    ("choices", "correct"),
    [(0, 0), (1, 1), (2, 0), (3, 0)],
)
def test_question_activate_rejects_unready_question(choices, correct):
    question = QuestionFactory()
    for position in range(choices):
        TextChoiceFactory(
            question=question, position=position, is_correct=position < correct
        )

    with pytest.raises(ValidationError) as exc:
        question_activate(question=question)

    assert exc.value.detail[0].code == "question_not_ready"
    question.refresh_from_db()
    assert question.is_active is False


def test_active_question_accepts_changes_that_keep_it_valid():
    question = make_ready_question(choice_count=3)
    correct = question.choices.get(is_correct=True)
    other = question.choices.filter(is_correct=False).first()

    choice_create(question=question, text="Extra")
    choice_update(actor=None, choice=other, is_correct=True)
    choice_delete(choice=correct)

    assert question.choices.filter(is_correct=True).count() == 1
    assert question.choices.count() == 3


def test_active_question_rejects_deleting_the_correct_choice():
    question = make_ready_question(choice_count=3)
    correct = question.choices.get(is_correct=True)

    with pytest.raises(ValidationError) as exc:
        choice_delete(choice=correct)

    assert exc.value.detail[0].code == "question_not_ready"
    assert question.choices.count() == 3


def test_active_question_rejects_deleting_down_to_one_choice():
    question = make_ready_question(choice_count=2)
    wrong = question.choices.get(is_correct=False)

    with pytest.raises(ValidationError) as exc:
        choice_delete(choice=wrong)

    assert exc.value.detail[0].code == "question_not_ready"
    assert Choice.objects.filter(pk=wrong.pk).exists()


def test_active_question_rejects_unmarking_the_only_correct_choice():
    question = make_ready_question(choice_count=2)
    correct = question.choices.get(is_correct=True)

    with pytest.raises(ValidationError) as exc:
        choice_update(actor=None, choice=correct, is_correct=False)

    assert exc.value.detail[0].code == "question_not_ready"
    assert Choice.objects.get(pk=correct.pk).is_correct is True


def test_inactive_question_allows_any_choice_change():
    question = make_ready_question(choice_count=2, active=False)

    choice_delete(choice=question.choices.get(is_correct=True))

    assert question.choices.count() == 1


# FR-10: deactivation


def test_question_deactivate_when_not_in_published_quiz():
    question = make_ready_question()
    QuizQuestionFactory(quiz=QuizFactory(is_published=False), question=question)

    question_deactivate(question=question)

    question.refresh_from_db()
    assert question.is_active is False


def test_question_deactivate_rejected_in_published_quiz():
    question = make_ready_question()
    QuizQuestionFactory(quiz=QuizFactory(is_published=True), question=question)

    with pytest.raises(Conflict) as exc:
        question_deactivate(question=question)

    assert exc.value.status_code == 409
    assert exc.value.get_codes() == "question_in_published_quiz"
    question.refresh_from_db()
    assert question.is_active is True


# FR-11: deleting questions and choices


def test_question_delete_removes_choices_and_lists_their_images(media_root):
    question = QuestionFactory()
    make_image_choice(question=question)
    choice_create(question=question, text="B")

    question_delete(question=question)

    assert not Question.objects.filter(pk=question.pk).exists()
    assert Choice.objects.count() == 0
    assert len(_listed()) == 1


def test_question_delete_allowed_in_unpublished_quiz():
    question = QuestionFactory()
    QuizQuestionFactory(quiz=QuizFactory(is_published=False), question=question)

    question_delete(question=question)

    assert QuizQuestion.objects.count() == 0


def test_question_delete_rejected_in_published_quiz():
    question = QuestionFactory()
    QuizQuestionFactory(quiz=QuizFactory(is_published=True), question=question)

    with pytest.raises(Conflict) as exc:
        question_delete(question=question)

    assert exc.value.get_codes() == "question_in_published_quiz"
    assert Question.objects.filter(pk=question.pk).exists()


def test_question_delete_rejected_when_used_in_an_attempt():
    question = QuestionFactory()
    QuizAttemptQuestionFactory(question=question)

    with pytest.raises(Conflict) as exc:
        question_delete(question=question)

    assert exc.value.get_codes() == "in_use"
    assert Question.objects.filter(pk=question.pk).exists()


def test_choice_delete_rejected_when_selected_in_an_attempt(media_root):
    question = make_ready_question(choice_count=3, active=False)
    selected = question.choices.get(is_correct=False, position=1)
    QuizAttemptQuestionFactory(question=question, selected_choice=selected)

    with pytest.raises(Conflict) as exc:
        choice_delete(choice=selected)

    assert exc.value.get_codes() == "in_use"
    assert Choice.objects.filter(pk=selected.pk).exists()


# FR-12: quiz creation and update


def test_quiz_create_is_unpublished_with_creator_and_tags():
    actor = StaffUserFactory()
    tag = TagFactory()

    quiz = quiz_create(
        actor=actor,
        title="  Culture  ",
        difficulty="intermediate",
        question_count=2,
        tag_ids=[tag.pk],
    )

    assert quiz.is_published is False
    assert quiz.created_by == actor
    assert quiz.title == "Culture"
    assert list(quiz.tags.all()) == [tag]


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [
        ({"title": "  "}, "title"),
        ({"title": "x" * 256}, "title"),
        ({"difficulty": "impossible"}, "difficulty"),
        ({"question_count": 1}, "question_count"),
        ({"tag_ids": [999999]}, "tag_ids"),
    ],
)
def test_quiz_create_rejects_invalid_input(kwargs, field):
    params = {"title": "T", "difficulty": "easy", "question_count": 2, **kwargs}

    with pytest.raises(ValidationError) as exc:
        quiz_create(actor=StaffUserFactory(), **params)

    assert field in exc.value.detail
    assert Quiz.objects.count() == 0


def test_quiz_update_changes_supplied_fields_and_tags_when_unpublished():
    tag = TagFactory()
    quiz = QuizFactory(title="Old", difficulty="easy", question_count=3)

    quiz_update(
        quiz=quiz,
        title=" New ",
        difficulty="difficult",
        question_count=4,
        tag_ids=[tag.pk],
    )

    quiz.refresh_from_db()
    assert (quiz.title, quiz.difficulty, quiz.question_count) == ("New", "difficult", 4)
    assert list(quiz.tags.all()) == [tag]


def test_quiz_update_rejects_invalid_values():
    quiz = QuizFactory(question_count=3)

    with pytest.raises(ValidationError) as exc:
        quiz_update(quiz=quiz, question_count=1)

    assert "question_count" in exc.value.detail
    quiz.refresh_from_db()
    assert quiz.question_count == 3


# FR-13: attaching and detaching


def test_attach_questions_is_idempotent_and_allows_inactive_questions():
    quiz = QuizFactory()
    active, inactive = make_ready_question(), QuestionFactory()
    QuizQuestionFactory(quiz=quiz, question=active)

    quiz_questions_attach(quiz=quiz, question_ids=[active.pk, inactive.pk, inactive.pk])

    assert set(quiz.questions.all()) == {active, inactive}
    assert QuizQuestion.objects.filter(quiz=quiz).count() == 2


def test_attach_rejects_unknown_question_ids_and_attaches_nothing():
    quiz = QuizFactory()
    question = QuestionFactory()

    with pytest.raises(ValidationError) as exc:
        quiz_questions_attach(quiz=quiz, question_ids=[question.pk, 999999])

    assert "question_ids" in exc.value.detail
    assert quiz.questions.count() == 0


def test_detach_removes_the_link_only():
    quiz = QuizFactory()
    question = QuestionFactory()
    QuizQuestionFactory(quiz=quiz, question=question)

    quiz_question_detach(quiz=quiz, question_id=question.pk)

    assert quiz.questions.count() == 0
    assert Question.objects.filter(pk=question.pk).exists()


def test_detach_of_unattached_question_raises_does_not_exist():
    with pytest.raises(QuizQuestion.DoesNotExist):
        quiz_question_detach(quiz=QuizFactory(), question_id=QuestionFactory().pk)


# FR-14: publishing


def test_publish_requires_pool_strictly_larger_than_question_count():
    quiz = _quiz_with_pool(pool_size=3, question_count=2)

    quiz_publish(quiz=quiz)

    quiz.refresh_from_db()
    assert quiz.is_published is True


@pytest.mark.parametrize("pool_size", [0, 2])
def test_publish_rejected_when_pool_not_larger_than_question_count(pool_size):
    quiz = _quiz_with_pool(pool_size=pool_size, question_count=2)

    with pytest.raises(ValidationError) as exc:
        quiz_publish(quiz=quiz)

    assert exc.value.detail[0].code == "quiz_pool_too_small"
    quiz.refresh_from_db()
    assert quiz.is_published is False


def test_publish_ignores_inactive_questions_in_the_pool():
    quiz = _quiz_with_pool(pool_size=2, question_count=2)
    QuizQuestionFactory(quiz=quiz, question=QuestionFactory(is_active=False))

    with pytest.raises(ValidationError) as exc:
        quiz_publish(quiz=quiz)

    assert exc.value.detail[0].code == "quiz_pool_too_small"


def test_publish_of_published_quiz_is_idempotent():
    quiz = make_published_quiz()

    assert quiz_publish(quiz=quiz).is_published is True


# FR-15: frozen structure


def test_published_quiz_rejects_question_count_change_attach_and_detach():
    quiz = make_published_quiz(question_count=3, pool_size=5)
    attached = quiz.questions.first()
    extra = QuestionFactory()

    for call in (
        lambda: quiz_update(quiz=quiz, question_count=4),
        lambda: quiz_questions_attach(quiz=quiz, question_ids=[extra.pk]),
        lambda: quiz_question_detach(quiz=quiz, question_id=attached.pk),
    ):
        with pytest.raises(Conflict) as exc:
            call()
        assert exc.value.status_code == 409
        assert exc.value.get_codes() == "quiz_structure_frozen"

    quiz.refresh_from_db()
    assert quiz.question_count == 3
    assert quiz.questions.count() == 5


def test_published_quiz_allows_title_difficulty_tags_and_same_question_count():
    quiz = make_published_quiz(question_count=3, pool_size=5)
    tag = TopicFactory()

    quiz_update(
        quiz=quiz,
        title="Renamed",
        difficulty="difficult",
        question_count=3,
        tag_ids=[tag.pk],
    )

    quiz.refresh_from_db()
    assert (quiz.title, quiz.difficulty, quiz.is_published) == (
        "Renamed",
        "difficult",
        True,
    )
    assert list(quiz.tags.all()) == [tag]


# FR-16: unpublishing


def test_unpublish_published_quiz_and_unfreeze_structure():
    quiz = make_published_quiz()

    quiz_unpublish(quiz=quiz)

    quiz.refresh_from_db()
    assert quiz.is_published is False
    quiz_update(quiz=quiz, question_count=2)


def test_unpublish_unpublished_quiz_is_allowed():
    quiz = QuizFactory()

    assert quiz_unpublish(quiz=quiz).is_published is False


def test_unpublish_does_not_touch_in_progress_attempts():
    quiz = make_published_quiz()
    attempt = QuizAttemptFactory(quiz=quiz)

    quiz_unpublish(quiz=quiz)

    attempt.refresh_from_db()
    assert attempt.status == "in_progress"


# FR-17: deleting quizzes


def test_quiz_delete_removes_quiz_links_but_not_questions():
    quiz = _quiz_with_pool(pool_size=2)
    question_ids = list(quiz.questions.values_list("pk", flat=True))

    quiz_delete(quiz=quiz)

    assert not Quiz.objects.filter(pk=quiz.pk).exists()
    assert Question.objects.filter(pk__in=question_ids).count() == 2


def test_quiz_delete_rejected_when_attempts_exist():
    quiz = QuizFactory()
    QuizAttemptFactory(quiz=quiz)

    with pytest.raises(Conflict) as exc:
        quiz_delete(quiz=quiz)

    assert exc.value.status_code == 409
    assert exc.value.get_codes() == "in_use"
    assert Quiz.objects.filter(pk=quiz.pk).exists()


# Topics and the default topic


def _tag_names(quiz: Quiz) -> list[str]:
    return sorted(quiz.tags.values_list("name", flat=True))


def test_publishing_without_a_topic_gives_the_default_one():
    quiz = _quiz_with_pool(pool_size=3)
    quiz.tags.add(TagFactory(name="Football"))

    quiz_publish(quiz=quiz)

    assert _tag_names(quiz) == ["Football", "General"]


def test_publishing_with_a_topic_adds_nothing():
    quiz = _quiz_with_pool(pool_size=3)
    quiz.tags.add(TopicFactory(name="Music"))

    quiz_publish(quiz=quiz)

    assert _tag_names(quiz) == ["Music"]


def test_a_published_quiz_that_loses_its_last_topic_gets_the_default_one():
    for lose in (
        lambda quiz, topic: tag_delete(tag=topic),
        lambda quiz, topic: tag_update(tag=topic, kind="other"),
        lambda quiz, topic: quiz_update(quiz=quiz, tag_ids=[]),
    ):
        topic = TopicFactory()
        quiz = make_published_quiz()
        quiz.tags.add(topic)

        lose(quiz, topic)

        assert "General" in _tag_names(quiz)


def test_a_published_quiz_that_keeps_a_topic_does_not_get_the_default_one():
    lost, kept = TopicFactory(name="Lost"), TopicFactory(name="Kept")
    quiz = make_published_quiz()
    quiz.tags.set([lost, kept])

    tag_delete(tag=lost)

    assert _tag_names(quiz) == ["Kept"]


def test_an_unpublished_quiz_gets_no_default_topic():
    topic = TopicFactory()
    quiz = _quiz_with_pool(pool_size=3)
    quiz.tags.add(topic)

    tag_delete(tag=topic)
    quiz_update(quiz=quiz, title="Still a draft")

    assert _tag_names(quiz) == []


def test_the_default_topic_stays_when_another_is_added():
    quiz = make_published_quiz()
    music = TopicFactory(name="Music")

    quiz_update(quiz=quiz, tag_ids=[default_topic_get().pk, music.pk])

    assert _tag_names(quiz) == ["General", "Music"]


@pytest.mark.usefixtures("no_tags")
def test_the_default_topic_is_created_when_it_is_missing():
    quiz = _quiz_with_pool(pool_size=3)

    quiz_publish(quiz=quiz)

    topic = Tag.objects.get()
    assert (topic.name, topic.kind, topic.colour, topic.is_default) == (
        "General",
        "topic",
        "",
        True,
    )


@pytest.mark.usefixtures("no_tags")
def test_an_ordinary_tag_with_the_slug_becomes_the_default_topic():
    tag = TagFactory(name="general", slug="general")

    assert default_topic_get() == tag
    tag.refresh_from_db()
    assert (tag.name, tag.kind, tag.is_default) == ("general", "topic", True)


def test_the_default_topic_cannot_be_deleted_or_changed_to_another_kind():
    topic = default_topic_get()

    with pytest.raises(Conflict) as deleted:
        tag_delete(tag=topic)
    with pytest.raises(Conflict) as changed:
        tag_update(tag=topic, kind="other")

    assert _error_code(deleted) == _error_code(changed) == "default_topic"
    assert tag_update(tag=topic, name="Everything").is_default


def test_a_tag_that_stops_being_a_topic_loses_its_colour():
    tag = tag_create(name="Sport", kind="topic", colour="style")

    tag_update(tag=tag, kind="other")

    tag.refresh_from_db()
    assert (tag.kind, tag.colour, tag.name) == ("other", "", "Sport")


def test_places_are_set_only_when_they_are_sent():
    make_country("GH")
    quiz = _quiz_with_pool(pool_size=3)

    quiz_update(quiz=quiz, country_codes=["GH", "GH"])
    quiz_update(quiz=quiz, title="Other")
    assert [country.code for country in quiz.countries.all()] == ["GH"]

    with pytest.raises(ValidationError) as error:
        quiz_update(quiz=quiz, country_codes=["GH", "ZZ"])
    assert isinstance(error.value.detail, dict)
    assert "country_codes" in error.value.detail

    quiz_update(quiz=quiz, country_codes=[])
    assert not quiz.countries.exists()


# Question images


def _question_upload(actor):
    return ready_upload(owner=actor, kind="quiz_question")


def _image_state(question):
    question = Question.objects.get(pk=question.pk)
    return (
        question.image.name if question.image else None,
        question.image_description,
        question.image_credit,
    )


def test_question_create_with_an_image(media_root):
    actor = StaffUserFactory()
    upload = _question_upload(actor)

    question = question_create(
        actor=actor,
        text="Which city?",
        time_limit_seconds=30,
        image_upload_id=upload.pk,
        image_description=" A tower ",
        image_credit="Photo: Ama",
    )

    assert _image_state(question) == (upload.file_name, "A tower", "Photo: Ama")
    upload.refresh_from_db()
    assert upload.status == "used"


@pytest.mark.parametrize("description", [None, "", "  "])
def test_an_image_without_a_description_leaves_the_upload_usable(
    media_root, description
):
    actor = StaffUserFactory()
    upload = _question_upload(actor)

    with pytest.raises(ValidationError) as error:
        question_create(
            actor=actor,
            text="Which city?",
            time_limit_seconds=30,
            image_upload_id=upload.pk,
            image_description=description,
        )

    assert set(error.value.detail) == {"image_description"}
    assert not Question.objects.exists()
    upload.refresh_from_db()
    assert upload.status == "ready"


def test_question_create_refuses_image_texts_without_an_image():
    with pytest.raises(ValidationError) as error:
        question_create(
            actor=StaffUserFactory(),
            text="Which city?",
            time_limit_seconds=30,
            image_description="A tower",
            image_credit="Photo: Ama",
        )
    assert set(error.value.detail) == {"image_description", "image_credit"}


def test_a_new_image_replaces_the_texts_of_the_old_one(media_root):
    actor = StaffUserFactory()
    question = make_image_question()
    before = _image_state(question)
    upload = _question_upload(actor)

    # The old description may not stay with a new image.
    with pytest.raises(ValidationError) as error:
        question_update(question=question, actor=actor, image_upload_id=upload.pk)
    assert set(error.value.detail) == {"image_description"}
    assert _image_state(question) == before
    upload.refresh_from_db()
    assert upload.status == "ready"

    question_update(
        question=Question.objects.get(pk=question.pk),
        actor=actor,
        image_upload_id=upload.pk,
        image_description="A bridge",
    )
    assert _image_state(question) == (upload.file_name, "A bridge", None)
    assert _listed() == [before[0]]


def test_removing_a_question_image_empties_its_texts(media_root):
    question = make_image_question()
    name = question.image.name

    question_update(question=question, image_upload_id=None)

    assert _image_state(question) == (None, None, None)
    assert _listed() == [name]


@pytest.mark.parametrize("field", ["image_description", "image_credit"])
def test_removing_a_question_image_with_a_text_is_refused(media_root, field):
    question = make_image_question()
    before = _image_state(question)

    with pytest.raises(ValidationError) as error:
        question_update(question=question, image_upload_id=None, **{field: "Words"})

    assert set(error.value.detail) == {field}
    assert _image_state(question) == before


def test_question_image_texts_change_alone(media_root):
    question = make_image_question()
    name = question.image.name

    question_update(question=question, image_description="A bridge")
    question_update(question=question, image_credit=None)
    assert _image_state(question) == (name, "A bridge", None)

    question_update(question=question, text="New words?")
    assert _image_state(question) == (name, "A bridge", None)

    with pytest.raises(ValidationError) as error:
        question_update(question=question, image_description="")
    assert set(error.value.detail) == {"image_description"}

    with pytest.raises(ValidationError) as error:
        question_update(question=QuestionFactory(), image_credit="Photo: Ama")
    assert set(error.value.detail) == {"image_credit"}


@pytest.mark.parametrize(
    ("field", "length"), [("image_description", 300), ("image_credit", 200)]
)
def test_question_image_texts_have_a_limit(media_root, field, length):
    question = make_image_question()
    question_update(question=question, **{field: "x" * length})
    with pytest.raises(ValidationError) as error:
        question_update(question=question, **{field: "x" * (length + 1)})
    assert set(error.value.detail) == {field}


def test_a_question_in_a_published_quiz_can_get_an_image(media_root):
    actor = StaffUserFactory()
    question = make_published_quiz().questions.first()
    upload = _question_upload(actor)

    question_update(
        question=question,
        actor=actor,
        image_upload_id=upload.pk,
        image_description="A tower",
    )

    assert _image_state(question)[0] == upload.file_name


def test_a_question_image_needs_an_actor(media_root):
    upload = _question_upload(StaffUserFactory())
    with pytest.raises(TypeError):
        question_update(
            question=QuestionFactory(),
            image_upload_id=upload.pk,
            image_description="A tower",
        )


def test_the_log_says_nothing_about_the_image_itself(media_root, monkeypatch):
    logged = []
    monkeypatch.setattr(
        "apps.quizzes.services.log_quiz_outcome", lambda **fields: logged.append(fields)
    )
    actor = StaffUserFactory()
    upload = _question_upload(actor)
    question = question_create(
        actor=actor,
        text="Which city?",
        time_limit_seconds=30,
        image_upload_id=upload.pk,
        image_description="Secret tower",
        image_credit="Secret person",
    )
    question_update(question=question, image_credit="Secret other person")

    assert [entry["has_image"] for entry in logged] == [True, True]
    assert "Secret" not in str(logged) and upload.file_name not in str(logged)


def test_question_delete_lists_its_own_image(media_root):
    question = make_image_question()
    name = question.image.name
    question_delete(question=question)
    assert _listed() == [name]
