"""Serializers for the quiz staff API."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.common.pagination import PageSerializer
from apps.images.selectors import small_image_url
from apps.quizzes.models import (
    AttemptStatus,
    Choice,
    Question,
    Quiz,
    QuizAttempt,
    QuizAttemptQuestion,
    QuizDifficulty,
    QuizLength,
    Tag,
    TagKind,
    TopicColour,
)
from apps.quizzes.sample_question_services import SampleQuestionEvent
from apps.quizzes.selectors import quiz_eligible_question_ids

TIME_LIMIT_MIN_SECONDS = 5
TIME_LIMIT_MAX_SECONDS = 3600
QUESTION_COUNT_MIN = 2
MAX_PAGE_SIZE = 100


def _build_media_url(request: Any, file_field: Any) -> str | None:
    """Build an absolute media URL when a file exists."""

    if not file_field:
        return None

    if request is None:
        return str(file_field.url)

    return str(request.build_absolute_uri(file_field.url))


class QuestionImageSerializer(serializers.Serializer):
    """The image of a question, for every serializer that shows one.

    It leaves out the credit, which can hint at the answer: only staff, and players
    who have answered, may see that. It takes a question, or a dictionary like it.
    """

    image_url = serializers.SerializerMethodField()
    image_small_url = serializers.SerializerMethodField()
    image_description = serializers.SerializerMethodField(
        help_text="What the image shows, for people who cannot see it."
    )

    def _question_value(self, obj: Any, name: str) -> Any:
        return obj[name] if isinstance(obj, dict) else getattr(obj, name)

    def get_image_url(self, obj: Any) -> str | None:
        """Return the absolute image URL when the question has an image."""

        image = self._question_value(obj, "image")
        return _build_media_url(self.context.get("request"), image)

    def get_image_small_url(self, obj: Any) -> str | None:
        """Return the small image, or null when there is none."""

        image = self._question_value(obj, "image")
        return small_image_url(file=image, request=self.context.get("request"))

    def get_image_description(self, obj: Any) -> str | None:
        """Return the description, or null without an image."""

        return self._question_value(obj, "image_description") or None


def _tag_ids_field() -> serializers.ListField:
    return serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        allow_empty=True,
        help_text="IDs of the tags to set. On update the list replaces the whole set.",
    )


def _codes_field(help_text: str) -> serializers.ListField:
    return serializers.ListField(
        child=serializers.CharField(max_length=50),
        required=False,
        allow_empty=True,
        help_text=f"{help_text} On update the list replaces the whole set.",
    )


# Query serializers


class AdminListQuerySerializer(serializers.Serializer):
    """Shared pagination query parameters."""

    page = serializers.IntegerField(
        required=False,
        default=1,
        min_value=1,
        help_text="Requested page number.",
    )
    page_size = serializers.IntegerField(
        required=False,
        default=20,
        min_value=1,
        help_text=f"Requested page size. Values above {MAX_PAGE_SIZE} are clamped.",
    )

    def validate_page_size(self, value: int) -> int:
        """Clamp page size to the documented maximum."""

        return min(value, MAX_PAGE_SIZE)


class _TagSlugsQueryMixin(serializers.Serializer):
    tags = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Comma-separated tag slugs. Results must have all of them.",
    )

    def validate_tags(self, value: str) -> list[str]:
        """Split the comma-separated slugs, dropping blanks and duplicates."""

        slugs: list[str] = []
        for raw_slug in value.split(","):
            slug = raw_slug.strip()
            if slug and slug not in slugs:
                slugs.append(slug)
        return slugs


class AdminTagListQuerySerializer(AdminListQuerySerializer):
    """Query serializer for the staff tag list."""

    search = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Case-insensitive search over the tag name.",
    )
    kind = serializers.ChoiceField(
        choices=TagKind.choices, required=False, help_text="Filter to one kind."
    )


class AdminQuestionListQuerySerializer(_TagSlugsQueryMixin, AdminListQuerySerializer):
    """Query serializer for the staff question list."""

    is_active = serializers.BooleanField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Filter by active state.",
    )
    difficulty = serializers.ChoiceField(
        choices=QuizDifficulty.choices,
        required=False,
        help_text="Filter to one difficulty. Questions without one never match.",
    )
    quiz_id = serializers.IntegerField(
        required=False,
        min_value=1,
        help_text="Only questions attached to this quiz.",
    )
    search = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Case-insensitive search over the question text.",
    )


class AdminQuizListQuerySerializer(_TagSlugsQueryMixin, AdminListQuerySerializer):
    """Query serializer for the staff quiz list."""

    difficulty = serializers.ChoiceField(
        choices=QuizDifficulty.choices,
        required=False,
        help_text="Filter to one difficulty.",
    )
    is_published = serializers.BooleanField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Filter by published state.",
    )
    search = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text=(
            "Case-insensitive search. Every word has to be in the title, a tag "
            "name, or a name of one of its countries or regions."
        ),
    )
    ordering = serializers.CharField(
        required=False,
        default="-created_at",
        help_text=(
            "One of title, -title, created_at, -created_at. "
            "Unsupported values fall back to -created_at."
        ),
    )


# Output serializers


class AdminTagSerializer(serializers.Serializer):
    """Staff output serializer for tags."""

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    slug = serializers.CharField(read_only=True)
    kind = serializers.ChoiceField(choices=TagKind.choices, read_only=True)
    colour = serializers.CharField(
        read_only=True, help_text="One of the topic colours, or empty."
    )
    position = serializers.IntegerField(read_only=True)
    is_default = serializers.BooleanField(
        read_only=True, help_text="The topic of published quizzes without another one."
    )
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class AdminChoiceSerializer(serializers.Serializer):
    """Staff output serializer for choices. It includes ``is_correct``."""

    id = serializers.IntegerField(read_only=True)
    question_id = serializers.IntegerField(read_only=True)
    text = serializers.CharField(read_only=True, allow_null=True)
    image_url = serializers.SerializerMethodField()
    image_small_url = serializers.SerializerMethodField()
    is_correct = serializers.BooleanField(read_only=True)
    position = serializers.IntegerField(read_only=True)

    def get_image_url(self, obj: Choice) -> str | None:
        """Return the absolute image URL when the choice has an image."""

        return _build_media_url(self.context.get("request"), obj.image)

    def get_image_small_url(self, obj: Choice) -> str | None:
        """Return the small image, or null when there is none."""

        return small_image_url(file=obj.image, request=self.context.get("request"))


class AdminQuestionSerializer(QuestionImageSerializer):
    """Staff output serializer for questions."""

    id = serializers.IntegerField(read_only=True)
    text = serializers.CharField(read_only=True)
    time_limit_seconds = serializers.IntegerField(read_only=True)
    difficulty = serializers.ChoiceField(
        choices=QuizDifficulty.choices, read_only=True, allow_null=True
    )
    review_notes = serializers.CharField(read_only=True, allow_null=True)
    image_credit = serializers.CharField(read_only=True, allow_null=True)
    is_active = serializers.BooleanField(read_only=True)
    tags = AdminTagSerializer(many=True, read_only=True)
    choices = AdminChoiceSerializer(many=True, read_only=True)
    quiz_ids = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def get_quiz_ids(self, obj: Question) -> list[int]:
        """Return the IDs of the quizzes the question is attached to."""

        return sorted(link.quiz_id for link in obj.quiz_questions.all())


class PlaceSummarySerializer(serializers.Serializer):
    """A country or a region that a quiz is about."""

    code = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)


class AdminQuizSerializer(serializers.Serializer):
    """Staff output serializer for quizzes."""

    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    difficulty = serializers.CharField(read_only=True)
    question_count = serializers.IntegerField(read_only=True)
    is_published = serializers.BooleanField(read_only=True)
    tags = AdminTagSerializer(many=True, read_only=True)
    countries = PlaceSummarySerializer(many=True, read_only=True)
    regions = PlaceSummarySerializer(many=True, read_only=True)
    question_ids = serializers.SerializerMethodField()
    active_question_count = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def get_question_ids(self, obj: Quiz) -> list[int]:
        """Return the IDs of every attached question, active or not."""

        return sorted(link.question_id for link in obj.quiz_questions.all())

    def get_active_question_count(self, obj: Quiz) -> int:
        """Return the size of the active pool.

        Uses the selector annotation when present, otherwise counts it.
        """

        annotated = getattr(obj, "active_question_count", None)
        if annotated is not None:
            return int(annotated)
        return len(quiz_eligible_question_ids(quiz=obj))


def _paginated_response_serializer(
    name: str, result_serializer: type[serializers.Serializer]
) -> type[serializers.Serializer]:
    """Build the documented pagination envelope for one result type."""

    return type(
        name,
        (serializers.Serializer,),
        {
            "count": serializers.IntegerField(),
            "next": serializers.URLField(allow_null=True),
            "previous": serializers.URLField(allow_null=True),
            "results": result_serializer(many=True),
        },
    )


AdminTagListResponseSerializer = _paginated_response_serializer(
    "AdminTagListResponseSerializer", AdminTagSerializer
)
AdminQuestionListResponseSerializer = _paginated_response_serializer(
    "AdminQuestionListResponseSerializer", AdminQuestionSerializer
)
AdminQuizListResponseSerializer = _paginated_response_serializer(
    "AdminQuizListResponseSerializer", AdminQuizSerializer
)


# Input serializers


class AdminTagInputSerializer(serializers.Serializer):
    """Input serializer for tag creation."""

    name = serializers.CharField(
        max_length=Tag.NAME_MAX_LENGTH,
        help_text="Tag name (1 to 50 characters). The slug is generated from it.",
    )
    kind = serializers.ChoiceField(
        choices=TagKind.choices,
        required=False,
        help_text="What the tag says about a quiz. A new tag is `other` without it.",
    )
    colour = serializers.ChoiceField(
        choices=TopicColour.choices,
        required=False,
        allow_blank=True,
        help_text="Only for topics. Empty for none.",
    )
    position = serializers.IntegerField(
        required=False,
        min_value=0,
        max_value=32767,
        help_text="Order of the time periods, from the earliest.",
    )


class AdminTagUpdateInputSerializer(AdminTagInputSerializer):
    """Input serializer for partial tag updates."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["partial"] = True
        super().__init__(*args, **kwargs)


class AdminQuestionCreateInputSerializer(serializers.Serializer):
    """Input serializer for question creation."""

    text = serializers.CharField(max_length=Question.TEXT_MAX_LENGTH)
    time_limit_seconds = serializers.IntegerField(
        min_value=TIME_LIMIT_MIN_SECONDS,
        max_value=TIME_LIMIT_MAX_SECONDS,
    )
    difficulty = serializers.ChoiceField(
        choices=QuizDifficulty.choices,
        required=False,
        allow_null=True,
        help_text="Difficulty level. Null means not classified.",
    )
    review_notes = serializers.CharField(
        max_length=Question.REVIEW_NOTES_MAX_LENGTH,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text="Staff-only sources, explanation and warnings. Never shown to users.",
    )
    image_upload_id = serializers.UUIDField(
        required=False,
        allow_null=True,
        help_text=(
            "A finished upload of kind `quiz_question`. Needs `image_description` in "
            "the same request. Null removes the image, its description and its credit."
        ),
    )
    image_description = serializers.CharField(
        max_length=Question.IMAGE_DESCRIPTION_MAX_LENGTH,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text=(
            "Required with an image. For people who cannot see it. It must not give "
            "away the answer."
        ),
    )
    image_credit = serializers.CharField(
        max_length=Question.IMAGE_CREDIT_MAX_LENGTH,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text="Who made the image. Players see it after they have answered.",
    )
    tag_ids = _tag_ids_field()


class AdminQuestionUpdateInputSerializer(AdminQuestionCreateInputSerializer):
    """Input serializer for partial question updates."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["partial"] = True
        super().__init__(*args, **kwargs)


class AdminChoiceCreateInputSerializer(serializers.Serializer):
    """Input serializer for choice creation."""

    text = serializers.CharField(
        max_length=Choice.TEXT_MAX_LENGTH,
        required=False,
        help_text="Choice text. Send exactly one of text and image_upload_id.",
    )
    image_upload_id = serializers.UUIDField(
        required=False,
        help_text="A finished upload. Send exactly one of text and image_upload_id.",
    )
    is_correct = serializers.BooleanField(required=False, default=False)
    position = serializers.IntegerField(required=False, default=0, min_value=0)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Require exactly one of text and image."""

        has_text = "text" in attrs
        has_image = "image_upload_id" in attrs
        if has_text and has_image:
            raise serializers.ValidationError("Send either text or image, not both.")
        if not has_text and not has_image:
            raise serializers.ValidationError("Send either text or image.")
        return attrs


class AdminChoiceUpdateInputSerializer(serializers.Serializer):
    """Input serializer for partial choice updates."""

    text = serializers.CharField(
        max_length=Choice.TEXT_MAX_LENGTH,
        required=False,
        help_text="New text. Removes the image. Never send together with image_upload_id.",
    )
    image_upload_id = serializers.UUIDField(
        required=False,
        help_text="A finished upload for a new image. Removes the text. Never send together with text.",
    )
    is_correct = serializers.BooleanField(required=False)
    position = serializers.IntegerField(required=False, min_value=0)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["partial"] = True
        super().__init__(*args, **kwargs)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Reject a request that carries both text and image."""

        if "text" in attrs and "image_upload_id" in attrs:
            raise serializers.ValidationError("Send either text or image, not both.")
        return attrs


class AdminQuizCreateInputSerializer(serializers.Serializer):
    """Input serializer for quiz creation."""

    title = serializers.CharField(max_length=Quiz.TITLE_MAX_LENGTH)
    difficulty = serializers.ChoiceField(choices=QuizDifficulty.choices)
    question_count = serializers.IntegerField(min_value=QUESTION_COUNT_MIN)
    tag_ids = _tag_ids_field()
    country_codes = _codes_field("Codes of the countries it is about, like GH.")
    region_codes = _codes_field(
        "Codes of the regions it is about as a whole, like west-africa."
    )


class AdminQuizUpdateInputSerializer(AdminQuizCreateInputSerializer):
    """Input serializer for partial quiz updates."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["partial"] = True
        super().__init__(*args, **kwargs)


class AdminQuizQuestionsAttachInputSerializer(serializers.Serializer):
    """Input serializer for attaching questions to a quiz."""

    question_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        help_text="IDs of the questions to attach.",
    )


# User-facing serializers. These never declare ``is_correct``.


class QuizListQuerySerializer(_TagSlugsQueryMixin, AdminListQuerySerializer):
    """Query serializer for browsing published quizzes."""

    difficulty = serializers.ChoiceField(
        choices=QuizDifficulty.choices,
        required=False,
        help_text="Filter to one difficulty.",
    )
    search = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text=(
            "Case-insensitive search. Every word has to be in the title, a tag "
            "name, or a name of one of its countries or regions."
        ),
    )
    ordering = serializers.CharField(
        required=False,
        default="-created_at",
        help_text=(
            "One of title, -title, created_at, -created_at. "
            "Unsupported values fall back to -created_at."
        ),
    )

    country = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Code of a country, like GH. Does not find quizzes about its region.",
    )
    region = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text=(
            "Code of a region, like west-africa. Also finds quizzes about a region or "
            "a country inside it."
        ),
    )
    length = serializers.ChoiceField(
        choices=QuizLength.choices,
        required=False,
        help_text="Questions in one round: up to 5, 6 to 10, or 11 and more.",
    )
    not_played = serializers.BooleanField(
        required=False,
        default=False,
        help_text="Leave out quizzes that the caller has finished.",
    )


class TagListQuerySerializer(AdminListQuerySerializer):
    """Query serializer for the user tag list."""

    search = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Case-insensitive search over the tag name.",
    )


class AttemptListQuerySerializer(AdminListQuerySerializer):
    """Query serializer for the caller's attempt list."""

    quiz_id = serializers.IntegerField(
        required=False,
        min_value=1,
        help_text="Only attempts on this quiz.",
    )
    status = serializers.ChoiceField(
        choices=AttemptStatus.choices,
        required=False,
        help_text="Filter to one attempt status.",
    )


class AnswerInputSerializer(serializers.Serializer):
    """Input serializer for answering the current question."""

    question_id = serializers.IntegerField(min_value=1)
    choice_id = serializers.IntegerField(min_value=1)


class TagSummarySerializer(serializers.Serializer):
    """User output serializer for a tag."""

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    slug = serializers.CharField(read_only=True)
    kind = serializers.ChoiceField(choices=TagKind.choices, read_only=True)
    colour = serializers.CharField(
        read_only=True, help_text="One of the topic colours, or empty."
    )
    position = serializers.IntegerField(
        read_only=True, help_text="Order of the time periods. Lower comes first."
    )


class FilterTagSerializer(serializers.Serializer):
    """A time period or another tag that members can filter by."""

    name = serializers.CharField(read_only=True)
    slug = serializers.CharField(read_only=True)


class FilterTopicSerializer(FilterTagSerializer):
    """A topic that members can filter by."""

    colour = serializers.CharField(
        read_only=True, help_text="One of the topic colours, or empty."
    )


class FilterRegionSerializer(PlaceSummarySerializer):
    """A region that members can filter by."""

    parent = serializers.CharField(
        source="parent_id",
        read_only=True,
        allow_null=True,
        help_text="Code of the larger region around it.",
    )


class FilterCountrySerializer(PlaceSummarySerializer):
    """A country that members can filter by."""

    region = serializers.CharField(
        source="region_id",
        read_only=True,
        allow_null=True,
        help_text="Code of its smallest region.",
    )


class QuizFilterOptionsSerializer(serializers.Serializer):
    """The choices that at least one published quiz has."""

    topics = FilterTopicSerializer(many=True, read_only=True)
    periods = FilterTagSerializer(
        many=True, read_only=True, help_text="From the earliest."
    )
    tags = FilterTagSerializer(many=True, read_only=True)
    regions = FilterRegionSerializer(
        many=True,
        read_only=True,
        help_text="Also the regions of the countries, and the larger ones around them.",
    )
    countries = FilterCountrySerializer(many=True, read_only=True)


class QuizListItemSerializer(serializers.Serializer):
    """User output serializer for a published quiz. No question data."""

    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    difficulty = serializers.CharField(read_only=True)
    question_count = serializers.IntegerField(read_only=True)
    tags = TagSummarySerializer(many=True, read_only=True)
    countries = PlaceSummarySerializer(many=True, read_only=True)
    regions = PlaceSummarySerializer(many=True, read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class QuizWithProgressSerializer(QuizListItemSerializer):
    """A published quiz in the caller's list, with the caller's own progress."""

    best_correct_count = serializers.IntegerField(read_only=True, allow_null=True)
    best_total_questions = serializers.IntegerField(read_only=True, allow_null=True)
    has_attempt_in_progress = serializers.BooleanField(read_only=True)


class QuizBookmarkListSerializer(PageSerializer):
    """One page of the caller's bookmarked quizzes."""

    results = QuizWithProgressSerializer(many=True, read_only=True)


class QuizBookmarkSerializer(serializers.Serializer):
    """Whether the caller has bookmarked the quiz now."""

    is_bookmarked = serializers.BooleanField(read_only=True)


class QuizSummarySerializer(serializers.Serializer):
    """Quiz reference embedded in attempts."""

    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)


class ChoiceOptionSerializer(serializers.Serializer):
    """A choice as shown to a user: text or image only."""

    id = serializers.IntegerField(read_only=True)
    text = serializers.CharField(read_only=True, allow_null=True)
    image_url = serializers.SerializerMethodField()
    image_small_url = serializers.SerializerMethodField()

    def get_image_url(self, obj: Choice) -> str | None:
        """Return the absolute image URL when the choice has an image."""

        return _build_media_url(self.context.get("request"), obj.image)

    def get_image_small_url(self, obj: Choice) -> str | None:
        """Return the small image, or null when there is none."""

        return small_image_url(file=obj.image, request=self.context.get("request"))


class ServedQuestionSerializer(QuestionImageSerializer):
    """The question being answered. Choices keep the admin-defined order."""

    id = serializers.IntegerField(read_only=True)
    text = serializers.CharField(read_only=True)
    time_limit_seconds = serializers.SerializerMethodField()
    choices = ChoiceOptionSerializer(many=True, read_only=True)

    def get_time_limit_seconds(self, obj: Question) -> int:
        """Return the time limit copied when the question was served."""

        attempt_question = self.context["attempt_question"]
        return int(attempt_question.time_limit_seconds or obj.time_limit_seconds)


class DailyQuestionSerializer(QuestionImageSerializer):
    """The question of the day. It never says which choice is correct."""

    id = serializers.IntegerField(read_only=True)
    text = serializers.CharField(read_only=True)
    choices = ChoiceOptionSerializer(many=True, read_only=True)


class QuestionOfTheDaySerializer(serializers.Serializer):
    """The question of the day and a quiz it comes from."""

    question = DailyQuestionSerializer(read_only=True)
    quiz = QuizListItemSerializer(read_only=True)


class QuestionOfTheDayResultSerializer(serializers.Serializer):
    """Whether the answer was right. The correct choice is public for this question."""

    is_correct = serializers.BooleanField(read_only=True)
    correct_choice_id = serializers.IntegerField(read_only=True)
    image_credit = serializers.CharField(
        read_only=True,
        allow_null=True,
        help_text="Who made the image of the question. Only sent after an answer.",
    )


class QuestionOfTheDayEventSerializer(serializers.Serializer):
    """Something that happened with the question of the day. Never who did it."""

    question_id = serializers.IntegerField(min_value=1)
    event = serializers.ChoiceField(choices=SampleQuestionEvent.choices)


class AttemptQuestionServedSerializer(serializers.Serializer):
    """Response of ``next-question``.

    Expects a dict with ``attempt``, ``attempt_question`` (or ``None``) and
    ``seconds_remaining``.
    """

    attempt_id = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    position = serializers.SerializerMethodField()
    total_questions = serializers.SerializerMethodField()
    question = serializers.SerializerMethodField()
    served_at = serializers.SerializerMethodField()
    deadline_at = serializers.SerializerMethodField()
    seconds_remaining = serializers.SerializerMethodField()

    def _attempt_question(self, obj: dict[str, Any]) -> QuizAttemptQuestion | None:
        return obj.get("attempt_question")  # type: ignore[no-any-return]

    def get_attempt_id(self, obj: dict[str, Any]) -> int:
        """Return the attempt ID."""

        return int(obj["attempt"].pk)

    def get_status(self, obj: dict[str, Any]) -> str:
        """Return the attempt status."""

        return str(obj["attempt"].status)

    def get_position(self, obj: dict[str, Any]) -> int | None:
        """Return the 1-based position, or ``None`` when no question is left."""

        attempt_question = self._attempt_question(obj)
        return attempt_question.position if attempt_question else None

    def get_total_questions(self, obj: dict[str, Any]) -> int:
        """Return the number of questions in the attempt."""

        return int(obj["attempt"].total_questions)

    def get_question(self, obj: dict[str, Any]) -> dict[str, Any] | None:
        """Return the served question without any answer information."""

        attempt_question = self._attempt_question(obj)
        if attempt_question is None:
            return None
        context = {**self.context, "attempt_question": attempt_question}
        return ServedQuestionSerializer(  # type: ignore[no-any-return]
            attempt_question.question, context=context
        ).data

    def get_served_at(self, obj: dict[str, Any]) -> Any:
        """Return when the question was first served."""

        attempt_question = self._attempt_question(obj)
        if attempt_question is None or attempt_question.served_at is None:
            return None
        return serializers.DateTimeField().to_representation(attempt_question.served_at)

    def get_deadline_at(self, obj: dict[str, Any]) -> Any:
        """Return the server-side deadline."""

        attempt_question = self._attempt_question(obj)
        if attempt_question is None or attempt_question.deadline_at is None:
            return None
        return serializers.DateTimeField().to_representation(
            attempt_question.deadline_at
        )

    def get_seconds_remaining(self, obj: dict[str, Any]) -> int | None:
        """Return the seconds left to answer."""

        if self._attempt_question(obj) is None:
            return None
        remaining = obj.get("seconds_remaining")
        return int(remaining) if remaining is not None else None


class AttemptAnswerResultSerializer(serializers.Serializer):
    """Response of ``answers``. It never says whether the answer was correct."""

    attempt_id = serializers.IntegerField(read_only=True)
    status = serializers.CharField(read_only=True)
    position = serializers.IntegerField(read_only=True)
    result = serializers.ChoiceField(choices=["recorded", "timed_out"], read_only=True)
    resolved_count = serializers.IntegerField(read_only=True)
    total_questions = serializers.IntegerField(read_only=True)


class AttemptReviewQuestionSerializer(QuestionImageSerializer):
    """One reviewed question of a completed attempt."""

    position = serializers.IntegerField(read_only=True)
    question_id = serializers.IntegerField(read_only=True)
    text = serializers.SerializerMethodField()
    outcome = serializers.CharField(read_only=True)
    selected_choice_id = serializers.IntegerField(read_only=True, allow_null=True)
    correct_choice_id = serializers.SerializerMethodField()
    choices = serializers.SerializerMethodField()
    image_credit = serializers.CharField(
        source="question.image_credit", read_only=True, allow_null=True
    )

    def _question_value(self, obj: QuizAttemptQuestion, name: str) -> Any:
        return getattr(obj.question, name)

    def get_text(self, obj: QuizAttemptQuestion) -> str:
        """Return the question text."""

        return str(obj.question.text)

    def get_correct_choice_id(self, obj: QuizAttemptQuestion) -> int | None:
        """Return the ID of the correct choice (completed attempts only)."""

        for choice in obj.question.choices.all():
            if choice.is_correct:
                return int(choice.pk)
        return None

    def get_choices(self, obj: QuizAttemptQuestion) -> list[dict[str, Any]]:
        """Return the choices in the question's order."""

        return ChoiceOptionSerializer(  # type: ignore[no-any-return]
            obj.question.choices.all(), many=True, context=self.context
        ).data


class AttemptListItemSerializer(serializers.Serializer):
    """User output serializer for an attempt in a list. No questions."""

    id = serializers.IntegerField(read_only=True)
    quiz = QuizSummarySerializer(read_only=True)
    status = serializers.CharField(read_only=True)
    total_questions = serializers.IntegerField(read_only=True)
    resolved_count = serializers.IntegerField(read_only=True)
    started_at = serializers.DateTimeField(read_only=True)
    ended_at = serializers.DateTimeField(read_only=True, allow_null=True)
    correct_count = serializers.SerializerMethodField()
    score_percent = serializers.SerializerMethodField()
    game_code = serializers.SerializerMethodField()

    def get_game_code(self, obj: QuizAttempt) -> str | None:
        """Return the code of the multiplayer game, or ``None`` for a solo attempt."""

        return obj.game.code if obj.game is not None else None

    def get_correct_count(self, obj: QuizAttempt) -> int | None:
        """Return the correct count for completed attempts, otherwise ``None``."""

        if obj.status != AttemptStatus.COMPLETED:
            return None
        return obj.correct_count

    def get_score_percent(self, obj: QuizAttempt) -> int | None:
        """Return the whole-number score for completed attempts."""

        if obj.status != AttemptStatus.COMPLETED or obj.correct_count is None:
            return None
        if not obj.total_questions:
            return 0
        return round(100 * obj.correct_count / obj.total_questions)


class AttemptDetailSerializer(AttemptListItemSerializer):
    """User output serializer for one attempt.

    ``correct_count``, ``score_percent`` and ``questions`` are only filled for
    completed attempts (FR-39, FR-40).
    """

    questions = serializers.SerializerMethodField()

    def get_questions(self, obj: QuizAttempt) -> list[dict[str, Any]] | None:
        """Return the review for completed attempts, otherwise ``None``."""

        if obj.status != AttemptStatus.COMPLETED:
            return None
        return AttemptReviewQuestionSerializer(  # type: ignore[no-any-return]
            obj.attempt_questions.all(), many=True, context=self.context
        ).data


class AttemptStartSerializer(AttemptDetailSerializer):
    """Response of starting an attempt: the detail plus the abandoned attempt ID."""

    abandoned_attempt_id = serializers.SerializerMethodField()

    def get_abandoned_attempt_id(self, obj: QuizAttempt) -> int | None:
        """Return the ID of the attempt abandoned by this start, if any."""

        value = self.context.get("abandoned_attempt_id")
        return int(value) if value is not None else None


QuizListResponseSerializer = _paginated_response_serializer(
    "QuizListResponseSerializer", QuizWithProgressSerializer
)
TagListResponseSerializer = _paginated_response_serializer(
    "TagListResponseSerializer", TagSummarySerializer
)
AttemptListResponseSerializer = _paginated_response_serializer(
    "AttemptListResponseSerializer", AttemptListItemSerializer
)
