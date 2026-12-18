"""Gate the staff admin (Django ``/admin/``, Wagtail ``/cms/`` and ``/documents/``) behind Cloudflare Access.

In production staff reach the admin on a dedicated hostname (``ADMIN_HOSTNAME``,
admin.afrourban.co) that Cloudflare Access protects with an email one-time code.
Cloudflare forwards each request with a signed JWT in the ``Cf-Access-Jwt-Assertion``
header. This middleware verifies that token, so a mistake in the Cloudflare
dashboard (the Access application deleted or its policy loosened) can never expose
the admin: the header alone is forgeable, the signature is not.

The nginx gateway already refuses admin-host requests without the header and never
routes these paths on the public hostnames; this is the third layer.

Ported from the lostapp project's ``apps.core.middleware``.
Design: docs/features/infrastructure/design.md (§7, "Admin JWT check in Django").
"""

from __future__ import annotations

import logging
from collections.abc import Callable

import jwt
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import (
    HttpRequest,
    HttpResponse,
    HttpResponseForbidden,
    HttpResponseNotFound,
)

logger = logging.getLogger(__name__)

# Wagtail is headless: /cms/ is its editor and /documents/ serves files uploaded there.
ADMIN_PATH_PREFIXES = ("/admin/", "/cms/", "/documents/")
# The SSH-tunnel fallback (infra/docs/deployment.md) reaches the backend as localhost.
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "[::1]"})
ACCESS_JWT_HEADER = "HTTP_CF_ACCESS_JWT_ASSERTION"

_jwk_clients: dict[str, jwt.PyJWKClient] = {}


def validate_admin_access_settings(
    admin_hostname: str, team_domain: str, aud: str
) -> None:
    """Fail at start-up when the admin hostname is set without what is needed to verify it.

    Without this, a missing team domain or audience would only show up as every staff
    request being refused.
    """
    if admin_hostname and not (team_domain and aud):
        raise ImproperlyConfigured(
            "ADMIN_HOSTNAME is set, so CF_ACCESS_TEAM_DOMAIN and CF_ACCESS_ADMIN_AUD "
            "are required to verify Cloudflare Access tokens."
        )


def _jwk_client(team_domain: str) -> jwt.PyJWKClient:
    """One client per team domain, kept for the process: it caches Cloudflare's
    signing keys for an hour so a request does not fetch them every time."""
    client = _jwk_clients.get(team_domain)
    if client is None:
        client = jwt.PyJWKClient(
            f"https://{team_domain}/cdn-cgi/access/certs",
            cache_keys=True,
            lifespan=3600,
        )
        _jwk_clients[team_domain] = client
    return client


def _has_valid_access_token(request: HttpRequest) -> bool:
    token = request.META.get(ACCESS_JWT_HEADER, "")
    if not token:
        logger.warning("Admin request without a Cloudflare Access token refused")
        return False
    team_domain = settings.CF_ACCESS_TEAM_DOMAIN
    try:
        signing_key = _jwk_client(team_domain).get_signing_key_from_jwt(token)
        jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.CF_ACCESS_ADMIN_AUD,
            issuer=f"https://{team_domain}",
        )
    except (
        jwt.PyJWTError
    ) as exc:  # PyJWKClientError is a subclass: key fetch failures too
        # Log the reason only, never the token.
        logger.warning(
            "Admin request with an invalid Cloudflare Access token refused: %s", exc
        )
        return False
    return True


class AdminAccessMiddleware:
    """Decide, for the admin paths only (``ADMIN_PATH_PREFIXES``), whether the request may reach Django.

    - ``ADMIN_HOSTNAME`` unset (local development, tests): do nothing.
    - The admin hostname: require a valid Cloudflare Access JWT, otherwise 403.
    - localhost / loopback: allow, for the SSH-tunnel fallback when Cloudflare is down.
    - Any other host (the public site): 404, so the admin's existence is not revealed.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        admin_hostname = getattr(settings, "ADMIN_HOSTNAME", "")
        if admin_hostname and request.path.startswith(ADMIN_PATH_PREFIXES):
            host = request.get_host().rsplit(":", 1)[0].lower()
            if host == admin_hostname.lower():
                if not _has_valid_access_token(request):
                    return HttpResponseForbidden("Forbidden")
            elif host not in LOOPBACK_HOSTS:
                return HttpResponseNotFound("Not Found")
        return self.get_response(request)
