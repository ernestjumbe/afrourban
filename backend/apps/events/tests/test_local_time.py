"""The clock at an event and the stored moment (address search FR-25 and FR-29)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest
from rest_framework.exceptions import ValidationError

from apps.events.local_time import local_days, local_to_instant, timezone_get


def _utc(*parts: int) -> datetime:
    return datetime(*parts, tzinfo=UTC)  # type: ignore[arg-type, misc]


@pytest.mark.parametrize(
    ("zone", "local", "instant"),
    [
        ("Africa/Lagos", (2027, 1, 10, 18), (2027, 1, 10, 17)),
        ("Europe/London", (2027, 1, 10, 18), (2027, 1, 10, 18)),
        ("Europe/London", (2027, 7, 10, 18), (2027, 7, 10, 17)),
        ("Asia/Kathmandu", (2027, 1, 10, 18), (2027, 1, 10, 12, 15)),
        ("Pacific/Kiritimati", (2027, 1, 10, 8), (2027, 1, 9, 18)),
        ("Pacific/Pago_Pago", (2027, 1, 10, 18), (2027, 1, 11, 5)),
        # Twice, because the clocks go back at 02:00. The first is summer time.
        ("Europe/London", (2027, 10, 31, 1, 30), (2027, 10, 31, 0, 30)),
        ("UTC", (2027, 1, 10, 18), (2027, 1, 10, 18)),
    ],
)
def test_a_local_time_is_one_moment(
    zone: str, local: tuple[int, ...], instant: tuple[int, ...]
) -> None:
    clock = datetime(*local)  # type: ignore[arg-type, misc]

    assert local_to_instant(local=clock, timezone=ZoneInfo(zone)) == _utc(*instant)


@pytest.mark.parametrize(
    ("zone", "local"),
    [
        ("Europe/London", datetime(2027, 3, 28, 1, 30)),
        ("America/New_York", datetime(2027, 3, 14, 2, 0)),
        ("Asia/Tokyo", datetime.min),
        ("Pacific/Pago_Pago", datetime.max),
    ],
)
def test_a_time_that_does_not_exist_is_refused(zone: str, local: datetime) -> None:
    with pytest.raises(ValidationError) as error:
        local_to_instant(local=local, timezone=ZoneInfo(zone))

    assert "does not exist" in str(error.value.detail)


@pytest.mark.parametrize(
    ("zone", "start", "end", "days"),
    [
        # 23:30 to 01:00 in Lagos.
        ("Africa/Lagos", (2027, 1, 9, 22, 30), (2027, 1, 10, 0), (9, 10)),
        # Until midnight there, which is the next day in UTC.
        ("America/Los_Angeles", (2027, 1, 10, 4), (2027, 1, 10, 8), (9, 9)),
        ("UTC", (2027, 1, 9, 20), (2027, 1, 10), (9, 9)),
        ("Pacific/Kiritimati", (2027, 1, 9, 9), (2027, 1, 9, 11), (9, 10)),
        ("Pacific/Pago_Pago", (2027, 1, 10, 9), (2027, 1, 10, 12), (9, 10)),
    ],
)
def test_the_first_and_last_day_are_local(
    zone: str, start: tuple[int, ...], end: tuple[int, ...], days: tuple[int, int]
) -> None:
    assert local_days(
        start_at=_utc(*start), end_at=_utc(*end), timezone=ZoneInfo(zone)
    ) == (date(2027, 1, days[0]), date(2027, 1, days[1]))


def test_the_last_moment_that_python_knows_has_a_day() -> None:
    last = datetime.max.replace(tzinfo=UTC)

    assert local_days(
        start_at=last, end_at=last, timezone=ZoneInfo("Pacific/Kiritimati")
    ) == (date.max, date.max)


def test_time_zones_have_to_be_known() -> None:
    assert timezone_get(name="Africa/Lagos").key == "Africa/Lagos"
    assert timezone_get(name="").key == "UTC"
    for name in ("Mars/Base", "africa/lagos", "Africa", "../etc/passwd", "localtime"):
        with pytest.raises(ValidationError) as error:
            timezone_get(name=name)
        assert "timezone" in error.value.detail
