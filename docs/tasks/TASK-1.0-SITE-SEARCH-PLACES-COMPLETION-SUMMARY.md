# TASK 1.0: Standard place list — Completion Summary

**Feature:** [Site search](../features/site-search/design.md) · [task list](../features/site-search/tasks.md) (Phase 1)
**Date:** 2026-12-25

**Status:** Completed

- The new `places` app holds 31,759 places and 250 countries, with about 325,000 names. The committed file is 2.5 MB.
- `places_load` runs when the local backend starts, in `seed_dev`, and in the release job. A failure stops the release.
- A full load took about 15 seconds on PostgreSQL 17. Place lookups use the index on `key` and took 3 to 10 ms.
- **Added to the design:** the place search lists whole-name matches first, and accepts a country or region after a comma. Without this, small towns such as Bo in Sierra Leone could not be picked.
- **Added to the design:** a country's name also wins over other names of towns. GeoNames lists "USA" as a name of a Japanese town.
- **Changed from the task list:** a staff name and a loaded name with the same key can both exist, so a newer list never conflicts with staff additions.
