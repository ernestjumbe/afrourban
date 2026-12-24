# Design: Branded HTML emails and password reset

_Last Updated: 2026-12-24_

## Context

The site moved to the "Two looms" design system, but its emails still use the old "Design 4" look: serif headings, rounded cards, pill buttons and spaced capitals. Some emails have no HTML at all: the staff emails sent by the Wagtail CMS go out as plain text. The member password reset API says it sent an email but sends nothing, and it returns the reset token in its response. There are no reset pages either, so a member who forgets their password cannot get back in.

## 1. Overview

Give every email AfroUrban sends one shared HTML layout in the current design, always with a plain-text version beside it. Add checks so a future email cannot ship without HTML. Build the missing member password reset from start to finish: request page, email and new-password page.

### Email inventory

| # | Email | Goes to | Today | After |
| --- | --- | --- | --- | --- |
| 1 | Verify your email address | Member | Old HTML + text | New HTML + text |
| 2 | Account scheduled for deletion | Member | Old HTML + text | New HTML + text |
| 3 | Account deletion cancelled | Member | Old HTML + text | New HTML + text |
| 4 | Member password reset | Member | Not sent | New HTML + text, with the pages it needs |
| 5 | Wagtail workflow and comment notifications | Staff | Text only | New HTML + Wagtail's text |
| 6 | Wagtail `/cms/` password reset | Staff | Text only | New HTML + Wagtail's text |

## 2. Goals

1. All six email types have an HTML and a plain-text version.
2. All HTML emails share one base layout that follows `guide/FRONTEND_DESIGN_SYSTEM.md`.
3. Emails are readable in day and night colours, on phones, and with images blocked.
4. An automated test fails if an email template has no HTML or no text version.
5. A member can reset a forgotten password without help, and the API never returns a reset token.

## 3. User stories

- As a **new member**, I get a verification email that looks like the site I signed up on, so I trust the link.
- As a **member deleting my account**, I can see the deletion date and how to keep my account at a glance.
- As a **member who forgot my password**, I can ask for a link, set a new password and log in.
- As a **member using dark mode**, I get night colours where my email app supports them.
- As a **member whose app blocks images or HTML**, I can still read the message and use the link.
- As a **CMS editor or moderator**, I get readable, branded notifications with working links.
- As a **developer**, I add an email by writing two small templates and calling one function.

## 4. Functional requirements

### 4.1 A shared `apps/emails` app

1. Create `backend/apps/emails/` (`name = "apps.emails"`, `label = "emails"`), following the HackSoft layout. It has no models.
2. Add it to `INSTALLED_APPS` in `config/settings/base.py` **before `wagtail.admin`**. Django uses the first matching template it finds, so this order lets our templates replace Wagtail's.
3. Add `email_send(*, to, subject, template, context)` to `services.py`. It must:
   - render `<template>.txt` and `<template>.html`, where `template` has no extension (for example `users/emails/email_verification`)
   - let `TemplateDoesNotExist` raise if either file is missing, so nothing is sent half-finished
   - add `site_name` and `base_url` to the context
   - append ` – {site_name}` to the subject
   - send with Django's `send_mail` and `html_message`, from `app_settings.EMAIL_VERIFICATION_FROM_EMAIL`.
4. Keep the existing `USERS_EMAIL_VERIFICATION_*` settings. Do not rename them, because production env files use them.
5. Change the default site name in `apps/users/conf.py` from "Afrourban" to **"AfroUrban"**, and update the test that expects the old spelling.

### 4.2 Shared layout

6. Move `_base.html`, `_button.html` and `_fallback_link.html` to `apps/emails/templates/emails/` and restyle them (section 6).
7. Base blocks: `title`, `preheader` (hidden preview text), `heading`, `greeting`, `content`, `cta`, `notice`, `fallback`, `footer`. Leave out the divider and the notice paragraph when an email has no notice.
8. The greeting uses the username, never the email address.
9. The footer shows the site name and one line saying why the person got the email. It has no unsubscribe link, because these are account emails.
10. Remove the comment and all styles that mention Design 4.

### 4.3 Member emails

11. Rebuild emails 1–3 on the new base and send them through `email_send`. Keep the function names in `apps/users/services.py`, and keep sending deletion emails with `transaction.on_commit`.
12. Use the copy below. The HTML and text versions must say the same thing.

| Email | Heading | Button | Preview text |
| --- | --- | --- | --- |
| Verification | Verify your email address | Verify email | One step left to activate your account. |
| Deletion scheduled | Your account is scheduled for deletion | Keep my account | You can change your mind until {date}. |
| Deletion cancelled | Your account is staying | Log in | Your account is active again. |
| Password reset | Set a new password | Set new password | This link works for {n} days. |

### 4.4 Member password reset: backend

13. Remove `_debug` from `PasswordResetRequestApi` in **every** environment, and stop `password_reset_request` returning the uid and token.
14. Never write the token to a log. Remove the email address from the password reset log events, and keep `user_id`.
15. Add `password_reset.html` and `.txt`, and `password_reset_email_send(*, user)`. It creates the token and links to `{base_url}/password-reset/confirm?token={uid}:{token}` with the token URL-encoded. `uid:token` is the format `password_reset_confirm` already reads.
16. The expiry text comes from Django's `PASSWORD_RESET_TIMEOUT` (default 3 days).
17. Send from a Celery task in `apps/users/tasks.py` that takes only `user_id` and creates the token itself. This keeps the token out of the queue, and keeps response times similar whether or not the account exists. Queue it with `transaction.on_commit`.
18. Send at most one reset email per account every 60 seconds, using the Django cache. The API has no rate limits today, so without this anyone could flood a member's inbox. The API response is the same when an email is skipped.
19. Keep the current rule that only active accounts get a link. `password_reset_confirm` must also refuse inactive accounts, so a reset cannot act on an account waiting for deletion.
20. After a successful reset, call the existing `_blacklist_user_refresh_tokens`, so other devices are signed out once their access token expires (30 minutes at most). Each link works once, which Django's token already ensures.

### 4.5 Member password reset: frontend

21. Add a "Forgot your password?" link under the password field on `/login`.
22. `/password-reset` shows one email field and a "Send reset link" button. After sending, it always shows: "Check your email. If an account uses that address, we have sent a link to set a new password." It never says whether the account exists.
23. `/password-reset/confirm?token=…` shows "New password" and "Confirm new password", and a "Set new password" button. Opening the page must not use up the token.
    - Success: "Your password is changed." with a "Log in" button. The member is not signed in automatically.
    - Missing, used or expired link: say the link no longer works, with a "Get a new link" button to `/password-reset`.
    - Weak or mismatched password: show the error under the field and keep the form.
    - Server unavailable: say so and let the member try again.
24. Follow the sign-up and login recipe: Server Components for the pages, one small client form each, Server Actions calling Django, and Zod checks. Keep components, schemas and actions inside each route folder. Reuse the `registration-*` form styles, and `account-deletion/cancel/` as the pattern for a page opened from an email.
25. On the confirm page, set `robots: noindex` and `referrer: no-referrer`, and never log the token or send it to Sentry.
26. Add `/password-reset` to the paths that skip the Terms gate (`lib/auth/terms-gate.ts`). Otherwise a signed-in member who owes a Terms acceptance would be redirected away.

### 4.6 Wagtail CMS emails

27. Set `WAGTAILADMIN_NOTIFICATION_USE_HTML = True` in `base.py`.
28. Add `apps/emails/templates/wagtailadmin/notifications/base.html`, which extends our base. It must keep the Wagtail blocks its child templates fill: `title`, `title_content`, `greeting`, `content` and `preferences`. Do not copy the child templates. This one file restyles all of the notifications.
29. The child templates use plain `<p>`, `<ul>`, `<h3>` and `<a>` tags with no inline styles. Set the font, size and colour on the surrounding cell, and add matching rules in the `<style>` block.
30. Add an HTML version of the CMS password reset. Wagtail's view has no option for one, so:
    - create a subclass of `wagtail.admin.forms.auth.PasswordResetForm` that overrides `send_mail` and passes our template as `html_email_template_name`
    - set `WAGTAILADMIN_USER_PASSWORD_RESET_FORM` to that class.
31. Do not change Wagtail's text templates, subjects or recipient rules.

### 4.7 Logo

32. Add `email-logo-ink.png` and `email-logo-white.png` to `frontend/public/brand/`, made from `lockup-ink.svg` and `lockup-white.svg`. Export at 372×102 with a transparent background and show at 124×34.
33. Make the files with a small script, `frontend/scripts/build-email-logos.mjs`, using `sharp`. It is already in `node_modules`; add it to `devDependencies` if it is not listed. Commit the PNGs.
34. A template tag, `{% email_logo_url "ink" %}`, builds `{base_url}/brand/email-logo-ink.png`. Wagtail's templates need the tag because they don't receive our context. Do not use Django static files: they sit on the admin hostname behind Cloudflare Access, so nobody's email app could load them.
35. Set `alt="AfroUrban"` and style it in bold, so the name shows when images are blocked.

### 4.8 Preview command

36. Add `send_sample_emails --to <address>`: it sends one sample of each member email through the configured backend, which is Mailpit locally. It refuses to run without `DEBUG`, like `seed_dev`. It uses unsaved sample data and made-up tokens, and prints what it sent.

## 5. Non-goals

- Signing the member in automatically after a reset.
- Rate limits for the rest of the API.
- New kinds of email, such as welcome, password changed or newsletters.
- Translated emails, or open and click tracking.
- Moving templates into Resend, or adding MJML or React Email.
- Changing the emails that Cloudflare, GitHub or other services send.
- The passkey name setting (`WEBAUTHN_RP_NAME`), which has the same "Afrourban" spelling.

## 6. Design considerations

Follows `guide/FRONTEND_DESIGN_SYSTEM.md` and the "Short status page" recipe in `guide/RECIPES.md`: a title that says what happened, one or two sentences, one button.

**Layout, top to bottom** (single column, at most 600px wide, left-aligned)
1. Logo on the page background.
2. One flat panel with the heading, greeting, text, button, notice and fallback link.
3. Footer in muted text on the page background.

**Colours** come from `frontend/src/app/styles/tokens.css`. Email apps don't support CSS variables, so hex values are written directly in the email templates. Document this as the one exception to the "no hex colours" rule.

| Part | Day (default, inline) | Night (`prefers-color-scheme: dark`) |
| --- | --- | --- |
| Page | `#f3efe8` | `#0e0e0e` |
| Panel | `#ffffff` | `#1c1916` |
| Text | `#1a1a1a` | `#ffffff` |
| Secondary text | `#5a5145` | `#d6d2ca` |
| Divider | `#cfc8bc` | `#3a352e` |
| Link | `#8c351e` | `#f5a623` |
| Button / its text | `#d4a017` / `#1a1a1a` | same |

**Rules**
- Square corners. No shadows, gradients, topic colours or patterns, because those carry meaning on the site.
- Headings: `'Familjen Grotesk', 'Helvetica Neue', Arial, sans-serif`, bold, 32px (28px on phones). Text: `'Source Sans 3', 'Helvetica Neue', Arial, sans-serif`, 18px. Nothing smaller than 16px. Do not load web fonts.
- Sentence case. One gold button per email, at least 48px high.
- Declare `color-scheme: light dark`. Inline styles hold the day colours, and night colours are class rules with `!important`.
- Include both logos and show one per theme, with the day logo as the default. Hide the night logo from Outlook with `mso-hide:all`.
- The button works in desktop Outlook with a square `v:rect` in place of today's `v:roundrect`.

## 7. Technical considerations

**Critical files**

| File | Change |
| --- | --- |
| `backend/apps/emails/` | New app: service, template tag, shared and Wagtail templates, form, command, tests, docs |
| `backend/config/settings/base.py` | App order and Wagtail settings |
| `backend/apps/users/services.py`, `apis.py`, `tasks.py`, `conf.py` | Use `email_send`, fix the reset flow, fix the site name |
| `backend/apps/users/templates/users/emails/` | Restyle three emails, add password reset |
| `backend/apps/users/tests/test_email_templates.py` | Replace the Design 4 checks |
| `frontend/src/app/password-reset/` | New: request page, and `confirm/` page |
| `frontend/src/app/login/_components/LoginForm.tsx`, `frontend/src/lib/auth/terms-gate.ts` | Reset link, Terms gate exemption |
| `frontend/public/brand/`, `frontend/scripts/` | Logo PNGs and their script |

**Notes**
- Gmail ignores `prefers-color-scheme` and may adjust colours itself, so the day version must work alone.
- Wagtail renders the notification HTML outside its error handling, so a broken template would break "Submit for moderation". The tests must cover this.
- `proxy.ts` already lets `/brand/` skip the Terms gate, so the logos need no routing change.
- The logo is blocked by Cloudflare Access until launch (`site_access_enabled`). Until then, people see the text "AfroUrban".
- Ship the frontend and backend in the same release so the logo and reset pages exist when the first email goes out. There are no database migrations.
- No code uses `_debug`. Regenerate the OpenAPI files only if the schema changes.

**Documentation to update:** `apps/emails/docs/` (new), users `architecture.md` and `testing.md` (including the password reset section), `config/docs/AGENTS.MD`, the login route docs, new docs for the reset route, `docs/features.md`, an "Emails" section in the design guide and recipes, the root `AGENTS.md`, and the Design 4 mention in the legal `architecture.md`.

## 8. Verification and success metrics

**Automated tests**
- Every `*/emails/*.html` template has a matching `.txt`, and the reverse. Files starting with `_` are skipped.
- No module outside `apps/emails` imports Django's `send_mail`.
- Each member email sent has one `text/html` part. This check must fail, not skip, when the part is missing. The link appears in both parts, and the email address in neither.
- The HTML has the new colours and logo, and none of `Georgia`, `border-radius`, `text-transform` or `v:roundrect`.
- Every Wagtail notification template renders with our base, and submitting a legal page for moderation sends HTML.
- The CMS password reset sends HTML and text.
- The member reset response is identical for known and unknown addresses and has no token. The emailed token works once, then fails. A second request within 60 seconds sends nothing. Inactive accounts are refused. Old refresh tokens stop working after a reset.
- Frontend unit tests (Vitest) cover both forms and actions, including every state in requirement 23. A Playwright test covers the login link, the request page and an invalid link.

Run `task test:backend`, `task lint:backend` and `task typecheck:backend`. In `frontend/`, run lint, typecheck, unit tests, Playwright and `next build`.

**Manual checks**
1. Run `task up`, then `send_sample_emails`, and look at each email in Mailpit: day and night, 375px and desktop width, images blocked, and the text version.
2. Register, delete and restore an account, and follow each emailed link.
3. Reset a password from the login page through Mailpit, then log in with the new one. Check both pages in day and night themes and at phone width.
4. Submit a legal page for moderation in `/cms/`, and request a CMS password reset.
5. Before release, check real messages in Gmail (web and phone), Apple Mail and Outlook. Ask the maintainer before sending to any real address.

**Success metrics**
- 6 of 6 email types have HTML and text versions.
- No Design 4 styles remain in any email.
- Text contrast is at least 4.5:1 in both themes.
- No API response contains a reset token.
- A member can go from "Forgot your password?" to logged in without help.

## Changes made while building (2026-12-24)

- **Web processes load the Celery app** (`UsersConfig.ready`). Nothing queued tasks from a web request before, and without this the reset email would never reach the broker.
- **`LegalPage.full_url` returns the public address.** Wagtail's "page approved" email linked to "None", because the headless pages have no Wagtail site.
- **Sentry reports leave out query strings and the referrer**, which hold the tokens of emailed links.
- **CMS emails have the default heading "An update from the CMS"**, because Wagtail's templates set none.

## 9. To-do list

Work this design leaves for later:

- [x] **Choose a support email address.** `hello@afrourban.co` (2026-12-25). It is in the footer of every member email, and in the account deletion notices that tell people to act.
- [ ] **Make `hello@afrourban.co` receive mail.** `afrourban.co` had no MX record on 2026-12-25, so messages to it fail. Set up a mailbox or forwarding before release, without changing the Resend records.

## 10. Open questions

None.
