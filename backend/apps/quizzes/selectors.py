"""Selectors for quiz read operations."""

from __future__ import annotations

import secrets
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
from apps.places.models import Country, PlaceName, Region
from apps.places.names import normalize_place_name
from apps.places.selectors import region_codes_within
from apps.quizzes.models import (
    AttemptStatus,
    Choice,
    Question,
    Quiz,
    QuizAttempt,
    QuizAttemptQuestion,
    QuizBookmark,
    QuizLength,
    SampleQuestion,
    Tag,
    TagKind,
)

VALID_QUIZ_ORDERINGS = {
    "title",
    "-title",
    "created_at",
    "-created_at",
}


# Questions in one round. The only place with these limits.
_LENGTHS: dict[str, Q] = {
    str(QuizLength.SHORT): Q(question_count__lte=5),
    str(QuizLength.MEDIUM): Q(question_count__gte=6, question_count__lte=10),
    str(QuizLength.LONG): Q(question_count__gte=11),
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
    """Quizzes with tags, places, question links and ``active_question_count``."""

    return Quiz.objects.prefetch_related(
        "tags", "countries", "regions", "quiz_questions"
    ).annotate(
        active_question_count=Count(
            "quiz_questions",
            filter=Q(quiz_questions__question__is_active=True),
            distinct=True,
        )
    )


def tag_list(*, search: str | None = None, kind: str | None = None) -> QuerySet[Tag]:
    """Return tags ordered by name, optionally of one kind or with a name search."""

    queryset = Tag.objects.all()
    if kind:
        queryset = queryset.filter(kind=kind)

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
    difficulty: str | None = None,
    search: str | None = None,
) -> QuerySet[Question]:
    """Return questions that have all of the given tags and match the filters.

    Filtering by ``difficulty`` leaves out questions that are not classified.
    Results prefetch ``tags``, ``choices`` and ``quiz_questions`` (for
    ``quiz_ids``).
    """

    queryset = Question.objects.prefetch_related("tags", "choices", "quiz_questions")

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if quiz_id is not None:
        queryset = queryset.filter(quiz_questions__quiz_id=quiz_id)

    if difficulty:
        queryset = queryset.filter(difficulty=difficulty)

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


def _in_region(code: str) -> Q | None:
    """Match quizzes about the region, a region inside it, or a country in those."""

    codes = region_codes_within(code=code)
    if not codes:
        return None
    return Q(Exists(Region.objects.filter(quizzes=OuterRef("pk"), code__in=codes))) | Q(
        Exists(Country.objects.filter(quizzes=OuterRef("pk"), region__in=codes))
    )


def _has_word(word: str) -> Q:
    """Match a word in the title, a tag, or a name of a country or region.

    Subqueries, because a join would repeat quizzes and change the counts.
    """

    quiz = OuterRef("pk")
    condition = (
        Q(title__icontains=word)
        | Q(Exists(Tag.objects.filter(quizzes=quiz, name__icontains=word)))
        | Q(Exists(Country.objects.filter(quizzes=quiz, name__icontains=word)))
        | Q(Exists(Region.objects.filter(quizzes=quiz, name__icontains=word)))
    )

    # Other names, such as "Holland" and "UK". The list also has codes such as "IN",
    # "TO" and "US", so two letters count only in capitals and only as a whole name.
    key = normalize_place_name(word)
    names = PlaceName.objects.filter(country__quizzes=quiz)
    if len(key) >= 3:
        condition |= Q(
            Exists(names.filter(Q(key__startswith=key) | Q(key__contains=f" {key}")))
        )
    elif len(key) == 2 and word.isupper():
        condition |= Q(Exists(names.filter(key=key)))
    return condition


def quiz_list(
    *,
    published_only: bool,
    tag_slugs: Sequence[str] | None = None,
    difficulty: str | None = None,
    is_published: bool | None = None,
    search: str | None = None,
    country: str | None = None,
    region: str | None = None,
    length: str | None = None,
    ordering: str = "-created_at",
) -> QuerySet[Quiz]:
    """Return quizzes that have all of the given tags and match the filters.

    ``country`` finds quizzes about that country, not those about its region.
    ``region`` also finds quizzes about anything inside it. An unknown code finds
    nothing. Results prefetch ``tags``, ``countries``, ``regions`` and
    ``quiz_questions`` (for ``question_ids``) and are annotated with
    ``active_question_count``.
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
            queryset = queryset.filter(_has_word(word))

    if country:
        queryset = queryset.filter(
            Exists(Country.objects.filter(quizzes=OuterRef("pk"), code=country))
        )

    if region:
        in_region = _in_region(region)
        queryset = (
            queryset.filter(in_region) if in_region is not None else queryset.none()
        )

    if length:
        queryset = queryset.filter(_LENGTHS[length])

    if ordering not in VALID_QUIZ_ORDERINGS:
        ordering = "-created_at"

    tiebreak = "-pk" if ordering.startswith("-") else "pk"
    return queryset.order_by(ordering, tiebreak)


def quizzes_not_played(*, queryset: QuerySet[Quiz], user: Any) -> QuerySet[Quiz]:
    """Leave out quizzes that the user has finished, alone or in a game."""

    finished = QuizAttempt.objects.filter(
        user=user, quiz=OuterRef("pk"), status=AttemptStatus.COMPLETED
    )
    return queryset.filter(~Exists(finished))


def quiz_is_bookmarked(*, user: Any, quiz_id: int) -> bool:
    """Whether the user has bookmarked the quiz. ``False`` for an unknown quiz."""

    # Asking for the quiz by its key also copes with a number too large to store.
    return QuizBookmark.objects.filter(
        user=user, quiz__in=Quiz.objects.filter(pk=quiz_id)
    ).exists()


def bookmarked_quiz_list(*, user: Any) -> QuerySet[Quiz]:
    """Return the published quizzes the user has bookmarked, newest bookmark first.

    Loaded as in ``quiz_list``. An unpublished quiz is left out, but its bookmark
    stays, so it returns when the quiz is published again.
    """

    # A subquery, because a join would change ``active_question_count``.
    bookmark = QuizBookmark.objects.filter(user=user, quiz=OuterRef("pk"))
    return (
        quiz_list(published_only=True)
        .annotate(bookmarked_at=Subquery(bookmark.values("created_at")[:1]))
        .filter(bookmarked_at__isnull=False)
        .order_by("-bookmarked_at", "-pk")
    )


def quiz_filter_options() -> dict[str, list[Any]]:
    """Return the choices that at least one published quiz has.

    ``regions`` holds the regions of the quizzes and of their countries, and every
    larger region around those.
    """

    used = {"quizzes__is_published": True}
    tags = list(Tag.objects.filter(**used).distinct().order_by("name", "pk"))
    countries = list(Country.objects.filter(**used).distinct().order_by("name"))

    regions = Region.objects.in_bulk()
    waiting = {
        *Region.objects.filter(**used).values_list("pk", flat=True),
        *(country.region_id for country in countries),
    }
    found: set[str] = set()
    while waiting:
        code = waiting.pop()
        if code is not None and code not in found:
            found.add(code)
            waiting.add(regions[code].parent_id)

    def of_kind(kind: str) -> list[Tag]:
        return [tag for tag in tags if tag.kind == kind]

    return {
        "topics": of_kind(str(TagKind.TOPIC)),
        "periods": sorted(of_kind(str(TagKind.PERIOD)), key=lambda tag: tag.position),
        "tags": of_kind(str(TagKind.OTHER)),
        "regions": sorted(
            (regions[code] for code in found), key=lambda region: region.name
        ),
        "countries": countries,
    }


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


def _daily_questions() -> QuerySet[Question]:
    """Questions that visitors without an account may see."""

    return Question.objects.filter(
        is_active=True, quiz_questions__quiz__is_published=True
    ).distinct()


def question_of_the_day_choices() -> dict[int, bool]:
    """Return today's public questions: ID to whether staff chose it.

    Staff can choose questions (``SampleQuestion``). Without one, everyone gets the
    same automatic question for a whole UTC day. A chosen question that is no longer
    active, or in no published quiz, is left out. Every answer here is public, so
    this is also the limit on what visitors can learn about the question bank.
    """

    today = timezone.now().date()
    chosen = list(
        SampleQuestion.objects.filter(
            starts_on__lte=today, ends_on__gte=today, question__in=_daily_questions()
        ).order_by("pk")
    )
    choices = {sample.question_id: True for sample in chosen}
    if chosen and not any(sample.compare for sample in chosen):
        return choices

    ids = list(_daily_questions().order_by("pk").values_list("pk", flat=True))
    if ids:
        choices.setdefault(ids[today.toordinal() % len(ids)], False)
    return choices


def question_of_the_day_get(
    *, question_id: int | None = None
) -> tuple[Question, Quiz] | None:
    """Return a public question of today and a published quiz that has it.

    With more than one question today, each visit gets one by chance. Nothing is
    remembered about the visitor, so loading the page again can give another.
    ``None`` when there is no question, or ``question_id`` is not one of today's.
    """

    choices = question_of_the_day_choices()
    if question_id is None and choices:
        question_id = secrets.choice(list(choices))
    if question_id not in choices:
        return None

    question = Question.objects.prefetch_related("choices").get(pk=question_id)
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
