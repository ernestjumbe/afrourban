"""Sentry, without the users whom an error is about.

Bookmarks are private: nobody may learn who bookmarked an event or a quiz, not from an
error report either (docs/features/event-change-notifications/design.md, FR-23, and
docs/features/quiz-bookmarks/design.md, FR-25).

So are the addresses that people look for (docs/features/address-search/design.md, FR-41).
"""

from __future__ import annotations

import re
from typing import Any

import sentry_sdk

# While one of these is on the stack, the variables hold who bookmarked an event or a
# quiz, or an address that somebody looks for. All of the events API is here, because its
# answers say what the caller bookmarked. The quiz API is not: only its bookmark views do.
_PRIVATE_MODULES = frozenset(
    {
        "apps.events.announcements",
        "apps.events.apis",
        "apps.events.bookmark_services",
        "apps.places.apis",
        "apps.places.geoapify",
        "apps.quizzes.bookmark_apis",
        "apps.quizzes.bookmark_services",
    }
)

# PostgreSQL puts the values of a row in here: "Key (recipient_id)=(12) is not present".
# In a variable the line break is written as `\n`.
_DATABASE_DETAIL = re.compile(r"(?:\s|\\n)*DETAIL:.*", re.DOTALL)

# What somebody typed to find an address, in the web address of a request to Geoapify.
_ADDRESS_SEARCH = re.compile(r"(/v1/geocode/\w+)\?[^\s'\"]*")


def _without_private_text(value: Any) -> Any:
    """Cut row values and typed addresses, wherever they stand."""

    if isinstance(value, str):
        value = _DATABASE_DETAIL.sub(" [Filtered]", value)
        return _ADDRESS_SEARCH.sub(r"\1", value)
    if isinstance(value, dict):
        if "geoapify.com" in str(value.get("url.full")):
            # The same query again, on its own.
            value = {key: item for key, item in value.items() if key != "url.query"}
        return {key: _without_private_text(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_without_private_text(item) for item in value]
    return value


def scrub_step(step: Any, hint: dict[str, Any]) -> Any:
    """Sentry's ``before_breadcrumb`` and ``before_send_span``.

    Each request that Django makes becomes a breadcrumb of later reports and, when
    traces are on, a span.
    """

    return _without_private_text(step)


def scrub_event(event: Any, hint: dict[str, Any]) -> Any:
    """Sentry's ``before_send``. If it fails, the SDK drops the report."""

    # In every report: PostgreSQL checks foreign keys at the commit, when nothing on
    # the stack shows any more that people were being told.
    event = _without_private_text(event)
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
        before_breadcrumb=scrub_step,
        before_send_span=scrub_step,
        # Other companies get no headers about our traces.
        trace_propagation_targets=[],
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
