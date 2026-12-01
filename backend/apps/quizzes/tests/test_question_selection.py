"""Tests for pure question selection and ordering (FR-27, FR-28, design 7.6)."""

from __future__ import annotations

import random

from apps.quizzes.services import attempt_select_question_ids

ELIGIBLE = list(range(1, 11))


def _select(**overrides: object) -> list[int]:
    kwargs: dict[str, object] = {
        "eligible_ids": ELIGIBLE,
        "question_count": 4,
        "previous_ids": None,
        "previous_was_abandoned": False,
    }
    kwargs.update(overrides)
    return attempt_select_question_ids(**kwargs)  # type: ignore[arg-type]


def test_fresh_draw_has_exact_size_unique_members_from_pool() -> None:
    for _ in range(50):
        chosen = _select()

        assert len(chosen) == 4
        assert len(set(chosen)) == 4
        assert set(chosen) <= set(ELIGIBLE)


def test_completed_previous_attempt_gets_fresh_draw_of_pool() -> None:
    previous = [1, 2, 3, 4]

    chosen = _select(previous_ids=previous, previous_was_abandoned=False)

    assert len(chosen) == 4
    assert set(chosen) <= set(ELIGIBLE)
    assert chosen != previous


def test_abandoned_previous_attempt_reuses_same_set_with_new_order() -> None:
    previous = [3, 7, 1, 9]

    for _ in range(50):
        chosen = _select(previous_ids=previous, previous_was_abandoned=True)

        assert sorted(chosen) == sorted(previous)
        assert chosen != previous
        previous = chosen


def test_order_differs_even_when_shuffle_keeps_the_order() -> None:
    class IdentityRandom(random.Random):
        def shuffle(self, x: list[int]) -> None:  # type: ignore[override]
            return None

    previous = [2, 5, 8]

    chosen = _select(
        question_count=3,
        previous_ids=previous,
        previous_was_abandoned=True,
        rng=IdentityRandom(),
    )

    assert chosen == [5, 8, 2]


def test_order_differs_from_previous_in_fresh_draws() -> None:
    eligible = [1, 2, 3]
    previous = [1, 2]

    for _ in range(50):
        chosen = _select(
            eligible_ids=eligible,
            question_count=2,
            previous_ids=previous,
            previous_was_abandoned=False,
        )

        assert chosen != previous


def test_questions_no_longer_eligible_are_replaced_from_spare_pool() -> None:
    previous = [1, 2, 3, 4]
    eligible = [2, 3, 4, 5, 6, 7]

    for _ in range(50):
        chosen = _select(
            eligible_ids=eligible,
            previous_ids=previous,
            previous_was_abandoned=True,
        )

        assert len(chosen) == 4
        assert len(set(chosen)) == 4
        assert {2, 3, 4} <= set(chosen)
        assert 1 not in chosen
        assert set(chosen) <= set(eligible)


def test_previous_set_larger_than_question_count_is_trimmed() -> None:
    previous = [1, 2, 3, 4, 5, 6]

    for _ in range(50):
        chosen = _select(
            question_count=4,
            previous_ids=previous,
            previous_was_abandoned=True,
        )

        assert len(chosen) == 4
        assert len(set(chosen)) == 4
        assert set(chosen) <= set(previous)


def test_seeded_rng_gives_repeatable_result() -> None:
    first = _select(rng=random.Random(42))
    second = _select(rng=random.Random(42))
    different = [_select(rng=random.Random(seed)) for seed in range(20)]

    assert first == second
    assert any(result != first for result in different)


def test_inputs_are_not_mutated() -> None:
    eligible = list(ELIGIBLE)
    previous = [1, 2, 3, 4]

    _select(eligible_ids=eligible, previous_ids=previous, previous_was_abandoned=True)

    assert eligible == ELIGIBLE
    assert previous == [1, 2, 3, 4]
