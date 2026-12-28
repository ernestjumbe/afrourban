"""Fixtures for every backend test."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest


@pytest.fixture
def admin_user(db: None, django_user_model: Any) -> Any:
    """Replace the pytest-django fixture, which creates its user without a username."""
    return django_user_model.objects.create_superuser(
        email="admin@example.com", password="password", username="admin"
    )


@pytest.fixture
def image_folders(settings: Any, tmp_path: Path) -> Path:
    """Keep public files in ``media`` and originals in ``incoming`` below this folder."""

    settings.MEDIA_ROOT = tmp_path / "media"
    settings.STORAGES = {
        **settings.STORAGES,
        "incoming_images": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": tmp_path / "incoming", "allow_overwrite": True},
        },
    }
    return tmp_path
