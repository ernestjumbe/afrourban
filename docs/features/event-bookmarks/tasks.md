# Event bookmarks: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

Members can find events but cannot keep the ones that interest them. This list builds the approved design: a private bookmark on any event, a section on one's own profile page, and full lists of upcoming and past bookmarks at `/account/events`. Nobody else can see them.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means requirement n in design.md section 4. "Design 7.2" means section 7.2 there.
- Every task includes its own tests. A task is done when its tests pass.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** Phase 1 and Phase 2 can run at the same time, because Phase 2 works against the contracts below with mocked responses. Phase 3 needs both.
- **Branch:** `feat/event-bookmarks`, from `main`, with design.md and this file as the first commit. Release all phases together. Commit and push only when the maintainer asks.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task after the group.
3. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 3.

## Found while planning

Checked against the code on 2026-12-27. Task 3.6 adds them to design.md.

1. **`false` can hide a mistake.** `is_bookmarked` has the default `false`, so a view that forgets to pass the viewer gives a wrong answer without an error. Test list, detail and PATCH with a **bookmarked** event.
2. **The committed API schema files do not update themselves.** `backend/docs/api/openapi-internal.yaml` has to be generated again, as `backend/docs/api/README.md` describes. The public file must not change.
3. **Six frontend test files contain event data** (four, as it turned out). With the new required field, the schema refuses their old data. All are updated in 2.1.
4. **Every entry in `lib/share/pages.ts` also gets a share image** at `/og/<key>.png`. The text for `account-events` must not say anything about a person.
5. **A login refresh can remove a row early.** When an action also renews the session cookie, Next.js may load the page again, and a removed bookmark then leaves `/account/events` at once. It is rare and nothing is lost, so accept it.
6. **Browser tests in CI have no Django.** Specs with signed-in users must skip there, like the existing ones.

## Shared contracts (fixed; parallel work relies on them)

**Backend**, all in `apps/events`, keyword arguments only:

- `models.py`: `EventBookmark(user, event, created_at)`, unique constraint `events_bookmark_unique`.
- `bookmark_services.py`: `event_bookmark_add(*, user, event) -> None`, `event_bookmark_remove(*, user, event_id) -> None`.
- `selectors.py`: `with_bookmarked(queryset, *, viewer)`, `event_get_by_id(*, event_id, viewer=None)`, `bookmarked_event_list(*, user, past=False)`.

**API**, login required:

| Request | Answer |
|---|---|
| `GET /api/v1/events/bookmarks/?when=upcoming&page=1&page_size=20` | `200` with `count`, `next`, `previous`, `results`; `400` for an unknown `when` |
| `POST /api/v1/events/{event_id}/bookmark/` | `200 {"is_bookmarked": true}`; `404` for an unknown event |
| `DELETE /api/v1/events/{event_id}/bookmark/` | `200 {"is_bookmarked": false}`, always |

Every full event (list, detail, create, update, bookmark list) has `"is_bookmarked": true` or `false`. The public summary does not.

**Frontend**:

- `app/events/_lib/schemas.ts`: `is_bookmarked: z.boolean()` in `EventSchema`, and `BookmarkResultSchema`.
- `app/events/actions.ts`: `bookmarkAction(eventId)` and `removeBookmarkAction(eventId)`. Both answer `{ ok: true; isBookmarked: boolean } | { ok: false; message: string }`.
- `app/events/_components/BookmarkButton.tsx`: props `event: { id, title, isBookmarked }`, `refreshes?: boolean`, `className?: string` (default `btn btn-line`).
- `EventRows`: new optional prop `renderAction?: (event: EventItem) => ReactNode`.

## Tasks

### Phase 1: Bookmarks in Django

**Status**: Completed
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-27 23:00:30 UTC+1
**Phase Completed**: 2026-12-27 23:06:20 UTC+1

- [x] 1.0 Store bookmarks and serve them to their owner only
  - **Relevant Documentation:**
    - `backend/apps/events/docs/AGENTS.MD`, `backend/apps/events/docs/architecture.md` - event rules, layout and lists
    - `backend/apps/members/docs/architecture.md` - the `Follow` model to copy, and what profiles may show
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md` - backend layout, errors and settings
    - `backend/docs/testing.md` - how to run the tests
    - `backend/docs/api/README.md`, `backend/docs/api/endpoints.md` - endpoint list and how to generate the schema files
    - `docs/features/event-bookmarks/design.md` - sections 4 and 7.1 to 7.3
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - [x] 1.1 Add the `EventBookmark` model to `apps/events/models.py` and generate migration `0005` (design 7.1).
    - `__str__` returns only the bookmark's own ID. Do not register the model in the admin (FR-25).
    - Add `EventBookmarkFactory` to `tests/factories.py`.
    - Test in `tests/test_bookmark_models.py`: a second bookmark by the same user for the same event is refused, deleting the event or the user deletes the bookmark, the text of a bookmark names nobody, and the model is not in the admin.
    - Check that `makemigrations --check --dry-run` finds nothing left to do.
    - **Started**: 2026-12-27 23:00:30 UTC+1 · **Completed**: 2026-12-27 23:01:05 UTC+1 · **Duration**: 1 min
  - **Parallel Group A** (after 1.1 completes):
    - [x] 1.2 Write `apps/events/bookmark_services.py`.
      - Add with `get_or_create`, remove with a filter and `.delete()`. Do not log who bookmarked what.
      - Test in `tests/test_bookmark_services.py`: adding twice leaves one row, removing twice succeeds, removing leaves other people's bookmarks alone, and a past event can be bookmarked (FR-1 to FR-3).
      - **Started**: 2026-12-27 23:01:05 UTC+1 · **Completed**: 2026-12-27 23:01:25 UTC+1 · **Duration**: 1 min
    - [x] 1.3 Extend `apps/events/selectors.py`.
      - `with_bookmarked` uses one `Exists` subquery. `bookmarked_event_list` filters `event_list(past=past)`; do not write the time rule or the sorting a second time.
      - Test in `tests/test_bookmark_selectors.py`: an event that is on now is upcoming, one that has ended is past, upcoming is soonest first and past is latest first, and user B's bookmarks never change user A's results.
      - **Started**: 2026-12-27 23:01:05 UTC+1 · **Completed**: 2026-12-27 23:01:57 UTC+1 · **Duration**: 1 min
  - [x] 1.4 Add the endpoints in `serializers.py`, `apis.py` and `urls.py` (after Parallel Group A completes).
    - Add `is_bookmarked` to `EventDetailSerializer`, with the default `False`. Leave `EventSummarySerializer` alone (FR-24).
    - Add one view for the bookmark list and one with POST and DELETE. Use `PageQuerySerializer` and `page_payload` from `apps/common/pagination.py`.
    - Pass the viewer in the event list, detail GET and PATCH.
    - Test in `tests/test_api_bookmarks.py`:
      - every method gives `401` when signed out; POST for an unknown event gives `404`, DELETE gives `200`; an unknown `when` gives `400`
      - list, detail and PATCH say `true` for a bookmarked event, and a new event says `false`
      - user B, and the organizer of the event, see nothing of user A's bookmark in the list, in the detail or in a count
      - the summary and `GET /api/v1/members/{username}/` contain no bookmark field (FR-22)
      - the bookmark list makes the same number of queries for 1 and 20 events
    - The existing query count test in `tests/test_api_list.py` must still pass with 2 queries. Do not raise the number.
    - Add the new paths to `tests/test_api_docs.py`.
    - **Started**: 2026-12-27 23:02:15 UTC+1 · **Completed**: 2026-12-27 23:03:20 UTC+1 · **Duration**: 1 min
  - **Parallel Group B** (after 1.4 completes):
    - [x] 1.5 Add seed bookmarks: `seed_event_bookmarks` in `apps/events/seeds.py`, called in `seed_dev` after the events exist.
      - Amara gets one upcoming and one past event. Do nothing when Amara already has a bookmark, so that manual changes stay.
      - Test that running it twice gives the same result.
      - **Started**: 2026-12-27 23:03:44 UTC+1 · **Completed**: 2026-12-27 23:04:14 UTC+1 · **Duration**: 1 min
    - [x] 1.6 Update the backend docs: `backend/apps/events/docs/AGENTS.MD` and `architecture.md` (model, endpoints, why bookmarks are not in the members API), `backend/docs/api/endpoints.md`, and the generated `openapi-internal.yaml`. Check that `openapi-public.yaml` did not change.
      - **Started**: 2026-12-27 23:03:44 UTC+1 · **Completed**: 2026-12-27 23:04:09 UTC+1 · **Duration**: 1 min
  - [x] 1.7 Check the phase (after Parallel Group B completes): `task test:backend`, `task lint:backend`, `task typecheck:backend`. Fix what fails, then write `docs/tasks/TASK-1.0-EVENT-BOOKMARKS-BACKEND-COMPLETION-SUMMARY.md` with what was built, decisions, files and test results.
    - **Started**: 2026-12-27 23:04:23 UTC+1 · **Completed**: 2026-12-27 23:06:20 UTC+1 · **Duration**: 2 min

### Phase 2: Button, profile section and full list

**Status**: Completed
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-27 23:01:40 UTC+1
**Phase Completed**: 2026-12-27 23:06:20 UTC+1

- [x] 2.0 Let people bookmark events and see their own lists
  - **Relevant Documentation:**
    - `frontend/src/app/members/docs/AGENTS.MD`, `frontend/src/app/members/docs/implementation.md` - profile page and follow button
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - account area and its menu
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - routes
    - `frontend/src/app/og/docs/implementation.md` - share images
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - shared components and the Django client
    - `frontend/docs/architecture.md`, `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD` - conventions and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - required look and wording
    - `docs/features/event-bookmarks/design.md` - sections 4.2 to 4.4, 6 and 7.4
    - `AGENTS.md` - project-wide context
  - [x] 2.1 Add the field and the actions.
    - Add `is_bookmarked` and `BookmarkResultSchema` to `app/events/_lib/schemas.ts`, and `isBookmarked` to `LoomEvent` in `_lib/weeks.ts`.
    - Write `app/events/actions.ts` on top of `djangoSend`. Refuse anything but a positive whole number as ID. For a `404`, say "This event is not here any more." Do not call `revalidatePath`.
    - Add the field to event data in the existing tests: home page, list pages, detail pages, search page, and wherever else the type check or tests fail.
    - Test in `tests/unit/events/actions.test.ts`: the right path and method, refused IDs send nothing, and the messages for `404` and other failures.
    - **Started**: 2026-12-27 23:01:40 UTC+1 · **Completed**: 2026-12-27 23:02:12 UTC+1 · **Duration**: 1 min
  - [x] 2.2 Write `BookmarkButton.tsx` and extend `EventRows` (after 2.1 completes).
    - Start from `components/members/FollowButton.tsx`, without its question. Keep the focus, the `role="status"` text and the error message. Use the words in FR-7.
    - When the page loads again with a new value, the button takes that value over.
    - Give `EventRows` the `renderAction` prop. The row's link covers the whole row, so put the action above it with a class in `app/styles/detail.css`. Without the prop, rows look exactly as today.
    - Test in `tests/unit/events/bookmark-button.test.tsx`: both labels, adding and removing, a double press sends one request, a failure keeps the old state and shows the message, and `refreshes` loads the page again only after success.
    - **Started**: 2026-12-27 23:01:40 UTC+1 · **Completed**: 2026-12-27 23:02:12 UTC+1 · **Duration**: 1 min
  - **Parallel Group C** (after 2.2 completes):
    - [x] 2.3 Put the button on the event page and in the weekly list. Owns `app/events/[eventId]/page.tsx`, `_components/WeekLoom.tsx`, and the detail and list page tests.
      - Event page: `btn btn-on-topic-line`, `refreshes`, next to the ticket and join buttons. Show it also when there are none, and when the event has ended (FR-6).
      - Weekly list: `btn btn-line`, `refreshes`, next to "See full details".
      - Error text must be readable on every topic colour, in both themes.
      - Test: signed in, ended, and signed out without a button (FR-9).
      - **Started**: 2026-12-27 23:03:44 UTC+1 · **Completed**: 2026-12-27 23:04:22 UTC+1 · **Duration**: 1 min
    - [x] 2.4 Add the section to one's own profile page. Owns `app/members/[username]/page.tsx`, the new `_components/BookmarkedEvents.tsx`, `app/styles/members.css`, and the profile page test.
      - Load both lists at the same time with `page_size=5`. Follow FR-10 to FR-15 and the sketch in design 6.
      - "See all" goes to `/account/events#upcoming` or `/account/events#past`, and names its list for screen readers.
      - Render the section only when `follow_state` is `self`.
      - Test: both lists, one list, none, a failed request, and that on someone else's profile **no bookmark request is made**.
      - **Started**: 2026-12-27 23:03:44 UTC+1 · **Completed**: 2026-12-27 23:04:23 UTC+1 · **Duration**: 1 min
    - [x] 2.5 Build `/account/events`. Owns `app/account/events/page.tsx`, `account/_lib/sections.ts`, `lib/share/pages.ts`, and their tests.
      - Follow `app/account/followers/page.tsx`: two sections with the IDs `upcoming` and `past`, and a page number each. Use `EventRows` with `renderAction`, `PageLinks` and the texts in FR-20.
      - Leave `refreshes` off, so that a removed row stays (FR-18).
      - Put "Bookmarked events" in the account menu after "Privacy", without `isForMembers` (FR-17). Check that six entries fit on a phone.
      - Test: both lists, empty lists, separate page links, one failed list beside a working one, and the menu for staff.
      - **Started**: 2026-12-27 23:03:44 UTC+1 · **Completed**: 2026-12-27 23:04:26 UTC+1 · **Duration**: 1 min
  - [x] 2.6 Update the frontend docs (after Parallel Group C completes): `AGENTS.MD` and `implementation.md` in `app/account/docs/` and `app/members/docs/`, and `app/docs/architecture.md` for the new route. Say why the actions do not revalidate.
    - **Started**: 2026-12-27 23:05:30 UTC+1 · **Completed**: 2026-12-27 23:05:42 UTC+1 · **Duration**: 1 min
  - [x] 2.7 Check the phase: `task lint:frontend`, `task typecheck:frontend`, `task test:frontend`, `task build:frontend`. Fix what fails, then write `docs/tasks/TASK-2.0-EVENT-BOOKMARKS-FRONTEND-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-27 23:05:42 UTC+1 · **Completed**: 2026-12-27 23:06:20 UTC+1 · **Duration**: 1 min

### Phase 3: Proof, shared docs and release notes

**Status**: Completed
**Progress**: 6/6 tasks complete (100%)
**Phase Started**: 2026-12-27 23:06:20 UTC+1
**Phase Completed**: 2026-12-27 23:17:00 UTC+1

- [x] 3.0 Prove that it works and get it ready for release
  - **Relevant Documentation:**
    - `frontend/tests/docs/AGENTS.MD`, `frontend/docs/testing.md` - browser tests with and without Django
    - `backend/docs/testing.md` - backend tests
    - `infra/docs/AGENTS.MD`, `infra/docs/setup.md` - local stack
    - `backend/apps/legal/docs/AGENTS.MD`, `backend/apps/legal/docs/architecture.md` - how staff change legal pages
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - guides to update
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md` - project docs to update
    - `docs/features/event-bookmarks/design.md` - sections 4.7, 7.5 to 7.7 and 9
    - `AGENTS.md` - project-wide context
  - **Parallel Group D** (after Phases 1 and 2 complete):
    - [x] 3.1 Write `tests/e2e/event-bookmarks.spec.ts`.
      - Without Django (runs in CI): `/account/events` leads to the login and keeps the address.
      - With `E2E_DJANGO_MANAGE`: a member bookmarks an event from the weekly list, sees "Bookmarked" on its own page, finds it on their profile and on `/account/events`, removes it there while the row stays, and after a reload it is gone. A second member opens the first one's profile and sees no bookmark section.
      - **Started**: 2026-12-27 23:06:20 UTC+1 · **Completed**: 2026-12-27 23:06:55 UTC+1 · **Duration**: 1 min
    - [x] 3.2 Update the shared docs: `docs/features.md`, `AGENTS.md` (recent changes, and a key concept that bookmarks are private and never in the members API), "Bookmark button" and "Event blocks and rows" in `guide/COMPONENT_GUIDE.md`, and the "Member page" and "Detail page" recipes in `guide/RECIPES.md`.
      - **Started**: 2026-12-27 23:06:20 UTC+1 · **Completed**: 2026-12-27 23:06:52 UTC+1 · **Duration**: 1 min
    - [x] 3.3 Prepare the Privacy Policy text (FR-28). Check the draft in design 4.7 against what was built, and put the final wording in the summary of 3.5. The product owner approves it and staff publish it in `/cms/`. **Do not publish it.**
      - **Started**: 2026-12-27 23:06:20 UTC+1 · **Completed**: 2026-12-27 23:06:40 UTC+1 · **Duration**: 1 min
  - [x] 3.4 Go through design 7.7 on a local stack (after Parallel Group D completes). If the maintainer's stack is running, use separate ports and a separate database.
    - As Amara, bookmark and remove from both places, and check the profile and `/account/events`. As Kwame, open Amara's profile. As staff, use `/account/events`.
    - Check both themes, phone width, keyboard only, a long event title, and an error with the backend stopped.
    - Delete a test organization with a bookmarked event, and check that the event leaves the list without an error (FR-26).
    - Fix defects, then run every check of 1.7 and 2.7 and the browser tests again.
    - **Started**: 2026-12-27 23:06:55 UTC+1 · **Completed**: 2026-12-27 23:16:19 UTC+1 · **Duration**: 9 min
  - [x] 3.5 Write `docs/tasks/TASK-3.0-EVENT-BOOKMARKS-CLOSEOUT-COMPLETION-SUMMARY.md`: results of all checks, defects found, and what must happen before release (the approved Privacy Policy text is published).
    - **Started**: 2026-12-27 23:16:19 UTC+1 · **Completed**: 2026-12-27 23:17:00 UTC+1 · **Duration**: 1 min
  - [x] 3.6 Update design.md with "Found while planning", decisions made while building, and the status "Built, not released". Mark this list complete.
    - **Started**: 2026-12-27 23:16:19 UTC+1 · **Completed**: 2026-12-27 23:17:00 UTC+1 · **Duration**: 1 min

## Requirement coverage

| Requirements | Tasks |
|---|---|
| FR-1 to FR-5 (bookmarking) | 1.1, 1.2, 1.4 |
| FR-6 to FR-9 (button) | 2.1, 2.2, 2.3 |
| FR-10 to FR-15 (own profile) | 1.3, 2.4 |
| FR-16 to FR-20 (full list) | 1.3, 1.4, 2.2, 2.5 |
| FR-21 to FR-25 (privacy) | 1.1, 1.2, 1.4, 2.4, 3.1 |
| FR-26, FR-27 (deletion) | 1.1, 3.4 |
| FR-28 (privacy policy) | 3.3, 3.5 |

## Verification

The work is done when all checks pass (`task test`, `task lint`, `task typecheck`, `task build:frontend`, `task test:e2e` with `E2E_DJANGO_MANAGE` set) and 3.4 has gone through design 7.7 without open defects. Release also needs the approved Privacy Policy text to be published.
