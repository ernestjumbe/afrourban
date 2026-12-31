"""Using an upload in each of the five image fields (docs/features/image-uploads)."""

from __future__ import annotations

from collections.abc import Callable
import dataclasses
from dataclasses import dataclass
from typing import Any

import pytest
from django.core.files.storage import default_storage
from django.db.models import Model
from rest_framework.test import APIClient

from apps.events.tests.factories import EventFactory
from apps.images.models import ImageDeletion, ImageUpload
from apps.images.storage import small_image_name
from apps.images.tests.factories import ready_upload
from apps.organizations.tests.factories import OrganizationFactory
from apps.profiles.tests.factories import ProfileFactory
from apps.quizzes.tests.factories import QuestionFactory, TextChoiceFactory
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]


@dataclass
class Place:
    """An image field, and how the API changes and shows it."""

    kind: str
    other_kind: str
    user: Any
    row: Model
    field: str
    url: str
    read_url: str
    large: str
    small: str
    body_field: str = "upload_id"
    remove_body: dict[str, str | None] | None = None
    # What the API wants together with a new image.
    more_body: dict[str, str] = dataclasses.field(default_factory=dict)

    def attach(self, client: APIClient, upload_id: Any) -> Any:
        """Send the request that uses an upload."""

        method = client.post if self.remove_body is None else client.patch
        body = {self.body_field: str(upload_id), **self.more_body}
        return method(self.url, body, format="json")

    def remove(self, client: APIClient) -> Any:
        """Send the request that removes the image."""

        if self.remove_body is None:
            return client.delete(self.url)
        return client.patch(self.url, self.remove_body, format="json")

    def name(self) -> str:
        """Return the stored file name, or an empty text."""

        self.row.refresh_from_db()
        return getattr(self.row, self.field).name or ""


def _avatar() -> Place:
    profile = ProfileFactory.create()
    return Place(
        kind="avatar",
        other_kind="event_cover",
        user=profile.user,
        row=profile,
        field="avatar",
        url="/api/v1/profiles/me/avatar/",
        read_url="/api/v1/profiles/me/",
        large="avatar",
        small="avatar_small",
    )


def _branding(kind: str, field: str, path: str) -> Callable[[], Place]:
    def make() -> Place:
        business = OrganizationFactory.create(logo=None, cover_image=None)
        url = f"/api/v1/organizations/{business.pk}/"
        return Place(
            kind=kind,
            other_kind="avatar",
            user=business.owner,
            row=business,
            field=field,
            url=f"{url}{path}/",
            read_url=url,
            large=f"{field}_url",
            small=f"{field}_small_url",
        )

    return make


def _event_cover() -> Place:
    event = EventFactory.create(cover_image=None)
    url = f"/api/v1/events/{event.pk}/"
    return Place(
        kind="event_cover",
        other_kind="organization_cover",
        user=event.owner,
        row=event,
        field="cover_image",
        url=f"{url}cover/",
        read_url=url,
        large="cover_image_url",
        small="cover_image_small_url",
    )


def _choice() -> Place:
    choice = TextChoiceFactory.create(question=QuestionFactory.create(is_active=False))
    question_url = f"/api/v1/admin/quizzes/questions/{choice.question_id}/"
    return Place(
        kind="quiz_choice",
        other_kind="avatar",
        user=StaffUserFactory.create(is_superuser=True),
        row=choice,
        field="image",
        url=f"{question_url}choices/{choice.pk}/",
        read_url=question_url,
        large="image_url",
        small="image_small_url",
        body_field="image_upload_id",
        remove_body={"text": "Words"},
    )


def _question() -> Place:
    question = TextChoiceFactory.create().question
    url = f"/api/v1/admin/quizzes/questions/{question.pk}/"
    return Place(
        kind="quiz_question",
        other_kind="quiz_choice",
        user=StaffUserFactory.create(is_superuser=True),
        row=question,
        field="image",
        url=url,
        read_url=url,
        large="image_url",
        small="image_small_url",
        body_field="image_upload_id",
        remove_body={"image_upload_id": None},
        more_body={"image_description": "A tower"},
    )


@pytest.fixture(
    params=[
        pytest.param(_avatar, id="avatar"),
        pytest.param(_branding("organization_logo", "logo", "logo"), id="logo"),
        pytest.param(
            _branding("organization_cover", "cover_image", "cover"), id="business-cover"
        ),
        pytest.param(_event_cover, id="event-cover"),
        pytest.param(_choice, id="quiz-choice"),
        pytest.param(_question, id="quiz-question"),
    ]
)
def place(request: pytest.FixtureRequest) -> Place:
    return request.param()


@pytest.fixture
def client(place: Place) -> APIClient:
    client = APIClient()
    client.force_authenticate(place.user)
    return client


def _shown(place: Place, client: APIClient) -> dict[str, Any]:
    body = client.get(place.read_url).json()
    return body["choices"][0] if place.kind == "quiz_choice" else body


def test_attach_replace_and_remove(place: Place, client: APIClient) -> None:
    first = ready_upload(owner=place.user, kind=place.kind)
    assert place.attach(client, first.pk).status_code == 200
    assert place.name() == first.file_name
    first.refresh_from_db()
    assert first.status == "used"

    shown = _shown(place, client)
    small_name = small_image_name(first.file_name)
    assert small_name
    assert shown[place.large] == f"http://testserver/media/{first.file_name}"
    assert shown[place.small] == f"http://testserver/media/{small_name}"

    second = ready_upload(owner=place.user, kind=place.kind)
    assert place.attach(client, second.pk).status_code == 200
    assert place.name() == second.file_name
    assert place.remove(client).status_code in (200, 204)
    assert place.name() == ""
    shown = _shown(place, client)
    assert (shown[place.large], shown[place.small]) == (None, None)

    rows = ImageDeletion.objects.order_by("pk").values_list("file_name", "reason")
    assert list(rows) == [
        (first.file_name, "replaced"),
        (second.file_name, "removed"),
    ]
    # Both wait for the cleanup.
    assert default_storage.exists(first.file_name)
    assert default_storage.exists(second.file_name)


def test_uploads_that_cannot_be_used(place: Place, client: APIClient) -> None:
    before = place.name()
    for upload, status, code in (
        (
            ready_upload(owner=UserFactory.create(), kind=place.kind),
            400,
            "upload_not_usable",
        ),
        (
            ready_upload(owner=place.user, kind=place.other_kind),
            400,
            "upload_not_usable",
        ),
        (
            ready_upload(owner=place.user, kind=place.kind, status="used"),
            400,
            "upload_not_usable",
        ),
        (
            ready_upload(owner=place.user, kind=place.kind, status="failed"),
            400,
            "upload_not_usable",
        ),
        (
            ready_upload(owner=place.user, kind=place.kind, status="processing"),
            409,
            "upload_not_ready",
        ),
    ):
        response = place.attach(client, upload.pk)
        assert (response.status_code, response.json().get("code")) == (status, code)
        state = upload.status
        upload.refresh_from_db()
        assert upload.status == state
    assert place.name() == before
    assert place.attach(client, "no-id").status_code == 400


def test_who_may_not_change_the_image(place: Place) -> None:
    if place.kind == "avatar":
        pytest.skip("Everybody changes only their own picture.")
    stranger = UserFactory.create()
    upload = ready_upload(owner=stranger, kind=place.kind)
    client = APIClient()
    client.force_authenticate(stranger)

    assert place.attach(client, upload.pk).status_code == 403
    assert place.remove(client).status_code == 403

    # The upload can still be used where the person may.
    assert ImageUpload.objects.get(pk=upload.pk).status == "ready"
    assert not place.name()


def test_an_older_image_has_no_small_address(place: Place, client: APIClient) -> None:
    fields: dict[str, Any] = {place.field: "older/photo.png"}
    if place.kind == "quiz_choice":
        fields["text"] = None
    if place.kind == "quiz_question":
        fields["image_description"] = "A tower"
    type(place.row)._base_manager.filter(pk=place.row.pk).update(**fields)

    shown = _shown(place, client)

    assert shown[place.large] == "http://testserver/media/older/photo.png"
    assert shown[place.small] is None
