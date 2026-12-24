# Emails architecture

## Sending

`email_send(to, subject, template, context)` in [services.py](../services.py):

1. adds `site_name` and `base_url` to the context
2. renders `<template>.txt` and `<template>.html`, so a missing file raises before anything is sent
3. adds the site name to the subject and sends both versions in one message.

The base URL, site name and sender come from [users/conf.py](../../users/conf.py).

## Layout

[_base.html](../templates/emails/_base.html) is a single column of tables, at most 600px wide, that also works in desktop Outlook.

| Block | Content |
| --- | --- |
| `title`, `preheader`, `heading` | Page title, hidden preview text, the one `<h1>` |
| `greeting`, `content` | "Hi <username>," and the message. Both sit inside `body` |
| `cta` | The one gold button |
| `notice_section` | Divider and small text. Fill `notice`, or empty the section |
| `fallback` | The button's link as text |
| `footer` | Why the reader got the email, and the support address (member emails only) |

**Colours.** Day colours are inline because some email apps drop `<style>`. Night colours are the `em-*` classes under `prefers-color-scheme: dark`. Hex values are allowed here only: email apps do not support CSS variables. They match `frontend/src/app/styles/tokens.css`.

**Logo.** Two PNGs in `frontend/public/brand/`, built by `npm run build:email-logos`. They are served by the public site and not by Django static files, which sit behind Cloudflare Access. Until launch the site is behind Access too, so email apps show the text "AfroUrban".

## CMS emails

- `WAGTAILADMIN_NOTIFICATION_USE_HTML` turns on HTML for workflow and comment notifications.
- [notifications/base.html](../templates/wagtailadmin/notifications/base.html) replaces Wagtail's file of the same path. Wagtail's own templates extend it and fill `content`. They set no heading, so ours says "An update from the CMS".
- Wagtail renders this HTML outside its error handling, so a broken template would stop "Submit for moderation". [test_wagtail_emails.py](../tests/test_wagtail_emails.py) runs real workflows and checks every template that Wagtail ships.
- [CmsPasswordResetForm](../forms.py) adds an HTML version to the CMS password reset.
- "Page approved" links to `LegalPage.full_url`, which points at the public site.
