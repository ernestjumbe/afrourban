"""Services for quiz bookmarks.

Bookmarks are private. Do not log who bookmarked what.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from apps.quizzes.models import Quiz, QuizBookmark

if TYPE_CHECKING:
    from apps.users.models import CustomUser


def quiz_bookmark_add(*, user: CustomUser, quiz: Quiz) -> None:
    """Bookmark a quiz. Does nothing when the user already did."""

    QuizBookmark.objects.get_or_create(user=user, quiz=quiz)


def quiz_bookmark_remove(*, user: CustomUser, quiz_id: int) -> None:
    """Remove the user's bookmark, if there is one. The quiz may be unpublished."""

    # Asking for the quiz by its key also copes with a number too large to store.
    QuizBookmark.objects.filter(
        user=user, quiz__in=Quiz.objects.filter(pk=quiz_id)
    ).delete()
