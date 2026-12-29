"""Tests for the quizzes of ``seed_dev``."""

from __future__ import annotations

import io

import pytest
from django.core.management import call_command

from apps.quizzes.models import Quiz
from apps.quizzes.seeds import SEED_QUIZZES, seed_quizzes
from apps.quizzes.selectors import quiz_filter_options, quiz_list
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db


def _state():
    return {
        quiz.title: (
            sorted(quiz.tags.values_list("slug", flat=True)),
            sorted(quiz.countries.values_list("pk", flat=True)),
            sorted(quiz.regions.values_list("pk", flat=True)),
        )
        for quiz in Quiz.objects.all()
    }


def test_the_quizzes_use_every_filter_and_seeding_twice_changes_nothing():
    call_command("places_load", stdout=io.StringIO())
    author = StaffUserFactory()

    assert len(seed_quizzes(author=author)) == len(SEED_QUIZZES)
    first = _state()
    assert seed_quizzes(author=author) == []
    assert _state() == first

    options = quiz_filter_options()
    assert all(options.values())
    assert "General" not in {topic.name for topic in options["topics"]}
    for length in ("short", "medium"):
        assert quiz_list(published_only=True, length=length).exists()

    west = quiz_list(published_only=True, region="west-africa")
    assert {quiz.title for quiz in west} == {
        "African Music Legends",
        "African Books and Film",
        "Cloth, Pattern and Style",
    }
    assert first["African Books and Film"][1] == ["NG"]


def test_seeding_works_before_places_are_loaded():
    created = seed_quizzes(author=StaffUserFactory())

    assert len(created) == len(SEED_QUIZZES)
    assert all(places == [] for _, places, _ in _state().values())
