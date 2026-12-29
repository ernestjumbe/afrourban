# TASK 4.0: Proof, shared docs and release notes: Completion Summary

**Feature:** [Quiz filters and tags](../features/quiz-filters/design.md) · [task list](../features/quiz-filters/tasks.md) (Phase 4)
**Date:** 2026-12-29

**Status:** Completed. Not released.

## Checks

| Check | Result |
|---|---|
| Backend tests, SQLite | 2422 passed, 90 skipped |
| Backend tests, PostgreSQL 17 | 1973 passed, 1 skipped |
| Ruff, mypy, `makemigrations --check` | Pass |
| Frontend unit tests | 1163 passed |
| ESLint, TypeScript, production build | Pass |
| Browser tests without Django, as in CI | 45 passed, 20 skipped |
| Browser tests with Django, events and Brand Spaces on | 63 passed, 1 skipped, 1 failed |

The one failure is `legal.spec.ts`, "does not gate the legal pages themselves". It expects a 404 because no Django serves the page, so it only passes without Django. It is older than this work.

## Checked by hand

On a separate stack with a fresh PostgreSQL database and the seed data:

- every filter alone, and topic, place and difficulty together; "West Africa" finds a quiz about Ghana; "UK" finds the United Kingdom;
- "Not played yet" hides a finished quiz and keeps an unfinished one;
- both themes, 375 px wide, keyboard only, JavaScript off, a long title, and Django stopped.

A database made and seeded on `main` was upgraded with `migrate` and `places_load`. Every published quiz then had a topic, and all 250 countries had a region. The code of `main` could still add tags on the upgraded database.

What the Django admin does with "General" is covered by its automated tests, not checked by hand.

## Defects found and fixed

- "Remove" stood too close to the name of the tag.
- The new browser test made quizzes without questions, and other tests tried to play them because they were the newest. They are now the oldest.

## After the release

1. Staff tag the existing quizzes: see [how to tag a quiz](../features/quiz-filters/tagging.md). Until then, members do not find them by place or period.
2. One release later, remove the list of tag names (`TAG_TOPICS`) from `frontend/src/lib/topics.ts`.
