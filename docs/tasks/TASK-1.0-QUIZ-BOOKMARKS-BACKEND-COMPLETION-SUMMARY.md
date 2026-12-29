# TASK 1.0: Bookmarks in Django — Completion Summary

**Feature:** [Quiz bookmarks](../features/quiz-bookmarks/design.md) · [task list](../features/quiz-bookmarks/tasks.md) (Phase 1)
**Date:** 2026-12-29

**Status:** Completed. Built, not released.

## What was built

- `QuizBookmark` in `apps/quizzes`, with migration `0006_quiz_bookmarks`. It only adds a table.
- `GET /api/v1/quizzes/bookmarks/`: the caller's published bookmarks, newest first, with their progress.
- `GET`, `POST` and `DELETE /api/v1/quizzes/{quiz_id}/bookmark/`: ask, add and remove.
- Sample data: Amara has two saved quizzes. The sample Privacy Policy names bookmarks.

## Decisions

- **The status has its own endpoint.** `GET /quizzes/{quiz_id}/` is public and does not know who asks, so it stays as it was.
- **An unpublished quiz leaves the list but keeps its bookmark.** It comes back when the quiz is published again. `POST` answers `404` for it, like for an unknown quiz.
- **The list uses a subquery, not a join,** so that question counts stay right.
- **Private in admin and errors.** The admin's delete pages do not mention bookmarks, and Sentry gets no variables from the two bookmark modules.

## Main files

`models.py`, `selectors.py`, `serializers.py`, `urls.py`, `admin.py`, `seeds.py`, `bookmark_services.py` and `bookmark_apis.py` in `backend/apps/quizzes/`; `backend/apps/common/admin.py`; `backend/config/sentry.py`; `backend/apps/legal/seeds.py`; `seed_dev.py`.

## Checks

- Backend tests: 2,462 passed, 90 skipped.
- Ruff and mypy: no problems. `makemigrations --check`: nothing left to do.
