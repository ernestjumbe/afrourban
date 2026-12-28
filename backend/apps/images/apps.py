"""App configuration for images."""

from django.apps import AppConfig


class ImagesConfig(AppConfig):
    """Configuration for the images app.

    It must come after ``wagtail.images`` in ``INSTALLED_APPS``: Wagtail connects its own
    file deletion when it starts, and ``ready()`` here replaces it.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.images"
    label = "images"
    verbose_name = "Images"

    def ready(self) -> None:
        """Put images that are no longer used on the deletion list."""

        from apps.images.signals import connect_signals

        connect_signals()
