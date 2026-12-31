"""HTTP API tests for staff question and choice authoring."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.images.models import ImageDeletion
from apps.images.tests.factories import ready_upload
from apps.quizzes.models import Choice, Question
from apps.quizzes.tests.factories import (
    QuestionFactory,
    QuizAttemptQuestionFactory,
    QuizFactory,
    QuizQuestionFactory,
    TagFactory,
    TextChoiceFactory,
    make_image_choice,
    make_image_question,
    make_ready_question,
)
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/admin/quizzes/questions/"


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    settings.MEDIA_URL = "/media/"
    return tmp_path


@pytest.fixture
def client() -> APIClient:
    api_client = APIClient()
    api_client.force_authenticate(user=StaffUserFactory(is_superuser=True))
    return api_client


def _detail_url(question_id: int) -> str:
    return f"{BASE}{question_id}/"


def _choices_url(question_id: int) -> str:
    return f"{BASE}{question_id}/choices/"


def _choice_url(question_id: int, choice_id: int) -> str:
    return f"{BASE}{question_id}/choices/{choice_id}/"


def _upload_id(client: APIClient) -> str:
    """Return an upload of the staff member who makes the requests."""

    owner = client.handler._force_user  # type: ignore[attr-defined]
    return str(ready_upload(owner=owner, kind="quiz_choice").pk)


def _active_two_choice_question() -> Question:
    return make_ready_question(choice_count=2)


# Create, detail, update


def test_create_question_is_inactive_without_choices(client):
    tag = TagFactory()

    response = client.post(
        BASE,
        {"text": "Capital of Ghana?", "time_limit_seconds": 20, "tag_ids": [tag.pk]},
        format="json",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["text"] == "Capital of Ghana?"
    assert data["time_limit_seconds"] == 20
    assert data["is_active"] is False
    assert data["choices"] == []
    assert data["quiz_ids"] == []
    assert [t["id"] for t in data["tags"]] == [tag.pk]
    question = Question.objects.get(pk=data["id"])
    assert question.is_active is False
    assert question.created_by is not None


def test_create_question_without_tag_ids(client):
    response = client.post(
        BASE, {"text": "Plain?", "time_limit_seconds": 15}, format="json"
    )

    assert response.status_code == 201
    assert response.json()["tags"] == []


def test_create_question_stores_difficulty_and_review_notes(client):
    response = client.post(
        BASE,
        {
            "text": "Capital of Ghana?",
            "time_limit_seconds": 20,
            "difficulty": "easy",
            "review_notes": "Source: https://example.com/ghana",
        },
        format="json",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["difficulty"] == "easy"
    assert data["review_notes"] == "Source: https://example.com/ghana"
    question = Question.objects.get(pk=data["id"])
    assert question.difficulty == "easy"
    assert question.review_notes == "Source: https://example.com/ghana"


def test_difficulty_and_review_notes_default_to_null(client):
    data = client.post(
        BASE, {"text": "Plain?", "time_limit_seconds": 15}, format="json"
    ).json()

    assert data["difficulty"] is None
    assert data["review_notes"] is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("difficulty", "impossible"),
        ("difficulty", ""),
        ("review_notes", "x" * 4001),
    ],
)
def test_create_question_rejects_invalid_review_fields(client, field, value):
    response = client.post(
        BASE,
        {"text": "Plain?", "time_limit_seconds": 15, field: value},
        format="json",
    )

    assert response.status_code == 400
    assert field in str(response.json())
    assert Question.objects.count() == 0


def test_update_changes_and_clears_difficulty_and_review_notes(client):
    question = QuestionFactory(difficulty="easy", review_notes="Old note")

    changed = client.patch(
        _detail_url(question.pk), {"difficulty": "difficult"}, format="json"
    ).json()
    assert changed["difficulty"] == "difficult"
    assert changed["review_notes"] == "Old note"

    cleared = client.patch(
        _detail_url(question.pk),
        {"difficulty": None, "review_notes": None},
        format="json",
    ).json()
    assert cleared["difficulty"] is None
    assert cleared["review_notes"] is None


def test_list_questions_filters_by_difficulty(client):
    tag = TagFactory()
    match = QuestionFactory(difficulty="easy")
    match.tags.add(tag)
    QuestionFactory(difficulty="easy")
    QuestionFactory(difficulty="difficult").tags.add(tag)
    QuestionFactory().tags.add(tag)

    response = client.get(BASE, {"difficulty": "easy", "tags": tag.slug})

    assert [item["id"] for item in response.json()["results"]] == [match.pk]


def test_list_questions_rejects_unknown_difficulty(client):
    assert client.get(BASE, {"difficulty": "impossible"}).status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"time_limit_seconds": 20},
        {"text": "No limit"},
        {"text": "Too short", "time_limit_seconds": 0},
        {"text": "Too long", "time_limit_seconds": 100000},
    ],
)
def test_create_question_rejects_invalid_payload(client, payload):
    response = client.post(BASE, payload, format="json")

    assert response.status_code == 400
    assert Question.objects.count() == 0


def test_create_question_rejects_unknown_tag_id(client):
    response = client.post(
        BASE,
        {"text": "Q?", "time_limit_seconds": 20, "tag_ids": [99999]},
        format="json",
    )

    assert response.status_code == 400
    assert Question.objects.count() == 0


def test_question_detail_returns_choices_and_tags(client):
    question = make_ready_question(choice_count=3)
    question.tags.add(TagFactory())

    response = client.get(_detail_url(question.pk))

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == question.pk
    assert [c["position"] for c in data["choices"]] == [0, 1, 2]
    assert [c["is_correct"] for c in data["choices"]] == [True, False, False]
    assert len(data["tags"]) == 1


def test_question_detail_unknown_returns_404(client):
    response = client.get(_detail_url(99999))

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_update_question_is_partial(client):
    keep_tag = TagFactory()
    question = QuestionFactory(text="Before", time_limit_seconds=30)
    question.tags.add(keep_tag)

    response = client.patch(_detail_url(question.pk), {"text": "After"}, format="json")

    assert response.status_code == 200
    data = response.json()
    assert data["text"] == "After"
    assert data["time_limit_seconds"] == 30
    assert [t["id"] for t in data["tags"]] == [keep_tag.pk]


def test_update_question_replaces_tags_and_time_limit(client):
    old_tag, new_tag = TagFactory(), TagFactory()
    question = QuestionFactory()
    question.tags.add(old_tag)

    response = client.patch(
        _detail_url(question.pk),
        {"time_limit_seconds": 45, "tag_ids": [new_tag.pk]},
        format="json",
    )

    assert response.status_code == 200
    data = response.json()
    assert data["time_limit_seconds"] == 45
    assert [t["id"] for t in data["tags"]] == [new_tag.pk]


def test_update_question_rejects_invalid_time_limit(client):
    question = QuestionFactory(time_limit_seconds=30)

    response = client.patch(
        _detail_url(question.pk), {"time_limit_seconds": 0}, format="json"
    )

    assert response.status_code == 400
    question.refresh_from_db()
    assert question.time_limit_seconds == 30


def test_update_unknown_question_returns_404(client):
    response = client.patch(_detail_url(99999), {"text": "x"}, format="json")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


# List


def test_list_questions_paginates_newest_first(client):
    questions = [QuestionFactory() for _ in range(5)]

    response = client.get(BASE, {"page": 2, "page_size": 2})

    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 5
    assert data["next"] is not None
    assert data["previous"] is not None
    assert "page_size=2" in data["next"]
    assert [q["id"] for q in data["results"]] == [questions[2].pk, questions[1].pk]


def test_list_questions_last_page_has_no_next(client):
    for _ in range(3):
        QuestionFactory()

    response = client.get(BASE, {"page": 2, "page_size": 2})

    data = response.json()
    assert len(data["results"]) == 1
    assert data["next"] is None


def test_list_questions_rejects_invalid_page(client):
    response = client.get(BASE, {"page": 0})

    assert response.status_code == 400


def test_list_questions_tags_filter_requires_all_tags(client):
    tag_a, tag_b = TagFactory(slug="history"), TagFactory(slug="music")
    both = QuestionFactory()
    both.tags.add(tag_a, tag_b)
    only_a = QuestionFactory()
    only_a.tags.add(tag_a)
    QuestionFactory()

    response = client.get(BASE, {"tags": "history,music"})
    only_a_response = client.get(BASE, {"tags": "history"})

    assert [q["id"] for q in response.json()["results"]] == [both.pk]
    assert {q["id"] for q in only_a_response.json()["results"]} == {
        both.pk,
        only_a.pk,
    }


def test_list_questions_is_active_filter(client):
    active = make_ready_question(active=True)
    inactive = QuestionFactory(is_active=False)

    active_ids = [
        q["id"] for q in client.get(BASE, {"is_active": "true"}).json()["results"]
    ]
    inactive_ids = [
        q["id"] for q in client.get(BASE, {"is_active": "false"}).json()["results"]
    ]

    assert active_ids == [active.pk]
    assert inactive_ids == [inactive.pk]


def test_list_questions_quiz_id_filter(client):
    quiz = QuizFactory()
    attached = QuestionFactory()
    QuizQuestionFactory(quiz=quiz, question=attached)
    QuestionFactory()

    response = client.get(BASE, {"quiz_id": quiz.pk})

    results = response.json()["results"]
    assert [q["id"] for q in results] == [attached.pk]
    assert results[0]["quiz_ids"] == [quiz.pk]


def test_list_questions_search_filter_is_case_insensitive(client):
    match = QuestionFactory(text="Who painted the Mona Lisa?")
    QuestionFactory(text="Largest ocean?")

    response = client.get(BASE, {"search": "MONA"})

    assert [q["id"] for q in response.json()["results"]] == [match.pk]


# Text choices


def test_create_text_choice(client):
    question = QuestionFactory()

    response = client.post(
        _choices_url(question.pk),
        {"text": "Accra", "is_correct": True, "position": 1},
        format="json",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["text"] == "Accra"
    assert data["image_url"] is None
    assert data["is_correct"] is True
    assert data["position"] == 1
    assert data["question_id"] == question.pk


def test_create_choice_for_unknown_question_returns_404(client):
    response = client.post(_choices_url(99999), {"text": "x"}, format="json")

    assert response.status_code == 404


def test_create_correct_choice_clears_previous_correct_choice(client):
    question = QuestionFactory()
    first = TextChoiceFactory(question=question, is_correct=True, position=0)

    response = client.post(
        _choices_url(question.pk),
        {"text": "Other", "is_correct": True, "position": 1},
        format="json",
    )

    assert response.status_code == 201
    first.refresh_from_db()
    assert first.is_correct is False
    assert Choice.objects.filter(question=question, is_correct=True).count() == 1


def test_create_choice_rejects_blank_text(client):
    question = QuestionFactory()

    response = client.post(_choices_url(question.pk), {"text": "  "}, format="json")

    assert response.status_code == 400
    assert Choice.objects.count() == 0


# Image choices


def test_create_image_choice_returns_absolute_image_url(client, media_root):
    question = QuestionFactory()

    response = client.post(
        _choices_url(question.pk),
        {"image_upload_id": _upload_id(client), "is_correct": True, "position": 0},
        format="json",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["text"] is None
    assert data["is_correct"] is True
    assert data["image_url"].startswith("http://testserver/media/")
    choice = Choice.objects.get(pk=data["id"])
    assert Path(choice.image.path).is_file()
    assert Path(choice.image.path).is_relative_to(media_root)


def test_create_choice_with_text_and_image_returns_400(client):
    question = QuestionFactory()

    response = client.post(
        _choices_url(question.pk),
        {"text": "Both", "image_upload_id": _upload_id(client)},
        format="json",
    )

    assert response.status_code == 400
    assert Choice.objects.count() == 0


def test_create_choice_with_neither_text_nor_image_returns_400(client):
    question = QuestionFactory()

    response = client.post(_choices_url(question.pk), {}, format="json")

    assert response.status_code == 400
    assert Choice.objects.count() == 0


# Update choice


def test_update_choice_is_partial(client):
    question = QuestionFactory()
    choice = TextChoiceFactory(question=question, text="Old", position=0)

    response = client.patch(
        _choice_url(question.pk, choice.pk), {"position": 3}, format="json"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["position"] == 3
    assert data["text"] == "Old"


def test_update_choice_switching_correct_clears_the_other(client):
    question = QuestionFactory()
    first = TextChoiceFactory(question=question, is_correct=True, position=0)
    second = TextChoiceFactory(question=question, is_correct=False, position=1)

    response = client.patch(
        _choice_url(question.pk, second.pk), {"is_correct": True}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["is_correct"] is True
    first.refresh_from_db()
    assert first.is_correct is False


def test_update_choice_text_to_image_clears_text(client):
    question = QuestionFactory()
    choice = TextChoiceFactory(question=question, text="Words")

    response = client.patch(
        _choice_url(question.pk, choice.pk),
        {"image_upload_id": _upload_id(client)},
        format="json",
    )

    assert response.status_code == 200
    data = response.json()
    assert data["text"] is None
    assert data["image_url"].startswith("http://testserver/media/")


def test_update_choice_image_to_text_clears_and_lists_the_image(client):
    question = QuestionFactory()
    choice = make_image_choice(question=question)

    response = client.patch(
        _choice_url(question.pk, choice.pk), {"text": "Words"}, format="json"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["text"] == "Words"
    assert data["image_url"] is None
    assert ImageDeletion.objects.get().file_name == choice.image.name


def test_update_choice_with_text_and_image_returns_400(client):
    question = QuestionFactory()
    choice = TextChoiceFactory(question=question, text="Words")

    response = client.patch(
        _choice_url(question.pk, choice.pk),
        {"text": "Both", "image_upload_id": _upload_id(client)},
        format="json",
    )

    assert response.status_code == 400
    choice.refresh_from_db()
    assert choice.text == "Words"


def test_update_choice_of_other_question_returns_404(client):
    question = QuestionFactory()
    other_choice = TextChoiceFactory(question=QuestionFactory())

    response = client.patch(
        _choice_url(question.pk, other_choice.pk), {"position": 1}, format="json"
    )

    assert response.status_code == 404


# Delete choice


def test_delete_choice_lists_its_image(client):
    question = QuestionFactory()
    choice = make_image_choice(question=question)

    response = client.delete(_choice_url(question.pk, choice.pk))

    assert response.status_code == 204
    assert not Choice.objects.filter(pk=choice.pk).exists()
    assert ImageDeletion.objects.get().file_name == choice.image.name


def test_delete_unknown_choice_returns_404(client):
    question = QuestionFactory()

    response = client.delete(_choice_url(question.pk, 99999))

    assert response.status_code == 404


def test_delete_choice_selected_in_attempt_returns_in_use(client):
    question = QuestionFactory()
    choice = TextChoiceFactory(question=question)
    QuizAttemptQuestionFactory(question=question, selected_choice=choice)

    response = client.delete(_choice_url(question.pk, choice.pk))

    assert response.status_code == 409
    assert response.json()["code"] == "in_use"
    assert Choice.objects.filter(pk=choice.pk).exists()


# Activate and deactivate


def test_activate_ready_question(client):
    question = make_ready_question(choice_count=2, active=False)

    response = client.post(f"{BASE}{question.pk}/activate/")

    assert response.status_code == 200
    assert response.json()["is_active"] is True
    question.refresh_from_db()
    assert question.is_active is True


def test_activate_is_idempotent(client):
    question = make_ready_question(active=True)

    response = client.post(f"{BASE}{question.pk}/activate/")

    assert response.status_code == 200
    assert response.json()["is_active"] is True


def test_activate_rejects_question_with_too_few_choices(client):
    question = QuestionFactory()
    TextChoiceFactory(question=question, is_correct=True)

    response = client.post(f"{BASE}{question.pk}/activate/")

    assert response.status_code == 400
    assert response.json()["code"] == "question_not_ready"
    question.refresh_from_db()
    assert question.is_active is False


def test_activate_rejects_question_without_choices(client):
    question = QuestionFactory()

    response = client.post(f"{BASE}{question.pk}/activate/")

    assert response.status_code == 400
    assert response.json()["code"] == "question_not_ready"


def test_activate_rejects_question_without_correct_choice(client):
    question = QuestionFactory()
    TextChoiceFactory(question=question, position=0)
    TextChoiceFactory(question=question, position=1)

    response = client.post(f"{BASE}{question.pk}/activate/")

    assert response.status_code == 400
    assert response.json()["code"] == "question_not_ready"


def test_activate_unknown_question_returns_404(client):
    response = client.post(f"{BASE}99999/activate/")

    assert response.status_code == 404


def test_deactivate_active_question(client):
    question = make_ready_question(active=True)

    response = client.post(f"{BASE}{question.pk}/deactivate/")

    assert response.status_code == 200
    assert response.json()["is_active"] is False
    question.refresh_from_db()
    assert question.is_active is False


def test_deactivate_is_idempotent(client):
    question = make_ready_question(active=False)

    response = client.post(f"{BASE}{question.pk}/deactivate/")

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_deactivate_rejected_when_in_published_quiz(client):
    question = make_ready_question(active=True)
    QuizQuestionFactory(quiz=QuizFactory(is_published=True), question=question)

    response = client.post(f"{BASE}{question.pk}/deactivate/")

    assert response.status_code == 409
    assert response.json()["code"] == "question_in_published_quiz"
    question.refresh_from_db()
    assert question.is_active is True


def test_deactivate_allowed_when_only_in_unpublished_quiz(client):
    question = make_ready_question(active=True)
    QuizQuestionFactory(quiz=QuizFactory(is_published=False), question=question)

    response = client.post(f"{BASE}{question.pk}/deactivate/")

    assert response.status_code == 200
    assert response.json()["is_active"] is False


# Delete question


def test_delete_question_removes_it_and_lists_its_images(client):
    question = QuestionFactory()
    choice = make_image_choice(question=question)
    TextChoiceFactory(question=question, position=1)

    response = client.delete(_detail_url(question.pk))

    assert response.status_code == 204
    assert not Question.objects.filter(pk=question.pk).exists()
    assert not Choice.objects.filter(question_id=question.pk).exists()
    assert ImageDeletion.objects.get().file_name == choice.image.name


def test_delete_question_used_in_attempt_returns_in_use(client):
    question = make_ready_question(active=False)
    QuizAttemptQuestionFactory(question=question)

    response = client.delete(_detail_url(question.pk))

    assert response.status_code == 409
    assert response.json()["code"] == "in_use"
    assert Question.objects.filter(pk=question.pk).exists()


def test_delete_question_in_published_quiz_returns_conflict(client):
    question = make_ready_question(active=True)
    QuizQuestionFactory(quiz=QuizFactory(is_published=True), question=question)

    response = client.delete(_detail_url(question.pk))

    assert response.status_code == 409
    assert response.json()["code"] == "question_in_published_quiz"
    assert Question.objects.filter(pk=question.pk).exists()


def test_delete_unknown_question_returns_404(client):
    response = client.delete(_detail_url(99999))

    assert response.status_code == 404


# FR-8: an active question must stay ready


def _assert_not_ready(response: Any) -> None:
    assert response.status_code == 400
    assert response.json()["code"] == "question_not_ready"


def test_active_question_cannot_lose_its_correct_choice(client):
    question = _active_two_choice_question()
    correct = question.choices.get(is_correct=True)

    response = client.patch(
        _choice_url(question.pk, correct.pk), {"is_correct": False}, format="json"
    )

    _assert_not_ready(response)
    correct.refresh_from_db()
    assert correct.is_correct is True


def test_active_question_cannot_drop_below_two_choices(client):
    question = _active_two_choice_question()
    wrong = question.choices.get(is_correct=False)

    response = client.delete(_choice_url(question.pk, wrong.pk))

    _assert_not_ready(response)
    assert Choice.objects.filter(pk=wrong.pk).exists()


def test_active_question_cannot_delete_its_correct_choice(client):
    question = make_ready_question(choice_count=3, active=True)
    correct = question.choices.get(is_correct=True)

    response = client.delete(_choice_url(question.pk, correct.pk))

    _assert_not_ready(response)
    assert Choice.objects.filter(pk=correct.pk).exists()


def test_active_question_can_delete_a_wrong_choice_when_still_ready(client):
    question = make_ready_question(choice_count=3, active=True)
    wrong = question.choices.filter(is_correct=False).first()

    response = client.delete(_choice_url(question.pk, wrong.pk))

    assert response.status_code == 204
    assert question.choices.count() == 2


def test_inactive_question_may_be_incomplete(client):
    question = make_ready_question(choice_count=2, active=False)
    correct = question.choices.get(is_correct=True)

    response = client.patch(
        _choice_url(question.pk, correct.pk), {"is_correct": False}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["is_correct"] is False


# Question images


def _question_upload_id(client: APIClient, **fields: Any) -> str:
    owner = client.handler._force_user  # type: ignore[attr-defined]
    return str(ready_upload(owner=owner, kind="quiz_question", **fields).pk)


def test_question_with_an_image_is_created_and_changed(client):
    body = {"text": "Which city?", "time_limit_seconds": 20}
    created = client.post(
        BASE,
        {
            **body,
            "image_upload_id": _question_upload_id(client),
            "image_description": "A tower",
            "image_credit": "Photo: Ama",
        },
        format="json",
    )
    assert created.status_code == 201, created.content
    data = created.json()
    assert data["image_url"].startswith("http://testserver/media/images/quiz_question/")
    assert data["image_small_url"].endswith("-small.webp")
    assert (data["image_description"], data["image_credit"]) == (
        "A tower",
        "Photo: Ama",
    )

    url = _detail_url(data["id"])
    changed = client.patch(url, {"text": "Which town?"}, format="json").json()
    assert changed["image_url"] == data["image_url"]
    assert changed["image_credit"] == "Photo: Ama"

    removed = client.patch(url, {"image_upload_id": None}, format="json").json()
    for field in ("image_url", "image_small_url", "image_description", "image_credit"):
        assert removed[field] is None


def test_question_image_errors(client):
    question = make_image_question()
    url = _detail_url(question.pk)
    plain = _detail_url(QuestionFactory().pk)

    for target, body, field in (
        (url, {"image_upload_id": _question_upload_id(client)}, "image_description"),
        (url, {"image_upload_id": None, "image_credit": "Ama"}, "image_credit"),
        (url, {"image_description": ""}, "image_description"),
        (url, {"image_description": "x" * 301}, "image_description"),
        (plain, {"image_description": "A tower"}, "image_description"),
        (plain, {"image_credit": "Ama"}, "image_credit"),
    ):
        response = client.patch(target, body, format="json")
        assert response.status_code == 400, body
        assert field in response.content.decode()

    response = client.patch(
        url,
        {
            "image_upload_id": _question_upload_id(client, status="processing"),
            "image_description": "A bridge",
        },
        format="json",
    )
    assert (response.status_code, response.json()["code"]) == (409, "upload_not_ready")
    before = question.image.name
    question.refresh_from_db()
    assert question.image.name == before
