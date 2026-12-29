# TASK 3.0: Filters and tag links on the site: Completion Summary

**Feature:** [Quiz filters and tags](../features/quiz-filters/design.md) · [task list](../features/quiz-filters/tasks.md) (Phase 3)
**Date:** 2026-12-29

**Status:** Completed

## What was built

- Filters on `/quizzes` for words, topic, place and difficulty, with length, period and "Not played yet" under "More filters". The whole choice is in the address.
- "More like this" on a quiz page, for signed-in and signed-out visitors.
- Quiz colours come from the colour that staff give a topic. The facts line names topics and places.
- `CollapsibleForm`, shared by `/search` and `/quizzes`. The form now also shows on a phone when JavaScript is off.

## Decisions

- **The tag schema has a file of its own** (`lib/quiz-tag.ts`), because quizzes, games and member profiles share it.
- **"Join with a code"** moved below the title, because the filters take the place beside it.
- **When the choices cannot be loaded**, the page still names a country in full ("Kenya"), with the names that the browser standard has.
- **"More like this" shows "General" too.** It is a real topic and leads to the other general quizzes.

## Checks

- Unit tests: 1163 passed. ESLint, TypeScript and the production build pass.
