# TASK 5.0: Preview, full check and closeout — Completion Summary

**Feature:** [Branded HTML emails](../features/html-emails/design.md) · [task list](../features/html-emails/tasks.md) (Phase 5)
**Date:** 2026-12-24

**Status:** In progress. 5.5 waits for the maintainer.

## Checks

| Check | Result |
| --- | --- |
| Backend tests, Ruff, mypy | 1,209 passed, clean |
| Frontend unit tests, ESLint, TypeScript | 396 passed, clean |
| Playwright | 36 passed, 4 skipped |
| `next build` | Passed |
| `task infra:validate` | Passed |

By hand, on a temporary stack with a real Celery worker and Mailpit: verification, deletion and restore, the full password reset, CMS moderation and CMS password reset. Emails were viewed in Chromium in day and night colours, on phone and desktop, and with images blocked.

## Left for the maintainer

- Restart the local Celery worker, so that it knows the new task.
- Run `terraform apply` for the sender name.
- Check real messages in Gmail, Apple Mail and Outlook before release (5.5). Outlook's button has not been seen in Outlook.
- Make the support address `hello@afrourban.co` receive mail: the domain has no MX record (design to-do list).
