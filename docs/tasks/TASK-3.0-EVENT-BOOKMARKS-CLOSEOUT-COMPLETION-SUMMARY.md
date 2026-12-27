# TASK 3.0: Proof, shared docs and release notes — Completion Summary

**Feature:** [Event bookmarks](../features/event-bookmarks/design.md) · [task list](../features/event-bookmarks/tasks.md) (Phase 3)
**Date:** 2026-12-27

**Status:** Completed. Built, not released.

## Before release

1. **The product owner approves the Privacy Policy text and staff publish it in `/cms/` (FR-28).** It has not been published. The draft in the design matches what was built, so the wording is the same:

   > When you bookmark an event, we save that you did, so that we can show you your list. Other members and event organizers cannot see it. You can remove a bookmark at any time. If you delete your account, your bookmarks are deleted with it, after the 30 days in which you can still cancel.

2. Migration `events.0005_event_bookmark` runs with the release. It only adds a table.

## Checks

- Backend: 1,840 tests passed, 41 skipped; `ruff` and `mypy` clean. Frontend: 865 unit tests passed; `eslint`, `tsc` and the production build clean.
- Browser tests as in CI, without Django: 44 passed, 11 skipped, in two full runs. In an earlier full run `member-profiles.spec.ts` ("notifications lead to the login and back") failed on all three tries. It passed alone, on `main`, and in both later runs. The cause was not found.
- Browser tests with Django: the bookmark, account, member, multiplayer, password and search specs pass. Four tests in `legal.spec.ts` fail in that setup, because they need the server that Playwright starts itself, without Django; they pass there.
- By script in Chromium against a production build and PostgreSQL 17, on separate ports: both places with a button, the profile, `/account/events` with 28 bookmarks, undo by keyboard, both themes at 1280 and 375 pixels, a very long title, and another member's view. Staff were checked with an account that is staff but not superuser.
- With the backend stopped, the button keeps its state and the message can be read on the four topic colours and in the list, in both themes.
- Deleting an organization took its bookmarked event off the list without an error.

## Found, and not part of this feature

- **A superuser cannot open signed-in pages under `next start`.** The login token lists every permission, so the session cookie is about 24 KB and Node answers `431` above 16 KB. `/account/profile` fails in the same way.
- On a white panel in the day theme, the mark of events without a topic colour ("Other") cannot be seen. The host's panel on the event page already had this.
- `docs/architecture.md` still says that no frontend uses the quizzes.
