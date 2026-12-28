"""Between the clock at an event and the exact moment that is stored."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from rest_framework.exceptions import ValidationError

from apps.common.timezones import DEFAULT_TIMEZONE, known_timezones

UNKNOWN_TIMEZONE_ERROR = "We do not know this time zone. Use a name like Africa/Lagos."
SKIPPED_TIME_ERROR = "This time does not exist on that day."


def timezone_get(*, name: str) -> ZoneInfo:
    """Return the time zone, or raise a validation error. Empty means UTC."""

    name = name or DEFAULT_TIMEZONE
    if name not in known_timezones():
        raise ValidationError({"timezone": [UNKNOWN_TIMEZONE_ERROR]})
    return ZoneInfo(name)


def local_to_instant(*, local: datetime, timezone: ZoneInfo) -> datetime:
    """Return the moment, in UTC, when the clock there shows this time.

    A time that occurs twice, when the clocks go back, means the first one. A time
    that is skipped, when they go forward, is a validation error.
    """

    try:
        instant = local.replace(tzinfo=timezone, fold=0).astimezone(UTC)
        shown = instant.astimezone(timezone).replace(tzinfo=None)
    except OverflowError as exc:  # The first and last day that Python knows.
        raise ValidationError([SKIPPED_TIME_ERROR]) from exc
    if shown != local.replace(fold=0):
        raise ValidationError([SKIPPED_TIME_ERROR])
    return instant


def local_days(
    *, start_at: datetime, end_at: datetime, timezone: ZoneInfo
) -> tuple[date, date]:
    """Return the first and the last day there. Ending at midnight adds no day."""

    def day(moment: datetime) -> date:
        try:
            return moment.astimezone(timezone).date()
        except OverflowError:  # The first and last day that Python knows.
            return moment.astimezone(UTC).date()

    return day(start_at), day(end_at - timedelta(microseconds=1))
