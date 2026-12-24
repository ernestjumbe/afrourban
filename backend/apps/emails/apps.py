"""Emails app configuration."""

from django.apps import AppConfig


class EmailsConfig(AppConfig):
    """Configuration for the emails Django app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.emails"
    label = "emails"
    verbose_name = "Emails"
