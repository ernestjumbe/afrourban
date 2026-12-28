"""Development seed data for the legal pages (used by ``manage.py seed_dev``).

Publishes sample Terms, Privacy and Cookie pages so registration, the legal routes
and the Terms re-accept flow work on a fresh local database. The Terms page is
published twice ("0.9", then "1.0") so a seeded user can be left on the older
version and be asked to re-accept.

The text is sample content for local development, not reviewed legal text. A page
that is already live with a real version is never overwritten.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import date

from django.core.management import call_command

from apps.legal.models import LegalDocumentType, LegalPage, TermsVersion
from apps.legal.selectors import terms_version_current

PREVIOUS_TERMS_VERSION = "0.9"
CURRENT_TERMS_VERSION = "1.0"
OTHER_PAGES_VERSION = "1.0"

SAMPLE_NOTICE = (
    "<p><b>Sample text for local development.</b> This is not reviewed legal "
    "text; replace it in the CMS before publishing anything real.</p>"
)


def _section(anchor: str, title: str, body: str) -> tuple[str, dict[str, str]]:
    return ("section", {"anchor": anchor, "title": title, "body": body})


TERMS_SECTIONS = [
    _section(
        "about-these-terms",
        "About these terms",
        "<p>These terms apply when you create an AfroUrban account, list a "
        "Brand Space or publish an event.</p>",
    ),
    _section(
        "your-account",
        "Your account",
        "<p>Keep your sign-in details private. You are responsible for what "
        "happens under your account.</p><ul><li>Use your real email address.</li>"
        "<li>Choose a username that does not impersonate anyone.</li></ul>",
    ),
    _section(
        "content-you-publish",
        "Content you publish",
        "<p>You keep ownership of the Brand Spaces and events you publish, and "
        "you give AfroUrban permission to show them on the site.</p>",
    ),
    _section(
        "ending-your-account",
        "Ending your account",
        "<p>You can delete your account at any time from your settings. Deletion "
        "is completed after a short grace period.</p>",
    ),
]

PRIVACY_SECTIONS = [
    _section(
        "what-we-collect",
        "What we collect",
        "<p>Your email address, username, profile details and the Brand Spaces "
        "and events you create.</p>",
    ),
    _section(
        "how-we-use-it",
        "How we use it",
        "<p>To run your account, show your public profile and content, and send "
        "account emails such as verification and deletion notices.</p>",
    ),
    _section(
        "address-search",
        "Address search",
        "<p>When you look up an address for an event or a Brand Space, we send the "
        "text you typed to Geoapify, a company that finds addresses. We do not tell "
        "them who you are. The address you save is stored with your event or "
        "Brand Space and shown on its page.</p>",
    ),
    _section(
        "your-rights",
        "Your rights",
        "<p>You can update your profile details and delete your account from "
        "your settings.</p>",
    ),
]

COOKIE_SECTIONS = [
    _section(
        "essential-cookies",
        "Essential cookies",
        "<p>We use an encrypted session cookie to keep you signed in. The site "
        "does not work without it.</p>",
    ),
    _section(
        "preferences",
        "Preferences",
        "<p>We remember your light or dark theme choice in your browser.</p>",
    ),
]

PAGE_CONTENT = {
    LegalDocumentType.PRIVACY: PRIVACY_SECTIONS,
    LegalDocumentType.COOKIES: COOKIE_SECTIONS,
}


@dataclass(frozen=True)
class LegalSeedResult:
    """Terms versions the user seed accepts on behalf of seeded users."""

    previous_terms: TermsVersion | None
    current_terms: TermsVersion | None
    published: list[str]


def _publish(page: LegalPage, *, version: str, body: list, summary: str) -> None:
    page.version = version
    page.effective_date = date.today()
    page.summary_of_changes = summary
    page.body = [("paragraph", SAMPLE_NOTICE), *body]
    page.save_revision().publish()


def _is_seedable(page: LegalPage) -> bool:
    """Only drafts from ``legal_bootstrap`` are filled in; real content is kept."""
    return not page.live or page.version == "draft"


def seed_legal_pages() -> LegalSeedResult:
    """Create and publish sample legal pages. Idempotent."""
    call_command("legal_bootstrap", stdout=io.StringIO())
    published: list[str] = []

    for document_type, sections in PAGE_CONTENT.items():
        page = LegalPage.objects.get(document_type=document_type)
        if _is_seedable(page):
            _publish(
                page,
                version=OTHER_PAGES_VERSION,
                body=sections,
                summary="First published version.",
            )
            published.append(f"{page.title} {OTHER_PAGES_VERSION}")

    terms = LegalPage.objects.get(document_type=LegalDocumentType.TERMS)
    if _is_seedable(terms) and not TermsVersion.objects.exists():
        _publish(
            terms,
            version=PREVIOUS_TERMS_VERSION,
            body=TERMS_SECTIONS[:3],
            summary="First published version.",
        )
        _publish(
            LegalPage.objects.get(pk=terms.pk),
            version=CURRENT_TERMS_VERSION,
            body=TERMS_SECTIONS,
            summary="Added a section on ending your account.",
        )
        published.append(
            f"Terms of Service {PREVIOUS_TERMS_VERSION} and {CURRENT_TERMS_VERSION}"
        )

    return LegalSeedResult(
        previous_terms=TermsVersion.objects.filter(
            version=PREVIOUS_TERMS_VERSION
        ).first(),
        current_terms=terms_version_current(),
        published=published,
    )
