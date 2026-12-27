# TASK 1.0: Bookmarks in Django — Completion Summary

**Feature:** [Event bookmarks](../features/event-bookmarks/design.md) · [task list](../features/event-bookmarks/tasks.md) (Phase 1)
**Date:** 2026-12-27

**Status:** Completed

- `EventBookmark` links one user to one event, once. It goes with either of them, is not in the Django admin, and its text names nobody. Migration `0005_event_bookmark` only adds a table.
- `bookmark_services.py` adds and removes; both can be repeated and neither logs anything. `with_bookmarked` and `bookmarked_event_list` read, on top of `event_list`, so the time rule and the sorting are in one place.
- `GET /api/v1/events/bookmarks/`, and `POST` and `DELETE /api/v1/events/{event_id}/bookmark/`. Every full event has `is_bookmarked`, about the caller. The public summary and the members API have nothing about bookmarks.
- `seed_dev` gives Amara one upcoming and one past bookmark. If she removes both by hand, the next seed adds them again.
- **Checks:** 1,840 tests passed and 41 were skipped, `ruff`, `mypy` and `makemigrations --check` are clean. The event list still makes 2 queries, and so does the bookmark list, for 1 and for 20 events.
- **Found while building:** `DELETE` with a number too large for the database gave a server error. The service now looks the event up by its key, which copes.
- **Open:** the public OpenAPI schema includes the *components* of private endpoints. Generating `openapi-public.yaml` again would add `EventBookmark`, `EventBookmarkList` and `EventDetail.is_bookmarked` to it, but no path. The committed file was left as it was, as the task list asks, so it differs from the generator until `config/api_schema.py` filters components.
