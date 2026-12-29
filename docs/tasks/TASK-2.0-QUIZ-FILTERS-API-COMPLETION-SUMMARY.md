# TASK 2.0: Rules, filters and staff tools: Completion Summary

**Feature:** [Quiz filters and tags](../features/quiz-filters/design.md) · [task list](../features/quiz-filters/tasks.md) (Phase 2)
**Date:** 2026-12-29

**Status:** Completed

## What was built

- `quizzes_ensure_topic` gives "General" to published quizzes without a topic, after every change through the API or the Django admin.
- Filters on `GET /api/v1/quizzes/`: `country`, `region`, `length` and `not_played`. Words also find countries and regions. `GET /api/v1/quizzes/filters/` lists the choices.
- Staff set kind, colour, position and places, through the API and the Django admin. New admin filters find quizzes with only "General", no topic or no place.
- The seven seed quizzes use every filter.

## Decisions

- **Other names of countries match by word**, not by any part: "brit" finds Great Britain, "ritain" does not. Two letters count only in capitals.
- **Deleting several tags at once** in the admin leaves out the default topic with a warning. Django would otherwise refuse everything with a message about permissions.
- **`is_default`** is also in the staff tag answer, so staff can see why a tag cannot be deleted.
- **The seed quiz "Empires and Independence"** has 6 questions in a round instead of 5, so that the length "medium" finds something.
- **"African Books and Film"** is tagged with Nigeria only. Most of its questions are about Nigeria.
- The schema generator has a fixed name for the tag kinds (`TagKindEnum`).

## Checks

- Backend tests: 2422 passed on SQLite.
- PostgreSQL 17 (quizzes, members, notifications, events, images, places and `tests/`): 1973 passed, 1 skipped.
- Ruff, mypy and `makemigrations --check` pass.
