# Event Bookmarks Design

**Feature directory**: `docs/features/event-bookmarks/`
**Status**: Built, not released (the Privacy Policy text in FR-28 has to be approved and published first)
**Last Updated**: 2026-12-27
**Scope**: `backend/apps/events/` (one new table, three endpoints, one new response field);
`frontend/src/app/events/`, `frontend/src/app/members/[username]/` and a new
`frontend/src/app/account/events/`

## 1. Introduction / Overview

**Context.** Members can find events at `/events` and `/search`, but cannot keep the ones that
interest them. To return to an event they must search again, and a past event is hard to find
because `/events` lists only events that have not ended.

This feature lets a signed-in user bookmark an event. Their own profile page shows the upcoming
and past events they bookmarked. Nobody else can see the list.

### Decisions made with the product owner (2026-12-27)

| Question | Decision |
| --- | --- |
| Who sees bookmarks | Only the person who made them. There is no setting to share them. |
| Where the list is | The first few on one's own profile page. "See all" opens `/account/events`. |
| Where the button is | On the event page, and in the opened details of an event in the weekly list on `/events`. |
| Changes and reminders | No alerts in this version. The list always shows the event as it is now. Alerts for changed events are the next feature. |
| Privacy policy | Must say that bookmarks are stored, and that they are deleted with the account (FR-28). |

### Choices made in this design (say so if you disagree)

| Topic | Choice |
| --- | --- |
| Word | "Bookmark", and "Bookmarked" once it is done. The list is called "Saved events" (product owner, 2026-12-27) |
| Past events | Can be bookmarked too, so people can keep an event they went to |
| Organizers | Get no list and no count of who bookmarked their event |
| Staff | Can bookmark. They have no profile page, so they use `/account/events` |

### Terms

| Term | Meaning |
| --- | --- |
| Bookmark | A private link between one user and one event. |
| Upcoming | The event has not ended (`end_at` is later than now). This includes events that are on now. |
| Past | The event has ended (`end_at` is now or earlier). |

"Upcoming" and "past" are the rules `event_list()` in `backend/apps/events/selectors.py` already uses.

## 2. Goals

1. A signed-in user can bookmark an event, or remove the bookmark, in one press.
2. A member sees their upcoming and past bookmarks on their own profile page.
3. No page, API response, count or admin list shows one user's bookmarks to another person.
4. A bookmarked event moves from upcoming to past by itself, without a background job.
5. No new Django app, server type, outside service or background job is needed.

## 3. User Stories

- As a user, I want to bookmark an event so that I can find it again.
- As a user, I want to see on an event whether I have bookmarked it.
- As a member, I want to see my upcoming bookmarks on my profile so that I can plan.
- As a member, I want to see my past bookmarks so that I can look up an event or its host.
- As a user, I want to remove a bookmark when I lose interest.
- As a user, I want my bookmarks to be private so that nobody knows where I may be going.

## 4. Functional Requirements

Requirement numbers are stable. Tasks and tests should refer to them.

### 4.1 Bookmarking

- **FR-1** Any signed-in user can bookmark any event, upcoming or past, including their own.
- **FR-2** A user has at most one bookmark for each event. Bookmarking twice changes nothing and
  succeeds.
- **FR-3** Removing a bookmark takes one press and asks no question, because it is easy to undo.
  Removing one that does not exist also succeeds.
- **FR-4** Bookmarking an event that does not exist gives `404`.
- **FR-5** There is no limit on the number of bookmarks.

### 4.2 The button

- **FR-6** The button is on `/events/[eventId]`, also when the event has ended, and in the opened
  details of an event in the weekly list on `/events`.
- **FR-7** It says "Bookmark", or "Bookmarked" when the event is bookmarked. A bookmark icon
  beside the word is an outline, and filled in once the event is bookmarked. Screen readers also
  hear the title: "Bookmark Afrobeats Night", or "Bookmarked Afrobeats Night. Remove bookmark".
- **FR-8** While a request is open, a second press does nothing. If it fails, the button keeps its
  old state and a message below it says what went wrong.
- **FR-9** Signed-out visitors see no bookmark button. The event page keeps its "Log in to see
  more" button.

### 4.3 One's own profile page

- **FR-10** On one's own `/members/<username>` there is a section "Saved events" with the
  line "Only you see this.". It comes after the bio and before the parts others may see.
- **FR-11** It has two lists: "Coming up" (soonest first) and "Past" (latest first), each with up
  to 5 events. A list with no events is left out.
- **FR-12** Under a list with more than 5 events, "See all 12" opens that list on `/account/events`.
- **FR-13** With no bookmarks at all, the section says "You have not bookmarked any events yet."
  and links to `/events`.
- **FR-14** On someone else's profile, nothing shows that this section exists.
- **FR-15** If the bookmarks cannot be loaded, the section shows the error and the rest of the
  profile still works.

### 4.4 The full list

- **FR-16** `/account/events` shows all bookmarks under "Coming up" and "Past", 20 to a page. Each
  list has its own previous and next links, which open at that list and keep the page of the other.
- **FR-17** The account menu has a link "Saved events", for staff too.
- **FR-18** Each row links to the event and has the bookmark button. After a bookmark is removed,
  the row stays until the page is loaded again, so a wrong press can be undone. Here the button
  says "Remove", and then "Undo" with the word "Removed" beside it.
- **FR-19** Both lists always show the event's current title, time and category.
- **FR-20** An empty list says so: "No saved events are coming up." or "No past events here
  yet." With no bookmarks at all, the page says what the profile says (FR-13), once.

### 4.5 Privacy

- **FR-21** The bookmark list endpoint returns only the caller's bookmarks. It takes no username
  or user ID.
- **FR-22** The members API does not mention bookmarks at all, not even as `null`.
- **FR-23** Nobody can learn who bookmarked an event or how many people did. This includes the
  event's organizer.
- **FR-24** `is_bookmarked` in event responses is always about the caller. The public event
  summary does not have it.
- **FR-25** Bookmarks are not in the Django admin, and application logs do not record who
  bookmarked what.

### 4.6 Deletion

- **FR-26** When an event is deleted, its bookmarks go too, and it leaves the lists without a
  message.
- **FR-27** When an account is deleted for good, its bookmarks go too. During the 30 days in which
  deletion can be cancelled they are kept, so a restored account still has them.

### 4.7 Privacy policy

- **FR-28** Before release, the published Privacy Policy says that we store the events a user
  bookmarks, that only that user sees the list, and that it is deleted with the account. Staff
  edit this text in the CMS (`/cms/`), so it is a release step and not a code change. The product
  owner approves the wording. Draft:

  > When you bookmark an event, we save that you did, so that we can show you your list. Other
  > members and event organizers cannot see it. You can remove a bookmark at any time. If you
  > delete your account, your bookmarks are deleted with it, after the 30 days in which you can
  > still cancel.

  If [event change notifications](../event-change-notifications/design.md) are released together
  with bookmarks, publish the text in FR-28 of that design instead. It covers both.

## 5. Non-Goals (Out of Scope)

- Sharing bookmarks, or a privacy setting for them.
- Alerts about changed or cancelled events, reminders, and emails. Alerts for changed events are
  the next feature, with a design of their own (section 9).
- Bookmark counts, "popular events" or recommendations.
- "Going" or "interested" answers that a host can see.
- Folders, notes, and searching or filtering bookmarks.
- Adding events to a calendar app.
- Bookmarking quizzes, businesses or members.
- The button in search results, on the homepage or on business pages.

## 6. Design Considerations

Follow `guide/FRONTEND_DESIGN_SYSTEM.md`, and the "Detail page" and "Member page" recipes in
`guide/RECIPES.md`. Use tokens and shared classes only. Check both themes and phone width.

**Event page.** The button joins "Get tickets" and "Join online" in the coloured header, with the
existing second-button style (`btn btn-on-topic-line`). Today that row of buttons is only drawn
when there is a ticket or join link. It must now always be drawn.

**Weekly list.** The button joins "See full details" in the opened details, as `btn btn-line`. It
stands last, because its label changes width and would move a button after it.

**Own profile page.**

```text
[picture]  Amara          [Edit profile] [Choose what people see] [Copy link]
Bio text

Saved events
Only you see this.
  Coming up
  | Afrobeats Night          Music, Sat, 9 Jan 2027
  | Jollof workshop          Food and drink, Sun, 17 Jan 2027
  See all 7
  Past
  | Winter market            Community, Sat, 5 Dec 2026

Quizzes played alone
...
```

- Rows are the existing `EventRows`: topic mark, title as a link, then category and day.
- The section stands above "Nobody else sees the parts below yet", because that sentence is about
  parts that can be turned on, and this one cannot.

**Accessibility.** The button is at least 44px high, keeps the focus after a press, and says the
result in a `role="status"` element. The label changes in words, so the state never depends on
colour. Use the changing label **or** `aria-pressed`, not both. This design uses the label, as
`FollowButton` does.

## 7. Technical Considerations

### 7.1 Data model

New model `EventBookmark` in `backend/apps/events/models.py`, modelled on `Follow` in
`backend/apps/members/models.py`:

| Field | Type | Notes |
| --- | --- | --- |
| `user` | FK to `AUTH_USER_MODEL`, `CASCADE` | `related_name="event_bookmarks"` |
| `event` | FK to `Event`, `CASCADE` | `related_name="bookmarks"` |
| `created_at` | `DateTimeField(auto_now_add=True)` | |

- Unique constraint on (`user`, `event`), named `events_bookmark_unique`. Its index also serves
  "all bookmarks of this user", so no other index is needed.
- Migration `0005` only adds a table, so it is safe with the previous release still running.
- `__str__` returns only the bookmark's own ID. Django's delete confirmation lists related rows
  by this text, even when their model is not in the admin (FR-25).
- Do not register the model in `admin.py`.

**Why in `apps/events`:** a bookmark has no rules of its own beyond "mine". It reuses event
queries and serializers, and `members` does not need to know about it.

### 7.2 API

All endpoints need a login. Add them to `backend/apps/events/urls.py`.

| Method and path | Result |
| --- | --- |
| `GET /api/v1/events/bookmarks/?when=upcoming\|past&page=&page_size=` | One page of the caller's bookmarked events, in the same form as `GET /api/v1/events/` |
| `POST /api/v1/events/{event_id}/bookmark/` | `200 {"is_bookmarked": true}`, or `404` |
| `DELETE /api/v1/events/{event_id}/bookmark/` | `200 {"is_bookmarked": false}`, also for an unknown event |

- `when` defaults to `upcoming`. An unknown value gives `400`.
- `EventDetailSerializer` gets `is_bookmarked` (boolean). It is then in the event list, detail,
  create and update responses, and in the bookmark list.
- `EventSummarySerializer` stays as it is: it is public.

### 7.3 Backend code

- **Writes:** new `backend/apps/events/bookmark_services.py`, because `services.py` is already
  almost 800 lines. `event_bookmark_add(*, user, event)` uses `get_or_create`, which with the
  unique constraint also handles two presses at once. `event_bookmark_remove(*, user, event_id)`
  deletes with a filter.
- **Reads**, in `selectors.py`:
  - `with_bookmarked(queryset, *, viewer)` adds `is_bookmarked` with one `Exists` subquery, so a
    list needs no extra query for each event.
  - `event_get_by_id` gets an optional `viewer` and uses it.
  - `bookmarked_event_list(*, user, past)` is `event_list(past=past)` filtered on the user's
    bookmarks. This keeps the upcoming/past rule and the sorting in one place.
- **Serializer:** `is_bookmarked = BooleanField(read_only=True, default=False)`. The default is
  right for a newly created event, which nobody has bookmarked.
- **Careful with PATCH and detail:** `EventDetailApi` must load the event **with** the viewer.
  Otherwise the default silently says `false` for a bookmarked event. `event_update` changes and
  returns the same object, so the value survives. Test both.
- **Lists:** use `PageQuerySerializer` and `page_payload` from `backend/apps/common/pagination.py`.
- **Seeds:** give Amara one upcoming and one past bookmark in `seed_dev`, after the events exist.

### 7.4 Frontend code

- `app/events/_lib/schemas.ts`: add `is_bookmarked: z.boolean()` to `EventSchema`. Test data for
  events needs the field too. In production each frontend talks only to the backend of its own
  release, so the field can be required.
- `app/events/actions.ts` (new): `bookmarkAction(eventId)` and `removeBookmarkAction(eventId)`.
  Check that the ID is a positive whole number, because server actions can be called with
  anything, then use `djangoSend`. For a `404`, say "This event is not here any more."
- `app/events/_components/BookmarkButton.tsx` (new, client component): follow
  `components/members/FollowButton.tsx` for the pending state, focus, status text and errors, but
  without its question.
  - A `refreshes` prop calls `router.refresh()` after success. Use it on the event page and in the
    weekly list, so that closing and opening an event's details, or going back, shows the right state.
  - Leave it off on `/account/events`, and do not call `revalidatePath` in the actions. Either
    would remove the row at once and break FR-18.
- `app/events/_lib/weeks.ts`: pass `isBookmarked` on in `LoomEvent`.
- `app/events/_components/EventRows.tsx`: add an optional way to draw a button in each row. The
  row's link covers the whole row (`.block-link::after`), so the button needs its own stacking
  position above it.
- `app/members/[username]/_components/BookmarkedEvents.tsx` (new, server component): loads both
  lists with `page_size=5`. `page.tsx` renders it **only when `follow_state === 'self'`**, so
  nothing is requested on other people's pages.
- `app/account/events/page.tsx` (new): two lists with their own page parameters (`upcoming` and
  `past`), as in `app/account/followers/page.tsx`. Add the menu entry in `account/_lib/sections.ts`
  without `isForMembers`, and an `account-events` entry in `lib/share/pages.ts`.
- `/account/**` already requires a login through the proxy and the account layout.

**Why the privacy holds:** the list has its own endpoint that only knows the caller. Hiding the
section on other profiles is presentation. Even if that check were wrong, a visitor would see
their own bookmarks and never someone else's.

### 7.5 Tests

| Where | What |
| --- | --- |
| Backend services and selectors | Adding twice, removing twice, upcoming/past split at `end_at`, sorting, cascade from event and user |
| Backend API | `401` when signed out; `404` for an unknown event; user B never sees user A's bookmarks in the list or in `is_bookmarked`; list, detail and PATCH values; the same number of queries for 1 and 20 events; summary and members responses have no bookmark field |
| Backend schema | New paths in `tests/test_api_docs.py`, internal schema only |
| Frontend unit (Vitest) | Button states, double press and error; action input checks; profile section for oneself, for others, empty and failed; account page |
| End to end (Playwright) | Bookmark an event, see it on one's own profile, remove it; a second user sees nothing on that profile |

### 7.6 Documentation to update

`backend/apps/events/docs/` (both files), `backend/docs/api/endpoints.md`, `docs/features.md`,
`frontend/src/app/account/docs/`, `frontend/src/app/members/docs/`, "Bookmark button" in
`guide/COMPONENT_GUIDE.md`, the "Member page" recipe in `guide/RECIPES.md`, and "Recent Changes"
in `AGENTS.md`.

### 7.7 How to check the finished feature

1. `task test:backend`, `task lint:backend`, `task typecheck:backend`.
2. The frontend checks in `frontend/docs/setup.md`: lint, types, Vitest, Playwright and build.
3. `task up` and `seed_dev`, then as Amara: bookmark an event on `/events` and on its own page,
   and check the profile and `/account/events`.
4. As Kwame: open Amara's profile and check that nothing about bookmarks shows.
5. Repeat step 3 in both themes, at phone width, and with the keyboard only.

## 8. Success Metrics

There is no usage tracking for this, and none is added. Use totals from the database, never
lists of who bookmarked what.

- 20% of the users active in the first month after release have at least one bookmark. This is a
  first guess, because there is nothing to compare with yet.
- At least a third of those users have bookmarked more than one event.
- No report of a bookmark being visible to someone else.
- `/events` makes no more database queries than before.

## 9. Open Questions

None. Both earlier questions were answered by the product owner on 2026-12-27:

1. **Does the Privacy Policy need to mention bookmarks?** Yes. See FR-28. **Needed before release,
   not before building:** approved wording, published in the CMS.
2. **Are alerts for changed events the next step?** Yes, as a separate feature after this one.
   See the
   [event change notifications design](../event-change-notifications/design.md).
   `apps/notifications` can carry them, and the `EventBookmark` table already says whom to tell, so
   nothing extra is built for it now.

## 10. Found while planning and building

**Last Updated**: 2026-12-27

1. **`false` can hide a mistake.** `is_bookmarked` has the default `false`, so a view that forgets to pass the viewer gives a wrong answer without an error. List, detail and PATCH are tested with a bookmarked event.
2. **The API schema files are generated by hand.** `openapi-internal.yaml` has the new endpoints. The public schema has no bookmark path, but the generator also puts the *components* of private endpoints in it. `openapi-public.yaml` was left unchanged, so generating it again adds `EventBookmark`, `EventBookmarkList` and `EventDetail.is_bookmarked` until `config/api_schema.py` filters them.
3. **Four frontend test files held full event data**, not six, and one more held the staff account menu.
4. **Every entry in `lib/share/pages.ts` also gets a share image**, so the text of `account-events` says nothing about a person.
5. **A login refresh can remove a row early.** When an action also renews the session cookie, Next.js may load the page again, and a removed bookmark leaves `/account/events` at once. Rare, nothing is lost, accepted.
6. **Browser tests in CI have no Django**, so the signed-in part of `event-bookmarks.spec.ts` skips there.
7. **Removing copes with any number.** The service finds the event by its key first, because a number too large for the database gave a server error.
8. **One error for both lists.** When both lists on the profile fail for the same reason, the message is shown once.
