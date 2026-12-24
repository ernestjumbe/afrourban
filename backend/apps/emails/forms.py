"""Forms that give Wagtail's emails an HTML version."""

from __future__ import annotations

from typing import Any

from wagtail.admin.forms.auth import PasswordResetForm

CMS_PASSWORD_RESET_HTML = "wagtailadmin/account/password_reset/email.html"


class CmsPasswordResetForm(PasswordResetForm):
    """Wagtail's password reset form, sending HTML beside its plain text.

    Set through ``WAGTAILADMIN_USER_PASSWORD_RESET_FORM``. Wagtail's view has no
    option for an HTML template.
    """

    def send_mail(
        self,
        subject_template_name: str,
        email_template_name: str,
        context: dict[str, Any],
        from_email: str | None,
        to_email: str,
        html_email_template_name: str | None = None,
    ) -> None:
        super().send_mail(
            subject_template_name,
            email_template_name,
            context,
            from_email,
            to_email,
            html_email_template_name or CMS_PASSWORD_RESET_HTML,
        )
