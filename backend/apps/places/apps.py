"""Places app configuration."""

from django.apps import AppConfig


class PlacesConfig(AppConfig):
    """Configuration for the places Django app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.places"
    label = "places"
    verbose_name = "Places"
