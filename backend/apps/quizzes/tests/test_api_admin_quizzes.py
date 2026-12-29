"""HTTP API tests for the staff quiz endpoints (FR-12 to FR-17)."""

from __future__ import annotations

from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.places.tests.factories import make_country, make_region
from apps.quizzes.models import Quiz, QuizQuestion
from apps.quizzes.tests.factories import (
    QuestionFactory,
    QuizAttemptFactory,
    QuizFactory,
    QuizQuestionFactory,
    TagFactory,
    TopicFactory,
    make_ready_question,
)
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db

BASE_URL = "/api/v1/admin/quizzes/"

QUIZ_KEYS = {
    "id",
    "title",
    "difficulty",
    "question_count",
    "is_published",
    "tags",
    "countries",
    "regions",
    "question_ids",
    "active_question_count",
    "created_at",
    "updated_at",
}


@pytest.fixture
def client() -> APIClient:
    api_client = APIClient()
    api_client.force_authenticate(user=StaffUserFactory(is_superuser=True))
    return api_client


def _quiz_url(quiz: Quiz, suffix: str = "") -> str:
    return f"{BASE_URL}{quiz.pk}/{suffix}"


def _quiz_with_pool(
    *, question_count: int = 2, active: int = 0, inactive: int = 0, **kwargs: Any
) -> Quiz:
    quiz = QuizFactory(question_count=question_count, **kwargs)
    for _ in range(active):
        QuizQuestionFactory(quiz=quiz, question=make_ready_question())
    for _ in range(inactive):
        QuizQuestionFactory(quiz=quiz, question=make_ready_question(active=False))
    return quiz


def _assert_code(response: Any, status_code: int, code: str) -> None:
    assert response.status_code == status_code, response.content
    assert response["Content-Type"].startswith("application/problem+json")
    assert response.json()["code"] == code


# Create


def test_create_quiz_is_unpublished_with_tags(client: APIClient):
    tags = [TagFactory(), TagFactory()]

    response = client.post(
        BASE_URL,
        {
            "title": "  African Capitals  ",
            "difficulty": "easy",
            "question_count": 5,
            "tag_ids": [tag.pk for tag in tags],
        },
        format="json",
    )

    assert response.status_code == 201, response.content
    data = response.json()
    assert set(data) == QUIZ_KEYS
    assert data["title"] == "African Capitals"
    assert data["difficulty"] == "easy"
    assert data["question_count"] == 5
    assert data["is_published"] is False
    assert data["question_ids"] == []
    assert data["active_question_count"] == 0
    assert {tag["id"] for tag in data["tags"]} == {tag.pk for tag in tags}
    assert Quiz.objects.get(pk=data["id"]).is_published is False


def test_staff_can_set_replace_and_clear_the_places(client: APIClient):
    make_country("GH")
    make_country("NG")
    make_region("west-africa", "West Africa")
    created = client.post(
        BASE_URL,
        {
            "title": "Highlife",
            "difficulty": "easy",
            "question_count": 2,
            "country_codes": ["GH", "NG"],
            "region_codes": ["west-africa"],
        },
        format="json",
    ).json()
    url = f"{BASE_URL}{created['id']}/"

    assert created["countries"] == [
        {"code": "GH", "name": "Ghana"},
        {"code": "NG", "name": "Nigeria"},
    ]
    assert created["regions"] == [{"code": "west-africa", "name": "West Africa"}]

    left_out = client.patch(url, {"title": "Highlife 2"}, format="json").json()
    assert (left_out["countries"], left_out["regions"]) == (
        created["countries"],
        created["regions"],
    )

    changed = client.patch(
        url, {"country_codes": ["NG"], "region_codes": []}, format="json"
    ).json()
    assert changed["countries"] == [{"code": "NG", "name": "Nigeria"}]
    assert changed["regions"] == []


@pytest.mark.parametrize("field", ["country_codes", "region_codes"])
def test_unknown_place_codes_are_refused_on_their_field(client: APIClient, field: str):
    quiz = QuizFactory()

    response = client.patch(_quiz_url(quiz), {field: ["XX"]}, format="json")

    assert response.status_code == 400
    assert field in response.json()["errors"]


def test_a_published_quiz_can_be_tagged_again(client: APIClient):
    make_country("GH")
    topic = TopicFactory()
    quiz = _quiz_with_pool(question_count=2, active=3, is_published=True)

    response = client.patch(
        _quiz_url(quiz), {"tag_ids": [topic.pk], "country_codes": ["GH"]}, format="json"
    )

    assert response.status_code == 200, response.content
    assert [tag["id"] for tag in response.json()["tags"]] == [topic.pk]
    assert response.json()["countries"] == [{"code": "GH", "name": "Ghana"}]


def test_create_quiz_without_tag_ids_has_no_tags(client: APIClient):
    response = client.post(
        BASE_URL,
        {"title": "Plain", "difficulty": "difficult", "question_count": 2},
        format="json",
    )

    assert response.status_code == 201
    assert response.json()["tags"] == []


@pytest.mark.parametrize("question_count", [1, 0, -3])
def test_create_quiz_rejects_question_count_below_two(
    client: APIClient, question_count: int
):
    response = client.post(
        BASE_URL,
        {"title": "Tiny", "difficulty": "easy", "question_count": question_count},
        format="json",
    )

    assert response.status_code == 400
    assert "question_count" in response.json()["errors"]
    assert not Quiz.objects.exists()


def test_create_quiz_rejects_invalid_difficulty(client: APIClient):
    response = client.post(
        BASE_URL,
        {"title": "Odd", "difficulty": "impossible", "question_count": 3},
        format="json",
    )

    assert response.status_code == 400
    assert "difficulty" in response.json()["errors"]


def test_create_quiz_rejects_unknown_tag_ids(client: APIClient):
    tag = TagFactory()

    response = client.post(
        BASE_URL,
        {
            "title": "Tags",
            "difficulty": "easy",
            "question_count": 3,
            "tag_ids": [tag.pk, tag.pk + 1000],
        },
        format="json",
    )

    assert response.status_code == 400
    assert not Quiz.objects.exists()


# List


def test_list_includes_unpublished_quizzes_with_pagination_envelope(
    client: APIClient,
):
    unpublished = QuizFactory(is_published=False)
    published = QuizFactory(is_published=True)

    response = client.get(BASE_URL)

    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 2
    assert data["next"] is None
    assert data["previous"] is None
    assert {item["id"] for item in data["results"]} == {unpublished.pk, published.pk}
    assert all(set(item) == QUIZ_KEYS for item in data["results"])


def test_list_reports_active_question_count_and_question_ids(client: APIClient):
    quiz = _quiz_with_pool(active=2, inactive=1)

    response = client.get(BASE_URL)

    item = response.json()["results"][0]
    assert item["id"] == quiz.pk
    assert item["active_question_count"] == 2
    assert item["question_ids"] == sorted(
        QuizQuestion.objects.filter(quiz=quiz).values_list("question_id", flat=True)
    )


def test_list_filters_by_is_published(client: APIClient):
    QuizFactory(is_published=True)
    draft = QuizFactory(is_published=False)

    response = client.get(BASE_URL, {"is_published": "false"})

    assert [item["id"] for item in response.json()["results"]] == [draft.pk]


def test_list_filters_by_difficulty(client: APIClient):
    QuizFactory(difficulty="easy")
    hard = QuizFactory(difficulty="difficult")

    response = client.get(BASE_URL, {"difficulty": "difficult"})

    assert [item["id"] for item in response.json()["results"]] == [hard.pk]


def test_list_rejects_invalid_difficulty_filter(client: APIClient):
    response = client.get(BASE_URL, {"difficulty": "nope"})

    assert response.status_code == 400


def test_list_tags_filter_requires_all_tags(client: APIClient):
    history = TagFactory(slug="history")
    geography = TagFactory(slug="geography")
    both = QuizFactory()
    both.tags.set([history, geography])
    only_history = QuizFactory()
    only_history.tags.set([history])
    QuizFactory()

    response = client.get(BASE_URL, {"tags": "history,geography"})

    assert [item["id"] for item in response.json()["results"]] == [both.pk]

    response = client.get(BASE_URL, {"tags": "history"})

    assert {item["id"] for item in response.json()["results"]} == {
        both.pk,
        only_history.pk,
    }


def test_list_search_matches_title_case_insensitively(client: APIClient):
    match = QuizFactory(title="Kenyan Capitals")
    QuizFactory(title="Music of Ghana")

    response = client.get(BASE_URL, {"search": "kenyan"})

    assert [item["id"] for item in response.json()["results"]] == [match.pk]


def test_list_ordering_by_title(client: APIClient):
    QuizFactory(title="B quiz")
    QuizFactory(title="A quiz")
    QuizFactory(title="C quiz")

    ascending = client.get(BASE_URL, {"ordering": "title"}).json()["results"]
    descending = client.get(BASE_URL, {"ordering": "-title"}).json()["results"]

    assert [item["title"] for item in ascending] == ["A quiz", "B quiz", "C quiz"]
    assert [item["title"] for item in descending] == ["C quiz", "B quiz", "A quiz"]


def test_list_default_ordering_is_newest_first(client: APIClient):
    first = QuizFactory()
    second = QuizFactory()

    response = client.get(BASE_URL)

    assert [item["id"] for item in response.json()["results"]] == [
        second.pk,
        first.pk,
    ]


def test_list_paginates(client: APIClient):
    quizzes = [QuizFactory(title=f"Quiz {index}") for index in range(3)]

    first_page = client.get(BASE_URL, {"page_size": 2, "ordering": "created_at"})
    second_page = client.get(
        BASE_URL, {"page": 2, "page_size": 2, "ordering": "created_at"}
    )

    first = first_page.json()
    second = second_page.json()
    assert first["count"] == 3
    assert [item["id"] for item in first["results"]] == [q.pk for q in quizzes[:2]]
    assert first["next"] is not None
    assert first["previous"] is None
    assert [item["id"] for item in second["results"]] == [quizzes[2].pk]
    assert second["next"] is None
    assert second["previous"] is not None


# Detail


def test_detail_returns_staff_quiz_shape(client: APIClient):
    quiz = _quiz_with_pool(active=1, inactive=1, is_published=False)
    quiz.tags.set([TagFactory()])

    response = client.get(_quiz_url(quiz))

    assert response.status_code == 200
    data = response.json()
    assert set(data) == QUIZ_KEYS
    assert data["id"] == quiz.pk
    assert len(data["question_ids"]) == 2
    assert data["active_question_count"] == 1
    assert len(data["tags"]) == 1


def test_detail_unknown_quiz_returns_404(client: APIClient):
    response = client.get(f"{BASE_URL}999999/")

    assert response.status_code == 404


# Update


def test_patch_updates_only_supplied_fields(client: APIClient):
    tag = TagFactory()
    quiz = QuizFactory(title="Old", difficulty="easy", question_count=4)
    quiz.tags.set([tag])

    response = client.patch(_quiz_url(quiz), {"title": "New"}, format="json")

    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "New"
    assert data["difficulty"] == "easy"
    assert data["question_count"] == 4
    assert [t["id"] for t in data["tags"]] == [tag.pk]


def test_patch_tag_ids_replaces_the_tag_set(client: APIClient):
    old_tag, new_tag = TagFactory(), TagFactory()
    quiz = QuizFactory()
    quiz.tags.set([old_tag])

    response = client.patch(_quiz_url(quiz), {"tag_ids": [new_tag.pk]}, format="json")

    assert response.status_code == 200
    assert [t["id"] for t in response.json()["tags"]] == [new_tag.pk]

    response = client.patch(_quiz_url(quiz), {"tag_ids": []}, format="json")

    assert response.json()["tags"] == []


def test_patch_rejects_question_count_below_two(client: APIClient):
    quiz = QuizFactory(question_count=3)

    response = client.patch(_quiz_url(quiz), {"question_count": 1}, format="json")

    assert response.status_code == 400
    assert "question_count" in response.json()["errors"]
    quiz.refresh_from_db()
    assert quiz.question_count == 3


def test_patch_rejects_invalid_difficulty(client: APIClient):
    quiz = QuizFactory(difficulty="easy")

    response = client.patch(_quiz_url(quiz), {"difficulty": "extreme"}, format="json")

    assert response.status_code == 400
    assert "difficulty" in response.json()["errors"]


def test_patch_rejects_unknown_tag_ids(client: APIClient):
    quiz = QuizFactory()

    response = client.patch(_quiz_url(quiz), {"tag_ids": [999999]}, format="json")

    assert response.status_code == 400


def test_patch_unknown_quiz_returns_404(client: APIClient):
    response = client.patch(f"{BASE_URL}999999/", {"title": "X"}, format="json")

    assert response.status_code == 404


# Attach and detach


def test_attach_questions_returns_staff_quiz(client: APIClient):
    quiz = QuizFactory()
    active = make_ready_question()
    inactive = QuestionFactory(is_active=False)

    response = client.post(
        _quiz_url(quiz, "questions/"),
        {"question_ids": [active.pk, inactive.pk]},
        format="json",
    )

    assert response.status_code == 200, response.content
    data = response.json()
    assert set(data) == QUIZ_KEYS
    assert data["question_ids"] == sorted([active.pk, inactive.pk])
    assert data["active_question_count"] == 1


def test_attach_is_idempotent(client: APIClient):
    quiz = QuizFactory()
    question = make_ready_question()
    url = _quiz_url(quiz, "questions/")

    first = client.post(url, {"question_ids": [question.pk]}, format="json")
    second = client.post(
        url, {"question_ids": [question.pk, question.pk]}, format="json"
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["question_ids"] == [question.pk]
    assert QuizQuestion.objects.filter(quiz=quiz).count() == 1


def test_attach_unknown_question_id_returns_400_and_attaches_nothing(
    client: APIClient,
):
    quiz = QuizFactory()
    question = make_ready_question()

    response = client.post(
        _quiz_url(quiz, "questions/"),
        {"question_ids": [question.pk, 999999]},
        format="json",
    )

    assert response.status_code == 400
    assert "question_ids" in response.json()["errors"]
    assert not QuizQuestion.objects.filter(quiz=quiz).exists()


def test_attach_requires_non_empty_question_ids(client: APIClient):
    quiz = QuizFactory()

    response = client.post(
        _quiz_url(quiz, "questions/"), {"question_ids": []}, format="json"
    )

    assert response.status_code == 400


def test_attach_to_unknown_quiz_returns_404(client: APIClient):
    question = make_ready_question()

    response = client.post(
        f"{BASE_URL}999999/questions/", {"question_ids": [question.pk]}, format="json"
    )

    assert response.status_code == 404


def test_detach_question_returns_204(client: APIClient):
    quiz = _quiz_with_pool(active=2)
    question_id = QuizQuestion.objects.filter(quiz=quiz).first().question_id

    response = client.delete(_quiz_url(quiz, f"questions/{question_id}/"))

    assert response.status_code == 204
    assert not QuizQuestion.objects.filter(quiz=quiz, question_id=question_id).exists()
    assert QuizQuestion.objects.filter(quiz=quiz).count() == 1


def test_detach_keeps_the_question_itself(client: APIClient):
    quiz = _quiz_with_pool(active=1)
    link = QuizQuestion.objects.get(quiz=quiz)

    client.delete(_quiz_url(quiz, f"questions/{link.question_id}/"))

    assert QuestionFactory._meta.model.objects.filter(pk=link.question_id).exists()


def test_detach_question_not_attached_returns_404(client: APIClient):
    quiz = QuizFactory()
    other_question = make_ready_question()

    response = client.delete(_quiz_url(quiz, f"questions/{other_question.pk}/"))

    assert response.status_code == 404


def test_detach_from_unknown_quiz_returns_404(client: APIClient):
    question = make_ready_question()

    response = client.delete(f"{BASE_URL}999999/questions/{question.pk}/")

    assert response.status_code == 404


# Publish and unpublish


def test_publish_with_pool_too_small_returns_400_code(client: APIClient):
    quiz = _quiz_with_pool(question_count=3, active=2)

    response = client.post(_quiz_url(quiz, "publish/"))

    _assert_code(response, 400, "quiz_pool_too_small")
    quiz.refresh_from_db()
    assert quiz.is_published is False


def test_publish_with_empty_pool_returns_400_code(client: APIClient):
    quiz = QuizFactory(question_count=2)

    response = client.post(_quiz_url(quiz, "publish/"))

    _assert_code(response, 400, "quiz_pool_too_small")


def test_publish_with_pool_exactly_equal_to_question_count_returns_400(
    client: APIClient,
):
    quiz = _quiz_with_pool(question_count=3, active=3)

    response = client.post(_quiz_url(quiz, "publish/"))

    _assert_code(response, 400, "quiz_pool_too_small")
    quiz.refresh_from_db()
    assert quiz.is_published is False


def test_publish_does_not_count_inactive_attached_questions(client: APIClient):
    quiz = _quiz_with_pool(question_count=3, active=3, inactive=5)

    response = client.post(_quiz_url(quiz, "publish/"))

    _assert_code(response, 400, "quiz_pool_too_small")


def test_publish_succeeds_when_pool_is_strictly_larger(client: APIClient):
    quiz = _quiz_with_pool(question_count=3, active=4)

    response = client.post(_quiz_url(quiz, "publish/"))

    assert response.status_code == 200, response.content
    data = response.json()
    assert set(data) == QUIZ_KEYS
    assert data["is_published"] is True
    assert data["active_question_count"] == 4
    quiz.refresh_from_db()
    assert quiz.is_published is True


def test_publish_is_idempotent(client: APIClient):
    quiz = _quiz_with_pool(question_count=2, active=3)
    url = _quiz_url(quiz, "publish/")

    first = client.post(url)
    second = client.post(url)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["is_published"] is True


def test_publish_unknown_quiz_returns_404(client: APIClient):
    response = client.post(f"{BASE_URL}999999/publish/")

    assert response.status_code == 404


def test_unpublish_returns_unpublished_quiz_and_is_idempotent(client: APIClient):
    quiz = _quiz_with_pool(question_count=2, active=3, is_published=True)
    url = _quiz_url(quiz, "unpublish/")

    first = client.post(url)
    second = client.post(url)

    assert first.status_code == 200
    assert first.json()["is_published"] is False
    assert second.status_code == 200
    assert second.json()["is_published"] is False


def test_unpublish_unknown_quiz_returns_404(client: APIClient):
    response = client.post(f"{BASE_URL}999999/unpublish/")

    assert response.status_code == 404


# Frozen structure while published


def test_published_quiz_rejects_question_count_change(client: APIClient):
    quiz = _quiz_with_pool(question_count=2, active=3, is_published=True)

    response = client.patch(_quiz_url(quiz), {"question_count": 3}, format="json")

    _assert_code(response, 409, "quiz_structure_frozen")
    quiz.refresh_from_db()
    assert quiz.question_count == 2


def test_published_quiz_rejects_attach(client: APIClient):
    quiz = _quiz_with_pool(question_count=2, active=3, is_published=True)
    extra = make_ready_question()

    response = client.post(
        _quiz_url(quiz, "questions/"), {"question_ids": [extra.pk]}, format="json"
    )

    _assert_code(response, 409, "quiz_structure_frozen")
    assert not QuizQuestion.objects.filter(quiz=quiz, question=extra).exists()


def test_published_quiz_rejects_detach(client: APIClient):
    quiz = _quiz_with_pool(question_count=2, active=3, is_published=True)
    question_id = QuizQuestion.objects.filter(quiz=quiz).first().question_id

    response = client.delete(_quiz_url(quiz, f"questions/{question_id}/"))

    _assert_code(response, 409, "quiz_structure_frozen")
    assert QuizQuestion.objects.filter(quiz=quiz).count() == 3


def test_published_quiz_allows_title_difficulty_and_tags_change(client: APIClient):
    tag = TopicFactory()
    quiz = _quiz_with_pool(
        question_count=2, active=3, is_published=True, title="Old", difficulty="easy"
    )

    response = client.patch(
        _quiz_url(quiz),
        {"title": "Renamed", "difficulty": "difficult", "tag_ids": [tag.pk]},
        format="json",
    )

    assert response.status_code == 200, response.content
    data = response.json()
    assert data["title"] == "Renamed"
    assert data["difficulty"] == "difficult"
    assert [t["id"] for t in data["tags"]] == [tag.pk]
    assert data["is_published"] is True


def test_published_quiz_allows_same_question_count_value(client: APIClient):
    quiz = _quiz_with_pool(question_count=2, active=3, is_published=True)

    response = client.patch(
        _quiz_url(quiz), {"question_count": 2, "title": "Same"}, format="json"
    )

    assert response.status_code == 200, response.content
    assert response.json()["question_count"] == 2


def test_unpublished_again_quiz_can_be_edited(client: APIClient):
    quiz = _quiz_with_pool(question_count=2, active=3, is_published=True)
    extra = make_ready_question()
    client.post(_quiz_url(quiz, "unpublish/"))

    patch = client.patch(_quiz_url(quiz), {"question_count": 3}, format="json")
    attach = client.post(
        _quiz_url(quiz, "questions/"), {"question_ids": [extra.pk]}, format="json"
    )
    question_id = QuizQuestion.objects.filter(quiz=quiz).first().question_id
    detach = client.delete(_quiz_url(quiz, f"questions/{question_id}/"))

    assert patch.status_code == 200
    assert patch.json()["question_count"] == 3
    assert attach.status_code == 200
    assert detach.status_code == 204


# Delete


def test_delete_quiz_returns_204(client: APIClient):
    quiz = _quiz_with_pool(active=2)

    response = client.delete(_quiz_url(quiz))

    assert response.status_code == 204
    assert not Quiz.objects.filter(pk=quiz.pk).exists()
    assert not QuizQuestion.objects.filter(quiz_id=quiz.pk).exists()


def test_delete_quiz_with_attempts_returns_409_in_use(client: APIClient):
    quiz = QuizFactory()
    QuizAttemptFactory(quiz=quiz)

    response = client.delete(_quiz_url(quiz))

    _assert_code(response, 409, "in_use")
    assert Quiz.objects.filter(pk=quiz.pk).exists()


def test_delete_unknown_quiz_returns_404(client: APIClient):
    response = client.delete(f"{BASE_URL}999999/")

    assert response.status_code == 404
