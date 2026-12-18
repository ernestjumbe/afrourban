# TASK Infra, project docs & end-to-end check — Completion Summary

**Feature**: [Legal pages & ToS acceptance](../features/legal-pages/design.md) · **Completed**: 2026-12-18

## What was implemented

- The local backend start script (`backend/docker/start`, after merging main's infrastructure) runs `legal_bootstrap`. The production image runs `collectstatic` at build time, which collects the Wagtail admin assets.
- Docs:
  - the root `AGENTS.md`, `docs/features.md` and `docs/architecture.md`
  - backend setup and API endpoint docs
  - users, legal, frontend route and library docs
  - `infra/docs/setup.md`

## Not done

- Production does not route `/cms/` yet: the gateway sends only `/admin/` and `/static/` on the Cloudflare Access admin hostname to Django, and `config/admin_access.py` protects only `/admin/`. Adding `/cms/` needs both changed.

- The manual `task up` end-to-end run (publish v1, register, publish v2, re-accept, inspect the admin) was not performed. Automated backend, unit and Playwright tests cover each step separately.
- The infra env files are gitignored, so they were not edited. Every new setting has a working default and is documented.
