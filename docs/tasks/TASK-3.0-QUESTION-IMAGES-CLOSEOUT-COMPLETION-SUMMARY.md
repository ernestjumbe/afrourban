# TASK 3.0: Question images, browser tests and closeout — Completion Summary

**Feature:** [Question images](../features/question-images/design.md) · [task list](../features/question-images/tasks.md)
**Date:** 2026-12-31

**Status:** Completed. Built, not released.

## Before release

**Do not add question images until it is clear that the release stays.** After a rollback, the previous release does not know the new field. Its cleanup at 04:00 UTC would delete images added in the admin during the last day ([design 7.7](../features/question-images/design.md#77-release)).

## What was built

- `frontend/tests/e2e/question-images.spec.ts`, which makes and removes its own quizzes.
- The staff guide [how to add an image to a question](../features/question-images/writing.md).
- Updated shared docs and design guides.

## What was checked in the running site

- The new browser test, at phone and computer width: nothing moves when the image arrives, zoom, Escape and focus, the credit only at the end, and the view closing when time runs out.
- The existing quiz, filter, bookmark, live game and home page tests. One filter test failed twice at sign-in, because the development server was slow (12 seconds for one login). It then passed twice in a row.
- By screenshot: wide, tall and very small images, picture answers, the review and the question of the day, on a phone by day and a computer at night. The live game by night on a computer.
- In the Django admin with the real worker: a missing description is refused, an image is added, and "Clear" empties both texts.

## Only a person can check

- Zooming and scrolling the larger view in iOS Safari and Android Chrome
- VoiceOver
- A slow connection

## Found while building

See [design section 10](../features/question-images/design.md#10-found-while-building).
