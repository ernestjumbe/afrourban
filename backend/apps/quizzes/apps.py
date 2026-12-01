"""App configuration for quizzes."""

from django.apps import AppConfig


class QuizzesConfig(AppConfig):
    """Configuration for the quizzes app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.quizzes"
    label = "quizzes"
