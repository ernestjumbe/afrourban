"""Tests for the attempt selectors."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.quizzes import selectors
from apps.quizzes.models import AttemptQuestionOutcome, AttemptStatus, QuizAttempt
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    QuizAttemptQuestionFactory,
    QuizFactory,
    make_ready_question,
)
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _set_started_at(attempt: QuizAttempt, *, days_ago: int) -> None:
    QuizAttempt.objects.filter(pk=attempt.pk).update(
        started_at=timezone.now() - timedelta(days=days_ago)
    )


class TestAttemptListForUser:
    def test_returns_only_the_callers_attempts(self) -> None:
        user = UserFactory()
        mine = QuizAttemptFactory(user=user)
        QuizAttemptFactory(user=UserFactory())

        result = selectors.attempt_list_for_user(user=user)

        assert list(result) == [mine]

    def test_filters_by_quiz_id_and_status(self) -> None:
        user = UserFactory()
        quiz = QuizFactory()
        completed = QuizAttemptFactory(
            user=user, quiz=quiz, status=AttemptStatus.COMPLETED
        )
        in_progress = QuizAttemptFactory(user=user, quiz=quiz)
        other_quiz = QuizAttemptFactory(user=user)

        assert set(selectors.attempt_list_for_user(user=user, quiz_id=quiz.pk)) == {
            completed,
            in_progress,
        }
        assert list(selectors.attempt_list_for_user(user=user, status="completed")) == [
            completed
        ]
        assert (
            list(
                selectors.attempt_list_for_user(
                    user=user,
                    quiz_id=other_quiz.quiz_id,
                    status="completed",
                )
            )
            == []
        )

    def test_orders_newest_first(self) -> None:
        user = UserFactory()
        old = QuizAttemptFactory(user=user, status=AttemptStatus.ABANDONED)
        newest = QuizAttemptFactory(user=user)
        middle = QuizAttemptFactory(user=user, status=AttemptStatus.COMPLETED)
        _set_started_at(old, days_ago=3)
        _set_started_at(middle, days_ago=1)

        result = selectors.attempt_list_for_user(user=user)

        assert list(result) == [newest, middle, old]

    def test_resolved_count_excludes_pending_questions(self) -> None:
        user = UserFactory()
        attempt = QuizAttemptFactory(user=user, total_questions=4)
        for position, outcome in enumerate(
            [
                AttemptQuestionOutcome.CORRECT,
                AttemptQuestionOutcome.INCORRECT,
                AttemptQuestionOutcome.TIMED_OUT,
                AttemptQuestionOutcome.PENDING,
            ],
            start=1,
        ):
            QuizAttemptQuestionFactory(
                attempt=attempt,
                question=make_ready_question(),
                position=position,
                outcome=outcome,
            )
        empty = QuizAttemptFactory(user=user)

        counts = {
            row.pk: row.resolved_count
            for row in selectors.attempt_list_for_user(user=user)
        }

        assert counts == {attempt.pk: 3, empty.pk: 0}

    def test_selects_quiz_without_extra_queries(
        self, django_assert_max_num_queries
    ) -> None:
        user = UserFactory()
        QuizAttemptFactory.create_batch(3, user=user)

        with django_assert_max_num_queries(1):
            titles = [
                attempt.quiz.title
                for attempt in selectors.attempt_list_for_user(user=user)
            ]

        assert len(titles) == 3


class TestAttemptGetForUser:
    def test_returns_the_callers_attempt(self) -> None:
        attempt = QuizAttemptFactory()

        result = selectors.attempt_get_for_user(
            user=attempt.user, attempt_id=attempt.pk
        )

        assert result == attempt

    def test_other_users_attempt_raises_does_not_exist(self) -> None:
        attempt = QuizAttemptFactory()

        with pytest.raises(QuizAttempt.DoesNotExist):
            selectors.attempt_get_for_user(user=UserFactory(), attempt_id=attempt.pk)

    def test_missing_attempt_raises_does_not_exist(self) -> None:
        with pytest.raises(QuizAttempt.DoesNotExist):
            selectors.attempt_get_for_user(user=UserFactory(), attempt_id=999_999)

    def test_annotates_resolved_count(self) -> None:
        attempt = QuizAttemptFactory(total_questions=3)
        for position, outcome in enumerate(
            [
                AttemptQuestionOutcome.CORRECT,
                AttemptQuestionOutcome.TIMED_OUT,
                AttemptQuestionOutcome.PENDING,
            ],
            start=1,
        ):
            QuizAttemptQuestionFactory(
                attempt=attempt,
                question=make_ready_question(),
                position=position,
                outcome=outcome,
            )

        result = selectors.attempt_get_for_user(
            user=attempt.user, attempt_id=attempt.pk
        )

        assert result.resolved_count == 2  # type: ignore[attr-defined]

    def test_prefetches_ordered_questions_with_choices(
        self, django_assert_max_num_queries
    ) -> None:
        attempt = QuizAttemptFactory(total_questions=3)
        choices = {}
        for position in (3, 1, 2):
            question = make_ready_question(choice_count=3)
            choices[position] = question.choices.order_by("position").first()
            QuizAttemptQuestionFactory(
                attempt=attempt,
                question=question,
                position=position,
                selected_choice=choices[position],
                outcome=AttemptQuestionOutcome.CORRECT,
            )

        result = selectors.attempt_get_for_user(
            user=attempt.user, attempt_id=attempt.pk
        )

        with django_assert_max_num_queries(0):
            rows = list(result.attempt_questions.all())
            assert [row.position for row in rows] == [1, 2, 3]
            assert result.quiz.title
            for row in rows:
                assert row.selected_choice == choices[row.position]
                assert row.question.text
                assert len(row.question.choices.all()) == 3
