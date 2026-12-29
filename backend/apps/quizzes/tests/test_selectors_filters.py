"""Tests for the filters that members use to find a quiz."""

from __future__ import annotations

from typing import Any

import pytest

from apps.places.models import Country
from apps.places.tests.factories import make_country, make_region
from apps.quizzes.models import AttemptStatus, Quiz
from apps.quizzes.selectors import (
    quiz_filter_options,
    quiz_list,
    quiz_list_with_progress,
    quizzes_not_played,
)
from apps.quizzes.tests.factories import (
    PeriodFactory,
    QuizAttemptFactory,
    QuizFactory,
    TagFactory,
    TopicFactory,
    make_game_finished,
    make_published_quiz,
)
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def world() -> None:
    """Two parts of Africa and one of Europe, each with a country."""

    africa = make_region("africa", "Africa")
    west = make_region("west-africa", "West Africa", africa)
    southern = make_region("southern-africa", "Southern Africa", africa)
    europe = make_region("europe", "Europe")
    northern = make_region("northern-europe", "Northern Europe", europe)
    make_country("GH")
    make_country("NG")
    make_country("AO")
    make_country("GB", "UK", "Great Britain")
    make_country("US", "USA", "America")
    Country.objects.filter(code__in=["GH", "NG"]).update(region=west)
    Country.objects.filter(code="AO").update(region=southern)
    Country.objects.filter(code="GB").update(region=northern)


def _quiz(
    title: str = "Quiz",
    *,
    countries: tuple[str, ...] = (),
    regions: tuple[str, ...] = (),
    tags: tuple[Any, ...] = (),
    **fields: Any,
) -> Quiz:
    quiz = QuizFactory(title=title, is_published=True, **fields)
    quiz.countries.set(countries)
    quiz.regions.set(regions)
    quiz.tags.set(tags)
    return quiz


def _found(**filters: Any) -> list[Quiz]:
    return list(quiz_list(published_only=True, **filters))


# --- Places -------------------------------------------------------------------


def test_a_region_finds_itself_what_is_inside_it_and_its_countries() -> None:
    whole = _quiz(regions=("africa",))
    west = _quiz(regions=("west-africa",))
    ghana = _quiz(countries=("GH",))
    angola = _quiz(countries=("AO",))
    _quiz(countries=("GB",))
    _quiz()

    assert set(_found(region="africa")) == {whole, west, ghana, angola}
    assert set(_found(region="west-africa")) == {west, ghana}


def test_a_country_finds_only_that_country() -> None:
    ghana = _quiz(countries=("GH", "NG"))
    _quiz(regions=("west-africa",))
    _quiz(countries=("NG",))

    assert _found(country="GH") == [ghana]


def test_an_unknown_place_finds_nothing() -> None:
    _quiz(countries=("GH",), regions=("africa",))

    assert _found(country="XX") == []
    assert _found(region="atlantis") == []


def test_a_quiz_that_matches_in_several_ways_is_listed_once() -> None:
    quiz = make_published_quiz(question_count=2, pool_size=4)
    quiz.countries.set(["GH", "NG", "AO"])
    quiz.regions.set(["africa", "west-africa"])
    quiz.tags.set([TagFactory(name="Africa now"), TagFactory(name="Africa then")])

    result = quiz_list(published_only=True, region="africa", search="africa")

    assert list(result) == [quiz]
    assert result.count() == 1
    assert result[0].active_question_count == 4  # type: ignore[attr-defined]


# --- Length -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("length", "counts"),
    [("short", [2, 5]), ("medium", [6, 10]), ("long", [11, 30])],
)
def test_length_counts_the_questions_of_one_round(
    length: str, counts: list[int]
) -> None:
    for count in (2, 5, 6, 10, 11, 30):
        _quiz(question_count=count)

    assert sorted(quiz.question_count for quiz in _found(length=length)) == counts


# --- Not played yet -----------------------------------------------------------


def _not_played(user: Any) -> set[Quiz]:
    return set(quizzes_not_played(queryset=quiz_list(published_only=True), user=user))


def test_not_played_hides_what_the_user_finished_alone_or_in_a_game() -> None:
    user = UserFactory()
    alone, unfinished, given_up, new = (_quiz() for _ in range(4))
    QuizAttemptFactory(
        quiz=alone, user=user, status=AttemptStatus.COMPLETED, correct_count=1
    )
    QuizAttemptFactory(quiz=unfinished, user=user)
    QuizAttemptFactory(quiz=given_up, user=user, status=AttemptStatus.ABANDONED)
    game = make_game_finished()
    player = game.players.get(seat=2).user

    assert _not_played(user) == {unfinished, given_up, new, game.quiz}
    assert _not_played(player) == {alone, unfinished, given_up, new}


# --- Words --------------------------------------------------------------------


@pytest.mark.parametrize(
    "words",
    ["ghana", "GHA", "west", "quiz ghana", "ghana football", "africa in the west"],
)
def test_words_match_countries_and_regions(words: str) -> None:
    make_country("GH", "Gold Coast")
    quiz = _quiz(
        "Quiz of names",
        countries=("GH",),
        regions=("west-africa",),
        tags=(TagFactory(name="Football"),),
    )
    _quiz("Something else", countries=("AO",))

    assert _found(search=words) == [quiz]


@pytest.mark.parametrize("words", ["UK", "Britain", "great brit", "kingdom"])
def test_words_match_other_names_of_a_country(words: str) -> None:
    quiz = _quiz("Capitals", countries=("GB",))
    _quiz("Capitals", countries=("GH",))

    assert _found(search=words) == [quiz]


@pytest.mark.parametrize("words", ["uk", "us", "Uk", "RITAIN", "USB"])
def test_small_words_and_parts_of_names_do_not_match_a_code(words: str) -> None:
    _quiz("A", countries=("GB", "US", "GH"))

    assert _found(search=words) == []


def test_every_word_still_has_to_match() -> None:
    _quiz("Music", countries=("GH",))

    assert _found(search="music nigeria") == []


# --- Together -----------------------------------------------------------------


def test_all_filters_combine() -> None:
    music, period = TopicFactory(slug="music"), PeriodFactory(slug="old")
    football = TagFactory(slug="football")
    right: dict[str, Any] = {
        "title": "Highlife",
        "countries": ("GH",),
        "tags": (music, period, football),
        "difficulty": "easy",
        "question_count": 5,
    }
    target = _quiz(**right)
    changes: tuple[dict[str, Any], ...] = (
        {"title": "Other"},
        {"countries": ("AO",)},
        {"tags": (music, period)},
        {"tags": (music, football)},
        {"difficulty": "difficult"},
        {"question_count": 6},
    )
    for change in changes:
        _quiz(**{**right, **change})
    played = _quiz(**right)
    user = UserFactory()
    QuizAttemptFactory(
        quiz=played, user=user, status=AttemptStatus.COMPLETED, correct_count=1
    )

    result = quiz_list(
        published_only=True,
        tag_slugs=["music", "old", "football"],
        difficulty="easy",
        search="highlife",
        region="west-africa",
        length="short",
    )
    result = quizzes_not_played(queryset=result, user=user)

    assert list(quiz_list_with_progress(queryset=result, user=user)) == [target]


def test_the_number_of_queries_does_not_grow(django_assert_num_queries: Any) -> None:
    def load() -> None:
        for quiz in quiz_list(published_only=True, region="africa", search="africa"):
            list(quiz.countries.all())
            list(quiz.regions.all())

    _quiz("Africa", countries=("GH",))
    # The regions, the quizzes, and one each for tags, countries, regions, questions.
    with django_assert_num_queries(6):
        load()
    for _ in range(4):
        _quiz("Africa", countries=("GH", "NG"), regions=("africa",))
    with django_assert_num_queries(6):
        load()


# --- Choices ------------------------------------------------------------------


def _codes(items: list[Any]) -> list[str]:
    return [item.code for item in items]


def test_options_are_only_what_published_quizzes_have() -> None:
    late = PeriodFactory(name="A late one", slug="late", position=20)
    early = PeriodFactory(name="Z early one", slug="early", position=10)
    music, art = TopicFactory(name="Music"), TopicFactory(name="Art")
    football = TagFactory(name="Football")
    _quiz(countries=("GH", "GB"), tags=(late, early, music, football))
    _quiz(countries=("GH",), regions=("southern-africa",), tags=(music, art))
    draft = QuizFactory(is_published=False)
    draft.countries.add("AO")
    draft.tags.add(TopicFactory(name="Draft"))

    options = quiz_filter_options()

    assert options["topics"] == [art, music]
    assert options["periods"] == [early, late]
    assert options["tags"] == [football]
    assert _codes(options["countries"]) == ["GH", "GB"]
    assert _codes(options["regions"]) == [
        "africa",
        "europe",
        "northern-europe",
        "southern-africa",
        "west-africa",
    ]


def test_options_are_empty_without_quizzes() -> None:
    assert all(not choices for choices in quiz_filter_options().values())


def test_options_work_before_regions_are_loaded() -> None:
    _quiz(countries=("US",))

    options = quiz_filter_options()

    assert (_codes(options["countries"]), options["regions"]) == (["US"], [])
