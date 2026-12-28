# Task 1.0: "Brand Space" in everything from Django

**Feature:** [Brand Space rename](../features/brand-space-rename/design.md) · **Completed:** 2026-12-28 · **Branch:** `feat/brand-space-rename`

## What was changed

- Messages of `organizations` and `events` say "Brand Space" (FR-15). Error codes are the same.
- In the admin, the app, the model, the type and the host of an event have the new name. The event list says "Brand Space" or "Person".
- Image kinds and the sample Terms and Privacy text use the new name.
- Three migrations named `brand_space_labels`: `organizations/0005`, `events/0008` and `images/0002`.
- Both OpenAPI files: two descriptions differ, nothing else.

## Decisions

- `EventAdmin.organizer` shows the words. `Event.organizer_type` still gives the API `organization` or `person`.
- Help texts of the API that only developers read still say "organization", as the API itself does.

## Results

- `sqlmigrate` on PostgreSQL shows only `(no-op)` for all three. `makemigrations --check` finds nothing.
- 2312 tests passed and 90 were skipped. Ruff and mypy found nothing.
- New tests: `organizations/tests/test_admin.py` and `events/tests/test_admin_list.py`.
