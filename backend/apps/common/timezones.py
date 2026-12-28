"""The time zones that the site accepts."""

from __future__ import annotations

from functools import lru_cache
from zoneinfo import available_timezones

DEFAULT_TIMEZONE = "UTC"
TIMEZONE_MAX_LENGTH = 64

# In the system's list, but not places, and unknown to browsers.
_NOT_ZONES = frozenset({"Factory", "localtime"})


@lru_cache(maxsize=1)
def known_timezones() -> frozenset[str]:
    """Return the IANA names, like `Africa/Lagos`.

    Compare with this list instead of opening the zone: some systems find a zone in
    any letter case, and browsers do not accept every name that they find.
    """

    return frozenset(available_timezones()) - _NOT_ZONES


def timezone_choices() -> list[tuple[str, str]]:
    """Return every name for a form, from A to Z."""

    return [(name, name) for name in sorted(known_timezones())]
