"""Registration/login guards and email rendering for account deletion."""

from __future__ import annotations

from datetime import date, datetime, timezone as dt_timezone

import pytest
from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.users.services import account_deletion_request, user_create
from apps.users.tests.factories import AccountDeletionRequestFactory, UserFactory

pytestmark = pytest.mark.django_db
User = get_user_model()

PASSWORD = "TestPass123!"
ADULT = date(1990, 1, 1)


def _verified_member():  # type: ignore[no-untyped-def]
    user = UserFactory(is_email_verified=True)
    user.save()
    return user


def test_user_create_refuses_email_of_pending_unverified_account():
    pending_user = UserFactory(is_email_verified=False, is_active=False)
    AccountDeletionRequestFactory(user=pending_user, initiator="admin")

    with pytest.raises(ValidationError) as exc_info:
        user_create(
            email=pending_user.email.upper(),
            password=PASSWORD,
            username="fresh_name",
            date_of_birth=ADULT,
        )

    assert "email" in exc_info.value.detail
    assert User.objects.filter(pk=pending_user.pk).exists()


def test_user_create_still_supersedes_unverified_account_without_request():
    old_user = UserFactory(is_email_verified=False)

    new_user = user_create(
        email=old_user.email,
        password=PASSWORD,
        username="fresh_name",
        date_of_birth=ADULT,
    )

    assert not User.objects.filter(pk=old_user.pk).exists()
    assert new_user.email == old_user.email


def test_register_api_rejects_email_of_pending_account():
    user = _verified_member()
    account_deletion_request(user=user, requested_by=user, password=PASSWORD)

    response = APIClient().post(
        "/api/v1/auth/register/",
        {
            "email": user.email,
            "password": PASSWORD,
            "password_confirm": PASSWORD,
            "username": "fresh_name",
        },
        format="json",
    )

    assert response.status_code == 400
    assert User.objects.filter(pk=user.pk).exists()


def test_login_for_pending_account_returns_generic_error():
    user = _verified_member()
    account_deletion_request(user=user, requested_by=user, password=PASSWORD)

    response = APIClient().post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": PASSWORD},
        format="json",
    )

    assert response.status_code == 401
    body = response.content.decode().lower()
    assert "delet" not in body
    assert "no active account" in body


def test_requested_email_templates_render_cancel_url_and_date():
    user = UserFactory(username="ama_k")
    context = {
        "user": user,
        "site_name": "AfroUrban",
        "base_url": "https://afrourban.test",
        "cancel_url": "https://afrourban.test/account-deletion/cancel?token=abc123",
        "scheduled_purge_at": datetime(2027, 1, 12, 9, 0, tzinfo=dt_timezone.utc),
        "grace_days": 30,
    }

    for template in ("txt", "html"):
        rendered = render_to_string(
            f"users/emails/account_deletion_requested.{template}", context
        )
        assert "https://afrourban.test/account-deletion/cancel?token=abc123" in rendered
        assert "12 January 2027" in rendered
        assert "ama_k" in rendered
        assert user.email not in rendered


def test_cancelled_email_templates_render_login_link():
    user = UserFactory(username="ama_k")
    context = {
        "user": user,
        "site_name": "AfroUrban",
        "base_url": "https://afrourban.test",
        "login_url": "https://afrourban.test/login",
    }

    for template in ("txt", "html"):
        rendered = render_to_string(
            f"users/emails/account_deletion_cancelled.{template}", context
        )
        assert "https://afrourban.test/login" in rendered
        assert "ama_k" in rendered
