# TASK 5.0: Browser tests, full check and shared docs — Completion Summary

**Feature:** [Site search](../features/site-search/design.md) · [task list](../features/site-search/tasks.md) (Phase 5)
**Date:** 2026-12-25

**Status:** Completed

## Checks

| Check | Result |
|---|---|
| Backend tests | 1,365 passed |
| Backend lint, types, missing migrations | Clean |
| Frontend unit tests | 549 passed |
| Frontend lint, types, production build | Clean |
| Browser tests as in CI, without Django | 37 passed, 6 skipped (they need Django) |
| Account, search and homepage browser tests with Django, three times each | 24 passed, with no published Terms (see below) |
| Infrastructure checks | Clean, 50 tests passed |

The checks ran on a separate PostgreSQL 17 database with the full place list and the seed data, not on the maintainer's local stack.

## PostgreSQL

`places_resolve` and `place_search` use the index on `key` for every lookup. The database spends about 1 ms or less on each. "Leeds", "London, Canada", "UK", "lon", "københavn" and "accra, gh" were checked.

## Known problem, not part of this feature

With published Terms, the account browser tests sometimes fail. After someone accepts the Terms, a page request that was already on its way can put the old session cookie back. The site then sends them to `/legal/accept` again, and a form they were saving can fail. Recordings of the failing tests show this, and the failures stopped when no Terms were published. The Terms and session code is the same as on `main`.

## For the maintainer

- The first release loads the place list by itself.
- Run `manage.py places_link` once in every environment that already has events.
