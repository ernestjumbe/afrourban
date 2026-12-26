"""Selectors for quiz read operations."""

from __future__ import annotations

from typing import Any, Sequence, TypeVar

from django.db.models import (
    Count,
    Exists,
    F,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
)
from django.utils import timezone

from apps.common.search import search_words
from apps.quizzes.models import (
    AttemptStatus,
    Choice,
    Question,
    Quiz,
    QuizAttempt,
    QuizAttemptQuestion,
    Tag,
)

VALID_QUIZ_ORDERINGS = {
    "title",
    "-title",
    "created_at",
    "-created_at",
}


def _clean_search(search: str | None) -> str:
    """Trim a search term; blank values mean no search."""

    return search.strip() if search else ""


_M = TypeVar("_M", Question, Quiz)


def _filter_by_all_tags(
    queryset: QuerySet[_M], tag_slugs: Sequence[str] | None
) -> QuerySet[_M]:
    """Keep rows that have every given tag, without duplicate rows."""

    slugs = [slug for slug in dict.fromkeys(tag_slugs or ()) if slug]
    if not slugs:
        return queryset

    for slug in slugs:
        queryset = queryset.filter(tags__slug=slug)

    return queryset.distinct()


def _quiz_base_queryset() -> QuerySet[Quiz]:
    """Quizzes with tags, question links and ``active_question_count`` loaded."""

    return Quiz.objects.prefetch_related("tags", "quiz_questions").annotate(
        active_question_count=Count(
            "quiz_questions",
            filter=Q(quiz_questions__question__is_active=True),
            distinct=True,
        )
    )


def tag_list(*, search: str | None = None) -> QuerySet[Tag]:
    """Return tags ordered by name, optionally filtered by a name search."""

    queryset = Tag.objects.all()

    search = _clean_search(search)
    if search:
        queryset = queryset.filter(name__icontains=search)

    return queryset.order_by("name", "id")


def tag_get_by_id(*, tag_id: int) -> Tag:
    """Return one tag or raise ``Tag.DoesNotExist``."""

    return Tag.objects.get(pk=tag_id)


def question_list(
    *,
    tag_slugs: Sequence[str] | None = None,
    is_active: bool | None = None,
    quiz_id: int | None = None,
    search: str | None = None,
) -> QuerySet[Question]:
    """Return questions that have all of the given tags and match the filters.

    Results prefetch ``tags``, ``choices`` and ``quiz_questions`` (for
    ``quiz_ids``).
    """

    queryset = Question.objects.prefetch_related("tags", "choices", "quiz_questions")

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if quiz_id is not None:
        queryset = queryset.filter(quiz_questions__quiz_id=quiz_id)

    queryset = _filter_by_all_tags(queryset, tag_slugs)

    search = _clean_search(search)
    if search:
        queryset = queryset.filter(text__icontains=search)

    return queryset.order_by("-created_at", "-pk")


def question_get_by_id(*, question_id: int) -> Question:
    """Return one question with tags, choices and quizzes loaded."""

    return Question.objects.prefetch_related(
        "tags", "choices", "quiz_questions", "quizzes"
    ).get(pk=question_id)


def choice_get_by_id(*, question_id: int, choice_id: int) -> Choice:
    """Return one choice of a question or raise ``Choice.DoesNotExist``."""

    return Choice.objects.get(pk=choice_id, question_id=question_id)


def quiz_list(
    *,
    published_only: bool,
    tag_slugs: Sequence[str] | None = None,
    difficulty: str | None = None,
    is_published: bool | None = None,
    search: str | None = None,
    ordering: str = "-created_at",
) -> QuerySet[Quiz]:
    """Return quizzes that have all of the given tags and match the filters.

    Results prefetch ``tags`` and ``quiz_questions`` (for ``question_ids``) and
    are annotated with ``active_question_count``.
    """

    queryset = _quiz_base_queryset()

    if published_only:
        queryset = queryset.filter(is_published=True)
    elif is_published is not None:
        queryset = queryset.filter(is_published=is_published)

    if difficulty:
        queryset = queryset.filter(difficulty=difficulty)

    queryset = _filter_by_all_tags(queryset, tag_slugs)

    search = _clean_search(search)
    if search:
        for word in search_words(search):
            # A subquery, because a join would repeat quizzes and change the counts.
            has_tag = Tag.objects.filter(quizzes=OuterRef("pk"), name__icontains=word)
            queryset = queryset.filter(Q(title__icontains=word) | Exists(has_tag))

    if ordering not in VALID_QUIZ_ORDERINGS:
        ordering = "-created_at"

    tiebreak = "-pk" if ordering.startswith("-") else "pk"
    return queryset.order_by(ordering, tiebreak)


def quiz_list_with_progress(*, queryset: QuerySet[Quiz], user: Any) -> QuerySet[Quiz]:
    """Annotate quizzes with how the user has done on them.

    Adds ``best_correct_count`` and ``best_total_questions`` from the completed
    attempt with the highest share of right answers (``None`` when there is none).
    Completed attempts in multiplayer games count too. ``has_attempt_in_progress``
    only looks at solo attempts, because a game cannot be carried on alone.
    """

    attempts = QuizAttempt.objects.filter(user=user, quiz=OuterRef("pk"))
    best = attempts.filter(
        status=AttemptStatus.COMPLETED, correct_count__isnull=False
    ).order_by((F("correct_count") * 100 / F("total_questions")).desc(), "-pk")

    return queryset.annotate(
        best_correct_count=Subquery(best.values("correct_count")[:1]),
        best_total_questions=Subquery(best.values("total_questions")[:1]),
        has_attempt_in_progress=Exists(
            attempts.filter(status=AttemptStatus.IN_PROGRESS, game__isnull=True)
        ),
    )


def quiz_get_by_id(*, quiz_id: int, published_only: bool = False) -> Quiz:
    """Return one quiz or raise ``Quiz.DoesNotExist``."""

    queryset = _quiz_base_queryset()
    if published_only:
        queryset = queryset.filter(is_published=True)

    return queryset.get(pk=quiz_id)


def quiz_eligible_question_ids(*, quiz: Quiz) -> list[int]:
    """Return the IDs of active questions attached to the quiz."""

    return list(
        Question.objects.filter(quiz_questions__quiz=quiz, is_active=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )


def question_of_the_day_get() -> tuple[Question, Quiz] | None:
    """Return today's public question and a published quiz that has it.

    Everyone gets the same question for a whole UTC day. Its answer is public, so
    one a day limits how much of the question bank visitors can see. ``None`` when
    no published quiz has an active question.
    """

    questions = Question.objects.filter(
        is_active=True, quiz_questions__quiz__is_published=True
    ).distinct()
    ids = list(questions.order_by("pk").values_list("pk", flat=True))
    if not ids:
        return None

    today = timezone.now().date().toordinal()
    question = Question.objects.prefetch_related("choices").get(
        pk=ids[today % len(ids)]
    )
    quiz = (
        _quiz_base_queryset()
        .filter(is_published=True, quiz_questions__question=question)
        .order_by("pk")
        .first()
    )
    return (question, quiz) if quiz is not None else None


def _attempt_base_queryset(*, user: Any) -> QuerySet[QuizAttempt]:
    """The user's attempts with ``quiz``, ``game`` and ``resolved_count`` loaded."""

    return (
        QuizAttempt.objects.filter(user=user)
        .select_related("quiz", "game")
        .annotate(
            resolved_count=Count(
                "attempt_questions",
                filter=~Q(attempt_questions__outcome="pending"),
                distinct=True,
            )
        )
    )


def attempt_list_for_user(
    *,
    user: Any,
    quiz_id: int | None = None,
    status: str | None = None,
) -> QuerySet[QuizAttempt]:
    """Return the user's attempts, newest first, with ``resolved_count``.

    Attempts in multiplayer games are only listed once they are completed, so a
    running or abandoned game never looks like an unfinished solo quiz. Results
    select ``quiz`` and ``game`` and are annotated with ``resolved_count``.
    """

    queryset = _attempt_base_queryset(user=user).filter(
        Q(game__isnull=True) | Q(status=AttemptStatus.COMPLETED)
    )

    if quiz_id is not None:
        queryset = queryset.filter(quiz_id=quiz_id)

    if status:
        queryset = queryset.filter(status=status)

    return queryset.order_by("-started_at", "-id")


def attempt_get_for_user(*, user: Any, attempt_id: int) -> QuizAttempt:
    """Return one of the user's attempts or raise ``QuizAttempt.DoesNotExist``.

    Attempts in multiplayer games are returned in every state. The attempt selects
    ``quiz`` and ``game``, is annotated with ``resolved_count`` and prefetches
    ``attempt_questions`` (ordered by position) with their ``question`` (and its
    ``choices``) and ``selected_choice``.
    """

    attempt_questions = QuizAttemptQuestion.objects.select_related(
        "question", "selected_choice"
    ).prefetch_related("question__choices")

    return (
        _attempt_base_queryset(user=user)
        .prefetch_related(
            Prefetch(
                "attempt_questions",
                queryset=attempt_questions.order_by("position", "id"),
            )
        )
        .get(pk=attempt_id)
    )


def attempt_get_latest_for_user(*, user: Any, quiz: Quiz) -> QuizAttempt | None:
    """Return the user's newest solo attempt on the quiz, or ``None``.

    Attempts in multiplayer games are ignored, so they do not affect which
    questions the next solo attempt gets.
    """

    return (
        QuizAttempt.objects.filter(user=user, quiz=quiz, game__isnull=True)
        .order_by("-started_at", "-id")
        .first()
    )
