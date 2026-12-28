# Notifications

Tells members about follows, follow requests and game invites, and every user about changes to events they bookmarked, inside the site only. See the designs of [member profiles](../../../../docs/features/member-profiles/design.md) and [event change notifications](../../../../docs/features/event-change-notifications/design.md), and the [project orientation](../../../../docs/AGENTS.MD).

## Quick reference

- **Stack**: Django ORM, DRF, one daily Celery task.
- **Entrypoints**: [routes](../urls.py) under `/api/v1/notifications/` (signed-in users only), and `notifications.delete_old` in `CELERY_BEAT_SCHEDULE`.
- **Patterns**: HackSoft layout, as in the [events app](../../events/docs/AGENTS.MD).

## Structure

- [models.py](../models.py): `Notification`, its four kinds about people and two about events (`EVENT_KINDS`).
- [services.py](../services.py): `notification_create()` for people, `event_change_notify()` and `event_removal_notify()` for events, marking as read, and deleting after 90 days.
- [selectors.py](../selectors.py): `notification_list_for()`, which leaves out what is no longer true.
- [apis.py](../apis.py), [serializers.py](../serializers.py): list, unread count, read.
- [tasks.py](../tasks.py): the daily cleanup.

## Documentation

- [Architecture](architecture.md): when a notification is made, shown and removed.

## Key concepts

- Call `notification_create()` and `event_change_notify()` in the transaction of the change that causes them. `event_removal_notify()` comes after the commit.
- Never delete news about people because its cause ended. The selector hides it.
- Never update news about an event in place. Delete the unread row and create a new one, so that it gets a higher ID.
- News about an event has no actor, and nobody may learn who was told or how many: do not log it.
- The list and the count use the same selector, so the bell never counts something the page does not show.
- Nothing here imports `events`; `events` calls this app. `services.py` and `selectors.py` must not import from `quizzes` either. Only `apis.py` may.
