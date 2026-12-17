"""Health selectors for read operations.

The process health endpoint (``/api/v1/health/``) needs no selector: it reports
in-process state only. The readiness endpoint (``/api/v1/health/ready/``) reads
dependency state here: one cheap probe per dependency, each reported as ok or not.
Errors are reported by exception class name only, so connection strings, hosts or
passwords can never reach a response or a log line.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal, TypedDict

from django.core.cache import cache
from django.db import connection

ReadinessStatus = Literal["ok", "unavailable"]

_CACHE_PROBE_KEY = "health:readiness-probe"


class DependencyCheck(TypedDict, total=False):
    ok: bool
    error: str


class DependencyReport(TypedDict):
    status: ReadinessStatus
    checks: dict[str, DependencyCheck]


def _probe_database() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()


def _probe_cache() -> None:
    backend = cache.__class__.__module__
    if backend.startswith("django_redis"):
        from django_redis import get_redis_connection

        get_redis_connection("default").ping()
        return
    # Non-Redis caches (tests use locmem): prove a write/read round trip.
    cache.set(_CACHE_PROBE_KEY, "1", timeout=5)
    if cache.get(_CACHE_PROBE_KEY) != "1":
        raise RuntimeError("cache round trip failed")


def _run(probe: Callable[[], None]) -> DependencyCheck:
    try:
        probe()
    except Exception as exc:  # noqa: BLE001 - any failure means "not ready"
        return {"ok": False, "error": type(exc).__name__}
    return {"ok": True}


def health_dependency_report() -> DependencyReport:
    """Probe every dependency the backend needs to serve requests."""

    checks: dict[str, DependencyCheck] = {
        "database": _run(_probe_database),
        "cache": _run(_probe_cache),
    }
    status: ReadinessStatus = (
        "ok" if all(check["ok"] for check in checks.values()) else "unavailable"
    )
    return {"status": status, "checks": checks}
