"""Publishing pages records Terms versions."""

import pytest

from apps.legal.models import TermsVersion
from apps.legal.tests.factories import make_legal_page, publish_new_version

pytestmark = pytest.mark.django_db


def test_publishing_terms_creates_a_version_linked_to_the_revision():
    page = make_legal_page(version="2026-12-01")
    terms_version = TermsVersion.objects.get()
    assert terms_version.version == "2026-12-01"
    assert terms_version.page_id == page.pk
    assert terms_version.page_revision_id == page.live_revision_id


def test_republishing_with_the_same_version_adds_no_row():
    page = make_legal_page(version="1.0")
    publish_new_version(page, version="1.0", title="Terms (typo fixed)")
    assert TermsVersion.objects.count() == 1


def test_publishing_a_new_version_adds_a_row():
    page = make_legal_page(version="1.0")
    publish_new_version(page, version="1.1")
    assert list(TermsVersion.objects.values_list("version", flat=True)) == ["1.1", "1.0"]


def test_publishing_other_documents_creates_no_version():
    make_legal_page(document_type="privacy")
    make_legal_page(document_type="cookies")
    assert not TermsVersion.objects.exists()


def test_drafts_create_no_version():
    make_legal_page(publish=False)
    assert not TermsVersion.objects.exists()
