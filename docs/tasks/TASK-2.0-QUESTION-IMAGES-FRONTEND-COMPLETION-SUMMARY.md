# TASK 2.0: Question images on the site — Completion Summary

**Feature:** [Question images](../features/question-images/design.md) · [task list](../features/question-images/tasks.md)
**Date:** 2026-12-31

**Status:** Completed. Built, not released.

## What was built

- `QuestionImage` (`frontend/src/app/quizzes/_components/QuestionImage.tsx`): the image, the larger view with zoom, and the credit. It is used when playing alone, in live games, in the reviewed answers and in the question of the day.
- `toPublicQuestion` makes the addresses of a question and its choices public in one place. It replaces `toPublicChoice`.

## Decisions

- The height of its space is fixed, so the answers never move when the image arrives.
- The larger view is a native `dialog`, which handles Escape and focus.
- After a design critique, the image stands beside the question on a computer, so that the answers stay on the screen ([what changed](../features/question-images/design.md#after-the-design-critique-2026-12-31)).
- All new fields may be missing, so the site works with the previous backend during a release.

## What was checked

1240 unit tests, the type check, lint and the production build pass.
