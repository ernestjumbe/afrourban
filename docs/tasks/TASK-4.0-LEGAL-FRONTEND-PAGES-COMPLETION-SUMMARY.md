# TASK Frontend legal pages — Completion Summary

**Feature**: [Legal pages & ToS acceptance](../features/legal-pages/design.md) · **Completed**: 2026-12-18

## What was implemented

- `/legal/[slug]` server pages (terms, privacy, cookies) with 5-minute ISR and the Story Detail layout.
- A server-side fetch validated by Zod.
- HTML sanitised with `sanitize-html` (new dependency).
- A table of contents built from section anchors.
- Footer legal links from `legalNavigation` in `site-config.ts`.

## Key files

- `frontend/src/app/legal/[slug]/page.tsx`, `_components/`, `_lib/`
- `frontend/src/components/page-shell.tsx`
- `frontend/src/lib/site-config.ts`
- `frontend/src/app/globals.css` (`legal-*` classes)

## Testing

- `tests/unit/legal/legal-lib.test.ts`.
- `next build` passes: `/legal/*` is SSG with revalidation.
