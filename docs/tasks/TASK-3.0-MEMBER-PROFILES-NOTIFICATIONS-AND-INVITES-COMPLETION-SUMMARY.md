# TASK 3.0: Notifications and game invites in Django — Completion Summary

**Feature:** [Member profiles](../features/member-profiles/design.md) · [task list](../features/member-profiles/tasks.md) (Phase 3)
**Date:** 2026-12-26

**Status:** Completed

- `/api/v1/notifications/` lists notifications, counts the unread ones and marks them as read. One selector decides which are still true, for the list and the count. A daily task deletes them after 90 days.
- In the lobby a host can list and invite followers (`invitees/`, `invites/`), at most 20 for one game. Removing a player deletes their invite.
- The results of a finished game have a nullable `member` with the username and follow state. The test that searches every answer of a whole game checks that no username appears before the end.
- **Checked on PostgreSQL 17:** the tests of `quizzes`, `members`, `notifications` and `profiles`, with eight rounds of each race. With the profile locks switched off, those tests fail, so they do test the locks.
- **Decided while building:** staff get an empty list and a count of 0 instead of an error, because the bell is on every page. A game that stood still for 30 minutes counts as over in an invite.
