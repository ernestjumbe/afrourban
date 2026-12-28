# Event change notifications: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

People can bookmark events, but are not told when one moves or disappears, so they could go to the wrong place on the wrong day. This list builds the approved design: news in the bell and on `/notifications` when a bookmarked event's time, place or title changes, or when an upcoming one is removed.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means requirement n in design.md section 4. "Design 7.3" means section 7.3 there.
- Every task includes its own tests. A task is done when its tests pass.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** Phase 1 and Phase 2 can run at the same time, because Phase 2 works against the contracts below with mocked responses. Phase 3 needs both.
- **Branch:** `feat/event-change-notifications`, from `main`, with design.md, this file and the changed bookmarks design as the first commit. Release all phases together. Commit and push only when the maintainer asks.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task after the group.
3. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 3.

## Found while planning

Checked against the code on 2026-12-28. Task 3.6 adds them to design.md.

1. **The admin form can tidy a town's name.** Saving an old event that has no `place` looks the town up and may change its spelling, also when staff only edited the description. People are then told of a new place. Accepted: `places_link` has already linked nearly all events.
2. **SQLite ignores row locks.** Tests of two edits at once only run on PostgreSQL, as in `apps/members/tests/test_concurrency.py`. CI skips them, so run them by hand.
3. **The public API schema file must not change.** The generator also puts components of private endpoints in it. Keep only the new `openapi-internal.yaml`.
4. **No command edits an event.** The browser test has to send a few lines of Python to `manage.py shell`.
5. **The test helper for notifications builds every kind with one function.** With separate types for people and events it has to be split.

## Shared contracts (fixed; parallel work relies on them)

**Snapshot** (JSON): `{"title": str, "start_at": ISO text, "end_at": ISO text, "location": {type, web_url, country, state, city, postcode, venue, street}}`. Without `location` for a removal.

**Backend**, keyword arguments only:

- `notifications/models.py`: kinds `EVENT_CHANGED` and `EVENT_REMOVED`; fields `event`, `event_old`, `event_new`; `actor` can be empty; check constraint `notifications_actor_unless_event`.
- `notifications/services.py`:
  - `event_change_notify(*, recipient_ids, event, old, new) -> None`
  - `event_removal_notify(*, recipient_ids, old) -> None`
- `events/announcements.py`:
  - `event_snapshot(*, event) -> dict[str, Any]`
  - `event_change_announce(*, event_id, old, actor) -> None`
  - `event_removal_announce(*, event) -> None`
- `common/admin.py`: `HidePrivateRelationsMixin`.

`notifications` never imports `events`.

**API**, `GET /api/v1/notifications/`. For the four old kinds `event` is `null` and nothing else changes. For the two new kinds `actor`, `quiz_title`, `invite_state` and `game_code` are `null`, and `event` is:

| Field | `event_changed` | `event_removed` |
|---|---|---|
| `id`, `category` | number, text | `null` |
| `changed` | some of `"title"`, `"time"`, `"place"`, in that order | `[]` |
| `old` | `title`, `start_at`, `end_at`, `place` | the same, with `place: null` |
| `new` | the same four | `null` |

`place` is `{"type", "venue", "city", "country"}`. Street, postcode, state and web address are never sent.

**Frontend**, `app/notifications/`:

- `_lib/schemas.ts`: `NotificationItem = PeopleNews | EventNewsItem`, told apart by `kind`.
- `_components/EventNews.tsx`: `EventPicture`, `EventText` and `EventActions`, each with the prop `item: EventNewsItem`.

## Tasks

### Phase 1: News about events in Django

**Status**: Completed
**Progress**: 9/9 tasks complete (100%)
**Phase Started**: 2026-12-28 00:32:25 UTC+1
**Phase Completed**: 2026-12-28 00:54:36 UTC+1

- [x] 1.0 Tell bookmark holders about changes and removals
  - **Relevant Documentation:**
    - `backend/apps/notifications/docs/AGENTS.MD`, `backend/apps/notifications/docs/architecture.md` - when a notification is made, shown and removed
    - `backend/apps/events/docs/AGENTS.MD`, `backend/apps/events/docs/architecture.md` - event updates, audit and bookmark privacy
    - `backend/apps/members/docs/architecture.md` - who has a profile page
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md` - backend layout
    - `backend/docs/testing.md` - running tests, also on PostgreSQL
    - `backend/docs/api/README.md`, `backend/docs/api/endpoints.md` - endpoint list and schema files
    - `docs/features/event-change-notifications/design.md` - sections 4 and 7.1 to 7.6
    - `docs/features/event-bookmarks/design.md` - privacy rules (section 4.5)
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - [x] 1.1 Extend the `Notification` model and generate migration `0002` (design 7.1).
    - `EVENT_CHANGED = "event_changed"`, `EVENT_REMOVED = "event_removed"`. `event` is a nullable `CASCADE` key to `"events.Event"` with `related_name="notifications"`. All new columns are nullable.
    - Keep `__str__` as it is: no names, no event title.
    - Test in new `tests/test_models.py`: an event kind with an actor is refused, one of the old kinds without an actor is refused, and deleting the event deletes its `event_changed` rows.
    - Run `makemigrations --check --dry-run` and all existing notification, member and quiz tests.
    - **Notes**: Also added `EVENT_KINDS` next to the kinds, for the constraint, the selector and the services.
    - **Started**: 2026-12-28 00:32:25 UTC+1 · **Completed**: 2026-12-28 00:33:31 UTC+1 · **Duration**: 1 min
  - **Parallel Group A** (after 1.1 completes):
    - [x] 1.2 Write the two services in `notifications/services.py` (design 7.3). Owns that file and new `tests/test_event_services.py`.
      - `event_change_notify`: lock and read **all unread** `event_changed` rows of the event, delete them, then create new rows for `recipient_ids`. Keep each person's earlier `event_old`. Create nothing when it equals `new`.
      - **Never update a row in place**: reading marks every ID up to the newest one shown.
      - `event_removal_notify`: create rows only for users who still exist.
      - Use `bulk_create(batch_size=500)`. Do not use `notification_create`. Do not log who was told or how many.
      - Test: two changes give one row with the first old and the last new facts; a change that is undone leaves none; a row that was read stays and a second one is made; other events and other people are untouched; a member who no longer bookmarks loses the old unread row; an ID that does not exist is skipped for removals.
      - **The most important test:** note the ID of the row, change the event again, call `notifications_mark_read` with the noted ID, and check that the news is still unread (FR-10).
      - Test that 1 and 20 recipients need the same number of queries.
      - **Notes**: One locked read gives both the rows to delete and what each person last knew.
      - **Started**: 2026-12-28 00:33:31 UTC+1 · **Completed**: 2026-12-28 00:35:52 UTC+1 · **Duration**: 2 min
    - [x] 1.3 Show the new kinds. Owns `notifications/selectors.py`, `serializers.py`, `apis.py`, `tests/test_selectors.py` and `tests/test_api.py` (design 7.5).
      - Selector: the rules about people (`is_member`, `actor__in`) apply only to the four old kinds. `event_changed` needs the caller's bookmark, through `user.event_bookmarks`. `event_removed` has no condition.
      - API: add `event`, and let `actor` be `null`. Work out `changed` from the full stored locations. Skip empty actors in the member summaries.
      - Create rows directly in the tests, so that this does not wait for 1.2.
      - Test: removing the bookmark hides the change and the count follows; staff see event news and nothing about people (FR-20); blocking someone does not hide event news; no street, postcode, state or web address in the answer; only a new street still gives `"place"`; the answer of a removal; the four old kinds as before plus `event: null`; the same number of queries for 1 and 20 rows.
      - **Notes**: Snapshot times are sent like the other times of the API (ending in `Z`). `category` is plain text in the schema, because `notifications` must not import `events`.
      - **Started**: 2026-12-28 00:33:31 UTC+1 · **Completed**: 2026-12-28 00:35:08 UTC+1 · **Duration**: 2 min
    - [x] 1.4 Hide bookmarks and notifications on the admin's delete pages (FR-26, design 7.6). Owns new `common/admin.py`, `common/tests/test_admin.py`, `organizations/admin.py` and `users/admin.py`.
      - The mixin overrides `get_deleted_objects()`. It takes both models out of the nested list, at every depth and without leaving empty lists, and out of the counts. Find the models with `django.apps.apps.get_model`, so that `common` imports no other app.
      - Everything else on the page stays, also the "protected" list and missing permissions.
      - Put the mixin before the base class in `OrganizationAdmin` and `CustomUserAdmin`. Task 1.5 does `EventAdmin`.
      - Test as a superuser, with a bookmark and a notification: the delete page of a business and of a user, and "Delete selected", say neither "bookmark" nor "notification", but still list the events.
      - **Notes**: Rows are matched on the model name that Django puts in front of each one, built from the models' own `_meta`.
      - **Started**: 2026-12-28 00:33:31 UTC+1 · **Completed**: 2026-12-28 00:34:39 UTC+1 · **Duration**: 1 min
  - [x] 1.5 Announce changes (after Parallel Group A completes; design 7.3).
    - Write `event_snapshot` and `event_change_announce` in new `events/announcements.py`. Build `location` from `_serialize_event_location` in `services.py`, or move that helper, so that there is one form of it.
    - `event_update()`: inside the existing `transaction.atomic()`, and only when `audit_changes` is not empty, lock the event and take the old snapshot **before** saving, and announce after the audit entries.
    - `EventAdmin`: add the mixin of 1.4, and override `save_model` to do the same when `change` is true. Do not use a `post_save` signal.
    - Tell every bookmark holder except the actor. Stop when both the old and the new end are over.
    - Test in new `tests/test_announcements.py`: title, start, end and place each notify; description, category, ticket link, cover and equal values do not; the editor is not told; an ended event does not notify, but one moved to the future does; if creating notifications fails, the edit is undone too; `places_link` and `seed_events` notify nobody.
    - Test the admin with a real form post (`tests/test_places.py` shows how): saving a new time notifies, and adding a new event does not.
    - Test that the PATCH answer and `is_bookmarked` are the same as before.
    - **Notes**: The two location helpers moved to new `events/locations.py`, because `services.py` imports `announcements.py`.
    - **Started**: 2026-12-28 00:35:52 UTC+1 · **Completed**: 2026-12-28 00:37:36 UTC+1 · **Duration**: 2 min
  - [x] 1.6 Announce removals (after 1.5 completes, because both edit `announcements.py`; design 7.4).
    - Write `event_removal_announce`, and a `pre_delete` receiver for `Event` in new `events/signals.py`. Connect it in `EventsConfig.ready()`, as `apps/legal/apps.py` does.
    - Read the recipients in the signal, while the bookmarks still exist. Create the rows in `transaction.on_commit(..., robust=True)`.
    - Leave out the owner and the owner of the business. Leave the location out of the snapshot.
    - Test in new `tests/test_removal.py` with `django_capture_on_commit_callbacks(execute=True)`: a deleted event, `organization_delete`, `account_deletion_purge`, and "Delete selected" in the admin; an ended event tells nobody; earlier change notifications are gone (FR-13); a deletion that is rolled back tells nobody; if creating fails, the event is still deleted.
    - **The most important test:** delete two users in one queryset, where one bookmarked the other's event. It must succeed. Run it with `transaction=True`, so that the foreign keys are really checked.
    - **Notes**: The removal locks the people it tells until the rows are saved, so that no error can name one of them.
    - **Started**: 2026-12-28 00:37:36 UTC+1 · **Completed**: 2026-12-28 00:38:44 UTC+1 · **Duration**: 1 min
  - **Parallel Group B** (after 1.6 completes):
    - [x] 1.7 Test simultaneous changes on PostgreSQL in new `events/tests/test_concurrency.py`. Follow `apps/members/tests/test_concurrency.py`.
      - Two edits at once leave one unread row, whose new facts are those of the saved event. An edit while the person marks as read never leaves the new facts marked as read.
      - Add `apps/events` to the command in `backend/docs/testing.md`.
      - **Notes**: A third test was added: without the lock on the event, only that one fails.
      - **Started**: 2026-12-28 00:38:44 UTC+1 · **Completed**: 2026-12-28 00:51:18 UTC+1 · **Duration**: 13 min
    - [x] 1.8 Update the backend docs: `AGENTS.MD` and `architecture.md` of both `backend/apps/notifications/docs/` and `backend/apps/events/docs/`, `backend/docs/api/endpoints.md`, and the generated `openapi-internal.yaml`.
      - Explain why rows are created again instead of updated, why removals wait for the commit, and that `events` may import `notifications` but not the reverse.
      - Correct what is no longer true: "four kinds", "all of them need an actor", and that accounts without a profile page get an empty list.
      - Leave `openapi-public.yaml` unchanged.
      - **Notes**: Also `backend/docs/architecture.md`. Generating the schema showed a name that two serializers shared; ours is `EventNewsPlace` now.
      - **Started**: 2026-12-28 00:38:44 UTC+1 · **Completed**: 2026-12-28 00:54:04 UTC+1 · **Duration**: 15 min
  - [x] 1.9 Check the phase (after Parallel Group B completes): `task test:backend`, `task lint:backend`, `task typecheck:backend`, and the PostgreSQL tests of 1.7. Fix what fails, then write `docs/tasks/TASK-1.0-EVENT-CHANGE-NOTIFICATIONS-BACKEND-COMPLETION-SUMMARY.md` with what was built, decisions, files and test results.
    - **Started**: 2026-12-28 00:54:04 UTC+1 · **Completed**: 2026-12-28 00:54:36 UTC+1 · **Duration**: 1 min

### Phase 2: News about events on the page

**Status**: Completed
**Progress**: 5/5 tasks complete (100%)
**Phase Started**: 2026-12-28 00:33:31 UTC+1
**Phase Completed**: 2026-12-28 00:36:07 UTC+1

- [x] 2.0 Show event news on `/notifications`
  - **Relevant Documentation:**
    - `frontend/src/app/notifications/docs/AGENTS.MD`, `frontend/src/app/notifications/docs/implementation.md` - the page, the bell and marking as read
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - `/account/events`
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - routes
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - shared components and the Django client
    - `frontend/docs/architecture.md`, `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD` - conventions and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - required look and wording
    - `docs/features/event-change-notifications/design.md` - sections 4.4, 6 and 7.7
    - `AGENTS.md` - project-wide context
  - [x] 2.1 Split the notification type in `app/notifications/_lib/schemas.ts`.
    - Use `z.discriminatedUnion('kind', …)`. News about people has an `actor` and `event: null`. News about events has the opposite. Make `event_changed` and `event_removed` separate, so that `new` and `id` are only `null` for a removal.
    - Change `NotificationRows.tsx` only as far as the type check needs, and split the helper in `tests/unit/notifications/page.test.tsx`.
    - Test in `tests/unit/notifications/schemas.test.ts`: one example of each kind is accepted, and an event kind without `event` is refused.
    - **Notes**: `PeopleNews`, `EventChanged` and `EventRemoved`; the type check tells them apart by `kind` or by `actor`. Event test data is in `tests/unit/notifications/fixtures.ts`.
    - **Started**: 2026-12-28 00:33:31 UTC+1 · **Completed**: 2026-12-28 00:35:25 UTC+1 · **Duration**: 2 min
  - **Parallel Group C** (after 2.1 completes):
    - [x] 2.2 Draw the rows. Owns new `_components/EventNews.tsx`, `NotificationRows.tsx`, `app/styles/members.css` and `tests/unit/notifications/`.
      - Follow the texts in FR-15 to FR-17 word for word, and the sketch in design 6.
      - Reuse `formatEventTime`, `formatEventDay`, `eventTopic` and `displayFontClass`. A removal uses `topic-none`.
      - The place is venue, town and country without the empty ones, or "Online". When `place` changed but both places look the same, say "The address has changed.", or "The link to join has changed." for an online event.
      - The button is `btn btn-line` and tells screen readers the event's name. The square and its calendar icon are `aria-hidden`.
      - The unread mark, the time and the focus rules stay in `NotificationRows` and work for all kinds. The one gold button stays with game invites.
      - Test: every line of FR-15 alone and all together, both "look the same" cases, physical to online and back, a removal without link or button, a mixed list, and that nobody is named as the one who made the change.
      - **Notes**: The event's title is a link too, as a person's name is. The detail lines use the text font, which has every letter, so they need no `displayFontClass`. Built one after the other with 2.3 by one worker; the work began about a minute before the start time here.
      - **Started**: 2026-12-28 00:35:26 UTC+1 · **Completed**: 2026-12-28 00:35:26 UTC+1 · **Duration**: 0 min
    - [x] 2.3 Update the texts. Owns `app/notifications/page.tsx`, `app/account/events/page.tsx`, `lib/share/pages.ts` and `tests/unit/account/bookmarked-events-page.test.tsx`.
      - Use FR-21 and FR-22 word for word. Show the FR-22 sentence also when there are no bookmarks yet.
      - The share text for `notifications` also names events, and says nothing about a person.
      - **Notes**: The FR-22 sentence stands in both states of `/account/events`. The share text for `notifications` names saved events.
      - **Started**: 2026-12-28 00:35:26 UTC+1 · **Completed**: 2026-12-28 00:35:26 UTC+1 · **Duration**: 0 min
  - [x] 2.4 Update the frontend docs (after Parallel Group C completes): `AGENTS.MD` and `implementation.md` in `app/notifications/docs/`, and `implementation.md` in `app/account/docs/`. Say that a changed event comes as a new notification with a new ID, and that the bell and the count did not change.
    - **Started**: 2026-12-28 00:35:26 UTC+1 · **Completed**: 2026-12-28 00:35:26 UTC+1 · **Duration**: 0 min
  - [x] 2.5 Check the phase: `task lint:frontend`, `task typecheck:frontend`, `task test:frontend`, `task build:frontend`. Fix what fails, then write `docs/tasks/TASK-2.0-EVENT-CHANGE-NOTIFICATIONS-FRONTEND-COMPLETION-SUMMARY.md`.
    - **Notes**: The build used the settings in `frontend/docs/testing.md`.
    - **Started**: 2026-12-28 00:35:26 UTC+1 · **Completed**: 2026-12-28 00:36:07 UTC+1 · **Duration**: 1 min

### Phase 3: Proof, shared docs and release notes

**Status**: Completed
**Progress**: 6/6 tasks complete (100%)
**Phase Started**: 2026-12-28 00:41:13 UTC+1
**Phase Completed**: 2026-12-28 00:54:36 UTC+1

- [x] 3.0 Prove that it works and get it ready for release
  - **Relevant Documentation:**
    - `frontend/tests/docs/AGENTS.MD`, `frontend/docs/testing.md` - browser tests with and without Django
    - `backend/docs/testing.md` - backend tests
    - `infra/docs/AGENTS.MD`, `infra/docs/setup.md` - local stack
    - `backend/apps/legal/docs/AGENTS.MD` - how staff change legal pages
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - guides to update
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md` - project docs to update
    - `docs/features/event-change-notifications/design.md` - FR-28 and sections 7.8 to 7.10
    - `AGENTS.md` - project-wide context
  - **Parallel Group D** (after Phases 1 and 2 complete):
    - [x] 3.1 Write `frontend/tests/e2e/event-change-notifications.spec.ts`. Owns it and `tests/e2e/support/django.ts`.
      - Add a helper that sends Python to `manage.py shell` through standard input. Use it to create an upcoming event of the test's own, change it with `event_update`, and delete it. Do not change seed events.
      - With `E2E_DJANGO_MANAGE`: a member bookmarks the event; its time and venue change; the bell shows 1 and one row says both; "See event" opens it; after a second change the bell shows 1 again; after the deletion the row says that it is not on AfroUrban any more. A second member without the bookmark sees nothing.
      - Without Django the spec skips, as in CI.
      - **Notes**: Checked against real Django on the separate stack.
      - **Notes**: Checked against real Django on a separate stack. The end time is later than the real one, because the tick was made afterwards.
      - **Started**: 2026-12-28 00:41:13 UTC+1 · **Completed**: 2026-12-28 00:43:01 UTC+1 · **Duration**: 2 min
    - [x] 3.2 Update the shared docs: `docs/features.md`, `docs/architecture.md` (`events` may import `notifications`), `AGENTS.md` (recent changes, and a key concept: event news is made again and never updated in place), and the "Notifications" recipe in `guide/RECIPES.md`.
      - **Started**: 2026-12-28 00:43:01 UTC+1 · **Completed**: 2026-12-28 00:54:36 UTC+1 · **Duration**: 12 min
    - [x] 3.3 Prepare the Privacy Policy text (FR-28). Check the draft against what was built, and put the final wording in the summary of 3.5. It replaces the bookmark text that is not published yet. The product owner approves it and staff publish it in `/cms/`. **Do not publish it.**
      - **Notes**: The wording of the draft is unchanged. It is in the summary of 3.5.
      - **Started**: 2026-12-28 00:43:01 UTC+1 · **Completed**: 2026-12-28 00:51:18 UTC+1 · **Duration**: 8 min
  - [x] 3.4 Go through design 7.10 on a local stack (after Parallel Group D completes). If the maintainer's stack is running, use separate ports and a separate database.
    - Edit and delete through the real Django admin. Also check a staff account with a bookmark (FR-20).
    - Check both themes, phone width, keyboard only, and a 255-character title.
    - Give one event 1,000 bookmarks and measure saving it: less than one second (design 8).
    - Read the backend log: nothing says who was told or how many (FR-23).
    - Fix defects, then run every check of 1.9 and 2.5 and the browser tests again.
    - **Notes**: Took about 15 minutes; marked afterwards. Two defects fixed, see the summary of 3.5.
    - **Started**: 2026-12-28 00:51:18 UTC+1 · **Completed**: 2026-12-28 00:51:18 UTC+1 · **Duration**: 0 min
  - [x] 3.5 Write `docs/tasks/TASK-3.0-EVENT-CHANGE-NOTIFICATIONS-CLOSEOUT-COMPLETION-SUMMARY.md`: results of all checks, defects found, and what must happen before release (the approved Privacy Policy text is published).
    - **Notes**: Marked afterwards.
    - **Started**: 2026-12-28 00:51:18 UTC+1 · **Completed**: 2026-12-28 00:51:18 UTC+1 · **Duration**: 0 min
  - [x] 3.6 Update design.md with "Found while planning", decisions made while building, and the status "Built, not released". Mark this list complete.
    - **Started**: 2026-12-28 00:54:04 UTC+1 · **Completed**: 2026-12-28 00:54:36 UTC+1 · **Duration**: 1 min

## Requirement coverage

| Requirements | Tasks |
|---|---|
| FR-1 to FR-6 (changes) | 1.5 |
| FR-7 to FR-10 (one unread) | 1.2, 1.7, 3.1 |
| FR-11 to FR-14 (removals) | 1.1, 1.2, 1.6 |
| FR-15 to FR-17 (texts) | 1.3, 2.1, 2.2 |
| FR-18 to FR-20 (who sees what) | 1.3, 3.4 |
| FR-21, FR-22 (page texts) | 2.3 |
| FR-23 to FR-25 (privacy) | 1.2, 1.3, 2.2, 3.4 |
| FR-26 (admin delete pages) | 1.4, 1.5 |
| FR-27 (what a removal keeps) | 1.6 |
| FR-28 (privacy policy) | 3.3, 3.5 |

## Verification

The work is done when all checks pass (`task test`, `task lint`, `task typecheck`, `task build:frontend`, the PostgreSQL tests of 1.7, and `task test:e2e` with `E2E_DJANGO_MANAGE` set) and 3.4 has gone through design 7.10 without open defects. Release also needs the approved Privacy Policy text to be published.
