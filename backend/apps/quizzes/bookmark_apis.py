"""API views for quiz bookmarks, which only their owner may see.

They have their own file because ``config/sentry.py`` removes the variables from every
error report that comes from it. Nothing here is logged.
"""

from __future__ import annotations

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.pagination import PageQuerySerializer, page_payload
from apps.quizzes.bookmark_services import quiz_bookmark_add, quiz_bookmark_remove
from apps.quizzes.models import Quiz
from apps.quizzes.selectors import (
    bookmarked_quiz_list,
    quiz_get_by_id,
    quiz_is_bookmarked,
    quiz_list_with_progress,
)
from apps.quizzes.serializers import (
    QuizBookmarkListSerializer,
    QuizBookmarkSerializer,
    QuizWithProgressSerializer,
)

TAGS = ["Quizzes"]
UNAUTHORIZED = {
    status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
        description="Authentication credentials were not provided."
    )
}


class QuizBookmarkCollectionApi(APIView):
    """GET /api/v1/quizzes/bookmarks/"""

    permission_classes = [IsAuthenticated]
    serializer_class = QuizBookmarkListSerializer

    @extend_schema(
        summary="List the quizzes the caller has bookmarked",
        description=(
            "Newest bookmark first. Unpublished quizzes are left out. Bookmarks are "
            "private: there is no way to ask for someone else's."
        ),
        operation_id="quizzes_bookmarks_list",
        parameters=[PageQuerySerializer],
        responses={
            status.HTTP_200_OK: QuizBookmarkListSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Invalid query parameters."
            ),
            **UNAUTHORIZED,
        },
        tags=TAGS,
    )
    def get(self, request: Request) -> Response:
        """List the caller's bookmarked quizzes with their own progress on each."""

        query = PageQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        page = query.validated_data["page"]
        page_size = query.validated_data["page_size"]
        start = (page - 1) * page_size

        bookmarked = bookmarked_quiz_list(user=request.user)
        quizzes = quiz_list_with_progress(queryset=bookmarked, user=request.user)
        serializer = QuizWithProgressSerializer(
            quizzes[start : start + page_size], many=True, context={"request": request}
        )
        return Response(
            page_payload(
                request=request,
                page=page,
                page_size=page_size,
                count=bookmarked.count(),
                results=serializer.data,
            )
        )


class QuizBookmarkApi(APIView):
    """GET, POST and DELETE /api/v1/quizzes/{quiz_id}/bookmark/

    The quiz itself does not say whether it is bookmarked, because
    ``GET /api/v1/quizzes/{quiz_id}/`` is public and does not know who asks.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = QuizBookmarkSerializer

    @extend_schema(
        summary="Say whether the caller has bookmarked a quiz",
        description="Answers `false` too when there is no such quiz.",
        operation_id="quizzes_bookmark_retrieve",
        responses={status.HTTP_200_OK: QuizBookmarkSerializer, **UNAUTHORIZED},
        tags=TAGS,
    )
    def get(self, request: Request, quiz_id: int) -> Response:
        """Return the state of the caller's own bookmark."""

        return _state(quiz_is_bookmarked(user=request.user, quiz_id=quiz_id))

    @extend_schema(
        summary="Bookmark a quiz",
        description="Bookmarking twice changes nothing and succeeds.",
        operation_id="quizzes_bookmark_create",
        request=None,
        responses={
            status.HTTP_200_OK: QuizBookmarkSerializer,
            status.HTTP_404_NOT_FOUND: OpenApiResponse(description="Quiz not found."),
            **UNAUTHORIZED,
        },
        tags=TAGS,
    )
    def post(self, request: Request, quiz_id: int) -> Response:
        """Bookmark one published quiz."""

        try:
            quiz = quiz_get_by_id(quiz_id=quiz_id, published_only=True)
        except Quiz.DoesNotExist as exc:
            raise NotFound("Quiz not found.") from exc
        quiz_bookmark_add(user=request.user, quiz=quiz)
        return _state(True)

    @extend_schema(
        summary="Remove a quiz bookmark",
        description="Succeeds too when there is no such bookmark or quiz.",
        operation_id="quizzes_bookmark_destroy",
        request=None,
        responses={status.HTTP_200_OK: QuizBookmarkSerializer, **UNAUTHORIZED},
        tags=TAGS,
    )
    def delete(self, request: Request, quiz_id: int) -> Response:
        """Remove the caller's bookmark of one quiz."""

        quiz_bookmark_remove(user=request.user, quiz_id=quiz_id)
        return _state(False)


def _state(is_bookmarked: bool) -> Response:
    return Response(QuizBookmarkSerializer({"is_bookmarked": is_bookmarked}).data)
