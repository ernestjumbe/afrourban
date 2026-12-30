"""Gate the staff admin (Django ``/admin/``, Wagtail ``/cms/`` and ``/documents/``) behind Cloudflare Access.

In production staff reach the admin on a dedicated hostname (``ADMIN_HOSTNAME``,
admin.afrourban.co) that Cloudflare Access protects with an email one-time code.
Cloudflare forwards each request with a signed JWT in the ``Cf-Access-Jwt-Assertion``
header. This middleware verifies that token, so a mistake in the Cloudflare
dashboard (the Access application deleted or its policy loosened) can never expose
the admin: the header alone is forgeable, the signature is not.

The nginx gateway already refuses admin-host requests without the header and never
routes these paths on the public hostnames; this is the third layer.

The quiz tool (afrourban-content) uses the staff quiz API and its sign-in on the same
hostname. Those paths need a token from their own Access application
(``CF_ACCESS_CONTENT_AUD``), so a staff token does not open them and the tool's token
does not open the admin. On every other host they are left alone: the Next.js server
signs members in through ``/api/v1/auth/token/``.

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
# Not in ADMIN_PATH_PREFIXES: that would answer 404 to the Next.js server and stop every
# member from signing in. These are checked on the admin hostname only.
CONTENT_PATH_PREFIX = "/api/v1/admin/quizzes/"
CONTENT_SIGN_IN_PATH = "/api/v1/auth/token/"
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


def _is_content_path(path: str) -> bool:
    return path == CONTENT_SIGN_IN_PATH or path.startswith(CONTENT_PATH_PREFIX)


def _has_valid_access_token(request: HttpRequest, audience: str) -> bool:
    if not audience:
        logger.warning("Request refused: its Cloudflare Access audience is not set")
        return False
    token = request.META.get(ACCESS_JWT_HEADER, "")
    if not token:
        logger.warning("Request without a Cloudflare Access token refused")
        return False
    team_domain = settings.CF_ACCESS_TEAM_DOMAIN
    try:
        signing_key = _jwk_client(team_domain).get_signing_key_from_jwt(token)
        jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=audience,
            issuer=f"https://{team_domain}",
        )
    except (
        jwt.PyJWTError
    ) as exc:  # PyJWKClientError is a subclass: key fetch failures too
        # Log the reason only, never the token.
        logger.warning(
            "Request with an invalid Cloudflare Access token refused: %s", exc
        )
        return False
    return True


class AdminAccessMiddleware:
    """Decide whether a request for a staff path may reach Django.

    - ``ADMIN_HOSTNAME`` unset (local development, tests): do nothing.
    - The quiz tool's API paths: on the admin hostname, require a valid Cloudflare Access
      JWT for the tool's application, otherwise 403. On any other host, do nothing.

    For the admin paths (``ADMIN_PATH_PREFIXES``):

    - The admin hostname: require a valid Cloudflare Access JWT, otherwise 403.
    - localhost / loopback: allow, for the SSH-tunnel fallback when Cloudflare is down.
    - Any other host (the public site): 404, so the admin's existence is not revealed.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        admin_hostname = getattr(settings, "ADMIN_HOSTNAME", "")
        is_admin_path = request.path.startswith(ADMIN_PATH_PREFIXES)
        if admin_hostname and (is_admin_path or _is_content_path(request.path)):
            host = request.get_host().rsplit(":", 1)[0].lower()
            if host == admin_hostname.lower():
                audience = (
                    settings.CF_ACCESS_ADMIN_AUD
                    if is_admin_path
                    else getattr(settings, "CF_ACCESS_CONTENT_AUD", "")
                )
                if not _has_valid_access_token(request, audience):
                    return HttpResponseForbidden("Forbidden")
            elif is_admin_path and host not in LOOPBACK_HOSTS:
                return HttpResponseNotFound("Not Found")
        return self.get_response(request)
