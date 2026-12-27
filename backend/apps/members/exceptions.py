"""API errors of the members app."""

from __future__ import annotations

from rest_framework.exceptions import ValidationError

from apps.common.exceptions import Conflict


def no_member_profile() -> Conflict:
    """The person acting has no profile page, as staff have none (FR-4)."""

    return Conflict("This account has no member profile.", code="no_member_profile")


def private_until_18() -> Conflict:
    """The profile stays private because of age, or an unknown one (FR-57)."""

    return Conflict(
        "Your profile is private until you are 18.", code="private_until_18"
    )


def cannot_do_to_self(action: str) -> ValidationError:
    """The person acting named themselves."""

    return ValidationError(
        f"You cannot {action} yourself.", code=f"cannot_{action}_self"
    )
