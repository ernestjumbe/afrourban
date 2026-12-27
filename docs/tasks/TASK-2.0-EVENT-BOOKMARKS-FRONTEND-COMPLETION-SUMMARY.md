# TASK 2.0: Button, profile section and full list — Completion Summary

**Feature:** [Event bookmarks](../features/event-bookmarks/design.md) · [task list](../features/event-bookmarks/tasks.md) (Phase 2)
**Date:** 2026-12-27

**Status:** Completed

- `BookmarkButton` works like `FollowButton`, without a question. It is on the event page, also after the event has ended, and in the opened details in the weekly list. Signed-out visitors do not see it.
- `BookmarkedEvents` is on one's own profile page only. On anyone else's page nothing about bookmarks is even requested. An error that both lists share is said once.
- `/account/events` has both lists, each with its own page number, and is in the account menu for staff too. A removed bookmark keeps its row until the page is loaded again.
- `EventRows` takes `renderAction`. Without it, rows are as before.
- The actions do not call `revalidatePath`; the button's `refreshes` does that work where it is wanted.
- **Checks:** `eslint` and `tsc` clean, 865 unit tests passed, production build done.
- **Found while building:** one more test held the staff account menu (`members/account-pages.test.tsx`), and was updated. Only four test files needed the new event field, not six.
