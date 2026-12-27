"""Tests for the DEBUG-only create_test_user management command."""

from __future__ import annotations

import io
import json
from datetime import date

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.users.models import CustomUser

pytestmark = pytest.mark.django_db


def _run(monkeypatch, stdin: str, **options) -> str:
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    out = io.StringIO()
    call_command("create_test_user", stdout=out, **options)
    return out.getvalue()


@override_settings(DEBUG=True)
def test_creates_verified_user_with_profile(monkeypatch):
    output = _run(monkeypatch, "Str0ng-pass!\n", email="e2e@example.test", username="e2e_user")

    user = CustomUser.objects.get(email="e2e@example.test")
    assert json.loads(output) == {"id": user.pk, "email": "e2e@example.test", "username": "e2e_user"}
    assert user.is_email_verified
    assert user.check_password("Str0ng-pass!")
    assert user.profile.age >= 18


@override_settings(DEBUG=True)
def test_takes_a_date_of_birth(monkeypatch):
    _run(
        monkeypatch,
        "Str0ng-pass!\n",
        email="e2e@example.test",
        username="e2e_user",
        date_of_birth=date(2000, 2, 29),
    )

    user = CustomUser.objects.get(email="e2e@example.test")
    assert user.profile.date_of_birth == date(2000, 2, 29)


@override_settings(DEBUG=False)
def test_refuses_without_debug(monkeypatch):
    with pytest.raises(CommandError, match="DEBUG"):
        _run(monkeypatch, "Str0ng-pass!\n", email="e2e@example.test", username="e2e_user")

    assert not CustomUser.objects.filter(email="e2e@example.test").exists()


@override_settings(DEBUG=True)
def test_requires_password_on_stdin(monkeypatch):
    with pytest.raises(CommandError, match="password"):
        _run(monkeypatch, "", email="e2e@example.test", username="e2e_user")
