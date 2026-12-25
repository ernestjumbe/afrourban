# Site search: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

The header search does nothing today, and there is no results page. This list builds the approved design: a standard list of place names, search by words, place and date, and a `/search` page that can be narrowed to events, businesses or quizzes.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means numbered requirement n in design.md section 4.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** 1, then 2. Phases 3 and 4 can then run at the same time, because they touch different files. Phase 5 comes last.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task after the group.
3. Shared files have one owner: `config/settings/*`, `config/urls.py` and `seed_dev.py` belong to Phase 1; `backend/docs/api/` to 2.6; `account/organizations/_lib/schemas.ts` to 3.1; `src/proxy.ts` to 4.2.
4. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 5.

## Found while planning

Checked against the real GeoNames files and the current code on 2026-12-25. design.md has been corrected to match.

1. **The list is larger than expected.** `cities15000` has 34,304 rows. About 31,800 remain after dropping districts by feature code, with about 330,000 names. The compressed data is about 2.5 MB. The data must be read and saved in batches.
2. **Feature codes do not remove every district.** Islington, Croydon, Tottenham and about 80 other parts of London are listed as towns, and so are Brooklyn, Queens, Manhattan, The Bronx and Staten Island. FR-37 needs an extra rule for each of these cities (1.4).
3. **Other names include misleading ones.** "Bristol" is also listed for Yorkville, Independence and Dover in the US, and "Manchester" for Richmond, Virginia. So a **standard** name must win: use other names only when no place has the typed text as its standard name (1.3).
4. **Some places share name, region and country**, such as two called Dondo in Angola. Only a `place_id` can tell them apart.
5. **Local startup needs the list too.** `backend/docker/start` runs `migrate` and `legal_bootstrap`; without `places_load` there, nobody could save an event or a business locally (1.7).
6. **Django admin does not use the event service**, so its form needs the same place lookup (2.3).
7. **CI browser tests have no Django backend.** Signed-in search specs must skip there, like the account specs (5.1).

## Shared contracts (fixed; parallel work relies on them)

**Models, `apps.places` (label `places`)**
- `Country`: `code` (2 letters, primary key), `code3`, `name`.
- `Place`: `geoname_id` (unique, null for places staff add), `name`, `region` (may be blank), `country`, `population`, `is_active`.
- `PlaceName`: `place` or `country` (exactly one), `name`, `key` (indexed), `is_standard`, `is_custom` (default true; the loader sets false).
- `PlaceDataset`: one row with the loaded `version`.

**Selectors and services, `apps.places`**
- `normalize_place_name(name: str) -> str`: Unicode NFKD, remove combining marks, casefold, turn everything that is not a letter or digit into a space, collapse spaces.
- `places_resolve(text: str) -> PlaceMatch | None`. `PlaceMatch` has `place_ids: set[int]`, `country_codes: set[str]` and `parts: list[str]` (as typed). `None` means unknown.
- `place_for_event(*, city: str, country: str, state: str | None) -> Place`. Raises DRF `ValidationError` on `location_city`.
- `place_search(*, search: str, limit: int = 10) -> QuerySet[Place]`.
- `ONLINE = "online"` is checked by the list selectors **before** they call `places_resolve`.

**Shared search helper**: `apps.common.search.search_words(search: str) -> list[str]` skips the small words and returns at most 10.

**API** (all under `/api/v1/`, signed-in only)
- `GET /places/?search=` returns `{"results": [{"id", "name", "region", "country"}]}`. `country` is its name. Fewer than 2 characters returns an empty list.
- `GET /organizations/places/` and `GET /events/places/` return `{"results": [{"country", "city"}]}`.
- `GET /events/` adds `search`, `place`, `date_from`, `date_to`. `GET /organizations/` adds `place`.
- An unknown place returns 400 with a `place` field error. Reversed dates return 400 with a `date_to` field error.
- Organization list and detail add `place`: `{"id", "name", "region", "country"}` or `null`. Writes take `place_id`, a number or `null`.
- Event writes take an optional `location.place_id`.

**Frontend**
- Address: `/search?q=&place=&date=&from=&to=&type=&page=` (design FR-5).
- `src/app/search/_lib/params.ts` exports `SearchParams`, `parseSearchParams(raw)`, `searchDates(params, now)`, `searchableTypes(params)` and `searchHref(params, changes)`.

## Tasks

### Phase 1: Standard place list
**Status**: Completed · **Progress**: 10/10 (100%) · **Phase Started**: 2026-12-25 03:28:17 UTC+1 · **Phase Completed**: 2026-12-25 03:34:27 UTC+1

- [x] 1.0 Create `apps/places` and load the standard place names
  - **Relevant Documentation:**
    - `backend/config/docs/AGENTS.MD` - settings conventions
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - app layout and test commands
    - `backend/apps/legal/docs/AGENTS.MD`, `backend/apps/legal/docs/architecture.md` - an app with its own startup command
    - `infra/docs/AGENTS.MD`, `infra/docs/architecture.md`, `infra/docs/deployment.md`, `infra/docs/setup.md` - release job and local startup
    - `docs/features/site-search/design.md` - FR-36 to FR-42, section 7 "Standard place list"
    - `AGENTS.md`, `docs/AGENTS.MD`, `docs/architecture.md` - project-wide context
  - [x] 1.1 Create the app and its models.
    - Copy the shape of `apps/health/apps.py`. Add `"apps.places"` to `INSTALLED_APPS` before `apps.organizations`, and a logging entry like the other apps have.
    - Write the four models from the contract. Add constraints: exactly one of `place` and `country` is set on `PlaceName`, and one `key` for each place and for each country.
    - Create the migration. Check: `manage.py makemigrations --check` passes.
    - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min
  - [x] 1.2 Write `normalize_place_name()` in `apps/places/names.py`, with tests: "København" gives "københavn", "Malmö" gives "malmo", "St. Louis" and "St Louis" match, and a name with no letters or digits gives an empty string. Everything below uses it.
    - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min
  - **Parallel Group A** (after 1.2 completes):
    - [x] 1.3 Write the lookups in `apps/places/selectors.py` and `services.py` (FR-8, FR-39, FR-40), with `tests/factories.py`.
      - `places_resolve`: split at commas. One part can be a town, a country or both. Two parts are a town and its country. More than two parts, or an empty part, is unknown.
      - When any active place has the typed text as its **standard** name, ignore places that only have it as another name. For two parts, apply this inside the chosen country.
      - `place_for_event`: when several places fit, choose the one whose `region` equals `state`. If there is still more than one, ask for a `place_id`. If there is none, say "This town is not in our list. Use the nearest larger town; the venue and street keep the exact address."
      - `place_search`: active places with any name that starts with the text, largest population first, no duplicates.
      - Tests: other spellings, accents, "UK", "London" (two places), "London, Canada", "Singapore" (town and country), "Bristol" with a misleading other name, unknown and inactive places.
      - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min
    - [x] 1.4 Write the `places_build_data` command and build the data file (FR-36 to FR-38).
      - Download `cities15000.zip`, `countryInfo.txt` and `admin1CodesASCII.txt` from `https://download.geonames.org/export/dump/` over HTTPS.
      - Drop feature codes `PPLX`, `PPLH`, `PPLQ` and `PPLW`.
      - Add a `CITY_DISTRICTS` rule: drop every place in `GB`/`ENG`/`GLA` except London (2643743), and in `US`/`NY` counties `005`, `047`, `061`, `081` and `085` except New York City (5128581). Write a comment that says how to add a city.
      - Drop the former countries `AN` and `CS`, and names over 200 characters.
      - `apps/places/data/country_names.json`: extra country names. Include at least UK, Great Britain, USA, US, America, Holland, Netherlands, DRC, Côte d'Ivoire, Cape Verde, Swaziland, Czech Republic, UAE and The Gambia. Add both country codes for every country in the command.
      - Write compressed JSON lines to `apps/places/data/places.jsonl.gz`, with a version (the build date) in the first line. Sort by id, and set the gzip time to 0, so the same input gives the same file.
      - Check: the file is about 3 MB or less, and holds London, Copenhagen, Accra and Leeds but not Islington or Brooklyn.
      - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min
    - [x] 1.5 Write `GET /api/v1/places/` in `apis.py`, `serializers.py` and `urls.py`, and add it to `config/urls.py`. Test authentication, short text, the 10-item limit, the order, a fixed number of queries, and that it appears in the API docs. Use the contract; if 1.3 is not finished, write against its signature.
      - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min
    - [x] 1.6 Write the Django admin (FR-41).
      - Staff can add a `Place`, and add names to a place or country inline. Fields that came from GeoNames are read-only, except `is_active`.
      - Saving a new place also creates its standard `PlaceName`. Fill in `key` when a name is saved.
      - Test adding a place in admin and finding it with `places_resolve`.
      - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min
  - [x] 1.7 Write the `places_load` command and run it wherever the app starts (FR-41; after Parallel Group A).
    - Add the setting `PLACES_DATA_FILE`. In `config/settings/test.py`, point it to a small sample, `apps/places/tests/data/places_sample.jsonl.gz`. Include every town that the seeds and event tests use, such as London, Manchester, Leeds, Bristol, Birmingham, Copenhagen, Århus, Odense and Accra, plus London in Canada and two US towns with the same name.
    - Load in one transaction, in batches. Match on `geoname_id`. Do nothing when the version is the same. Mark missing places inactive; never set an existing place back to active, because staff may have hidden it.
    - Replace only names with `is_custom=False`. Never change staff places or names.
    - Run it from `backend/docker/start` after `migrate`, from `seed_dev` before organizations, and from `infra/swarm/deploy.sh` right after `migrate` in the same release job (a failure must stop the release).
    - Tests: first load, second load, newer version, removed place, hidden place, staff place and name kept.
    - Check: time a full load on a local PostgreSQL database and write the result in the completion summary. If it takes over 60 seconds, make the batches faster before going on.
    - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min
  - [x] 1.8 Run `task test:backend`, `task lint:backend`, `task typecheck:backend` and `task infra:validate`. Fix what they find.
    - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min
  - [x] 1.9 Write the component docs.
    - Create `backend/apps/places/docs/AGENTS.MD`, `architecture.md` (models, standard name rule, district rule) and `setup.md` (load, refresh the data, add a missing town, licence).
    - Update the app list in `backend/docs/AGENTS.MD`, and the release job in `infra/docs/deployment.md` and `infra/docs/setup.md`.
    - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min
  - [x] 1.10 Write `docs/tasks/TASK-1.0-SITE-SEARCH-PLACES-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-25 03:28:17 UTC+1 · **Completed**: 2026-12-25 03:34:27 UTC+1 · **Duration**: 6 min

### Phase 2: Search in the API
**Status**: Completed · **Progress**: 8/8 (100%) · **Phase Started**: 2026-12-25 03:35:39 UTC+1 · **Phase Completed**: 2026-12-25 03:40:19 UTC+1

- [x] 2.0 Link businesses and events to places, and add the search filters
  - **Relevant Documentation:**
    - `backend/apps/places/docs/AGENTS.MD`, `backend/apps/places/docs/architecture.md` - place lookup (from Phase 1)
    - `backend/apps/organizations/docs/AGENTS.MD`, `backend/apps/organizations/docs/architecture.md` - business rules and search
    - `backend/apps/events/docs/AGENTS.MD`, `backend/apps/events/docs/architecture.md` - event location, audit and list
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - quiz list and tags
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md`, `backend/docs/api/README.md` - API conventions and how to rebuild the schema files
    - `docs/features/site-search/design.md` - FR-6 to FR-17, FR-31 to FR-34, FR-39, FR-40
    - `AGENTS.md`, `docs/AGENTS.MD`, `docs/architecture.md` - project-wide context
  - [x] 2.1 Create `backend/apps/common/search.py` with `search_words()`. Move the skipped words and the limit of 10 there from `apps/organizations/selectors.py`, and use it in `_search_filter`. Keep the rule that a search made only of skipped words still uses them. The organization tests must pass unchanged.
    - **Started**: 2026-12-25 03:35:39 UTC+1 · **Completed**: 2026-12-25 03:40:19 UTC+1 · **Duration**: 5 min
  - **Parallel Group B** (after 2.1 completes; each sub-task stays in its own app):
    - [x] 2.2 Organizations.
      - Add `place` (nullable, `on_delete=PROTECT`) with a migration, and show it in the admin with a search field.
      - Accept `place_id` in create and update. Reject an unknown or inactive place. Clear it when the business is online only.
      - Return `place` in list and detail, and load it with `select_related`. Leave the public summary as it is.
      - `organization_list(place=...)`: online-only businesses for "online"; otherwise businesses whose place or country matches, **or** those with no place, not online only, whose address has every typed part as whole words (FR-9). Escape the text with `re.escape` and use `iregex` with explicit separators, not `\b`.
      - Add place and country names to the word search, and add `GET /organizations/places/`.
      - `seeds.py`: give each physical business its town, also when the business already exists without one.
      - Tests: each rule above, "Bristol" not matching "Bristolton", a fixed number of queries, authentication and API docs.
      - **Started**: 2026-12-25 03:35:39 UTC+1 · **Completed**: 2026-12-25 03:40:19 UTC+1 · **Duration**: 5 min
    - [x] 2.3 Events.
      - Add `place` (nullable, `on_delete=PROTECT`) with a migration.
      - In `validate_event_location`, look up the place from `location.place_id`, or else from city, country and state. Save the link and write the standard names to `location_city` and `location_country`. With a `place_id`, city, country and state may be left out; fill them from the place, using the town name as the state when the place has no region.
      - `event_update` must keep the link when the location is not sent, and clear it for a web location. A changed spelling that gives the same standard name must not create an audit entry.
      - Use the same lookup in the `EventAdmin` form.
      - `event_list`: add `search` (title, description, organization name, category label, venue, city, country), `place` ("online" means web events), `date_from` and `date_to`. A date matches when `start_at < date_to + 1 day` and `end_at > date_from`, in UTC, on top of the existing "not ended" rule.
      - Write the `places_link` command: link events with no place, and list those that do not match. Safe to run again.
      - Existing tests that save events through the service or API need places: add a fixture that creates them. Tests that only use `EventFactory` need no change.
      - Tests: known, other-spelling, unknown and ambiguous towns; both edges of a date range; an event over several days; reversed dates; all filters together; a fixed number of queries.
      - **Started**: 2026-12-25 03:35:39 UTC+1 · **Completed**: 2026-12-25 03:40:19 UTC+1 · **Duration**: 5 min
    - [x] 2.4 Quizzes. In `quiz_list`, every search word must be in the title or in a tag name. Use an `Exists` subquery for tags. Update the help text of `search`. Test word order, a tag match, that a quiz with two matching tags appears once, and that `active_question_count` stays right.
      - **Started**: 2026-12-25 03:35:39 UTC+1 · **Completed**: 2026-12-25 03:40:19 UTC+1 · **Duration**: 5 min
  - [x] 2.5 Run all backend checks and `manage.py makemigrations --check`, and fix what they find. Then run `seed_dev` on an empty local database and check that every seeded event at a physical place has a `place`.
    - **Started**: 2026-12-25 03:35:39 UTC+1 · **Completed**: 2026-12-25 03:40:19 UTC+1 · **Duration**: 5 min
  - [x] 2.6 Rebuild `openapi-internal.yaml` and `openapi-public.yaml` with the steps in `backend/docs/api/README.md`, and update `endpoints.md`. Check that the diff has only additions, apart from help texts.
    - **Started**: 2026-12-25 03:35:39 UTC+1 · **Completed**: 2026-12-25 03:40:19 UTC+1 · **Duration**: 5 min
  - [x] 2.7 Update `AGENTS.MD` and `architecture.md` in the docs folders of `organizations`, `events` and `quizzes`, and mention `apps/common` in `backend/docs/architecture.md`.
    - **Started**: 2026-12-25 03:35:39 UTC+1 · **Completed**: 2026-12-25 03:40:19 UTC+1 · **Duration**: 5 min
  - [x] 2.8 Write `docs/tasks/TASK-2.0-SITE-SEARCH-API-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-25 03:35:39 UTC+1 · **Completed**: 2026-12-25 03:40:19 UTC+1 · **Duration**: 5 min

### Phase 3: Town field, prompt and credit
**Status**: Completed · **Progress**: 7/7 (100%) · **Phase Started**: 2026-12-25 03:40:28 UTC+1 · **Phase Completed**: 2026-12-25 04:00:52 UTC+1

- [x] 3.0 Let owners choose their town, and prompt those who have not
  - **Relevant Documentation:**
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - organization form and server actions
    - `frontend/src/components/docs/AGENTS.MD` - shared components and footer
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - route conventions
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - Django client and sessions
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md` - frontend rules and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - visual rules
    - `docs/features/site-search/design.md` - FR-31 to FR-35, FR-42
    - `AGENTS.md`, `docs/AGENTS.MD` - project-wide context
  - [x] 3.1 Extend `account/organizations/_lib/schemas.ts`.
    - `OrganizationSchema` gets `place`, which may be null or missing.
    - The form values get `place_id` and `place_label`. The label only refills the field after an error; do not send it to Django.
    - `OrganizationInputSchema` requires `place_id` unless the business is online only: "Choose your town or city from the list." Send `null` when it is online only.
    - Add `placeLabel(place)`: name, region and country, without blanks.
    - Update `schemas.test.ts`.
    - **Started**: 2026-12-25 03:40:28 UTC+1 · **Completed**: 2026-12-25 03:46:00 UTC+1 · **Duration**: 6 min
  - **Parallel Group C** (after 3.1 completes):
    - [x] 3.2 Build the town field (FR-32).
      - Add the server action `searchPlaces(text)` to `account/organizations/actions.ts`. It checks the text with Zod and calls `/places/` through `djangoGet`. Read `place_id` and `place_label` in `readFormValues`.
      - `_components/PlacePicker.tsx`: an ARIA combobox. Wait 250 ms after typing, ignore answers that arrive out of order, and support arrow keys, Enter, Escape and Tab. Announce the number of choices. Changing the text clears the chosen place. Say so when nothing is found or the search fails.
      - Put it in `OrganizationForm.tsx` above the address, hidden with it when "online only" is ticked. The Address field keeps its label, because tests and screen readers rely on it.
      - Tests: keyboard and mouse choice, cleared choice, slow and failed answers, values kept after an error.
      - **Started**: 2026-12-25 03:40:28 UTC+1 · **Completed**: 2026-12-25 03:46:00 UTC+1 · **Duration**: 6 min
    - [x] 3.3 Add the prompt (FR-35) to `account/organizations/page.tsx` and `businesses/[businessId]/page.tsx`: "Add your town or city so people nearby can find you.", with a link to the edit form. Put the condition in one shared function and reuse `isOrganizationOwner`. Tests: shown to the owner; hidden from others, for online-only businesses and once a place is saved.
      - **Started**: 2026-12-25 03:40:28 UTC+1 · **Completed**: 2026-12-25 03:46:00 UTC+1 · **Duration**: 6 min
    - [x] 3.4 Add "Place names from GeoNames, CC BY 4.0" to the footer in `components/page-shell.tsx` (FR-42), with links to `https://www.geonames.org/` and `https://creativecommons.org/licenses/by/4.0/`. Update `page-shell.test.tsx`.
      - **Started**: 2026-12-25 03:40:28 UTC+1 · **Completed**: 2026-12-25 03:46:00 UTC+1 · **Duration**: 6 min
  - [x] 3.5 Run `npm run lint`, `npm run typecheck`, `npm test` and `npm run build`. Then check the form in the browser pane: both themes, phone width, keyboard only.
    - **Started**: 2026-12-25 03:46:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 15 min
  - [x] 3.6 Update `frontend/src/app/account/docs/implementation.md` and `frontend/src/components/docs/AGENTS.MD`.
    - **Started**: 2026-12-25 03:46:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 15 min
  - [x] 3.7 Write `docs/tasks/TASK-3.0-SITE-SEARCH-TOWN-FIELD-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-25 03:46:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 15 min

### Phase 4: Results page and search dialog
**Status**: Completed · **Progress**: 9/9 (100%) · **Phase Started**: 2026-12-25 03:46:00 UTC+1 · **Phase Completed**: 2026-12-25 04:00:52 UTC+1

- [x] 4.0 Build `/search` and connect the header search
  - **Relevant Documentation:**
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - route conventions
    - `frontend/src/components/docs/AGENTS.MD` - list pages and header
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - proxy headers, Django client and sessions
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md` - frontend rules and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - list recipe, patterns and colours
    - `docs/features/site-search/design.md` - FR-1 to FR-5, FR-10 to FR-30, section 6
    - `AGENTS.md`, `docs/AGENTS.MD` - project-wide context
  - [x] 4.1 Write `src/app/search/_lib/params.ts` with the functions in the contract (FR-5, FR-13 to FR-16, FR-24 to FR-26).
    - `searchDates` returns the from and to days in UTC, or the reversed-dates error. `searchableTypes` returns the types that can match and the sentence that explains the rest.
    - `searchHref` keeps the search, drops empty values, and goes back to page 1 unless a page is given.
    - Also export functions that build the Django query for each type.
    - Tests: bad values, repeated values, too-long text, each shortcut on a weekday, a Saturday, a Sunday and 31 December, one-sided ranges and reversed ranges.
    - **Started**: 2026-12-25 03:46:00 UTC+1 · **Completed**: 2026-12-25 03:49:00 UTC+1 · **Duration**: 3 min
  - **Parallel Group D** (after 4.1 completes):
    - [x] 4.2 Keep the search through login (FR-29). In `src/proxy.ts`, also set `x-afrourban-search` to the query string. In `src/lib/api/access-token.ts`, make `currentPathname()` add it. The account layout reads the path header itself and must not change. Update `access-token.test.ts`, and test that a value sent by the browser is overwritten.
      - **Started**: 2026-12-25 03:46:00 UTC+1 · **Completed**: 2026-12-25 03:49:00 UTC+1 · **Duration**: 3 min
    - [x] 4.3 Build `_components/SearchForm.tsx` and its styles (FR-11, FR-12, FR-16, FR-18).
      - A `next/form` GET form with the `list-filters` style: Words, "Town, city or country" with a `datalist`, and When. Show the from and to fields only for "Choose dates", using `:has()`. Say that days are in UTC.
      - One gold Search button, and "Clear search" when something is set. Show field errors with `aria-describedby`. Do not carry over `page`; keep `type`.
      - Put new CSS in `styles/search.css` and import it in `globals.css`.
      - **Started**: 2026-12-25 03:46:00 UTC+1 · **Completed**: 2026-12-25 03:49:00 UTC+1 · **Duration**: 3 min
    - [x] 4.4 Build `_components/TypeFilter.tsx` and `_components/ResultSections.tsx` (FR-20 to FR-22, design section 6).
      - `TypeFilter`: links with counts in a `nav` labelled "Content type", and `aria-current="page"` on the current one.
      - `ResultSections`: event and business `rows` with a topic mark, `QuizBlocks` with a title, at most 4 items, and "See all 12 events" when there are more. A failed type shows its error in its own section.
      - Put CSS in `styles/search-results.css`.
      - **Started**: 2026-12-25 03:46:00 UTC+1 · **Completed**: 2026-12-25 03:49:00 UTC+1 · **Duration**: 3 min
    - [x] 4.5 Replace the placeholder in `components/search-modal.tsx` (FR-1 to FR-4): a `next/form` to `/search` with the three fields and the gold button. Close the dialog on submit without cancelling the navigation. Give fields visible labels. Keep the focus behaviour. Add `tests/unit/components/search-modal.test.tsx`.
      - **Started**: 2026-12-25 03:46:00 UTC+1 · **Completed**: 2026-12-25 03:49:00 UTC+1 · **Duration**: 3 min
  - [x] 4.6 Build `src/app/search/page.tsx` (after Parallel Group D; FR-18 to FR-30).
    - Signed out: `ListSignIn` with the full address. No criteria: the form and links to the three lists, with no result requests. Reversed dates: the error, with no requests.
    - Otherwise ask for each type that can match at the same time: 4 items for All; 20 for the chosen type and 1 for the others. Load the two place lists too, and merge them for the suggestions.
    - A `place` field error from Django shows the FR-12 message once beside the form, with no result sections.
    - One type uses `WeekLoom`, `KindRows` or `QuizBlocks` through `ListPage`. Check that heading levels stay in order.
    - No results: repeat the search in words, suggest removing a filter, and say that ended events are not included when a date is set.
    - Set `robots: { index: false }`.
    - Tests in `tests/unit/search/`: every case above, left-out types, a chosen type that is left out, one failed type, and the exact Django requests.
    - **Started**: 2026-12-25 03:46:00 UTC+1 · **Completed**: 2026-12-25 03:49:00 UTC+1 · **Duration**: 3 min
  - [x] 4.7 Run `npm run lint`, `npm run typecheck`, `npm test` and `npm run build`. Then check the page and dialog in the browser pane with seeded data: both themes, phone width, keyboard only.
    - **Started**: 2026-12-25 03:49:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 12 min
  - [x] 4.8 Create `frontend/src/app/search/docs/AGENTS.MD` and `implementation.md`. Update the docs in `frontend/src/app/docs/`, `frontend/src/components/docs/` and `frontend/src/lib/docs/`.
    - **Started**: 2026-12-25 03:49:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 12 min
  - [x] 4.9 Write `docs/tasks/TASK-4.0-SITE-SEARCH-RESULTS-PAGE-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-25 03:49:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 12 min

### Phase 5: Browser tests, full check and shared docs
**Status**: Completed · **Progress**: 6/6 (100%) · **Phase Started**: 2026-12-25 03:50:00 UTC+1 · **Phase Completed**: 2026-12-25 04:00:52 UTC+1

- [x] 5.0 Prove that it works end to end, and update the project docs
  - **Relevant Documentation:**
    - `frontend/tests/docs/AGENTS.MD`, `frontend/docs/testing.md` - browser tests with and without Django
    - `backend/docs/testing.md`, `infra/docs/setup.md` - local stack and database
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - guides to update
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md` - project docs to update
    - `docs/features/site-search/design.md` - section 8 and "Verification"
    - `AGENTS.md` - project-wide context
  - **Parallel Group E** (after Phases 3 and 4 complete):
    - [x] 5.1 Update the browser tests.
      - `homepage.spec.ts`: replace the "nothing to find yet" test. Searching from the dialog opens `/search` with the values, closes the dialog, and asks a signed-out visitor to log in with the search kept in `callbackUrl`. This runs in CI.
      - New `search.spec.ts`, which skips without `E2E_DJANGO_MANAGE`: place, date and word searches, narrow by type, unknown place, and login that returns to the search.
      - `account-organizations.spec.ts`: choose a town in the form, and check that the prompt goes away.
      - **Started**: 2026-12-25 03:50:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 11 min
    - [x] 5.2 Check PostgreSQL, because the tests use SQLite. Against a local PostgreSQL database with the full list, run the place, address fallback and accent searches from the design, including an address with brackets or dots. Look at the query plans for `places_resolve` and `place_search`: both must use the index on `key`. Record the results in the completion summary.
      - **Started**: 2026-12-25 03:50:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 11 min
    - [x] 5.3 Update the shared docs.
      - `docs/features.md`: describe search and the place list. Correct the claims that search has no results and that there is no event list API.
      - `guide/COMPONENT_GUIDE.md`: `SearchModal`, the type filter (remove "filter chips" from "Still to come"), result sections and place picker. `guide/RECIPES.md`: a search page recipe.
      - `AGENTS.md`: project structure, key concepts and recent changes. `docs/architecture.md` where it lists the apps.
      - **Started**: 2026-12-25 03:50:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 11 min
  - [x] 5.4 Go through every item in the design's "Verification" section on a fresh local stack (after Parallel Group E). If the maintainer's stack is running, use separate ports and a separate database. Fix defects, then run every backend, frontend, browser and infra check again.
    - **Started**: 2026-12-25 03:50:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 11 min
  - [x] 5.5 Update `design.md` with decisions made while building, and mark this list complete. Note for the maintainer: the first release loads the list by itself, and `places_link` must be run once in any environment that already has events.
    - **Started**: 2026-12-25 03:50:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 11 min
  - [x] 5.6 Write `docs/tasks/TASK-5.0-SITE-SEARCH-CLOSEOUT-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-25 03:50:00 UTC+1 · **Completed**: 2026-12-25 04:00:52 UTC+1 · **Duration**: 11 min

## Requirement coverage

| Requirements | Tasks |
|---|---|
| FR-1 to FR-5 (dialog, address) | 4.1, 4.5 |
| FR-6, FR-7 (words) | 2.1 to 2.4 |
| FR-8 to FR-12 (place) | 1.3, 2.2, 2.3, 4.3, 4.6 |
| FR-13 to FR-17 (date) | 2.3, 4.1, 4.3, 4.6 |
| FR-18 to FR-28 (results) | 4.1, 4.3, 4.4, 4.6 |
| FR-29, FR-30 (access) | 4.2, 4.6 |
| FR-31 to FR-35 (business town) | 2.2, 3.1 to 3.3 |
| FR-36 to FR-42 (place list) | 1.1 to 1.7, 2.3, 3.4 |

## Verification

The work is done when all checks pass (`task test`, `task lint`, `task typecheck`, `task infra:validate`, `npm run build`, `npm run test:e2e`) and task 5.4 has gone through the design's "Verification" list without open defects.
