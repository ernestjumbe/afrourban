# Address Search, Event Form and Local Times Design

**Feature directory**: `docs/features/address-search/`
**Status**: Built, not released. Address search is off until the [launch list](launch.md) is done. See the [task list](tasks.md).
**Last Updated**: 2026-12-28
**Scope**: `backend/apps/places/`, `backend/apps/events/`, `backend/apps/organizations/`, small changes in
`backend/apps/notifications/`, and the frontend event, account, search and share code

## 1. Introduction / Overview

**Context.** Addresses are typed by hand. A business has one free-text address box. An event has separate
address fields, but the site has no page to create or edit an event: that needs the API or Django admin.
People who host often use the same venue, and must enter it again each time.

This feature adds address search with [Geoapify](https://www.geoapify.com/), offers addresses the account
has used before, and adds pages to create and edit events. Because people will now enter event times on the
site, it also replaces UTC with the local time of each event.

### Decisions made with the product owner (2026-12-28)

| Question | Decision |
| --- | --- |
| Address source | Geoapify first, whenever possible. Entering an address by hand always works. |
| Event form | Included: pages to create and edit events. |
| Which addresses are offered again | Those of every event the account owns, personal or under its businesses, and the addresses of those businesses. |
| Event times | Local time everywhere: form, event pages, lists, search, notifications and share images. |

### Choices made in this design (say so if you disagree)

| Topic | Choice |
| --- | --- |
| Previous addresses | Read from the account's events and businesses. There is no separate table, so nothing extra has to be kept in step or deleted with the account. An address goes when the last event or business using it goes. |
| Towns | Still come only from our own list, because search depends on it. Geoapify's town is matched to that list. |
| Town not in our list | The nearest listed town in the same country, within 50 km, is filled in. The person can change it. |
| Time zone of an event at a place | That of its town, from GeoNames. It does not depend on Geoapify. |
| Time zone of an online event | Chosen in the form. The browser's zone is filled in first. |
| Postcode and state | Become optional for events. Many countries do not use postcodes, and the app must work in every country. |
| Where the new pages are | `/account/hosting`. `/account/events` is already the page for saved (bookmarked) events. |
| Geoapify plan | Start on the free plan, with an account that belongs to AfroUrban only. |

### Terms

| Term | Meaning |
| --- | --- |
| Suggestion | One address Geoapify found for the typed text. |
| Previous address | An address the account already used for an event or business. |
| Town | A `Place` row from the standard list in `apps/places`. |
| Local time | The time on a clock where the event is. |

## 2. Goals

1. A member can fill in a full address by typing part of it and choosing a suggestion.
2. A member can reuse a previous address in two actions: open the field, choose it.
3. A member can create and edit an event without the API or Django admin.
4. Every page shows an event's time as the clock at the event shows it.
5. When Geoapify is off, slow or over its limit, both forms still work by hand.
6. The browser never contacts Geoapify and never sees the key.
7. Every saved physical event still has a town from the standard list.

## 3. User Stories

- As an organizer, I want to type "12 Mare" and choose the address, so that I do not type every part.
- As an organizer, I want to choose the venue I used last month, so that I do not look it up again.
- As a business owner, I want to use my own address for an event at my venue.
- As an organizer in a small town, I want to enter an address Geoapify does not know.
- As an organizer in Lagos, I want to enter 18:00 and have everybody see 18:00.
- As a member, I want a search for Saturday to find events that are on Saturday where they take place.

## 4. Functional Requirements

Requirement numbers are stable. Tasks and tests should refer to them.

### 4.1 Address search

- **FR-1** The event and business forms must have a **Find the address** field above the address fields.
- **FR-2** From 3 characters, and after a pause of 300 ms, it must show at most 5 suggestions.
- **FR-3** Suggestions must include streets, buildings and named venues, in every country. Results that are
  only a town, region or country are left out: the town field covers those.
- **FR-4** Choosing a suggestion must fill in venue, street, postcode, state and town. Every field must stay
  visible and editable.
- **FR-5** The town must be matched in this order, always inside the suggestion's country:
  1. the one listed town with that name;
  2. if several have it, the one nearest to the address;
  3. the nearest listed town within 50 km. The form then says "We picked the nearest town in our list.";
  4. otherwise the town stays empty and the person chooses it.
- **FR-6** The coordinates must be saved with the address. If the address is changed afterwards without new
  coordinates, the saved ones must be removed.
- **FR-7** When search is not available, the form must say "Address search is not available right now. Enter the
  address below." and must work by hand. When nothing is found it must say so in the same place.
- **FR-8** The field must show "Powered by Geoapify" and "© OpenStreetMap", with links. The footer
  must credit OpenStreetMap beside GeoNames, because saved addresses appear on other pages.

### 4.2 Previous addresses

- **FR-9** When the empty address field on an **event** form gets focus, it must list at most 10 previous
  addresses under "Used before", most recently used first. Typing must filter them by any word, above the
  Geoapify suggestions.
- **FR-10** The list must cover personal events, events of businesses the account owns, and those businesses.
  Online events and online-only businesses are left out.
- **FR-11** The same address must appear once. Two are the same when venue, street, postcode and town are
  equal, ignoring letter case and extra spaces.
- **FR-12** An account must only ever get its own addresses. Staff get no more than anyone else.
- **FR-13** Choosing one must fill in every address field, including the coordinates, and must not call Geoapify.
- **FR-14** Previous addresses must keep working when Geoapify does not.
- **FR-15** The business form has address search but does not list previous addresses.

### 4.3 Event pages

- **FR-16** `/account/hosting` must list the account's events, personal and of its businesses, in the parts
  **Coming up** and **Past**, with a **Create event** button and an **Edit** link for each. The account menu
  must get a **Hosting** link. `/events` must get a "Create event" link.
- **FR-17** `/account/hosting/new` must have these fields: host (yourself or one of your businesses; hidden when
  there is no business), title, description, category, at a place or online, the address or web link, time zone
  (online only), start, end and tickets link (optional).
- **FR-18** After creating, the edit page must open so that a cover image can be added, as for businesses.
- **FR-19** `/account/hosting/[eventId]/edit` must change every field except the host, and add, replace or
  remove the cover. Only the owner may open it, even when the visitor is staff.
- **FR-20** An event's own page must show its owner an **Edit event** link.
- **FR-21** Errors must stand under their field, and what was entered must still be there.
- **FR-22** Changing the time, place or title tells people who bookmarked the event, as it does now. Changing
  only coordinates must tell nobody and must not add an audit entry.

### 4.4 Local times

- **FR-23** Every event must have a time zone, stored as a name such as `Africa/Lagos`.
- **FR-24** An event at a place must take its town's time zone when it is saved. An online event must use the
  one that was sent, or `UTC` when none was.
- **FR-25** The form must take local date and time. Django turns them into the stored instant.
  - A time skipped when the clocks go forward must be refused: "This time does not exist on that day."
  - A time that occurs twice when the clocks go back means the first one.
- **FR-26** When the form moves an event to another time zone, the clock time stays as entered.
- **FR-27** Pages must show local time. An event at a place says "local time". An online event names its zone,
  such as "London time". An event in `UTC` says "UTC".
- **FR-28** This must cover every use of `formatEvent*` and `weaveWeeks`: event pages, lists, the week view,
  homepage, search, saved events, notifications and share images. The texts "Times are in UTC" and "Days are
  in UTC" must be replaced.
- **FR-29** A date search must compare with the event's local days. An event that ends at midnight is not on
  the next day.
- **FR-30** Whether an event has ended, and the order of lists, must still use the exact instant.
- **FR-31** A notification must show each time in the zone the event had at that moment. A notification saved
  before this feature shows UTC.
- **FR-32** Existing events keep their exact instant and get the zone of their town. This tells nobody.

### 4.5 Businesses

- **FR-33** A business must store its street and postcode separately. The form replaces the address box with
  **Street and number** and **Postcode (optional)**.
- **FR-34** `physical_address` must stay in the API and be built from street and postcode. A request that sends
  only `physical_address` must keep working, and clears the two new fields.
- **FR-35** For a business without a separate street, the edit form and the previous addresses use the lines of
  `physical_address` joined with commas, cut at 200 characters.
- **FR-36** As a previous address, a business uses its name as the venue.

### 4.6 Limits and privacy

- **FR-37** Only signed-in people may search. Each may make 30 address searches a minute.
- **FR-38** All accounts together may cause at most 2,800 Geoapify requests a day (UTC). Above that, search
  counts as not available. The number is a setting.
- **FR-39** The same search must be answered from the cache for 24 hours. The cache is shared, and its key must
  be a hash of the text.
- **FR-40** Geoapify gets the typed text and nothing about the person: no IP address, user ID or email address.
- **FR-41** Typed text, addresses and the key must not appear in our logs or in Sentry, including breadcrumbs
  and traces of the outgoing request.
- **FR-42** The privacy page must name Geoapify and what it receives **before** the feature is switched on.

## 5. Non-Goals (Out of Scope)

- Maps, distance search, or using the visitor's location.
- Deleting, cancelling, copying or repeating events, and drafts.
- Naming, editing or removing previous addresses.
- Offering previous addresses on the business form.
- Showing times in the reader's own zone.
- Adding coordinates to addresses saved before this feature.
- Address search in Django admin.
- Changing who may create events. The API already lets every signed-in user do so.

## 6. Design Considerations

- Follow the "Account page" recipe in `guide/RECIPES.md` and the form rules in `guide/COMPONENT_GUIDE.md`. Both
  themes must work, with one gold button for each form and no raw hex colours.
- `AddressPicker` follows the keyboard and screen reader behaviour of
  `account/organizations/_components/PlacePicker.tsx`: arrow keys, Enter, Tab and Escape, with nothing chosen
  unless the person chose it. "Used before" and "Suggestions" are labelled groups in one list.
- Move the shared combobox logic into a hook used by both pickers. Do not copy it.
- Use native `datetime-local` fields. Under them say "The time at the venue", or name the chosen zone.
- The host field reads "Yourself" and then the names of the businesses.
- Copy and examples must not suggest that the site covers one region.

## 7. Technical Considerations

### 7.1 How it fits together

```text
AddressPicker (browser)
  -> server action (Next.js)
     -> POST /api/v1/places/addresses/   -> cache -> daily limit -> Geoapify
     -> GET  /api/v1/events/addresses/   -> the account's events and businesses
EventForm -> server action -> POST or PATCH /api/v1/events/
```

### 7.2 Data changes

Every change adds a column, so the previous release keeps working during a blue/green release.

| Model | New fields |
| --- | --- |
| `Place` | `timezone` (text, may be blank), `latitude`, `longitude` (decimal 9,6, nullable) |
| `Event` | `timezone` (`db_default="UTC"`), `starts_on`, `ends_on` (dates, nullable, indexed), `latitude`, `longitude` (nullable) |
| `Organization` | `address_street` (200, nullable), `address_postcode` (32, nullable), `latitude`, `longitude` (nullable) |

- `starts_on` and `ends_on` are the event's first and last local day. They exist so that the date filter works
  the same in SQLite and PostgreSQL and does not break paging. Set them in `Event.save()`, and add them to
  `update_fields` in `event_update` when a time or zone changes. `ends_on` is the local day of `end_at` minus one
  microsecond.
- Latitude and longitude are both set or both empty (check constraint), and are checked against their ranges.
- `Event.clean()` and `validate_event_location` stop requiring state and postcode. State keeps its present
  fallback: the town's region, then its name.

### 7.3 Place data

- `places_build_data` also reads latitude, longitude and time zone. They are columns 5, 6 and 18 of
  `cities15000.txt` (indexes 4, 5 and 17). A developer runs it once and commits the new file and version.
- `places_load` saves them. Its version check makes the next release load the new file by itself.
- `PlaceAdmin` must ask for a time zone when staff add a town. A town without one counts as `UTC`.
- New selector `place_nearest(country_code, latitude, longitude, max_km=50)`: narrow by a latitude and longitude
  box in the database, then measure in Python. Allow for longitude 180.

### 7.4 Geoapify client

New module `backend/apps/places/geoapify.py`. It is the only code that knows Geoapify.

- `GET https://api-eu.geoapify.com/v1/geocode/autocomplete` with `text`, `format=json`, `lang=en`, `limit=10`.
  Ask for 10, because unsuitable results are removed before 5 are shown. The cost is one credit either way.
- Send the key in the `x-api-key` header, never in the address.
- Use `requests`. It is already in `poetry.lock` through another package, so add it to `pyproject.toml`.
  The timeouts are 3 seconds to connect and 6 to answer. Do not retry.
- Keep results whose `result_type` is `amenity`, `building` or `street`. Any field can be missing.
- `venue` is `name` for an amenity, otherwise empty. For the street, use "number street" or "street number",
  whichever appears in `formatted`, because the order differs by country.
- `country_code` is lower case; `Country.code` is upper case.
- A timeout, a 401, 429 or 5xx, or an unreadable answer raises one `AddressSearchUnavailable`. Log only its kind
  and the status.
- After a 401 or 429, set a cache key that pauses all requests for 5 minutes.
- Count requests with an atomic cache counter for each UTC day. Answers from the cache do not count.

| Setting | Meaning |
| --- | --- |
| `GEOAPIFY_API_KEY` | Optional. Without it, search is off and the forms work by hand. |
| `GEOAPIFY_DAILY_LIMIT` | Optional, default 2800. |

Add both to `infra/swarm/env/backend.keys` with `?`, and to `infra/env/.env.example`. The frontend must not get
the key. `config/sentry.py` must remove the query from breadcrumbs and spans to Geoapify, and local variables
from frames in `geoapify.py`.

### 7.5 API changes (all under `/api/v1/`)

| Endpoint | Change |
| --- | --- |
| `POST /places/addresses/` | New. Body `{"search": "12 Mare"}`, 3 to 200 characters. `POST` keeps typed addresses out of access logs. Scope `address_search`. |
| `GET /events/addresses/` | New. The caller's previous addresses. |
| `GET /events/mine/` | New. The caller's events, with `when` and paging like the other lists. Load them with `with_bookmarked`. |
| `POST /events/`, `PATCH /events/{id}/` | Accept `start_local` and `end_local` (`2027-01-10T18:00`) in place of `start_at` and `end_at`, `timezone` for online events, and `location.latitude` and `location.longitude`. |
| Event responses | Add `timezone`, also in the public summary. Add the town's `place` and the coordinates to `location` in the full response only. |
| `POST`, `PATCH /organizations/` | Accept `address_street`, `address_postcode`, `latitude`, `longitude`. The detail response returns them; the public one does not. |
| `GET /notifications/` | Event facts add `timezone`. |

Both address endpoints return the same shape:

```json
{
  "available": true,
  "results": [
    {
      "label": "12 Mare Street, London, E8 3RH, United Kingdom",
      "venue": null,
      "street": "12 Mare Street",
      "postcode": "E8 3RH",
      "state": "England",
      "place": {"id": 1, "name": "London", "region": "England", "country": "United Kingdom"},
      "place_is_nearest": false,
      "latitude": 51.5361,
      "longitude": -0.0573
    }
  ]
}
```

Rules:

- `available: false` comes with status 200 and no results. It is an expected state, not an error.
- Sending a time in both forms is a 400. `start_local` and `end_local` go together.
- Resolve the location first, then the zone, then the times, then check that the end is after the start.
- A PATCH that changes only the location keeps the exact instants. The form always sends the location and the
  local times together, which gives FR-26.
- Coordinates come from the browser, so treat them like any typed value. They are used only for the map link.

### 7.6 Previous addresses

New selector `event_address_list(user)` in `apps/events/selectors.py`:

1. Read the latest 200 physical events where the owner is the user, or the organization's owner is the user.
2. Read the user's organizations that are not online only and have a town.
3. Merge them by `updated_at`, latest first, remove duplicates (FR-11) and keep 10. When duplicates differ, use
   the first one that has coordinates.
4. Leave out addresses whose town staff have hidden, because saving them would fail.

The frontend loads the list with the page and filters it in the browser, so there is no request on each key.

### 7.7 Details to get right

- **Notifications:** add `timezone` to `event_snapshot`, but leave it out when two snapshots are compared in
  `event_change_announce` and `event_change_notify`. Otherwise old snapshots look changed. Read a missing one as
  `UTC`.
- **Coordinates** must stay out of `serialize_event_location`. That gives FR-22.
- **Rows without local days:** the date filter must use the present UTC rule when `starts_on` is null.
- **Filling in existing events:** new command `events_set_local_days`. It sets zone and local days without the
  event service, so that nobody is told. It can be run again safely. `infra/swarm/deploy.sh` and the local start
  script run it after `places_load`, because a migration runs before the time zones are loaded.
- **Week view:** `weaveWeeks` must place an event by its local day. Lists are sorted by instant, so weeks must be
  sorted by their Monday afterwards.
- **"Today" and "This weekend"** in search still start from the current UTC day, because the server does not
  know the reader's zone. Only the comparison changes.
- **Map link:** `mapUrl` uses the coordinates when there are any, otherwise the address text as now.
- **Seeds** should use local times and the new organization fields.
- **Django admin** shows times in UTC. Label them so, and show the event's zone and local days as read-only.
- **Rolling back:** the previous release refuses to edit an event without a postcode. It can still show it.

### 7.8 Files

- **Backend:** `places/{geoapify,models,selectors,serializers,apis,urls,admin}.py` and both commands;
  `events/{models,services,selectors,serializers,apis,urls,admin,announcements,seeds}.py`;
  `organizations/{models,services,serializers,admin,seeds}.py`; `notifications/{services,apis,serializers}.py`;
  `config/settings/base.py`; `config/sentry.py`; one migration for each changed app.
- **Frontend, new:** `src/app/account/hosting/` (list, `new`, `[eventId]/edit`, `actions.ts`, `_lib`,
  `_components/EventForm.tsx`) and `src/components/address/` (`AddressPicker`, shared hook, schemas). Move
  `PlacePicker` there, because two routes now use it.
- **Frontend, changed:** `events/_lib/{format,weeks,schemas,share}.ts`, `events/page.tsx`,
  `events/[eventId]/page.tsx`, `events/_components/EventRows.tsx`, `components/{home-events,search-fields,page-shell}.tsx`,
  `search/_components/ResultSections.tsx`, `notifications/_components/EventNews.tsx`, `account/_lib/sections.ts`,
  `account/organizations/_lib/schemas.ts`, `account/organizations/_components/OrganizationForm.tsx`.
- **Reuse:** `djangoGet`, `djangoSend`, `lib/forms/form-state.ts`, `lib/forms/image-file.ts`, the image controls
  in `OrganizationImages.tsx`, `ScopedRateThrottle`, `place_get_active`, `places_named`, `country_codes_named`.

### 7.9 Order of work

Each part can be released by itself.

1. **Local times:** place data, event zone and local days, every page that shows a time.
2. **Address search:** Geoapify client, endpoint, business fields and business form.
3. **Event pages:** previous addresses, list, create and edit.

The current branch has uncommitted Sentry work that also touches `config/sentry.py`. Finish and merge it first.

### 7.10 Tests

- **Never call Geoapify in tests.** Use saved sample answers and replace the client.
- **Backend:** each kind of result and missing fields; number before and after the street; the four town rules;
  no key, timeout, 401, 429 and the daily limit; cache use; nothing private in logs or Sentry; previous addresses
  of another account; duplicates; a hidden town; events without a postcode; skipped and repeated clock times;
  moving between zones; local-day filters at midnight and far from UTC; the command run twice; unchanged query
  counts; no notification for coordinates alone.
- **Frontend (Vitest):** the picker by keyboard, late answers, unavailable and empty states, editing after a
  choice, the event form, and time formatting in several zones.
- **Browser (Playwright):** create an event by hand, create a second one from a previous address, edit it, and
  check the time on its page. The backend runs without a key.

### 7.11 Documentation to update

`docs/features.md`, `docs/architecture.md`, the docs of the changed apps, `backend/docs/api/`,
`infra/docs/deployment.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` and `AGENTS.md`. Note in the
site-search and event-change-notifications designs that UTC days and times are replaced.

## 8. Success Metrics

- With a key, a full address is filled in after typing part of it and one choice.
- A second event at the same venue needs no typing in any address field.
- With no key, every form can still be completed.
- An event entered as 18:00 in Lagos shows 18:00 on every page, in its share image and in notifications.
- The network log of the browser shows no request to Geoapify.
- Backend tests, lint and type checks, frontend tests and `next build` pass.

## 9. Open Questions

The [launch list](launch.md) has the message to Geoapify, the proposed privacy text and the steps to switch on.

These do not stop the work, but need an answer before address search is switched on in production.

1. **May we keep results for good?** Geoapify's autocomplete page says results can be stored and cached. Its
   [terms](https://www.geoapify.com/terms-and-conditions/) (version 5) do not mention storage. Ask Geoapify to
   confirm in writing.
2. **Is the free plan allowed in production?** The [pricing page](https://www.geoapify.com/pricing/) says yes,
   with credit, up to 3,000 credits a day and 5 requests a second. The terms say "with some limitations" that they
   do not list. Ask in the same message. The next plan is $59 a month for 10,000 credits a day.
3. **Privacy text:** the product owner must approve the new wording and decide whether a data processing
   agreement with Geoapify is needed.

## 10. Changed or decided while building

Where this section differs from the sections above, this section holds.

**Found while planning**

- The event answer did not say who owns the event of a business. Full answers have `is_mine`: true for the owner
  of the event or its business, and never because someone is staff.
- `PlacePicker` kept its own state, so it had to take a new value from its parent. React also resets a form after
  a server action, so every field that an address fills in is controlled.
- The time zone of the browser is known only after the page has loaded.
- Only the public event summary changes in the public API schema.

**Times**

- `apps/common/timezones.py` is the one list of time zones, for places and events.
- An event at a place without a link to the standard list keeps its time zone.
- A new time zone alone keeps the exact moments of an online event, as a new place alone does for others.
- `places_link` ends with `events_set_local_days`, because it links towns without `save()`.
- An event that moves and keeps its clock time is told only as moved, not as having a new time.
- A time zone that Node.js does not know is shown in UTC, so that one event cannot break a page.
- Saving the event form sends no times when neither they nor the zone changed. A time that occurs twice when the
  clocks go back would otherwise move by an hour.

**Address search**

- Sentry SDK 3 has no `before_send_transaction`, so traces are filtered in `before_send_span`. Outgoing requests
  to all outside services get no Sentry trace headers.
- Redirects from Geoapify are not followed, because the key would go along.
- Real answers took up to 4 seconds, so the first limit of 3 seconds was too short.
- The house number stands where it first stands beside the street in `formatted`. Districts can repeat the name.
- The label of a suggestion has the real town, also when the filled-in town is only the nearest one.
- A result with neither a street nor a venue is left out.
- A single suggestion is not marked by itself, and Enter in the field never sends the form.
- The credits stand between the label and the field. The list never covers them, and Tab goes from the field to
  what it fills in. "© OpenStreetMap" is short enough for one line on a phone, and the guideline of the
  OpenStreetMap Foundation accepts it. The footer has the longer form.
- A business has no venue field, so a building without a street puts its name in the street field.
- On the event form, a venue typed by hand stays when the chosen address has none. Changing the venue keeps the
  coordinates.

- "Used before" has at most 5 addresses, not 10, and leaves out events with neither a venue nor a street: on a
  phone the longer list covered the whole form.
- After half a second without an answer the field says "Searching…". After a choice it shows that the address
  is filled in below, until the person types again.

**Event pages**

- When the businesses cannot all be loaded, the form says so, because the host is final.
- The form sends the saved state or region back, although it does not show it. An older event could otherwise
  count as moved.
- The error of every field shows at once, also those that compare two fields. The business form does the same.
- Both forms are long, so the message stands just above the button. After an error the first wrong field gets the
  focus, and otherwise the button gets it back.
- The event form has three groups: what, where and when. The times name the clock: "Local time in Lagos."
- When neither list of events can be loaded, the page says so once.
- In the week view an online event says whose time it is: "20:00 New York time".
- The hosting list says when, where, what kind of event it is and who hosts it.
- Both forms share `AddressFields`, and both lists of events in the account area share `EventLists`.

**Known limits**

- The frontend and backend must be released together. The new pages need `timezone` and `is_mine` from Django.
- After a rollback, the previous release changes only `physical_address`, so street and postcode of a business that
  is edited there stay behind.
- When its owner saves a business with an old address of more than 200 characters, the rest is cut.
- One 429 from Geoapify pauses the search for everyone for 5 minutes.

## Verification

1. Run `task test:backend`, `task lint:backend` and `task typecheck:backend`.
2. In `frontend/`, run `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` and `npm run test:e2e`.
3. Run `task up` with a development key and check:
   - addresses in at least four countries, one of them without postcodes and one in a village;
   - a venue found by name;
   - a previous address from a personal event, a business event and a business;
   - both forms with only a keyboard, in both themes and at phone width;
   - both forms again without a key.
4. Create events in Lagos, Leeds and Los Angeles and an online one. Compare the time on every page in FR-28.
5. Move a bookmarked event and check the notification. Change only its coordinates and check there is none.
6. Run the date filters and `events_set_local_days` once against PostgreSQL, because the tests use SQLite.
