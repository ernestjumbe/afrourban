"""Request helpers for the legal app."""

from typing import Any

from django.conf import settings

USER_AGENT_MAX_LENGTH = 512


def get_client_ip(request: Any) -> str | None:
    """Return the client IP for an acceptance record.

    ``X-Forwarded-For`` is only used when ``LEGAL_TRUST_X_FORWARDED_FOR`` is on,
    because clients can forge it when no trusted proxy rewrites it.
    """
    meta = request.META
    if getattr(settings, "LEGAL_TRUST_X_FORWARDED_FOR", False):
        forwarded = meta.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            return forwarded.split(",")[0].strip() or None
    return meta.get("REMOTE_ADDR") or None


def get_user_agent(request: Any) -> str:
    """Return the request user agent, truncated to the stored length."""
    return str(request.META.get("HTTP_USER_AGENT", ""))[:USER_AGENT_MAX_LENGTH]
