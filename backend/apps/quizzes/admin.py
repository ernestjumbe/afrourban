"""Admin registration for quizzes models.

The admin site writes through the ORM. Lifecycle flags (``is_active`` and
``is_published``) are read-only and change only through admin actions that call
the same services as the API.
"""

from __future__ import annotations

from typing import Any, Callable

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.actions import delete_selected
from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.forms.models import BaseInlineFormSet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.text import slugify
from rest_framework.exceptions import APIException

from apps.common.admin import HidePrivateRelationsMixin
from apps.quizzes import services
from apps.quizzes.sample_question_services import sample_question_compare
from apps.images.forms import ProcessedImagesMixin
from apps.images.kinds import ImageKind
from apps.quizzes.models import (
    Choice,
    Question,
    Quiz,
    QuizAttempt,
    QuizAttemptQuestion,
    QuizGame,
    QuizGamePlayer,
    QuizNameReport,
    QuizQuestion,
    SampleQuestion,
    SampleQuestionResult,
    Tag,
    TagKind,
)


def _flatten_detail(detail: Any) -> list[str]:
    """Flatten a DRF error detail (string, list or dict) into messages."""

    if isinstance(detail, dict):
        return [
            message for value in detail.values() for message in _flatten_detail(value)
        ]
    if isinstance(detail, (list, tuple)):
        return [message for value in detail for message in _flatten_detail(value)]
    return [str(detail)]


def _error_text(error: APIException) -> str:
    """Return a readable one-line message for a DRF service rejection."""

    return " ".join(_flatten_detail(error.detail))


class TagAdminForm(forms.ModelForm):
    """Tag form that validates the generated slug before saving."""

    class Meta:
        model = Tag
        fields = ("name", "kind", "colour", "position")

    def clean_name(self) -> str:
        """Reject blank names and names whose slug is empty or already taken."""

        name = (self.cleaned_data.get("name") or "").strip()
        slug = slugify(name)[: Tag.SLUG_MAX_LENGTH]
        if not slug:
            raise forms.ValidationError("Tag name must contain letters or digits.")
        duplicates = Tag.objects.filter(slug=slug)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("A tag with this slug already exists.")
        return name

    def clean(self) -> dict[str, Any]:
        """Clear the colour of a tag that stops being a topic, as the services do."""

        super().clean()
        data = self.cleaned_data
        kind = data.get("kind", self.instance.kind)
        if kind != TagKind.TOPIC and "colour" not in self.changed_data:
            data["colour"] = ""
        return data


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    """Admin interface for tags."""

    form = TagAdminForm
    list_display = ("name", "slug", "kind", "colour", "position", "created_at")
    list_filter = ("kind",)
    search_fields = ("name", "slug")
    ordering = ("name", "id")
    fields = (
        "name",
        "kind",
        "colour",
        "position",
        "slug",
        "is_default",
        "created_at",
        "updated_at",
    )
    actions = ("delete_selected",)

    def get_readonly_fields(
        self, request: HttpRequest, obj: Tag | None = None
    ) -> tuple[str, ...]:
        """The default topic has to stay a topic."""

        readonly = ("slug", "is_default", "created_at", "updated_at")
        if obj is not None and obj.is_default:
            return ("kind", *readonly)
        return readonly

    def has_delete_permission(
        self, request: HttpRequest, obj: Tag | None = None
    ) -> bool:
        """Published quizzes without another topic need the default one."""

        if obj is not None and obj.is_default:
            return False
        return super().has_delete_permission(request, obj)

    @admin.action(description="Delete selected tags", permissions=["delete"])
    def delete_selected(
        self, request: HttpRequest, queryset: QuerySet[Tag]
    ) -> HttpResponse | None:
        """Delete the selected tags, but leave out the default topic."""

        default = queryset.filter(is_default=True).first()
        if default is not None:
            self.message_user(
                request,
                f"“{default}” is the topic of quizzes that have no other topic, so "
                "it cannot be deleted.",
                level=messages.WARNING,
            )
            queryset = queryset.filter(is_default=False)
            if not queryset.exists():
                return None
        return delete_selected(self, request, queryset)  # type: ignore[no-any-return]

    def delete_model(self, request: HttpRequest, obj: Tag) -> None:
        """Delete through the service, which keeps a topic on published quizzes."""

        services.tag_delete(tag=obj)

    def delete_queryset(self, request: HttpRequest, queryset: QuerySet[Tag]) -> None:
        """Delete several tags, and keep a topic on published quizzes."""

        with transaction.atomic():
            quiz_ids = services.tags_published_quiz_ids(tags=queryset)
            super().delete_queryset(request, queryset)
            services.quizzes_ensure_topic(quiz_ids=quiz_ids)

    def save_model(
        self, request: HttpRequest, obj: Tag, form: Any, change: bool
    ) -> None:
        """Generate the slug here, in step with the services' slugify rule."""

        obj.slug = slugify(obj.name)[: Tag.SLUG_MAX_LENGTH]
        super().save_model(request, obj, form, change)
        services.quizzes_ensure_topic(
            quiz_ids=services.tags_published_quiz_ids(tags=[obj])
        )


class ChoiceInlineFormSet(BaseInlineFormSet):
    """Formset that enforces the choice rules of FR-8."""

    def clean(self) -> None:
        """Require 2+ choices and one correct choice when the question is active."""

        super().clean()
        if any(self.errors):
            return

        total = 0
        correct = 0
        for form in self.forms:
            data = getattr(form, "cleaned_data", None)
            if not data or data.get("DELETE"):
                continue
            if not form.has_changed() and form.instance.pk is None:
                continue
            total += 1
            if data.get("is_correct"):
                correct += 1

        # The database allows one correct choice per question at all times.
        if correct > 1:
            raise forms.ValidationError("A question can have only one correct choice.")

        question = self.instance
        if question.pk and question.is_active:
            if total < 2:
                raise forms.ValidationError(
                    "An active question needs at least two choices."
                )
            if correct != 1:
                raise forms.ValidationError(
                    "An active question needs exactly one correct choice."
                )

    def save(self, commit: bool = True) -> list[Choice]:
        """Unset a demoted correct choice first so the unique constraint holds."""

        if commit:
            for form in self.initial_forms:
                data = getattr(form, "cleaned_data", {})
                if (
                    "is_correct" in form.changed_data
                    and not data.get("is_correct")
                    and not data.get("DELETE")
                ):
                    Choice.objects.filter(pk=form.instance.pk).update(is_correct=False)
        return super().save(commit=commit)


class ChoiceInline(ProcessedImagesMixin, admin.TabularInline):
    """Choices edited on the question page."""

    model = Choice
    formset = ChoiceInlineFormSet
    image_kinds = {"image": ImageKind.QUIZ_CHOICE}
    extra = 2
    fields = ("text", "image", "is_correct", "position")
    ordering = ("position", "id")


def _run_action(
    modeladmin: admin.ModelAdmin,
    request: HttpRequest,
    queryset: QuerySet[Any],
    service: Callable[..., Any],
    argument: str,
    done: str,
) -> None:
    """Call ``service`` per object, reporting failures and a success count."""

    succeeded = 0
    for obj in queryset:
        try:
            service(**{argument: obj})
        except APIException as error:
            modeladmin.message_user(
                request,
                f"{obj}: {_error_text(error)}",
                level=messages.ERROR,
            )
        else:
            succeeded += 1

    if succeeded:
        modeladmin.message_user(
            request,
            f"{succeeded} {done}.",
            level=messages.SUCCESS,
        )


class QuestionAdminForm(forms.ModelForm):
    """Empties the description and credit together with the image."""

    class Meta:
        model = Question
        fields = "__all__"
        widgets = {"image_description": forms.Textarea(attrs={"rows": 4})}

    def clean(self) -> dict[str, Any]:
        """Treat a ticked "Clear" as removing all three (FR-5)."""

        data = super().clean() or self.cleaned_data
        # The file field gives False for "Clear", and None when nothing was chosen.
        if data.get("image") is False:
            data["image_description"] = None
            data["image_credit"] = None
        return data


@admin.register(Question)
class QuestionAdmin(ProcessedImagesMixin, admin.ModelAdmin):
    """Admin interface for questions with inline choices."""

    form = QuestionAdminForm
    image_kinds = {"image": ImageKind.QUIZ_QUESTION}
    inlines = (ChoiceInline,)
    list_display = (
        "text",
        "difficulty",
        "time_limit_seconds",
        "is_active",
        "has_image",
        "choice_count",
        "created_by",
        "created_at",
    )
    list_filter = ("is_active", "difficulty", "tags", "created_at")
    search_fields = ("text",)
    ordering = ("-created_at", "-id")
    list_select_related = ("created_by",)
    filter_horizontal = ("tags",)
    readonly_fields = ("is_active", "created_by", "created_at", "updated_at")
    fields = (
        "text",
        "image",
        "image_description",
        "image_credit",
        "difficulty",
        "time_limit_seconds",
        "review_notes",
        "is_active",
        "tags",
        "created_by",
        "created_at",
        "updated_at",
    )
    actions = ("activate_questions", "deactivate_questions")

    def get_queryset(self, request: HttpRequest) -> QuerySet[Question]:
        """Annotate the choice count shown in the list."""

        return super().get_queryset(request).annotate(_choice_count=Count("choices"))

    @admin.display(description="Image", boolean=True)
    def has_image(self, obj: Question) -> bool:
        """Say whether the question has an image."""

        return bool(obj.image)

    @admin.display(description="Choices", ordering="_choice_count")
    def choice_count(self, obj: Question) -> int:
        """Return the number of choices of the question."""

        return int(getattr(obj, "_choice_count", 0))

    def save_model(
        self, request: HttpRequest, obj: Question, form: Any, change: bool
    ) -> None:
        """Record the creating staff user."""

        if not change:
            obj.created_by = request.user  # type: ignore[assignment]
        super().save_model(request, obj, form, change)

    @admin.action(
        description="Activate selected questions",
        permissions=["change"],
    )
    def activate_questions(
        self, request: HttpRequest, queryset: QuerySet[Question]
    ) -> None:
        """Activate each selected question through the service."""

        _run_action(
            self,
            request,
            queryset,
            services.question_activate,
            "question",
            "question(s) activated",
        )

    @admin.action(
        description="Deactivate selected questions",
        permissions=["change"],
    )
    def deactivate_questions(
        self, request: HttpRequest, queryset: QuerySet[Question]
    ) -> None:
        """Deactivate each selected question through the service."""

        _run_action(
            self,
            request,
            queryset,
            services.question_deactivate,
            "question",
            "question(s) deactivated",
        )


class QuizQuestionInline(admin.TabularInline):
    """Question pool of a quiz; locked while the quiz is published."""

    model = QuizQuestion
    extra = 0
    autocomplete_fields = ("question",)

    def has_add_permission(self, request: HttpRequest, obj: Quiz | None) -> bool:
        """Block additions while the parent quiz is published."""

        if obj is not None and obj.is_published:
            return False
        return super().has_add_permission(request, obj)

    def has_change_permission(
        self, request: HttpRequest, obj: Quiz | None = None
    ) -> bool:
        """Block changes while the parent quiz is published."""

        if obj is not None and obj.is_published:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(
        self, request: HttpRequest, obj: Quiz | None = None
    ) -> bool:
        """Block removals while the parent quiz is published."""

        if obj is not None and obj.is_published:
            return False
        return super().has_delete_permission(request, obj)


class TopicFilter(admin.SimpleListFilter):
    """Find quizzes of one topic, and quizzes that still need one."""

    title = "topic"
    parameter_name = "topic"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        """Offer the quizzes that need work first, then every topic."""

        topics = Tag.objects.filter(kind=TagKind.TOPIC).order_by("name", "pk")
        return [
            ("default-only", "General only"),
            # The previous release can publish one during a release.
            ("none", "No topic"),
            *((str(topic.pk), topic.name) for topic in topics),
        ]

    def queryset(
        self, request: HttpRequest, queryset: QuerySet[Quiz]
    ) -> QuerySet[Quiz]:
        """Apply the chosen topic."""

        value = self.value()
        if value is None:
            return queryset
        topics = Quiz.objects.filter(tags__kind=TagKind.TOPIC)
        if value == "none":
            return queryset.exclude(pk__in=topics.values("pk"))
        if value == "default-only":
            default = Quiz.objects.filter(tags__is_default=True)
            others = Quiz.objects.filter(
                tags__in=Tag.objects.filter(kind=TagKind.TOPIC, is_default=False)
            )
            return queryset.filter(pk__in=default.values("pk")).exclude(
                pk__in=others.values("pk")
            )
        if not value.isdecimal():
            return queryset.none()
        return queryset.filter(pk__in=topics.filter(tags=int(value)).values("pk"))


class QuizPlaceFilter(admin.SimpleListFilter):
    """Find quizzes that are not about a country or region yet."""

    title = "place"
    parameter_name = "place"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        """Offer quizzes with and without a place."""

        return [("yes", "Has a place"), ("no", "No place")]

    def queryset(
        self, request: HttpRequest, queryset: QuerySet[Quiz]
    ) -> QuerySet[Quiz]:
        """Apply the chosen state."""

        placed = Quiz.objects.filter(
            Q(countries__isnull=False) | Q(regions__isnull=False)
        ).values("pk")
        if self.value() == "yes":
            return queryset.filter(pk__in=placed)
        if self.value() == "no":
            return queryset.exclude(pk__in=placed)
        return queryset


@admin.register(Quiz)
class QuizAdmin(HidePrivateRelationsMixin, admin.ModelAdmin):
    """Admin interface for quizzes with an attached-questions inline."""

    inlines = (QuizQuestionInline,)
    list_display = (
        "title",
        "difficulty",
        "question_count",
        "is_published",
        "created_by",
        "created_at",
    )
    list_filter = (
        "is_published",
        TopicFilter,
        QuizPlaceFilter,
        "difficulty",
        "tags",
        "created_at",
    )
    search_fields = ("title",)
    ordering = ("-created_at", "-id")
    list_select_related = ("created_by",)
    filter_horizontal = ("tags", "countries", "regions")
    fields = (
        "title",
        "difficulty",
        "question_count",
        "is_published",
        "tags",
        "countries",
        "regions",
        "created_by",
        "created_at",
        "updated_at",
    )
    actions = ("publish_quizzes", "unpublish_quizzes")

    def get_readonly_fields(
        self, request: HttpRequest, obj: Quiz | None = None
    ) -> tuple[str, ...]:
        """Lock ``question_count`` while the quiz is published."""

        readonly = ("is_published", "created_by", "created_at", "updated_at")
        if obj is not None and obj.is_published:
            return ("question_count", *readonly)
        return readonly

    def save_model(
        self, request: HttpRequest, obj: Quiz, form: Any, change: bool
    ) -> None:
        """Record the creating staff user."""

        if not change:
            obj.created_by = request.user  # type: ignore[assignment]
        super().save_model(request, obj, form, change)

    def save_related(
        self, request: HttpRequest, form: Any, formsets: Any, change: bool
    ) -> None:
        """Give a published quiz the default topic when staff chose none."""

        super().save_related(request, form, formsets, change)
        services.quizzes_ensure_topic(quiz_ids=[form.instance.pk])

    @admin.action(description="Publish selected quizzes", permissions=["change"])
    def publish_quizzes(self, request: HttpRequest, queryset: QuerySet[Quiz]) -> None:
        """Publish each selected quiz through the service."""

        _run_action(
            self,
            request,
            queryset,
            services.quiz_publish,
            "quiz",
            "quiz(zes) published",
        )

    @admin.action(description="Unpublish selected quizzes", permissions=["change"])
    def unpublish_quizzes(self, request: HttpRequest, queryset: QuerySet[Quiz]) -> None:
        """Unpublish each selected quiz through the service."""

        _run_action(
            self,
            request,
            queryset,
            services.quiz_unpublish,
            "quiz",
            "quiz(zes) unpublished",
        )


class QuizAttemptQuestionInline(admin.TabularInline):
    """Read-only questions of an attempt."""

    model = QuizAttemptQuestion
    extra = 0
    can_delete = False
    fields = (
        "position",
        "question",
        "outcome",
        "selected_choice",
        "served_at",
        "deadline_at",
        "answered_at",
    )
    readonly_fields = fields

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Attempt questions are never added by hand."""

        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Attempt questions are never changed by hand."""

        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Attempt questions are never deleted by hand."""

        return False


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    """Read-only admin interface for quiz attempts."""

    inlines = (QuizAttemptQuestionInline,)
    list_display = (
        "id",
        "quiz",
        "user",
        "game",
        "status",
        "correct_count",
        "total_questions",
        "started_at",
        "ended_at",
    )
    list_filter = ("status", "started_at")
    search_fields = ("quiz__title", "user__email")
    ordering = ("-started_at", "-id")
    list_select_related = ("quiz", "user", "game")

    def get_queryset(self, request: HttpRequest) -> QuerySet[QuizAttempt]:
        """Load the related objects shown on the change page."""

        return super().get_queryset(request).select_related("quiz", "user", "game")

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Attempts are created only by users taking quizzes."""

        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Attempts are immutable in the admin site."""

        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Attempts are kept as a record."""

        return False


class QuizGamePlayerInline(admin.TabularInline):
    """Read-only players of a game."""

    model = QuizGamePlayer
    extra = 0
    can_delete = False
    fields = (
        "seat",
        "user",
        "status",
        "place",
        "correct_count",
        "answer_time_ms",
        "joined_at",
        "last_seen_at",
    )
    readonly_fields = fields

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Players join through the site."""

        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Players are never changed by hand."""

        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Players are kept as a record."""

        return False


@admin.register(QuizGame)
class QuizGameAdmin(admin.ModelAdmin):
    """Read-only admin interface for multiplayer games."""

    inlines = (QuizGamePlayerInline,)
    list_display = (
        "id",
        "quiz",
        "host",
        "status",
        "closed_reason",
        "created_at",
        "started_at",
        "ended_at",
    )
    list_filter = ("status", "closed_reason", "created_at")
    search_fields = ("quiz__title", "host__email", "code")
    ordering = ("-created_at", "-id")
    list_select_related = ("quiz", "host")

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Games are created only by users."""

        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Games are immutable in the admin site."""

        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Games are kept as a record."""

        return False


class OpenReportFilter(admin.SimpleListFilter):
    """Filter name reports by whether staff have handled them."""

    title = "state"
    parameter_name = "state"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        """Offer open and handled reports."""

        return [("open", "Open"), ("handled", "Handled")]

    def queryset(
        self, request: HttpRequest, queryset: QuerySet[QuizNameReport]
    ) -> QuerySet[QuizNameReport]:
        """Apply the chosen state."""

        if self.value() == "open":
            return queryset.filter(handled_at__isnull=True)
        if self.value() == "handled":
            return queryset.filter(handled_at__isnull=False)
        return queryset


@admin.register(QuizNameReport)
class QuizNameReportAdmin(admin.ModelAdmin):
    """Names that hosts reported. Staff can only mark them as handled."""

    actions = ("mark_as_handled",)
    fields = (
        "reported_name",
        "reported_user",
        "profile",
        "reported_by",
        "game",
        "created_at",
        "handled_at",
        "handled_by",
    )
    readonly_fields = fields
    list_display = (
        "id",
        "reported_name",
        "profile",
        "game",
        "created_at",
        "handled_at",
        "handled_by",
    )
    list_filter = (OpenReportFilter, "created_at")
    search_fields = ("reported_name", "reported_user__email")
    ordering = ("-created_at", "-id")
    list_select_related = ("reported_user", "game", "handled_by")

    @admin.display(description="Change the name")
    def profile(self, obj: QuizNameReport) -> str:
        """Link to the profile, where staff can change the display name."""

        url = reverse("admin:profiles_profile_change", args=[obj.reported_user_id])
        return format_html('<a href="{}">Open the profile</a>', url)

    @admin.action(description="Mark as handled", permissions=["change"])
    def mark_as_handled(
        self, request: HttpRequest, queryset: QuerySet[QuizNameReport]
    ) -> None:
        """Store who handled the open reports, and when."""

        count = queryset.filter(handled_at__isnull=True).update(
            handled_at=timezone.now(), handled_by=request.user
        )
        self.message_user(request, f"Reports marked as handled: {count}.")

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Reports are made only by hosts."""

        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Reports go only when the reported account or the game is deleted."""

        return False


class SampleQuestionAdminForm(forms.ModelForm):
    """Refuses a question that visitors could not see."""

    class Meta:
        model = SampleQuestion
        fields = ("question", "starts_on", "ends_on", "compare", "note")

    def clean_question(self) -> Question:
        """Only active questions of published quizzes are ever shown."""

        question: Question = self.cleaned_data["question"]
        if not question.is_active:
            raise forms.ValidationError("This question is not active.")
        if not question.quiz_questions.filter(quiz__is_published=True).exists():
            raise forms.ValidationError("This question is in no published quiz.")
        return question


@admin.register(SampleQuestion)
class SampleQuestionAdmin(admin.ModelAdmin):
    """Choose what visitors without an account can answer on the homepage."""

    form = SampleQuestionAdminForm
    autocomplete_fields = ("question",)
    list_display = ("question", "starts_on", "ends_on", "compare", "period", "note")
    list_filter = ("compare", "starts_on")
    list_select_related = ("question",)
    search_fields = ("question__text", "note")
    date_hierarchy = "starts_on"

    @admin.display(description="Now")
    def period(self, obj: SampleQuestion) -> str:
        """Say whether visitors can get it today."""

        today = timezone.now().date()
        if obj.ends_on < today:
            return "Ended"
        if obj.starts_on > today:
            return "Planned"
        return "Shown"


@admin.register(SampleQuestionResult)
class SampleQuestionResultAdmin(admin.ModelAdmin):
    """Read-only totals, with chosen questions set against automatic ones."""

    change_list_template = "admin/quizzes/samplequestionresult/change_list.html"
    list_display = (
        "day",
        "question",
        "is_chosen",
        "shown",
        "answered",
        "correct",
        "signed_up",
        "sign_up_rate",
    )
    list_filter = ("is_chosen", "day")
    list_select_related = ("question",)
    search_fields = ("question__text",)
    date_hierarchy = "day"

    @admin.display(description="Signed up, of 100 shown")
    def sign_up_rate(self, obj: SampleQuestionResult) -> str:
        """Return the share of visits that led to an account."""

        return f"{100 * obj.signed_up / obj.shown:.1f}" if obj.shown else "-"

    def changelist_view(
        self, request: HttpRequest, extra_context: dict[str, Any] | None = None
    ) -> HttpResponse:
        """Add the comparison of the listed results above the list."""

        response = super().changelist_view(request, extra_context)
        if isinstance(response, TemplateResponse) and response.context_data:
            changelist = response.context_data.get("cl")
            if changelist is not None:
                response.context_data["comparison"] = sample_question_compare(
                    changelist.queryset
                )
        return response

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Results are counted by the site."""

        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Results are never changed by hand."""

        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        """Results are kept as a record."""

        return False
