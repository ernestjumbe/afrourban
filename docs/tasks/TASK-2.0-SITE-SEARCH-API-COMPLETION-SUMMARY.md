# TASK 2.0: Search in the API — Completion Summary

**Feature:** [Site search](../features/site-search/design.md) · [task list](../features/site-search/tasks.md) (Phase 2)
**Date:** 2026-12-25

**Status:** Completed

- Events accept `search`, `place`, `date_from` and `date_to`. Businesses accept `place`, and their word search covers the town and country. Quizzes match every word against the title and tag names.
- Businesses and events link to a place in the standard list. An event's town must be in the list; a business's town is optional in the API.
- `places_link` links older events and lists those it could not match. `seed_dev` runs it.
- The Django admin event form uses the same town lookup as the API.
- The OpenAPI files were rebuilt. Apart from three help texts, the changes are additions.
- **Checked on PostgreSQL 17** with the seed data and the full list: "UK" and "United Kingdom" give the same events and businesses, "Leeds" gives only Leeds, and the address fallback works with brackets, dots and accents.
- **Limit:** the word search uses the database's own letter-case rules. SQLite, which the tests use, ignores case only for unaccented letters.
