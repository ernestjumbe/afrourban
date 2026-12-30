# Legal architecture

## Overview

Wagtail is used **headless**: staff edit legal pages in the Wagtail admin (`/cms/`), and the Next.js frontend reads published content from `GET /api/v1/legal/pages/<document_type>/` and renders it. The same app records each Terms of Service version and every user's acceptance of one.

## Key design decisions

- **Headless, not Wagtail-rendered.**
  - Only `wagtail.admin.urls` (`/cms/`) and `wagtail.documents.urls` (`/documents/`) are mounted. The frontend owns presentation (the "Two looms" design system), and the API owns the content contract.
  - A drf-spectacular preprocessing hook (`config.api_schema.exclude_non_api_endpoints`) keeps Wagtail's internal `/cms/api/` views out of the API schema.
- **Public address.** Wagtail has no site for these pages, so `LegalPage.get_full_url` returns `<public site>/legal/<document_type>`. The "page approved" email links to it. Staff emails are described in [emails](../../emails/docs/architecture.md).
- **Wagtail 7, not 8.** Wagtail 8 requires Django ≥ 5.2, and the project pins Django 5.1.2. `pyproject.toml` pins `wagtail = "^7.0"`.
- **CMS search index.** `wagtail.search` must stay in `INSTALLED_APPS`: Wagtail updates its index whenever an image, document or page is saved, and saving an image in `/cms/images/` crashes without it.
  - Do not add `modelsearch` as well. `wagtail.search` is a version of it, and Wagtail refuses to run with both.
  - The index is in the project's own database, which is Wagtail's default, so `WAGTAILSEARCH_BACKENDS` is not set.
  - Content that was last saved while the app was missing is not in the index. After the first release with the app, run `python manage.py update_index` once to add it.
- **One page per document type.** `LegalPage.clean()` rejects a second page with the same `document_type`. `LegalIndexPage.max_count = 1`, and `LegalPage` may only live under it.
- **Version labels are editor-controlled.** The label is free text (e.g. `2026-12-01` or `1.2`).
  - Publishing a `terms` page with a label that has not been recorded creates a `TermsVersion` (signal → `terms_version_create_from_page`).
  - Keeping the current label is allowed and is treated as a typo fix.
  - Reusing an *older* label is rejected by `LegalPage.clean()`.
- **Immutable audit trail.**
  - `TermsVersion` links to the exact Wagtail `Revision` that was published (`PROTECT`).
  - `TermsAcceptance` stores user, version, time, IP, user agent and source (`registration` or `reaccept`), with a unique (user, version) constraint.
  - The Django admin for both is read-only.
- **IP capture is proxy-aware only on request.** `get_client_ip` uses `REMOTE_ADDR` unless `LEGAL_TRUST_X_FORWARDED_FOR` is on. Only turn it on behind a proxy that overwrites `X-Forwarded-For`.

## Component relationships

1. An editor publishes a page in `/cms/`, which fires Wagtail's `page_published`. [signals.py](../signals.py) calls `terms_version_create_from_page`.
2. [selectors.py](../selectors.py) `terms_version_current()` is the newest `TermsVersion` by `published_at`. `user_terms_status()` compares it with the user's latest acceptance.
3. Registration ([users serializers](../../users/serializers.py) and [`user_create`](../../users/services.py)):
   - The serializer requires `accept_terms: true` and `terms_version` equal to the current version once one exists. A stale version raises 409 `terms_version_outdated`.
   - `user_create` records the acceptance in the same transaction.
   - Controlled by `LEGAL_REQUIRE_TERMS_ON_REGISTRATION` (default on). The check is skipped while no version exists.
4. JWT ([users claims](../../users/claims.py)):
   - Login tokens carry `terms_needs_acceptance`.
   - `CustomTokenRefreshSerializer` recomputes it on every refresh, because SimpleJWT otherwise copies claims from the refresh token.
5. The frontend proxy redirects users whose session has the flag to `/legal/accept`, which calls `POST /api/v1/legal/terms/accept/`.

## API contracts

| Method | Path | Auth | Response |
|---|---|---|---|
| GET | `/api/v1/legal/pages/{document_type}/` | none (public schema) | `200 {title, document_type, version, effective_date, summary_of_changes, last_published_at, body}`. `404` if unknown or unpublished |
| GET | `/api/v1/legal/terms/status/` | JWT | `200 {current_version, accepted_version, accepted_at, needs_acceptance}` |
| POST | `/api/v1/legal/terms/accept/` | JWT | `201 {version, accepted_at}`. `409 code=terms_version_outdated` if `version` is not current. `400` if no version is published |

`body` is a list of `{type, id, value}`:

- `heading`: `value` is a string.
- `paragraph`: `value` is HTML. Internal links are expanded with `expand_db_html`.
- `section`: `value` is `{anchor, title, body}`, where `body` is HTML.

The frontend sanitises all HTML before rendering.

## Data model

- `LegalPage(Page)`: `document_type`, `version`, `effective_date`, `summary_of_changes`, `body` (StreamField).
- `TermsVersion`: `version` (unique), `page` → LegalPage, `page_revision` → `wagtailcore.Revision`, `effective_date`, `published_at`.
- `TermsAcceptance`: `user` → user (CASCADE), `terms_version` → TermsVersion (PROTECT), `accepted_at`, `ip_address`, `user_agent` (≤ 512), `source`.

## Patterns in use

- Business logic lives in services and selectors. The signal handler is a one-line adapter, so tests can call the service directly.
- Tests publish through `page.save_revision().publish()` (see [tests/factories.py](../tests/factories.py)) so that the real Wagtail signal path runs.
- Local startup runs `legal_bootstrap`, which creates three **draft** pages. Nothing is public, and no Terms version exists, until an editor publishes. Releases do not run it: in production it is run once by hand ([first deploy, step 10](../../../../infra/docs/deployment.md#10-create-the-admin-user-and-the-legal-pages)).
