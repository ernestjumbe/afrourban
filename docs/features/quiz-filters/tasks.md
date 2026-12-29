# Quiz filters and tags: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

Members cannot narrow the quizzes on `/quizzes`, and a tag does not say whether it is a topic, a place or something else. This list builds the approved design: tags with a kind, countries and regions on quizzes, filters on `/quizzes`, and tag links on each quiz page.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means requirement n in design.md section 4.
- Every task includes its own tests. A task is done when its tests pass.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** Phase 1, then Phase 2. Phase 3 can start together with Phase 1, because it works against the contracts below with mocked responses. Phase 4 needs all three.
- **Branch:** `feat/quiz-filters`, from `main`, with design.md and this file as the first commit. Release all phases together. Commit and push only when the maintainer asks.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task after the group.
3. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 4.

## Found while planning

Checked against the code on 2026-12-29. Task 4.6 adds them to design.md.

1. **Another worktree changes the same files.** `feat/question-review-fields` has uncommitted work from 25 December in the models, services, selectors, serializers, admin and API schema files of `apps/quizzes`. It adds a difficulty and review notes to *questions*, so the features do not contradict each other. Its migration is numbered `0002`, which `main` already uses. Do not touch that worktree. Whichever lands second merges and renumbers its migration.
2. **The data migration also runs in tests.** Every test database then starts with "General" and six periods. Existing tests that count or list all tags will fail and must be updated. Tests that use real transactions empty the tables, so the code must create "General" when it is missing, not assume it.
3. **`PATCH` on a tag requires `name` today.** To change only a kind or colour, `name` must become optional there. An empty `PATCH` changes nothing.
4. **The public API schema changes too.** `GET /quizzes/{id}/` and the question of the day are public. Generate both files again: `openapi-public.yaml` and `openapi-internal.yaml`.
5. **`CollapsibleSearch` hides the form on a phone when JavaScript is off.** Its button then does nothing. Hide the form only inside `@media (scripting: enabled)`. This also fixes `/search`.
6. **Seed quizzes are only added when their title is missing.** An existing local database does not get the new tags, so use a fresh database for 4.4.
7. **Antarctica has no region in the UN list.** Give it a region of its own at the top level. Taiwan goes in East Asia and Kosovo in Southern Europe.
8. **During a blue/green release, the old version can still publish a quiz without a topic.** The admin filter of FR-35 therefore also needs a "No topic" choice.

## Shared contracts (fixed; parallel work relies on them)

**Models**

- `places.Region(code, name, parent)`: `code` is the primary key, a slug of at least three characters. `places.Country.region` is nullable, `SET_NULL`.
- `quizzes.TagKind`: `topic`, `period`, `other`. `quizzes.TopicColour`: `music`, `food`, `style`, `history`.
- `quizzes.Tag`: `kind`, `colour`, `position`, `is_default`. `quizzes.Quiz`: `countries`, `regions`.

**Functions** (keyword arguments only)

- `places/services.py`: `regions_load() -> None`. `places/selectors.py`: `region_codes_within(*, code) -> set[str]`, empty for an unknown code.
- `quizzes/services.py`:
  - `default_topic_get() -> Tag`: finds or creates "General".
  - `quizzes_ensure_topic(*, quiz_ids) -> None`: gives "General" to those that are published and have no topic.
  - `tag_create(*, name, kind="other", colour="", position=0)`, and `tag_update(*, tag, ...)` with the same fields, all optional.
  - `quiz_create` and `quiz_update` accept `country_codes` and `region_codes`.
- `quizzes/selectors.py`:
  - `quiz_list(..., country=None, region=None, length=None)`
  - `quizzes_not_played(*, queryset, user)`
  - `quiz_filter_options() -> dict`

**API**

| Request | Answer |
|---|---|
| `GET /api/v1/quizzes/?country=GH&region=west-africa&length=short&not_played=true&tags=music,before-1500` | The list as today. `400` for an unknown `length`; an unknown country, region or tag finds nothing. |
| `GET /api/v1/quizzes/filters/` (login required) | `{topics, periods, tags, regions, countries}` |

- `topics`: `{name, slug, colour}`. `periods` and `tags`: `{name, slug}`. `regions`: `{code, name, parent}`. `countries`: `{code, name, region}`.
- `regions` also contains the parents of every region it lists, so the page can build its groups.
- A tag inside a quiz is `{id, name, slug, kind, colour}`. In the member profile it stays without `slug`.
- A quiz also has `countries` and `regions`, each `{code, name}`.

**Frontend**

- `lib/topics.ts`: `quizTopic(tags: { name: string; kind?: string; colour?: string }[]): TopicClass`.
- `app/quizzes/_lib/filters.ts`: `parseQuizFilters(params)`, `quizListQuery(filters, page)`, `quizFilterValues(filters)` (for links and page links), `quizFiltersHref(changes)`, `filtersLabel(filters, options)`, `hasFilters(filters)`.
- `components/collapsible-form.tsx`: `CollapsibleForm({ search, label, children })`, moved from `CollapsibleSearch`.

## Tasks

### Phase 1: Tags, countries and regions in the database

**Status**: Completed
**Progress**: 6/6 tasks complete (100%)
**Phase Started**: 2026-12-29 16:46:05 UTC+1
**Phase Completed**: 2026-12-29 16:49:30 UTC+1

- [x] 1.0 Store what a quiz is about
  - **Relevant Documentation:**
    - `backend/apps/places/docs/AGENTS.MD`, `backend/apps/places/docs/architecture.md`, `backend/apps/places/docs/setup.md` - the standard list and how it is loaded
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - quiz data model and rules
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - backend layout and tests
    - `docs/features/quiz-filters/design.md` - sections 4 and 7
    - `docs/architecture.md`, `AGENTS.md` - project-wide context, and the rule that migrations must suit the previous release
  - [x] 1.1 Add `Region` and `Country.region` to `apps/places/models.py`, with migration `0003`.
    - Add a database check that `code` has at least three characters, so it can never look like a country code.
    - Add `make_region(code, name, parent=None)` to `apps/places/tests/factories.py`.
    - Register `Region` in the admin as read-only, and show `region` read-only on the country page.
    - **Started**: 2026-12-29 16:46:05 UTC+1 · **Completed**: 2026-12-29 16:49:30 UTC+1 · **Duration**: 3 min (whole group)
  - **Parallel Group A** (after 1.1 completes):
    - [x] 1.2 Load the regions. Owns `apps/places/data/regions.json`, `services.py`, `selectors.py`, `management/commands/places_load.py` and the places tests.
      - The file lists each region with its code, name, parent and country codes, following UN M49 (FR-12, FR-13, finding 7). Top level: Africa, The Americas, Antarctica, Asia, Europe, Oceania. Use everyday names, such as "Central Africa" for the UN's "Middle Africa".
      - `regions_load` adds and updates, skips countries that are not in the database, and never deletes a region, because quizzes may use it.
      - Call it from `places_load` on both paths: after a full load, and before the early return when the list is up to date.
      - Test: every country in the committed `places.jsonl.gz` has exactly one region, no code is unknown, every parent exists, loading twice changes nothing, regions load when places are already up to date, and `region_codes_within("africa")` contains `west-africa`.
      - **Started**: 2026-12-29 16:46:05 UTC+1 · **Completed**: 2026-12-29 16:49:30 UTC+1 · **Duration**: 3 min (whole group)
    - [x] 1.3 Extend `Tag` and `Quiz` in `apps/quizzes/models.py`, with schema migration `0004`. Owns `models.py`, that migration, `tests/factories.py` and `tests/test_models.py`.
      - Give every new `Tag` column a `db_default` as well as a `default`: the previous release adds tags without them.
      - Constraints: at most one default tag, the default is a topic, and only topics have a colour.
      - `clean()` reports the same rules as readable errors (FR-1 to FR-3).
      - Factories: `TopicFactory` and `PeriodFactory`, based on `TagFactory`.
      - Test each constraint, and that a row written without the new columns becomes `other`.
      - **Started**: 2026-12-29 16:46:05 UTC+1 · **Completed**: 2026-12-29 16:49:30 UTC+1 · **Duration**: 3 min (whole group)
  - [x] 1.4 Add the data migration `0005` (after Parallel Group A completes; it needs only 1.3).
    - Existing tags become topics with a colour when their name is in today's `TAG_TOPICS` in `frontend/src/lib/topics.ts`. Copy that list into the migration, ignoring letter case. All others stay `other` (FR-37).
    - Create "General", or turn the existing tag with the slug `general` into the default topic, without a colour. Give it to every published quiz without a topic (FR-38).
    - Create the six periods of FR-39 with positions 10, 20, 30 and so on. If a slug is already used, change that tag into a period.
    - Going back must not delete anything: use a reverse step that does nothing.
    - Test like `apps/users/tests/test_migrations_username_backfill.py`: with tags, without tags, with an existing "general", and with unpublished quizzes, which stay unchanged.
    - Update existing tests that count or list every tag (finding 2).
    - **Started**: 2026-12-29 16:46:05 UTC+1 · **Completed**: 2026-12-29 16:49:30 UTC+1 · **Duration**: 3 min (whole group)
  - [x] 1.5 Update the docs: `AGENTS.MD`, `architecture.md` and `setup.md` in `backend/apps/places/docs/` (regions, source, how to change them), and `AGENTS.MD` and `architecture.md` in `backend/apps/quizzes/docs/` (kinds, colours, default topic, places).
    - **Started**: 2026-12-29 16:46:05 UTC+1 · **Completed**: 2026-12-29 16:49:30 UTC+1 · **Duration**: 3 min (whole group)
  - [x] 1.6 Check the phase: `task test:backend`, `task lint:backend`, `task typecheck:backend` and `manage.py makemigrations --check --dry-run`. Fix what fails, then write `docs/tasks/TASK-1.0-QUIZ-FILTERS-DATA-COMPLETION-SUMMARY.md` with what was built, decisions, files and test results.
    - **Started**: 2026-12-29 16:46:05 UTC+1 · **Completed**: 2026-12-29 16:49:30 UTC+1 · **Duration**: 3 min (whole group)

### Phase 2: Rules, filters and staff tools in Django

**Status**: Completed
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-29 16:49:30 UTC+1
**Phase Completed**: 2026-12-29 16:58:01 UTC+1

- [x] 2.0 Filter quizzes and let staff tag them
  - **Relevant Documentation:**
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - services, selectors, staff API and admin
    - `backend/apps/places/docs/AGENTS.MD`, `backend/apps/places/docs/architecture.md` - names and regions
    - `backend/apps/members/docs/AGENTS.MD`, `backend/apps/members/docs/architecture.md` - quizzes on a profile
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - errors, layout, tests on PostgreSQL
    - `backend/docs/api/README.md`, `backend/docs/api/endpoints.md` - endpoint list and how to generate the schema files
    - `docs/features/quiz-filters/design.md` - sections 4 and 7
    - `docs/features/quiz-app/design.md` - rules for published quizzes
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - **Parallel Group B** (after Phase 1 completes):
    - [x] 2.1 Write the rules in `apps/quizzes/services.py`. Owns that file and `tests/test_services_authoring.py`.
      - Add the functions in the contracts. Unknown country or region codes give a `400` on their field, as `_resolve_tags` does for tags.
      - `quiz_publish`, `quiz_update`, `tag_update` and `tag_delete` call `quizzes_ensure_topic` in the same transaction. Collect the affected quizzes **before** deleting a tag or changing its kind (FR-8).
      - Changing a topic to another kind also clears its colour.
      - Deleting the default topic, or changing its kind, raises `Conflict` with the code `default_topic` (FR-9).
      - Test every way to lose the last topic, that an unpublished quiz gets nothing, that "General" stays when another topic is added (FR-11), that publishing without a topic works (FR-10), and that "General" is created when missing.
      - **Started**: 2026-12-29 16:49:30 UTC+1 · **Completed**: 2026-12-29 16:58:01 UTC+1 · **Duration**: 9 min (whole group)
    - [x] 2.2 Write the filters in `apps/quizzes/selectors.py`. Owns that file, `tests/test_selectors_authoring.py` and a new `tests/test_selectors_filters.py`.
      - `region` uses `region_codes_within` and matches the quiz's regions or the regions of its countries (FR-14). `country` matches countries only (FR-15). Use `Exists`, not joins.
      - `length`: up to 5, 6 to 10, 11 or more (FR-18). Keep the limits in one place.
      - `quizzes_not_played` leaves out quizzes with a completed attempt of this user, alone or in a game (FR-19).
      - Words also match names of countries and regions. Other country names count from three letters, and two-letter names only when typed in capitals (FR-20). Compare other names through `PlaceName.key` and `normalize_place_name`.
      - `quiz_filter_options` looks at published quizzes only, with periods by position and everything else by name (FR-21).
      - Prefetch countries and regions. The query count test of `quiz_get_by_id` goes from 3 to 5; no other count may grow with the number of quizzes.
      - Test each filter alone and all together, that no quiz appears twice, that `active_question_count` stays right, that another member's attempts change nothing, and that "in", "to" and "us" do not match country codes while "UK" does.
      - **Started**: 2026-12-29 16:49:30 UTC+1 · **Completed**: 2026-12-29 16:58:01 UTC+1 · **Duration**: 9 min (whole group)
  - **Parallel Group C** (after Parallel Group B completes):
    - [x] 2.3 Extend the API. Owns `serializers.py`, `apis.py` and `urls.py` in `apps/quizzes`, `apps/members/serializers.py`, and the API tests.
      - Add the filters, `GET /quizzes/filters/`, the new fields in answers, and the staff fields as in the contracts.
      - Make `name` optional in the staff tag `PATCH` (finding 3), and add a `kind` filter to the staff tag list.
      - Test: `401` for `filters/` when signed out; `400` for a wrong `length`; staff can retag a published quiz (FR-5); leaving out `country_codes` changes nothing and an empty list clears it; `409` for the default topic; no quiz field shows which questions it has.
      - Add the new path to `tests/test_api_docs.py`.
      - **Started**: 2026-12-29 16:49:30 UTC+1 · **Completed**: 2026-12-29 16:58:01 UTC+1 · **Duration**: 9 min (whole group)
    - [x] 2.4 Extend the Django admin. Owns `apps/quizzes/admin.py` and `tests/test_admin_site.py`.
      - Tags: kind, colour and position in the form and list, and a kind filter (FR-33). For the default topic, `kind` is read-only and there is no delete (FR-9).
      - Quizzes: `filter_horizontal` for tags, countries and regions (FR-34), and list filters "Topic" (a topic, "General only", "No topic") and "Place" (has one, has none) (FR-35).
      - The admin saves without the services, so call `quizzes_ensure_topic` in `QuizAdmin.save_related` and in `TagAdmin.save_model`, `delete_model` and `delete_queryset`.
      - Test all of these through the admin pages, including deleting several tags at once with the default among them.
      - **Started**: 2026-12-29 16:49:30 UTC+1 · **Completed**: 2026-12-29 16:58:01 UTC+1 · **Duration**: 9 min (whole group)
  - **Parallel Group D** (after Parallel Group C completes):
    - [x] 2.5 Tag the seed quizzes in `apps/quizzes/seeds.py`.
      - `SeedQuiz` gets topics with colours, countries, regions, periods and other tags. Together, the seven quizzes must use every kind of filter, and at least one must be about a single West African country.
      - A country or region that is not loaded is left out without an error.
      - Test that running it twice gives the same result, with and without regions in the database.
      - **Started**: 2026-12-29 16:49:30 UTC+1 · **Completed**: 2026-12-29 16:58:01 UTC+1 · **Duration**: 9 min (whole group)
    - [x] 2.6 Update the docs: `AGENTS.MD` and `architecture.md` in `backend/apps/quizzes/docs/`, `backend/apps/members/docs/architecture.md` for the tag fields, and `backend/docs/api/endpoints.md`. Generate **both** schema files again (finding 4).
      - **Started**: 2026-12-29 16:49:30 UTC+1 · **Completed**: 2026-12-29 16:58:01 UTC+1 · **Duration**: 9 min (whole group)
  - [x] 2.7 Check the phase (after Parallel Group D completes): the commands of 1.6, and the tests on PostgreSQL as `backend/docs/testing.md` describes, with `apps/places` added. Fix what fails, then write `docs/tasks/TASK-2.0-QUIZ-FILTERS-API-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-29 16:49:30 UTC+1 · **Completed**: 2026-12-29 16:58:01 UTC+1 · **Duration**: 9 min (whole group)

### Phase 3: Filters and tag links on the site

**Status**: Completed
**Progress**: 8/8 tasks complete (100%)
**Phase Started**: 2026-12-29 16:58:02 UTC+1
**Phase Completed**: 2026-12-29 17:03:09 UTC+1

- [x] 3.0 Let members find a quiz
  - **Relevant Documentation:**
    - `frontend/src/app/quizzes/games/docs/AGENTS.MD`, `frontend/src/app/quizzes/games/docs/implementation.md` - game pages that use the topic colour
    - `frontend/src/app/search/docs/AGENTS.MD`, `frontend/src/app/search/docs/implementation.md` - search in the address, and the collapsible form
    - `frontend/src/app/members/docs/implementation.md`, `frontend/src/app/og/docs/implementation.md` - other places with quiz colours and facts
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - routes
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - shared components and the Django client
    - `frontend/docs/architecture.md`, `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD` - conventions and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - required look and wording
    - `docs/features/quiz-filters/design.md` - sections 4 and 6
    - `AGENTS.md` - project-wide context
  - [x] 3.1 Read the new fields. Owns `app/quizzes/_lib/schemas.ts`, `app/quizzes/games/_lib/schemas.ts`, `lib/members/schemas.ts`, `lib/topics.ts` and every caller of `quizTopic`.
    - All new fields are optional. Add `QuizFilterOptionsSchema`.
    - `quizTopic` uses the first topic with a colour. When no tag has a `kind`, it uses today's name list; add a comment that the list goes one release later (FR-32).
    - `quizFacts` names topics and places (FR-31). Without a `kind`, it names all tags as today.
    - Test: old and new answers, no topic, no colour, and one, two and four places.
    - **Started**: 2026-12-29 16:58:02 UTC+1 · **Completed**: 2026-12-29 17:03:09 UTC+1 · **Duration**: 5 min (whole group)
  - **Parallel Group E** (after 3.1 completes):
    - [x] 3.2 Write `app/quizzes/_lib/filters.ts`, without I/O, following `app/events/_lib/filters.ts`.
      - Read the address as in FR-16. Two capital letters are a country, anything else that looks like a slug is a region.
      - Topic, period and tag go to Django together in `tags`.
      - Test in `tests/unit/quizzes/filters.test.ts`: every value, wrong and repeated values, links that keep the filters and go back to page 1, and the label in words.
      - **Started**: 2026-12-29 16:58:02 UTC+1 · **Completed**: 2026-12-29 17:03:09 UTC+1 · **Duration**: 5 min (whole group)
    - [x] 3.3 Move `CollapsibleSearch` to `components/collapsible-form.tsx` with the button text as a prop, and add the styles. Owns that component, `app/search/page.tsx`, `styles/search.css` and `styles/list.css`.
      - Hide the form only inside `@media (scripting: enabled)` (finding 5). `/search` otherwise behaves as before.
      - Add a checkbox and a "More filters" `details` to the `list-filters` styles, for both themes and with a visible focus.
      - Update the search page test.
      - **Started**: 2026-12-29 16:58:02 UTC+1 · **Completed**: 2026-12-29 17:03:09 UTC+1 · **Duration**: 5 min (whole group)
    - [x] 3.4 Correct the sentence about places in `app/search/_lib/params.ts`: "Place search covers events and Brand Spaces only." Update `params.test.ts`, `search-page.test.tsx` and `tests/e2e/search.spec.ts`. Add a `/quizzes?q=secret` address to the three tag tests in `tests/unit/lib/` (`analytics-tag`, `posthog-tag`, `sentry-tag`), and check that the words are removed.
      - The search page test is shared with 3.3: here, change only that sentence.
      - **Started**: 2026-12-29 16:58:02 UTC+1 · **Completed**: 2026-12-29 17:03:09 UTC+1 · **Duration**: 5 min (whole group)
  - **Parallel Group F** (after Parallel Group E completes):
    - [x] 3.5 Build the filters on `/quizzes`. Owns `app/quizzes/page.tsx`, the new `_components/QuizFilterForm.tsx`, and `tests/unit/lists/list-pages.test.tsx`.
      - Follow `EventFilterForm`: `next/form`, and `key` on each field so it resets with the address.
      - Load the list and the choices at the same time. Without the choices, leave out topic, place and period, but keep chosen values as hidden fields (FR-27).
      - Build the place groups as in design section 6, and show "No longer available" (FR-28).
      - "More filters" is open when length, period or "Not played yet" is set (FR-22). Show "Tagged: …" with "Remove" (FR-24).
      - `ListSignIn` gets the path with its filters (FR-29).
      - Test: every state in FR-22 to FR-29, and that the unfiltered page still shows "No quizzes are published yet." when there are none.
      - **Started**: 2026-12-29 16:58:02 UTC+1 · **Completed**: 2026-12-29 17:03:09 UTC+1 · **Duration**: 5 min (whole group)
    - [x] 3.6 Add "More like this" to the quiz page. Owns `app/quizzes/[quizId]/page.tsx`, the new `_components/QuizTagLinks.tsx`, and `tests/unit/details/detail-pages.test.tsx`.
      - A `nav` with a heading and one link for each topic, place, period and other tag (FR-30). Show nothing when the answer has no `kind`.
      - Test: signed in, signed out, and a quiz with only "General".
      - **Started**: 2026-12-29 16:58:02 UTC+1 · **Completed**: 2026-12-29 17:03:09 UTC+1 · **Duration**: 5 min (whole group)
  - [x] 3.7 Update the frontend docs (after Parallel Group F completes): `AGENTS.MD` and `architecture.md` in `frontend/src/app/docs/`, `implementation.md` in `frontend/src/app/search/docs/`, `AGENTS.MD` in `frontend/src/components/docs/`, and `architecture.md` in `frontend/src/lib/docs/`.
    - **Started**: 2026-12-29 16:58:02 UTC+1 · **Completed**: 2026-12-29 17:03:09 UTC+1 · **Duration**: 5 min (whole group)
  - [x] 3.8 Check the phase: `task lint:frontend`, `task typecheck:frontend`, `task test:frontend` and `task build:frontend`. Fix what fails, then write `docs/tasks/TASK-3.0-QUIZ-FILTERS-FRONTEND-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-29 16:58:02 UTC+1 · **Completed**: 2026-12-29 17:03:09 UTC+1 · **Duration**: 5 min (whole group)

### Phase 4: Proof, shared docs and release notes

**Status**: Completed
**Progress**: 6/6 tasks complete (100%)
**Phase Started**: 2026-12-29 17:03:09 UTC+1
**Phase Completed**: 2026-12-29 17:17:15 UTC+1

- [x] 4.0 Prove that it works and get it ready for release
  - **Relevant Documentation:**
    - `frontend/tests/docs/AGENTS.MD`, `frontend/docs/testing.md` - browser tests with and without Django
    - `backend/docs/testing.md` - backend tests and PostgreSQL
    - `infra/docs/AGENTS.MD`, `infra/docs/setup.md`, `infra/docs/deployment.md` - local stack and release steps
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - guides to update
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md` - project docs to update
    - `docs/features/quiz-filters/design.md` - sections 7 and 8, and Verification
    - `AGENTS.md` - project-wide context
  - **Parallel Group G** (after Phases 2 and 3 complete):
    - [x] 4.1 Write `tests/e2e/quiz-filters.spec.ts`.
      - Without Django (runs in CI): `/quizzes?topic=music` shows the login prompt and keeps the filter in its login link.
      - With `E2E_DJANGO_MANAGE`: filter by topic, place and difficulty, open a quiz, press a tag, clear the filters, and use the Back button.
      - **Started**: 2026-12-29 17:03:09 UTC+1 · **Completed**: 2026-12-29 17:17:15 UTC+1 · **Duration**: 14 min (whole group)
    - [x] 4.2 Update the shared docs: `docs/features.md`, `AGENTS.md` (recent changes, and key concepts for tag kinds, "General" and regions), the filter form, checkbox and `CollapsibleForm` in `guide/COMPONENT_GUIDE.md`, and the List page and Detail page recipes in `guide/RECIPES.md`.
      - **Started**: 2026-12-29 17:03:09 UTC+1 · **Completed**: 2026-12-29 17:17:15 UTC+1 · **Duration**: 14 min (whole group)
    - [x] 4.3 Write `docs/features/quiz-filters/tagging.md`, one page for staff: what each kind means, how to tag a quiz, when to use a region instead of countries, what "General" does, and how to find quizzes that still need tags.
      - **Started**: 2026-12-29 17:03:09 UTC+1 · **Completed**: 2026-12-29 17:17:15 UTC+1 · **Duration**: 14 min (whole group)
  - [x] 4.4 Go through "Verification" in design.md on a local stack (after Parallel Group G completes), with a fresh database (finding 6). If the maintainer's stack is running, use separate ports and a separate database.
    - Also upgrade a copy of a database made on `main`: run `migrate` and `places_load`, and check that every published quiz has a topic and every country a region.
    - Check both themes, phone width, keyboard only, JavaScript off, a long quiz title, and an error with the backend stopped.
    - Fix defects, then run every check of 2.7 and 3.8 and the browser tests again.
    - **Started**: 2026-12-29 17:03:09 UTC+1 · **Completed**: 2026-12-29 17:17:15 UTC+1 · **Duration**: 14 min (whole group)
  - [x] 4.5 Write `docs/tasks/TASK-4.0-QUIZ-FILTERS-CLOSEOUT-COMPLETION-SUMMARY.md`: results of all checks, defects found, and what staff do after the release (tag existing quizzes). Note that the name list in `lib/topics.ts` can go one release later.
    - **Started**: 2026-12-29 17:03:09 UTC+1 · **Completed**: 2026-12-29 17:17:15 UTC+1 · **Duration**: 14 min (whole group)
  - [x] 4.6 Update design.md with "Found while planning", decisions made while building, and the status "Built, not released". Mark this list complete.
    - **Started**: 2026-12-29 17:03:09 UTC+1 · **Completed**: 2026-12-29 17:17:15 UTC+1 · **Duration**: 14 min (whole group)

## Requirement coverage

| Requirements | Tasks |
|---|---|
| FR-1 to FR-6 (what a quiz is tagged with) | 1.3, 2.1, 2.3 |
| FR-7 to FR-11 (topics and "General") | 1.3, 1.4, 2.1, 2.4 |
| FR-12 to FR-15 (places) | 1.1, 1.2, 2.2 |
| FR-16 to FR-20 (what the filters do) | 2.2, 2.3, 3.2 |
| FR-21 to FR-29 (filters on the page) | 2.2, 3.3, 3.5, 4.1 |
| FR-30 to FR-32 (quiz page and blocks) | 3.1, 3.6 |
| FR-33 to FR-36 (staff tools) | 2.3, 2.4, 4.3 |
| FR-37 to FR-39 (existing data) | 1.4, 4.4 |

## Verification

The work is done when all checks pass (`task test`, `task lint`, `task typecheck`, `task build:frontend`, `task test:e2e` with `E2E_DJANGO_MANAGE` set, and the backend tests on PostgreSQL) and 4.4 has gone through the design's verification without open defects.
