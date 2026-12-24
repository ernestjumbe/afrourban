"""Models for legal pages (Wagtail) and Terms of Service acceptance."""

from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from wagtail.admin.panels import FieldPanel
from wagtail.fields import StreamField
from wagtail.models import Page

from apps.legal.blocks import LegalBodyBlock
from apps.users.conf import app_settings


class LegalDocumentType(models.TextChoices):
    """The legal documents the site publishes."""

    TERMS = "terms", "Terms of Service"
    PRIVACY = "privacy", "Privacy Policy"
    COOKIES = "cookies", "Cookie Policy"


class LegalIndexPage(Page):
    """Container page that holds the legal pages. Only one may exist."""

    max_count = 1
    subpage_types = ["legal.LegalPage"]

    class Meta:
        verbose_name = "legal index page"


class LegalPage(Page):
    """One legal document (terms, privacy or cookies).

    Publishing a ``terms`` page with a new ``version`` label creates a
    :class:`TermsVersion` (see ``apps.legal.signals``), which asks every user
    to accept the terms again.
    """

    document_type = models.CharField(
        max_length=20,
        choices=LegalDocumentType.choices,
        help_text="Which legal document this page is. Each type may exist once.",
    )
    version = models.CharField(
        max_length=50,
        help_text=(
            "Version label, e.g. '2026-12-01' or '1.2'. For the Terms of Service, "
            "a new label asks every user to accept again; keep the label to fix typos."
        ),
    )
    effective_date = models.DateField()
    summary_of_changes = models.TextField(
        blank=True,
        help_text="Short summary shown to users when they are asked to accept again.",
    )
    body = StreamField(LegalBodyBlock(), use_json_field=True)

    parent_page_types = ["legal.LegalIndexPage"]
    subpage_types: list[str] = []

    content_panels = Page.content_panels + [
        FieldPanel("document_type"),
        FieldPanel("version"),
        FieldPanel("effective_date"),
        FieldPanel("summary_of_changes"),
        FieldPanel("body"),
    ]

    class Meta:
        verbose_name = "legal page"

    def get_full_url(self, request: Any = None) -> str:
        """Address on the public site, which Next.js serves at ``/legal/<type>``.

        Wagtail is headless here and has no site for this page, so its own answer
        is ``None``. Its "page approved" email links to this address.
        """
        base_url = app_settings.EMAIL_VERIFICATION_BASE_URL.rstrip("/")
        return f"{base_url}/legal/{self.document_type}"

    # Wagtail builds this property from its own method, so it needs replacing too.
    full_url = property(get_full_url)

    def clean(self) -> None:
        """Enforce one page per document type and unique Terms version labels."""
        super().clean()
        duplicate = LegalPage.objects.filter(document_type=self.document_type)
        if self.pk:
            duplicate = duplicate.exclude(pk=self.pk)
        if duplicate.exists():
            raise ValidationError(
                {"document_type": "A page for this document type already exists."}
            )

        if self.document_type == LegalDocumentType.TERMS and self.version:
            current = TermsVersion.objects.order_by("-published_at", "-pk").first()
            reused = TermsVersion.objects.filter(version=self.version)
            if current is not None:
                reused = reused.exclude(pk=current.pk)
            if reused.exists():
                raise ValidationError(
                    {"version": "This version label was used by an earlier version."}
                )


class TermsVersion(models.Model):
    """An immutable record of a published Terms of Service version."""

    version = models.CharField(max_length=50, unique=True)
    page = models.ForeignKey(
        LegalPage, on_delete=models.PROTECT, related_name="terms_versions"
    )
    page_revision = models.ForeignKey(
        "wagtailcore.Revision", on_delete=models.PROTECT, related_name="+"
    )
    effective_date = models.DateField()
    published_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        verbose_name = "terms version"
        ordering = ["-published_at", "-pk"]

    def __str__(self) -> str:
        return f"Terms {self.version}"


class TermsAcceptanceSource(models.TextChoices):
    """Where an acceptance was given."""

    REGISTRATION = "registration", "Registration"
    REACCEPT = "reaccept", "Re-acceptance"


class TermsAcceptance(models.Model):
    """Append-only record that a user accepted a Terms of Service version."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="terms_acceptances",
    )
    terms_version = models.ForeignKey(
        TermsVersion, on_delete=models.PROTECT, related_name="acceptances"
    )
    accepted_at = models.DateTimeField(default=timezone.now)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True, default="")
    source = models.CharField(max_length=20, choices=TermsAcceptanceSource.choices)

    class Meta:
        verbose_name = "terms acceptance"
        ordering = ["-accepted_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "terms_version"],
                name="legal_terms_acceptance_user_version_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "-accepted_at"]),
        ]

    def __str__(self) -> str:
        return f"TermsAcceptance(user={self.user_id}, version={self.terms_version_id})"
