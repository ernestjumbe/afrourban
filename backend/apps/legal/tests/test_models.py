"""Model rules for legal pages and Terms acceptances."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.legal.models import LegalIndexPage, LegalPage, TermsAcceptance
from apps.legal.tests.factories import legal_index, make_legal_page, publish_new_version
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_only_one_page_per_document_type():
    make_legal_page(document_type="privacy")
    duplicate = LegalPage(
        title="Privacy 2",
        slug="privacy-2",
        document_type="privacy",
        version="1",
        effective_date="2026-12-01",
        body=[],
    )
    duplicate.path = "x"  # not saved; clean() only needs fields
    with pytest.raises(ValidationError) as exc:
        duplicate.clean()
    assert "document_type" in exc.value.message_dict


def test_reusing_an_old_terms_version_label_is_rejected():
    page = make_legal_page(version="1.0")
    publish_new_version(page, version="2.0")
    page.version = "1.0"
    with pytest.raises(ValidationError) as exc:
        page.full_clean()
    assert "version" in exc.value.message_dict


def test_keeping_the_current_terms_version_label_is_allowed():
    page = make_legal_page(version="1.0")
    page.title = "Terms (typo fixed)"
    page.full_clean()


def test_legal_page_hierarchy_rules():
    assert LegalIndexPage.max_count == 1
    assert LegalIndexPage.subpage_types == ["legal.LegalPage"]
    assert LegalPage.parent_page_types == ["legal.LegalIndexPage"]
    assert LegalPage.can_create_at(legal_index())


def test_acceptance_is_unique_per_user_and_version():
    page = make_legal_page()
    terms_version = page.terms_versions.get()
    user = UserFactory()
    TermsAcceptance.objects.create(user=user, terms_version=terms_version, source="reaccept")
    with pytest.raises(IntegrityError):
        TermsAcceptance.objects.create(
            user=user, terms_version=terms_version, source="reaccept"
        )
