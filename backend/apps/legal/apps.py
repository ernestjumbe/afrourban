"""App configuration for legal pages and Terms of Service acceptance."""

from django.apps import AppConfig


class LegalConfig(AppConfig):
    """Configuration for the legal app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.legal"
    label = "legal"
    verbose_name = "Legal"

    def ready(self) -> None:
        """Connect Wagtail publish signals."""
        from apps.legal import signals  # noqa: F401
