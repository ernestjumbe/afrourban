# Legal

Legal pages (Terms of Service, Privacy Policy, Cookie Policy) edited in a Wagtail CMS, and an audit trail of which Terms of Service version each user accepted. See the [project orientation](../../../../docs/AGENTS.MD) and the [feature design](../../../../docs/features/legal-pages/design.md).

## Quick reference

- Stack: Wagtail 7 (headless; Django 5.1 rules out Wagtail 8), Django ORM, DRF, drf-spectacular, structlog.
- Entrypoints:
  - Editors use the Wagtail admin at `/cms/` (mounted in [config/urls.py](../../../config/urls.py)). `wagtail.urls` is **not** mounted, so Django never renders legal pages as HTML.
  - [routes](../urls.py) mount the API at `/api/v1/legal/`:
    - `GET pages/<document_type>/` (public)
    - `GET terms/status/` and `POST terms/accept/` (authenticated)
- Patterns: HackSoft layout (`apis.py`, `services.py`, `selectors.py`, `serializers.py`) as in the [events app](../../events/docs/AGENTS.MD).

## Structure

- [models.py](../models.py): `LegalIndexPage` and `LegalPage` (Wagtail pages), `TermsVersion`, `TermsAcceptance`, and the `LegalDocumentType` and `TermsAcceptanceSource` choices.
- [blocks.py](../blocks.py): the `LegalBodyBlock` StreamField (`heading`, `paragraph`, anchored `section`) and the allowed rich-text features.
- [signals.py](../signals.py): the `page_published` receiver that records new Terms versions.
- [services.py](../services.py): `terms_version_create_from_page` and `terms_accept`.
- [selectors.py](../selectors.py): `terms_version_current`, `legal_page_get_live` and `user_terms_status`.
- [serializers.py](../serializers.py), [apis.py](../apis.py), [urls.py](../urls.py): the three endpoints.
- [admin.py](../admin.py): read-only Django admin for versions and acceptances, plus `TermsAcceptanceInline`, which the users admin shows on each user.
- [exceptions.py](../exceptions.py): `Conflict` (409) and `terms_version_outdated()`.
- [utils.py](../utils.py): `get_client_ip` and `get_user_agent` for acceptance records.
- [management/commands/legal_bootstrap.py](../management/commands/legal_bootstrap.py): creates the index page and three draft pages, and gives the "Legal editors" group page permissions. It is idempotent.
- [migrations](../migrations/):
  - `0001_initial.py`
  - `0002_legal_editors_group.py`: the group with Wagtail admin access
- [tests](../tests/): page factories, plus model, signal, service/selector, API, bootstrap and CMS (page forms and images) tests.

## Documentation

- [Architecture](architecture.md): content model, versioning rules, acceptance flow, API contracts and integration with users.

## Key concepts

- A **TermsVersion** is created only when a `terms` page is published with a **new** `version` label. Republishing with the same label (to fix a typo) changes the content but asks no one to accept again.
- A user **needs acceptance** when a TermsVersion exists and they have not accepted the newest one.
- Acceptances are append-only and unique per (user, version). Admin screens are read-only.
