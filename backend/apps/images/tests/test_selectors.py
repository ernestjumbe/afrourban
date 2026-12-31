"""Whether an image is used or held (FR-23, FR-28), and its small address (FR-19)."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from django.utils import timezone
from wagtail.images.models import Image

from apps.events.tests.factories import EventFactory
from apps.images.kinds import IMAGE_FIELDS
from apps.images.selectors import image_is_held, image_is_used, small_image_url
from apps.images.storage import image_name_new
from apps.members.models import ProfileReport
from apps.organizations.tests.factories import OrganizationFactory
from apps.profiles.models import Profile
from apps.profiles.tests.factories import ProfileFactory
from apps.quizzes.models import Choice
from apps.quizzes.tests.factories import QuestionFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

NAME = image_name_new(kind="avatar")

USES: dict[str, Callable[[], object]] = {
    "profiles.Profile.avatar": lambda: ProfileFactory.create(avatar=NAME),
    "organizations.Organization.logo": lambda: OrganizationFactory.create(logo=NAME),
    "organizations.Organization.cover_image": lambda: OrganizationFactory.create(
        cover_image=NAME
    ),
    "events.Event.cover_image": lambda: EventFactory.create(cover_image=NAME),
    "quizzes.Choice.image": lambda: Choice.objects.create(
        question=QuestionFactory.create(), image=NAME
    ),
    "quizzes.Question.image": lambda: QuestionFactory.create(
        image=NAME, image_description="A tower"
    ),
    "wagtailimages.Image.file": lambda: Image.objects.create(
        title="x", file=NAME, width=1, height=1
    ),
}


def test_every_field_is_tested() -> None:
    assert set(USES) == set(IMAGE_FIELDS)


@pytest.mark.parametrize("label", list(USES))
def test_an_image_in_any_field_is_used(label: str) -> None:
    assert not image_is_used(name=NAME)
    USES[label]()
    assert image_is_used(name=NAME)
    assert not image_is_used(name=image_name_new(kind="avatar"))


def test_only_an_open_report_holds_a_picture() -> None:
    report = ProfileReport.objects.create(
        reported_user=UserFactory.create(), reason="other", reported_avatar=NAME
    )
    assert image_is_held(name=NAME)
    assert not image_is_held(name=image_name_new(kind="avatar"))
    assert not image_is_used(name=NAME)

    report.handled_at = timezone.now()
    report.save()
    assert not image_is_held(name=NAME)


def test_the_small_address() -> None:
    small = NAME.replace("-large", "-small")
    assert small_image_url(file=Profile(avatar=NAME).avatar) == f"/media/{small}"
    assert small_image_url(file=Profile(avatar="avatars/a.png").avatar) is None
    assert small_image_url(file=Profile().avatar) is None
    assert small_image_url(file=None) is None
