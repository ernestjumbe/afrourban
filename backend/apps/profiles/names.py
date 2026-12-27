"""The name that other people see."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apps.users.models import CustomUser


def _public_name(value: str) -> str | None:
    """Return the trimmed name, or ``None`` if it is empty or an email address."""

    name = value.strip()
    return name if name and "@" not in name else None


def member_name(user: CustomUser) -> str | None:
    """Return the display name, else the username. Never an email address.

    ``None`` means that neither can be shown. Games then use the seat number.
    """

    profile = getattr(user, "profile", None)
    display_name = _public_name(profile.display_name) if profile is not None else None
    return display_name or _public_name(user.username)
