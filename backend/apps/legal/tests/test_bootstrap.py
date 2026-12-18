"""The legal_bootstrap management command."""

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from wagtail.models import GroupPagePermission

from apps.legal.models import LegalIndexPage, LegalPage, TermsVersion

pytestmark = pytest.mark.django_db


def test_bootstrap_creates_drafts_and_is_idempotent():
    call_command("legal_bootstrap")
    call_command("legal_bootstrap")

    assert LegalIndexPage.objects.count() == 1
    pages = LegalPage.objects.order_by("document_type")
    assert [p.document_type for p in pages] == ["cookies", "privacy", "terms"]
    assert not any(p.live for p in pages)
    assert not TermsVersion.objects.exists()


def test_bootstrap_grants_legal_editors_page_permissions():
    call_command("legal_bootstrap")
    group = Group.objects.get(name="Legal editors")
    assert group.permissions.filter(codename="access_admin").exists()
    codenames = set(
        GroupPagePermission.objects.filter(group=group).values_list(
            "permission__codename", flat=True
        )
    )
    assert codenames == {"add_page", "change_page", "publish_page"}
