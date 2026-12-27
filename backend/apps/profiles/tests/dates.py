"""A fixed "today" for tests of age rules."""

from __future__ import annotations

from datetime import date

import pytest


def freeze_today(monkeypatch: pytest.MonkeyPatch, today: date) -> None:
    """Make every age rule in the profiles app believe that it is `today`."""

    class FrozenDate(date):
        @classmethod
        def today(cls) -> date:  # type: ignore[override]
            return today

    for module in ("age", "models", "selectors", "serializers"):
        monkeypatch.setattr(f"apps.profiles.{module}.date", FrozenDate)
