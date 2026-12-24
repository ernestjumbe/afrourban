# TASK 2.0: Password reset backend — Completion Summary

**Feature:** [Branded HTML emails](../features/html-emails/design.md) · [task list](../features/html-emails/tasks.md) (Phase 2)
**Date:** 2026-12-24

**Status:** Completed

- The API no longer returns the reset link, and every valid address gets the same answer.
- A Celery task creates the token and sends the email, at most once a minute for each account.
- Resetting revokes refresh tokens. Inactive accounts are refused. Logs hold no token or address.
- **Found and fixed:** web processes never loaded the project's Celery app, so the task could not have reached the broker. `UsersConfig.ready` now loads it.
- The OpenAPI files were regenerated. They were already out of date, so the diff also contains the legal endpoints.
