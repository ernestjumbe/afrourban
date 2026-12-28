# TASK 3.0: Proof, shared docs and release notes — Completion Summary

**Feature:** [Event change notifications](../features/event-change-notifications/design.md) · [task list](../features/event-change-notifications/tasks.md) (Phase 3)
**Date:** 2026-12-28

**Status:** Completed. Built, not released.

## Before release

1. **The product owner approves the Privacy Policy text and staff publish it in `/cms/` (FR-28).** It has not been published. It was checked against what was built, and the wording of the draft is unchanged. It replaces the unpublished text about bookmarks:

   > When you bookmark an event, we save that you did, so that we can show you your list and tell you on the site when the event changes or is removed. Other members and event organizers cannot see it. You can remove a bookmark at any time. We delete notifications after 90 days. One about a removed event keeps its title and time until then. If you delete your account, your bookmarks and notifications are deleted with it, after the 30 days in which you can still cancel.

2. Migration `notifications.0002_event_news` runs with the release. The previous release can still write its own kinds. While it runs, or after a rollback, it cannot delete an event that has notifications (design 7.1).

## Checks

- Backend: 1,899 passed, 65 skipped on SQLite. On PostgreSQL 17, 1,378 passed. `ruff` and `mypy` clean.
- Frontend: 887 unit tests passed. `eslint`, `tsc` and `task build:frontend` clean.
- Browser tests without Django, as in CI: 44 passed, 12 skipped.
- Browser tests with `E2E_DJANGO_MANAGE`: 55 passed, 1 failed. The failure is in `legal.spec.ts` ("does not gate the legal pages themselves"). It expects that no legal pages exist, and it passes without Django. The closeout of bookmarks reports the same limit.
- Design 7.10 by script in Chromium against the development server, on separate ports with a separate PostgreSQL 17 database, through the real Django admin: all steps passed. Also a staff account, both themes, 1280, 375 and 320 pixels, a title of 255 characters, and keyboard only.
- Saving an event with 1,000 bookmarks: 0.1 seconds by the service, 0.4 seconds through the admin form. Deleting it: 0.06 seconds.
- The backend log says nothing about who was told or how many.

## Defects found and fixed

- On a phone the button left the text a column of about 130 pixels. The button of event news now stands below the text there.
- The notifications API used the schema name `EventPlace`, which the events API already has, so the generated schema would have been wrong. It is `EventNewsPlace` now.
- A new test wrote cover images into `backend/events/`. It uses a temporary folder now.

## Known limits

- **Error reports can contain user IDs.** If telling people fails in production, Sentry gets the local variables of the code, and with them the list of IDs. Sentry is optional, and only people with access to it could see this. Turning off `include_local_variables` would prevent it, and make all other errors harder to find. This is for the product owner to decide.
- An editor who also bookmarked the event loses unread news about an earlier change by somebody else when they edit it. They have just seen the event.
- With the debug toolbar of the local settings, saving an event with 1,000 bookmarks in the admin fails, because the toolbar cannot format so long a query. Production does not have the toolbar.

## After the design review

The product owner asked for a design critique of the finished pages and approved its fixes. FR-15 and FR-22 in the design are updated.

- A new time or place also shows what it was before, in the muted colour. The time comes first, then the place, then the old title. With one change the heading says it.
- A removed event has a crossed-out calendar, because some changed events have no topic colour either.
- The picture stands beside the first line. On a phone the buttons of all rows stand below the text.
- `/account/events` links to the notifications.
- Checks after this: 889 frontend unit tests, lint, types and build; seven browser tests of notifications, bookmarks and members on PostgreSQL 17.
