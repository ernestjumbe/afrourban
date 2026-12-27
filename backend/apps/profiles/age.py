"""Age limits, in one place.

Dates are compared, not ages, so that the same rule works in Python and in a query.
"""

from __future__ import annotations

from datetime import date

MINIMUM_AGE = 13
ADULT_AGE = 18

UNDER_MINIMUM_AGE_MESSAGE = (
    f"You must be at least {MINIMUM_AGE} to have an account."
)


def latest_birth_date(age: int, today: date) -> date:
    """Return the latest date of birth of someone who is `age` years old today.

    On 29 February the same day may not exist `age` years earlier. The answer is then
    28 February: whoever was born on 1 March has their birthday tomorrow.
    """
    try:
        return today.replace(year=today.year - age)
    except ValueError:
        return date(today.year - age, 2, 28)


def is_under(age: int, date_of_birth: date, today: date | None = None) -> bool:
    """Return whether someone born on this date is younger than `age`."""
    return date_of_birth > latest_birth_date(age, today or date.today())
