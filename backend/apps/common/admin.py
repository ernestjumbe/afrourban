"""Shared parts of the Django admin."""

from __future__ import annotations

from typing import Any

from django.apps import apps
from django.contrib import admin
from django.utils.text import capfirst

# By label, because this app must not import the domain apps.
PRIVATE_MODELS = (
    "events.EventBookmark",
    "notifications.Notification",
    "quizzes.QuizBookmark",
)


class HidePrivateRelationsMixin(admin.ModelAdmin):
    """Keep bookmarks and notifications off the delete pages.

    Django lists and counts every row that goes with an object, also of models that are
    not in the admin. Staff would see how many people bookmarked an event or a quiz. None
    of these models can be among the protected rows or the missing permissions: they only
    cascade, and are not registered in the admin.
    """

    def get_deleted_objects(
        self, objs: Any, request: Any
    ) -> tuple[list[Any], dict[Any, int], set[Any], list[Any]]:
        """Return what Django found, without the private models."""

        to_delete, model_count, perms_needed, protected = super().get_deleted_objects(
            objs, request
        )
        options = [apps.get_model(label)._meta for label in PRIVATE_MODELS]
        # Django gives finished text: "Event bookmark: EventBookmark(3)".
        prefixes = tuple(f"{capfirst(opts.verbose_name)}: " for opts in options)
        plurals = {str(opts.verbose_name_plural) for opts in options}
        return (
            _without(to_delete, prefixes),
            {name: n for name, n in model_count.items() if str(name) not in plurals},
            perms_needed,
            protected,
        )


def _without(rows: list[Any], prefixes: tuple[str, ...]) -> list[Any]:
    """Copy the nested list without these rows, and without lists that become empty."""

    kept: list[Any] = []
    for row in rows:
        if isinstance(row, list):
            if children := _without(row, prefixes):
                kept.append(children)
        elif not str(row).startswith(prefixes):
            kept.append(row)
    return kept
