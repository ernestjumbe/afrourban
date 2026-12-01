"""Service tests for taking a quiz (FR-24 to FR-36)."""

from __future__ import annotations

import random
from datetime import timedelta
from typing import Any, cast

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError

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
)
from apps.quizzes.services import (
    attempt_abandon,
    attempt_answer,
    attempt_serve_next_question,
    attempt_start,
)
from apps.quizzes.tests.factories import (
    QuizAttemptFactory,
    QuizAttemptQuestionFactory,
    make_published_quiz,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _user() -> CustomUser:
    return cast(CustomUser, UserFactory())


def _correct_choice(question_id: int) -> Choice:
    return Choice.objects.get(question_id=question_id, is_correct=True)


def _wrong_choice(question_id: int) -> Choice:
    return Choice.objects.filter(question_id=question_id, is_correct=False).first()  # type: ignore[return-value]


def _ordered_question_ids(attempt: QuizAttempt) -> list[int]:
    return list(
        attempt.attempt_questions.order_by("position").values_list(
            "question_id", flat=True
        )
    )


def _expire(attempt: QuizAttempt, *, position: int, settings: Any) -> None:
    """Move a served question's deadline past the grace period."""

    past = timezone.now() - timedelta(seconds=settings.QUIZZES_ANSWER_GRACE_SECONDS + 5)
    QuizAttemptQuestion.objects.filter(attempt=attempt, position=position).update(
        deadline_at=past
    )


def _start(
    user: CustomUser | None = None, quiz: Quiz | None = None, **kwargs: Any
) -> Any:
    user = user or _user()
    quiz = quiz or make_published_quiz(question_count=3, pool_size=6)
    return attempt_start(user=user, quiz=quiz, **kwargs)


def _answer_current(
    attempt: QuizAttempt, user: CustomUser, *, correct: bool = True
) -> Any:
    served = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert served.attempt_question is not None
    question_id = served.attempt_question.question_id
    choice = _correct_choice(question_id) if correct else _wrong_choice(question_id)
    return attempt_answer(
        user=user,
        attempt_id=attempt.pk,
        question_id=question_id,
        choice_id=choice.pk,
    )


# FR-24, FR-26, FR-27, FR-28: starting


def test_start_creates_in_progress_attempt_with_positioned_questions() -> None:
    user = _user()
    quiz = make_published_quiz(question_count=3, pool_size=6)
    pool = set(
        QuizQuestion.objects.filter(quiz=quiz).values_list("question_id", flat=True)
    )

    result = attempt_start(user=user, quiz=quiz)

    attempt = result.attempt
    assert result.abandoned_attempt_id is None
    assert attempt.status == AttemptStatus.IN_PROGRESS
    assert attempt.user == user
    assert attempt.total_questions == 3
    assert attempt.correct_count is None
    assert attempt.ended_at is None
    items = list(attempt.attempt_questions.order_by("position"))
    assert [item.position for item in items] == [1, 2, 3]
    assert {item.question_id for item in items} <= pool
    assert len({item.question_id for item in items}) == 3
    assert all(item.outcome == AttemptQuestionOutcome.PENDING for item in items)
    assert all(item.served_at is None and item.deadline_at is None for item in items)


def test_start_unpublished_quiz_is_unavailable() -> None:
    quiz = make_published_quiz()
    Quiz.objects.filter(pk=quiz.pk).update(is_published=False)

    with pytest.raises(Conflict) as exc_info:
        attempt_start(user=_user(), quiz=quiz)

    assert exc_info.value.status_code == 409
    assert exc_info.value.get_codes() == "quiz_unavailable"
    assert QuizAttempt.objects.count() == 0


def test_start_rejects_when_pool_no_longer_exceeds_question_count() -> None:
    quiz = make_published_quiz(question_count=3, pool_size=4)
    question = Question.objects.filter(quiz_questions__quiz=quiz).first()
    assert question is not None
    Question.objects.filter(pk=question.pk).update(is_active=False)

    with pytest.raises(Conflict) as exc_info:
        attempt_start(user=_user(), quiz=quiz)

    assert exc_info.value.get_codes() == "quiz_unavailable"
    assert QuizAttempt.objects.count() == 0


def test_start_ignores_stale_published_flag_on_passed_quiz() -> None:
    quiz = make_published_quiz()
    stale = Quiz.objects.get(pk=quiz.pk)
    Quiz.objects.filter(pk=quiz.pk).update(is_published=False)

    with pytest.raises(Conflict):
        attempt_start(user=_user(), quiz=stale)


def test_start_abandons_in_progress_attempt_and_reports_its_id() -> None:
    user = _user()
    quiz = make_published_quiz(question_count=3, pool_size=6)
    first = attempt_start(user=user, quiz=quiz).attempt

    result = attempt_start(user=user, quiz=quiz)

    first.refresh_from_db()
    assert result.abandoned_attempt_id == first.pk
    assert result.attempt.pk != first.pk
    assert first.status == AttemptStatus.ABANDONED
    assert first.ended_at is not None
    assert (
        QuizAttempt.objects.filter(
            user=user, quiz=quiz, status=AttemptStatus.IN_PROGRESS
        ).count()
        == 1
    )


def test_restart_mid_quiz_reuses_same_set_with_different_order() -> None:
    user = _user()
    quiz = make_published_quiz(question_count=4, pool_size=8)
    previous = attempt_start(user=user, quiz=quiz).attempt

    for _ in range(50):
        previous_ids = _ordered_question_ids(previous)
        current = attempt_start(user=user, quiz=quiz).attempt
        current_ids = _ordered_question_ids(current)

        assert sorted(current_ids) == sorted(previous_ids)
        assert current_ids != previous_ids
        previous = current


def test_restart_after_explicit_abandon_reuses_set() -> None:
    user = _user()
    quiz = make_published_quiz(question_count=3, pool_size=7)
    first = attempt_start(user=user, quiz=quiz).attempt
    attempt_abandon(user=user, attempt_id=first.pk)

    result = attempt_start(user=user, quiz=quiz)

    assert result.abandoned_attempt_id is None
    assert sorted(_ordered_question_ids(result.attempt)) == sorted(
        _ordered_question_ids(first)
    )
    assert _ordered_question_ids(result.attempt) != _ordered_question_ids(first)


def test_start_after_completed_attempt_draws_fresh_with_different_order() -> None:
    user = _user()
    quiz = make_published_quiz(question_count=3, pool_size=6)
    pool = set(
        QuizQuestion.objects.filter(quiz=quiz).values_list("question_id", flat=True)
    )
    previous = attempt_start(user=user, quiz=quiz).attempt

    for _ in range(20):
        for _ in range(3):
            _answer_current(previous, user)
        previous.refresh_from_db()
        assert previous.status == AttemptStatus.COMPLETED
        previous_ids = _ordered_question_ids(previous)

        result = attempt_start(user=user, quiz=quiz)
        ids = _ordered_question_ids(result.attempt)

        assert result.abandoned_attempt_id is None
        assert len(ids) == len(set(ids)) == 3
        assert set(ids) <= pool
        assert ids != previous_ids
        previous = result.attempt


def test_start_replaces_questions_that_are_no_longer_eligible() -> None:
    user = _user()
    quiz = make_published_quiz(question_count=3, pool_size=6)
    first = attempt_start(user=user, quiz=quiz).attempt
    attempt_abandon(user=user, attempt_id=first.pk)
    dropped_id = _ordered_question_ids(first)[0]
    Question.objects.filter(pk=dropped_id).update(is_active=False)

    result = attempt_start(user=user, quiz=quiz)

    ids = _ordered_question_ids(result.attempt)
    assert dropped_id not in ids
    assert set(_ordered_question_ids(first)[1:]) <= set(ids)
    assert len(ids) == 3


def test_start_uses_supplied_rng_deterministically() -> None:
    quiz = make_published_quiz(question_count=3, pool_size=8)

    first = attempt_start(user=_user(), quiz=quiz, rng=random.Random(7)).attempt
    second = attempt_start(user=_user(), quiz=quiz, rng=random.Random(7)).attempt

    assert _ordered_question_ids(first) == _ordered_question_ids(second)


def test_attempts_of_different_users_are_independent() -> None:
    quiz = make_published_quiz()
    first = attempt_start(user=_user(), quiz=quiz)
    second = attempt_start(user=_user(), quiz=quiz)

    assert second.abandoned_attempt_id is None
    first.attempt.refresh_from_db()
    assert first.attempt.status == AttemptStatus.IN_PROGRESS


# FR-29: serving


def test_serve_first_question_records_timer_and_time_limit(settings: Any) -> None:
    user = _user()
    attempt = _start(user).attempt
    first = attempt.attempt_questions.get(position=1)
    Question.objects.filter(pk=first.question_id).update(time_limit_seconds=45)

    before = timezone.now()
    result = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    after = timezone.now()

    item = result.attempt_question
    assert item is not None
    assert item.position == 1
    assert item.time_limit_seconds == 45
    assert item.served_at is not None and before <= item.served_at <= after
    assert item.deadline_at == item.served_at + timedelta(seconds=45)
    assert result.seconds_remaining in (44, 45)
    stored = QuizAttemptQuestion.objects.get(pk=item.pk)
    assert stored.served_at == item.served_at
    assert stored.deadline_at == item.deadline_at
    assert stored.time_limit_seconds == 45
    assert result.attempt.status == AttemptStatus.IN_PROGRESS


def test_serve_again_returns_same_question_without_restarting_timer() -> None:
    user = _user()
    attempt = _start(user).attempt
    first = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert first.attempt_question is not None
    QuizAttemptQuestion.objects.filter(pk=first.attempt_question.pk).update(
        served_at=timezone.now() - timedelta(seconds=10),
        deadline_at=timezone.now() + timedelta(seconds=20),
    )
    stored_before = QuizAttemptQuestion.objects.get(pk=first.attempt_question.pk)

    again = attempt_serve_next_question(user=user, attempt_id=attempt.pk)

    assert again.attempt_question is not None
    assert again.attempt_question.pk == first.attempt_question.pk
    assert again.attempt_question.served_at == stored_before.served_at
    assert again.attempt_question.deadline_at == stored_before.deadline_at
    assert again.seconds_remaining is not None
    assert 18 <= again.seconds_remaining <= 20


def test_serve_within_grace_returns_question_with_zero_seconds_remaining(
    settings: Any,
) -> None:
    settings.QUIZZES_ANSWER_GRACE_SECONDS = 10
    user = _user()
    attempt = _start(user).attempt
    first = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert first.attempt_question is not None
    QuizAttemptQuestion.objects.filter(pk=first.attempt_question.pk).update(
        deadline_at=timezone.now() - timedelta(seconds=3)
    )

    again = attempt_serve_next_question(user=user, attempt_id=attempt.pk)

    assert again.attempt_question is not None
    assert again.attempt_question.pk == first.attempt_question.pk
    assert again.attempt_question.outcome == AttemptQuestionOutcome.PENDING
    assert again.seconds_remaining == 0


def test_serve_after_deadline_times_out_question_and_serves_next(
    settings: Any,
) -> None:
    user = _user()
    attempt = _start(user).attempt
    first = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert first.attempt_question is not None
    _expire(attempt, position=1, settings=settings)

    result = attempt_serve_next_question(user=user, attempt_id=attempt.pk)

    timed_out = attempt.attempt_questions.get(position=1)
    assert timed_out.outcome == AttemptQuestionOutcome.TIMED_OUT
    assert timed_out.selected_choice is None
    assert timed_out.answered_at is None
    assert result.attempt_question is not None
    assert result.attempt_question.position == 2
    assert result.attempt_question.served_at is not None
    assert result.attempt.status == AttemptStatus.IN_PROGRESS


def test_serve_when_last_question_timed_out_completes_attempt(
    settings: Any,
) -> None:
    user = _user()
    attempt = _start(user).attempt
    for _ in range(2):
        _answer_current(attempt, user)
    last = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert last.attempt_question is not None and last.attempt_question.position == 3
    _expire(attempt, position=3, settings=settings)

    result = attempt_serve_next_question(user=user, attempt_id=attempt.pk)

    assert result.attempt_question is None
    assert result.seconds_remaining is None
    assert result.attempt.status == AttemptStatus.COMPLETED
    assert result.attempt.correct_count == 2
    assert result.attempt.ended_at is not None
    assert (
        attempt.attempt_questions.get(position=3).outcome
        == AttemptQuestionOutcome.TIMED_OUT
    )


def test_serve_all_resolved_attempt_completes_with_no_question() -> None:
    user = _user()
    attempt = QuizAttemptFactory(user=user)
    QuizAttemptQuestionFactory(
        attempt=attempt, position=1, outcome=AttemptQuestionOutcome.CORRECT
    )
    QuizAttemptQuestionFactory(
        attempt=attempt, position=2, outcome=AttemptQuestionOutcome.INCORRECT
    )

    result = attempt_serve_next_question(user=user, attempt_id=attempt.pk)

    assert result.attempt_question is None
    assert result.seconds_remaining is None
    attempt.refresh_from_db()
    assert attempt.status == AttemptStatus.COMPLETED
    assert attempt.correct_count == 1
    assert attempt.ended_at is not None


def test_serve_returns_to_unfinished_question_after_leaving(settings: Any) -> None:
    """FR-36: leaving and coming back continues from the current question."""

    user = _user()
    attempt = _start(user).attempt
    _answer_current(attempt, user)
    still = attempt_serve_next_question(user=user, attempt_id=attempt.pk)

    assert still.attempt_question is not None
    assert still.attempt_question.position == 2
    assert attempt.attempt_questions.get(position=1).outcome != (
        AttemptQuestionOutcome.PENDING
    )


# FR-30..FR-33: answering


def test_answer_correct_choice_is_recorded(settings: Any) -> None:
    user = _user()
    attempt = _start(user).attempt

    result = _answer_current(attempt, user, correct=True)

    item = result.attempt_question
    assert result.result == "recorded"
    assert result.resolved_count == 1
    assert item.outcome == AttemptQuestionOutcome.CORRECT
    assert item.selected_choice is not None and item.selected_choice.is_correct
    assert item.answered_at is not None
    assert result.attempt.status == AttemptStatus.IN_PROGRESS


def test_answer_wrong_choice_is_recorded_as_incorrect() -> None:
    user = _user()
    attempt = _start(user).attempt

    result = _answer_current(attempt, user, correct=False)

    assert result.result == "recorded"
    assert result.attempt_question.outcome == AttemptQuestionOutcome.INCORRECT
    assert result.attempt_question.selected_choice is not None
    assert not result.attempt_question.selected_choice.is_correct


def test_answer_at_deadline_plus_grace_is_still_recorded(settings: Any) -> None:
    settings.QUIZZES_ANSWER_GRACE_SECONDS = 30
    user = _user()
    attempt = _start(user).attempt
    served = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert served.attempt_question is not None
    QuizAttemptQuestion.objects.filter(pk=served.attempt_question.pk).update(
        deadline_at=timezone.now() - timedelta(seconds=10)
    )
    question_id = served.attempt_question.question_id

    result = attempt_answer(
        user=user,
        attempt_id=attempt.pk,
        question_id=question_id,
        choice_id=_correct_choice(question_id).pk,
    )

    assert result.result == "recorded"
    assert result.attempt_question.outcome == AttemptQuestionOutcome.CORRECT


def test_answer_after_deadline_plus_grace_is_timed_out(settings: Any) -> None:
    user = _user()
    attempt = _start(user).attempt
    served = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert served.attempt_question is not None
    _expire(attempt, position=1, settings=settings)
    question_id = served.attempt_question.question_id

    result = attempt_answer(
        user=user,
        attempt_id=attempt.pk,
        question_id=question_id,
        choice_id=_correct_choice(question_id).pk,
    )

    item = result.attempt_question
    assert result.result == "timed_out"
    assert result.resolved_count == 1
    assert item.outcome == AttemptQuestionOutcome.TIMED_OUT
    assert item.selected_choice is None
    assert item.answered_at is None
    assert result.attempt.status == AttemptStatus.IN_PROGRESS


def test_missed_deadline_never_abandons_attempt(settings: Any) -> None:
    user = _user()
    attempt = _start(user).attempt
    for position in (1, 2):
        served = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
        assert served.attempt_question is not None
        _expire(attempt, position=position, settings=settings)

    result = attempt_serve_next_question(user=user, attempt_id=attempt.pk)

    attempt.refresh_from_db()
    assert attempt.status == AttemptStatus.IN_PROGRESS
    assert result.attempt_question is not None and result.attempt_question.position == 3
    assert (
        attempt.attempt_questions.filter(
            outcome=AttemptQuestionOutcome.TIMED_OUT
        ).count()
        == 2
    )


def test_answer_requires_a_served_question() -> None:
    user = _user()
    attempt = _start(user).attempt
    first = attempt.attempt_questions.get(position=1)

    with pytest.raises(Conflict) as exc_info:
        attempt_answer(
            user=user,
            attempt_id=attempt.pk,
            question_id=first.question_id,
            choice_id=_correct_choice(first.question_id).pk,
        )

    assert exc_info.value.get_codes() == "no_question_served"
    first.refresh_from_db()
    assert first.outcome == AttemptQuestionOutcome.PENDING


def test_answer_for_other_question_is_not_current_question() -> None:
    user = _user()
    attempt = _start(user).attempt
    attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    other = attempt.attempt_questions.get(position=2)

    with pytest.raises(Conflict) as exc_info:
        attempt_answer(
            user=user,
            attempt_id=attempt.pk,
            question_id=other.question_id,
            choice_id=_correct_choice(other.question_id).pk,
        )

    assert exc_info.value.get_codes() == "not_current_question"


def test_answer_for_already_resolved_question_is_not_current_question() -> None:
    user = _user()
    attempt = _start(user).attempt
    result = _answer_current(attempt, user)
    attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    answered = result.attempt_question

    with pytest.raises(Conflict) as exc_info:
        attempt_answer(
            user=user,
            attempt_id=attempt.pk,
            question_id=answered.question_id,
            choice_id=_wrong_choice(answered.question_id).pk,
        )

    assert exc_info.value.get_codes() == "not_current_question"
    answered.refresh_from_db()
    assert answered.outcome == AttemptQuestionOutcome.CORRECT


def test_answer_for_question_outside_attempt_is_not_current_question() -> None:
    user = _user()
    attempt = _start(user).attempt
    attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    outsider = make_published_quiz().quiz_questions.first()
    assert outsider is not None

    with pytest.raises(Conflict) as exc_info:
        attempt_answer(
            user=user,
            attempt_id=attempt.pk,
            question_id=outsider.question_id,
            choice_id=_correct_choice(outsider.question_id).pk,
        )

    assert exc_info.value.get_codes() == "not_current_question"


def test_answer_choice_of_another_question_is_a_validation_error() -> None:
    user = _user()
    attempt = _start(user).attempt
    served = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert served.attempt_question is not None
    other = attempt.attempt_questions.get(position=2)

    with pytest.raises(ValidationError) as exc_info:
        attempt_answer(
            user=user,
            attempt_id=attempt.pk,
            question_id=served.attempt_question.question_id,
            choice_id=_correct_choice(other.question_id).pk,
        )

    assert "choice_id" in exc_info.value.detail  # type: ignore[operator]
    served.attempt_question.refresh_from_db()
    assert served.attempt_question.outcome == AttemptQuestionOutcome.PENDING


def test_answer_unknown_choice_is_a_validation_error() -> None:
    user = _user()
    attempt = _start(user).attempt
    served = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert served.attempt_question is not None

    with pytest.raises(ValidationError) as exc_info:
        attempt_answer(
            user=user,
            attempt_id=attempt.pk,
            question_id=served.attempt_question.question_id,
            choice_id=999_999,
        )

    assert "choice_id" in exc_info.value.detail  # type: ignore[operator]


def test_last_answer_completes_attempt_and_stores_score() -> None:
    user = _user()
    attempt = _start(user).attempt

    _answer_current(attempt, user, correct=True)
    _answer_current(attempt, user, correct=False)
    result = _answer_current(attempt, user, correct=True)

    assert result.resolved_count == 3
    assert result.attempt.status == AttemptStatus.COMPLETED
    assert result.attempt.correct_count == 2
    assert result.attempt.ended_at is not None
    attempt.refresh_from_db()
    assert attempt.status == AttemptStatus.COMPLETED
    assert attempt.correct_count == 2


def test_late_last_answer_completes_attempt_with_timed_out_result(
    settings: Any,
) -> None:
    user = _user()
    attempt = _start(user).attempt
    for _ in range(2):
        _answer_current(attempt, user, correct=True)
    served = attempt_serve_next_question(user=user, attempt_id=attempt.pk)
    assert served.attempt_question is not None
    _expire(attempt, position=3, settings=settings)
    question_id = served.attempt_question.question_id

    result = attempt_answer(
        user=user,
        attempt_id=attempt.pk,
        question_id=question_id,
        choice_id=_correct_choice(question_id).pk,
    )

    assert result.result == "timed_out"
    assert result.resolved_count == 3
    assert result.attempt.status == AttemptStatus.COMPLETED
    assert result.attempt.correct_count == 2


def test_serve_after_completion_is_rejected() -> None:
    user = _user()
    attempt = _start(user).attempt
    for _ in range(3):
        _answer_current(attempt, user)

    with pytest.raises(Conflict) as exc_info:
        attempt_serve_next_question(user=user, attempt_id=attempt.pk)

    assert exc_info.value.get_codes() == "attempt_not_in_progress"


# FR-34, FR-35: abandoning and final states


def test_abandon_marks_attempt_abandoned_with_end_time() -> None:
    user = _user()
    attempt = _start(user).attempt

    result = attempt_abandon(user=user, attempt_id=attempt.pk)

    assert result.status == AttemptStatus.ABANDONED
    assert result.ended_at is not None
    attempt.refresh_from_db()
    assert attempt.status == AttemptStatus.ABANDONED
    assert attempt.correct_count is None


@pytest.mark.parametrize(
    "final_status", [AttemptStatus.COMPLETED, AttemptStatus.ABANDONED]
)
def test_final_attempts_reject_every_action(final_status: str) -> None:
    user = _user()
    attempt = QuizAttemptFactory(user=user, status=final_status)
    item = QuizAttemptQuestionFactory(attempt=attempt, position=1)

    calls = [
        lambda: attempt_serve_next_question(user=user, attempt_id=attempt.pk),
        lambda: attempt_abandon(user=user, attempt_id=attempt.pk),
        lambda: attempt_answer(
            user=user, attempt_id=attempt.pk, question_id=item.question_id, choice_id=1
        ),
    ]
    for call in calls:
        with pytest.raises(Conflict) as exc_info:
            call()
        assert exc_info.value.status_code == 409
        assert exc_info.value.get_codes() == "attempt_not_in_progress"

    attempt.refresh_from_db()
    assert attempt.status == final_status


# FR-37: ownership


def test_other_users_attempt_does_not_exist_for_every_service() -> None:
    owner = _user()
    intruder = _user()
    attempt = _start(owner).attempt
    item = attempt.attempt_questions.get(position=1)

    calls = [
        lambda: attempt_serve_next_question(user=intruder, attempt_id=attempt.pk),
        lambda: attempt_abandon(user=intruder, attempt_id=attempt.pk),
        lambda: attempt_answer(
            user=intruder,
            attempt_id=attempt.pk,
            question_id=item.question_id,
            choice_id=_correct_choice(item.question_id).pk,
        ),
    ]
    for call in calls:
        with pytest.raises(QuizAttempt.DoesNotExist):
            call()

    attempt.refresh_from_db()
    assert attempt.status == AttemptStatus.IN_PROGRESS
