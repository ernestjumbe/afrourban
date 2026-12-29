"""Shared fixtures of the quiz tests."""

from __future__ import annotations

from typing import Any

import pytest

from apps.quizzes.models import Tag


@pytest.fixture
def no_tags(db: Any) -> None:
    """Remove "General" and the periods, which a migration adds to every database."""

    Tag.objects.all().delete()
