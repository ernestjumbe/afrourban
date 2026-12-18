"""Create the legal index page and draft legal pages (idempotent)."""

from datetime import date
from typing import Any

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction
from wagtail.models import GroupPagePermission, Page, Site

from apps.legal.models import LegalDocumentType, LegalIndexPage, LegalPage

PLACEHOLDER = (
    "<p>Placeholder text. Replace this with the reviewed legal text before "
    "publishing.</p>"
)


class Command(BaseCommand):
    help = "Create the legal index page and draft Terms, Privacy and Cookie pages."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        site = Site.objects.filter(is_default_site=True).first()
        root = site.root_page if site else Page.get_first_root_node()

        index = LegalIndexPage.objects.first()
        if index is None:
            index = LegalIndexPage(title="Legal", slug="legal")
            root.add_child(instance=index)
            self.stdout.write("Created legal index page.")

        self._grant_editor_permissions(index)

        for document_type, label in LegalDocumentType.choices:
            if LegalPage.objects.filter(document_type=document_type).exists():
                continue
            page = LegalPage(
                title=label,
                slug=document_type,
                document_type=document_type,
                version="draft",
                effective_date=date.today(),
                body=[("paragraph", PLACEHOLDER)],
                live=False,
            )
            index.add_child(instance=page)
            page.save_revision()
            self.stdout.write(f"Created draft page: {label}.")

    def _grant_editor_permissions(self, index: LegalIndexPage) -> None:
        """Let the "Legal editors" group add, change and publish legal pages."""
        group, _ = Group.objects.get_or_create(name="Legal editors")
        for codename in ("add_page", "change_page", "publish_page"):
            permission = Permission.objects.get(
                content_type__app_label="wagtailcore", codename=codename
            )
            GroupPagePermission.objects.get_or_create(
                group=group, page=index, permission=permission
            )
