# TASK Infra, project docs & end-to-end check — Completion Summary

**Feature**: [Legal pages & ToS acceptance](../features/legal-pages/design.md) · **Completed**: 2026-12-18

## What was implemented

- The local backend start script (`backend/docker/start`, after merging main's infrastructure) runs `legal_bootstrap`. The production image runs `collectstatic` at build time, which collects the Wagtail admin assets.
- Docs:
  - the root `AGENTS.md`, `docs/features.md` and `docs/architecture.md`
  - backend setup and API endpoint docs
  - users, legal, frontend route and library docs
  - `infra/docs/setup.md`

## Production CMS access

- The Swarm gateway routes `/cms/` and `/documents/` on the Cloudflare Access admin hostname, and `AdminAccessMiddleware` verifies the Access JWT for them (403 without it, 404 on the public host).
- Production sets `WAGTAILADMIN_BASE_URL` from `ADMIN_HOSTNAME`.
- Covered by `infra/tests/test_gateway.py`, `backend/tests/test_admin_access.py` and `backend/tests/test_production_settings.py`.

## Not done


- The manual `task up` end-to-end run (publish v1, register, publish v2, re-accept, inspect the admin) was not performed. Automated backend, unit and Playwright tests cover each step separately.
- The infra env files are gitignored, so they were not edited. Every new setting has a working default and is documented.
