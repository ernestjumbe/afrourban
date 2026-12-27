# TASK 1.0: Age and usernames — Completion Summary

**Feature:** [Member profiles](../features/member-profiles/design.md) · [task list](../features/member-profiles/tasks.md) (Phase 1)
**Date:** 2026-12-26

**Status:** Completed

- Every account needs a username without `@`, checked at registration, in the Django admin, by `createsuperuser` and by the database. Old email usernames become `member_<id>`.
- Registration by password or passkey asks for a date of birth and refuses anyone under 13 before anything is saved or logged. A member can set the date once; staff correct it in the admin.
- `profile_is_private` and `with_privacy` decide the privacy in force: the member's choice, or under 18, or no date. The five new profile settings have database defaults, so the previous release can still insert profiles.
- `backend/docker/start` needs `DJANGO_SUPERUSER_USERNAME`. Without it the stack starts and prints what to add.
- **Checked on PostgreSQL 17:** both migrations on a database with email usernames, a profile inserted without the new columns, and a fresh start with and without the superuser's username.
- **Found while building:** pytest-django's `admin_user` creates a user without a username, so `backend/conftest.py` replaces it. The checked-in OpenAPI files lacked the multiplayer endpoints; regenerating them added those too.
