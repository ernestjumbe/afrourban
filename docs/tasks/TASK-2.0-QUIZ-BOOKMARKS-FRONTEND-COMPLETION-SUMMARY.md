# TASK 2.0: Button, profile section and full list — Completion Summary

**Feature:** [Quiz bookmarks](../features/quiz-bookmarks/design.md) · [task list](../features/quiz-bookmarks/tasks.md) (Phase 2)
**Date:** 2026-12-29

**Status:** Completed. Built, not released.

## What was built

- The bookmark button on a quiz's page and on the result of a quiz played alone.
- "Saved quizzes" on one's own profile page: the first five, with "Only you see this."
- `/account/quizzes`: all of them, with "Remove" and "Undo", and a link in the account menu. For staff too.

## Decisions

- **One button for events and quizzes.** `BookmarkToggle` has the behaviour, and `BookmarkButton` and `QuizBookmarkButton` only name their actions. The tests of the event button pass without a change.
- **A failed status request leaves the button out.** The rest of the page works.
- **A removed row stays until the page is loaded again,** so that a wrong press can be undone.
- **Nothing here depends on the events switch.**

## Main files

`frontend/src/components/bookmark-button.tsx`, `frontend/src/lib/bookmarks.ts`, `frontend/src/app/quizzes/actions.ts`, `QuizBookmarkButton.tsx` and `SavedQuizRows.tsx` in `frontend/src/app/quizzes/_components/`, `SavedQuizzes.tsx` in the member page, and `frontend/src/app/account/quizzes/page.tsx`.

## Checks

- Vitest: 1,208 passed. TypeScript and ESLint: no problems. The production build works.
