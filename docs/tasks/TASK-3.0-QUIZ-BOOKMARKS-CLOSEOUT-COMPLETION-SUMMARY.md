# TASK 3.0: Proof, shared docs and release notes — Completion Summary

**Feature:** [Quiz bookmarks](../features/quiz-bookmarks/design.md) · [task list](../features/quiz-bookmarks/tasks.md) (Phase 3)
**Date:** 2026-12-29

**Status:** Completed. Built, not released.

## Before release

1. **The product owner approves the Privacy Policy text,** and staff publish it in `/cms/`. The draft is in the [launch notes](../features/quizzes-only-launch/launch.md#privacy-policy): "Quizzes you bookmark", and small changes in "What we collect" and "When you delete your account".
2. **Release all three phases together.** Migration `0006` only adds a table.

**Know what a rollback does.** The previous release works on the new database, but cannot delete a quiz or an account that has quiz bookmarks, because it does not know the new table. This follows from how Django deletes rows and was not tried.

## What was checked

On a separate database (PostgreSQL 17) and separate ports, with a production build and events off, and a development server and events on:

- **Amara** bookmarked with the keyboard only, bookmarked on the result page, and found both on the profile and at `/account/quizzes`.
- **Kwame** opened Amara's profile and saw nothing about saved quizzes, in the text or in the page source.
- **Staff** used `/account/quizzes`. A quiz that was unpublished left Amara's list and came back when published.
- **Both themes** at 1280, 390 and 320 pixels, with a title of 199 characters: no sideways scrolling.
- **Backend stopped:** the error shows on all four topic colours and in the list, in both themes, with a contrast of at least 15:1. The label stays right and the button keeps the focus.

| Browser tests | Result |
|---|---|
| Without Django, as in CI | 46 passed, 21 skipped |
| With Django, events on (account, events, search, quizzes, members, homepage) | 37 passed, 1 skipped |
| With Django, events off (whole suite, production build) | 51 passed, 8 skipped, 8 failed |

**The 8 failures come from the test setup.** Four send pictures to a route that answers `404` in a production build, and pass on the development server. Four legal tests need the server's own `AUTH_SECRET` or no Django, and pass in the CI run.

Backend and unit test results are in the summaries of [phase 1](TASK-1.0-QUIZ-BOOKMARKS-BACKEND-COMPLETION-SUMMARY.md) and [phase 2](TASK-2.0-QUIZ-BOOKMARKS-FRONTEND-COMPLETION-SUMMARY.md).

## Found

- No defects in the feature. The new browser test first opened "Join a game" instead of a quiz, and was corrected.
- **Older problem, not fixed:** a superuser cannot open signed-in pages under `next start`. The login token lists every permission, so the session cookie is about 25 KB and Node answers `431` above 16 KB. Staff without superuser rights are not affected. The [event bookmarks summary](TASK-3.0-EVENT-BOOKMARKS-CLOSEOUT-COMPLETION-SUMMARY.md) found it too.
