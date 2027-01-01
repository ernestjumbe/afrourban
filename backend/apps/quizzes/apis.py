"""Staff API views for quiz authoring."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ObjectDoesNotExist
from django.http import QueryDict
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.quizzes.models import Choice, Question, Quiz, QuizAttempt, Tag
from apps.quizzes.permissions import STAFF_PERMISSION_CLASSES, StaffModelPermissionMixin
from apps.quizzes.sample_question_services import (
    sample_question_count_answer,
    sample_question_count_event,
)
from apps.quizzes.selectors import (
    attempt_get_for_user,
    attempt_list_for_user,
    choice_get_by_id,
    question_get_by_id,
    question_list,
    question_of_the_day_choices,
    question_of_the_day_get,
    quiz_filter_options,
    quiz_get_by_id,
    quiz_list,
    quiz_list_with_progress,
    quizzes_not_played,
    tag_get_by_id,
    tag_list,
)
from apps.quizzes.serializers import (
    AnswerInputSerializer,
    AttemptAnswerResultSerializer,
    AttemptDetailSerializer,
    AttemptListItemSerializer,
    AttemptListQuerySerializer,
    AttemptListResponseSerializer,
    AttemptQuestionServedSerializer,
    AttemptStartSerializer,
    QuestionOfTheDayEventSerializer,
    QuestionOfTheDayResultSerializer,
    QuestionOfTheDaySerializer,
    QuizFilterOptionsSerializer,
    QuizListItemSerializer,
    QuizListQuerySerializer,
    QuizListResponseSerializer,
    QuizWithProgressSerializer,
    TagListQuerySerializer,
    TagListResponseSerializer,
    TagSummarySerializer,
    AdminChoiceCreateInputSerializer,
    AdminChoiceSerializer,
    AdminChoiceUpdateInputSerializer,
    AdminQuestionCreateInputSerializer,
    AdminQuestionListQuerySerializer,
    AdminQuestionListResponseSerializer,
    AdminQuestionSerializer,
    AdminQuestionUpdateInputSerializer,
    AdminQuizCreateInputSerializer,
    AdminQuizListQuerySerializer,
    AdminQuizListResponseSerializer,
    AdminQuizQuestionsAttachInputSerializer,
    AdminQuizSerializer,
    AdminQuizUpdateInputSerializer,
    AdminTagInputSerializer,
    AdminTagListQuerySerializer,
    AdminTagListResponseSerializer,
    AdminTagSerializer,
    AdminTagUpdateInputSerializer,
)
from apps.quizzes.services import (
    attempt_abandon,
    attempt_answer,
    attempt_serve_next_question,
    attempt_start,
    choice_create,
    choice_delete,
    choice_update,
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

TAGS_TAG = ["Admin Quiz Tags"]
QUESTIONS_TAG = ["Admin Quiz Questions"]
CHOICES_TAG = ["Admin Quiz Choices"]
QUIZZES_TAG = ["Admin Quizzes"]

_ERROR_DESCRIPTIONS = {
    status.HTTP_400_BAD_REQUEST: "Invalid input or a rule about the shape of the data.",
    status.HTTP_401_UNAUTHORIZED: "Authentication credentials were not provided.",
    status.HTTP_403_FORBIDDEN: "Staff access with the required model permission is needed.",
    status.HTTP_404_NOT_FOUND: "The resource was not found.",
    status.HTTP_409_CONFLICT: "The current state forbids the request.",
}


def _responses(success: dict[int, Any], *error_codes: int) -> dict[int, Any]:
    """Build a spectacular ``responses`` mapping with Problem Details errors."""

    responses = dict(success)
    for code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN, *error_codes):
        responses[code] = OpenApiResponse(description=_ERROR_DESCRIPTIONS[code])
    return responses


BAD_REQUEST = status.HTTP_400_BAD_REQUEST
NOT_FOUND = status.HTTP_404_NOT_FOUND
CONFLICT = status.HTTP_409_CONFLICT


def _build_pagination_url(*, request: Request, page: int, page_size: int) -> str:
    """Build a pagination URL while preserving active collection filters."""

    query_params: QueryDict = request.query_params.copy()
    query_params["page"] = str(page)
    query_params["page_size"] = str(page_size)
    return f"{request.build_absolute_uri(request.path)}?{query_params.urlencode()}"


def _paginated_response(
    *,
    request: Request,
    queryset: Any,
    page: int,
    page_size: int,
    serializer_class: type[Any],
) -> Response:
    """Slice a queryset and return the standard pagination envelope."""

    count = queryset.count()
    start = (page - 1) * page_size
    end = start + page_size
    serializer = serializer_class(
        queryset[start:end], many=True, context={"request": request}
    )
    return Response(
        {
            "count": count,
            "next": _build_pagination_url(
                request=request, page=page + 1, page_size=page_size
            )
            if end < count
            else None,
            "previous": _build_pagination_url(
                request=request, page=page - 1, page_size=page_size
            )
            if page > 1
            else None,
            "results": serializer.data,
        },
        status=status.HTTP_200_OK,
    )


def _get_tag_or_404(*, tag_id: int) -> Tag:
    try:
        return tag_get_by_id(tag_id=tag_id)
    except Tag.DoesNotExist as exc:
        raise NotFound("Tag not found.") from exc


def _get_question_or_404(*, question_id: int) -> Question:
    try:
        return question_get_by_id(question_id=question_id)
    except Question.DoesNotExist as exc:
        raise NotFound("Question not found.") from exc


def _get_choice_or_404(*, question_id: int, choice_id: int) -> Choice:
    try:
        return choice_get_by_id(question_id=question_id, choice_id=choice_id)
    except Choice.DoesNotExist as exc:
        raise NotFound("Choice not found.") from exc


def _get_quiz_or_404(*, quiz_id: int) -> Quiz:
    try:
        return quiz_get_by_id(quiz_id=quiz_id)
    except Quiz.DoesNotExist as exc:
        raise NotFound("Quiz not found.") from exc


def _question_response(
    *, request: Request, question_id: int, status_code: int = status.HTTP_200_OK
) -> Response:
    """Re-fetch a question through the selector and serialize it."""

    question = _get_question_or_404(question_id=question_id)
    serializer = AdminQuestionSerializer(question, context={"request": request})
    return Response(serializer.data, status=status_code)


def _quiz_response(
    *, request: Request, quiz_id: int, status_code: int = status.HTTP_200_OK
) -> Response:
    """Re-fetch a quiz through the selector and serialize it."""

    quiz = _get_quiz_or_404(quiz_id=quiz_id)
    serializer = AdminQuizSerializer(quiz, context={"request": request})
    return Response(serializer.data, status=status_code)


# Tags


class AdminTagCollectionApi(StaffModelPermissionMixin, APIView):
    """Staff tag collection.

    GET /api/v1/admin/quizzes/tags/
    POST /api/v1/admin/quizzes/tags/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"GET": "quizzes.view_tag", "POST": "quizzes.add_tag"}
    serializer_class = AdminTagSerializer

    @extend_schema(
        summary="List tags",
        parameters=[AdminTagListQuerySerializer],
        responses=_responses(
            {status.HTTP_200_OK: AdminTagListResponseSerializer}, BAD_REQUEST
        ),
        tags=TAGS_TAG,
    )
    def get(self, request: Request) -> Response:
        """List tags ordered by name."""

        query = AdminTagListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        queryset = tag_list(
            search=query.validated_data.get("search"),
            kind=query.validated_data.get("kind"),
        )
        return _paginated_response(
            request=request,
            queryset=queryset,
            page=query.validated_data["page"],
            page_size=query.validated_data["page_size"],
            serializer_class=AdminTagSerializer,
        )

    @extend_schema(
        summary="Create a tag",
        request=AdminTagInputSerializer,
        responses=_responses(
            {status.HTTP_201_CREATED: AdminTagSerializer}, BAD_REQUEST
        ),
        tags=TAGS_TAG,
    )
    def post(self, request: Request) -> Response:
        """Create a tag. The slug is generated from the name."""

        input_serializer = AdminTagInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        tag = tag_create(**input_serializer.validated_data)
        tag = _get_tag_or_404(tag_id=tag.pk)
        return Response(
            AdminTagSerializer(tag, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class AdminTagDetailApi(StaffModelPermissionMixin, APIView):
    """Staff tag detail.

    PATCH /api/v1/admin/quizzes/tags/{tag_id}/
    DELETE /api/v1/admin/quizzes/tags/{tag_id}/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {
        "PATCH": "quizzes.change_tag",
        "DELETE": "quizzes.delete_tag",
    }
    serializer_class = AdminTagSerializer

    @extend_schema(
        summary="Update a tag",
        description=(
            "Only supplied fields change. A new name changes the slug. A tag that stops "
            "being a topic loses its colour. The default topic keeps its kind."
        ),
        request=AdminTagUpdateInputSerializer,
        responses=_responses(
            {status.HTTP_200_OK: AdminTagSerializer}, BAD_REQUEST, NOT_FOUND, CONFLICT
        ),
        tags=TAGS_TAG,
    )
    def patch(self, request: Request, tag_id: int) -> Response:
        """Update the supplied tag fields."""

        tag = _get_tag_or_404(tag_id=tag_id)
        input_serializer = AdminTagUpdateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        if input_serializer.validated_data:
            tag_update(tag=tag, **input_serializer.validated_data)
        tag = _get_tag_or_404(tag_id=tag_id)
        return Response(
            AdminTagSerializer(tag, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Delete a tag",
        description="The default topic cannot be deleted.",
        responses=_responses({status.HTTP_204_NO_CONTENT: None}, NOT_FOUND, CONFLICT),
        tags=TAGS_TAG,
    )
    def delete(self, request: Request, tag_id: int) -> Response:
        """Delete a tag. It is removed from every quiz and question."""

        tag = _get_tag_or_404(tag_id=tag_id)
        tag_delete(tag=tag)
        return Response(status=status.HTTP_204_NO_CONTENT)


# Questions


class AdminQuestionCollectionApi(StaffModelPermissionMixin, APIView):
    """Staff question collection.

    GET /api/v1/admin/quizzes/questions/
    POST /api/v1/admin/quizzes/questions/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {
        "GET": "quizzes.view_question",
        "POST": "quizzes.add_question",
    }
    serializer_class = AdminQuestionSerializer

    @extend_schema(
        summary="List questions",
        operation_id="admin_quizzes_questions_list",
        parameters=[AdminQuestionListQuerySerializer],
        responses=_responses(
            {status.HTTP_200_OK: AdminQuestionListResponseSerializer}, BAD_REQUEST
        ),
        tags=QUESTIONS_TAG,
    )
    def get(self, request: Request) -> Response:
        """List questions with filtering and pagination."""

        query = AdminQuestionListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        queryset = question_list(
            tag_slugs=data.get("tags"),
            is_active=data.get("is_active"),
            difficulty=data.get("difficulty"),
            quiz_id=data.get("quiz_id"),
            search=data.get("search"),
        )
        return _paginated_response(
            request=request,
            queryset=queryset,
            page=data["page"],
            page_size=data["page_size"],
            serializer_class=AdminQuestionSerializer,
        )

    @extend_schema(
        summary="Create a question",
        description=(
            "The question is created inactive and without choices. An image is "
            "`image_upload_id` of a finished upload of kind `quiz_question`, with "
            "`image_description`. `409` when the upload is not ready."
        ),
        request=AdminQuestionCreateInputSerializer,
        responses=_responses(
            {status.HTTP_201_CREATED: AdminQuestionSerializer}, BAD_REQUEST, CONFLICT
        ),
        tags=QUESTIONS_TAG,
    )
    def post(self, request: Request) -> Response:
        """Create an inactive question without choices."""

        input_serializer = AdminQuestionCreateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data
        question = question_create(
            actor=request.user,
            text=data["text"],
            time_limit_seconds=data["time_limit_seconds"],
            difficulty=data.get("difficulty"),
            review_notes=data.get("review_notes"),
            image_upload_id=data.get("image_upload_id"),
            image_description=data.get("image_description"),
            image_credit=data.get("image_credit"),
            tag_ids=data.get("tag_ids"),
        )
        return _question_response(
            request=request,
            question_id=question.pk,
            status_code=status.HTTP_201_CREATED,
        )


class AdminQuestionDetailApi(StaffModelPermissionMixin, APIView):
    """Staff question detail.

    GET /api/v1/admin/quizzes/questions/{question_id}/
    PATCH /api/v1/admin/quizzes/questions/{question_id}/
    DELETE /api/v1/admin/quizzes/questions/{question_id}/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {
        "GET": "quizzes.view_question",
        "PATCH": "quizzes.change_question",
        "DELETE": "quizzes.delete_question",
    }
    serializer_class = AdminQuestionSerializer

    @extend_schema(
        summary="Get a question",
        responses=_responses({status.HTTP_200_OK: AdminQuestionSerializer}, NOT_FOUND),
        tags=QUESTIONS_TAG,
    )
    def get(self, request: Request, question_id: int) -> Response:
        """Return one question with its tags and choices."""

        return _question_response(request=request, question_id=question_id)

    @extend_schema(
        summary="Update a question",
        description=(
            "Only supplied fields change. A supplied `tag_ids` replaces the tag set. "
            "A new image needs its own `image_description`, and empties the old "
            "credit. `409` when the upload is not ready."
        ),
        request=AdminQuestionUpdateInputSerializer,
        responses=_responses(
            {status.HTTP_200_OK: AdminQuestionSerializer},
            BAD_REQUEST,
            NOT_FOUND,
            CONFLICT,
        ),
        tags=QUESTIONS_TAG,
    )
    def patch(self, request: Request, question_id: int) -> Response:
        """Update the supplied question fields."""

        question = _get_question_or_404(question_id=question_id)
        input_serializer = AdminQuestionUpdateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        question_update(
            question=question, actor=request.user, **input_serializer.validated_data
        )
        return _question_response(request=request, question_id=question_id)

    @extend_schema(
        summary="Delete a question",
        responses=_responses({status.HTTP_204_NO_CONTENT: None}, NOT_FOUND, CONFLICT),
        tags=QUESTIONS_TAG,
    )
    def delete(self, request: Request, question_id: int) -> Response:
        """Delete a question that is unused by published quizzes and attempts."""

        question = _get_question_or_404(question_id=question_id)
        question_delete(question=question)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminQuestionActivateApi(StaffModelPermissionMixin, APIView):
    """POST /api/v1/admin/quizzes/questions/{question_id}/activate/"""

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"POST": "quizzes.change_question"}
    serializer_class = AdminQuestionSerializer

    @extend_schema(
        summary="Activate a question",
        request=None,
        responses=_responses(
            {status.HTTP_200_OK: AdminQuestionSerializer}, BAD_REQUEST, NOT_FOUND
        ),
        tags=QUESTIONS_TAG,
    )
    def post(self, request: Request, question_id: int) -> Response:
        """Activate a question with two or more choices and one correct choice."""

        question = _get_question_or_404(question_id=question_id)
        question_activate(question=question)
        return _question_response(request=request, question_id=question_id)


class AdminQuestionDeactivateApi(StaffModelPermissionMixin, APIView):
    """POST /api/v1/admin/quizzes/questions/{question_id}/deactivate/"""

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"POST": "quizzes.change_question"}
    serializer_class = AdminQuestionSerializer

    @extend_schema(
        summary="Deactivate a question",
        request=None,
        responses=_responses(
            {status.HTTP_200_OK: AdminQuestionSerializer}, NOT_FOUND, CONFLICT
        ),
        tags=QUESTIONS_TAG,
    )
    def post(self, request: Request, question_id: int) -> Response:
        """Deactivate a question that is not in a published quiz."""

        question = _get_question_or_404(question_id=question_id)
        question_deactivate(question=question)
        return _question_response(request=request, question_id=question_id)


# Choices


class AdminChoiceCollectionApi(StaffModelPermissionMixin, APIView):
    """POST /api/v1/admin/quizzes/questions/{question_id}/choices/"""

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"POST": "quizzes.add_choice"}
    serializer_class = AdminChoiceSerializer

    @extend_schema(
        summary="Add a choice to a question",
        description=(
            "Send `text`, or `image_upload_id` of a finished upload of kind `quiz_choice`."
        ),
        request=AdminChoiceCreateInputSerializer,
        responses=_responses(
            {status.HTTP_201_CREATED: AdminChoiceSerializer},
            BAD_REQUEST,
            NOT_FOUND,
            CONFLICT,
        ),
        tags=CHOICES_TAG,
    )
    def post(self, request: Request, question_id: int) -> Response:
        """Create a text or image choice."""

        question = _get_question_or_404(question_id=question_id)
        input_serializer = AdminChoiceCreateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data
        choice = choice_create(
            actor=request.user,
            question=question,
            text=data.get("text"),
            image_upload_id=data.get("image_upload_id"),
            is_correct=data["is_correct"],
            position=data["position"],
        )
        choice = _get_choice_or_404(question_id=question_id, choice_id=choice.pk)
        return Response(
            AdminChoiceSerializer(choice, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class AdminChoiceDetailApi(StaffModelPermissionMixin, APIView):
    """Staff choice detail.

    PATCH /api/v1/admin/quizzes/questions/{question_id}/choices/{choice_id}/
    DELETE /api/v1/admin/quizzes/questions/{question_id}/choices/{choice_id}/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {
        "PATCH": "quizzes.change_choice",
        "DELETE": "quizzes.delete_choice",
    }
    serializer_class = AdminChoiceSerializer

    @extend_schema(
        summary="Update a choice",
        description=(
            "Only supplied fields change. Sending `text` removes the image and "
            "sending `image_upload_id` removes the text."
        ),
        request=AdminChoiceUpdateInputSerializer,
        responses=_responses(
            {status.HTTP_200_OK: AdminChoiceSerializer}, BAD_REQUEST, NOT_FOUND
        ),
        tags=CHOICES_TAG,
    )
    def patch(self, request: Request, question_id: int, choice_id: int) -> Response:
        """Update the supplied choice fields."""

        choice = _get_choice_or_404(question_id=question_id, choice_id=choice_id)
        input_serializer = AdminChoiceUpdateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        choice_update(
            actor=request.user, choice=choice, **input_serializer.validated_data
        )
        choice = _get_choice_or_404(question_id=question_id, choice_id=choice_id)
        return Response(
            AdminChoiceSerializer(choice, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Delete a choice",
        responses=_responses(
            {status.HTTP_204_NO_CONTENT: None}, BAD_REQUEST, NOT_FOUND, CONFLICT
        ),
        tags=CHOICES_TAG,
    )
    def delete(self, request: Request, question_id: int, choice_id: int) -> Response:
        """Delete a choice."""

        choice = _get_choice_or_404(question_id=question_id, choice_id=choice_id)
        choice_delete(choice=choice)
        return Response(status=status.HTTP_204_NO_CONTENT)


# Quizzes


class AdminQuizCollectionApi(StaffModelPermissionMixin, APIView):
    """Staff quiz collection.

    GET /api/v1/admin/quizzes/
    POST /api/v1/admin/quizzes/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"GET": "quizzes.view_quiz", "POST": "quizzes.add_quiz"}
    serializer_class = AdminQuizSerializer

    @extend_schema(
        summary="List quizzes",
        operation_id="admin_quizzes_list",
        description="Includes unpublished quizzes.",
        parameters=[AdminQuizListQuerySerializer],
        responses=_responses(
            {status.HTTP_200_OK: AdminQuizListResponseSerializer}, BAD_REQUEST
        ),
        tags=QUIZZES_TAG,
    )
    def get(self, request: Request) -> Response:
        """List quizzes with filtering, ordering and pagination."""

        query = AdminQuizListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        queryset = quiz_list(
            published_only=False,
            tag_slugs=data.get("tags"),
            difficulty=data.get("difficulty"),
            is_published=data.get("is_published"),
            search=data.get("search"),
            ordering=data["ordering"],
        )
        return _paginated_response(
            request=request,
            queryset=queryset,
            page=data["page"],
            page_size=data["page_size"],
            serializer_class=AdminQuizSerializer,
        )

    @extend_schema(
        summary="Create a quiz",
        description="The quiz is created unpublished and without questions.",
        request=AdminQuizCreateInputSerializer,
        responses=_responses(
            {status.HTTP_201_CREATED: AdminQuizSerializer}, BAD_REQUEST
        ),
        tags=QUIZZES_TAG,
    )
    def post(self, request: Request) -> Response:
        """Create an unpublished quiz."""

        input_serializer = AdminQuizCreateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data
        quiz = quiz_create(
            actor=request.user,
            title=data["title"],
            difficulty=data["difficulty"],
            question_count=data["question_count"],
            tag_ids=data.get("tag_ids"),
            country_codes=data.get("country_codes"),
            region_codes=data.get("region_codes"),
        )
        return _quiz_response(
            request=request, quiz_id=quiz.pk, status_code=status.HTTP_201_CREATED
        )


class AdminQuizDetailApi(StaffModelPermissionMixin, APIView):
    """Staff quiz detail.

    GET /api/v1/admin/quizzes/{quiz_id}/
    PATCH /api/v1/admin/quizzes/{quiz_id}/
    DELETE /api/v1/admin/quizzes/{quiz_id}/
    """

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {
        "GET": "quizzes.view_quiz",
        "PATCH": "quizzes.change_quiz",
        "DELETE": "quizzes.delete_quiz",
    }
    serializer_class = AdminQuizSerializer

    @extend_schema(
        summary="Get a quiz",
        responses=_responses({status.HTTP_200_OK: AdminQuizSerializer}, NOT_FOUND),
        tags=QUIZZES_TAG,
    )
    def get(self, request: Request, quiz_id: int) -> Response:
        """Return one quiz, published or not."""

        return _quiz_response(request=request, quiz_id=quiz_id)

    @extend_schema(
        summary="Update a quiz",
        description=(
            "Only supplied fields change. A supplied `tag_ids`, `country_codes` or "
            "`region_codes` replaces the whole set. A published quiz without a topic "
            "gets the default one. `question_count` cannot change while the quiz is published."
        ),
        request=AdminQuizUpdateInputSerializer,
        responses=_responses(
            {status.HTTP_200_OK: AdminQuizSerializer}, BAD_REQUEST, NOT_FOUND, CONFLICT
        ),
        tags=QUIZZES_TAG,
    )
    def patch(self, request: Request, quiz_id: int) -> Response:
        """Update the supplied quiz fields."""

        quiz = _get_quiz_or_404(quiz_id=quiz_id)
        input_serializer = AdminQuizUpdateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        quiz_update(quiz=quiz, **input_serializer.validated_data)
        return _quiz_response(request=request, quiz_id=quiz_id)

    @extend_schema(
        summary="Delete a quiz",
        responses=_responses({status.HTTP_204_NO_CONTENT: None}, NOT_FOUND, CONFLICT),
        tags=QUIZZES_TAG,
    )
    def delete(self, request: Request, quiz_id: int) -> Response:
        """Delete a quiz that has no attempts or games."""

        quiz = _get_quiz_or_404(quiz_id=quiz_id)
        quiz_delete(quiz=quiz)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminQuizPublishApi(StaffModelPermissionMixin, APIView):
    """POST /api/v1/admin/quizzes/{quiz_id}/publish/"""

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"POST": "quizzes.change_quiz"}
    serializer_class = AdminQuizSerializer

    @extend_schema(
        summary="Publish a quiz",
        request=None,
        responses=_responses(
            {status.HTTP_200_OK: AdminQuizSerializer}, BAD_REQUEST, NOT_FOUND
        ),
        tags=QUIZZES_TAG,
    )
    def post(self, request: Request, quiz_id: int) -> Response:
        """Publish a quiz whose active pool is larger than its question count."""

        quiz = _get_quiz_or_404(quiz_id=quiz_id)
        quiz_publish(quiz=quiz)
        return _quiz_response(request=request, quiz_id=quiz_id)


class AdminQuizUnpublishApi(StaffModelPermissionMixin, APIView):
    """POST /api/v1/admin/quizzes/{quiz_id}/unpublish/"""

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"POST": "quizzes.change_quiz"}
    serializer_class = AdminQuizSerializer

    @extend_schema(
        summary="Unpublish a quiz",
        request=None,
        responses=_responses({status.HTTP_200_OK: AdminQuizSerializer}, NOT_FOUND),
        tags=QUIZZES_TAG,
    )
    def post(self, request: Request, quiz_id: int) -> Response:
        """Unpublish a quiz. Attempts already in progress can still finish."""

        quiz = _get_quiz_or_404(quiz_id=quiz_id)
        quiz_unpublish(quiz=quiz)
        return _quiz_response(request=request, quiz_id=quiz_id)


class AdminQuizQuestionCollectionApi(StaffModelPermissionMixin, APIView):
    """POST /api/v1/admin/quizzes/{quiz_id}/questions/"""

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"POST": "quizzes.change_quiz"}
    serializer_class = AdminQuizSerializer

    @extend_schema(
        summary="Attach questions to a quiz",
        operation_id="admin_quizzes_attach_questions",
        description="Attaching an already attached question does nothing.",
        request=AdminQuizQuestionsAttachInputSerializer,
        responses=_responses(
            {status.HTTP_200_OK: AdminQuizSerializer}, BAD_REQUEST, NOT_FOUND, CONFLICT
        ),
        tags=QUIZZES_TAG,
    )
    def post(self, request: Request, quiz_id: int) -> Response:
        """Attach questions to an unpublished quiz."""

        quiz = _get_quiz_or_404(quiz_id=quiz_id)
        input_serializer = AdminQuizQuestionsAttachInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        quiz_questions_attach(
            quiz=quiz, question_ids=input_serializer.validated_data["question_ids"]
        )
        return _quiz_response(request=request, quiz_id=quiz_id)


class AdminQuizQuestionDetailApi(StaffModelPermissionMixin, APIView):
    """DELETE /api/v1/admin/quizzes/{quiz_id}/questions/{question_id}/"""

    permission_classes = STAFF_PERMISSION_CLASSES
    required_permissions = {"DELETE": "quizzes.change_quiz"}
    serializer_class = AdminQuizSerializer

    @extend_schema(
        summary="Detach a question from a quiz",
        operation_id="admin_quizzes_detach_question",
        responses=_responses({status.HTTP_204_NO_CONTENT: None}, NOT_FOUND, CONFLICT),
        tags=QUIZZES_TAG,
    )
    def delete(self, request: Request, quiz_id: int, question_id: int) -> Response:
        """Detach a question from an unpublished quiz."""

        quiz = _get_quiz_or_404(quiz_id=quiz_id)
        try:
            quiz_question_detach(quiz=quiz, question_id=question_id)
        except ObjectDoesNotExist as exc:
            raise NotFound("Question is not attached to this quiz.") from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


# User-facing views

USER_QUIZZES_TAG = ["Quizzes"]
USER_ATTEMPTS_TAG = ["Quiz Attempts"]

_USER_ERROR_DESCRIPTIONS = {
    BAD_REQUEST: "Invalid input.",
    status.HTTP_401_UNAUTHORIZED: "Authentication credentials were not provided.",
    NOT_FOUND: "The resource was not found.",
    CONFLICT: "The current state forbids the request. The body carries a `code`.",
}


def _user_responses(success: dict[int, Any], *error_codes: int) -> dict[int, Any]:
    """Build a ``responses`` mapping for authenticated-user endpoints."""

    responses = dict(success)
    for code in (status.HTTP_401_UNAUTHORIZED, *error_codes):
        responses[code] = OpenApiResponse(description=_USER_ERROR_DESCRIPTIONS[code])
    return responses


def _get_attempt_or_404(*, request: Request, attempt_id: int) -> QuizAttempt:
    """Load one of the caller's attempts through the selector."""

    try:
        return attempt_get_for_user(user=request.user, attempt_id=attempt_id)
    except QuizAttempt.DoesNotExist as exc:
        raise NotFound("Attempt not found.") from exc


def _attempt_response(
    *,
    request: Request,
    attempt_id: int,
    status_code: int = status.HTTP_200_OK,
) -> Response:
    """Re-load an attempt through the selector and serialize its detail."""

    attempt = _get_attempt_or_404(request=request, attempt_id=attempt_id)
    serializer = AttemptDetailSerializer(attempt, context={"request": request})
    return Response(serializer.data, status=status_code)


class QuizCollectionApi(APIView):
    """GET /api/v1/quizzes/"""

    permission_classes = [IsAuthenticated]
    serializer_class = QuizWithProgressSerializer

    @extend_schema(
        summary="List published quizzes",
        operation_id="quizzes_list",
        parameters=[QuizListQuerySerializer],
        responses=_user_responses(
            {status.HTTP_200_OK: QuizListResponseSerializer}, BAD_REQUEST
        ),
        tags=USER_QUIZZES_TAG,
    )
    def get(self, request: Request) -> Response:
        """List published quizzes with the caller's own progress on each."""

        query = QuizListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        queryset = quiz_list(
            published_only=True,
            tag_slugs=data.get("tags"),
            difficulty=data.get("difficulty"),
            search=data.get("search"),
            country=data.get("country"),
            region=data.get("region"),
            length=data.get("length"),
            ordering=data["ordering"],
        )
        if data["not_played"]:
            queryset = quizzes_not_played(queryset=queryset, user=request.user)
        return _paginated_response(
            request=request,
            queryset=quiz_list_with_progress(queryset=queryset, user=request.user),
            page=data["page"],
            page_size=data["page_size"],
            serializer_class=QuizWithProgressSerializer,
        )


class QuizFilterOptionsApi(APIView):
    """GET /api/v1/quizzes/filters/"""

    permission_classes = [IsAuthenticated]
    serializer_class = QuizFilterOptionsSerializer

    @extend_schema(
        summary="List the choices for the quiz filters",
        description="Only what at least one published quiz has.",
        operation_id="quizzes_filters_retrieve",
        responses=_user_responses({status.HTTP_200_OK: QuizFilterOptionsSerializer}),
        tags=USER_QUIZZES_TAG,
    )
    def get(self, request: Request) -> Response:
        """Return topics, periods, other tags, regions and countries."""

        serializer = QuizFilterOptionsSerializer(quiz_filter_options())
        return Response(serializer.data, status=status.HTTP_200_OK)


def _get_question_of_the_day_or_404(
    question_id: int | None = None,
) -> tuple[Question, Quiz]:
    """Load a public question of today through the selector."""

    found = question_of_the_day_get(question_id=question_id)
    if found is None:
        raise NotFound("There is no question today.")
    return found


class QuestionOfTheDayApi(APIView):
    """GET /api/v1/quizzes/question-of-the-day/"""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    serializer_class = QuestionOfTheDaySerializer

    @extend_schema(
        summary="Get the question of the day",
        description=(
            "Public. Staff can choose the question for a UTC day. Otherwise everyone "
            "gets the same automatic one. On days when two are compared, each request "
            "gets one of them by chance."
        ),
        operation_id="quizzes_question_of_the_day_retrieve",
        responses={
            status.HTTP_200_OK: QuestionOfTheDaySerializer,
            NOT_FOUND: OpenApiResponse(description="There is no question today."),
        },
        tags=USER_QUIZZES_TAG,
    )
    def get(self, request: Request) -> Response:
        """Return the question with its choices, but not which one is correct."""

        question, quiz = _get_question_of_the_day_or_404()
        serializer = QuestionOfTheDaySerializer(
            {"question": question, "quiz": quiz}, context={"request": request}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class QuestionOfTheDayAnswerApi(APIView):
    """POST /api/v1/quizzes/question-of-the-day/answers/"""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    serializer_class = QuestionOfTheDayResultSerializer

    @extend_schema(
        summary="Check an answer to the question of the day",
        description=(
            "Public. Adds one to the day's totals and saves nothing about the "
            "visitor. `404` when `question_id` is not one of today's questions, so "
            "the answers to other questions stay hidden."
        ),
        operation_id="quizzes_question_of_the_day_answer",
        request=AnswerInputSerializer,
        responses={
            status.HTTP_200_OK: QuestionOfTheDayResultSerializer,
            BAD_REQUEST: OpenApiResponse(description="Invalid input."),
            NOT_FOUND: OpenApiResponse(description="This is not today's question."),
        },
        tags=USER_QUIZZES_TAG,
    )
    def post(self, request: Request) -> Response:
        """Say whether the choice is correct, and which one is."""

        input_serializer = AnswerInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        question_id = input_serializer.validated_data["question_id"]
        if question_id not in question_of_the_day_choices():
            raise NotFound("This is not today's question.")
        question, _quiz = _get_question_of_the_day_or_404(question_id)

        choice_id = input_serializer.validated_data["choice_id"]
        choices = {choice.pk: choice for choice in question.choices.all()}
        if choice_id not in choices:
            raise ValidationError(
                {"choice_id": ["This choice does not belong to the question."]}
            )

        correct_id = next(pk for pk, choice in choices.items() if choice.is_correct)
        sample_question_count_answer(
            question_id=question.pk, is_correct=choice_id == correct_id
        )
        serializer = QuestionOfTheDayResultSerializer(
            {
                "is_correct": choice_id == correct_id,
                "correct_choice_id": correct_id,
                "image_credit": question.image_credit,
            }
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class QuestionOfTheDayEventApi(APIView):
    """POST /api/v1/quizzes/question-of-the-day/events/"""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    serializer_class = QuestionOfTheDayEventSerializer

    @extend_schema(
        summary="Count a visit or a new account for the question of the day",
        description=(
            "Public. Adds one to the day's totals and saves nothing about the "
            "visitor. `signed_up` also works the day after."
        ),
        operation_id="quizzes_question_of_the_day_event",
        request=QuestionOfTheDayEventSerializer,
        responses={
            status.HTTP_204_NO_CONTENT: None,
            BAD_REQUEST: OpenApiResponse(description="Invalid input."),
            NOT_FOUND: OpenApiResponse(description="The question was not shown."),
        },
        tags=USER_QUIZZES_TAG,
    )
    def post(self, request: Request) -> Response:
        """Count one event."""

        serializer = QuestionOfTheDayEventSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not sample_question_count_event(**serializer.validated_data):
            raise NotFound("The question was not shown.")
        return Response(status=status.HTTP_204_NO_CONTENT)


class QuizTagCollectionApi(APIView):
    """GET /api/v1/quizzes/tags/"""

    permission_classes = [IsAuthenticated]
    serializer_class = TagSummarySerializer

    @extend_schema(
        summary="List quiz tags",
        operation_id="quizzes_tags_list",
        parameters=[TagListQuerySerializer],
        responses=_user_responses(
            {status.HTTP_200_OK: TagListResponseSerializer}, BAD_REQUEST
        ),
        tags=USER_QUIZZES_TAG,
    )
    def get(self, request: Request) -> Response:
        """List tags ordered by name."""

        query = TagListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        queryset = tag_list(search=query.validated_data.get("search"))
        return _paginated_response(
            request=request,
            queryset=queryset,
            page=query.validated_data["page"],
            page_size=query.validated_data["page_size"],
            serializer_class=TagSummarySerializer,
        )


class QuizDetailApi(APIView):
    """GET /api/v1/quizzes/{quiz_id}/"""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    serializer_class = QuizListItemSerializer

    @extend_schema(
        summary="Get a published quiz",
        description="Public, so a shared link can say which quiz it is.",
        operation_id="quizzes_retrieve",
        responses={
            status.HTTP_200_OK: QuizListItemSerializer,
            NOT_FOUND: OpenApiResponse(description="Quiz not found."),
        },
        tags=USER_QUIZZES_TAG,
    )
    def get(self, request: Request, quiz_id: int) -> Response:
        """Return one published quiz. It never includes questions or choices."""

        quiz = _get_published_quiz_or_404(quiz_id=quiz_id)
        return Response(
            QuizListItemSerializer(quiz, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


def _get_published_quiz_or_404(*, quiz_id: int) -> Quiz:
    try:
        return quiz_get_by_id(quiz_id=quiz_id, published_only=True)
    except Quiz.DoesNotExist as exc:
        raise NotFound("Quiz not found.") from exc


class QuizAttemptStartApi(APIView):
    """POST /api/v1/quizzes/{quiz_id}/attempts/"""

    permission_classes = [IsAuthenticated]
    serializer_class = AttemptStartSerializer

    @extend_schema(
        summary="Start a quiz attempt",
        description=(
            "Starts an attempt. An attempt already in progress for the same "
            "quiz is abandoned and reported as `abandoned_attempt_id`. "
            "Returns 409 with code `quiz_unavailable` when the pool is too small."
        ),
        operation_id="quizzes_attempts_start",
        request=None,
        responses=_user_responses(
            {status.HTTP_201_CREATED: AttemptStartSerializer}, NOT_FOUND, CONFLICT
        ),
        tags=USER_ATTEMPTS_TAG,
    )
    def post(self, request: Request, quiz_id: int) -> Response:
        """Start (or restart) an attempt on a published quiz."""

        quiz = _get_published_quiz_or_404(quiz_id=quiz_id)
        result = attempt_start(user=request.user, quiz=quiz)
        attempt = _get_attempt_or_404(request=request, attempt_id=result.attempt.pk)
        serializer = AttemptStartSerializer(
            attempt,
            context={
                "request": request,
                "abandoned_attempt_id": result.abandoned_attempt_id,
            },
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class AttemptCollectionApi(APIView):
    """GET /api/v1/quizzes/attempts/"""

    permission_classes = [IsAuthenticated]
    serializer_class = AttemptDetailSerializer

    @extend_schema(
        summary="List my attempts",
        operation_id="quizzes_attempts_list",
        parameters=[AttemptListQuerySerializer],
        responses=_user_responses(
            {status.HTTP_200_OK: AttemptListResponseSerializer}, BAD_REQUEST
        ),
        tags=USER_ATTEMPTS_TAG,
    )
    def get(self, request: Request) -> Response:
        """List the caller's attempts, newest first. Entries never include questions."""

        query = AttemptListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        queryset = attempt_list_for_user(
            user=request.user, quiz_id=data.get("quiz_id"), status=data.get("status")
        )
        return _paginated_response(
            request=request,
            queryset=queryset,
            page=data["page"],
            page_size=data["page_size"],
            serializer_class=AttemptListItemSerializer,
        )


class AttemptDetailApi(APIView):
    """GET /api/v1/quizzes/attempts/{attempt_id}/"""

    permission_classes = [IsAuthenticated]
    serializer_class = AttemptDetailSerializer

    @extend_schema(
        summary="Get an attempt and its results",
        description=(
            "`correct_count`, `score_percent` and `questions` are only present "
            "when the attempt is completed, otherwise `null`."
        ),
        operation_id="quizzes_attempts_retrieve",
        responses=_user_responses(
            {status.HTTP_200_OK: AttemptDetailSerializer}, NOT_FOUND
        ),
        tags=USER_ATTEMPTS_TAG,
    )
    def get(self, request: Request, attempt_id: int) -> Response:
        """Return one of the caller's attempts."""

        return _attempt_response(request=request, attempt_id=attempt_id)


class AttemptNextQuestionApi(APIView):
    """POST /api/v1/quizzes/attempts/{attempt_id}/next-question/"""

    permission_classes = [IsAuthenticated]
    serializer_class = AttemptQuestionServedSerializer

    @extend_schema(
        summary="Serve the current question",
        description=(
            "Serves the lowest-position unresolved question. Repeating the call "
            "returns the same question without restarting its timer. When no "
            "question is left the attempt is completed and `question` is `null`."
        ),
        operation_id="quizzes_attempts_next_question",
        request=None,
        responses=_user_responses(
            {status.HTTP_200_OK: AttemptQuestionServedSerializer}, NOT_FOUND, CONFLICT
        ),
        tags=USER_ATTEMPTS_TAG,
    )
    def post(self, request: Request, attempt_id: int) -> Response:
        """Serve the current question of an in-progress attempt."""

        try:
            result = attempt_serve_next_question(
                user=request.user, attempt_id=attempt_id
            )
        except QuizAttempt.DoesNotExist as exc:
            raise NotFound("Attempt not found.") from exc

        attempt = _get_attempt_or_404(request=request, attempt_id=attempt_id)
        attempt_question = None
        if result.attempt_question is not None:
            attempt_question = next(
                (
                    item
                    for item in attempt.attempt_questions.all()
                    if item.pk == result.attempt_question.pk
                ),
                result.attempt_question,
            )
        serializer = AttemptQuestionServedSerializer(
            {
                "attempt": attempt,
                "attempt_question": attempt_question,
                "seconds_remaining": result.seconds_remaining,
            },
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class AttemptAnswerApi(APIView):
    """POST /api/v1/quizzes/attempts/{attempt_id}/answers/"""

    permission_classes = [IsAuthenticated]
    serializer_class = AttemptAnswerResultSerializer

    @extend_schema(
        summary="Answer the current question",
        description=(
            "The response says whether the answer was `recorded` or "
            "`timed_out`. It never says whether it was correct. 409 codes: "
            "`not_current_question`, `no_question_served`, "
            "`attempt_not_in_progress`, `attempt_in_game`."
        ),
        operation_id="quizzes_attempts_answer",
        request=AnswerInputSerializer,
        responses=_user_responses(
            {status.HTTP_200_OK: AttemptAnswerResultSerializer},
            BAD_REQUEST,
            NOT_FOUND,
            CONFLICT,
        ),
        tags=USER_ATTEMPTS_TAG,
    )
    def post(self, request: Request, attempt_id: int) -> Response:
        """Record the answer to the current served question."""

        input_serializer = AnswerInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        try:
            result = attempt_answer(
                user=request.user,
                attempt_id=attempt_id,
                question_id=input_serializer.validated_data["question_id"],
                choice_id=input_serializer.validated_data["choice_id"],
            )
        except QuizAttempt.DoesNotExist as exc:
            raise NotFound("Attempt not found.") from exc

        attempt = _get_attempt_or_404(request=request, attempt_id=attempt_id)
        serializer = AttemptAnswerResultSerializer(
            {
                "attempt_id": attempt.pk,
                "status": attempt.status,
                "position": result.attempt_question.position,
                "result": result.result,
                "resolved_count": result.resolved_count,
                "total_questions": attempt.total_questions,
            }
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class AttemptAbandonApi(APIView):
    """POST /api/v1/quizzes/attempts/{attempt_id}/abandon/"""

    permission_classes = [IsAuthenticated]
    serializer_class = AttemptDetailSerializer

    @extend_schema(
        summary="Abandon an attempt",
        operation_id="quizzes_attempts_abandon",
        request=None,
        responses=_user_responses(
            {status.HTTP_200_OK: AttemptDetailSerializer}, NOT_FOUND, CONFLICT
        ),
        tags=USER_ATTEMPTS_TAG,
    )
    def post(self, request: Request, attempt_id: int) -> Response:
        """Abandon an in-progress attempt."""

        try:
            attempt_abandon(user=request.user, attempt_id=attempt_id)
        except QuizAttempt.DoesNotExist as exc:
            raise NotFound("Attempt not found.") from exc
        return _attempt_response(request=request, attempt_id=attempt_id)
