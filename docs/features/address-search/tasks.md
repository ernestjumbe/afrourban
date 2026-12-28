# Address search, event form and local times: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

Hosts type every address by hand and have no page to create or edit an event, and event times are shown in UTC. This list builds the approved design in three releasable parts: local times (Phases 1 and 2), address search with Geoapify (Phases 3 and 4), and pages to create and edit events with previously used addresses (Phase 5). Phase 6 closes the work.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means requirement n in design.md section 4. "Design 7.4" means section 7.4 there.
- Every task includes its own tests. A task is done when its tests pass.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Before starting:** finish and merge the Sentry work on `fix/sentry-bookmark-user-ids`. Task 3.2 builds on its `config/sentry.py`.
- **Branch:** `feat/address-search`, from the updated `main`, with design.md and this file as the first commit. Commit and push only when the maintainer asks.

### Phase order

| Phase | Needs | Can run at the same time as |
|---|---|---|
| 1 Local times, Django | Sentry work merged | 2 |
| 2 Local times, pages | The contracts below (mocked answers) | 1 |
| 3 Address search, Django | 1, because both edit the events app | 4 |
| 4 Address search, forms | 2, because both edit `events/_lib/schemas.ts`; the contracts below | 3 |
| 5 Event pages | 3 and 4 | none |
| 6 Closeout | all | none |

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task after the group.
3. When two phases run together, one owns `backend/` and `infra/`, the other owns `frontend/`.
4. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 6.

## Found while planning

Checked against the code on 2026-12-28. Task 6.5 adds them to design.md.

1. **The site cannot tell who owns an event of a business.** The event answer has the organization's ID but not its owner. Full event answers therefore get `is_mine`: true when the caller owns the event or its business. Being staff does not make it true (FR-19, FR-20).
2. **`PlacePicker` keeps its own state.** It reads its first value only once, so choosing an address could not fill in the town. It has to accept a new value from its parent (task 4.1).
3. **React resets forms after a server action.** Fields that a chosen address fills in must be controlled, or they go back to their first value.
4. **The browser's time zone is not known on the server.** Fill it in after the page has loaded, or React reports different server and browser output.
5. **The public API schema file changes only for the event summary.** The generator also puts components of private endpoints in it. Keep only the intended change in `openapi-public.yaml`.
6. **Rebuilding the place list also brings newer GeoNames data.** Look at how many towns were added and removed before saving the file.

## Shared contracts (fixed; parallel work relies on them)

**Time in event answers.** Full events, the public summary, and `old` and `new` in event notifications get `timezone`, an IANA name such as `"Africa/Lagos"`. `start_at` and `end_at` stay exact instants.

**Writing an event** (`POST /events/`, `PATCH /events/{id}/`):

- `start_local` and `end_local`, both `"2027-01-10T18:00"`, in place of `start_at` and `end_at`. Send both or neither.
- `timezone`: used only for an online event.
- `location.latitude` and `location.longitude`: numbers. Send both or neither.

**Full event answers** also get `is_mine: boolean`, and in `location`: `place` (`{id, name, region, country}` or `null`), `latitude` and `longitude` (number or `null`).

**Address answer** of `POST /places/addresses/` and `GET /events/addresses/`: `{available, results}` as in design 7.5. The second always has `available: true`.

**Organizations:** requests and the detail answer get `address_street`, `address_postcode`, `latitude`, `longitude`.

**Backend**, keyword arguments only:

- `events/local_time.py`: `timezone_get(*, name) -> ZoneInfo`, `local_to_instant(*, local, timezone) -> datetime`, `local_days(*, start_at, end_at, timezone) -> tuple[date, date]`
- `places/selectors.py`: `place_nearest(*, country_code, latitude, longitude, max_km=50) -> Place | None`, `address_place_match(*, country_code, city, latitude, longitude) -> tuple[Place | None, bool]`. The boolean is `place_is_nearest`: true only for rule 3 of FR-5.
- `places/geoapify.py`: `address_autocomplete(*, text) -> list[GeoapifyAddress]`, `AddressSearchUnavailable`
- `events/selectors.py`: `event_address_list(*, user)`, and `event_list(..., host=user)`

**Frontend:**

- `events/_lib/format.ts`: every `formatEvent*` function takes one object `{ start_at, end_at, timezone, isOnline }`, plus `now` where it has it today.
- `components/address/`: `useCombobox`, `PlacePicker`, `AddressPicker`, `schemas.ts` (`AddressSchema`, `Address`), `actions.ts` (`searchPlaces`, `searchAddresses`).
- `AddressPicker` props: `id`, `previous?: Address[]`, `search`, `onChoose(address: Address)`.

## Tasks

### Phase 1: Local times in Django

**Status**: Completed
**Progress**: 10/10 tasks complete (100%)
**Phase Started**: 2026-12-28 13:57:02 UTC+1
**Phase Completed**: 2026-12-28 14:06:31 UTC+1

The sub-tasks were done in batches, so their times overlap and are approximate. Decisions and checks: [completion summary](../../tasks/TASK-1.0-ADDRESS-SEARCH-LOCAL-TIMES-BACKEND-COMPLETION-SUMMARY.md).

- [x] 1.0 Give every event a time zone and local days
  - **Relevant Documentation:**
    - `backend/apps/places/docs/AGENTS.MD`, `backend/apps/places/docs/architecture.md`, `backend/apps/places/docs/setup.md` - the place list, and building and loading it
    - `backend/apps/events/docs/AGENTS.MD`, `backend/apps/events/docs/architecture.md` - saving, audit and announcements
    - `backend/apps/notifications/docs/AGENTS.MD`, `backend/apps/notifications/docs/architecture.md` - event news
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - backend layout and test runners
    - `backend/docs/api/README.md` - schema files
    - `docs/features/address-search/design.md` - sections 4.4, 7.2, 7.3 and 7.7
    - `docs/features/event-change-notifications/design.md` - one unread notification, and comparing snapshots
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
    - **Skipped (budget):** `backend/docs/api/endpoints.md`, `infra/docs/deployment.md`. Read only the parts on events and on the release job.
  - **Parallel Group A** (can start at once):
    - [x] 1.1 Add time zone and coordinates to towns (design 7.3). Owns everything in `apps/places/`.
      - Add `timezone`, `latitude` and `longitude` to `Place`, with a check constraint that both coordinates are set or neither is. Generate the migration.
      - `places_build_data`: read indexes 4, 5 and 17 of each row. Put the new values before the list of names in each record.
      - `places_load`: read the longer record, add the three columns to `update_fields`, and change `_names`, which unpacks the same record.
      - Admin: require a valid time zone for a town that staff add. Show the three fields as read-only for loaded towns.
      - Rebuild `tests/data/places_sample.jsonl.gz`. `make_place()` gets a `timezone` argument, default `"Europe/London"`.
      - Run `places_build_data` once. It downloads from GeoNames. Check the numbers of added and removed towns, that every town has a zone Python knows, and save the new `places.jsonl.gz`.
      - Test: the zone and coordinates of a loaded town; loading twice; staff towns unchanged; an unknown zone refused in the admin.
      - **Started**: 2026-12-28 13:58:43 UTC+1 · **Completed**: 2026-12-28 13:59:50 UTC+1 · **Duration**: 1 min 7 s
    - [x] 1.2 Write `events/local_time.py` and `tests/test_local_time.py`. No database code (FR-25, FR-29).
      - `timezone_get`: raise a validation error for an unknown name. An empty name means `UTC`.
      - `local_to_instant`: refuse a skipped time with "This time does not exist on that day." To find one, convert to UTC and back and compare. A repeated time uses `fold=0`.
      - `local_days`: the last day is that of `end_at` minus one microsecond.
      - Test: Lagos; London in summer and winter; a skipped and a repeated hour; an end at midnight; Kiritimati (UTC+14) and Pago Pago (UTC-11); a zone with a 45-minute offset.
      - **Started**: 2026-12-28 13:58:43 UTC+1 · **Completed**: 2026-12-28 13:59:50 UTC+1 · **Duration**: 1 min 7 s
    - [x] 1.3 Carry the time zone in event news (FR-31, design 7.7). Owns everything in `apps/notifications/`.
      - `event_change_notify`: ignore `timezone` when it compares what a person last knew with the new facts.
      - `_event_facts` and `EventFactsSerializer`: add `timezone`. A snapshot without one gives `"UTC"`.
      - Test: an old snapshot without a zone; a change that is undone still removes the unread news, also when only the zone differs; the zones before and after a move.
      - **Started**: 2026-12-28 13:58:43 UTC+1 · **Completed**: 2026-12-28 13:59:50 UTC+1 · **Duration**: 1 min 7 s
  - [x] 1.4 Add the fields to `Event` (after Parallel Group A completes; design 7.2). Owns `events/models.py`, the migration and `tests/factories.py`.
    - `timezone` with `default="UTC"` and `db_default="UTC"`; `starts_on` and `ends_on`, nullable and indexed.
    - `save()` sets both days with `local_days`. When `update_fields` has `start_at`, `end_at` or `timezone`, add the two days to it.
    - Test: saving with and without `update_fields`; a row inserted without the new columns, as the previous release does.
    - **Started**: 2026-12-28 13:59:50 UTC+1 · **Completed**: 2026-12-28 14:00:51 UTC+1 · **Duration**: 1 min 1 s
  - **Parallel Group B** (after 1.4 completes):
    - [x] 1.5 Accept local times and return the zone (FR-23 to FR-26, FR-32). Owns `events/services.py`, `announcements.py`, `serializers.py`, `apis.py` and their tests.
      - Order: location, zone, times, then "the end is after the start". An event at a place takes its town's zone, or `UTC` when the town has none. An online event takes the one that was sent, or keeps its own, or `UTC`.
      - Refuse `start_at` together with `start_local`, one local time without the other, and local times that carry an offset. In a PATCH, `start_local` and `end_local` count from the zone after the change.
      - A PATCH with only a location keeps the instants.
      - `event_snapshot` gets `timezone`. `event_change_announce` ignores it when comparing. Leave it out of the audit's location text.
      - Return `timezone` in the full event and the public summary.
      - Test each rule. Also: moving from Leeds to Lagos with the same local time gives a new instant and one notification; saving the same values tells nobody; an old client that sends `start_at` works as before.
      - **Started**: 2026-12-28 13:59:50 UTC+1 · **Completed**: 2026-12-28 14:02:33 UTC+1 · **Duration**: 2 min 43 s
    - [x] 1.6 Search by local day, and fill in existing events (FR-29, FR-30, FR-32). Owns `events/selectors.py`, new `management/commands/events_set_local_days.py`, `backend/docker/start`, `infra/swarm/deploy.sh` and their tests.
      - Date filter: `starts_on <= date_to` and `ends_on >= date_from`. Rows without local days use the present UTC rule. "Has ended" and the order do not change.
      - The command sets the zone from the town and both days, in batches, with `bulk_update`. It leaves the zone of online events alone. It handles every event each time, so that events saved by the previous release during a deploy are corrected by the next run. It logs only a count.
      - Run it after `places_load` in both scripts. Update the comments there and any infra test that checks the release command.
      - Test: Saturday in Lagos and in Los Angeles; an event that ends at midnight; a row without local days; the command twice; no notifications, no audit entries and `updated_at` unchanged; the same number of queries as before.
      - **Started**: 2026-12-28 14:00:51 UTC+1 · **Completed**: 2026-12-28 14:02:33 UTC+1 · **Duration**: 1 min 42 s
    - [x] 1.7 Show it in the Django admin. Owns `events/admin.py` and new `tests/test_admin_times.py`.
      - Say "UTC" beside the start and end. Show the local days read-only. The zone can be edited for an online event only; an event at a place takes it from the town, also when the town changes in the form.
      - Test with real form posts, as in `tests/test_places.py`.
      - **Started**: 2026-12-28 14:00:51 UTC+1 · **Completed**: 2026-12-28 14:03:47 UTC+1 · **Duration**: 2 min 56 s
  - [x] 1.8 Check the parts together (after Parallel Group B completes).
    - `events/seeds.py`: enter local times. Run `seed_dev` on an empty and a filled database.
    - Generate both OpenAPI files. In the public one keep only the event summary's `timezone`.
    - Run `task test:backend`, `task lint:backend`, `task typecheck:backend`, `task infra:validate` and `makemigrations --check --dry-run`.
    - Run the date filters and the command on PostgreSQL (`config.settings.test_postgres`), because the normal tests use SQLite.
    - **Started**: 2026-12-28 14:02:33 UTC+1 · **Completed**: 2026-12-28 14:05:49 UTC+1 · **Duration**: 3 min 16 s
  - [x] 1.9 Update component documentation
    - `backend/apps/places/docs/architecture.md` and `setup.md`: new columns, and the new record format.
    - `backend/apps/events/docs/architecture.md` and `AGENTS.MD`: zone, local days, and which rule uses instants and which uses days.
    - `backend/apps/notifications/docs/architecture.md`; `backend/docs/api/endpoints.md`; `infra/docs/deployment.md` (the release job).
    - **Started**: 2026-12-28 14:05:49 UTC+1 · **Completed**: 2026-12-28 14:06:10 UTC+1 · **Duration**: 0 min 21 s
  - [x] 1.10 Create phase completion summary
    - Create `docs/tasks/TASK-1.0-ADDRESS-SEARCH-LOCAL-TIMES-BACKEND-COMPLETION-SUMMARY.md`: what was built, decisions, key files, tests.
    - **Started**: 2026-12-28 14:06:10 UTC+1 · **Completed**: 2026-12-28 14:06:31 UTC+1 · **Duration**: 0 min 21 s

### Phase 2: Local times on every page

**Status**: Completed
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-28 14:26:48 UTC+1
**Phase Completed**: 2026-12-28 15:12:28 UTC+1

The sub-tasks were done in batches, so their times overlap and are approximate. The computer slept for about half an hour during 2.5. Decisions and checks: [completion summary](../../tasks/TASK-2.0-ADDRESS-SEARCH-LOCAL-TIMES-FRONTEND-COMPLETION-SUMMARY.md).

- [x] 2.0 Show the time at the event
  - **Relevant Documentation:**
    - `frontend/src/app/notifications/docs/AGENTS.MD`, `frontend/src/app/notifications/docs/implementation.md` - event news
    - `frontend/src/app/search/docs/AGENTS.MD`, `frontend/src/app/search/docs/implementation.md` - dates in search
    - `frontend/src/app/og/docs/implementation.md` - share images
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/lib/docs/AGENTS.MD` - shared parts
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - routes
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md` - conventions and test commands
    - `docs/features/address-search/design.md` - sections 4.4 and 7.7
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - [x] 2.1 Change the schemas and `events/_lib/format.ts` (FR-27). Owns both, and new `tests/unit/events/format.test.ts`.
    - Add `timezone` to `EventSchema` and `EventSummarySchema`.
    - Each function takes the object from the contracts. Create one `Intl.DateTimeFormat` for each zone and style, and keep it in a map.
    - Ending: "local time" at a place, "London time" for an online event in `Europe/London`, "UTC" in `UTC`. For the zone's name use the part after the last `/`, with spaces for `_`.
    - The year rule and "runs into the next morning" use local dates.
    - Test: Lagos, London in summer and winter, Los Angeles across midnight, an online event, `UTC`.
    - The type check fails until Parallel Group A is done. That is expected.
    - **Started**: 2026-12-28 14:26:48 UTC+1 · **Completed**: 2026-12-28 14:28:51 UTC+1 · **Duration**: 2 min 3 s
  - **Parallel Group A** (after 2.1 completes):
    - [x] 2.2 Event pages. Owns `events/_lib/weeks.ts`, `events/page.tsx`, `events/[eventId]/page.tsx`, `events/_components/`, and the tests in `tests/unit/lists/` and `tests/unit/details/`.
      - `weaveWeeks`: use local days, and sort the weeks by their Monday at the end, because events arrive in order of instant.
      - Replace "Times are in UTC." with "Times are local to each event."
      - Test: an event that is on Sunday in Los Angeles and Monday in UTC stands under Sunday, and its week comes first; an event that ends at local midnight covers one day.
      - **Started**: 2026-12-28 14:26:48 UTC+1 · **Completed**: 2026-12-28 14:28:51 UTC+1 · **Duration**: 2 min 3 s
    - [x] 2.3 Notifications (FR-31). Owns `notifications/_lib/schemas.ts`, `notifications/_components/EventNews.tsx` and `tests/unit/notifications/`.
      - "New time" uses the new zone and "Before" the old one. The day of a removed event is its local day.
      - Test: a move between zones, and an old item in `UTC`.
      - **Started**: 2026-12-28 14:26:48 UTC+1 · **Completed**: 2026-12-28 14:28:51 UTC+1 · **Duration**: 2 min 3 s
    - [x] 2.4 Homepage, search and share images. Owns `components/home-events.tsx`, `components/search-fields.tsx`, `search/`, `events/_lib/share.ts`, and the tests in `tests/unit/components/`, `tests/unit/search/` and `tests/unit/share/`.
      - Replace "Days are in UTC." with "Days are local to each event." The shortcuts still start from the UTC day: change only comments that are no longer right.
      - Check the text length on the share image with the longest zone name.
      - **Started**: 2026-12-28 14:26:48 UTC+1 · **Completed**: 2026-12-28 14:28:51 UTC+1 · **Duration**: 2 min 3 s
  - [x] 2.5 Check the parts together (after Parallel Group A completes; for the browser check also after Phase 1).
    - Search `frontend/src` for `formatEvent` and `UTC`: nothing about event times may still say UTC, except for events in `UTC`.
    - Run `npm run lint`, `npm run typecheck`, `npm test` and `npm run build`. Correct the times that the Playwright tests expect.
    - With the seed data, compare the time of one event on every page named in FR-28.
    - **Started**: 2026-12-28 14:28:51 UTC+1 · **Completed**: 2026-12-28 15:12:28 UTC+1 · **Duration**: 43 min 37 s
  - [x] 2.6 Update component documentation
    - `frontend/src/app/docs/architecture.md`, `frontend/src/app/notifications/docs/implementation.md`, `frontend/src/app/search/docs/implementation.md`, `frontend/src/app/og/docs/implementation.md`.
    - **Started**: 2026-12-28 14:28:51 UTC+1 · **Completed**: 2026-12-28 15:12:28 UTC+1 · **Duration**: 43 min 37 s
  - [x] 2.7 Create phase completion summary
    - Create `docs/tasks/TASK-2.0-ADDRESS-SEARCH-LOCAL-TIMES-FRONTEND-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 14:28:51 UTC+1 · **Completed**: 2026-12-28 15:12:28 UTC+1 · **Duration**: 43 min 37 s

### Phase 3: Address search in Django

**Status**: Completed
**Progress**: 9/9 tasks complete (100%)
**Phase Started**: 2026-12-28 15:37:30 UTC+1
**Phase Completed**: 2026-12-28 15:52:15 UTC+1

The sub-tasks were done in batches, so their times overlap and are approximate. Decisions and checks: [completion summary](../../tasks/TASK-3.0-ADDRESS-SEARCH-GEOAPIFY-BACKEND-COMPLETION-SUMMARY.md).

- [x] 3.0 Find addresses with Geoapify and store them
  - **Relevant Documentation:**
    - `backend/apps/places/docs/AGENTS.MD`, `backend/apps/places/docs/architecture.md` - town matching
    - `backend/apps/organizations/docs/AGENTS.MD`, `backend/apps/organizations/docs/architecture.md` - the address of a business
    - `backend/apps/events/docs/AGENTS.MD`, `backend/apps/events/docs/architecture.md` - saving a location
    - `backend/config/docs/AGENTS.MD` - settings, secrets and Sentry
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - backend layout and tests
    - `backend/docs/api/README.md` - schema files
    - `infra/docs/AGENTS.MD` - settings of each service
    - `docs/features/address-search/design.md` - sections 4.1, 4.5, 4.6, 7.4 and 7.5
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
    - **Skipped (budget):** `backend/docs/api/endpoints.md`, `infra/docs/deployment.md`
  - **Parallel Group A** (can start at once; every sub-task has its own files):
    - [x] 3.1 Match an address to a town (FR-5). Owns `places/selectors.py` and `tests/test_selectors.py`.
      - `place_nearest`: narrow by a box of latitude and longitude in the database, then measure in Python. Active towns with coordinates only. Allow for longitude 180 and for the poles, where the box covers every longitude.
      - `address_place_match`: the four rules, using `places_named` inside the one country. An unknown or missing country gives no town.
      - Test every rule, a hidden town, 49 and 51 km, both sides of longitude 180, and a nearer town across the border that must not be chosen.
      - **Started**: 2026-12-28 15:37:30 UTC+1 · **Completed**: 2026-12-28 15:39:02 UTC+1 · **Duration**: 1 min 32 s
    - [x] 3.2 Write the Geoapify client (FR-3, FR-38 to FR-41, design 7.4). Owns new `places/geoapify.py`, `tests/test_geoapify.py`, `tests/data/geoapify/`, `config/settings/base.py`, `config/sentry.py`, `backend/tests/test_sentry.py`, `pyproject.toml` and `poetry.lock`.
      - Add `requests` and its types. Add the two settings and the throttle rate `"address_search": "30/min"`.
      - Order: no key; cached answer; paused; daily limit; request. The cache key is a SHA-256 of the text in lower case with single spaces. Keep answers for 24 hours, also empty ones, but not failures.
      - Count with `cache.add` and `cache.incr` on a key with the UTC date that expires after two days. Count before the request, so that two at once cannot both pass.
      - Build the street as in the design. Leave out results without coordinates or country. Return at most 5.
      - Raise `AddressSearchUnavailable` with `from None`, so that the original error with its address is not in the log.
      - Sentry: remove the query from breadcrumbs and spans to Geoapify, in errors (`before_send`), in traces (`before_send_span`; the installed SDK has no `before_send_transaction`) and in `before_breadcrumb`. Add `apps.places.geoapify` and `apps.places.apis` to the modules whose variables are removed.
      - Sample answers: write them by hand from the documented fields. Never call Geoapify in tests: a fixture must make any real request fail.
      - Test: a venue, a building and a street; number first and last; missing fields; a town is left out; each kind of failure; the pause; the limit; the cache; the key is only in the header; neither text nor key in the logs or in a Sentry event or trace.
      - **Started**: 2026-12-28 15:39:02 UTC+1 · **Completed**: 2026-12-28 15:42:23 UTC+1 · **Duration**: 3 min 21 s
    - [x] 3.3 Store the parts of a business address (FR-6, FR-33 to FR-35). Owns everything in `apps/organizations/`.
      - Add the four fields and the migration, with the check constraint for coordinates.
      - `address_street` builds `physical_address`: street, then postcode on its own line. Only `physical_address` clears street, postcode and coordinates. Sending both is a 400.
      - Remove coordinates when street, postcode or town changes and no new ones are sent. Clear everything for an online-only business.
      - Return the fields in the detail answer only. Update admin and seeds.
      - Test each rule, an old client that sends only `physical_address`, and that neither the public answer nor the list has the new fields.
      - **Started**: 2026-12-28 15:42:23 UTC+1 · **Completed**: 2026-12-28 15:45:15 UTC+1 · **Duration**: 2 min 52 s
    - [x] 3.4 Coordinates and optional postcode for events (FR-6, FR-22). Owns everything in `apps/events/`.
      - Add the two fields and the migration. `clean()` and `validate_event_location` no longer require state or postcode. Remove the two unused messages. The state is filled in from the town in both ways of choosing it.
      - Same rule as 3.3 for removing coordinates. An online event has none.
      - Add `place`, `latitude` and `longitude` to `location` in the full answer. Load `place__country` with the event in every list, so that the number of queries does not grow.
      - Admin: allow an empty postcode and state, and remove coordinates when the address changes.
      - Test: an event in Ghana without a postcode; only coordinates changed gives no audit entry and no notification; a changed street without coordinates; the public summary has no new address fields; query counts of the lists.
      - **Started**: 2026-12-28 15:45:15 UTC+1 · **Completed**: 2026-12-28 15:47:42 UTC+1 · **Duration**: 2 min 27 s
  - **Parallel Group B** (after Parallel Group A completes):
    - [x] 3.5 Add `POST /api/v1/places/addresses/` (FR-7, FR-37). Owns `places/apis.py`, `serializers.py`, `urls.py` and new `tests/test_api_addresses.py`.
      - Signed-in only, `ScopedRateThrottle`, 3 to 200 characters after trimming. Match each result to a town. Make the label from street, town, postcode and country.
      - `AddressSearchUnavailable` gives 200 with `available: false`.
      - Make the output serializer reusable: task 5.1 returns the same shape.
      - Test: signed out; too short; the 31st request in a minute; unavailable; nothing found; a town from each rule.
      - **Started**: 2026-12-28 15:46:19 UTC+1 · **Completed**: 2026-12-28 15:47:42 UTC+1 · **Duration**: 1 min 23 s
    - [x] 3.6 Pass the settings to the servers. Owns `infra/` and the Compose files.
      - Add `GEOAPIFY_API_KEY?` and `GEOAPIFY_DAILY_LIMIT?` to `infra/swarm/env/backend.keys`, and both names to `infra/env/.env.example` without a value. Add them to the backend in Compose if it lists names.
      - Extend `infra/tests/test_keys.py`: the frontend must not receive the key.
      - **Started**: 2026-12-28 15:47:42 UTC+1 · **Completed**: 2026-12-28 15:47:54 UTC+1 · **Duration**: 12 s
  - [x] 3.7 Check the parts together (after Parallel Group B completes).
    - Generate the internal OpenAPI file; the public one must not change. Run all backend checks and `task infra:validate`. Run the migrations and tests on PostgreSQL.
    - Start the stack without a key: the endpoint must answer `available: false`.
    - **Started**: 2026-12-28 15:47:54 UTC+1 · **Completed**: 2026-12-28 15:51:09 UTC+1 · **Duration**: 3 min 15 s
  - [x] 3.8 Update component documentation
    - `backend/apps/places/docs/architecture.md`, `setup.md` (how to get a key) and `AGENTS.MD`; the `architecture.md` of organizations and events; `backend/config/docs/AGENTS.MD`; `backend/docs/api/endpoints.md`; `infra/docs/deployment.md`.
    - **Started**: 2026-12-28 15:51:09 UTC+1 · **Completed**: 2026-12-28 15:51:51 UTC+1 · **Duration**: 42 s
  - [x] 3.9 Create phase completion summary
    - Create `docs/tasks/TASK-3.0-ADDRESS-SEARCH-GEOAPIFY-BACKEND-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 15:51:51 UTC+1 · **Completed**: 2026-12-28 15:52:15 UTC+1 · **Duration**: 24 s

### Phase 4: Address search on the business form

**Status**: Completed
**Progress**: 9/9 tasks complete (100%)
**Phase Started**: 2026-12-28 15:56:26 UTC+1
**Phase Completed**: 2026-12-28 16:47:20 UTC+1

The sub-tasks were done in batches, so their times overlap and are approximate. Decisions and checks: [completion summary](../../tasks/TASK-4.0-ADDRESS-SEARCH-BUSINESS-FORM-COMPLETION-SUMMARY.md).

- [x] 4.0 Build the address field and use it for businesses
  - **Relevant Documentation:**
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - organization form and server actions
    - `frontend/src/components/docs/AGENTS.MD` - shared components
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - Django client and form helpers
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md` - conventions and test commands
    - `guide/COMPONENT_GUIDE.md`, `guide/FRONTEND_DESIGN_SYSTEM.md` - forms, tokens and both themes
    - `docs/features/address-search/design.md` - sections 4.1, 4.5 and 6
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - [x] 4.1 Share the combobox. Owns `components/address/` and the moved picker test.
    - Take the keyboard, timer and "only the latest answer counts" logic out of `PlacePicker` into `useCombobox`. It must support groups of choices.
    - Move `PlacePicker`, `PlaceSchema`, `placeLabel` and `searchPlaces` to `components/address/`, and correct the imports. Let the parent set the town, and report changes to the parent.
    - Add `AddressSchema` and the server action `searchAddresses`. It checks the text with Zod and turns every failure into `available: false`.
    - The present picker tests must pass with only their import changed.
    - **Started**: 2026-12-28 15:56:26 UTC+1 · **Completed**: 2026-12-28 16:00:00 UTC+1 · **Duration**: 3 min 34 s
  - **Parallel Group A** (after 4.1 completes):
    - [x] 4.2 Build `AddressPicker` (FR-1, FR-2, FR-7 to FR-9, FR-13, FR-14). Owns `components/address/AddressPicker.tsx`, `styles/forms.css` and its test.
      - Groups "Used before" and "Suggestions", with labels that a screen reader reads. Without `previous`, an empty field shows nothing on focus.
      - Previous addresses show at once and are filtered in the browser by every typed word. Suggestions start at 3 characters after 300 ms.
      - Show the two credits as links under the field. Say so when search is not available or nothing is found.
      - The typed search text is not part of the form that is sent.
      - Test: keyboard only; a late answer is dropped; choosing a previous address makes no request; unavailable with and without previous addresses; Enter never sends the form while the list is open.
      - **Started**: 2026-12-28 15:56:26 UTC+1 · **Completed**: 2026-12-28 16:01:14 UTC+1 · **Duration**: 4 min 48 s
    - [x] 4.3 Change the organization data. Owns `account/organizations/_lib/`, `account/organizations/actions.ts` and their tests.
      - Replace `physical_address` in the form with `address_street`, `address_postcode`, `latitude` and `longitude`. Street is required unless online only.
      - `organizationFormValues`: without a street use the old address (FR-35). `organizationAddress` must not show the postcode or town twice.
      - **Started**: 2026-12-28 15:56:26 UTC+1 · **Completed**: 2026-12-28 16:01:14 UTC+1 · **Duration**: 4 min 48 s
    - [x] 4.4 Credits and map links. Owns `components/page-shell.tsx`, `events/_lib/schemas.ts`, `events/[eventId]/page.tsx`, `businesses/[businessId]/page.tsx` and their tests.
      - Footer: add "© OpenStreetMap contributors", with a link to its copyright page.
      - Add the new location fields and `is_mine` to `EventSchema`. `mapUrl` uses coordinates when there are any, otherwise the address text.
      - An event without a postcode or state must have no stray commas or spaces.
      - **Started**: 2026-12-28 15:56:26 UTC+1 · **Completed**: 2026-12-28 16:01:14 UTC+1 · **Duration**: 4 min 48 s
  - [x] 4.5 Use it in `OrganizationForm` (after Parallel Group A completes; FR-4 to FR-6). Owns that file and its test.
    - Choosing an address fills in street, postcode, town and coordinates. Changing one of the first three by hand clears the coordinates.
    - Show "We picked the nearest town in our list." when `place_is_nearest` is true, until the town is changed.
    - Do not pass previous addresses (FR-15).
    - Test: choose, edit, send; an error from the server keeps every value; the form works when search is not available.
    - **Started**: 2026-12-28 15:56:26 UTC+1 · **Completed**: 2026-12-28 16:01:14 UTC+1 · **Duration**: 4 min 48 s
  - [x] 4.6 Check the parts together (with Phase 3 completed).
    - Run `npm run lint`, `npm run typecheck`, `npm test` and `npm run build`. Correct `account-organizations.spec.ts`.
    - Check the business form without a key: both themes, phone width, keyboard only.
    - **Started**: 2026-12-28 16:01:14 UTC+1 · **Completed**: 2026-12-28 16:11:15 UTC+1 · **Duration**: 10 min 1 s
  - [x] 4.7 Check with a real key. **Needs the maintainer**: a Geoapify account that belongs to AfroUrban, with the key in the local environment file only.
    - Look up addresses in at least four countries, one without postcodes and one in a village, and a venue by name. Compare with the sample answers and correct both if they differ.
    - The browser's network log must show no request to Geoapify.
    - If there is no key yet, go on, and finish this before 6.6.
    - **Completed**: 2026-12-28 16:47:20 UTC+1. Results: [completion summary](../../tasks/TASK-4.0-ADDRESS-SEARCH-BUSINESS-FORM-COMPLETION-SUMMARY.md).
  - [x] 4.8 Update component documentation
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md`, `frontend/src/app/docs/architecture.md`.
    - **Started**: 2026-12-28 16:10:30 UTC+1 · **Completed**: 2026-12-28 16:10:57 UTC+1 · **Duration**: 27 s
  - [x] 4.9 Create phase completion summary
    - Create `docs/tasks/TASK-4.0-ADDRESS-SEARCH-BUSINESS-FORM-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 16:11:15 UTC+1 · **Completed**: 2026-12-28 16:11:41 UTC+1 · **Duration**: 26 s

### Phase 5: Pages to create and edit events

**Status**: Completed
**Progress**: 9/9 tasks complete (100%)
**Phase Started**: 2026-12-28 16:14:51 UTC+1
**Phase Completed**: 2026-12-28 16:29:28 UTC+1

The sub-tasks were done in batches, so their times overlap and are approximate. Decisions and checks: [completion summary](../../tasks/TASK-5.0-ADDRESS-SEARCH-EVENT-PAGES-COMPLETION-SUMMARY.md).

- [x] 5.0 Let members host events, with addresses they used before
  - **Relevant Documentation:**
    - `backend/apps/events/docs/AGENTS.MD`, `backend/apps/events/docs/architecture.md` - selectors, viewer and bookmarks
    - `backend/apps/organizations/docs/architecture.md` - who owns a business
    - `backend/docs/AGENTS.MD`, `backend/docs/testing.md` - backend layout and tests
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - account pages and forms
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - shared parts and page metadata
    - `frontend/docs/architecture.md`, `frontend/docs/testing.md` - conventions and test commands
    - `guide/RECIPES.md`, `guide/COMPONENT_GUIDE.md` - the account page and forms
    - `docs/features/address-search/design.md` - sections 4.2, 4.3 and 7.6
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
    - **Skipped (budget):** `guide/FRONTEND_DESIGN_SYSTEM.md`, `backend/docs/api/endpoints.md`
  - **Parallel Group A** (can start at once):
    - [x] 5.1 Add the two endpoints and `is_mine` (FR-10 to FR-13, FR-16, design 7.6). Owns everything in `backend/`.
      - `event_address_list` as in the design, and `GET /events/addresses/`. A business uses its name as the venue and FR-35 for its street.
      - `event_list(host=user)` and `GET /events/mine/`: personal events and those of businesses the user owns, with `with_bookmarked`.
      - `is_mine` in full answers, without a new query. It is about the caller, so it needs the request everywhere the serializer is used.
      - Put both routes before `<int:event_id>/`, and generate the internal OpenAPI file.
      - Test: another account's addresses never appear, also not for staff; an online event and an online-only business; duplicates in other letter case; the one with coordinates wins; a hidden town; the order; 10 at most; the same number of queries for 1 and 50 events; `is_mine` for owner, business owner, staff and others.
      - **Started**: 2026-12-28 16:14:51 UTC+1 · **Completed**: 2026-12-28 16:17:16 UTC+1 · **Duration**: 2 min 25 s
    - [x] 5.2 Write the form's data. Owns new `account/hosting/_lib/` and its tests.
      - Zod schema for the fields in FR-17 with the limits of the API: title 255, description 1000, venue 200, street 200, postcode 32. Place or web link depending on the type. The end is after the start when both are filled in.
      - `eventFormValues(event)`: local date and time from the instant and the zone, as `YYYY-MM-DDTHH:mm`.
      - Turn the API's field names, such as `location.street` and `start_local`, into the form's.
      - Test: there and back in Lagos and in London in summer; an online event; a web link without `https://`, as for businesses.
      - **Started**: 2026-12-28 16:17:16 UTC+1 · **Completed**: 2026-12-28 16:23:24 UTC+1 · **Duration**: 6 min 8 s
    - [x] 5.3 Menu, titles and links. Owns `account/_lib/sections.ts`, `lib/share/pages.ts`, `events/page.tsx`, `events/[eventId]/page.tsx` and their tests.
      - "Hosting" after "Saved events". Metadata for the three new pages. "Create event" on `/events` for signed-in visitors. "Edit event" when `is_mine` is true.
      - **Started**: 2026-12-28 16:17:16 UTC+1 · **Completed**: 2026-12-28 16:24:02 UTC+1 · **Duration**: 6 min 46 s
  - **Parallel Group B** (after Parallel Group A completes):
    - [x] 5.4 Write the server actions. Owns new `account/hosting/actions.ts` and its test.
      - `createEvent` (then open the edit page with `?created=1`), `updateEvent`, `uploadCover` and `removeCover`. Check `is_mine` before every change of an existing event, as `ownershipError` does for businesses.
      - Send the location and both local times together (FR-26). After a change, refresh the hosting list and the event's page.
      - **Started**: 2026-12-28 16:17:16 UTC+1 · **Completed**: 2026-12-28 16:23:24 UTC+1 · **Duration**: 6 min 8 s
    - [x] 5.5 Build `EventForm`. Owns new `account/hosting/_components/` and its tests.
      - Fields as in FR-17. Show the host only when there is a business, and as plain text when editing. Use `AddressPicker` with `previous`.
      - Native `datetime-local` fields. Under them: "The time at the venue", or the chosen zone.
      - Zone list for online events from `Intl.supportedValuesOf('timeZone')`, plus `UTC`. For a new event choose the browser's zone after the page has loaded.
      - Move the "choosing an address fills in the fields" logic of 4.5 into `components/address/`, and use it in both forms.
      - Test: use a previous address and send; enter an address by hand; switch between place and online; errors under their fields with every value kept.
      - **Started**: 2026-12-28 16:17:16 UTC+1 · **Completed**: 2026-12-28 16:26:49 UTC+1 · **Duration**: 9 min 33 s
  - [x] 5.6 Build the three pages (after Parallel Group B completes; FR-16 to FR-19). Owns new `account/hosting/page.tsx`, `new/page.tsx`, `[eventId]/edit/page.tsx` and their tests.
    - List: "Coming up" and "Past", each with its own page number, as `/account/events` does. Say so when there is nothing yet.
    - Load the previous addresses and the user's businesses on the server. The user may own more businesses than one page of the API holds: load them all. If the addresses fail to load, the form still opens.
    - Edit page: anyone else, staff too, gets `notFound()`. Reuse `ImageUploadField` for the cover.
    - **Started**: 2026-12-28 16:20:16 UTC+1 · **Completed**: 2026-12-28 16:23:24 UTC+1 · **Duration**: 3 min 8 s
  - [x] 5.7 Check the parts together.
    - Run all backend and frontend checks. Look at the three pages in both themes, at phone width and with only a keyboard.
    - **Started**: 2026-12-28 16:23:24 UTC+1 · **Completed**: 2026-12-28 16:28:49 UTC+1 · **Duration**: 5 min 25 s
  - [x] 5.8 Update component documentation
    - `backend/apps/events/docs/architecture.md` and `AGENTS.MD`; `backend/docs/api/endpoints.md`; `frontend/src/app/account/docs/implementation.md` and `AGENTS.MD`; `frontend/src/components/docs/AGENTS.MD`; `frontend/src/app/docs/AGENTS.MD`.
    - **Started**: 2026-12-28 16:28:49 UTC+1 · **Completed**: 2026-12-28 16:29:28 UTC+1 · **Duration**: 0 min 39 s
  - [x] 5.9 Create phase completion summary
    - Create `docs/tasks/TASK-5.0-ADDRESS-SEARCH-EVENT-PAGES-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 16:28:49 UTC+1 · **Completed**: 2026-12-28 16:29:28 UTC+1 · **Duration**: 0 min 39 s

### Phase 6: Closeout

**Status**: In Progress (only 6.6 is left)
**Progress**: 6/7 tasks complete (86%)
**Phase Started**: 2026-12-28 16:29:50 UTC+1
**Phase Completed**: TBD

The sub-tasks were done in batches, so their times overlap and are approximate. Checks for every requirement: [completion summary](../../tasks/TASK-6.0-ADDRESS-SEARCH-CLOSEOUT-COMPLETION-SUMMARY.md).

- [ ] 6.0 Test the whole, document it and prepare the launch
  - **Relevant Documentation:**
    - `frontend/tests/docs/AGENTS.MD`, `frontend/docs/testing.md` - Playwright with Django
    - `backend/docs/testing.md` - tests on PostgreSQL
    - `backend/apps/legal/docs/AGENTS.MD` - where the privacy page is edited
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - to be updated
    - `docs/AGENTS.MD`, `docs/features.md`, `docs/architecture.md`, `AGENTS.md` - to be updated
    - `docs/features/address-search/design.md` - all, above all sections 8 and 9
    - `docs/features/site-search/design.md`, `docs/features/event-change-notifications/design.md` - to be corrected
    - **Skipped (budget):** `infra/docs/deployment.md`. Read only the part on adding a setting.
  - **Parallel Group A** (can start at once):
    - [x] 6.1 Browser test. Owns new `frontend/tests/e2e/account-hosting.spec.ts` and `tests/e2e/support/`.
      - Without a key: create an event by hand in Lagos at 18:00, see 18:00 on its page and in the lists; create a second one from the previous address; edit it; add a cover; another user gets "not found" on the edit page and does not see the address in their own form.
      - **Started**: 2026-12-28 16:29:50 UTC+1 · **Completed**: 2026-12-28 16:31:48 UTC+1 · **Duration**: 1 min 58 s
    - [x] 6.2 Project documentation. Owns root `AGENTS.md`, `docs/features.md`, `docs/architecture.md` and `guide/`.
      - `AGENTS.md`: recent change, key concepts (local time and instants; only `places/geoapify.py` knows Geoapify; `is_mine`), and a link to the design. Correct the key concept on towns if needed.
      - Guide: `AddressPicker`, and the hosting pages under "Account page".
      - **Started**: 2026-12-28 16:31:48 UTC+1 · **Completed**: 2026-12-28 16:33:56 UTC+1 · **Duration**: 2 min 8 s
    - [x] 6.3 Write the privacy text and the launch list. Owns new `docs/features/address-search/launch.md` and `backend/apps/legal/seeds.py`.
      - Proposed wording for the privacy page: Geoapify gets the typed address text, not who typed it. The maintainer must approve and publish it in `/cms/`.
      - Questions to Geoapify: may results be kept for good, and is the free plan allowed in production? Do not send them: the maintainer does.
      - Steps to switch on: the AfroUrban account, the key as a secret of the GitHub `production` environment, a deploy, a check. To switch off: remove the key and deploy.
      - **Started**: 2026-12-28 16:33:56 UTC+1 · **Completed**: 2026-12-28 16:34:16 UTC+1 · **Duration**: 0 min 20 s
  - [x] 6.4 Final check (after Parallel Group A completes).
    - Run every command in the design's "Verification" section, all Playwright tests, and the backend tests on PostgreSQL.
    - Events in Lagos, Leeds and Los Angeles and an online one: compare the time on every page in FR-28. Move a bookmarked event and check the notification.
    - Test an upgrade: start from a database of the present `main` with seed data, then run `migrate`, `places_load` and `events_set_local_days`. Instants stay the same and nobody is notified.
    - Go through FR-1 to FR-42 and note the test or check for each one.
    - **Started**: 2026-12-28 16:34:16 UTC+1 · **Completed**: 2026-12-28 16:38:59 UTC+1 · **Duration**: 4 min 43 s
  - [x] 6.5 Update design.md
    - Add "Found while planning" and every decision made while building. Set the status. Add a note to the site-search and event-change-notifications designs that UTC days and times were replaced.
    - **Started**: 2026-12-28 16:38:59 UTC+1 · **Completed**: 2026-12-28 16:39:39 UTC+1 · **Duration**: 0 min 40 s
  - [ ] 6.6 Hand over the launch list
    - Task 4.7 must be done. Tell the maintainer what only they can do: the account and key, the answers from Geoapify, the privacy page. The code can be released without a key before that.
    - **Started**: TBD · **Completed**: TBD · **Duration**: TBD. The [launch list](launch.md) is written, and task 4.7 is done.
  - [x] 6.7 Create phase completion summary
    - Create `docs/tasks/TASK-6.0-ADDRESS-SEARCH-CLOSEOUT-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 16:38:59 UTC+1 · **Completed**: 2026-12-28 16:39:39 UTC+1 · **Duration**: 0 min 40 s

## Verification

The feature is done when the checks in 6.4 pass, every FR has a test or a noted check, and `git status` shows no file outside the ones named here.
