# TASK 2.0: News about events on `/notifications` — Completion Summary

**Feature:** [Event change notifications](../features/event-change-notifications/design.md) · [task list](../features/event-change-notifications/tasks.md) (Phase 2)
**Date:** 2026-12-28

**Status:** Completed

- The notification type is split by `kind`: `PeopleNews`, `EventChanged` and `EventRemoved`. TypeScript knows when `actor`, `event` and `event.new` are there.
- `EventNews.tsx` draws the square, the lines of FR-15 to FR-17 and "See event". `NotificationRows` still owns the unread mark, the time, the focus and the one gold button.
- The event's title is a link too, as a person's name is in the other rows.
- The lines below the title use the text font. It has every letter, so an old title or a place such as "Ọ̀ṣun" is never set in two fonts, and `displayFontClass` is only needed for the title.
- A removed event has a neutral square with an edge, because the panel colour hardly shows on the page.
- `/notifications`, `/account/events` (with and without bookmarks) and the share text for `notifications` have the new texts. The bell, `MarkRead`, the count route and the actions did not change.
- **Checks:** `eslint` and `tsc` clean, 887 unit tests passed, production build done. All with mocked answers from Django.
- **Not checked in this phase:** how the rows look in a browser. Task 3.4 does that, with both themes, phone width, the keyboard and a 255-character title.
