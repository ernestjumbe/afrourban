"""Wagtail signal handlers for the legal app."""

from typing import Any

from wagtail.signals import page_published

from apps.legal.models import LegalPage
from apps.legal.services import terms_version_create_from_page


def handle_legal_page_published(sender: Any, instance: Any, revision: Any, **kwargs: Any) -> None:
    """Create a Terms version when the Terms of Service page is published."""
    terms_version_create_from_page(page=instance, revision=revision)


page_published.connect(
    handle_legal_page_published,
    sender=LegalPage,
    dispatch_uid="legal_page_published_terms_version",
)
