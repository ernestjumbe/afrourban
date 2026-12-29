"""Service tests for quiz bookmarks."""

from __future__ import annotations

import pytest

from apps.quizzes.bookmark_services import quiz_bookmark_add, quiz_bookmark_remove
from apps.quizzes.models import QuizBookmark
from apps.quizzes.tests.factories import QuizBookmarkFactory, QuizFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_adding_twice_leaves_one_bookmark():
    user = UserFactory()
    quiz = QuizFactory(is_published=True)

    quiz_bookmark_add(user=user, quiz=quiz)
    quiz_bookmark_add(user=user, quiz=quiz)

    bookmark = QuizBookmark.objects.get()
    assert (bookmark.user, bookmark.quiz) == (user, quiz)


@pytest.mark.parametrize("is_published", [True, False])
def test_removing_twice_succeeds(is_published):
    bookmark = QuizBookmarkFactory(quiz__is_published=is_published)

    quiz_bookmark_remove(user=bookmark.user, quiz_id=bookmark.quiz_id)
    quiz_bookmark_remove(user=bookmark.user, quiz_id=bookmark.quiz_id)

    assert not QuizBookmark.objects.exists()


def test_removing_leaves_other_bookmarks_alone():
    bookmark = QuizBookmarkFactory()
    same_quiz = QuizBookmarkFactory(quiz=bookmark.quiz)
    same_user = QuizBookmarkFactory(user=bookmark.user)

    quiz_bookmark_remove(user=bookmark.user, quiz_id=bookmark.quiz_id)

    assert set(QuizBookmark.objects.all()) == {same_quiz, same_user}


def test_a_number_too_large_to_store_removes_nothing():
    bookmark = QuizBookmarkFactory()

    quiz_bookmark_remove(user=bookmark.user, quiz_id=10**30)

    assert QuizBookmark.objects.exists()
