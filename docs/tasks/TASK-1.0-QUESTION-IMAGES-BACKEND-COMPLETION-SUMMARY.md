# TASK 1.0: Question images in Django — Completion Summary

**Feature:** [Question images](../features/question-images/design.md) · [task list](../features/question-images/tasks.md)
**Date:** 2026-12-31

**Status:** Completed. Built, not released.

## What was built

- `Question.image`, `image_description` and `image_credit`, with a database constraint: no image without a description. Migration `quizzes/0008`.
- The upload kind `quiz_question` (1920 and 960 pixels), for staff who may change questions. Migration `images/0003`.
- Create, change and remove through the staff API and the Django admin. A new image through the API needs a new description and empties the old credit.
- The image in the served question, the live game, the review and the question of the day.

## Decisions

- `QuestionImageSerializer` leaves the credit out, so a new answer cannot leak it by accident. Only the review, the result of the question of the day and staff answers add it.
- The new columns are nullable, so the previous release can still save questions.
- Logs say only whether there is an image.

## What was checked

2690 backend tests, Ruff, mypy and `makemigrations --check` pass. Tests check that the credit is nowhere in the answer while a question is open, and that the countdown of a game shows nothing of the next image.
