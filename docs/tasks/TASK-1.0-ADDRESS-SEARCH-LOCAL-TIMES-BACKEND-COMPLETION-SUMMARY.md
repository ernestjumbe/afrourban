# Task 1.0: local times in Django

**Feature:** [address search, event form and local times](../features/address-search/design.md) · **Completed:** 2026-12-28 · **Branch:** `feat/address-search`

## What was built

- Every town in the standard list has a time zone and coordinates.
- Every event has a time zone, and the first and last day where it takes place. An event at a place takes the time zone of its town.
- The API accepts the clock at the event (`start_local`, `end_local`) as well as exact moments, and returns `timezone` in full events, the public summary and event news.
- Date searches use the days where the event is.
- `events_set_local_days` fills in existing events. It runs after `places_load` in every release and local start.
- The Django admin says that times are in UTC, shows the local days, and lets staff choose the time zone of an online event.

## Decisions made while building

These go into design.md in task 6.5.

1. **One list of known time zones**, `apps/common/timezones.py`, for places and events. A name is looked up in that list and not on disk, because some file systems accept `africa/lagos`, which browsers do not.
2. **`event_facts_equal()`** in the notifications services is the one comparison of snapshots. It leaves out the time zone.
3. **An event at a place without a link to the standard list** (from before the list) keeps its time zone, which is UTC unless staff changed it.
4. **A new time zone for an online event keeps the exact moments**, as a new place does.
5. **`places_link` ends with `events_set_local_days`**, because it links towns without `save()`.

## Key files

- `backend/apps/events/local_time.py`, `models.py`, `services.py`, `selectors.py`, `admin.py`
- `backend/apps/events/management/commands/events_set_local_days.py`
- `backend/apps/places/management/commands/places_build_data.py` and `places_load.py`
- Migrations `places.0002` and `events.0006`. Both only add columns that the previous release can leave out.

## The new town list

Rebuilt from GeoNames on 2026-12-28. Compared with the list of 2026-12-25: 31,758 towns, one fewer.

- Added: Labaro (Italy).
- Removed: Balassagyarmat (Hungary) and Hanjishart (India). Loading marks them inactive, so events and businesses that use them keep them.
- Respelled: Râşnov is now Râșnov.

## Checks

- Backend on SQLite: 1,966 passed, 65 skipped. `ruff check` and `mypy` clean, no missing migrations.
- PostgreSQL 17: 528 passed (events, places, notifications, members).
- `seed_dev` twice on an empty PostgreSQL database: both runs work, and `events_set_local_days` then finds nothing to change.
- Upgrade on PostgreSQL from a database that `main` made with its seed data: all 21 events got their days, those at a place got their town's time zone, every exact time and `updated_at` stayed the same, and no notification was added. A second run of the command changed nothing.
- Terraform `fmt`, `validate` and 6 tests, `shellcheck`, and 50 infra tests passed.

## Known limits

- **Release this together with phase 2.** Until then the pages still show times in UTC and say "Days are in UTC.", while the search already uses local days.
- An event that the previous release edits during a deploy can have old local days until the command runs again, at the next release.
- After a rollback the previous release loads its own, older list of towns.
