# Event Change Notifications Design

**Feature directory**: `docs/features/event-change-notifications/`
**Status**: Built, not released
**Last Updated**: 2026-12-28
**Scope**: `backend/apps/notifications/`, `backend/apps/events/`, a small change to three Django admin
pages, `frontend/src/app/notifications/`

> **Changed on 2026-12-28:** notifications no longer show times in UTC. Each time is shown in the time zone the event had at that moment. News from before then still shows UTC. See [address search, event form and local times](../address-search/design.md).

## 1. Introduction / Overview

**Context.** A signed-in user can bookmark an event, but is not told when it moves, changes place or
disappears. They only find out by opening the event again, and could go to the wrong place on the
wrong day. The bookmarks design named alerts as the next feature.

This feature tells everyone who bookmarked an event when its time, place or title changes, and when
an upcoming event is removed. The news appears in the existing bell and on `/notifications`.

### Decisions made with the product owner (2026-12-28)

| Question | Decision |
| --- | --- |
| Which changes | Start, end, place and title. Not description, category, ticket link or cover. |
| Removed events | People are told that an upcoming event is not on AfroUrban any more. There is no "cancelled" state. |
| Where | On the site only: the bell and `/notifications`. No email or push. |
| Several edits | At most one unread notification for each event. A new edit updates it and moves it to the top. After it is read, the next edit makes a new one. |

### Choices made in this design (say so if you disagree)

| Topic | Choice |
| --- | --- |
| Who is told | Everyone with a bookmark, **including staff**. Today the notifications of users without a profile page are always empty. That stays so for news about people only. |
| Who made the change | Never named. The person who made an edit is not told about it. |
| Edits that are undone | If the event is back to what the person last knew, the unread notification disappears. |
| Ended events | Changes to events that are over tell nobody. |
| Removed bookmark | Its change notifications disappear too. |
| Switching it off | No setting. Removing the bookmark stops the news. |
| Admin delete pages | They currently show how many bookmarks an event has. This is fixed here, because it breaks the bookmark privacy rule (FR-23 there). |

### Terms

| Term | Meaning |
| --- | --- |
| Tracked fields | `title`, `start_at`, `end_at` and the location: the fields the event audit already tracks. |
| Snapshot | A small JSON copy of the tracked fields at one moment. |
| Old / new | The snapshot the person last knew, and the one after the latest change. |

## 2. Goals

1. Everyone who bookmarked an event is told about each change to its time, place or title.
2. They are told when an upcoming event is removed, whatever way it was deleted.
3. The notification says what is different, without opening the event.
4. Nobody has more than one unread change notification for the same event.
5. Nobody, including the organizer and staff, learns who was told or how many.
6. No new app, outside service or background job.

## 3. User Stories

- As a user, I want to know when a bookmarked event moves to another time so that I can change my plans.
- As a user, I want to know when the place changes so that I do not go to the wrong one.
- As a user, I want to know when an event is removed so that I do not wait for it.
- As a user, I want one notification with the final facts, not one for each correction.
- As a user, I want my bookmarks to stay private when I am told about a change.

## 4. Functional Requirements

Requirement numbers are stable. Tasks and tests should refer to them.

### 4.1 When people are told about a change

- **FR-1** A change to a tracked field notifies every user who has bookmarked the event.
- **FR-2** Other changes notify nobody. Neither does saving an event with the same values.
- **FR-3** This holds for `PATCH /api/v1/events/{event_id}/` and for the event form in the Django
  admin. Today staff edits in the admin are the main way events change.
- **FR-4** The user who made the edit is not told.
- **FR-5** Nobody is told when the event had ended both before and after the edit. An ended event
  that is moved to a future date does notify.
- **FR-6** `places_link` and the seed commands notify nobody. They tidy data.

### 4.2 One unread notification for each event

- **FR-7** A user has at most one unread change notification for each event. A further change
  replaces it: it keeps the old facts, gets the newest facts and moves to the top.
- **FR-8** If the newest facts equal the old ones, the unread notification is deleted.
- **FR-9** Once it has been read, it stays as it is. The next change makes a new one.
- **FR-10** A change made while the user has the page open stays unread, even though that page
  marks what it shows as read.

### 4.3 When an event is removed

- **FR-11** When an event that has not ended is deleted, everyone who bookmarked it is told, except
  its owner or the owner of its business.
- **FR-12** This holds for every way: deleted in the admin (one or many), with its business, or with
  its owner's account.
- **FR-13** Earlier change notifications about the event disappear.
- **FR-14** If telling people fails, the deletion still succeeds and the error is logged.

### 4.4 What people see

- **FR-15** A change notification names the event, links to it, and says what is new:

  | Change | Text |
  | --- | --- |
  | Start or end | New time: Sat, 9 Jan 2027, 19:00 to 23:00 UTC, then on its own line: Before: Sat, 9 Jan 2027, 18:00 to 22:00 UTC |
  | Place | New place: The Shrine, Lagos, Nigeria (or: New place: Online), then on its own line: Before: Leeds, United Kingdom |
  | Only the street, postcode or state | The address has changed. |
  | Only the web address | The link to join has changed. |
  | Title | It was called Afrobeat Night. |

  Several changes in one notification give several lines, in this order. What it was before is in the
  muted colour. The heading says the news itself when there is one change: "**Afrobeats Night** has a
  new time", "has moved" or "has a new name". It says "has changed" for several changes, and when only
  the address or the link changed.
- **FR-16** Its button is "See event". It is a quiet button (`btn btn-line`), never the gold one.
- **FR-17** A removal says "**Afrobeats Night** is not on AfroUrban any more" and "It was planned for
  Sat, 9 Jan 2027." There is no link and no button. Do not write "cancelled": we do not know that.
- **FR-18** A change notification shows only while the bookmark exists. A removal shows until it is
  deleted after 90 days, as all notifications are.
- **FR-19** The bell counts exactly what the page can show.
- **FR-20** Users without a profile page, such as staff, get event news. Follows, requests and
  invites stay hidden for them.
- **FR-21** The line on `/notifications` says: "Invites to games, follow requests, new followers and
  changes to events you bookmarked. They are deleted after 90 days."
- **FR-22** `/account/events` adds, in a paragraph of its own: "We tell you in your notifications when the time,
  place or title changes, or when an upcoming event is removed." "notifications" links to the page.

### 4.5 Privacy

- **FR-23** The organizer and staff cannot learn who was told or how many: not from an API response,
  the admin, or a log.
- **FR-24** A notification never names who changed or removed the event.
- **FR-25** The API gives the venue, town and country of a changed place. It never gives the street,
  postcode or web address, which are on the event's own page.
- **FR-26** The admin delete pages for events, organizations and users do not list or count bookmarks
  and notifications.
- **FR-27** A removal keeps only the event's title and times, for at most 90 days.
- **FR-28** Before release, the Privacy Policy covers this. It replaces the unpublished bookmark text
  (FR-28 in the bookmarks design), so both can be approved and published together in the CMS. Draft:

  > When you bookmark an event, we save that you did, so that we can show you your list and tell you
  > on the site when the event changes or is removed. Other members and event organizers cannot see
  > it. You can remove a bookmark at any time. We delete notifications after 90 days. One about a
  > removed event keeps its title and time until then. If you delete your account, your bookmarks and
  > notifications are deleted with it, after the 30 days in which you can still cancel.

## 5. Non-Goals (Out of Scope)

- Email, browser push and phone notifications.
- A "cancelled" state for events, or a reason for a removal.
- Reminders before an event starts.
- News about descriptions, categories, ticket links or covers.
- A page for editing events on the website.
- Settings for each kind of notification.
- Audit entries for edits made in the admin. They are missing today and stay so.
- Showing times in the reader's own time zone.

## 6. Design Considerations

Follow the "Notifications" recipe in `guide/RECIPES.md`. Use tokens and shared classes only.

```text
[calendar]  Afrobeats Night has changed                              [See event]
            New time: Sat, 9 Jan 2027, 19:00 to 23:00 UTC
            Before: Sat, 9 Jan 2027, 18:00 to 22:00 UTC
            New place: The Shrine, Lagos, Nigeria
            Before: Leeds, United Kingdom
            Unread, 5 minutes ago

[calendar]  Jollof workshop is not on AfroUrban any more
            It was planned for Sun, 17 Jan 2027.
            3 January
```

- Where other rows have a person's picture, these have a square of the same 52px in the event's topic
  colour with a calendar icon (`aria-hidden`). A removed event has no category, so its square is neutral.
  Some changed events have no topic colour either, so the calendar of a removed event is crossed out.
- The picture stands beside the first line. On a phone every row has its buttons below the text.
- Titles use `displayFontClass`, as other titles do.
- The change is always in words, never only in colour. Screen readers hear "See event Afrobeats Night".
- Check both themes, phone width and a 255-character title.

## 7. Technical Considerations

### 7.1 Data model

Changes to `Notification` in `backend/apps/notifications/models.py` (migration `0002`):

| Field | Change |
| --- | --- |
| `kind` | Add `EVENT_CHANGED = "event_changed"` and `EVENT_REMOVED = "event_removed"` |
| `actor` | Becomes nullable. Empty for the two event kinds. |
| `event` | New nullable FK to `"events.Event"`, `CASCADE`. Empty for a removal. |
| `event_old` | New nullable `JSONField`: the snapshot the person last knew |
| `event_new` | New nullable `JSONField`: the snapshot after the change. Empty for a removal. |

- Snapshot: `{"title", "start_at", "end_at", "location"}`. Times are ISO text. `location` is the
  object that `serialize_location_for_audit()` writes. A removal leaves `location` out (FR-27).
- Add a check constraint: `actor` is empty exactly when the kind is one of the two event kinds.
- Every new column is nullable, so the previous release can still write its own kinds. It ignores
  the new kinds, because its selector lists the kinds it shows.
- **Known limit during a release or after a rollback:** the previous release does not know the new
  foreign key, so deleting an event that has notifications fails there with a database error. Nothing
  is lost. The bookmarks table has the same limit.

### 7.2 Who calls whom

`events` may import `notifications`, never the other way round, as with `quizzes`. The notification
selector reaches bookmarks through the reverse relation (`user.event_bookmarks`).

```text
event_update()  ──┐
EventAdmin.save ──┴─► event_change_announce() ──► event_change_notify()
pre_delete signal ──► event_removal_announce() ─► event_removal_notify()
                      (apps/events/announcements.py)  (apps/notifications/services.py)
```

### 7.3 Changes

New `backend/apps/events/announcements.py`:

- `event_snapshot(*, event)` returns the snapshot.
- `event_change_announce(*, event_id, old, actor)` reads the event again, builds the new snapshot,
  and stops if nothing differs (FR-2) or if both had ended (FR-5). Otherwise it calls
  `event_change_notify` for the bookmark holders without the actor.

Both callers do this in **one transaction**:

1. Load the event with `select_for_update()` and take the old snapshot. The object in memory can be
   out of date when two people edit at once.
2. Save, and in `event_update()` write the audit entries.
3. Call `event_change_announce`.

- In `event_update()`, do it inside the existing `transaction.atomic()`, and only if `audit_changes`
  is not empty.
- In `EventAdmin`, override `save_model` for `change=True`. The admin already runs in a transaction.
  Do **not** use a `post_save` signal: seeds and cover uploads would trigger it.

`event_change_notify(*, recipient_ids, event, old, new)` in `backend/apps/notifications/services.py`:

1. Lock the **unread** `event_changed` rows of this event with `select_for_update()`, and remember
   each recipient's `event_old`.
2. Delete those rows.
3. For each recipient, use the remembered `event_old`, or else `old`. Skip the recipient if it equals
   `new` (FR-8).
4. `bulk_create` the rest with `batch_size=500`.

**Delete and create again. Never update a row in place.** `POST /notifications/read/` marks every ID
up to the newest one shown. A changed row with its old, low ID would be marked as read before the
person has seen the change (FR-10). A new row gets a higher ID.

Do not use `notification_create()`: its 24-hour rule would swallow the second change of a day, and it
needs an actor and a recipient with a profile page.

This runs in the request, not in Celery. It takes a few queries whatever the number of bookmarks, plus
one insert for every 500 people, and the news cannot be lost or sent for an edit that failed.

### 7.4 Removals

Events are often deleted by a cascade, so no service sees them all. Use a `pre_delete` signal on
`Event` in new `backend/apps/events/signals.py`, connected in `EventsConfig.ready()` as
`apps/legal/apps.py` does. Django sends it for cascades and admin bulk deletes too, **before** any
row is gone.

1. In the signal: stop if the event has ended. Read the bookmark holders' IDs, without the event's
   owner and its organization's owner, and take the snapshot without the location.
2. Create the notifications in `transaction.on_commit(..., robust=True)`, only for users who still
   exist.

**Why after the commit:** one deletion can remove an event and people who bookmarked it, such as when
staff delete two accounts at once. A notification created for a user who is being deleted breaks the
foreign key, and the whole deletion, including the nightly account purge, would fail. `robust=True`
gives FR-14.

### 7.5 Reading

- **Selector** `notification_list_for()`: move the `actor__in` condition and the `is_member` check to
  the four kinds about people. Add `event_changed` with `Exists(user.event_bookmarks.filter(event=OuterRef("event")))`,
  and `event_removed` without a condition. Add `event` to `select_related`. The bell uses the same
  selector, so FR-19 follows.
- **API** `GET /api/v1/notifications/`: `actor` can now be `null`, and there is a new field `event`,
  `null` for the four other kinds:

  ```json
  {
    "id": 91, "kind": "event_changed", "created_at": "…", "is_read": false, "actor": null,
    "event": {
      "id": 12, "category": "music", "changed": ["time", "place"],
      "old": {"title": "…", "start_at": "…", "end_at": "…", "place": {"type": "physical", "venue": null, "city": "Leeds", "country": "United Kingdom"}},
      "new": {"title": "…", "start_at": "…", "end_at": "…", "place": {"type": "physical", "venue": "The Shrine", "city": "Lagos", "country": "Nigeria"}}
    },
    "quiz_title": null, "invite_state": null, "game_code": null
  }
  ```

  `changed` holds `title`, `time` and `place`, in that order. For a removal, `id`, `category`, `new`
  and `old.place` are `null` and `changed` is empty.
- `changed` is worked out from the **full** stored location, because `place` leaves out the street and
  the link. If `place` is in `changed` but both places look the same, the page says "The address has
  changed." or "The link to join has changed."
- In `apis.py`, skip rows without an actor when building member summaries.

### 7.6 Admin delete pages (FR-26)

Django's delete page lists and counts related rows even when their model is not in the admin. Add one
mixin in `backend/apps/common/` that overrides `get_deleted_objects()` and takes "Event bookmark" and
"Notification" out of both the nested list and the counts. Use it in `EventAdmin`,
`OrganizationAdmin` and `CustomUserAdmin`. Keep `Notification.__str__` free of names.

### 7.7 Frontend

- `app/notifications/_lib/schemas.ts`: make the item a `z.discriminatedUnion('kind', …)` of news about
  people and news about events, so TypeScript knows when `actor` or `event` is there.
- `app/notifications/_components/EventNews.tsx` (new): the square, the text lines and the button.
  `NotificationRows.tsx` chooses it by kind and keeps the unread mark, the time and the focus rules.
- Reuse `formatEventTime` and `formatEventDay` from `app/events/_lib/format.ts`, `eventTopic` from
  `lib/topics.ts`, and `displayFontClass`.
- Update the texts in `app/notifications/page.tsx`, `app/account/events/page.tsx` and the
  `notifications` entry in `lib/share/pages.ts`.
- `app/styles/members.css`: only the square and the detail lines.
- The bell, `MarkRead`, the count route and the actions do not change. The count must still never
  refresh the login.

### 7.8 Tests

| Where | What |
| --- | --- |
| Announce a change | Each tracked field; untracked fields and equal values; the editor; ended events, and one moved to the future; an edit that fails leaves nothing |
| One unread | Two edits give one row with the first old and the last new facts; an edit undone deletes it; after reading, a second row; **edit after the page was loaded, then mark as read: still unread** |
| Admin | Saving the form notifies; delete one and delete selected; delete pages show no bookmarks or notifications |
| Removal | Direct, with a business, with an account purge; past events; **two users deleted together where one bookmarked the other's event**; a failure does not undo the deletion |
| Selector and API | Bookmark removed; staff see event news but nothing about people; list and count agree; no street, postcode or web address; the same number of queries for 1 and 20 rows |
| Existing kinds | The four old kinds behave as before |
| Frontend unit | Every line of FR-15, both "looks the same" cases, removal without a link, mixed list, no gold button |
| End to end | Bookmark an event, change it, see the bell and the row |

Use `django_capture_on_commit_callbacks(execute=True)` for removals.

### 7.9 Documentation to update

`backend/apps/notifications/docs/` and `backend/apps/events/docs/` (both files each),
`backend/docs/api/endpoints.md`, `openapi-internal.yaml`, `docs/architecture.md` (`events` may import
`notifications`), `docs/features.md`, `frontend/src/app/notifications/docs/`, the "Notifications"
recipe in `guide/RECIPES.md`, and `AGENTS.md`.

### 7.10 How to check the finished feature

1. `task test:backend`, `task lint:backend`, `task typecheck:backend`, and the frontend checks in
   `frontend/docs/setup.md`.
2. `task up` and `seed_dev`. As Amara, bookmark an upcoming event. In the admin, change its time, then
   its venue. Amara's bell shows 1, and one row has both changes.
3. Undo both edits before Amara looks: the row and the number are gone.
4. Open `/notifications`, change the title in the admin, and wait a minute: the bell shows 1 again.
5. Delete the event in the admin. The delete page mentions no bookmarks. Amara sees the removal.
6. Look at both themes, phone width, and keyboard only.

### 7.11 Found while planning

1. **The admin form can tidy a town's name.** Saving an old event that has no `place` looks the town up and may change its spelling, also when staff only edited the description. People are then told of a new place. Accepted: `places_link` has already linked nearly all events.
2. **SQLite ignores row locks.** Tests of two edits at once only run on PostgreSQL, by hand. CI skips them.
3. **The public API schema file must not change.** The generator also puts components of private endpoints in it. Only `openapi-internal.yaml` is kept.
4. **No command edits an event.** The browser test sends Python to `manage.py shell`.
5. **The frontend test helper for notifications is split** into news about people and news about events.

### 7.12 Decided while building

1. **One form of a stored location.** The two helpers that write it are in `events/locations.py`, for the audit and the snapshots.
2. **The reason in 7.4 does not hold with today's code.** Deleting two users together also works when the notifications are made inside the signal, because Django deletes notifications with one query after its signals. Waiting for the commit is still right: it does not depend on that order, and it gives FR-14.
3. **A removal locks the people it tells** until the rows are saved, so that no error names one of them.
4. **An editor with a bookmark loses their unread news** about an earlier change by somebody else, because the unread rows of the event are deleted and the editor gets no new one (FR-4). They have just seen the event.
5. **On a phone the button stands below the text.** Beside it, the lines had about 130 pixels.
6. **Error reports.** Sentry gets the local variables of code that fails, which could include the IDs of the people to tell. `backend/config/sentry.py` takes them out, also from errors of the events API, together with the values of SQL queries and of rows in PostgreSQL's error texts. Other reports keep their variables.

## 8. Success Metrics

There is no usage tracking, and none is added. Use totals from the database, never lists of people.

- In tests, every tracked change and removal of an upcoming event reaches every bookmark holder but
  those named in FR-4 and FR-11.
- At least half of the event notifications are read before the event starts. This is a first guess.
- No report of a bookmark being visible to someone else.
- Saving an event with 1,000 bookmarks takes less than one second.

## 9. Open Questions

One, which does not block building: the product owner has to approve the Privacy Policy text in FR-28,
and it has to be published in the CMS **before release**.
