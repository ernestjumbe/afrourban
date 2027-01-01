"""Models for the quiz app."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class QuizDifficulty(models.TextChoices):
    """Supported quiz difficulty levels."""

    EASY = "easy", "Easy"
    INTERMEDIATE = "intermediate", "Intermediate"
    DIFFICULT = "difficult", "Difficult"


class QuizLength(models.TextChoices):
    """How long one round is. `quiz_list` holds the limits."""

    SHORT = "short", "Short"
    MEDIUM = "medium", "Medium"
    LONG = "long", "Long"


class TagKind(models.TextChoices):
    """What a tag says about a quiz."""

    TOPIC = "topic", "Topic"
    PERIOD = "period", "Time period"
    OTHER = "other", "Other"


class TopicColour(models.TextChoices):
    """The four topic colours of the site."""

    MUSIC = "music", "Music"
    FOOD = "food", "Food"
    STYLE = "style", "Art and style"
    HISTORY = "history", "History and community"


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


class GameStatus(models.TextChoices):
    """Lifecycle states of a multiplayer game."""

    LOBBY = "lobby", "Lobby"
    PLAYING = "playing", "Playing"
    FINISHED = "finished", "Finished"
    CLOSED = "closed", "Closed"


class GameClosedReason(models.TextChoices):
    """Why a game closed without finishing."""

    HOST_LEFT = "host_left", "The host left"
    EVERYONE_LEFT = "everyone_left", "Everyone left"
    REPLACED = "replaced", "The host opened another game"
    EXPIRED = "expired", "Expired"


class GamePlayerStatus(models.TextChoices):
    """Whether a player still belongs to the game."""

    ACTIVE = "active", "Active"
    LEFT = "left", "Left"
    REMOVED = "removed", "Removed by the host"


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
    # These columns have a database default too: the previous release adds tags
    # without them.
    kind = models.CharField(
        max_length=16,
        choices=TagKind.choices,
        default=TagKind.OTHER,
        db_default=TagKind.OTHER,
        help_text="Members can filter quizzes by topic and by time period.",
    )
    colour = models.CharField(
        max_length=16,
        choices=TopicColour.choices,
        blank=True,
        default="",
        db_default="",
        help_text="Colour of the quizzes on the site. Only for topics; may be empty.",
    )
    position = models.PositiveSmallIntegerField(
        default=0,
        db_default=0,
        help_text="Order of the time periods, from the earliest. Lower comes first.",
    )
    is_default = models.BooleanField(
        default=False,
        db_default=False,
        editable=False,
        help_text="The topic of published quizzes that have no other topic.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "tag"
        verbose_name_plural = "tags"
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["is_default"],
                condition=models.Q(is_default=True),
                name="quizzes_tag_one_default",
            ),
            models.CheckConstraint(
                condition=models.Q(is_default=False) | models.Q(kind="topic"),
                name="quizzes_tag_default_is_topic",
            ),
            models.CheckConstraint(
                condition=models.Q(colour="") | models.Q(kind="topic"),
                name="quizzes_tag_colour_only_for_topics",
            ),
        ]

    def __str__(self) -> str:
        """Return the tag name."""

        return self.name

    def clean(self) -> None:
        """Trim the name, and allow a colour and the default only for topics."""

        super().clean()

        errors: dict[str, list[str]] = {}
        self.name = (self.name or "").strip()
        if not self.name:
            errors["name"] = ["Tag name is required."]
        if self.kind != TagKind.TOPIC:
            if self.colour:
                errors["colour"] = ["Only a topic can have a colour."]
            if self.is_default:
                errors["kind"] = ["The default topic has to stay a topic."]
        if errors:
            raise ValidationError(errors)


class Question(models.Model):
    """Reusable multiple-choice question that can belong to many quizzes."""

    TEXT_MAX_LENGTH = 1000
    REVIEW_NOTES_MAX_LENGTH = 4000
    IMAGE_DESCRIPTION_MAX_LENGTH = 300
    IMAGE_CREDIT_MAX_LENGTH = 200
    MIN_TIME_LIMIT_SECONDS = 5
    MAX_TIME_LIMIT_SECONDS = 3600

    text = models.TextField(
        max_length=TEXT_MAX_LENGTH,
        help_text="Question prompt shown to the user.",
    )
    # The image fields are nullable: during a blue/green release the previous version
    # still inserts questions without these columns.
    image = models.ImageField(
        upload_to="quizzes/questions/",
        blank=True,
        null=True,
        help_text="Optional image shown with the question.",
    )
    image_description = models.CharField(
        max_length=IMAGE_DESCRIPTION_MAX_LENGTH,
        blank=True,
        null=True,
        help_text=(
            "Required with an image. Read out to people who cannot see the image. "
            "Say what it shows, but do not give away the answer."
        ),
    )
    image_credit = models.CharField(
        max_length=IMAGE_CREDIT_MAX_LENGTH,
        blank=True,
        null=True,
        help_text=(
            "Shown after the question is answered. "
            "For example: Photo: Ama Mensah, CC BY 4.0."
        ),
    )
    time_limit_seconds = models.PositiveIntegerField(
        help_text="Seconds a user has to answer this question.",
    )
    is_active = models.BooleanField(
        default=False,
        help_text="Only active questions can be drawn into a quiz attempt.",
    )
    # Both stay nullable: during a blue/green release the previous version still
    # inserts questions without these columns.
    difficulty = models.CharField(
        max_length=16,
        choices=QuizDifficulty.choices,
        blank=True,
        null=True,
        help_text="Difficulty level of this question. Empty means not classified.",
    )
    review_notes = models.TextField(
        max_length=REVIEW_NOTES_MAX_LENGTH,
        blank=True,
        null=True,
        help_text=(
            "Staff only: sources, explanation and warnings. Never shown to users, "
            "because it can give away the answer."
        ),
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
            # ImageField stores "" (not NULL) when empty, so both count as absent.
            models.CheckConstraint(
                condition=(
                    models.Q(image__isnull=True)
                    | models.Q(image="")
                    | (
                        models.Q(image_description__isnull=False)
                        & ~models.Q(image_description="")
                    )
                ),
                name="quizzes_question_image_has_description",
                violation_error_message="An image needs a description.",
            ),
        ]

    def __str__(self) -> str:
        """Return a short preview of the question text."""

        return self.text[:60]

    def clean(self) -> None:
        """Trim the texts, check the time limit, and keep image and texts together."""

        super().clean()

        self.text = (self.text or "").strip()
        self.difficulty = _normalize_optional_text(self.difficulty)
        self.review_notes = _normalize_optional_text(self.review_notes)
        self.image_description = _normalize_optional_text(self.image_description)
        self.image_credit = _normalize_optional_text(self.image_credit)

        errors: dict[str, list[str]] = {}
        if not self.text:
            errors["text"] = ["Question text is required."]

        if self.image:
            if not self.image_description:
                errors["image_description"] = ["Describe the image."]
        else:
            for field in ("image_description", "image_credit"):
                if getattr(self, field):
                    errors[field] = ["Add an image, or leave this empty."]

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
    countries = models.ManyToManyField(
        "places.Country",
        related_name="quizzes",
        blank=True,
        help_text="Countries this quiz is about.",
    )
    regions = models.ManyToManyField(
        "places.Region",
        related_name="quizzes",
        blank=True,
        help_text="Regions this quiz is about as a whole.",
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


class QuizGame(models.Model):
    """One multiplayer round of a quiz, played in step by up to six people."""

    CODE_LENGTH = 6

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.PROTECT,
        related_name="games",
        help_text="Quiz being played.",
    )
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="hosted_quiz_games",
        blank=True,
        null=True,
        help_text="User who created the game. Empty after their account is deleted.",
    )
    code = models.CharField(
        max_length=CODE_LENGTH,
        unique=True,
        help_text="Code that people use to join.",
    )
    status = models.CharField(
        max_length=16,
        choices=GameStatus.choices,
        default=GameStatus.LOBBY,
        help_text="Lifecycle state of the game.",
    )
    closed_reason = models.CharField(
        max_length=16,
        choices=GameClosedReason.choices,
        blank=True,
        default="",
        help_text="Why the game closed without finishing.",
    )
    total_questions = models.PositiveSmallIntegerField(
        help_text="Number of questions in the game, copied from the quiz.",
    )
    current_position = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="1-based position of the current question. Empty in the lobby.",
    )
    opens_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When the current question opens.",
    )
    deadline_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When the answer window of the current question closes.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(blank=True, null=True)
    ended_at = models.DateTimeField(blank=True, null=True)
    last_activity_at = models.DateTimeField(
        default=timezone.now,
        help_text="When a player last contacted the game.",
    )

    class Meta:
        verbose_name = "quiz game"
        verbose_name_plural = "quiz games"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["host"],
                condition=models.Q(status="lobby"),
                name="quizzes_game_one_lobby_per_host",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact game summary."""

        return f"QuizGame(id={self.pk}, quiz={self.quiz_id}, status={self.status})"


class QuizGamePlayer(models.Model):
    """One person's seat in a game, and their score when it has finished."""

    MAX_SEATS = 6

    game = models.ForeignKey(
        QuizGame,
        on_delete=models.CASCADE,
        related_name="players",
        help_text="Game the player belongs to.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="quiz_game_players",
        blank=True,
        null=True,
        help_text="Player. Empty after their account is deleted.",
    )
    seat = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="Seat from 1 to 6. Empty after the host removed the player.",
    )
    status = models.CharField(
        max_length=16,
        choices=GamePlayerStatus.choices,
        default=GamePlayerStatus.ACTIVE,
        help_text="Whether the player is still in the game.",
    )
    last_seen_at = models.DateTimeField(
        default=timezone.now,
        help_text="When the player last contacted the game.",
    )
    correct_count = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="Right answers. Set when the game finishes.",
    )
    answer_time_ms = models.PositiveIntegerField(
        blank=True,
        null=True,
        help_text="Total answer time. Set when the game finishes.",
    )
    place = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="Place in the ranking. Set when the game finishes.",
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "quiz game player"
        verbose_name_plural = "quiz game players"
        ordering = ["seat", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["game", "user"],
                name="quizzes_gameplayer_unique_user",
            ),
            models.UniqueConstraint(
                fields=["game", "seat"],
                name="quizzes_gameplayer_unique_seat",
            ),
            models.CheckConstraint(
                condition=models.Q(seat__isnull=True)
                | models.Q(seat__gte=1, seat__lte=6),
                name="quizzes_gameplayer_seat_range",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact player summary."""

        return f"QuizGamePlayer(game={self.game_id}, seat={self.seat})"


class QuizGameInvite(models.Model):
    """The host's invite to a follower. The host of the game is always the inviter."""

    game = models.ForeignKey(
        QuizGame,
        on_delete=models.CASCADE,
        related_name="invites",
        help_text="Game the member is invited to.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_game_invites",
        help_text="Member who is invited.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "quiz game invite"
        verbose_name_plural = "quiz game invites"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["game", "user"], name="quizzes_gameinvite_unique"
            ),
        ]

    def __str__(self) -> str:
        """Return a compact invite summary."""

        return f"QuizGameInvite(game={self.game_id}, user={self.user_id})"


class QuizNameReport(models.Model):
    """A host's report to staff about another player's name."""

    game = models.ForeignKey(
        QuizGame,
        on_delete=models.CASCADE,
        related_name="name_reports",
        help_text="Game in which the name was shown.",
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_name_reports",
        help_text="User whose name was reported.",
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="quiz_name_reports_made",
        blank=True,
        null=True,
        help_text="Host who reported the name.",
    )
    reported_name = models.CharField(
        max_length=255,
        help_text="The name as it was shown when it was reported.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    handled_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When staff handled the report. Empty while it is open.",
    )
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="quiz_name_reports_handled",
        blank=True,
        null=True,
        help_text="Staff user who handled the report.",
    )

    class Meta:
        verbose_name = "quiz name report"
        verbose_name_plural = "quiz name reports"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["game", "reported_user"],
                name="quizzes_namereport_unique",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact report summary."""

        return f"QuizNameReport(id={self.pk}, game={self.game_id})"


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
    game = models.ForeignKey(
        QuizGame,
        on_delete=models.PROTECT,
        related_name="attempts",
        blank=True,
        null=True,
        help_text="Multiplayer game of this attempt. Empty for a solo attempt.",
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
                condition=models.Q(status="in_progress", game__isnull=True),
                name="quizzes_attempt_one_solo_in_progress",
            ),
            models.UniqueConstraint(
                fields=["user", "game"],
                name="quizzes_attempt_unique_user_game",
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


class QuizBookmark(models.Model):
    """A private link between one user and one quiz.

    Only the user may learn that it exists, so it is not in the admin.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_bookmarks",
        help_text="User who bookmarked the quiz.",
    )
    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="bookmarks",
        help_text="Quiz that was bookmarked.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "quiz bookmark"
        verbose_name_plural = "quiz bookmarks"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "quiz"], name="quizzes_bookmark_unique"
            ),
        ]

    def __str__(self) -> str:
        """Name nobody: the admin lists this text when it deletes a quiz."""

        return f"QuizBookmark({self.pk})"


class SampleQuestion(models.Model):
    """A question that staff chose for visitors without an account.

    It takes the place of the automatic question of the day. Days are UTC days,
    like the automatic question's.
    """

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="sample_periods",
        help_text="An active question from a published quiz. Its answer becomes public.",
    )
    starts_on = models.DateField(help_text="First day it is shown.")
    ends_on = models.DateField(help_text="Last day it is shown.")
    compare = models.BooleanField(
        "compare with the automatic question",
        default=True,
        help_text=(
            "Visitors get this question or the automatic one by chance, so the "
            "results show which one leads to more accounts."
        ),
    )
    note = models.CharField(
        max_length=200,
        blank=True,
        help_text="Why you chose it, such as the post it belongs to. Staff only.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "sample question"
        verbose_name_plural = "sample questions"
        ordering = ["-starts_on", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_on__gte=models.F("starts_on")),
                name="quizzes_samplequestion_ends_after_start",
                violation_error_message="The last day can't be before the first day.",
            ),
        ]

    def __str__(self) -> str:
        """Return a compact summary."""

        return f"{self.question} ({self.starts_on} to {self.ends_on})"


class SampleQuestionResult(models.Model):
    """What visitors did with one sample question on one day.

    Only totals. Nothing says who saw, answered or signed up, and nothing links a
    visit to an account: keep it that way.
    """

    day = models.DateField()
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="sample_results"
    )
    is_chosen = models.BooleanField(
        "chosen by staff", help_text="No means the automatic question of the day."
    )
    shown = models.PositiveIntegerField(default=0)
    answered = models.PositiveIntegerField(default=0)
    correct = models.PositiveIntegerField(default=0)
    signed_up = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "sample question result"
        verbose_name_plural = "sample question results"
        ordering = ["-day", "-is_chosen", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["day", "question"], name="quizzes_sampleresult_unique"
            ),
        ]

    def __str__(self) -> str:
        """Return a compact summary."""

        return f"{self.question} on {self.day}"
