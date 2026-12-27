"""Profile API exceptions."""

from __future__ import annotations

from apps.common.exceptions import Conflict

DATE_OF_BIRTH_LOCKED_CODE = "date_of_birth_locked"


def date_of_birth_locked() -> Conflict:
    """Build the 409 raised when a member tries to change their date of birth."""
    return Conflict(
        "Your date of birth can only be set once. Contact us if it is wrong.",
        code=DATE_OF_BIRTH_LOCKED_CODE,
    )
