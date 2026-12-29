"""API tests for browsing published quizzes and tags (FR-21..FR-23, FR-42)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.quizzes.models import AttemptStatus, Quiz, QuizDifficulty
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    QuizFactory,
    QuizQuestionFactory,
    TagFactory,
    make_published_quiz,
)
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

LIST_URL = "/api/v1/quizzes/"
TAGS_URL = "/api/v1/quizzes/tags/"

QUIZ_KEYS = {
    "id",
    "title",
    "difficulty",
    "question_count",
    "tags",
    "countries",
    "regions",
    "created_at",
    "updated_at",
}
PROGRESS_KEYS = {
    "best_correct_count",
    "best_total_questions",
    "has_attempt_in_progress",
}
FORBIDDEN_KEYS = {
    "questions",
    "question",
    "question_ids",
    "choices",
    "choice",
    "is_correct",
    "correct_choice_id",
    "is_published",
}


def _client(user: Any = None) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user or UserFactory())
    return client


def _published(**kwargs: Any) -> Quiz:
    """Create a published quiz, attaching ``tags`` when given."""

    tags = kwargs.pop("tags", [])
    quiz = QuizFactory(is_published=True, **kwargs)
    quiz.tags.set(tags)
    return quiz


def _walk_keys(value: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            keys.add(key)
            keys |= _walk_keys(item)
    elif isinstance(value, list):
        for item in value:
            keys |= _walk_keys(item)
    return keys


def _titles(response: Any) -> list[str]:
    return [item["title"] for item in response.data["results"]]


def _set_created_at(quiz: Quiz, *, days_ago: int) -> None:
    Quiz.objects.filter(pk=quiz.pk).update(
        created_at=timezone.now() - timedelta(days=days_ago)
    )


# --- Authentication (FR-42) -------------------------------------------------


def test_anonymous_requests_to_the_lists_return_401():
    client = APIClient()

    for url in (LIST_URL, TAGS_URL):
        response = client.get(url)
        assert response.status_code == 401, url


def test_anyone_can_see_what_a_published_quiz_is():
    """Shared links work signed out, or with a token that has run out."""

    quiz = _published(title="Capitals")
    draft = QuizFactory(is_published=False)
    expired = APIClient()
    expired.credentials(HTTP_AUTHORIZATION="Bearer expired")

    for client in (APIClient(), expired):
        response = client.get(f"{LIST_URL}{quiz.pk}/")
        assert response.status_code == 200
        assert set(response.json()) == QUIZ_KEYS
        assert client.get(f"{LIST_URL}{draft.pk}/").status_code == 404

    assert APIClient().post(f"{LIST_URL}{quiz.pk}/attempts/").status_code == 401


# --- Quiz list (FR-21) ------------------------------------------------------


def test_list_returns_only_published_quizzes():
    published = _published(title="Published")
    QuizFactory(title="Draft", is_published=False)

    response = _client().get(LIST_URL)

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert [item["id"] for item in response.data["results"]] == [published.pk]


def test_staff_user_sees_only_published_quizzes_in_list_and_detail():
    published = _published()
    draft = QuizFactory(is_published=False)
    client = _client(StaffUserFactory())

    list_response = client.get(LIST_URL)
    draft_response = client.get(f"{LIST_URL}{draft.pk}/")

    assert [item["id"] for item in list_response.data["results"]] == [published.pk]
    assert draft_response.status_code == 404


def test_list_item_has_the_documented_shape():
    tag = TagFactory(name="History", slug="history")
    quiz = _published(
        title="Kings",
        difficulty=QuizDifficulty.DIFFICULT,
        question_count=7,
        tags=[tag],
    )

    response = _client().get(LIST_URL)

    assert set(response.data) == {"count", "next", "previous", "results"}
    item = response.data["results"][0]
    assert set(item) == QUIZ_KEYS | PROGRESS_KEYS
    assert item["id"] == quiz.pk
    assert item["title"] == "Kings"
    assert item["difficulty"] == "difficult"
    assert item["question_count"] == 7
    assert item["tags"] == [
        {
            "id": tag.pk,
            "name": "History",
            "slug": "history",
            "kind": "other",
            "colour": "",
            "position": 0,
        }
    ]
    assert item["created_at"]
    assert item["updated_at"]


def test_tags_filter_requires_a_quiz_to_have_every_listed_tag():
    music = TagFactory(slug="music")
    art = TagFactory(slug="art")
    food = TagFactory(slug="food")
    both = _published(title="Both", tags=[music, art])
    _published(title="Music only", tags=[music])
    _published(title="Art and food", tags=[art, food])
    _published(title="Untagged")

    response = _client().get(LIST_URL, {"tags": "music,art"})

    assert [item["id"] for item in response.data["results"]] == [both.pk]


def test_single_tag_filter_ignores_blanks_and_whitespace():
    music = TagFactory(slug="music")
    art = TagFactory(slug="art")
    _published(title="Music", tags=[music])
    _published(title="Art", tags=[art])

    response = _client().get(LIST_URL, {"tags": " music , ,"})

    assert _titles(response) == ["Music"]


def test_unknown_tag_slug_returns_no_results():
    _published(tags=[TagFactory(slug="music")])

    response = _client().get(LIST_URL, {"tags": "music,missing"})

    assert response.status_code == 200
    assert response.data["count"] == 0
    assert response.data["results"] == []


def test_tag_filter_does_not_duplicate_quizzes_with_extra_tags():
    music = TagFactory(slug="music")
    art = TagFactory(slug="art")
    _published(title="Both", tags=[music, art])

    response = _client().get(LIST_URL, {"tags": "music,art"})

    assert response.data["count"] == 1
    assert len(response.data["results"][0]["tags"]) == 2


def test_difficulty_filter_returns_matching_quizzes_only():
    _published(title="Easy one", difficulty=QuizDifficulty.EASY)
    _published(title="Hard one", difficulty=QuizDifficulty.DIFFICULT)

    response = _client().get(LIST_URL, {"difficulty": "difficult"})

    assert _titles(response) == ["Hard one"]


def test_invalid_difficulty_returns_400():
    response = _client().get(LIST_URL, {"difficulty": "impossible"})

    assert response.status_code == 400


def test_search_matches_title_case_insensitively():
    _published(title="Afrobeat Legends")
    _published(title="Highlife Classics")

    response = _client().get(LIST_URL, {"search": "AFROBEAT"})

    assert _titles(response) == ["Afrobeat Legends"]


def test_search_and_filters_combine():
    music = TagFactory(slug="music")
    _published(title="Music Basics", difficulty=QuizDifficulty.EASY, tags=[music])
    _published(title="Music Masters", difficulty=QuizDifficulty.DIFFICULT, tags=[music])
    _published(title="Art Masters", difficulty=QuizDifficulty.DIFFICULT)

    response = _client().get(
        LIST_URL,
        {"search": "masters", "difficulty": "difficult", "tags": "music"},
    )

    assert _titles(response) == ["Music Masters"]


def test_default_ordering_is_newest_first():
    old = _published(title="Old")
    new = _published(title="New")
    _set_created_at(old, days_ago=5)
    _set_created_at(new, days_ago=1)

    response = _client().get(LIST_URL)

    assert _titles(response) == ["New", "Old"]


@pytest.mark.parametrize(
    ("ordering", "expected"),
    [
        ("title", ["Alpha", "Bravo", "Charlie"]),
        ("-title", ["Charlie", "Bravo", "Alpha"]),
        ("created_at", ["Bravo", "Charlie", "Alpha"]),
        ("-created_at", ["Alpha", "Charlie", "Bravo"]),
    ],
)
def test_supported_orderings(ordering: str, expected: list[str]):
    alpha = _published(title="Alpha")
    bravo = _published(title="Bravo")
    charlie = _published(title="Charlie")
    _set_created_at(alpha, days_ago=1)
    _set_created_at(charlie, days_ago=2)
    _set_created_at(bravo, days_ago=3)

    response = _client().get(LIST_URL, {"ordering": ordering})

    assert response.status_code == 200
    assert _titles(response) == expected


@pytest.mark.parametrize("ordering", ["difficulty", "-question_count", "bogus", ""])
def test_unsupported_ordering_falls_back_to_default(ordering: str):
    old = _published(title="Old")
    new = _published(title="New")
    _set_created_at(old, days_ago=5)
    _set_created_at(new, days_ago=1)

    response = _client().get(LIST_URL, {"ordering": ordering})

    assert response.status_code == 200
    assert _titles(response) == ["New", "Old"]


def test_pagination_envelope_and_next_previous_links_keep_filters():
    music = TagFactory(slug="music")
    for index in range(5):
        _published(
            title=f"Music {index}",
            difficulty=QuizDifficulty.EASY,
            tags=[music],
        )
    _published(title="Other", difficulty=QuizDifficulty.DIFFICULT)
    client = _client()

    first = client.get(
        LIST_URL,
        {"tags": "music", "difficulty": "easy", "ordering": "title", "page_size": 2},
    )

    assert first.status_code == 200
    assert first.data["count"] == 5
    assert first.data["previous"] is None
    assert len(first.data["results"]) == 2
    next_url = urlparse(first.data["next"])
    assert next_url.path == LIST_URL
    assert parse_qs(next_url.query) == {
        "tags": ["music"],
        "difficulty": ["easy"],
        "ordering": ["title"],
        "page_size": ["2"],
        "page": ["2"],
    }

    second = client.get(first.data["next"])
    assert _titles(second) == ["Music 2", "Music 3"]
    previous_url = urlparse(second.data["previous"])
    assert parse_qs(previous_url.query)["page"] == ["1"]
    assert parse_qs(previous_url.query)["tags"] == ["music"]

    last = client.get(second.data["next"])
    assert _titles(last) == ["Music 4"]
    assert last.data["next"] is None


def test_page_beyond_the_last_returns_empty_results():
    _published()

    response = _client().get(LIST_URL, {"page": 3})

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"] == []
    assert response.data["next"] is None
    assert response.data["previous"] is not None


def test_default_page_size_is_20():
    for _ in range(21):
        _published()

    response = _client().get(LIST_URL)

    assert response.data["count"] == 21
    assert len(response.data["results"]) == 20
    assert response.data["next"] is not None


def test_page_size_is_capped_at_100():
    Quiz.objects.bulk_create(
        [
            Quiz(title=f"Bulk {n}", question_count=3, is_published=True)
            for n in range(101)
        ]
    )

    response = _client().get(LIST_URL, {"page_size": 500})

    assert response.status_code == 200
    assert response.data["count"] == 101
    assert len(response.data["results"]) == 100
    assert parse_qs(urlparse(response.data["next"]).query)["page_size"] == ["100"]


@pytest.mark.parametrize("params", [{"page": 0}, {"page_size": 0}, {"page": "x"}])
def test_invalid_pagination_params_return_400(params: dict[str, Any]):
    response = _client().get(LIST_URL, params)

    assert response.status_code == 400


# --- Tag list (FR-22) -------------------------------------------------------


@pytest.mark.usefixtures("no_tags")
def test_tag_list_is_ordered_by_name_for_any_authenticated_user():
    TagFactory(name="Zulu", slug="zulu")
    TagFactory(name="Alpha", slug="alpha")
    TagFactory(name="Mike", slug="mike")

    response = _client().get(TAGS_URL)

    assert response.status_code == 200
    assert set(response.data) == {"count", "next", "previous", "results"}
    assert [item["name"] for item in response.data["results"]] == [
        "Alpha",
        "Mike",
        "Zulu",
    ]
    assert set(response.data["results"][0]) == {
        "id",
        "name",
        "slug",
        "kind",
        "colour",
        "position",
    }


def test_tag_list_search_matches_name_case_insensitively():
    TagFactory(name="Afrobeat", slug="afrobeat")
    TagFactory(name="Highlife", slug="highlife")

    response = _client().get(TAGS_URL, {"search": "AFRO"})

    assert [item["name"] for item in response.data["results"]] == ["Afrobeat"]


@pytest.mark.usefixtures("no_tags")
def test_tag_list_includes_tags_not_used_by_published_quizzes():
    TagFactory(name="Unused", slug="unused")

    response = _client().get(TAGS_URL)

    assert response.data["count"] == 1


def test_tag_list_pagination_keeps_search_in_next_url():
    for index in range(3):
        TagFactory(name=f"Music {index}", slug=f"music-{index}")
    TagFactory(name="Art", slug="art")

    response = _client().get(TAGS_URL, {"search": "music", "page_size": 2})

    assert response.data["count"] == 3
    assert len(response.data["results"]) == 2
    query = parse_qs(urlparse(response.data["next"]).query)
    assert query["search"] == ["music"]
    assert query["page"] == ["2"]


# --- Quiz detail (FR-23) ----------------------------------------------------


def test_detail_returns_published_quiz_with_documented_shape():
    tag = TagFactory(name="History", slug="history")
    quiz = _published(
        title="Kings",
        difficulty=QuizDifficulty.INTERMEDIATE,
        question_count=4,
        tags=[tag],
    )

    response = _client().get(f"{LIST_URL}{quiz.pk}/")

    assert response.status_code == 200
    assert set(response.data) == QUIZ_KEYS
    assert response.data["id"] == quiz.pk
    assert response.data["title"] == "Kings"
    assert response.data["difficulty"] == "intermediate"
    assert response.data["question_count"] == 4
    assert response.data["tags"] == [
        {
            "id": tag.pk,
            "name": "History",
            "slug": "history",
            "kind": "other",
            "colour": "",
            "position": 0,
        }
    ]


def test_detail_of_unpublished_quiz_returns_404():
    quiz = QuizFactory(is_published=False)

    response = _client().get(f"{LIST_URL}{quiz.pk}/")

    assert response.status_code == 404


def test_detail_of_missing_quiz_returns_404():
    response = _client().get(f"{LIST_URL}999999/")

    assert response.status_code == 404


# --- No question or choice data ---------------------------------------------


def test_no_browse_response_exposes_question_or_choice_data():
    tag = TagFactory()
    quiz = make_published_quiz(question_count=3, pool_size=5)
    quiz.tags.set([tag])
    QuizQuestionFactory(quiz=quiz)
    client = _client()

    responses = [
        client.get(LIST_URL),
        client.get(LIST_URL, {"tags": tag.slug}),
        client.get(TAGS_URL),
        client.get(f"{LIST_URL}{quiz.pk}/"),
    ]

    for response in responses:
        assert response.status_code == 200
        assert not _walk_keys(response.json()) & FORBIDDEN_KEYS


def test_list_has_the_callers_own_progress():
    """Best completed score and unfinished attempts, never another user's."""

    user = UserFactory()
    played, started, untouched = (_published(title=t) for t in ("A", "B", "C"))

    def completed(who: Any, correct: int, total: int) -> None:
        QuizAttemptFactory(
            quiz=played,
            user=who,
            status=AttemptStatus.COMPLETED,
            correct_count=correct,
            total_questions=total,
        )

    completed(user, 3, 4)
    completed(user, 4, 10)
    completed(user, 1, 4)
    completed(UserFactory(), 4, 4)
    QuizAttemptFactory(quiz=played, user=user, status=AttemptStatus.ABANDONED)
    QuizAttemptFactory(quiz=started, user=user)
    QuizAttemptFactory(quiz=untouched, user=UserFactory())

    results = _client(user).get(LIST_URL, {"ordering": "title"}).json()["results"]

    assert [
        (
            item["best_correct_count"],
            item["best_total_questions"],
            item["has_attempt_in_progress"],
        )
        for item in results
    ] == [(3, 4, False), (None, None, True), (None, None, False)]
