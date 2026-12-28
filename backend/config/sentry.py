"""Sentry, without the users whom an error is about.

Bookmarks are private: nobody may learn who bookmarked an event, not from an error
report either (docs/features/event-change-notifications/design.md, FR-23).
"""

from __future__ import annotations

import re
from typing import Any

import sentry_sdk

# While one of these is on the stack, the variables hold who bookmarked an event.
# All of the events API is here, because its answers say what the caller bookmarked.
_PRIVATE_MODULES = frozenset(
    {
        "apps.events.announcements",
        "apps.events.apis",
        "apps.events.bookmark_services",
    }
)

# PostgreSQL puts the values of a row in here: "Key (recipient_id)=(12) is not present".
# In a variable the line break is written as `\n`.
_DATABASE_DETAIL = re.compile(r"(?:\s|\\n)*DETAIL:.*", re.DOTALL)


def _without_details(value: Any) -> Any:
    """Cut the row's values from database errors, wherever their text stands."""

    if isinstance(value, str):
        return _DATABASE_DETAIL.sub(" [Filtered]", value)
    if isinstance(value, dict):
        return {key: _without_details(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_without_details(item) for item in value]
    return value


def scrub_event(event: Any, hint: dict[str, Any]) -> Any:
    """Sentry's ``before_send``. If it fails, the SDK drops the report."""

    # In every report: PostgreSQL checks foreign keys at the commit, when nothing on
    # the stack shows any more that people were being told.
    event = _without_details(event)
    frames = [
        frame
        for error in (event.get("exception") or {}).get("values") or []
        for frame in (error.get("stacktrace") or {}).get("frames") or []
    ]
    if any(frame.get("module") in _PRIVATE_MODULES for frame in frames):
        # Also in Django's own frames, which hold the rows and the SQL parameters.
        for frame in frames:
            frame.pop("vars", None)
    return event


def sentry_init(*, dsn: str, **options: Any) -> None:
    """Start Sentry with what may be sent about people."""

    sentry_sdk.init(
        dsn=dsn,
        before_send=scrub_event,
        # Never send who the user is, or request bodies (they carry passwords on
        # register, login and password change). Nor the values in SQL: the latest
        # queries go with every report, also one about something else. Other
        # categories keep the SDK's default denylist scrubbing.
        data_collection={
            "user_info": False,
            "http_bodies": [],
            "database_query_data": False,
        },
        **options,
    )
