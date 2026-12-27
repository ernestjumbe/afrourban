# Notifications

Tells members about follows, follow requests and game invites, inside the site only. See the [feature design](../../../../docs/features/member-profiles/design.md) and the [project orientation](../../../../docs/AGENTS.MD).

## Quick reference

- **Stack**: Django ORM, DRF, one daily Celery task.
- **Entrypoints**: [routes](../urls.py) under `/api/v1/notifications/` (signed-in users only), and `notifications.delete_old` in `CELERY_BEAT_SCHEDULE`.
- **Patterns**: HackSoft layout, as in the [events app](../../events/docs/AGENTS.MD).

## Structure

- [models.py](../models.py): `Notification` and its four kinds.
- [services.py](../services.py): `notification_create()`, marking as read, and deleting after 90 days.
- [selectors.py](../selectors.py): `notification_list_for()`, which leaves out what is no longer true.
- [apis.py](../apis.py), [serializers.py](../serializers.py): list, unread count, read.
- [tasks.py](../tasks.py): the daily cleanup.

## Documentation

- [Architecture](architecture.md): when a notification is made, shown and removed.

## Key concepts

- Call `notification_create()` in the transaction of the change that causes it.
- Never delete a notification because its cause ended. The selector hides it.
- The list and the count use the same selector, so the bell never counts something the page does not show.
- `services.py` and `selectors.py` must not import from `quizzes`. Only `apis.py` may.
