"""Model tests for quiz bookmarks."""

from __future__ import annotations

import pytest
from django.contrib import admin
from django.db import IntegrityError, transaction

from apps.quizzes.models import Quiz, QuizBookmark
from apps.quizzes.services import quiz_delete
from apps.quizzes.tests.factories import QuizBookmarkFactory

pytestmark = pytest.mark.django_db


def test_a_user_has_one_bookmark_for_each_quiz():
    bookmark = QuizBookmarkFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        QuizBookmarkFactory(user=bookmark.user, quiz=bookmark.quiz)

    QuizBookmarkFactory(user=bookmark.user)
    QuizBookmarkFactory(quiz=bookmark.quiz)
    assert QuizBookmark.objects.count() == 3


@pytest.mark.parametrize("related", ["user", "quiz"])
def test_a_bookmark_goes_with_its_user_or_quiz(related):
    bookmark = QuizBookmarkFactory()
    other = QuizBookmarkFactory()

    getattr(bookmark, related).delete()

    assert list(QuizBookmark.objects.all()) == [other]


def test_a_bookmark_does_not_stop_staff_from_deleting_a_quiz():
    quiz = QuizBookmarkFactory().quiz

    quiz_delete(quiz=quiz)

    assert not Quiz.objects.exists()
    assert not QuizBookmark.objects.exists()


def test_the_text_of_a_bookmark_names_nobody():
    bookmark = QuizBookmarkFactory()

    assert str(bookmark) == f"QuizBookmark({bookmark.pk})"


def test_bookmarks_are_not_in_the_admin():
    assert not admin.site.is_registered(QuizBookmark)
