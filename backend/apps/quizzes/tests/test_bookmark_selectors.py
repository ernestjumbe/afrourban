"""Selector tests for quiz bookmarks."""

from __future__ import annotations

import pytest

from apps.quizzes.models import AttemptStatus, Quiz
from apps.quizzes.selectors import (
    bookmarked_quiz_list,
    quiz_is_bookmarked,
    quiz_list_with_progress,
)
from apps.quizzes.services import quiz_publish, quiz_unpublish
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    QuizBookmarkFactory,
    TagFactory,
    make_published_quiz,
)
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _bookmarked(user, **quiz_fields) -> Quiz:
    return QuizBookmarkFactory.create(user=user, **quiz_fields).quiz


def test_the_newest_bookmark_comes_first():
    user = UserFactory()
    older_quiz = make_published_quiz()
    newer_quiz = make_published_quiz()

    QuizBookmarkFactory(user=user, quiz=newer_quiz)
    QuizBookmarkFactory(user=user, quiz=older_quiz)

    assert list(bookmarked_quiz_list(user=user)) == [older_quiz, newer_quiz]


def test_an_unpublished_quiz_leaves_and_returns():
    user = UserFactory()
    kept = _bookmarked(user)
    quiz = make_published_quiz()
    QuizBookmarkFactory(user=user, quiz=quiz)

    quiz_unpublish(quiz=quiz)
    assert list(bookmarked_quiz_list(user=user)) == [kept]
    assert bookmarked_quiz_list(user=user).count() == 1

    quiz_publish(quiz=quiz)
    assert list(bookmarked_quiz_list(user=user)) == [quiz, kept]
    assert bookmarked_quiz_list(user=user).count() == 2


def test_only_the_users_own_bookmarks_count():
    user, other = UserFactory(), UserFactory()
    mine = _bookmarked(user)
    theirs = _bookmarked(other)
    QuizBookmarkFactory(user=other, quiz=mine)

    assert list(bookmarked_quiz_list(user=user)) == [mine]
    assert quiz_is_bookmarked(user=user, quiz_id=mine.pk) is True
    assert quiz_is_bookmarked(user=user, quiz_id=theirs.pk) is False


def test_an_unknown_quiz_is_not_bookmarked():
    user = QuizBookmarkFactory.create().user

    assert quiz_is_bookmarked(user=user, quiz_id=404) is False
    assert quiz_is_bookmarked(user=user, quiz_id=10**30) is False


def test_bookmarks_and_tags_do_not_change_the_counts_or_the_progress():
    user = UserFactory()
    quiz = make_published_quiz(question_count=3, pool_size=5)
    quiz.tags.add(*TagFactory.create_batch(3))
    QuizBookmarkFactory(user=user, quiz=quiz)
    QuizBookmarkFactory.create_batch(3, quiz=quiz)
    QuizAttemptFactory(
        user=user, quiz=quiz, status=AttemptStatus.COMPLETED, correct_count=2
    )

    [found] = quiz_list_with_progress(
        queryset=bookmarked_quiz_list(user=user), user=user
    )

    assert found.active_question_count == 5
    assert (found.best_correct_count, found.best_total_questions) == (2, 3)
    assert found.has_attempt_in_progress is False
