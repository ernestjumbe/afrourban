"""Tests for the migration that gives existing tags a kind."""

from __future__ import annotations

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db(transaction=True)

BEFORE = [("quizzes", "0004_tag_kinds_and_quiz_places")]
AFTER = [("quizzes", "0005_topics_and_periods")]
PERIOD_SLUGS = [
    "before-1500",
    "1500-to-1799",
    "1800s",
    "1900-to-1945",
    "1946-to-1999",
    "2000-to-today",
]


@pytest.fixture
def migrate(transactional_db):
    """Migrate to a target, and restore the newest state after the test."""

    newest = MigrationExecutor(connection).loader.graph.leaf_nodes()

    def run(targets):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(targets)
        return executor.loader.project_state(targets).apps

    yield run

    run(newest)


@pytest.fixture
def old_apps(migrate):
    apps = migrate(BEFORE)
    # What the migration itself added when the test database was made.
    apps.get_model("quizzes", "Tag").objects.all().delete()
    return apps


def _quiz(apps, title, *tags, is_published=True):
    quiz = apps.get_model("quizzes", "Quiz").objects.create(
        title=title, difficulty="easy", question_count=2, is_published=is_published
    )
    quiz.tags.set(tags)
    return quiz


def _tag(apps, name, slug):
    return apps.get_model("quizzes", "Tag").objects.create(name=name, slug=slug)


def _tag_names(apps, title):
    quiz = apps.get_model("quizzes", "Quiz").objects.get(title=title)
    return sorted(quiz.tags.values_list("name", flat=True))


def test_names_with_a_colour_become_topics_and_others_stay(old_apps, migrate):
    music = _tag(old_apps, "MUSIC", "music")
    _tag(old_apps, "Food & Culture", "food-culture")
    football = _tag(old_apps, "Football", "football")
    _quiz(old_apps, "Songs", music)
    _quiz(old_apps, "Goals", football)
    _quiz(old_apps, "Nothing")
    _quiz(old_apps, "Draft", football, is_published=False)

    apps = migrate(AFTER)

    Tag = apps.get_model("quizzes", "Tag")
    kinds = {
        tag.slug: (tag.kind, tag.colour, tag.is_default) for tag in Tag.objects.all()
    }
    assert kinds["music"] == ("topic", "music", False)
    assert kinds["food-culture"] == ("topic", "food", False)
    assert kinds["football"] == ("other", "", False)
    assert kinds["general"] == ("topic", "", True)
    assert _tag_names(apps, "Songs") == ["MUSIC"]
    assert _tag_names(apps, "Goals") == ["Football", "General"]
    assert _tag_names(apps, "Nothing") == ["General"]
    assert _tag_names(apps, "Draft") == ["Football"]


def test_an_empty_database_gets_general_and_the_periods_in_order(old_apps, migrate):
    apps = migrate(AFTER)

    Tag = apps.get_model("quizzes", "Tag")
    periods = Tag.objects.filter(kind="period").order_by("position")
    assert list(periods.values_list("slug", flat=True)) == PERIOD_SLUGS
    assert Tag.objects.get(kind="topic").name == "General"


def test_existing_tags_with_the_same_slug_are_used(old_apps, migrate):
    general = _tag(old_apps, "general", "general")
    old_period = _tag(old_apps, "1800S", "1800s")
    _quiz(old_apps, "Mixed", general)

    apps = migrate(AFTER)

    Tag = apps.get_model("quizzes", "Tag")
    kept = Tag.objects.get(pk=general.pk)
    assert (kept.name, kept.kind, kept.is_default) == ("general", "topic", True)
    period = Tag.objects.get(pk=old_period.pk)
    assert (period.kind, period.position) == ("period", 30)
    assert Tag.objects.count() == 7
    assert _tag_names(apps, "Mixed") == ["general"]


def test_going_back_deletes_nothing(old_apps, migrate):
    migrate(AFTER)

    apps = migrate(BEFORE)

    assert apps.get_model("quizzes", "Tag").objects.count() == 7
