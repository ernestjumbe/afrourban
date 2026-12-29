# Quiz Bookmarks Design

**Feature directory**: `docs/features/quiz-bookmarks/`
**Status**: Built, not released (the Privacy Policy text in FR-28 has to be approved and published first)
**Last Updated**: 2026-12-29
**Scope**: `backend/apps/quizzes/` (one new table, two endpoint paths); `frontend/src/app/quizzes/`,
`frontend/src/app/members/[username]/`, a new `frontend/src/app/account/quizzes/`, and one shared button

## 1. Introduction / Overview

**Context.** Members find quizzes at `/quizzes` and `/search`, but cannot keep one for later. To return to
a quiz they must search again. Their profile shows only quizzes they have already finished.

This feature lets a signed-in user bookmark a quiz and find it on their own profile page. It works like
[event bookmarks](../event-bookmarks/design.md). Those are built but switched off for the launch, so this is
the first bookmark feature that members will see. It must work with `EVENTS_AND_BRAND_SPACES_ENABLED` off.

### Decisions made with the product owner (2026-12-29)

| Question | Decision |
| --- | --- |
| Who sees bookmarks | Only the person who made them. There is no setting to share them. |
| Where the button is | On the quiz page, and on the result page of a quiz played alone. Not on `/quizzes`. |
| After playing | The quiz stays in the list and shows the best score. Only the user removes a bookmark. |

### Choices made in this design (say so if you disagree)

| Topic | Choice |
| --- | --- |
| Words | "Bookmark" and "Bookmarked" on the button, "Saved quizzes" for the list, as for events |
| Order | One list, newest bookmark first |
| Full list | The profile shows 5. "See all" opens `/account/quizzes`. |
| Unpublished quizzes | Left out of the list without a message. The bookmark is kept, so the quiz returns if it is published again. |
| Staff | Can bookmark. They have no profile page, so they use `/account/quizzes`. |

## 2. Goals

1. A signed-in user can bookmark a quiz, or remove the bookmark, in one press.
2. A member finds their bookmarked quizzes, with their own progress, on their own profile page.
3. No page, API response, count, admin page, log or error report shows one user's bookmarks to another person.
4. The quiz's public page and its API answer stay the same for everyone.
5. No new Django app, outside service or background job is needed.

## 3. User Stories

- As a user, I want to bookmark a quiz so that I can play it later.
- As a user who has just finished a quiz, I want to bookmark it so that I can try for a better score.
- As a member, I want to see my saved quizzes on my profile so that I can find them again.
- As a member, I want to see which saved quizzes I have played, and my best score.
- As a user, I want to remove a bookmark, and undo that if I pressed by mistake.
- As a user, I want my bookmarks to be private.

## 4. Functional Requirements

Requirement numbers are stable. Tasks and tests should refer to them.

### 4.1 Bookmarking

- **FR-1** Any signed-in user can bookmark any published quiz, played or not.
- **FR-2** A user has at most one bookmark for each quiz. Bookmarking twice changes nothing and succeeds.
- **FR-3** Removing a bookmark takes one press and asks no question. Removing one that does not exist also
  succeeds. It works for an unpublished quiz too.
- **FR-4** Bookmarking a quiz that does not exist or is not published gives `404`. Both cases give the same answer.
- **FR-5** There is no limit on the number of bookmarks.

### 4.2 The button

- **FR-6** On `/quizzes/[quizId]` the button stands last, after "Start the quiz" (or "Carry on") and "Play with others".
- **FR-7** On the result page of a quiz played alone it stands last, after "Play again" and "Find another quiz". It
  is not there while playing, on a closed round, or if the quiz is no longer published.
- **FR-8** It says "Bookmark" or "Bookmarked", with an icon that is an outline and then filled in. Screen readers also
  hear the title, as on events.
- **FR-9** While a request is open, a second press does nothing. If it fails, the button keeps its old state and a
  message below it says what went wrong.
- **FR-10** Signed-out visitors see no button.
- **FR-11** If the page cannot find out whether the quiz is bookmarked, it leaves the button out. The rest of the
  page still works. It never guesses "Bookmark".

### 4.3 One's own profile page

- **FR-12** On one's own `/members/<username>` there is a section "Saved quizzes" with the line "Only you see this.".
  It comes after the bio, and before "Saved events" when events are switched on.
- **FR-13** It shows up to 5 quizzes, newest bookmark first. With more, "See all 12" opens `/account/quizzes`.
- **FR-14** Each row has the topic mark, the title as a link to the quiz, the quiz's facts, and the user's progress if there
  is any: "Your best: 3 of 4" or "Not finished".
- **FR-15** With nothing in the list, it says "You have no saved quizzes yet." and links to `/quizzes`.
- **FR-16** On someone else's profile, nothing shows that this section exists, and nothing is requested for it.
- **FR-17** If the list cannot be loaded, the section shows the error and the rest of the profile still works.

### 4.4 The full list

- **FR-18** `/account/quizzes` shows all saved quizzes, 20 to a page, with previous and next links.
- **FR-19** The account menu has "Saved quizzes" after "Privacy", for staff too, whether events are on or off.
- **FR-20** Each row has the button. Here it says "Remove", and then "Undo" with "Removed" beside it. The row stays until
  the page is loaded again. An undone quiz is a new bookmark, so it moves to the top after that.
- **FR-21** The list always shows the quiz as it is now. An unpublished quiz is not in it and not in the count.

### 4.5 Privacy and deletion

- **FR-22** The endpoints only know the caller. They take no username or user ID.
- **FR-23** The members API and the public quiz answer (`GET /api/v1/quizzes/{quiz_id}/`) do not mention bookmarks.
- **FR-24** Nobody can learn who bookmarked a quiz or how many did. This includes staff: bookmarks are not in the Django
  admin, nor on its delete pages for quizzes and users.
- **FR-25** Application logs and Sentry reports do not say who bookmarked what.
- **FR-26** When a quiz is deleted, its bookmarks go too. A bookmark never stops a quiz from being deleted.
- **FR-27** When an account is deleted for good, its bookmarks go too. They are kept during the 30 days in which deletion can
  be cancelled.

### 4.6 Privacy Policy

- **FR-28** Before release, the published Privacy Policy covers saved quizzes. This is a release step in the CMS (`/cms/`), and
  the product owner approves the wording. Draft paragraph:

  > When you bookmark a quiz, we save that you did, so that we can show you your list. Other members cannot see it. You can
  > remove a bookmark at any time. If you delete your account, your bookmarks are deleted with it, after the 30 days in which
  > you can still cancel.

  Also update the draft in `docs/features/quizzes-only-launch/launch.md`: add this paragraph, and change its instruction to remove
  everything about bookmarks so that it means event bookmarks only.

## 5. Non-Goals (Out of Scope)

- Sharing bookmarks, or a privacy setting for them.
- The button on `/quizzes`, in search, on the homepage, in live games, or on the "played" lists of a profile.
- Alerts, reminders and emails, such as when a saved quiz is unpublished.
- Counts, "popular quizzes" or recommendations.
- Folders, notes, and sorting, searching or filtering saved quizzes.
- Changing how event bookmarks behave.

## 6. Design Considerations

Follow `guide/FRONTEND_DESIGN_SYSTEM.md` and the "Detail page" and "Member page" recipes in `guide/RECIPES.md`. Use shared tokens
and classes only. Check both themes and phone width.

```text
[picture]  Amara          [Edit profile] [Choose what people see] [Copy link]
Bio text

Saved quizzes
Only you see this.
  | Highlife legends       Music quiz, Ghana, easy, 5 questions. Your best: 3 of 5
  | Rivers of Africa       Geography quiz, intermediate, 8 questions
  See all 7

Quizzes played alone
...
```

- **Quiz page:** `btn btn-on-topic-line`, inside the existing `quiz-ways` row. **Result page:** `btn btn-line`, inside `empty-page__actions`.
- **Lists:** quiet `rows` with a topic mark, not the woven `QuizBlocks`, where width means the number of questions.
- **Accessibility:** the shared button already keeps focus, is at least 44px high and announces the result. Keep all of that.

## 7. Technical Considerations

### 7.1 Data model

`QuizBookmark` in `backend/apps/quizzes/models.py`, a copy of the idea of `EventBookmark`:

| Field | Type | Notes |
| --- | --- | --- |
| `user` | FK to `AUTH_USER_MODEL`, `CASCADE` | `related_name="quiz_bookmarks"` |
| `quiz` | FK to `Quiz`, `CASCADE` | `related_name="bookmarks"` |
| `created_at` | `DateTimeField(auto_now_add=True)` | Gives the order of the list |

- Unique constraint on (`user`, `quiz`), named `quizzes_bookmark_unique`. No other index is needed.
- `verbose_name = "quiz bookmark"`. `__str__` returns only the bookmark's own ID.
- Migration `0006` only adds a table, so it is safe while the previous release still runs.

### 7.2 API

Both paths need a login. Add them to `user_urlpatterns` in `backend/apps/quizzes/urls.py`.

| Method and path | Result |
| --- | --- |
| `GET /api/v1/quizzes/bookmarks/?page=&page_size=` | One page of the caller's saved quizzes, each as in `GET /api/v1/quizzes/` |
| `GET /api/v1/quizzes/{quiz_id}/bookmark/` | `200 {"is_bookmarked": true}` or `false`, also `false` for an unknown quiz |
| `POST /api/v1/quizzes/{quiz_id}/bookmark/` | `200 {"is_bookmarked": true}`, or `404` |
| `DELETE /api/v1/quizzes/{quiz_id}/bookmark/` | `200 {"is_bookmarked": false}`, always |

**Why a separate `GET` instead of a field on the quiz:** `QuizDetailApi` is public and does not read the login at all
(`authentication_classes = []`). A field there would always say `false`. Keeping it out also keeps private data out of a public answer.

### 7.3 Backend code

- **Writes:** new `bookmark_services.py` with `quiz_bookmark_add(*, user, quiz)` (`get_or_create`) and
  `quiz_bookmark_remove(*, user, quiz_id)`. Copy the two functions in `apps/events/bookmark_services.py`, including the lookup that
  copes with a number too large to store. Neither logs anything.
- **Reads**, in `selectors.py`:
  - `quiz_is_bookmarked(*, user, quiz_id) -> bool`, with the same care for large numbers.
  - `bookmarked_quiz_list(*, user)`: start from `quiz_list(published_only=True)`, annotate `bookmarked_at` with a `Subquery`, keep rows
    where it is not null, and order by `-bookmarked_at`, `-pk`. Do not join: this app's filters use subqueries, because a join can change
    `active_question_count`. The API passes the result to the existing `quiz_list_with_progress`.
- **API:** new `bookmark_apis.py` with `QuizBookmarkCollectionApi` and `QuizBookmarkApi`. Load the quiz with
  `quiz_get_by_id(published_only=True)`. Reuse `QuizWithProgressSerializer`, and `PageQuerySerializer`, `PageSerializer` and
  `page_payload` from `apps/common/pagination.py`.
- **Sentry:** add `apps.quizzes.bookmark_apis` and `apps.quizzes.bookmark_services` to `_PRIVATE_MODULES` in `config/sentry.py`.
  This is why the views have their own file: adding all of `apps.quizzes.apis` would remove useful details from every quiz error.
- **Admin:** do not register the model. Add `"quizzes.QuizBookmark"` to `PRIVATE_MODELS` in `apps/common/admin.py`, and
  `HidePrivateRelationsMixin` to `QuizAdmin`, which does not have it yet. `CustomUserAdmin` already has it.
- **Seeds:** `seed_quiz_bookmarks` gives Amara two saved quizzes, called in `seed_dev` after `seed_quizzes`. It does nothing once she has any.
- **Sample legal page:** add bookmarks to the privacy text in `apps/legal/seeds.py` and raise `OTHER_PAGES_VERSION`, so that older samples are
  updated. Check that the summary of changes still fits. The Terms version stays the same, so nobody has to accept again.

### 7.4 Frontend code

- **Share the button.** Move the behaviour of `app/events/_components/BookmarkButton.tsx` to `components/bookmark-button.tsx`. It gets `title`,
  `isBookmarked`, `listName`, `onAdd`, `onRemove`, `refreshes`, `inList` and `className`. Then:
  - the event `BookmarkButton` stays where it is, with the same props, as a thin wrapper, so event pages and tests do not change;
  - new `app/quizzes/_components/QuizBookmarkButton.tsx` is the wrapper for quizzes.
- **Share the types.** Move `BookmarkActionResult` and `BookmarkResultSchema` to `lib/bookmarks.ts`.
- **Actions:** `bookmarkQuizAction(quizId)` and `removeQuizBookmarkAction(quizId)` in `app/quizzes/actions.ts`. Check the ID with `parseId`. On a
  `404` say "This quiz is not here any more." Do not call `revalidatePath`, because that would remove the row at once (FR-20).
- **Quiz page** (`app/quizzes/[quizId]/page.tsx`): add `GET /quizzes/{id}/bookmark/` to the existing `Promise.all`. Show the button only if it
  succeeded, with `refreshes`.
- **Result page** (`app/quizzes/attempts/[attemptId]/page.tsx`): ask only when the attempt is completed and the quiz itself could be loaded. Pass
  the answer to `QuizResult`.
- **Rows:** new `app/quizzes/_components/SavedQuizRows.tsx` with an optional `renderAction`, using `quizFacts` and `quizProgress` from
  `_lib/schemas.ts`. The existing `QuizRows` in `members` is for played quizzes and has other data.
- **Profile:** new `app/members/[username]/_components/SavedQuizzes.tsx`, loaded only when `follow_state === 'self'`. Load it together
  with `BookmarkedEvents`, not one after the other. It does **not** check the events switch.
- **Account:** new `app/account/quizzes/page.tsx`, an entry in `account/_lib/sections.ts` outside the events switch, and `account-quizzes` in
  `lib/share/pages.ts`. Its text says nothing about a person. Do not add it to `LISTING_PAGES` or `LISTING_PATHS`: those are switched off.
- `/account/**` already requires a login. The new address holds nothing private, so the three analytics tags do not change.

### 7.5 Tests

| Where | What |
| --- | --- |
| Services and selectors | Adding and removing twice; order; unpublished leaves the list and count, and returns when published; progress; cascade from quiz and user; `quiz_delete` still works with a bookmark |
| API | `401` signed out on all four; `404` on `POST` for unknown and unpublished; `DELETE` for unpublished, unknown and huge IDs; user B never sees user A's bookmarks; same number of queries for 1 and 20 quizzes; public quiz and members answers have no bookmark field |
| Admin and Sentry | Delete pages for a quiz and a user do not mention bookmarks; extend `backend/tests/test_sentry.py` |
| Switch off | The bookmark paths work with events switched off: `backend/tests/test_quizzes_only.py`, `frontend/tests/unit/lib/quizzes-only.test.tsx` (its expected account menu changes) |
| Schema | New paths are in the internal schema only: `apps/quizzes/tests/test_api_docs.py` |
| Vitest | Existing event button tests pass unchanged; quiz button; actions; quiz and result pages with and without the button (FR-7, FR-11); profile section for oneself, for others, empty and failed; account page |
| Playwright | `quiz-bookmarks.spec.ts`: bookmark a quiz, find it on one's own profile, remove and undo; a second user sees nothing. Needs Django, so it skips in CI like `event-bookmarks.spec.ts`. |

Tests that replace `@/app/quizzes/actions` with a mock need the two new actions in it.

### 7.6 Documentation to update

`backend/apps/quizzes/docs/` (both files), `backend/docs/api/endpoints.md` and `openapi-internal.yaml`, `docs/features.md`,
`frontend/src/app/docs/`, `account/docs/` and `members/docs/` below it, "Bookmark button" in `guide/COMPONENT_GUIDE.md`, "Detail page" and "Member page" in
`guide/RECIPES.md`, `docs/features/quizzes-only-launch/launch.md` (FR-28), and in `AGENTS.md` "Recent Changes" and a key concept about privacy.

### 7.7 How to check the finished feature

1. `task test:backend`, `task lint:backend`, `task typecheck:backend`.
2. The frontend checks in `frontend/docs/setup.md`: lint, types, Vitest, Playwright and build.
3. `task up` and `seed_dev`, with the events switch **off**. As Amara: bookmark a quiz on its page, finish another one alone and bookmark it on the
   result page, then check the profile and `/account/quizzes`. Remove one and undo it.
4. As Kwame: open Amara's profile and check that nothing about saved quizzes shows.
5. As staff: unpublish a saved quiz and check that it leaves Amara's list. Publish it again and check that it returns.
6. Repeat step 3 with the events switch on, in both themes, at phone width, and with the keyboard only.

## 8. Success Metrics

There is no usage tracking for this, and none is added. Use totals from the database, never lists of who bookmarked what.

- 20% of the users active in the first month after release have at least one saved quiz. This is a first guess, because there is nothing to
  compare with.
- At least a third of saved quizzes are finished after they were bookmarked.
- No report of a bookmark being visible to someone else.
- `/quizzes` makes no more database queries than before.

## 9. Open Questions

None that stop the building. **Needed before release:** the product owner approves the Privacy Policy text (FR-28) and publishes it in the CMS.

## 10. Found while planning and building

- **The sample legal pages share a version and a summary.** The Privacy and Cookie pages both went to version 1.2, with a summary that is true for both. The Terms stay at 1.1, so nobody has to accept again.
- **Sample legal text may not contain the word "event"** while events are switched off. A test checks it.
- **Three test files know the exact account menu**, not two: `account-nav.test.tsx`, `quizzes-only.test.tsx` and `account-pages.test.tsx` (the staff menu).
- **One's own profile makes one more request**, at the same time as the saved events.
- **The browser test runs with events off too**, unlike the one for event bookmarks.
- **The public API schema names `QuizBookmark`** in its shared list of components, as it does for every endpoint. It has no bookmark path.
- **A superuser cannot open signed-in pages under `next start`.** This is older than this feature: the login token lists every permission, so the session cookie is about 25 KB and Node answers `431`. Other staff can.
