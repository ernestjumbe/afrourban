"""Staff tag API tests (FR-1..FR-3)."""

from __future__ import annotations

from typing import cast

import pytest
from django.contrib.auth.models import Permission
from rest_framework.test import APIClient

from apps.quizzes.models import Question, Quiz, Tag
from apps.quizzes.services import default_topic_get
from apps.quizzes.tests.factories import (
    PeriodFactory,
    QuestionFactory,
    QuizFactory,
    TagFactory,
    TopicFactory,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("no_tags")]

LIST_URL = "/api/v1/admin/quizzes/tags/"


def _detail_url(tag_id: int) -> str:
    return f"/api/v1/admin/quizzes/tags/{tag_id}/"


def _staff_client(*codenames: str) -> APIClient:
    staff = cast(CustomUser, StaffUserFactory())
    for codename in codenames:
        staff.user_permissions.add(
            Permission.objects.get(content_type__app_label="quizzes", codename=codename)
        )
    # Re-fetch to clear the cached permissions.
    user = CustomUser.objects.get(pk=staff.pk)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _superuser_client() -> APIClient:
    user = StaffUserFactory(is_superuser=True)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


# Access


def test_anonymous_request_is_rejected():
    assert APIClient().get(LIST_URL).status_code == 401


def test_non_staff_user_is_forbidden():
    client = APIClient()
    client.force_authenticate(user=UserFactory())

    assert client.get(LIST_URL).status_code == 403


def test_staff_without_model_permission_is_forbidden():
    assert _staff_client().get(LIST_URL).status_code == 403
    assert _staff_client("view_tag").post(LIST_URL, {"name": "X"}).status_code == 403


# List


def test_list_returns_pagination_envelope_ordered_by_name():
    TagFactory(name="Zulu", slug="zulu")
    TagFactory(name="Alpha", slug="alpha")

    response = _staff_client("view_tag").get(LIST_URL)

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"count", "next", "previous", "results"}
    assert data["count"] == 2
    assert data["next"] is None
    assert data["previous"] is None
    assert [item["name"] for item in data["results"]] == ["Alpha", "Zulu"]
    assert set(data["results"][0]) == {
        "id",
        "name",
        "slug",
        "kind",
        "colour",
        "position",
        "is_default",
        "created_at",
        "updated_at",
    }


def test_list_search_filters_by_name_case_insensitively():
    TagFactory(name="West African Music", slug="west-african-music")
    TagFactory(name="Food", slug="food")

    response = _staff_client("view_tag").get(LIST_URL, {"search": "MUSIC"})

    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 1
    assert data["results"][0]["slug"] == "west-african-music"


def test_list_paginates_with_next_and_previous_links():
    for index in range(3):
        TagFactory(name=f"Tag {index}", slug=f"tag-{index}")
    client = _staff_client("view_tag")

    first = client.get(LIST_URL, {"page": 1, "page_size": 2}).json()
    second = client.get(LIST_URL, {"page": 2, "page_size": 2}).json()

    assert first["count"] == 3
    assert [item["name"] for item in first["results"]] == ["Tag 0", "Tag 1"]
    assert first["previous"] is None
    assert "page=2" in first["next"]
    assert "page_size=2" in first["next"]
    assert [item["name"] for item in second["results"]] == ["Tag 2"]
    assert second["next"] is None
    assert "page=1" in second["previous"]


def test_list_caps_page_size_at_100():
    TagFactory.create_batch(101)

    response = _staff_client("view_tag").get(LIST_URL, {"page_size": 500})

    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 101
    assert len(data["results"]) == 100
    assert "page_size=100" in data["next"]


def test_list_rejects_invalid_page():
    response = _staff_client("view_tag").get(LIST_URL, {"page": 0})

    assert response.status_code == 400


# Create


def test_create_returns_201_with_generated_slug():
    response = _staff_client("add_tag").post(
        LIST_URL, {"name": "  West African Music  "}, format="json"
    )

    assert response.status_code == 201
    data = response.json()
    assert (data["kind"], data["colour"], data["position"]) == ("other", "", 0)
    assert data["is_default"] is False
    assert data["name"] == "West African Music"
    assert data["slug"] == "west-african-music"
    assert Tag.objects.get(pk=data["id"]).slug == "west-african-music"


def test_superuser_can_create_without_explicit_permission():
    response = _superuser_client().post(LIST_URL, {"name": "Food"}, format="json")

    assert response.status_code == 201


def test_create_duplicate_slug_returns_problem_details():
    TagFactory(name="Food & Drink", slug="food-drink")

    response = _staff_client("add_tag").post(
        LIST_URL, {"name": "food drink"}, format="json"
    )

    assert response.status_code == 400
    data = response.json()
    assert data["status"] == 400
    assert data["title"]
    assert data["detail"]
    assert "name" in data["errors"]
    assert Tag.objects.count() == 1


@pytest.mark.parametrize("payload", [{"name": ""}, {"name": "   "}, {}])
def test_create_blank_or_missing_name_returns_400(payload):
    response = _staff_client("add_tag").post(LIST_URL, payload, format="json")

    assert response.status_code == 400
    assert response.json()["status"] == 400
    assert Tag.objects.count() == 0


# Rename


def test_patch_renames_tag_and_regenerates_slug():
    tag = TagFactory(name="Old", slug="old")

    response = _staff_client("change_tag").patch(
        _detail_url(tag.pk), {"name": "New Name"}, format="json"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == tag.pk
    assert data["name"] == "New Name"
    assert data["slug"] == "new-name"
    tag.refresh_from_db()
    assert (tag.name, tag.slug) == ("New Name", "new-name")


def test_patch_duplicate_slug_returns_400_and_keeps_tag():
    TagFactory(name="Taken", slug="taken")
    tag = TagFactory(name="Mine", slug="mine")

    response = _staff_client("change_tag").patch(
        _detail_url(tag.pk), {"name": "Taken"}, format="json"
    )

    assert response.status_code == 400
    assert response.json()["status"] == 400
    assert "name" in response.json()["errors"]
    tag.refresh_from_db()
    assert tag.slug == "mine"


def test_patch_to_same_name_is_allowed():
    tag = TagFactory(name="Same", slug="same")

    response = _staff_client("change_tag").patch(
        _detail_url(tag.pk), {"name": "Same"}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["slug"] == "same"


def test_patch_blank_name_returns_400():
    tag = TagFactory(name="Keep", slug="keep")

    response = _staff_client("change_tag").patch(
        _detail_url(tag.pk), {"name": "  "}, format="json"
    )

    assert response.status_code == 400
    tag.refresh_from_db()
    assert tag.name == "Keep"


def test_patch_requires_change_permission():
    tag = TagFactory()

    response = _staff_client("view_tag", "add_tag").patch(
        _detail_url(tag.pk), {"name": "Other"}, format="json"
    )

    assert response.status_code == 403


# Missing tag


def test_patch_missing_tag_returns_404():
    response = _staff_client("change_tag").patch(
        _detail_url(999999), {"name": "Ghost"}, format="json"
    )

    assert response.status_code == 404
    assert response.json()["status"] == 404


def test_delete_missing_tag_returns_404():
    response = _staff_client("delete_tag").delete(_detail_url(999999))

    assert response.status_code == 404
    assert response.json()["status"] == 404


# Delete


def test_delete_removes_tag_from_quizzes_and_questions_but_keeps_them():
    tag = TagFactory(name="Doomed", slug="doomed")
    other = TagFactory(name="Other", slug="other")
    quiz = QuizFactory()
    question = QuestionFactory()
    quiz.tags.set([tag, other])
    question.tags.set([tag, other])

    response = _staff_client("delete_tag").delete(_detail_url(tag.pk))

    assert response.status_code == 204
    assert not Tag.objects.filter(pk=tag.pk).exists()
    assert Quiz.objects.filter(pk=quiz.pk).exists()
    assert Question.objects.filter(pk=question.pk).exists()
    assert list(quiz.tags.all()) == [other]
    assert list(question.tags.all()) == [other]


def test_delete_requires_delete_permission():
    tag = TagFactory()

    response = _staff_client("change_tag").delete(_detail_url(tag.pk))

    assert response.status_code == 403
    assert Tag.objects.filter(pk=tag.pk).exists()


# Kinds, colours and the default topic


def test_create_and_patch_accept_kind_colour_and_position():
    client = _superuser_client()

    created = client.post(
        LIST_URL, {"name": "Sport", "kind": "topic", "colour": "style"}, format="json"
    )
    assert created.status_code == 201
    assert (created.json()["kind"], created.json()["colour"]) == ("topic", "style")

    url = _detail_url(created.json()["id"])
    changed = client.patch(url, {"kind": "period", "position": 5}, format="json")
    assert changed.status_code == 200
    data = changed.json()
    assert (data["name"], data["slug"]) == ("Sport", "sport")
    assert (data["kind"], data["colour"], data["position"]) == ("period", "", 5)


def test_an_empty_patch_changes_nothing():
    tag = TopicFactory(name="Food", slug="food", colour="food")

    response = _staff_client("change_tag").patch(
        _detail_url(tag.pk), {}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["colour"] == "food"


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"kind": "place"}, "kind"),
        ({"colour": "purple"}, "colour"),
        ({"colour": "music"}, "colour"),
        ({"position": -1}, "position"),
    ],
)
def test_wrong_kinds_colours_and_positions_are_refused(payload, field):
    tag = TagFactory()

    response = _staff_client("change_tag").patch(
        _detail_url(tag.pk), payload, format="json"
    )

    assert response.status_code == 400
    assert field in response.json()["errors"]


def test_the_default_topic_can_be_renamed_but_not_deleted_or_changed():
    client = _superuser_client()
    url = _detail_url(default_topic_get().pk)

    for response in (
        client.delete(url),
        client.patch(url, {"kind": "other"}, format="json"),
    ):
        assert response.status_code == 409
        assert response.json()["code"] == "default_topic"

    renamed = client.patch(
        url, {"name": "Everything", "kind": "topic"}, format="json"
    )
    assert renamed.status_code == 200
    assert (renamed.json()["name"], renamed.json()["is_default"]) == (
        "Everything",
        True,
    )


def test_list_filters_by_kind():
    TagFactory()
    TopicFactory()
    period = PeriodFactory()
    client = _staff_client("view_tag")

    data = client.get(LIST_URL, {"kind": "period"}).json()

    assert [item["id"] for item in data["results"]] == [period.pk]
    assert client.get(LIST_URL, {"kind": "place"}).status_code == 400
