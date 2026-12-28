# Brand Space rename: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

People read "business" for a feature that the addresses and the Django admin call "organization". This list builds the approved design: one name, "Brand Space", in every text and address that people see. The code, the API and the database keep "organization". Nothing is deployed yet, so there are no redirects.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means requirement n in design.md section 4.
- Every task includes its own tests. A task is done when its tests pass.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** Phase 1 and Phase 2 can run at the same time: they share no files, and the frontend tests use made-up Django answers. Phase 3 needs both.
- **Branch:** `feat/brand-space-rename`, from `feat/image-uploads`, or from `main` once that is merged. The first commit is design.md and this file. Release all phases together. Commit and push only when the maintainer asks.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If you find a mistake in someone else's file, write it down and fix it in the check sub-task after the group.
3. Shared docs (root `AGENTS.md`, `docs/`, `guide/`, `infra/docs/`) are edited only in Phase 3.

### Rules for every text

1. Write "Brand Space" and "Brand Spaces", always with both capitals (FR-1).
2. "business" may stay only in the texts listed in FR-6. Copy those texts exactly.
3. Never replace all at once. `organization` stays in API paths (`/organizations/`), field names (`organization_type`), error codes (`owns_organizations`), CSS classes, names in the code and `autoComplete="organization"`.
4. Comments, test names and names in the code may keep the old words. Do not change them just for this.

## Notes from the work

- `feat/image-uploads` was merged already, so the branch starts from `main` (`8a51c97`).
- The parallel groups were done one after another in one session, because most edits are single lines that share the same wording. So only the times of the phases are recorded, to the minute where they were not noted exactly.
- Task 3.3 did not use the local Compose stack. A second backend with its own PostgreSQL, Valkey, media folder and no Geoapify key ran beside it, so `infra/env/.env.local` and the local database were not changed. **The local database still needs `migrate`.**

## Found while planning

Checked against the code on 2026-12-28. Task 3.5 adds them to design.md.

1. **Migrations cannot be made in parallel.** `makemigrations events` also writes the waiting changes of apps that `events` depends on, such as `organizations`. So all three are made in one step (1.4), after the labels are done.
2. **Some old words in tests are Django's words.** `tests/unit/settings/account-deletion.test.ts` and `tests/unit/account/organizations/actions.test.ts` repeat messages from Django. They pass with the old text too, so nothing warns you. Change them to the new messages from FR-15.
3. **Two browser tests with old words run in CI without Django:** `homepage.spec.ts` and `registration.spec.ts`. The others (`account-organizations.spec.ts`, `search.spec.ts`) skip there, so run them locally.
4. **`share.test.ts` goes through every key in `SHARE_PAGES`.** It needs no new cases, but it does not notice an old key or an old word.
5. **An unknown `?type=` already means "all types".** FR-13 needs a test, but no extra code.

## Shared contracts (fixed; parallel work relies on them)

**Django messages** (FR-15):

| Where | New text |
|---|---|
| `DUPLICATE_NAME_ERROR` | You already have a Brand Space with this name. |
| `CONFIRM_NAME_MISMATCH_ERROR` | Type the Brand Space name exactly to confirm. |
| `PHYSICAL_ADDRESS_REQUIRED_ERROR` and `Organization.clean()` | Physical address is required for Brand Spaces with a physical presence. |
| `organizations/permissions.py` | You do not have permission to modify this Brand Space. / Only the owner can delete this Brand Space. |
| `ORGANIZATION_CREATE_PERMISSION_ERROR` | You do not have permission to create an event for this Brand Space. |
| `ORGANIZATION_NOT_FOUND_ERROR` | This Brand Space does not exist. |

**Frontend addresses**: `/brand-spaces`, `/brand-spaces/[businessId]`, `/account/brand-spaces`, `/account/brand-spaces/new`, `/account/brand-spaces/[id]/edit`, `/og/brand-spaces/<id>.png`.

**Share keys**: `brand-spaces`, `brand-space`, `your-brand-spaces`, `new-brand-space`, `edit-brand-space`.

**Search types**: `SEARCH_TYPES = ['events', 'brand-spaces', 'quizzes', 'people']`. Next to it in `app/search/_lib/params.ts`, `TYPE_NAMES: Record<SearchType, { heading: string; inSentence: string }>`, for example `{ heading: 'Brand Spaces', inSentence: 'Brand Spaces' }` and `{ heading: 'Events', inSentence: 'events' }`.

**Form IDs**: `OrganizationForm` uses the prefix `brand-space-${mode}`, so the town field is `brand-space-edit-place`.

## Tasks

### Phase 1: Django messages, admin and sample text

**Status**: Completed
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-28 23:00:19 UTC+1
**Phase Completed**: 2026-12-28 23:02 UTC+1

- [x] 1.0 Say "Brand Space" in everything that comes from Django
  - **Relevant Documentation:**
    - `backend/apps/organizations/docs/AGENTS.MD`, `backend/apps/organizations/docs/architecture.md` - rules and address handling
    - `backend/apps/events/docs/AGENTS.MD`, `backend/apps/events/docs/architecture.md` - hosts of an event and the admin
    - `backend/apps/images/docs/AGENTS.MD`, `backend/apps/images/docs/architecture.md` - image kinds
    - `backend/apps/legal/docs/AGENTS.MD`, `backend/apps/legal/docs/architecture.md` - legal pages and sample text
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - layout and how to run the tests
    - `backend/docs/api/README.md`, `backend/docs/api/endpoints.md` - how to generate the schema files
    - `docs/features/brand-space-rename/design.md` - FR-15 to FR-22 and FR-27
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - **Parallel Group A** (can start at once; do **not** run `makemigrations` here):
    - [x] 1.1 Change `apps/organizations/`. Owns that app and `apps/common/tests/test_admin.py`.
      - Set the messages from the contract in `services.py`, `permissions.py` and `Organization.clean()`.
      - In `models.py`, set `verbose_name = "Brand Space"`, `verbose_name_plural = "Brand Spaces"`, the label "type" on `organization_type`, and the new name in the help texts of the model fields.
      - In `apps.py`, set `verbose_name = "Brand Spaces"`. Do not change `name` or `label`.
      - Change the expected messages in `tests/test_services.py`, `test_api_collection.py`, `test_api_detail.py` and `test_api_branding.py`, and the example label in `common/tests/test_admin.py`.
      - Add an admin test: the start page shows the heading "Brand Spaces", and the add page says "Add Brand Space" and has the label "Type".
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
    - [x] 1.2 Change `apps/events/`. Owns that app.
      - Set the two messages from the contract in `services.py`.
      - On `Event.organization`, set `verbose_name="Brand Space"` and the new name in the help text.
      - In `admin.py`, replace `"organizer_type"` in `list_display` with a method that shows "Brand Space" or "Person". Use `@admin.display(description="Organizer type")`. Do not change `Event.organizer_type`: the API sends its value (FR-19).
      - Change the expected message in `tests/test_services.py` and `tests/test_api_create.py`.
      - Test that the admin list shows both words, and that the API still answers `"organizer_type": "organization"`.
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
    - [x] 1.3 Change `apps/images/kinds.py` and `apps/legal/seeds.py`. Owns those two files.
      - Labels: "Brand Space logo" and "Brand Space cover". The stored values stay (FR-20).
      - Sample text: "list a Brand Space", "the Brand Spaces and events you publish", "the Brand Spaces and events you create", "an event or a Brand Space", "your event or Brand Space" (FR-22).
      - No new test: both are plain text.
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - [x] 1.4 Make the migrations (after Parallel Group A completes).
    - Run `python manage.py makemigrations organizations events images`. Expect `organizations/0005`, `events/0008` and `images/0002`. Give them the name `brand_space_labels` with `--name`.
    - They may hold only `AlterModelOptions` and `AlterField`. Run `sqlmigrate` against PostgreSQL for each: it must show `(no-op)` and no `ALTER TABLE`. Stop if it shows more.
    - Check that `makemigrations --check --dry-run` finds nothing left to do.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - **Parallel Group B** (after 1.4 completes):
    - [x] 1.5 Generate `backend/docs/api/openapi-public.yaml` and `openapi-internal.yaml` as `backend/docs/api/README.md` describes.
      - Read the diff: only `description` text may differ. A changed path, field, name or value means something was renamed by mistake (FR-27).
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
    - [x] 1.6 Update the backend docs: `AGENTS.MD` in `apps/organizations/docs/` gets one line that says people see "Brand Space" and the code says "organization". Change "business" in the docs of `organizations`, `events` and `places` where it names the feature (FR-26).
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - [x] 1.7 Check the phase (after Parallel Group B completes): `task test:backend`, `task lint:backend`, `task typecheck:backend`.
    - Search `backend/apps` for `business` and `organi[sz]ation`, ignoring case. Every text that a person can see uses the new name, except the event category "Business & Networking".
    - Write `docs/tasks/TASK-1.0-BRAND-SPACE-RENAME-BACKEND-COMPLETION-SUMMARY.md` with what was changed, decisions, files and test results.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase

### Phase 2: Addresses and text in the frontend

**Status**: Completed
**Progress**: 8/8 tasks complete (100%)
**Phase Started**: 2026-12-28 23:02 UTC+1
**Phase Completed**: 2026-12-28 23:07 UTC+1

- [x] 2.0 Say "Brand Space" on every page and in every address
  - **Relevant Documentation:**
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - account pages, forms and the "Words" rule
    - `frontend/src/app/search/docs/AGENTS.MD`, `frontend/src/app/search/docs/implementation.md` - search types and titles
    - `frontend/src/app/settings/account/docs/AGENTS.MD`, `frontend/src/app/settings/account/docs/implementation.md` - deleting
    - `frontend/src/app/og/docs/implementation.md` - share images and their keys
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - routes
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/lib/docs/AGENTS.MD` - shared components and share text
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD` - conventions and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - required look and wording
    - `docs/features/brand-space-rename/design.md` - FR-1 to FR-14 and section 6
    - `AGENTS.md` - project-wide context
  - [x] 2.1 Move the addresses. Change no other text yet.
    - Use `git mv` for the three folders in FR-10. Keep the folder name `[businessId]` and all file names. The test folders and spec files keep their names too.
    - Correct every import, link, `redirect()`, `revalidatePath()`, `callbackUrl`, `path` and form `action`. `LIST_PATH` in `account/brand-spaces/actions.ts` feeds several of them. Links also stand in `app/page.tsx`, `app/events/`, `app/search/`, `lib/site-config.ts` and `account/_lib/sections.ts`.
    - Rename the keys in `lib/share/pages.ts` and in the `pageMetadata()` calls and `og/brand-spaces/[file]/route.ts` (FR-12).
    - Change the search type value to `brand-spaces` in `search/_lib/params.ts`, `results.ts`, `ResultSections.tsx`, `TypeFilter.tsx` and `page.tsx`. In `SearchResults`, the key becomes `'brand-spaces'`.
    - Change the ID prefix in `OrganizationForm.tsx` and the link in `TownPrompt.tsx` together (FR-14).
    - Change addresses, keys and type values in the tests. Add two tests: the link in `TownPrompt` ends in an ID that the edit form has, and `?type=businesses` gives all types.
    - Delete `frontend/.next` if the type check reports old routes. `npm run typecheck` and `npm test` must pass, and a search for `/businesses`, `app/businesses` and `account/organizations` in `frontend/src` must find nothing outside docs.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - **Parallel Group C** (after 2.1 completes):
    - [x] 2.2 Public pages. Owns `app/brand-spaces/`, `app/page.tsx`, `app/login/`, `app/registration/`, `app/events/`, and `tests/unit/lists/`, `tests/unit/details/`.
      - Set the texts from FR-6 and FR-7: list, empty list, no match, page of one, homepage hero, section and band, login and registration intro.
      - "Kind of business" becomes "Kind", in both the signed-in and the signed-out view.
      - The event category "Business and networking" stays.
      - Change the `aria-label` of the filter form (FR-8).
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
    - [x] 2.3 Account pages. Owns `app/account/`, `app/settings/account/`, and `tests/unit/account/`, `tests/unit/settings/`, `tests/unit/members/account-pages.test.tsx`, `tests/e2e/account-*.spec.ts`.
      - Set the texts from FR-7: account menu, list, forms, messages in `actions.ts` and `schemas.ts`, hosting, and the delete form with its `aria-label`.
      - In tests that repeat Django's messages, use the new ones from the contract.
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
    - [x] 2.4 Search. Owns `app/search/`, `tests/unit/search/`, `tests/e2e/search.spec.ts`.
      - Move `TYPE_NAMES` from `TypeFilter.tsx` to `_lib/params.ts` with the shape in the contract. Headings and the filter use `heading`.
      - `nothingFound()`, "See all …" and `describeSearch()` use `inSentence`, without `toLowerCase()`. `describeSearch()` still makes the first letter of a title a capital (FR-3 to FR-5).
      - Change the sentences in `searchableTypes()`, `search/page.tsx` and the `aria-label` in `SearchForm.tsx`.
      - Test: "No Brand Spaces found.", "No events found.", "See all 5 Brand Spaces", "Events and Brand Spaces in Ghana", "Brand Spaces in Ghana".
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
    - [x] 2.5 Menu and share text. Owns `lib/site-config.ts`, `lib/share/pages.ts`, `tests/unit/lib/site-config.test.ts`, `tests/unit/components/`, `tests/unit/share/`, `tests/e2e/homepage.spec.ts`, `tests/e2e/registration.spec.ts`.
      - Set the menu label, the site description and all share texts (FR-6, FR-7, FR-9). Check the `search`, `registration`, `hosting` and `account` entries as well: their descriptions name the feature too.
      - Add one test: no entry in `SHARE_PAGES` contains "organization", and "business" appears only in the entries that FR-6 lists.
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - [x] 2.6 Update the frontend docs (after Parallel Group C completes).
    - Addresses, folder names and texts in the route docs of `app/`, `account/`, `search/`, `settings/account/` and `og/`, in `src/components/docs/AGENTS.MD`, `src/lib/docs/AGENTS.MD`, `frontend/docs/` and `frontend/tests/docs/AGENTS.MD`.
    - Replace the "Words" rule in `account/docs/implementation.md` (FR-25). Check that relative links to the moved files still work.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - [x] 2.7 Run all checks (after 2.6 completes): `npm run lint`, `npm run typecheck`, `npm test`, the production build from `frontend/docs/testing.md`, and `npm run test:e2e` without Django, as CI does.
    - Search `frontend/src` and `frontend/tests` for `business` and `organi[sz]ation`, ignoring case. Every text that a person can see is in the FR-6 table.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - [x] 2.8 Write `docs/tasks/TASK-2.0-BRAND-SPACE-RENAME-FRONTEND-COMPLETION-SUMMARY.md` (after 2.7 completes) with what was changed, decisions, files and test results.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase

### Phase 3: Guides, check in the browser and closeout

**Status**: Completed
**Progress**: 6/6 tasks complete (100%)
**Phase Started**: 2026-12-28 23:05 UTC+1
**Phase Completed**: 2026-12-28 23:13:14 UTC+1

- [x] 3.0 Update the shared docs and see it work
  - **Relevant Documentation:**
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - the text rules to extend
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md` - project-wide docs
    - `frontend/docs/setup.md`, `frontend/docs/testing.md`, `backend/docs/setup.md` - running the stack and the browser tests
    - `infra/docs/setup.md`, `infra/docs/deployment.md` - local stack and release checklist
    - `docs/features/address-search/launch.md`, `docs/features/image-uploads/launch.md` - privacy texts to publish
    - `docs/tasks/TASK-1.0-BRAND-SPACE-RENAME-BACKEND-COMPLETION-SUMMARY.md`, `docs/tasks/TASK-2.0-BRAND-SPACE-RENAME-FRONTEND-COMPLETION-SUMMARY.md` - what was built
    - `docs/features/brand-space-rename/design.md`, `AGENTS.md` - requirements and project-wide context
  - **Parallel Group D** (after Phases 1 and 2 complete):
    - [x] 3.1 Update the shared docs. Owns `guide/`, root `AGENTS.md`, `docs/architecture.md`, `docs/features.md`, `infra/docs/`, `backend/docs/`.
      - Add the exception to "Sentence case everywhere": "Brand Space" is a name and always has capitals (FR-24).
      - In root `AGENTS.md`: the naming rule under "Key concepts", the new addresses, a line under "Recent Changes" and a link to the design.
      - Leave old designs, task lists, completion summaries and `organization-profiles-spec.md` as they are.
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
    - [x] 3.2 Change the privacy texts in `docs/features/address-search/launch.md` (section 4) and `docs/features/image-uploads/launch.md` (section 1, and the check in the steps that names a "business logo"). Leave the message to Geoapify (FR-23).
      - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - [x] 3.3 Run the browser tests that need Django (after Parallel Group D completes).
    - Build the local stack again and migrate. The backend must have **no** `GEOAPIFY_API_KEY`, or tests ask Geoapify for real. Ask the maintainer before changing their `infra/env/.env.local`, and put it back afterwards.
    - Set `E2E_DJANGO_MANAGE` as in `frontend/docs/testing.md` and run the whole suite.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - [x] 3.4 Look at it in the browser (after 3.3 completes).
    - Add a Brand Space, add a logo, find it in search, open it signed out, host an event for it, then delete it. Read every page and message on the way.
    - Look at both themes, and at 375px, 900px and 1000px while signed in. Header links may not overlap or leave the page. If they do not fit, raise the breakpoint in `shell.css`; do not shorten the name.
    - Open `/og/brand-spaces.png`, `/og/your-brand-spaces.png`, `/og/new-brand-space.png` and one `/og/brand-spaces/<id>.png`: the words fit.
    - `/businesses` and `/account/organizations` show "not found".
    - In Django admin, look at the start page, a Brand Space, the event list and the delete page.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - [x] 3.5 Update design.md (after 3.4 completes): the status, "Last Updated", the points under "Found while planning", and anything that was built differently.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase
  - [x] 3.6 Close out (after 3.5 completes). Run every backend and frontend check once more, compare the result with the goals in design section 2, and write `docs/tasks/TASK-3.0-BRAND-SPACE-RENAME-CLOSEOUT-COMPLETION-SUMMARY.md` with the results and what is left for the maintainer: the legal review and the check that the name is free to use.
    - **Completed**: 2026-12-28, in one pass with the rest of the phase

## Which task covers which requirement

| Requirements | Tasks |
|---|---|
| FR-1, FR-2 | All tasks that change text; checked in 1.7, 2.7 and 3.4 |
| FR-3 to FR-5 | 2.4 |
| FR-6 to FR-9 | 2.2 to 2.5 |
| FR-10 to FR-14 | 2.1 |
| FR-15, FR-16 | 1.1, 1.2 |
| FR-17 to FR-21 | 1.1 to 1.4 |
| FR-22, FR-23 | 1.3, 3.2 |
| FR-24 to FR-27 | 1.5, 1.6, 2.6, 3.1 |

## Verification

The work is checked in 1.7 and 2.7 (all automatic checks and a search for old words), 3.3 (browser tests with Django) and 3.4 (by eye, with both themes and three widths).
