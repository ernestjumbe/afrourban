# TASK Wagtail foundation & legal models — Completion Summary

**Feature**: [Legal pages & ToS acceptance](../features/legal-pages/design.md) · **Completed**: 2026-12-18

## What was implemented

- Wagtail 7 (`wagtail = "^7.0"` in `backend/pyproject.toml`; 7.3.4 resolved). Wagtail 8 needs Django ≥ 5.2.
- Wagtail apps, `modelcluster` and `taggit` in `INSTALLED_APPS`.
- Settings: `WAGTAIL_SITE_NAME`, `WAGTAILADMIN_BASE_URL`, `LEGAL_REQUIRE_TERMS_ON_REGISTRATION`, `LEGAL_TRUST_X_FORWARDED_FOR`.
- Wagtail admin at `/cms/` and documents at `/documents/`. `wagtail.urls` is intentionally not mounted.
- New app `backend/apps/legal`:
  - `LegalIndexPage` and `LegalPage` (StreamField: heading, paragraph, anchored section)
  - `TermsVersion` and `TermsAcceptance`
  - migrations `0001_initial` and `0002_legal_editors_group`
  - an idempotent `legal_bootstrap` command

## Design decisions

- One page per document type, enforced in `LegalPage.clean()`. Reusing an older Terms version label is rejected.
- Page permissions for "Legal editors" are granted by `legal_bootstrap`, because the index page does not exist at migration time.

## Key files

- `backend/apps/legal/models.py`, `blocks.py`, `migrations/`, `management/commands/legal_bootstrap.py`
- `backend/config/settings/base.py`, `backend/config/urls.py`

## Testing

- `apps/legal/tests/test_models.py`, `test_bootstrap.py` and `test_cms_admin.py`:
  - the Wagtail admin loads
  - the add and edit forms render
  - anonymous users are sent to login
  - Wagtail serves no public pages
