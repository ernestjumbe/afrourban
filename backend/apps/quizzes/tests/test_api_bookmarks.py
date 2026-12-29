"""API tests for quiz bookmarks, which only their owner may see."""

from __future__ import annotations

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.members.tests.factories import MemberFactory
from apps.places.models import Country
from apps.quizzes.models import AttemptStatus, Quiz, QuizBookmark
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    QuizBookmarkFactory,
    QuizFactory,
    TagFactory,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

QUIZZES = "/api/v1/quizzes/"
BOOKMARKS = f"{QUIZZES}bookmarks/"
YES = (200, {"is_bookmarked": True})
NO = (200, {"is_bookmarked": False})


@pytest.fixture
def user() -> CustomUser:
    return UserFactory.create()


@pytest.fixture
def quiz() -> Quiz:
    return QuizFactory.create(is_published=True)


def client_for(user: CustomUser) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def bookmark_url(quiz_id: int) -> str:
    return f"{QUIZZES}{quiz_id}/bookmark/"


def answer(response) -> tuple[int, dict]:
    return response.status_code, response.json()


def test_every_method_requires_authentication(quiz):
    client = APIClient()

    assert client.get(BOOKMARKS).status_code == 401
    assert client.get(bookmark_url(quiz.pk)).status_code == 401
    assert client.post(bookmark_url(quiz.pk)).status_code == 401
    assert client.delete(bookmark_url(quiz.pk)).status_code == 401
    assert not QuizBookmark.objects.exists()


def test_adds_and_removes_a_bookmark_any_number_of_times(user, quiz):
    client = client_for(user)
    url = bookmark_url(quiz.pk)
    assert answer(client.get(url)) == NO

    for _ in range(2):
        assert answer(client.post(url)) == YES
    assert answer(client.get(url)) == YES
    assert QuizBookmark.objects.filter(user=user, quiz=quiz).count() == 1

    for _ in range(2):
        assert answer(client.delete(url)) == NO
    assert answer(client.get(url)) == NO
    assert not QuizBookmark.objects.exists()


@pytest.mark.parametrize("quiz_id", [404, 10**30])
def test_an_unknown_quiz(user, quiz_id):
    client = client_for(user)

    assert client.post(bookmark_url(quiz_id)).status_code == 404
    assert answer(client.get(bookmark_url(quiz_id))) == NO
    assert answer(client.delete(bookmark_url(quiz_id))) == NO


def test_an_unpublished_quiz_answers_like_an_unknown_one(user):
    client = client_for(user)
    url = bookmark_url(QuizFactory.create(is_published=False).pk)

    refused = client.post(url)

    unknown = client.post(bookmark_url(404))
    assert refused.status_code == unknown.status_code == 404
    # The rest of the body only repeats the address.
    for key in ("title", "detail", "code"):
        assert refused.json()[key] == unknown.json()[key]
    assert answer(client.get(url)) == NO
    assert answer(client.delete(url)) == NO


def test_a_bookmark_of_an_unpublished_quiz_can_be_removed(user):
    quiz = QuizBookmarkFactory.create(user=user, quiz__is_published=False).quiz
    client = client_for(user)

    assert client.get(BOOKMARKS).json()["count"] == 0
    assert answer(client.delete(bookmark_url(quiz.pk))) == NO
    assert not QuizBookmark.objects.exists()


def test_lists_bookmarks_in_pages_with_progress(user):
    played, open_quiz, new = QuizFactory.create_batch(3, is_published=True)
    for quiz in (new, open_quiz, played):
        QuizBookmarkFactory.create(user=user, quiz=quiz)
    QuizAttemptFactory.create(
        user=user, quiz=played, status=AttemptStatus.COMPLETED, correct_count=2
    )
    QuizAttemptFactory.create(user=user, quiz=open_quiz)
    client = client_for(user)

    first = client.get(BOOKMARKS, {"page_size": 2}).json()
    second = client.get(first["next"]).json()

    assert (first["count"], first["previous"], second["next"]) == (3, None, None)
    results = first["results"] + second["results"]
    assert [item["id"] for item in results] == [played.pk, open_quiz.pk, new.pk]
    assert [
        (
            item["best_correct_count"],
            item["best_total_questions"],
            item["has_attempt_in_progress"],
        )
        for item in results
    ] == [(2, 3, False), (None, None, True), (None, None, False)]
    # The same form as in the list of all quizzes.
    everything = client.get(QUIZZES).json()["results"]
    assert {item["id"]: item for item in results} == {
        item["id"]: item for item in everything
    }


@pytest.mark.parametrize("params", [{"page": 0}, {"page_size": "many"}])
def test_rejects_wrong_list_parameters(user, params):
    assert client_for(user).get(BOOKMARKS, params).status_code == 400


def test_nobody_else_learns_of_a_bookmark(user, quiz):
    other = client_for(UserFactory.create())
    public = APIClient().get(f"{QUIZZES}{quiz.pk}/").json()
    listed = other.get(QUIZZES).json()

    QuizBookmarkFactory.create(user=user, quiz=quiz)

    own = other.get(BOOKMARKS, {"user": user.pk, "username": user.username}).json()
    assert (own["count"], own["results"]) == (0, [])
    assert answer(other.get(bookmark_url(quiz.pk))) == NO
    assert APIClient().get(f"{QUIZZES}{quiz.pk}/").json() == public
    assert other.get(QUIZZES).json() == listed
    # Removing one's own, which does not exist, leaves the other alone.
    assert answer(other.delete(bookmark_url(quiz.pk))) == NO
    assert QuizBookmark.objects.count() == 1


def test_other_answers_do_not_mention_bookmarks(quiz):
    member = MemberFactory.create()
    QuizBookmarkFactory.create(user=member, quiz=quiz)
    client = client_for(member)

    for path in (
        f"{QUIZZES}{quiz.pk}/",
        QUIZZES,
        f"/api/v1/members/{member.username}/",
    ):
        response = client.get(path)
        assert response.status_code == 200
        assert "bookmark" not in response.content.decode()


def test_query_count_does_not_grow_with_bookmarks(user):
    client = client_for(user)
    country = Country.objects.first()

    def bookmark_quizzes(count: int) -> None:
        for _ in range(count):
            quiz = QuizBookmarkFactory.create(user=user).quiz
            quiz.tags.add(TagFactory.create())
            if country is not None:
                quiz.countries.add(country)

    def queries() -> int:
        with CaptureQueriesContext(connection) as captured:
            assert client.get(BOOKMARKS).status_code == 200
        return len(captured)

    bookmark_quizzes(1)
    one = queries()
    bookmark_quizzes(19)

    assert client.get(BOOKMARKS).json()["count"] == 20
    assert queries() == one
