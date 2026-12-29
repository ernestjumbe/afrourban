"""Turn today's tags into topics, and give every published quiz a topic."""

from __future__ import annotations

from typing import Any

from django.db import migrations
from django.utils.text import slugify

# The names that had a colour in `frontend/src/lib/topics.ts` before tags had kinds.
TOPIC_COLOURS = {
    "music": "music",
    "food": "food",
    "food & culture": "food",
    "art": "style",
    "style": "style",
    "fashion": "style",
    "books & film": "style",
    "history": "history",
    "community": "history",
    "geography": "history",
    "black british": "history",
}

PERIODS = (
    "Before 1500",
    "1500 to 1799",
    "1800s",
    "1900 to 1945",
    "1946 to 1999",
    "2000 to today",
)


def set_topics_and_periods(apps: Any, schema_editor: Any) -> None:
    """Never removes a tag, and takes no quiz down."""

    alias = schema_editor.connection.alias
    Tag = apps.get_model("quizzes", "Tag")
    Quiz = apps.get_model("quizzes", "Quiz")
    tags = Tag.objects.using(alias)

    for tag in tags.all():
        colour = TOPIC_COLOURS.get(tag.name.strip().lower())
        if colour:
            tag.kind, tag.colour = "topic", colour
            tag.save(update_fields=["kind", "colour"])

    general, _ = tags.update_or_create(
        slug="general",
        defaults={"kind": "topic", "colour": "", "is_default": True},
        create_defaults={"name": "General", "kind": "topic", "is_default": True},
    )

    for position, name in enumerate(PERIODS, start=1):
        values = {"kind": "period", "colour": "", "position": position * 10}
        tags.update_or_create(
            slug=slugify(name),
            defaults=values,
            create_defaults={"name": name, **values},
        )

    with_topic = Quiz.objects.using(alias).filter(tags__kind="topic").values("pk")
    for quiz in (
        Quiz.objects.using(alias).filter(is_published=True).exclude(pk__in=with_topic)
    ):
        quiz.tags.add(general)


class Migration(migrations.Migration):
    dependencies = [
        ("quizzes", "0004_tag_kinds_and_quiz_places"),
    ]

    operations = [
        # Going back keeps the tags: staff may have used them by then.
        migrations.RunPython(set_topics_and_periods, migrations.RunPython.noop),
    ]
