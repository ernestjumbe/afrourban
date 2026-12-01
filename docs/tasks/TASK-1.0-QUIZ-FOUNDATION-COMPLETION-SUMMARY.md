# TASK 1.0: Quiz foundation - completion summary

**Feature**: Quiz app (backend) - [design](../features/quiz-app/design.md), [tasks](../features/quiz-app/tasks.md)
**Phase**: 1 - Foundation

## What was implemented

- New Django app `backend/apps/quizzes/`, registered in `INSTALLED_APPS` with a DEBUG `apps.quizzes` logger.
- `QUIZZES_ANSWER_GRACE_SECONDS` setting (default 2, env override) for the later answer-timing rule.
- Seven models and three enums in `models.py`, with `0001_initial.py`.
- `Conflict` (409) exception and `StaffModelPermissionMixin` / `STAFF_PERMISSION_CLASSES` in `exceptions.py` and `permissions.py`.
- `config/api_schema.py` now classifies `/api/v1/admin/quizzes/` as `staff` (`_STAFF_PREFIXES`).
- Test factories and helpers, model tests, permission tests.
- Component docs under `backend/apps/quizzes/docs/`.

## Design decisions

- Shared question bank through a `QuizQuestion` link table; one shared `Tag` table.
- Database-level guarantees: single correct choice per question, text-or-image choices, one in-progress attempt per user and quiz, question count of at least 2, time limit between 5 and 3600 seconds.
- The text-or-image check treats `""` as empty because `ImageField` stores `""` rather than NULL.
- Attempt history uses `PROTECT` so used quizzes, questions and choices cannot be deleted.
- Unmapped HTTP methods map to `quizzes.__unmapped__` so `HasPermission` fails closed.

## Key files

- `backend/apps/quizzes/{apps,models,exceptions,permissions}.py`, `migrations/0001_initial.py`
- `backend/apps/quizzes/tests/{factories,test_models,test_permissions}.py`
- `backend/apps/quizzes/docs/{AGENTS.MD,architecture.md}`
- `backend/config/settings/base.py`, `backend/config/api_schema.py`

## Testing done

- `poetry run pytest apps/quizzes -q`: 41 passed.
- Full backend: 254 passed; `ruff check .` and `mypy .` clean.
- `makemigrations --check --dry-run` reports no changes.
