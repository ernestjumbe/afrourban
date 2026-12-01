# TASK 4.0: Quiz contracts and documentation - completion summary

**Feature**: Quiz app (backend) - [design](../features/quiz-app/design.md), [tasks](../features/quiz-app/tasks.md)
**Phase**: 4 - Contracts, documentation and quality gates

## What was implemented

- Route and schema contract tests: every one of the 32 operations resolves under `/api/v1/` and returns `401` unauthenticated; the same paths without `v1` return `404`; the internal schema has all 23 quiz paths with the exact methods and the right `x-access-scope`; the public schema has none.
- API reference: all 32 operations in `backend/docs/api/endpoints.md`, a "Quiz App" section in `backend/docs/api/README.md`.
- Backend and project docs updated (`backend/docs/*`, `docs/features.md`, `docs/architecture.md`, `AGENTS.md`), stating that there is no quiz frontend.
- OpenAPI artifacts regenerated: `openapi-internal.yaml` contains the quiz paths; `openapi-public.yaml` contains none of them.
- Component docs and `design.md` finalized with "Last Updated" notes.

## Design decisions

- Quiz routes are internal-schema only. The regenerated public file gains unreferenced quiz component schemas, as it already does for events; no quiz paths appear.
- A start that loses a concurrent race twice raises `Conflict` with the default code `conflict`; starting on an unpublished quiz is `404`.
- Design status moved to Implemented.

## Key files

- `backend/apps/quizzes/tests/{test_api_versioning,test_api_docs}.py`
- `backend/docs/api/{endpoints.md,README.md,openapi-internal.yaml,openapi-public.yaml}`
- `backend/docs/{AGENTS.MD,architecture.md,testing.md}`, `docs/{features,architecture}.md`, `AGENTS.md`

## Testing done

- Full backend suite: 965 passed. `ruff check .`, `mypy .`, `makemigrations --check` and `validate_api_deprecations` clean. `spectacular --validate` has 0 errors and 3 pre-existing operationId warnings (users and organizations).
- Nothing was failing before this feature.
