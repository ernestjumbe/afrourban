# TASK 2.0: Quiz authoring - completion summary

**Feature**: Quiz app (backend) - [design](../features/quiz-app/design.md), [tasks](../features/quiz-app/tasks.md)
**Phase**: 2 - Authoring (staff API and Django admin)

## What was implemented

- Authoring services for tags, questions, choices and quizzes (`services.py`), with activation, publication, frozen-structure and deletion rules, image validation and storage, and structured outcome logging.
- Selectors with "all of these tags" filtering, search, ordering allow-list, prefetches, and the `active_question_count` annotation (`selectors.py`).
- Staff API at `/api/v1/admin/quizzes/`: 14 `Admin*Api` views, 23 operations, serializers, pagination envelope, OpenAPI annotations, per-method Django model permissions.
- Django admin site for every model, with action-based state changes and locked inlines for published quizzes.
- Route wiring in `config/urls.py`.

## Design decisions

- State flags `is_active` and `is_published` change only through services (API and admin actions), never by direct edit.
- Coded conflicts (`409`) and validation errors (`400`) expose a top-level `code`: `question_not_ready`, `quiz_pool_too_small`, `quiz_structure_frozen`, `question_in_published_quiz`, `in_use`.
- Image replacement deletes the old file only after the database change succeeds.
- The 1000-character question limit is enforced in services because `TextField` does not enforce `max_length` in `full_clean()`.
- Serializers read `question_ids` and `quiz_ids` from the `quiz_questions` prefetch to avoid per-row queries.

## Key files

- `backend/apps/quizzes/{services,selectors,serializers,apis,urls,admin}.py`
- `backend/apps/quizzes/tests/{test_services_authoring,test_selectors_authoring,test_admin_site,test_api_admin_tags,test_api_admin_questions,test_api_admin_quizzes,test_api_admin_permissions}.py`
- `backend/config/urls.py`

## Testing done

- Full backend suite: 717 passed. `ruff check .` and `mypy .` clean. `makemigrations --check` clean.
- Permission matrix covers every staff operation for anonymous, non-staff, staff without permission, staff with the listed permission, non-staff with the permission, wrong permission and superuser.
