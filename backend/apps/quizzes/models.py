"""Models for the quiz app."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class QuizDifficulty(models.TextChoices):
    """Supported quiz difficulty levels."""

    EASY = "easy", "Easy"
    INTERMEDIATE = "intermediate", "Intermediate"
    DIFFICULT = "difficult", "Difficult"


class AttemptStatus(models.TextChoices):
    """Lifecycle states of a quiz attempt."""

    IN_PROGRESS = "in_progress", "In progress"
    COMPLETED = "completed", "Completed"
    ABANDONED = "abandoned", "Abandoned"


class AttemptQuestionOutcome(models.TextChoices):
    """Result of one question inside an attempt."""

    PENDING = "pending", "Pending"
    CORRECT = "correct", "Correct"
    INCORRECT = "incorrect", "Incorrect"
    TIMED_OUT = "timed_out", "Timed out"


def _normalize_optional_text(value: str | None) -> str | None:
    """Trim optional string values and collapse blanks to ``None``."""

    if value is None:
        return None

    normalized_value = value.strip()
    return normalized_value or None


class Tag(models.Model):
    """Label shared by quizzes and questions for searching and grouping."""

    NAME_MAX_LENGTH = 50
    SLUG_MAX_LENGTH = 60

    name = models.CharField(
        max_length=NAME_MAX_LENGTH,
        help_text="Human-readable tag name.",
    )
    slug = models.SlugField(
        max_length=SLUG_MAX_LENGTH,
        unique=True,
        help_text="Unique URL-safe identifier generated from the name.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "tag"
        verbose_name_plural = "tags"
        ordering = ["name", "id"]

    def __str__(self) -> str:
        """Return the tag name."""

        return self.name

    def clean(self) -> None:
        """Trim the tag name and reject blank values."""

        super().clean()

        self.name = (self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": ["Tag name is required."]})


class Question(models.Model):
    """Reusable multiple-choice question that can belong to many quizzes."""

    TEXT_MAX_LENGTH = 1000
    MIN_TIME_LIMIT_SECONDS = 5
    MAX_TIME_LIMIT_SECONDS = 3600

    text = models.TextField(
        max_length=TEXT_MAX_LENGTH,
        help_text="Question prompt shown to the user.",
    )
    time_limit_seconds = models.PositiveIntegerField(
        help_text="Seconds a user has to answer this question.",
    )
    is_active = models.BooleanField(
        default=False,
        help_text="Only active questions can be drawn into a quiz attempt.",
    )
    tags = models.ManyToManyField(
        Tag,
        related_name="questions",
        blank=True,
        help_text="Tags applied to this question.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_quiz_questions",
        blank=True,
        null=True,
        help_text="Staff user who created this question.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "question"
        verbose_name_plural = "questions"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    time_limit_seconds__gte=5,
                    time_limit_seconds__lte=3600,
                ),
                name="quizzes_question_time_limit_range",
            ),
        ]

    def __str__(self) -> str:
        """Return a short preview of the question text."""

        return self.text[:60]

    def clean(self) -> None:
        """Trim the prompt and enforce the time-limit range."""

        super().clean()

        self.text = (self.text or "").strip()

        errors: dict[str, list[str]] = {}
        if not self.text:
            errors["text"] = ["Question text is required."]

        if self.time_limit_seconds is not None and not (
            self.MIN_TIME_LIMIT_SECONDS
            <= self.time_limit_seconds
            <= self.MAX_TIME_LIMIT_SECONDS
        ):
            errors["time_limit_seconds"] = [
                "Time limit must be between "
                f"{self.MIN_TIME_LIMIT_SECONDS} and {self.MAX_TIME_LIMIT_SECONDS} "
                "seconds."
            ]

        if errors:
            raise ValidationError(errors)


class Choice(models.Model):
    """One answer option of a question. It is either text or an image."""

    TEXT_MAX_LENGTH = 255

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="choices",
        help_text="Question this choice belongs to.",
    )
    text = models.CharField(
        max_length=TEXT_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="Text of the choice. Mutually exclusive with the image.",
    )
    image = models.ImageField(
        upload_to="quizzes/choices/",
        blank=True,
        null=True,
        help_text="Image of the choice. Mutually exclusive with the text.",
    )
    is_correct = models.BooleanField(
        default=False,
        help_text="Whether this is the single correct choice of the question.",
    )
    position = models.PositiveSmallIntegerField(
        default=0,
        help_text="Display order of the choice inside the question.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "choice"
        verbose_name_plural = "choices"
        ordering = ["position", "id"]
        constraints = [
            models.CheckConstraint(
                # ImageField stores "" (not NULL) when empty, so both count as absent.
                condition=(
                    (
                        models.Q(text__isnull=False)
                        & ~models.Q(text="")
                        & (models.Q(image__isnull=True) | models.Q(image=""))
                    )
                    | (
                        (models.Q(text__isnull=True) | models.Q(text=""))
                        & models.Q(image__isnull=False)
                        & ~models.Q(image="")
                    )
                ),
                name="quizzes_choice_text_xor_image",
            ),
            models.UniqueConstraint(
                fields=["question"],
                condition=models.Q(is_correct=True),
                name="quizzes_choice_one_correct_per_question",
            ),
        ]

    def __str__(self) -> str:
        """Return the choice text or a placeholder for image choices."""

        return self.text or f"Image choice {self.pk}"

    def clean(self) -> None:
        """Trim text and require exactly one of text and image."""

        super().clean()

        self.text = _normalize_optional_text(self.text)
        has_text = self.text is not None
        has_image = bool(self.image)
        if has_text == has_image:
            raise ValidationError(
                {"text": ["A choice must have either text or an image, not both."]}
            )


class Quiz(models.Model):
    """Collection of questions from which attempts draw a random subset."""

    TITLE_MAX_LENGTH = 255
    MIN_QUESTION_COUNT = 2

    title = models.CharField(
        max_length=TITLE_MAX_LENGTH,
        help_text="Quiz title.",
    )
    difficulty = models.CharField(
        max_length=16,
        choices=QuizDifficulty.choices,
        help_text="Difficulty level of the quiz.",
    )
    question_count = models.PositiveSmallIntegerField(
        help_text="Number of questions presented in one attempt.",
    )
    is_published = models.BooleanField(
        default=False,
        help_text="Only published quizzes are visible to users.",
    )
    tags = models.ManyToManyField(
        Tag,
        related_name="quizzes",
        blank=True,
        help_text="Tags applied to this quiz.",
    )
    questions = models.ManyToManyField(
        Question,
        through="QuizQuestion",
        related_name="quizzes",
        blank=True,
        help_text="Question pool attached to this quiz.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_quizzes",
        blank=True,
        null=True,
        help_text="Staff user who created this quiz.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "quiz"
        verbose_name_plural = "quizzes"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["is_published", "-created_at"]),
            models.Index(fields=["difficulty"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(question_count__gte=2),
                name="quizzes_quiz_question_count_min",
            ),
        ]

    def __str__(self) -> str:
        """Return the quiz title."""

        return self.title

    def clean(self) -> None:
        """Trim the title and enforce the minimum question count."""

        super().clean()

        self.title = (self.title or "").strip()

        errors: dict[str, list[str]] = {}
        if not self.title:
            errors["title"] = ["Title is required."]

        if self.question_count is not None and (
            self.question_count < self.MIN_QUESTION_COUNT
        ):
            errors["question_count"] = [
                f"A quiz must present at least {self.MIN_QUESTION_COUNT} questions."
            ]

        if errors:
            raise ValidationError(errors)


class QuizQuestion(models.Model):
    """Link between a quiz and a question in its pool."""

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="quiz_questions",
        help_text="Quiz the question is attached to.",
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="quiz_questions",
        help_text="Question attached to the quiz.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "quiz question"
        verbose_name_plural = "quiz questions"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["quiz", "question"],
                name="quizzes_quizquestion_unique",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact link summary."""

        return f"QuizQuestion(quiz={self.quiz_id}, question={self.question_id})"


class QuizAttempt(models.Model):
    """One run of a quiz by a user."""

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.PROTECT,
        related_name="attempts",
        help_text="Quiz being attempted.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_attempts",
        help_text="User taking the quiz.",
    )
    status = models.CharField(
        max_length=16,
        choices=AttemptStatus.choices,
        default=AttemptStatus.IN_PROGRESS,
        help_text="Lifecycle state of the attempt.",
    )
    total_questions = models.PositiveSmallIntegerField(
        help_text="Number of questions in this attempt, copied from the quiz.",
    )
    correct_count = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="Number of correct answers. Set when the attempt completes.",
    )
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When the attempt was completed or abandoned.",
    )

    class Meta:
        verbose_name = "quiz attempt"
        verbose_name_plural = "quiz attempts"
        ordering = ["-started_at", "-id"]
        indexes = [
            models.Index(fields=["user", "quiz", "-started_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "quiz"],
                condition=models.Q(status="in_progress"),
                name="quizzes_attempt_one_in_progress",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact attempt summary."""

        return (
            f"QuizAttempt(quiz={self.quiz_id}, user={self.user_id}, "
            f"status={self.status})"
        )


class QuizAttemptQuestion(models.Model):
    """One question of an attempt with its order, timing and outcome."""

    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name="attempt_questions",
        help_text="Attempt this question belongs to.",
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.PROTECT,
        related_name="attempt_questions",
        help_text="Question presented in the attempt.",
    )
    position = models.PositiveSmallIntegerField(
        help_text="1-based order of the question inside the attempt.",
    )
    time_limit_seconds = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Time limit copied from the question when it was served.",
    )
    served_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When the question was first served to the user.",
    )
    deadline_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When the answer window closes.",
    )
    answered_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When an answer was submitted.",
    )
    selected_choice = models.ForeignKey(
        Choice,
        on_delete=models.PROTECT,
        related_name="attempt_selections",
        blank=True,
        null=True,
        help_text="Choice picked by the user.",
    )
    outcome = models.CharField(
        max_length=16,
        choices=AttemptQuestionOutcome.choices,
        default=AttemptQuestionOutcome.PENDING,
        help_text="Result of this question.",
    )

    class Meta:
        verbose_name = "quiz attempt question"
        verbose_name_plural = "quiz attempt questions"
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "position"],
                name="quizzes_attemptquestion_unique_position",
            ),
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="quizzes_attemptquestion_unique_question",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact summary."""

        return (
            f"QuizAttemptQuestion(attempt={self.attempt_id}, "
            f"position={self.position}, outcome={self.outcome})"
        )
