"""Totals of what visitors do with the sample questions.

These are counts, never records of a person. Do not add an account, an address, a
cookie or a time to them, and do not log them one by one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from math import sqrt

from django.db import models
from django.db.models import Count, F, QuerySet, Sum
from django.utils import timezone

from apps.quizzes.models import SampleQuestionResult
from apps.quizzes.selectors import question_of_the_day_choices

# An account made the day after still belongs to the question.
SIGN_UP_DAYS = 1


class SampleQuestionEvent(models.TextChoices):
    """What the site reports. Answers are counted where they are checked."""

    SHOWN = "shown", "Shown"
    SIGNED_UP = "signed_up", "Signed up"


def _count(*, question_id: int, is_chosen: bool, **amounts: int) -> None:
    """Add to today's totals of one question, safely when many visitors do so."""

    result, _created = SampleQuestionResult.objects.get_or_create(
        day=timezone.now().date(),
        question_id=question_id,
        defaults={"is_chosen": is_chosen},
    )
    SampleQuestionResult.objects.filter(pk=result.pk).update(
        **{name: F(name) + amount for name, amount in amounts.items()}
    )


def sample_question_count_answer(*, question_id: int, is_correct: bool) -> None:
    """Count one answer to a question of today."""

    is_chosen = question_of_the_day_choices().get(question_id)
    if is_chosen is not None:
        _count(
            question_id=question_id,
            is_chosen=is_chosen,
            answered=1,
            correct=int(is_correct),
        )


def sample_question_count_event(*, question_id: int, event: str) -> bool:
    """Count one event. ``False`` when the question was not shown just now."""

    if event == SampleQuestionEvent.SHOWN:
        is_chosen = question_of_the_day_choices().get(question_id)
        if is_chosen is None:
            return False
        _count(question_id=question_id, is_chosen=is_chosen, shown=1)
        return True

    latest = (
        SampleQuestionResult.objects.filter(
            question_id=question_id,
            day__gte=timezone.now().date() - timedelta(days=SIGN_UP_DAYS),
        )
        .order_by("-day")
        .values_list("pk", flat=True)
        .first()
    )
    if latest is None:
        return False
    SampleQuestionResult.objects.filter(pk=latest).update(signed_up=F("signed_up") + 1)
    return True


@dataclass(frozen=True)
class SampleQuestionTotals:
    """Totals of a group of results, with the share of visits that led to an account."""

    label: str
    shown: int
    answered: int
    signed_up: int

    @property
    def answer_rate(self) -> float | None:
        """Answers for every 100 times shown."""

        return 100 * self.answered / self.shown if self.shown else None

    @property
    def sign_up_rate(self) -> float | None:
        """Accounts for every 100 times shown."""

        return 100 * self.signed_up / self.shown if self.shown else None

    @property
    def sign_up_range(self) -> tuple[float, float] | None:
        """Where the real rate lies with 95% confidence (Wilson score interval)."""

        if not self.shown:
            return None
        z, n = 1.96, self.shown
        p = min(1.0, self.signed_up / n)
        middle = p + z * z / (2 * n)
        spread = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
        scale = 1 + z * z / n
        return (
            max(0.0, 100 * (middle - spread) / scale),
            min(100.0, 100 * (middle + spread) / scale),
        )


@dataclass(frozen=True)
class SampleQuestionComparison:
    """Chosen against automatic questions, on days when visitors got either."""

    days: int
    chosen: SampleQuestionTotals
    automatic: SampleQuestionTotals

    @property
    def groups(self) -> tuple[SampleQuestionTotals, SampleQuestionTotals]:
        """Both groups, for a table."""

        return (self.chosen, self.automatic)

    @property
    def verdict(self) -> str:
        """Say who did better only when the ranges are apart."""

        mine, other = self.chosen.sign_up_range, self.automatic.sign_up_range
        if mine and other and mine[0] > other[1]:
            return "Chosen questions lead to more accounts."
        if mine and other and other[0] > mine[1]:
            return "Automatic questions lead to more accounts."
        return "Too early to say: the ranges overlap."


def sample_question_compare(
    results: QuerySet[SampleQuestionResult],
) -> SampleQuestionComparison | None:
    """Compare both kinds, or ``None`` when no day had both.

    Only days with both count. Otherwise a busy weekend with a chosen question
    would be set against a quiet week without one.
    """

    both: list[date] = list(
        results.order_by()
        .values("day")
        .annotate(kinds=Count("is_chosen", distinct=True))
        .filter(kinds=2)
        .values_list("day", flat=True)
    )
    if not both:
        return None

    def totals(label: str, is_chosen: bool) -> SampleQuestionTotals:
        sums = results.filter(day__in=both, is_chosen=is_chosen).aggregate(
            shown=Sum("shown"), answered=Sum("answered"), signed_up=Sum("signed_up")
        )
        return SampleQuestionTotals(
            label=label, **{name: value or 0 for name, value in sums.items()}
        )

    return SampleQuestionComparison(
        days=len(both),
        chosen=totals("Chosen by staff", True),
        automatic=totals("Automatic", False),
    )
