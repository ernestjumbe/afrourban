# TASK 3.0: Quiz taking - completion summary

**Feature**: Quiz app (backend) - [design](../features/quiz-app/design.md), [tasks](../features/quiz-app/tasks.md)
**Phase**: 3 - Quiz taking (user API)

## What was implemented

- Attempt services in `services.py`: `attempt_start`, `attempt_serve_next_question`, `attempt_answer`, `attempt_abandon`, with result dataclasses.
- Random question selection, and reshuffling of the same set when a user restarts after abandoning.
- Server-enforced per-question time limit with a grace period (`QUIZZES_ANSWER_GRACE_SECONDS`).
- Attempt selectors (list, detail with review prefetches, latest for user).
- User API at `/api/v1/quizzes/`: browse published quizzes and tags, quiz detail, start, list and view attempts, serve next question, answer, abandon (9 views).
- Results (`correct_count`, `score_percent`, review with `correct_choice_id`) only for completed attempts.

## Design decisions

- Starting an attempt abandons any in-progress attempt and returns `abandoned_attempt_id`. The same question set is reused in a different order; a repeated order is rotated by one position. After completion a fresh set is drawn.
- A late answer (past deadline plus grace) is recorded as `timed_out`, not correct, with no selected choice. A missed deadline never abandons the attempt.
- Attempt `409` codes: `quiz_unavailable`, `not_current_question`, `no_question_served`, `attempt_not_in_progress`.
- Attempts of other users are `404`; unpublished quizzes are `404` for browse and start.
- Views reload the attempt through `attempt_get_for_user` after each service call, so response shapes are consistent.

## Key files

- `backend/apps/quizzes/{services,selectors,serializers,apis,urls}.py`
- `backend/apps/quizzes/tests/{test_question_selection,test_services_attempts,test_selectors_attempts,test_api_browse,test_api_attempt_flow,test_api_attempt_rules}.py`
- `backend/apps/quizzes/docs/{AGENTS.MD,architecture.md}`

## Testing done

- Full backend suite: 862 passed. `ruff check .` and `mypy .` clean. `makemigrations --check` reports no changes.
- API tests cover browse filters and pagination, full attempt loops (perfect, all wrong, mixed), image choices, timing, ownership, anonymous access, and a leak test that no correct-answer data appears before completion.
- Time is simulated by moving `deadline_at` into the past; no test sleeps.
