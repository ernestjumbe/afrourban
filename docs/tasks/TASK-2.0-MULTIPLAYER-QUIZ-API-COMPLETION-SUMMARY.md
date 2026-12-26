# TASK 2.0: API and staff pages — Completion Summary

**Feature:** [Multiplayer quiz](../features/multiplayer-quiz/design.md) · [task list](../features/multiplayer-quiz/tasks.md) (Phase 2)
**Date:** 2026-12-26

**Status:** Completed

- Nine routes under `/api/v1/quizzes/`, all for signed-in users and absent from the public schema.
- Looking up and joining share a limit of 20 requests a minute for each user. Syncs have no limit.
- A sync takes at most 14 database queries, with two players or six.
- Staff see games (read-only) and name reports, with "Mark as handled", in the Django admin.
