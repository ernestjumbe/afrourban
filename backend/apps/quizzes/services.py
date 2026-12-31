"""Services for quiz write operations."""

from __future__ import annotations

import math
import random
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Iterable, Sequence

import structlog
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import ValidationError

from apps.images.kinds import ImageKind
from apps.images.services import image_upload_use
from apps.places.models import Country, Region
from apps.quizzes.exceptions import Conflict
from apps.quizzes.models import (
    AttemptQuestionOutcome,
    AttemptStatus,
    Choice,
    Question,
    Quiz,
    QuizAttempt,
    QuizAttemptQuestion,
    QuizQuestion,
    Tag,
    TagKind,
)
from apps.quizzes.selectors import (
    attempt_get_latest_for_user,
    quiz_eligible_question_ids,
)

if TYPE_CHECKING:
    from apps.users.models import CustomUser

logger = structlog.get_logger(__name__)

_UNSET = object()

DEFAULT_TOPIC_NAME = "General"
DEFAULT_TOPIC_SLUG = "general"

MIN_CHOICES_FOR_ACTIVE_QUESTION = 2
QUESTION_NOT_READY_ERROR = (
    "A question needs at least two choices and exactly one correct choice."
)


def log_quiz_outcome(*, outcome: str, **fields: Any) -> None:
    """Log a structured quiz-domain outcome."""

    logger.info("quiz_service_outcome", outcome=outcome, **fields)


def _coerce_django_validation_error(
    exc: DjangoValidationError,
) -> dict[str, list[str]]:
    """Convert a Django ``ValidationError`` into a field-to-messages mapping."""

    if hasattr(exc, "message_dict"):
        return {
            field_name: [str(message) for message in messages]
            for field_name, messages in exc.message_dict.items()
        }

    return {"non_field_errors": [str(message) for message in exc.messages]}


def _resolve_tags(*, tag_ids: Sequence[int]) -> list[Tag]:
    """Load tags by id and reject unknown ids with a 400 on ``tag_ids``."""

    unique_ids = list(dict.fromkeys(tag_ids))
    tags = list(Tag.objects.filter(pk__in=unique_ids))
    if len(tags) != len(unique_ids):
        found_ids = {tag.pk for tag in tags}
        missing = [tag_id for tag_id in unique_ids if tag_id not in found_ids]
        raise ValidationError(
            {"tag_ids": [f"Unknown tag ids: {', '.join(map(str, missing))}."]}
        )
    return tags


def _resolve_countries(*, codes: Sequence[str]) -> list[Country]:
    """Load countries by code and reject unknown codes with a 400."""

    countries = list(Country.objects.filter(pk__in=codes))
    _reject_unknown_codes(
        field="country_codes", codes=codes, found={item.pk for item in countries}
    )
    return countries


def _resolve_regions(*, codes: Sequence[str]) -> list[Region]:
    """Load regions by code and reject unknown codes with a 400."""

    regions = list(Region.objects.filter(pk__in=codes))
    _reject_unknown_codes(
        field="region_codes", codes=codes, found={item.pk for item in regions}
    )
    return regions


def _reject_unknown_codes(*, field: str, codes: Sequence[str], found: set[str]) -> None:
    missing = [code for code in dict.fromkeys(codes) if code not in found]
    if missing:
        raise ValidationError({field: [f"Unknown codes: {', '.join(missing)}."]})


def _full_clean(instance: Any) -> None:
    """Run ``full_clean`` and raise a DRF ``ValidationError`` on failure."""

    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(_coerce_django_validation_error(exc)) from exc


# Tags


def _build_tag_slug(*, name: str) -> str:
    """Build a slug for a trimmed tag name or reject names without one."""

    slug = slugify(name)[: Tag.SLUG_MAX_LENGTH].strip("-")
    if not slug:
        raise ValidationError({"name": ["Tag name must contain letters or numbers."]})
    return slug


def default_topic_get() -> Tag:
    """Return the topic of quizzes without another one, creating it when missing.

    A migration creates it. Tests with real transactions empty the tables.
    """

    topic = Tag.objects.filter(is_default=True).first()
    if topic is not None:
        return topic
    values = {"kind": TagKind.TOPIC, "colour": "", "is_default": True}
    topic, _ = Tag.objects.update_or_create(
        slug=DEFAULT_TOPIC_SLUG,
        defaults=values,
        create_defaults={"name": DEFAULT_TOPIC_NAME, **values},
    )
    return topic


def quizzes_ensure_topic(*, quiz_ids: Iterable[int]) -> None:
    """Give the default topic to those of the quizzes that are published without one.

    Call it in the transaction of every change that can take a topic away.
    """

    with_topic = Quiz.objects.filter(tags__kind=TagKind.TOPIC).values("pk")
    lacking = list(
        Quiz.objects.filter(pk__in=list(quiz_ids), is_published=True)
        .exclude(pk__in=with_topic)
        .values_list("pk", flat=True)
    )
    if not lacking:
        return
    default_topic_get().quizzes.add(*lacking)
    log_quiz_outcome(outcome="quizzes_default_topic_added", quiz_count=len(lacking))


def tags_published_quiz_ids(*, tags: Iterable[Tag]) -> list[int]:
    """Return the published quizzes with any of the tags. Ask before a deletion."""

    return list(
        Quiz.objects.filter(is_published=True, tags__in=list(tags))
        .distinct()
        .values_list("pk", flat=True)
    )


def _save_tag(*, tag: Tag, name: str) -> Tag:
    """Apply a name and generated slug to a tag, then validate and save it."""

    tag.name = (name or "").strip()
    if not tag.name:
        raise ValidationError({"name": ["Tag name is required."]})

    tag.slug = _build_tag_slug(name=tag.name)
    duplicate_error = ValidationError(
        {"name": ["A tag with this name already exists."]}
    )
    if Tag.objects.filter(slug=tag.slug).exclude(pk=tag.pk).exists():
        raise duplicate_error

    try:
        _full_clean(tag)
    except ValidationError as exc:
        if isinstance(exc.detail, dict) and "slug" in exc.detail:
            raise duplicate_error from exc
        raise

    try:
        with transaction.atomic():
            tag.save()
    except IntegrityError as exc:
        raise duplicate_error from exc
    return tag


def tag_create(
    *,
    name: str,
    kind: str = "other",
    colour: str = "",
    position: int = 0,
) -> Tag:
    """Create a tag with a slug generated from its name."""

    try:
        tag = _save_tag(tag=Tag(kind=kind, colour=colour, position=position), name=name)
    except ValidationError:
        log_quiz_outcome(outcome="tag_create_rejected", reason="invalid_input")
        raise

    log_quiz_outcome(outcome="tag_created", tag_id=tag.pk)
    return tag


def _raise_default_topic(*, tag: Tag, outcome: str) -> None:
    log_quiz_outcome(outcome=outcome, tag_id=tag.pk, reason="default_topic")
    raise Conflict(
        "This is the topic of quizzes that have no other topic. It can be renamed, "
        "but not deleted or changed to another kind.",
        code="default_topic",
    )


def tag_update(
    *,
    tag: Tag,
    name: Any = _UNSET,
    kind: Any = _UNSET,
    colour: Any = _UNSET,
    position: Any = _UNSET,
) -> Tag:
    """Update the supplied tag fields. A new name regenerates the slug.

    A tag that stops being a topic loses its colour, and published quizzes that had
    no other topic get the default one.
    """

    if kind is not _UNSET and kind != tag.kind:
        if tag.is_default:
            _raise_default_topic(tag=tag, outcome="tag_update_rejected")
        tag.kind = kind
        if kind != TagKind.TOPIC:
            tag.colour = ""
    if colour is not _UNSET:
        tag.colour = colour
    if position is not _UNSET:
        tag.position = position

    try:
        with transaction.atomic():
            tag = _save_tag(tag=tag, name=tag.name if name is _UNSET else name)
            if tag.kind != TagKind.TOPIC:
                quizzes_ensure_topic(quiz_ids=tags_published_quiz_ids(tags=[tag]))
    except ValidationError:
        log_quiz_outcome(
            outcome="tag_update_rejected", tag_id=tag.pk, reason="invalid_input"
        )
        raise

    log_quiz_outcome(outcome="tag_updated", tag_id=tag.pk)
    return tag


def tag_delete(*, tag: Tag) -> None:
    """Delete a tag. It is removed from every quiz and question."""

    if tag.is_default:
        _raise_default_topic(tag=tag, outcome="tag_delete_rejected")

    tag_id = tag.pk
    with transaction.atomic():
        quiz_ids = tags_published_quiz_ids(tags=[tag])
        tag.delete()
        quizzes_ensure_topic(quiz_ids=quiz_ids)
    log_quiz_outcome(outcome="tag_deleted", tag_id=tag_id)


# Questions


def question_create(
    *,
    actor: CustomUser,
    text: str,
    time_limit_seconds: int,
    tag_ids: Sequence[int] | None = None,
    difficulty: str | None = None,
    review_notes: str | None = None,
    image_upload_id: uuid.UUID | None = None,
    image_description: str | None = None,
    image_credit: str | None = None,
) -> Question:
    """Create an inactive question without choices.

    An image needs an ``image_description``.
    """

    tags = _resolve_tags(tag_ids=tag_ids) if tag_ids is not None else None
    question = Question(
        text=text,
        time_limit_seconds=time_limit_seconds,
        difficulty=difficulty,
        review_notes=review_notes,
        image_description=image_description,
        image_credit=image_credit,
        is_active=False,
        created_by=actor,
    )

    with transaction.atomic():
        if image_upload_id is not None:
            question.image = image_upload_use(  # type: ignore[assignment]
                user=actor, upload_id=image_upload_id, kind=ImageKind.QUIZ_QUESTION
            )
        _full_clean_question(question)
        question.save()
        if tags is not None:
            question.tags.set(tags)

    log_quiz_outcome(
        outcome="question_created",
        question_id=question.pk,
        actor_user_id=getattr(actor, "pk", None),
        has_image=bool(question.image),
    )
    return question


def question_update(
    *,
    question: Question,
    actor: CustomUser | None = None,
    text: Any = _UNSET,
    time_limit_seconds: Any = _UNSET,
    tag_ids: Any = _UNSET,
    difficulty: Any = _UNSET,
    review_notes: Any = _UNSET,
    image_upload_id: Any = _UNSET,
    image_description: Any = _UNSET,
    image_credit: Any = _UNSET,
) -> Question:
    """Update the supplied question fields.

    ``None`` clears ``difficulty`` and ``review_notes``. A new image needs the
    ``actor`` who uploaded it and its own ``image_description``.
    ``image_upload_id=None`` removes the image with its description and credit.
    """

    tags = (
        _resolve_tags(tag_ids=tag_ids or [])
        if tag_ids is not _UNSET and tag_ids is not None
        else None
    )
    if text is not _UNSET:
        question.text = text
    if time_limit_seconds is not _UNSET:
        question.time_limit_seconds = time_limit_seconds
    if difficulty is not _UNSET:
        question.difficulty = difficulty
    if review_notes is not _UNSET:
        question.review_notes = review_notes
    if image_upload_id is not _UNSET:
        # They were about the old image (FR-5, FR-6).
        question.image_description = None
        question.image_credit = None
    if image_description is not _UNSET:
        question.image_description = image_description
    if image_credit is not _UNSET:
        question.image_credit = image_credit

    with transaction.atomic():
        if image_upload_id is None:
            question.image = None  # type: ignore[assignment]
        elif image_upload_id is not _UNSET:
            if actor is None:
                raise TypeError("An image needs the actor who uploaded it.")
            question.image = image_upload_use(  # type: ignore[assignment]
                user=actor, upload_id=image_upload_id, kind=ImageKind.QUIZ_QUESTION
            )
        _full_clean_question(question)
        question.save()
        if tag_ids is not _UNSET:
            question.tags.set(tags or [])

    log_quiz_outcome(
        outcome="question_updated",
        question_id=question.pk,
        has_image=bool(question.image),
    )
    return question


def _full_clean_question(question: Question) -> None:
    """Validate a question, including the text lengths the model leaves unchecked."""

    try:
        question.full_clean()
    except DjangoValidationError as exc:
        errors = _coerce_django_validation_error(exc)
    else:
        errors = {}
    if len(question.text) > Question.TEXT_MAX_LENGTH:
        errors["text"] = [
            f"Ensure this value has at most {Question.TEXT_MAX_LENGTH} characters."
        ]
    if (
        question.review_notes is not None
        and len(question.review_notes) > Question.REVIEW_NOTES_MAX_LENGTH
    ):
        errors["review_notes"] = [
            "Ensure this value has at most "
            f"{Question.REVIEW_NOTES_MAX_LENGTH} characters."
        ]
    if errors:
        raise ValidationError(errors)


def _question_in_published_quiz(*, question: Question) -> bool:
    return QuizQuestion.objects.filter(
        question=question, quiz__is_published=True
    ).exists()


def question_delete(*, question: Question) -> None:
    """Delete a question that is not used by a published quiz or an attempt."""

    question_id = question.pk
    if _question_in_published_quiz(question=question):
        log_quiz_outcome(
            outcome="question_delete_rejected",
            question_id=question_id,
            reason="question_in_published_quiz",
        )
        raise Conflict(
            "The question is attached to a published quiz.",
            code="question_in_published_quiz",
        )

    try:
        with transaction.atomic():
            question.delete()
    except ProtectedError as exc:
        log_quiz_outcome(
            outcome="question_delete_rejected",
            question_id=question_id,
            reason="in_use",
        )
        raise Conflict(
            "The question has been used in an attempt. Deactivate it instead.",
            code="in_use",
        ) from exc

    log_quiz_outcome(outcome="question_deleted", question_id=question_id)


def _question_is_ready(*, question: Question) -> bool:
    """Return whether a question has 2+ choices and exactly one correct one."""

    choices = Choice.objects.filter(question=question)
    return (
        choices.count() >= MIN_CHOICES_FOR_ACTIVE_QUESTION
        and choices.filter(is_correct=True).count() == 1
    )


def question_activate(*, question: Question) -> Question:
    """Activate a question that has at least two choices and one correct choice."""

    if question.is_active:
        return question

    if not _question_is_ready(question=question):
        log_quiz_outcome(
            outcome="question_activate_rejected",
            question_id=question.pk,
            reason="question_not_ready",
        )
        raise ValidationError(QUESTION_NOT_READY_ERROR, code="question_not_ready")

    question.is_active = True
    question.save(update_fields=["is_active", "updated_at"])
    log_quiz_outcome(outcome="question_activated", question_id=question.pk)
    return question


def question_deactivate(*, question: Question) -> Question:
    """Deactivate a question that is not in a published quiz."""

    if not question.is_active:
        return question

    if _question_in_published_quiz(question=question):
        log_quiz_outcome(
            outcome="question_deactivate_rejected",
            question_id=question.pk,
            reason="question_in_published_quiz",
        )
        raise Conflict(
            "The question is attached to a published quiz.",
            code="question_in_published_quiz",
        )

    question.is_active = False
    question.save(update_fields=["is_active", "updated_at"])
    log_quiz_outcome(outcome="question_deactivated", question_id=question.pk)
    return question


# Choices


def _ensure_active_question_stays_ready(*, question_id: int) -> None:
    """Raise ``question_not_ready`` when an active question would be left invalid."""

    question = Question.objects.filter(pk=question_id).only("is_active").first()
    if question is None or not question.is_active:
        return

    choices = Choice.objects.filter(question_id=question_id)
    if (
        choices.count() < MIN_CHOICES_FOR_ACTIVE_QUESTION
        or choices.filter(is_correct=True).count() != 1
    ):
        raise ValidationError(QUESTION_NOT_READY_ERROR, code="question_not_ready")


def _clear_other_correct_choices(*, choice: Choice) -> None:
    Choice.objects.filter(question_id=choice.question_id, is_correct=True).exclude(
        pk=choice.pk
    ).update(is_correct=False)


def choice_create(
    *,
    actor: CustomUser | None = None,
    question: Question,
    text: str | None = None,
    image_upload_id: uuid.UUID | None = None,
    is_correct: bool = False,
    position: int = 0,
) -> Choice:
    """Create a choice with exactly one of text and image.

    An image needs the ``actor`` who uploaded it.
    """

    normalized_text = (text or "").strip() or None
    if (normalized_text is None) == (image_upload_id is None):
        raise ValidationError(
            {"text": ["A choice must have either text or an image, not both."]}
        )

    choice = Choice(
        question=question,
        text=normalized_text,
        is_correct=is_correct,
        position=position,
    )
    with transaction.atomic():
        if image_upload_id is not None:
            if actor is None:
                raise TypeError("An image needs the actor who uploaded it.")
            choice.image = image_upload_use(  # type: ignore[assignment]
                user=actor, upload_id=image_upload_id, kind=ImageKind.QUIZ_CHOICE
            )
        if is_correct:
            _clear_other_correct_choices(choice=choice)
        _full_clean(choice)
        choice.save()

    log_quiz_outcome(
        outcome="choice_created",
        choice_id=choice.pk,
        question_id=question.pk,
        has_image=image_upload_id is not None,
    )
    return choice


def choice_update(
    *,
    actor: CustomUser,
    choice: Choice,
    text: Any = _UNSET,
    image_upload_id: Any = _UNSET,
    is_correct: Any = _UNSET,
    position: Any = _UNSET,
) -> Choice:
    """Update the supplied choice fields.

    A non-blank ``text`` replaces and clears the image, and a new image replaces
    and clears the text. ``image_upload_id=None`` removes the image and ``text=None``
    (or blank) removes the text, so a choice is never left with both or neither.
    """

    if text is not _UNSET:
        choice.text = (text or "").strip() or None
        if choice.text is not None and image_upload_id is _UNSET:
            choice.image = None  # type: ignore[assignment]
    if position is not _UNSET:
        choice.position = position
    if is_correct is not _UNSET:
        choice.is_correct = is_correct

    with transaction.atomic():
        if image_upload_id is None:
            choice.image = None  # type: ignore[assignment]
        elif image_upload_id is not _UNSET:
            choice.image = image_upload_use(  # type: ignore[assignment]
                user=actor, upload_id=image_upload_id, kind=ImageKind.QUIZ_CHOICE
            )
            if text is _UNSET:
                choice.text = None
        if choice.is_correct:
            _clear_other_correct_choices(choice=choice)
        _full_clean(choice)
        choice.save()
        _ensure_active_question_stays_ready(question_id=choice.question_id)

    log_quiz_outcome(
        outcome="choice_updated",
        choice_id=choice.pk,
        question_id=choice.question_id,
    )
    return choice


def choice_delete(*, choice: Choice) -> None:
    """Delete a choice. Its image goes to the deletion list."""

    choice_id = choice.pk
    question_id = choice.question_id

    try:
        with transaction.atomic():
            choice.delete()
            _ensure_active_question_stays_ready(question_id=question_id)
    except ProtectedError as exc:
        log_quiz_outcome(
            outcome="choice_delete_rejected",
            choice_id=choice_id,
            question_id=question_id,
            reason="in_use",
        )
        raise Conflict(
            "The choice was selected in an attempt and cannot be deleted.",
            code="in_use",
        ) from exc
    except ValidationError:
        choice.pk = choice_id  # the rolled-back delete had cleared the instance pk
        log_quiz_outcome(
            outcome="choice_delete_rejected",
            choice_id=choice_id,
            question_id=question_id,
            reason="question_not_ready",
        )
        raise

    log_quiz_outcome(
        outcome="choice_deleted", choice_id=choice_id, question_id=question_id
    )


# Quizzes


def quiz_create(
    *,
    actor: CustomUser,
    title: str,
    difficulty: str,
    question_count: int,
    tag_ids: Sequence[int] | None = None,
    country_codes: Sequence[str] | None = None,
    region_codes: Sequence[str] | None = None,
) -> Quiz:
    """Create an unpublished quiz."""

    tags = _resolve_tags(tag_ids=tag_ids or [])
    countries = _resolve_countries(codes=country_codes or [])
    regions = _resolve_regions(codes=region_codes or [])
    quiz = Quiz(
        title=title,
        difficulty=difficulty,
        question_count=question_count,
        is_published=False,
        created_by=actor,
    )
    _full_clean(quiz)

    with transaction.atomic():
        quiz.save()
        quiz.tags.set(tags)
        quiz.countries.set(countries)
        quiz.regions.set(regions)

    log_quiz_outcome(
        outcome="quiz_created",
        quiz_id=quiz.pk,
        actor_user_id=getattr(actor, "pk", None),
    )
    return quiz


def _raise_structure_frozen(*, quiz: Quiz, operation: str) -> None:
    log_quiz_outcome(
        outcome="quiz_structure_frozen",
        quiz_id=quiz.pk,
        operation=operation,
    )
    raise Conflict(
        "The structure of a published quiz cannot be changed. Unpublish it first.",
        code="quiz_structure_frozen",
    )


def quiz_update(
    *,
    quiz: Quiz,
    title: Any = _UNSET,
    difficulty: Any = _UNSET,
    question_count: Any = _UNSET,
    tag_ids: Any = _UNSET,
    country_codes: Any = _UNSET,
    region_codes: Any = _UNSET,
) -> Quiz:
    """Update the supplied quiz fields. Only the structure is frozen once published."""

    if (
        quiz.is_published
        and question_count is not _UNSET
        and question_count != quiz.question_count
    ):
        _raise_structure_frozen(quiz=quiz, operation="update_question_count")

    tags = (
        _resolve_tags(tag_ids=tag_ids or [])
        if tag_ids is not _UNSET and tag_ids is not None
        else None
    )
    countries = (
        _resolve_countries(codes=country_codes or [])
        if country_codes is not _UNSET
        else None
    )
    regions = (
        _resolve_regions(codes=region_codes or [])
        if region_codes is not _UNSET
        else None
    )
    if title is not _UNSET:
        quiz.title = title
    if difficulty is not _UNSET:
        quiz.difficulty = difficulty
    if question_count is not _UNSET:
        quiz.question_count = question_count
    _full_clean(quiz)

    with transaction.atomic():
        quiz.save()
        if tag_ids is not _UNSET:
            quiz.tags.set(tags or [])
        if countries is not None:
            quiz.countries.set(countries)
        if regions is not None:
            quiz.regions.set(regions)
        quizzes_ensure_topic(quiz_ids=[quiz.pk])

    log_quiz_outcome(outcome="quiz_updated", quiz_id=quiz.pk)
    return quiz


def quiz_delete(*, quiz: Quiz) -> None:
    """Delete a quiz that has no attempts and no games."""

    quiz_id = quiz.pk
    try:
        with transaction.atomic():
            quiz.delete()
    except ProtectedError as exc:
        log_quiz_outcome(
            outcome="quiz_delete_rejected", quiz_id=quiz_id, reason="in_use"
        )
        raise Conflict(
            "The quiz has attempts or games. Unpublish it instead.", code="in_use"
        ) from exc

    log_quiz_outcome(outcome="quiz_deleted", quiz_id=quiz_id)


def quiz_publish(*, quiz: Quiz) -> Quiz:
    """Publish a quiz whose active pool is larger than its question count.

    A quiz without a topic gets the default one, so that never stops it.
    """

    if quiz.is_published:
        return quiz

    pool_size = len(quiz_eligible_question_ids(quiz=quiz))
    if pool_size <= quiz.question_count:
        log_quiz_outcome(
            outcome="quiz_publish_rejected",
            quiz_id=quiz.pk,
            reason="quiz_pool_too_small",
            pool_size=pool_size,
            question_count=quiz.question_count,
        )
        raise ValidationError(
            "A quiz needs more active questions than the number of questions "
            f"per attempt ({quiz.question_count}); it has {pool_size}.",
            code="quiz_pool_too_small",
        )

    quiz.is_published = True
    with transaction.atomic():
        quiz.save(update_fields=["is_published", "updated_at"])
        quizzes_ensure_topic(quiz_ids=[quiz.pk])
    log_quiz_outcome(outcome="quiz_published", quiz_id=quiz.pk, pool_size=pool_size)
    return quiz


def quiz_unpublish(*, quiz: Quiz) -> Quiz:
    """Unpublish a quiz. Attempts already in progress can still finish."""

    if not quiz.is_published:
        return quiz

    quiz.is_published = False
    quiz.save(update_fields=["is_published", "updated_at"])
    log_quiz_outcome(outcome="quiz_unpublished", quiz_id=quiz.pk)
    return quiz


def quiz_questions_attach(*, quiz: Quiz, question_ids: Sequence[int]) -> Quiz:
    """Attach questions to an unpublished quiz."""

    if quiz.is_published:
        _raise_structure_frozen(quiz=quiz, operation="attach_questions")

    unique_ids = list(dict.fromkeys(question_ids))
    existing_ids = set(
        Question.objects.filter(pk__in=unique_ids).values_list("pk", flat=True)
    )
    missing = [
        question_id for question_id in unique_ids if question_id not in existing_ids
    ]
    if missing:
        raise ValidationError(
            {"question_ids": [f"Unknown question ids: {', '.join(map(str, missing))}."]}
        )

    with transaction.atomic():
        already_attached = set(
            QuizQuestion.objects.filter(
                quiz=quiz, question_id__in=unique_ids
            ).values_list("question_id", flat=True)
        )
        new_ids = [
            question_id
            for question_id in unique_ids
            if question_id not in already_attached
        ]
        QuizQuestion.objects.bulk_create(
            [
                QuizQuestion(quiz=quiz, question_id=question_id)
                for question_id in new_ids
            ],
            ignore_conflicts=True,
        )

    log_quiz_outcome(
        outcome="quiz_questions_attached",
        quiz_id=quiz.pk,
        attached_count=len(new_ids),
    )
    return quiz


def quiz_question_detach(*, quiz: Quiz, question_id: int) -> None:
    """Detach a question from an unpublished quiz."""

    if quiz.is_published:
        _raise_structure_frozen(quiz=quiz, operation="detach_question")

    link = QuizQuestion.objects.filter(quiz=quiz, question_id=question_id).first()
    if link is None:
        raise QuizQuestion.DoesNotExist("The question is not attached to this quiz.")

    link.delete()
    log_quiz_outcome(
        outcome="quiz_question_detached", quiz_id=quiz.pk, question_id=question_id
    )


# Attempts


@dataclass(frozen=True)
class AttemptStartResult:
    """Outcome of starting an attempt."""

    attempt: QuizAttempt
    abandoned_attempt_id: int | None


@dataclass(frozen=True)
class AttemptServeResult:
    """Outcome of asking for the next question.

    ``attempt_question`` is ``None`` when the attempt has no unresolved
    question left (it is then completed).
    """

    attempt: QuizAttempt
    attempt_question: QuizAttemptQuestion | None
    seconds_remaining: int | None


@dataclass(frozen=True)
class AttemptAnswerResult:
    """Outcome of submitting an answer."""

    attempt: QuizAttempt
    attempt_question: QuizAttemptQuestion
    result: str
    resolved_count: int


def attempt_select_question_ids(
    *,
    eligible_ids: Sequence[int],
    question_count: int,
    previous_ids: Sequence[int] | None,
    previous_was_abandoned: bool,
    rng: random.Random | None = None,
) -> list[int]:
    """Pick and order the question IDs for a new attempt (design 7.6)."""

    rng = rng if rng is not None else random.Random()
    eligible = list(dict.fromkeys(eligible_ids))
    previous = list(previous_ids) if previous_ids else []

    if previous and previous_was_abandoned:
        eligible_set = set(eligible)
        kept = [question_id for question_id in previous if question_id in eligible_set]
        if len(kept) > question_count:
            chosen = rng.sample(kept, question_count)
        else:
            kept_set = set(kept)
            spare = [
                question_id for question_id in eligible if question_id not in kept_set
            ]
            chosen = kept + rng.sample(spare, question_count - len(kept))
    else:
        chosen = rng.sample(eligible, question_count)

    rng.shuffle(chosen)
    if previous and chosen == previous:
        chosen = chosen[1:] + chosen[:1]
    return chosen


def _attempt_load_for_update(*, user: CustomUser, attempt_id: int) -> QuizAttempt:
    """Lock and return the user's attempt or raise ``QuizAttempt.DoesNotExist``."""

    return QuizAttempt.objects.select_for_update().get(pk=attempt_id, user=user)


def _attempt_require_solo(*, attempt: QuizAttempt, action: str) -> None:
    """Raise ``attempt_in_game`` when the attempt belongs to a multiplayer game.

    The game decides when its questions open and close. Without this check, a
    player could use the solo endpoints to see later questions early.
    """

    if attempt.game_id is not None:
        log_quiz_outcome(
            outcome=f"attempt_{action}_rejected",
            attempt_id=attempt.pk,
            reason="attempt_in_game",
        )
        raise Conflict(
            "The attempt belongs to a multiplayer game.", code="attempt_in_game"
        )


def _attempt_require_in_progress(*, attempt: QuizAttempt, action: str) -> None:
    """Raise ``attempt_not_in_progress`` unless the attempt can still change."""

    if attempt.status != AttemptStatus.IN_PROGRESS:
        log_quiz_outcome(
            outcome=f"attempt_{action}_rejected",
            attempt_id=attempt.pk,
            reason="attempt_not_in_progress",
        )
        raise Conflict(
            "The attempt is no longer in progress.",
            code="attempt_not_in_progress",
        )


def _attempt_complete(*, attempt: QuizAttempt, now: datetime) -> None:
    """Mark the attempt completed and store its score."""

    attempt.correct_count = attempt.attempt_questions.filter(
        outcome=AttemptQuestionOutcome.CORRECT
    ).count()
    attempt.status = AttemptStatus.COMPLETED
    attempt.ended_at = now
    attempt.save(update_fields=["correct_count", "status", "ended_at"])
    log_quiz_outcome(
        outcome="attempt_completed",
        attempt_id=attempt.pk,
        quiz_id=attempt.quiz_id,
        correct_count=attempt.correct_count,
        total_questions=attempt.total_questions,
    )


def _answer_grace() -> timedelta:
    """Return the configured grace period for late answers."""

    return timedelta(seconds=getattr(settings, "QUIZZES_ANSWER_GRACE_SECONDS", 2))


def _attempt_start_once(
    *, user: CustomUser, quiz_id: int, rng: random.Random | None
) -> AttemptStartResult:
    with transaction.atomic():
        now = timezone.now()
        quiz = Quiz.objects.filter(pk=quiz_id).first()
        eligible_ids = quiz_eligible_question_ids(quiz=quiz) if quiz else []
        if (
            quiz is None
            or not quiz.is_published
            or len(eligible_ids) <= quiz.question_count
        ):
            log_quiz_outcome(
                outcome="attempt_start_rejected",
                quiz_id=quiz_id,
                reason="quiz_unavailable",
            )
            raise Conflict(
                "The quiz is not available right now.", code="quiz_unavailable"
            )

        abandoned_attempt_id: int | None = None
        in_progress = (
            QuizAttempt.objects.select_for_update()
            .filter(
                user=user,
                quiz=quiz,
                status=AttemptStatus.IN_PROGRESS,
                game__isnull=True,
            )
            .first()
        )
        if in_progress is not None:
            in_progress.status = AttemptStatus.ABANDONED
            in_progress.ended_at = now
            in_progress.save(update_fields=["status", "ended_at"])
            abandoned_attempt_id = in_progress.pk

        previous = attempt_get_latest_for_user(user=user, quiz=quiz)
        previous_ids = (
            list(
                previous.attempt_questions.order_by("position").values_list(
                    "question_id", flat=True
                )
            )
            if previous is not None
            else None
        )
        question_ids = attempt_select_question_ids(
            eligible_ids=eligible_ids,
            question_count=quiz.question_count,
            previous_ids=previous_ids,
            previous_was_abandoned=(
                previous is not None and previous.status == AttemptStatus.ABANDONED
            ),
            rng=rng,
        )

        attempt = QuizAttempt.objects.create(
            quiz=quiz,
            user=user,
            status=AttemptStatus.IN_PROGRESS,
            total_questions=quiz.question_count,
        )
        QuizAttemptQuestion.objects.bulk_create(
            QuizAttemptQuestion(
                attempt=attempt, question_id=question_id, position=position
            )
            for position, question_id in enumerate(question_ids, start=1)
        )

    log_quiz_outcome(
        outcome="attempt_started",
        attempt_id=attempt.pk,
        quiz_id=quiz.pk,
        abandoned_attempt_id=abandoned_attempt_id,
        total_questions=attempt.total_questions,
    )
    return AttemptStartResult(
        attempt=attempt, abandoned_attempt_id=abandoned_attempt_id
    )


def attempt_start(
    *, user: CustomUser, quiz: Quiz, rng: random.Random | None = None
) -> AttemptStartResult:
    """Start a solo attempt, abandoning any in-progress solo attempt on the quiz.

    Attempts in multiplayer games are left alone and do not affect the questions.
    """

    try:
        return _attempt_start_once(user=user, quiz_id=quiz.pk, rng=rng)
    except IntegrityError:
        # A concurrent start won the one-in-progress constraint; retry once.
        pass

    try:
        return _attempt_start_once(user=user, quiz_id=quiz.pk, rng=rng)
    except IntegrityError as exc:
        log_quiz_outcome(
            outcome="attempt_start_rejected",
            quiz_id=quiz.pk,
            reason="concurrent_start",
        )
        raise Conflict(
            "Another attempt was started at the same time. Try again."
        ) from exc


def attempt_serve_next_question(
    *, user: CustomUser, attempt_id: int
) -> AttemptServeResult:
    """Serve the next unresolved question and start its timer once."""

    with transaction.atomic():
        now = timezone.now()
        attempt = _attempt_load_for_update(user=user, attempt_id=attempt_id)
        _attempt_require_solo(attempt=attempt, action="serve")
        _attempt_require_in_progress(attempt=attempt, action="serve")

        grace = _answer_grace()
        attempt_questions = list(
            attempt.attempt_questions.select_related("question").order_by("position")
        )
        for item in attempt_questions:
            if (
                item.outcome == AttemptQuestionOutcome.PENDING
                and item.deadline_at is not None
                and item.deadline_at + grace < now
            ):
                item.outcome = AttemptQuestionOutcome.TIMED_OUT
                item.save(update_fields=["outcome"])
                log_quiz_outcome(
                    outcome="attempt_question_timed_out",
                    attempt_id=attempt.pk,
                    question_id=item.question_id,
                    position=item.position,
                )

        current = next(
            (
                item
                for item in attempt_questions
                if item.outcome == AttemptQuestionOutcome.PENDING
            ),
            None,
        )
        if current is None:
            _attempt_complete(attempt=attempt, now=now)
            return AttemptServeResult(
                attempt=attempt, attempt_question=None, seconds_remaining=None
            )

        if current.served_at is None:
            current.time_limit_seconds = current.question.time_limit_seconds
            current.served_at = now
            current.deadline_at = now + timedelta(seconds=current.time_limit_seconds)
            current.save(
                update_fields=["time_limit_seconds", "served_at", "deadline_at"]
            )
            log_quiz_outcome(
                outcome="attempt_question_served",
                attempt_id=attempt.pk,
                question_id=current.question_id,
                position=current.position,
            )

        assert current.deadline_at is not None
        seconds_remaining = max(
            0, math.ceil((current.deadline_at - now).total_seconds())
        )
        return AttemptServeResult(
            attempt=attempt,
            attempt_question=current,
            seconds_remaining=seconds_remaining,
        )


def attempt_answer(
    *, user: CustomUser, attempt_id: int, question_id: int, choice_id: int
) -> AttemptAnswerResult:
    """Record an answer for the question currently being served."""

    with transaction.atomic():
        now = timezone.now()
        attempt = _attempt_load_for_update(user=user, attempt_id=attempt_id)
        _attempt_require_solo(attempt=attempt, action="answer")
        _attempt_require_in_progress(attempt=attempt, action="answer")

        attempt_questions = list(
            attempt.attempt_questions.select_related("question").order_by("position")
        )
        current = next(
            (
                item
                for item in attempt_questions
                if item.outcome == AttemptQuestionOutcome.PENDING
            ),
            None,
        )
        if current is None or current.served_at is None:
            log_quiz_outcome(
                outcome="attempt_answer_rejected",
                attempt_id=attempt.pk,
                reason="no_question_served",
            )
            raise Conflict(
                "No question is currently being served.", code="no_question_served"
            )
        if current.question_id != question_id:
            log_quiz_outcome(
                outcome="attempt_answer_rejected",
                attempt_id=attempt.pk,
                reason="not_current_question",
            )
            raise Conflict(
                "That is not the question currently being served.",
                code="not_current_question",
            )

        choice = Choice.objects.filter(pk=choice_id, question_id=question_id).first()
        if choice is None:
            raise ValidationError(
                {"choice_id": ["The choice does not belong to this question."]}
            )

        assert current.deadline_at is not None
        if now > current.deadline_at + _answer_grace():
            current.outcome = AttemptQuestionOutcome.TIMED_OUT
            current.save(update_fields=["outcome"])
            result = "timed_out"
        else:
            current.selected_choice = choice
            current.answered_at = now
            current.outcome = (
                AttemptQuestionOutcome.CORRECT
                if choice.is_correct
                else AttemptQuestionOutcome.INCORRECT
            )
            current.save(update_fields=["selected_choice", "answered_at", "outcome"])
            result = "recorded"

        resolved_count = sum(
            1
            for item in attempt_questions
            if item.outcome != AttemptQuestionOutcome.PENDING
        )
        if resolved_count >= len(attempt_questions):
            _attempt_complete(attempt=attempt, now=now)

        log_quiz_outcome(
            outcome="attempt_answer_processed",
            attempt_id=attempt.pk,
            question_id=question_id,
            position=current.position,
            result=result,
        )
        return AttemptAnswerResult(
            attempt=attempt,
            attempt_question=current,
            result=result,
            resolved_count=resolved_count,
        )


def attempt_abandon(*, user: CustomUser, attempt_id: int) -> QuizAttempt:
    """Abandon an in-progress attempt."""

    with transaction.atomic():
        now = timezone.now()
        attempt = _attempt_load_for_update(user=user, attempt_id=attempt_id)
        _attempt_require_solo(attempt=attempt, action="abandon")
        _attempt_require_in_progress(attempt=attempt, action="abandon")

        attempt.status = AttemptStatus.ABANDONED
        attempt.ended_at = now
        attempt.save(update_fields=["status", "ended_at"])

    log_quiz_outcome(
        outcome="attempt_abandoned", attempt_id=attempt.pk, quiz_id=attempt.quiz_id
    )
    return attempt
