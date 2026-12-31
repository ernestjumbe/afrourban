"""The limits and sizes of the design, and that every image field is known."""

from __future__ import annotations

from django.apps import apps
from django.db import models

from apps.images.kinds import (
    HOLDS,
    IMAGE_FIELDS,
    KINDS,
    MAX_IMAGE_BYTES,
    ImageKind,
    KindSizes,
)

# Wagtail makes and deletes these itself, and never shows them on the site.
NOT_OURS = {"wagtailimages.Rendition.file", "wagtailusers.UserProfile.avatar"}


def test_the_sizes_are_those_of_the_design() -> None:
    assert MAX_IMAGE_BYTES == 10_485_760
    assert KINDS == {
        "avatar": KindSizes(512, 128, square=True),
        "organization_logo": KindSizes(800, 320),
        "organization_cover": KindSizes(1920, 960),
        "event_cover": KindSizes(1920, 960),
        "quiz_choice": KindSizes(1200, 600),
        "quiz_question": KindSizes(1920, 960),
    }
    assert set(KINDS) == set(ImageKind)


def test_no_image_field_is_forgotten() -> None:
    """The cleanup deletes what these fields do not name."""

    found = {
        f"{model._meta.label}.{field.name}"
        for model in apps.get_models()
        for field in model._meta.get_fields()
        if isinstance(field, models.ImageField)
    }
    assert found - NOT_OURS == set(IMAGE_FIELDS)


def test_the_holds_name_real_fields() -> None:
    for label, condition in HOLDS.items():
        model_label, field = label.rsplit(".", 1)
        model = apps.get_model(model_label)
        model._meta.get_field(field)
        str(model._default_manager.filter(**condition).query)
