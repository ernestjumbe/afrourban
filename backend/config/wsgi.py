"""
WSGI config for afrourban project.

It exposes the WSGI callable as a module-level variable named ``application``.

``GET /livez`` is answered here, before Django runs, so the container liveness
check (Docker Swarm healthcheck) proves gunicorn is serving without touching the
database. A failing database must show up as errors and a failing readiness
check (``/api/v1/health/ready/``), never as healthy containers being restarted
in a loop. Design: docs/features/infrastructure/design.md (FR-8, FR-12).

For more information on this file, see
https://docs.djangoproject.com/en/5.1/howto/deployment/wsgi/
"""

import os
from collections.abc import Callable, Iterable
from typing import Any

from django.core.wsgi import get_wsgi_application

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    f"config.settings.{os.environ.get('DJANGO_ENV', 'base')}",
)

LIVENESS_PATH = "/livez"

_django_application = get_wsgi_application()


def application(
    environ: dict[str, Any], start_response: Callable[..., Any]
) -> Iterable[bytes]:
    """Answer the liveness probe directly; hand everything else to Django."""
    if environ.get("PATH_INFO") == LIVENESS_PATH:
        body = b"ok"
        start_response(
            "200 OK",
            [
                ("Content-Type", "text/plain; charset=utf-8"),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "no-store"),
            ],
        )
        return [body]
    return _django_application(environ, start_response)
