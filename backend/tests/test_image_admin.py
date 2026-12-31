"""Replacing images in Django admin: each form gives the model a finished image."""

from __future__ import annotations

from typing import Any

import pytest
from django.contrib import admin
from django.core.cache import cache
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.events.models import Event
from apps.events.tests.factories import EventBookmarkFactory, EventFactory
from apps.images.forms import ProcessedImageField
from apps.images.kinds import IMAGE_FIELDS
from apps.images.models import ImageDeletion
from apps.images.selectors import field_split
from apps.images.tests.factories import image_file, stored_image
from apps.notifications.models import Notification
from apps.organizations.tests.factories import OrganizationFactory
from apps.places.tests.factories import make_place
from apps.profiles.tests.factories import ProfileFactory
from apps.quizzes.models import Choice
from apps.quizzes.tests.factories import QuestionFactory, make_image_question

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("image_folders")]


@pytest.fixture(autouse=True)
def _free_lock() -> None:
    cache.clear()


def _form_data(page: Any) -> dict[str, Any]:
    """Return what the browser would send back for an unchanged admin page."""

    data: dict[str, Any] = {}
    context = page.context
    forms = [context["adminform"].form]
    for inline in context["inline_admin_formsets"]:
        forms += [inline.formset.management_form, *inline.formset.forms]
    for form in forms:
        for bound in form:
            widget = bound.field.widget
            if isinstance(bound.field, ProcessedImageField):
                continue
            # A related field's own widget is inside the one with the admin's links.
            widget = getattr(widget, "widget", widget)
            value = widget.get_context(bound.html_name, bound.value(), {})["widget"]
            if "subwidgets" in value:
                for part in value["subwidgets"]:
                    data[part["name"]] = part["value"]
            elif isinstance(value["value"], list):
                data[bound.html_name] = value["value"]
            elif value.get("type") == "checkbox":
                if value["attrs"].get("checked"):
                    data[bound.html_name] = "on"
            else:
                data[bound.html_name] = value["value"]
    return {
        name: value for name, value in data.items() if value not in (None, [], [""])
    }


@pytest.mark.parametrize(
    ("factory", "field", "kind"),
    [
        (ProfileFactory, "avatar", "avatar"),
        (OrganizationFactory, "logo", "organization_logo"),
        (OrganizationFactory, "cover_image", "organization_cover"),
        (EventFactory, "cover_image", "event_cover"),
    ],
)
def test_staff_replace_an_image(
    admin_client: Client, factory: Any, field: str, kind: str
) -> None:
    old = stored_image(kind=kind)
    # The form shows whole seconds only. Dropping microseconds would be news.
    whole = timezone.now().replace(microsecond=0)
    times = {"start_at": whole} if factory is EventFactory else {}
    row = factory.create(**{field: old}, **times)
    if isinstance(row, Event):
        EventBookmarkFactory.create(event=row)
    url = reverse(
        f"admin:{row._meta.app_label}_{row._meta.model_name}_change", args=[row.pk]
    )
    make_place("Copenhagen", "DK")
    data = _form_data(admin_client.get(url))

    response = admin_client.post(url, {**data, field: image_file()})

    assert response.status_code == 302, response.context["errors"]
    row.refresh_from_db()
    new = getattr(row, field).name
    assert new != old and new.endswith("-large.webp")
    assert ImageDeletion.objects.get().file_name == old
    assert not Notification.objects.exists()


def test_a_new_choice_can_have_only_a_picture(admin_client: Client) -> None:
    question = QuestionFactory.create(is_active=False)
    url = reverse("admin:quizzes_question_change", args=[question.pk])
    data = _form_data(admin_client.get(url))

    refused = admin_client.post(
        url, {**data, "choices-0-image": image_file(content_type="image/gif")}
    )
    assert "Use a JPEG, PNG or WebP image." in refused.content.decode()
    assert not Choice.objects.exists()

    response = admin_client.post(url, {**data, "choices-0-image": image_file()})

    assert response.status_code == 302
    choice = Choice.objects.get()
    assert (choice.text, choice.image.name.endswith("-large.webp")) == (None, True)


def test_staff_add_replace_and_clear_the_image_of_a_question(
    admin_client: Client,
) -> None:
    question = QuestionFactory.create()
    url = reverse("admin:quizzes_question_change", args=[question.pk])
    data = _form_data(admin_client.get(url))

    refused = admin_client.post(url, {**data, "image": image_file()})
    assert "Describe the image." in refused.content.decode()
    question.refresh_from_db()
    assert not question.image

    refused = admin_client.post(url, {**data, "image_credit": "Photo: Ama"})
    assert "Add an image, or leave this empty." in refused.content.decode()

    # A picture answer on the same page keeps working.
    texts = {"image_description": "A tower", "image_credit": "Photo: Ama"}
    response = admin_client.post(
        url,
        {**data, **texts, "image": image_file(), "choices-0-image": image_file()},
    )
    assert response.status_code == 302, response.context["errors"]
    question.refresh_from_db()
    first = question.image.name
    assert first.startswith("images/quiz_question/")
    assert question.choices.get().image

    data = _form_data(admin_client.get(url))
    response = admin_client.post(url, {**data, "image": image_file()})
    assert response.status_code == 302, response.context["errors"]
    question.refresh_from_db()
    assert question.image.name != first
    assert question.image_description == "A tower"

    data = _form_data(admin_client.get(url))
    response = admin_client.post(url, {**data, "image-clear": "on"})
    assert response.status_code == 302, response.context["errors"]
    question.refresh_from_db()
    assert not question.image
    assert (question.image_description, question.image_credit) == (None, None)


def test_the_list_of_questions_says_which_have_an_image(admin_client: Client) -> None:
    QuestionFactory.create()
    make_image_question()
    page = admin_client.get(reverse("admin:quizzes_question_changelist")).content
    column = [part[:80] for part in page.split(b'class="field-has_image"')[1:]]
    assert [b"icon-yes" in cell for cell in column] == [True, False]


def test_no_admin_form_takes_an_image_past_the_worker(rf: Any, admin_user: Any) -> None:
    request = rf.get("/")
    request.user = admin_user
    wanted = {
        field_split(label) for label, kind in IMAGE_FIELDS.items() if kind is not None
    }
    found = set()
    for model_admin in admin.site._registry.values():
        forms = [(model_admin.model, model_admin.get_form(request))]
        forms += [
            (inline.model, inline.get_formset(request).form)
            for inline in model_admin.get_inline_instances(request)
        ]
        for model, form in forms:
            for model_, field in wanted:
                if model is model_ and field in form.base_fields:
                    assert isinstance(form.base_fields[field], ProcessedImageField)
                    found.add((model, field))
    assert found == wanted
