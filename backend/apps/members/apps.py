"""Members app configuration."""

from django.apps import AppConfig


class MembersConfig(AppConfig):
    """Configuration for the members Django app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.members"
    label = "members"
    verbose_name = "Members"
