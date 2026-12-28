# TASK 1.0: News about events in Django — Completion Summary

**Feature:** [Event change notifications](../features/event-change-notifications/design.md) · [task list](../features/event-change-notifications/tasks.md) (Phase 1)
**Date:** 2026-12-28

**Status:** Completed.

## What was built

- `Notification` has the kinds `event_changed` and `event_removed`, the fields `event`, `event_old` and `event_new`, and an `actor` that can be empty. Migration `notifications.0002_event_news`, with the check constraint `notifications_actor_unless_event`.
- `event_change_notify()` and `event_removal_notify()` in `apps/notifications/services.py`.
- `apps/events/announcements.py`: snapshots, and who is told. `event_update()` and the event form in the Django admin call it. A `pre_delete` signal on `Event` covers every deletion.
- The list, the unread count and the API show the new kinds. Staff get news about events and nothing about people.
- `HidePrivateRelationsMixin` in `apps/common/admin.py` keeps bookmarks and notifications off the delete pages of events, businesses and users.

## Decisions while building

- The two helpers that write a location for the audit moved from `events/services.py` to new `events/locations.py`, because `services.py` imports `announcements.py`.
- A removal locks the people it tells until the rows are saved. An error about a missing person would otherwise put that person's ID in the log.
- The API sends the times of a snapshot like its other times, ending in `Z`.
- The place in a notification is `EventNewsPlace` in the schema. It was first called `EventPlace`, which the events API already uses for something else.
- `category` is plain text in the API schema, because `notifications` must not import `events`.

## Checks

- SQLite: 1,899 tests passed, 65 skipped. `ruff`, `mypy` and `makemigrations --check` are clean.
- PostgreSQL 17: 1,378 tests of events, notifications, members, common and quizzes passed, none skipped, with 24 of simultaneous changes to an event.
- The lock on the event was removed on purpose to see whether a test notices. The first two concurrency tests did not, so a third was added: nobody is told about their own edit when somebody else edits at the same moment. It fails without the lock.
