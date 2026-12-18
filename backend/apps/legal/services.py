"""Write-side operations for Terms of Service versions and acceptances."""

from typing import TYPE_CHECKING, Any

import structlog
from django.db import transaction

from apps.legal.models import (
    LegalDocumentType,
    LegalPage,
    TermsAcceptance,
    TermsVersion,
)

if TYPE_CHECKING:
    from apps.users.models import CustomUser

logger = structlog.get_logger(__name__)


@transaction.atomic
def terms_version_create_from_page(*, page: Any, revision: Any) -> TermsVersion | None:
    """Record a new Terms version when a terms page is published.

    Returns None (and records nothing) when the page is not the Terms of
    Service, or when its version label is already recorded: republishing with
    the same label is a typo fix and must not ask users to accept again.
    """
    page = page.specific
    if not isinstance(page, LegalPage) or page.document_type != LegalDocumentType.TERMS:
        return None
    if TermsVersion.objects.filter(version=page.version).exists():
        return None

    terms_version = TermsVersion.objects.create(
        version=page.version,
        page=page,
        page_revision=revision,
        effective_date=page.effective_date,
    )
    logger.info(
        "terms_version_published",
        terms_version_id=terms_version.pk,
        version=terms_version.version,
        page_id=page.pk,
    )
    return terms_version


def terms_accept(
    *,
    user: "CustomUser",
    terms_version: TermsVersion,
    ip_address: str | None,
    user_agent: str,
    source: str,
) -> TermsAcceptance:
    """Record that ``user`` accepted ``terms_version``. Idempotent."""
    acceptance, created = TermsAcceptance.objects.get_or_create(
        user=user,
        terms_version=terms_version,
        defaults={
            "ip_address": ip_address,
            "user_agent": (user_agent or "")[:512],
            "source": source,
        },
    )
    if created:
        logger.info(
            "terms_accepted",
            user_id=user.pk,
            version=terms_version.version,
            source=source,
        )
    return acceptance
