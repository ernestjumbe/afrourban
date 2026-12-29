# Quiz bookmarks: tasks

**Status**: Completed 2026-12-29. Built, not released.
**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

Members can find quizzes but cannot keep one for later. This list builds the approved design: a private bookmark on any published quiz, a section "Saved quizzes" on one's own profile page, and the full list at `/account/quizzes`. Nobody else can see them. It works like event bookmarks, but must also work while events are switched off.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`. The work was done in batches, so the times of single tasks come from when their files last changed and are approximate.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means requirement n in design.md section 4. "Design 7.2" means section 7.2 there.
- Every task includes its own tests. A task is done when its tests pass.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Phase order:** Phases 1 and 2 can run at the same time, because Phase 2 works against the contracts below with mocked answers. Phase 3 needs both.
- **Branch:** `feat/quiz-bookmarks`, from `main`, with design.md and this file as the first commit. Release all phases together. Commit and push only when the maintainer asks.

### Rules for parallel groups

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task at the end of the phase.
3. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 3.

## Found while planning

Checked against the code on 2026-12-29. Task 3.6 adds them to design.md.

1. **The sample legal pages share one version and one summary.** `OTHER_PAGES_VERSION` in `apps/legal/seeds.py` covers the Privacy Policy and the Cookie Policy, and older samples get `QUIZZES_ONLY_SUMMARY`. Raising the version also publishes the Cookie Policy again, so the summary must be true for both pages. The Terms use the same summary but keep version 1.1.
2. **Sample legal text may not contain the word "event"** (`test_sample_legal_pages_do_not_name_them`).
3. **Two test files know the exact account menu.** `account-nav.test.tsx` has the labels and also scroll positions, which move by one link. `quizzes-only.test.tsx` has the labels with events off.
4. **One's own profile makes one more request.** Existing tests in `profile-page.test.tsx` that answer requests by path need an answer for `/quizzes/bookmarks/`.
5. **The browser test must not skip when events are off.** `event-bookmarks.spec.ts` uses `listingsSkipReason`. Do not copy that line.
6. **`openapi-internal.yaml` has to be generated again**, as `backend/docs/api/README.md` describes. `openapi-public.yaml` must not get a bookmark path.

## Shared contracts (fixed; parallel work relies on them)

**Backend**, all in `apps/quizzes`, keyword arguments only:

- `models.py`: `QuizBookmark(user, quiz, created_at)`, unique constraint `quizzes_bookmark_unique`.
- `bookmark_services.py`: `quiz_bookmark_add(*, user, quiz) -> None`, `quiz_bookmark_remove(*, user, quiz_id) -> None`.
- `selectors.py`: `quiz_is_bookmarked(*, user, quiz_id) -> bool`, `bookmarked_quiz_list(*, user) -> QuerySet[Quiz]`.
- `bookmark_apis.py`: `QuizBookmarkCollectionApi`, `QuizBookmarkApi`.

**API**, login required (`401` without):

| Request | Answer |
| --- | --- |
| `GET /api/v1/quizzes/bookmarks/?page=1&page_size=20` | `200` with `count`, `next`, `previous`, `results`. Each result is the same as in `GET /api/v1/quizzes/`. |
| `GET /api/v1/quizzes/{quiz_id}/bookmark/` | `200 {"is_bookmarked": true}` or `false`, also `false` for an unknown quiz |
| `POST /api/v1/quizzes/{quiz_id}/bookmark/` | `200 {"is_bookmarked": true}`; `404` for an unknown or unpublished quiz |
| `DELETE /api/v1/quizzes/{quiz_id}/bookmark/` | `200 {"is_bookmarked": false}`, always |

`GET /api/v1/quizzes/`, `GET /api/v1/quizzes/{quiz_id}/` and the members API do not change.

**Frontend**:

- `lib/bookmarks.ts`: `BookmarkResultSchema`, and `BookmarkActionResult` = `{ ok: true; isBookmarked: boolean } | { ok: false; message: string }`.
- `app/quizzes/actions.ts`: `bookmarkQuizAction(quizId)`, `removeQuizBookmarkAction(quizId)`, both answering `BookmarkActionResult`.
- `components/bookmark-button.tsx`: `BookmarkToggle`, with `title`, `isBookmarked`, `listName` (such as `saved quizzes`), `onAdd`, `onRemove`, `refreshes?`, `inList?`, `className?`.
- `app/quizzes/_components/QuizBookmarkButton.tsx`: `quiz: { id, title, isBookmarked }`, `refreshes?`, `inList?`, `className?`.
- `app/quizzes/_components/SavedQuizRows.tsx`: `quizzes: Quiz[]`, `renderAction?: (quiz: Quiz) => ReactNode`.

## Tasks

### Phase 1: Bookmarks in Django

**Status**: Completed
**Progress**: 9/9 tasks complete (100%)
**Phase Started**: 2026-12-29 18:25:55 UTC+1
**Phase Completed**: 2026-12-29 18:35:40 UTC+1

- [x] 1.0 Store quiz bookmarks and serve them to their owner only
  - **Relevant Documentation:**
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - quiz rules, publishing, attempts and layout
    - `backend/apps/events/docs/architecture.md` - the event bookmarks to follow
    - `backend/config/docs/AGENTS.MD` - settings and Sentry
    - `backend/apps/legal/docs/architecture.md` - legal pages and their versions
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - backend layout, errors and tests
    - `backend/docs/api/README.md`, `backend/docs/api/endpoints.md` - endpoint list and how to generate the schema files
    - `docs/features/quiz-bookmarks/design.md` - sections 4 and 7.1 to 7.3
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - [x] 1.1 Add the `QuizBookmark` model to `apps/quizzes/models.py` and generate migration `0006` (design 7.1).
    - Follow `EventBookmark` in `apps/events/models.py`. `__str__` returns only the bookmark's own ID. Do not register the model in the admin (FR-24).
    - Add `QuizBookmarkFactory` to `tests/factories.py`.
    - Test in `tests/test_bookmark_models.py`: a second bookmark by the same user for the same quiz is refused, deleting the quiz or the user deletes the bookmark, `quiz_delete` works on a bookmarked quiz (FR-26), the text of a bookmark names nobody, and the model is not in the admin.
    - Check that `makemigrations --check --dry-run` finds nothing left to do.
    - **Started**: 2026-12-29 18:27:59 UTC+1 · **Completed**: 2026-12-29 18:28:01 UTC+1 · **Duration**: 0 min 2 s
    - **Note**: Migration 0006 only adds a table, so the previous release works with it.
  - **Parallel Group A** (after 1.1 completes):
    - [x] 1.2 Write `apps/quizzes/bookmark_services.py`.
      - Follow `apps/events/bookmark_services.py`: `get_or_create` to add, and a filter with a subquery on the quiz to remove. Log nothing.
      - Test in `tests/test_bookmark_services.py`: adding twice leaves one row, removing twice succeeds, removing leaves other people's bookmarks alone, an unpublished quiz can be removed, and a number too large to store gives no error (FR-1 to FR-3).
      - **Started**: 2026-12-29 18:25:55 UTC+1 · **Completed**: 2026-12-29 18:27:59 UTC+1 · **Duration**: 2 min 4 s
    - [x] 1.3 Add `quiz_is_bookmarked` and `bookmarked_quiz_list` to `apps/quizzes/selectors.py` (design 7.3).
      - Start from `quiz_list(published_only=True)`. Annotate `bookmarked_at` with a `Subquery`, keep rows where it is not null, and order by `-bookmarked_at`, `-pk`. Do not use a join.
      - Test in `tests/test_bookmark_selectors.py`: newest bookmark first, an unpublished quiz leaves the list and its count and returns after publishing (FR-21), `active_question_count` stays right with several bookmarks and tags, it works together with `quiz_list_with_progress`, and user B's bookmarks never change user A's results.
      - **Started**: 2026-12-29 18:25:55 UTC+1 · **Completed**: 2026-12-29 18:27:59 UTC+1 · **Duration**: 2 min 4 s
    - [x] 1.4 Keep bookmarks off the admin's delete pages (FR-24). Owns `apps/common/admin.py`, `apps/quizzes/admin.py` and `apps/common/tests/test_admin.py`.
      - Add `"quizzes.QuizBookmark"` to `PRIVATE_MODELS`, and correct the docstring. Add `HidePrivateRelationsMixin` to `QuizAdmin`, before `admin.ModelAdmin`.
      - Test the delete page and the "delete selected" page, for a bookmarked quiz and for a user with a quiz bookmark: neither says "bookmark". Deleting still removes the bookmark.
      - **Started**: 2026-12-29 18:25:55 UTC+1 · **Completed**: 2026-12-29 18:27:59 UTC+1 · **Duration**: 2 min 4 s
  - [x] 1.5 Add the endpoints in a new `bookmark_apis.py`, `serializers.py` and `urls.py` (after Parallel Group A completes).
    - Follow the two bookmark views in `apps/events/apis.py`. For the list use `PageQuerySerializer`, `PageSerializer` and `page_payload` from `apps/common/pagination.py`, `quiz_list_with_progress`, and `QuizWithProgressSerializer`.
    - For POST, load the quiz with `quiz_get_by_id(published_only=True)` and answer `404 "Quiz not found."` in both cases (FR-4).
    - Keep `QuizDetailApi` as it is. It is public and does not know who asks.
    - Test in `tests/test_api_bookmarks.py`:
      - all four requests give `401` when signed out
      - POST gives `404` for an unknown and for an unpublished quiz; GET and DELETE give `200` for unknown, unpublished and very large IDs
      - the list has progress: best score, not finished, and nothing for a quiz not played
      - user B sees nothing of user A's bookmarks, in the list, the count or the status
      - the public quiz, `GET /api/v1/quizzes/` and `GET /api/v1/members/{username}/` contain no bookmark field (FR-23)
      - the list makes the same number of queries for 1 and 20 quizzes
    - Add the paths to `tests/test_api_docs.py`, as paths that need a login.
    - **Started**: 2026-12-29 18:28:01 UTC+1 · **Completed**: 2026-12-29 18:29:07 UTC+1 · **Duration**: 1 min 6 s
    - **Note**: The body of a 404 names the address asked for, so the test compares title, detail and code.
  - **Parallel Group B** (after 1.5 completes):
    - [x] 1.6 Prove the privacy of errors, and that the events switch does not matter. Owns `config/sentry.py`, `backend/tests/test_sentry.py` and `backend/tests/test_quizzes_only.py`.
      - Add `apps.quizzes.bookmark_apis` and `apps.quizzes.bookmark_services` to `_PRIVATE_MODULES`, and correct the comments, which speak of events only.
      - Extend the test of failed requests in `test_sentry.py` to all four quiz bookmark requests: the report has neither the caller's ID nor email address (FR-25). `test_other_reports_keep_their_variables` must still pass.
      - In `test_quizzes_only.py`, add, list and remove a quiz bookmark with events switched off.
      - **Started**: 2026-12-29 18:25:55 UTC+1 · **Completed**: 2026-12-29 18:27:59 UTC+1 · **Duration**: 2 min 4 s
    - [x] 1.7 Extend the sample data. Owns `apps/quizzes/seeds.py`, `apps/users/management/commands/seed_dev.py`, `apps/legal/seeds.py` and their tests.
      - `seed_quiz_bookmarks(*, users)` saves "African Music Legends" and "Empires and Independence" for Amara. It does nothing once Amara has any, so that manual changes stay. Call it after `seed_quizzes`, and report it like the event bookmarks. Test that running it twice gives the same result.
      - Add "the quizzes you bookmark, which only you can see" to the sample Privacy Policy. Set `OTHER_PAGES_VERSION` to `1.2`. Give the Privacy and Cookie pages a summary that is true for both (found while planning, 1). Leave the Terms and `CURRENT_TERMS_VERSION` alone, so that nobody has to accept again.
      - **Started**: 2026-12-29 18:25:55 UTC+1 · **Completed**: 2026-12-29 18:27:59 UTC+1 · **Duration**: 2 min 4 s
    - [x] 1.8 Update the backend docs: `backend/apps/quizzes/docs/AGENTS.MD` and `architecture.md` (model, endpoints, why the status has its own endpoint, unpublished quizzes, why the views have their own file), `backend/config/docs/AGENTS.MD`, `backend/docs/api/endpoints.md`, and the generated `openapi-internal.yaml`. Check that `openapi-public.yaml` has no bookmark path.
      - **Started**: 2026-12-29 18:29:07 UTC+1 · **Completed**: 2026-12-29 18:30:01 UTC+1 · **Duration**: 0 min 54 s
      - **Note**: `openapi-public.yaml` has no bookmark path. Its shared list of schemas does name `QuizBookmark`, as it already does for events.
  - [x] 1.9 Check the phase (after Parallel Group B completes): `task test:backend`, `task lint:backend`, `task typecheck:backend`. Fix what fails, then write `docs/tasks/TASK-1.0-QUIZ-BOOKMARKS-BACKEND-COMPLETION-SUMMARY.md` with what was built, decisions, files and test results.
    - **Started**: 2026-12-29 18:30:01 UTC+1 · **Completed**: 2026-12-29 18:35:40 UTC+1 · **Duration**: 5 min 39 s

### Phase 2: Button, profile section and full list

**Status**: Completed
**Progress**: 8/8 tasks complete (100%)
**Phase Started**: 2026-12-29 18:30:01 UTC+1
**Phase Completed**: 2026-12-29 18:35:40 UTC+1

- [x] 2.0 Let people bookmark quizzes and see their own list
  - **Relevant Documentation:**
    - `frontend/src/app/members/docs/AGENTS.MD`, `frontend/src/app/members/docs/implementation.md` - profile page
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - account area and its menu
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - routes, quiz pages and the event bookmark actions
    - `frontend/src/app/og/docs/implementation.md` - share images
    - `frontend/src/components/docs/AGENTS.MD`, `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - shared components and the Django client
    - `frontend/docs/architecture.md`, `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD` - conventions and tests
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - required look and wording
    - `docs/features/quiz-bookmarks/design.md` - sections 4.2 to 4.4, 6 and 7.4
    - `AGENTS.md` - project-wide context
  - [x] 2.1 Share the types and add the actions.
    - Create `lib/bookmarks.ts` and move `BookmarkResultSchema` and `BookmarkActionResult` there. `app/events/actions.ts` exports the type again, so that existing imports keep working.
    - Add the two actions to `app/quizzes/actions.ts`, following `app/events/actions.ts`. Refuse anything `parseId` refuses. For a `404` say "This quiz is not here any more." Do not call `revalidatePath`.
    - Test in `tests/unit/quizzes/actions.test.ts`: the right path and method, refused IDs send nothing, and the messages for `404` and other failures.
    - **Started**: 2026-12-29 18:31:47 UTC+1 · **Completed**: 2026-12-29 18:32:09 UTC+1 · **Duration**: 0 min 22 s
  - **Parallel Group C** (after 2.1 completes):
    - [x] 2.2 Share the button. Owns `components/bookmark-button.tsx`, `app/events/_components/BookmarkButton.tsx`, `app/quizzes/_components/QuizBookmarkButton.tsx` and `tests/unit/quizzes/bookmark-button.test.tsx`.
      - Move everything the event button does to `BookmarkToggle`: the focus, `role="status"`, the double press, the error, and taking over a value from a page that was loaded again. The two buttons only pass their actions and `listName`.
      - `tests/unit/events/bookmark-button.test.tsx` must pass **without a change**. That proves event bookmarks behave as before.
      - Test the quiz button: both labels, "Remove" and "Undo" with "from your saved quizzes" for screen readers, a failure, and `refreshes`.
      - **Started**: 2026-12-29 18:30:01 UTC+1 · **Completed**: 2026-12-29 18:31:47 UTC+1 · **Duration**: 1 min 46 s
    - [x] 2.3 Write `app/quizzes/_components/SavedQuizRows.tsx`, with its test.
      - Follow `EventRows` in `app/events/_components/EventRows.tsx`: `rows`, a topic mark, the title as `block-link`, a `row__note`, and `row__action` for the button. The styles exist already.
      - The note is `quizFacts(quiz)`, and then `quizProgress(quiz)` when there is any: "Music quiz, Ghana, easy, 5 questions. Your best: 3 of 5" (FR-14).
      - Do not change `QuizRows` in `members`. It shows played quizzes, with other data.
      - **Started**: 2026-12-29 18:30:01 UTC+1 · **Completed**: 2026-12-29 18:31:47 UTC+1 · **Duration**: 1 min 46 s
  - **Parallel Group D** (after Parallel Group C completes):
    - [x] 2.4 Put the button on the quiz page and the result page. Owns `app/quizzes/[quizId]/page.tsx`, `app/quizzes/attempts/[attemptId]/page.tsx`, `_components/QuizResult.tsx`, `tests/unit/details/detail-pages.test.tsx`, and the action mocks in `player.test.tsx` and `game-pages.test.tsx`.
      - Quiz page: ask for the status in the existing `Promise.all`. Button last in `quiz-ways`, `btn btn-on-topic-line`, `refreshes` (FR-6).
      - Result page: ask only when the attempt is completed and the quiz could be loaded. Button last in `empty-page__actions`, `btn btn-line`, `refreshes` (FR-7).
      - Leave the button out when the status request fails (FR-11).
      - Test: bookmarked and not, a failed status request with the rest of the page working, signed out without a button or a request, no button while playing or on a closed round, and none on the result of an unpublished quiz.
      - **Started**: 2026-12-29 18:30:01 UTC+1 · **Completed**: 2026-12-29 18:31:47 UTC+1 · **Duration**: 1 min 46 s
    - [x] 2.5 Add the section to one's own profile page. Owns `app/members/[username]/page.tsx`, the new `_components/SavedQuizzes.tsx`, and `tests/unit/members/profile-page.test.tsx`.
      - Follow `BookmarkedEvents.tsx`, with one list and `page_size=5` (FR-12 to FR-17). "See all" goes to `/account/quizzes` and says "in Saved quizzes" to screen readers.
      - Load it only when `follow_state` is `self`, at the same time as the saved events. Do not check the events switch.
      - Test: quizzes with and without progress, more than 5, none, a failed request, before "Saved events", shown with events switched off, and that on someone else's profile **no bookmark request is made**.
      - **Started**: 2026-12-29 18:30:01 UTC+1 · **Completed**: 2026-12-29 18:31:47 UTC+1 · **Duration**: 1 min 46 s
    - [x] 2.6 Build `/account/quizzes`. Owns `app/account/quizzes/page.tsx`, `account/_lib/sections.ts`, `lib/share/pages.ts`, `tests/unit/account/saved-quizzes-page.test.tsx`, `account-nav.test.tsx` and `quizzes-only.test.tsx`.
      - One list with `SavedQuizRows`, `QuizBookmarkButton` with `inList`, and `PageLinks`. Leave `refreshes` off, so that a removed row stays (FR-20).
      - Say when there are no saved quizzes, and when a later page is empty. Link to `/quizzes`.
      - Menu: "Saved quizzes" after "Privacy", outside the events switch and without `isForMembers` (FR-19). Update the labels and scroll positions in the tests.
      - Share text: add `account-quizzes` to `SHARE_PAGES`, saying nothing about a person. Do **not** add the page to `LISTING_PAGES` or `LISTING_PATHS`, because those are switched off.
      - Test: rows, page links, empty, failed, a removed row that stays, the menu for members and staff, and the menu with events off.
      - **Started**: 2026-12-29 18:30:01 UTC+1 · **Completed**: 2026-12-29 18:31:47 UTC+1 · **Duration**: 1 min 46 s
      - **Note**: A third test, `account-pages.test.tsx`, also knew the menu.
  - [x] 2.7 Update the frontend docs (after Parallel Group D completes): `AGENTS.MD` and `implementation.md` in `app/account/docs/` and `app/members/docs/`, `app/docs/AGENTS.MD` and `architecture.md`, `components/docs/AGENTS.MD` for the shared button, and `lib/docs/architecture.md` for `bookmarks.ts`.
    - **Started**: 2026-12-29 18:32:09 UTC+1 · **Completed**: 2026-12-29 18:34:37 UTC+1 · **Duration**: 2 min 28 s
  - [x] 2.8 Check the phase: `task lint:frontend`, `task typecheck:frontend`, `task test:frontend`, `task build:frontend`. Fix what fails, then write `docs/tasks/TASK-2.0-QUIZ-BOOKMARKS-FRONTEND-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-29 18:34:37 UTC+1 · **Completed**: 2026-12-29 18:35:40 UTC+1 · **Duration**: 1 min 3 s

### Phase 3: Proof, shared docs and release notes

**Status**: Completed
**Progress**: 6/6 tasks complete (100%)
**Phase Started**: 2026-12-29 18:32:09 UTC+1
**Phase Completed**: 2026-12-29 18:51:25 UTC+1

- [x] 3.0 Prove that it works and get it ready for release
  - **Relevant Documentation:**
    - `frontend/tests/docs/AGENTS.MD`, `frontend/docs/testing.md` - browser tests with and without Django
    - `backend/docs/testing.md` - backend tests
    - `infra/docs/AGENTS.MD`, `infra/docs/setup.md` - local stack
    - `backend/apps/legal/docs/AGENTS.MD`, `backend/apps/legal/docs/architecture.md` - how staff change legal pages
    - `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` - guides to update
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md` - project docs to update
    - `docs/features/quizzes-only-launch/launch.md` - the draft legal texts
    - `docs/features/quiz-bookmarks/design.md` - sections 4.6, 7.5 to 7.7 and 9
    - `AGENTS.md` - project-wide context
  - **Parallel Group E** (after Phases 1 and 2 complete):
    - [x] 3.1 Write `frontend/tests/e2e/quiz-bookmarks.spec.ts`. It runs with events off too.
      - Without Django (runs in CI): `/account/quizzes` leads to the login and keeps the address.
      - With `E2E_DJANGO_MANAGE`: a new member sees an empty section on their profile, bookmarks a quiz on its page, finds it on their profile and on `/account/quizzes`, removes it there while the row stays, undoes that, removes it again, and after a reload it is gone. A second member opens the first one's profile and sees no "Saved quizzes".
      - **Started**: 2026-12-29 18:34:37 UTC+1 · **Completed**: 2026-12-29 18:37:43 UTC+1 · **Duration**: 3 min 6 s
      - **Note**: The first run opened "Join a game" instead of a quiz. The test now skips that link.
    - [x] 3.2 Update the shared docs: `docs/features.md`, `AGENTS.md` (recent changes, and the key concept on private bookmarks, now for quizzes too), "Bookmark button" and a line on saved quiz rows in `guide/COMPONENT_GUIDE.md`, and the "Detail page" and "Member page" recipes in `guide/RECIPES.md`.
      - **Started**: 2026-12-29 18:32:09 UTC+1 · **Completed**: 2026-12-29 18:34:37 UTC+1 · **Duration**: 2 min 28 s
    - [x] 3.3 Prepare the Privacy Policy text (FR-28) in `docs/features/quizzes-only-launch/launch.md`.
      - Add the paragraph from design 4.6 to the draft, and name saved quizzes in its "What we collect" and "When you delete your account" parts. Change "remove everything about … bookmarks" so that it means event bookmarks only.
      - Check every sentence against what was built. The product owner approves it and staff publish it in `/cms/`. **Do not publish it.**
      - **Started**: 2026-12-29 18:32:09 UTC+1 · **Completed**: 2026-12-29 18:34:37 UTC+1 · **Duration**: 2 min 28 s
  - [x] 3.4 Go through design 7.7 on a local stack (after Parallel Group E completes). If the maintainer's stack is running, use separate ports and a separate database.
    - Start with events switched **off**, and repeat the main path with events on.
    - As Amara, bookmark on a quiz page and on a result page, and check the profile and `/account/quizzes`. As Kwame, open Amara's profile. As staff, use `/account/quizzes`, and unpublish and publish a saved quiz.
    - Check both themes, phone width, keyboard only, a long quiz title, an error text on every topic colour, and an error with the backend stopped.
    - Fix defects, then run every check of 1.9 and 2.8 and the browser tests again.
    - **Started**: 2026-12-29 18:37:43 UTC+1 · **Completed**: 2026-12-29 18:50:41 UTC+1 · **Duration**: 12 min 58 s
    - **Note**: No defects found in the feature. Results are in the closeout summary.
  - [x] 3.5 Write `docs/tasks/TASK-3.0-QUIZ-BOOKMARKS-CLOSEOUT-COMPLETION-SUMMARY.md`: results of all checks, defects found, and what must happen before release (the approved Privacy Policy text is published).
    - **Started**: 2026-12-29 18:50:41 UTC+1 · **Completed**: 2026-12-29 18:51:25 UTC+1 · **Duration**: 0 min 44 s
  - [x] 3.6 Update design.md with "Found while planning and building" and the status "Built, not released". Mark this list complete.
    - **Started**: 2026-12-29 18:50:41 UTC+1 · **Completed**: 2026-12-29 18:51:25 UTC+1 · **Duration**: 0 min 44 s

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-1 to FR-5 (bookmarking) | 1.1, 1.2, 1.5 |
| FR-6 to FR-11 (button) | 2.1, 2.2, 2.4 |
| FR-12 to FR-17 (own profile) | 1.3, 2.3, 2.5 |
| FR-18 to FR-21 (full list) | 1.3, 1.5, 2.2, 2.3, 2.6 |
| FR-22 to FR-25 (privacy) | 1.1, 1.4, 1.5, 1.6, 2.5, 3.1 |
| FR-26, FR-27 (deletion) | 1.1 |
| FR-28 (privacy policy) | 1.7, 3.3, 3.5 |

## Verification

The work is done when all checks pass (`task test`, `task lint`, `task typecheck`, `task build:frontend`, `task test:e2e` with `E2E_DJANGO_MANAGE` set) and 3.4 has gone through design 7.7 without open defects. Release also needs the approved Privacy Policy text to be published.
