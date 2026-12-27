"""Fixtures for every backend test."""

from __future__ import annotations

from typing import Any

import pytest


@pytest.fixture
def admin_user(db: None, django_user_model: Any) -> Any:
    """Replace the pytest-django fixture, which creates its user without a username."""
    return django_user_model.objects.create_superuser(
        email="admin@example.com", password="password", username="admin"
    )
