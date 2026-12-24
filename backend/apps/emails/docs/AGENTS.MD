# Emails

One branded HTML layout for every email AfroUrban sends, and the one function that sends member email.

## Quick reference

- **Stack**: Django templates and `send_mail`; Wagtail's admin emails; no models.
- **Entrypoints**: [services.py](../services.py) (`email_send`), [forms.py](../forms.py) (`CmsPasswordResetForm`),
  [send_sample_emails](../management/commands/send_sample_emails.py).
- **Patterns**: every email has a `.txt` and an `.html` file. Each domain app keeps its own email templates and calls `email_send`.

## Structure

- [templates/emails/](../templates/emails/): `_base.html`, `_button.html`, `_fallback_link.html`, `_support_link.html`.
- [templates/wagtailadmin/](../templates/wagtailadmin/): our versions of Wagtail's notification layout and password reset.
- [templatetags/email_tags.py](../templatetags/email_tags.py): `email_logo_url`, `email_site_name` and `email_support_address`.
- [samples.py](../samples.py): sample data for each member email.
- [tests/](../tests/): both versions, design, CMS emails, and the preview command.

## Documentation

- [Architecture](architecture.md): app order, blocks, colours, logo, CMS emails.
- [Implementation](implementation.md): add or preview an email.
- [Design](../../../../docs/features/html-emails/design.md) and [design system](../../../../guide/FRONTEND_DESIGN_SYSTEM.md).

## Key concepts

- Only this app may import Django's mail functions. A test checks this.
- `apps.emails` must stay above every `wagtail.*` app in `INSTALLED_APPS`, or Wagtail's own templates win.
- Never log a rendered email or its context: they hold one-time links.
- The support address is `hello@afrourban.co` (`USERS_SUPPORT_EMAIL` overrides it). Use `{% email_support_address %}` in text and
  `emails/_support_link.html` in HTML; never write the address in a template.
