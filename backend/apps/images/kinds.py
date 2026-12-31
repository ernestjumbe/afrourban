"""The limits, the kinds and sizes of images, and the fields that hold them.

Fields are named by label (``app.Model.field``), so that this app never imports the apps
that use it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_CONTENT_TYPES = ("image/jpeg", "image/png", "image/webp")
IMAGE_HINT = "JPEG, PNG or WebP, up to 10 MB."

# Pixels need far more memory than the file has bytes. JPEGs can be decoded at a reduced
# size, the other two cannot (design 7.5).
MAX_JPEG_PIXELS = 50_000_000
MAX_OTHER_PIXELS = 25_000_000


class ImageKind(StrEnum):
    """What an image is for."""

    AVATAR = "avatar"
    ORGANIZATION_LOGO = "organization_logo"
    ORGANIZATION_COVER = "organization_cover"
    EVENT_COVER = "event_cover"
    QUIZ_CHOICE = "quiz_choice"
    QUIZ_QUESTION = "quiz_question"


KIND_CHOICES = [
    (ImageKind.AVATAR.value, "Profile picture"),
    (ImageKind.ORGANIZATION_LOGO.value, "Brand Space logo"),
    (ImageKind.ORGANIZATION_COVER.value, "Brand Space cover"),
    (ImageKind.EVENT_COVER.value, "Event cover"),
    (ImageKind.QUIZ_CHOICE.value, "Quiz picture"),
    (ImageKind.QUIZ_QUESTION.value, "Quiz question picture"),
]


# Only for staff who may change questions.
QUIZ_KINDS = frozenset({ImageKind.QUIZ_CHOICE, ImageKind.QUIZ_QUESTION})

# Not accepted from the site while events and Brand Spaces are switched off.
LISTING_KINDS = frozenset(
    {ImageKind.ORGANIZATION_LOGO, ImageKind.ORGANIZATION_COVER, ImageKind.EVENT_COVER}
)


class FailureCode(StrEnum):
    """Why an image was refused."""

    TOO_LARGE = "too_large"
    WRONG_TYPE = "wrong_type"
    TOO_MANY_PIXELS = "too_many_pixels"
    UNREADABLE = "unreadable"


FAILURE_MESSAGES: dict[str, str] = {
    FailureCode.TOO_LARGE: "Images must be 10 MB or smaller.",
    FailureCode.WRONG_TYPE: "Use a JPEG, PNG or WebP image.",
    FailureCode.TOO_MANY_PIXELS: (
        "This image has too many pixels. Use a smaller version."
    ),
    FailureCode.UNREADABLE: "We could not read this image. Try another one.",
}


@dataclass(frozen=True)
class KindSizes:
    """The longest side of the two stored files, in pixels."""

    large: int
    small: int
    # Cut to a centred square. Otherwise the whole image is kept.
    square: bool = False


KINDS: dict[str, KindSizes] = {
    ImageKind.AVATAR: KindSizes(large=512, small=128, square=True),
    ImageKind.ORGANIZATION_LOGO: KindSizes(large=800, small=320),
    ImageKind.ORGANIZATION_COVER: KindSizes(large=1920, small=960),
    ImageKind.EVENT_COVER: KindSizes(large=1920, small=960),
    ImageKind.QUIZ_CHOICE: KindSizes(large=1200, small=600),
    # Players can zoom in, so it is larger than the picture of a choice.
    ImageKind.QUIZ_QUESTION: KindSizes(large=1920, small=960),
}

# Every field that holds an image, with its kind. Wagtail makes its own smaller copies,
# so its images have none. A field missing here is not protected from the cleanup.
IMAGE_FIELDS: dict[str, ImageKind | None] = {
    "profiles.Profile.avatar": ImageKind.AVATAR,
    "organizations.Organization.logo": ImageKind.ORGANIZATION_LOGO,
    "organizations.Organization.cover_image": ImageKind.ORGANIZATION_COVER,
    "events.Event.cover_image": ImageKind.EVENT_COVER,
    "quizzes.Choice.image": ImageKind.QUIZ_CHOICE,
    "quizzes.Question.image": ImageKind.QUIZ_QUESTION,
    "wagtailimages.Image.file": None,
}

# Fields that name an image without using it, and when that name keeps the file: the
# picture in a profile report stays until staff handle the report.
HOLDS: dict[str, dict[str, Any]] = {
    "members.ProfileReport.reported_avatar": {"handled_at__isnull": True},
}
