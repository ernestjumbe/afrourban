"""App configuration for events."""

from django.apps import AppConfig


class EventsConfig(AppConfig):
    """Configuration for the events app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.events"
    label = "events"

    def ready(self) -> None:
        """Connect the signal that tells people about removed events."""
        from apps.events import signals  # noqa: F401
