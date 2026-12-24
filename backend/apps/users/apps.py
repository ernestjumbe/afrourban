"""Users app configuration."""

from django.apps import AppConfig


class UsersConfig(AppConfig):
    """Configuration for the users Django app.

    Handles custom user authentication and authorization.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.users"
    label = "users"
    verbose_name = "Users"

    def ready(self) -> None:
        """Load the project's Celery app, so web processes can queue tasks.

        Without it, ``shared_task`` falls back to Celery's default app, which has
        no broker settings. Done here and not in ``config/__init__.py``, because
        ``config.celery`` sets a default settings module when it is imported.
        """
        from config import celery  # noqa: F401
