"""Test helpers for legal pages and Terms versions."""

from __future__ import annotations

from datetime import date
from typing import Any

from wagtail.models import Page

from apps.legal.models import LegalIndexPage, LegalPage

PARAGRAPH = "<p>Be kind. <b>Bold</b> rules apply.</p>"


def legal_index() -> LegalIndexPage:
    """Return the legal index page, creating it under the Wagtail root."""
    index = LegalIndexPage.objects.first()
    if index is None:
        index = LegalIndexPage(title="Legal", slug="legal")
        Page.get_first_root_node().add_child(instance=index)
    return index


def make_legal_page(
    *,
    document_type: str = "terms",
    version: str = "1.0",
    publish: bool = True,
    **fields: Any,
) -> LegalPage:
    """Create a legal page as a draft, then publish it through a revision.

    Publishing through ``save_revision().publish()`` fires Wagtail's
    ``page_published`` signal, like the editor's Publish button does.
    """
    page = LegalPage(
        title=fields.pop("title", f"{document_type.title()} page"),
        slug=fields.pop("slug", document_type),
        document_type=document_type,
        version=version,
        effective_date=fields.pop("effective_date", date(2026, 12, 1)),
        summary_of_changes=fields.pop("summary_of_changes", ""),
        body=fields.pop(
            "body",
            [
                ("heading", "Introduction"),
                ("paragraph", PARAGRAPH),
                (
                    "section",
                    {"anchor": "your-data", "title": "Your data", "body": PARAGRAPH},
                ),
            ],
        ),
        live=False,
        **fields,
    )
    legal_index().add_child(instance=page)
    if publish:
        page.save_revision().publish()
        page.refresh_from_db()
    return page


def publish_new_version(page: LegalPage, *, version: str, **fields: Any) -> LegalPage:
    """Change a page's version label (and fields) and publish it again."""
    page.version = version
    for key, value in fields.items():
        setattr(page, key, value)
    page.save_revision().publish()
    page.refresh_from_db()
    return page
