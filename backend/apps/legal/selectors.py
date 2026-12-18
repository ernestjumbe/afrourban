"""Read-side queries for legal pages and Terms of Service status."""

from typing import TYPE_CHECKING, Any

from apps.legal.models import LegalPage, TermsAcceptance, TermsVersion

if TYPE_CHECKING:
    from apps.users.models import CustomUser


def terms_version_current() -> TermsVersion | None:
    """Return the most recently published Terms version, or None."""
    return TermsVersion.objects.order_by("-published_at", "-pk").first()


def legal_page_get_live(*, document_type: str) -> LegalPage | None:
    """Return the live (published) page for a document type, or None."""
    return (
        LegalPage.objects.live()
        .filter(document_type=document_type)
        .order_by("-last_published_at")
        .first()
    )


def user_terms_status(*, user: "CustomUser") -> dict[str, Any]:
    """Return which Terms version the user accepted and whether they must accept.

    ``needs_acceptance`` is False while no Terms version has been published.
    """
    current = terms_version_current()
    latest = (
        TermsAcceptance.objects.filter(user=user)
        .select_related("terms_version")
        .order_by("-terms_version__published_at", "-accepted_at")
        .first()
    )
    needs_acceptance = current is not None and (
        latest is None or latest.terms_version_id != current.pk
    )
    return {
        "current_version": current.version if current else None,
        "accepted_version": latest.terms_version.version if latest else None,
        "accepted_at": latest.accepted_at if latest else None,
        "needs_acceptance": needs_acceptance,
    }
