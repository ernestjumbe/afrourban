"""Tests for the words that staff see in the admin."""

from __future__ import annotations

import pytest
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_start_page_calls_the_app_brand_spaces(admin_client: Client) -> None:
    response = admin_client.get(reverse("admin:index"))

    app = next(
        app
        for app in response.context["app_list"]
        if app["app_label"] == "organizations"
    )
    assert app["name"] == "Brand Spaces"
    assert [model["name"] for model in app["models"]] == ["Brand Spaces"]


def test_add_page_uses_the_new_name(admin_client: Client) -> None:
    response = admin_client.get(reverse("admin:organizations_organization_add"))

    assert response.context["title"] == "Add Brand Space"
    form = response.context["adminform"].form
    assert form["organization_type"].label == "Type"
    assert "organization" not in " ".join(
        str(field.help_text) for field in form
    ).lower()
