# Site Search — Design Document

Last Updated: 2026-12-25

Status: implemented on 2026-12-25. See the [task list](tasks.md).

> **Changed on 2026-12-28:** dates no longer mean UTC days. A date search compares with the days where each event is, and pages show local times. See [address search, event form and local times](../address-search/design.md).

## Context

The search button in the header opens a dialog that says "Search does not cover the site yet" (`frontend/src/components/search-modal.tsx`). There is no search page. Members can narrow `/events` by topic and place and search `/businesses` by word, but they cannot ask "what is on in Leeds this weekend?" across the site.

## 1. Introduction / Overview

Make the header search work, and add a results page at `/search`. Members can search by words, by town, city or country, and by date, and narrow the results to events, businesses or quizzes.

### Decisions made with the product owner (2026-12-25)

| Topic | Decision |
|---|---|
| Business location | Add a town or city and its country to businesses. Until an owner fills it in, match the address text. |
| Place names | Use a standard list: GeoNames cities with over 15,000 people (and capitals), stored in our own database. Other spellings of a place find it too. |
| Town not in the list | Pick the nearest one in the list. The address still shows the real place. Staff can add missing towns. |
| Dates | Shortcuts plus own from and to dates. Events only. |
| Types without a place or date | Leave them out of the results and say why. |
| Access | Signed-in members only, like the existing lists. |
| Businesses with no town | Prompt their owners to add it. The site is not live yet, so this mainly covers test data and businesses added through the API or Django admin. |

## 2. Goals

1. A member can find events and businesses in a named town, city or country, in any part of the world.
2. A member can find events in a date range.
3. A member can see all matching content on one page and narrow it to one content type.
4. A search can be bookmarked and shared, because all of it is in the page address.
5. "København", "Kobenhavn" and "Copenhagen" all find the same place.
6. The browser never calls Django directly.

## 3. User Stories

- As a member, I want to search for "Leeds" as a place so I see events and businesses there.
- As a member, I want to choose "This weekend" so I only see events I can go to then.
- As a member, I want to search for "jollof" and see matching events, businesses and quizzes together.
- As a member, I want to show only businesses so I can ignore everything else.
- As a business owner, I want to pick my town so people nearby can find me.
- As a signed-out visitor who opens a shared search link, I want to return to that search after I log in.

## 4. Functional Requirements

### Search dialog (header)

1. The dialog must have three fields: **Search for** (first called "Words"), **Town, city or country**, and **When**. It must have one gold **Search** button.
2. Submitting must open `/search` with the chosen values and close the dialog.
3. Submitting with every field empty must open `/search` with its empty form. It must not show an error.
4. The "does not cover the site yet" text must be removed.

### Page address

5. `/search` must read these values. An invalid value counts as not set.

| Name | Values | Example |
|---|---|---|
| `q` | Words, trimmed, at most 100 characters | `jollof` |
| `place` | Town, city or country, or both separated by a comma; at most 200 characters | `Leeds, United Kingdom` |
| `date` | `today`, `weekend`, `7-days`, `30-days`, `custom` | `weekend` |
| `from`, `to` | `YYYY-MM-DD`. Used only when `date=custom`. Either may be empty. | `2027-01-10` |
| `type` | `events`, `businesses`, `quizzes`. Not set means all. | `events` |
| `page` | Positive whole number. Used only when one type is shown. | `2` |

### Matching words

6. Every word must match, in any order and any letter case. The words "&", "and", "in", "of" and "the" are skipped, and at most 10 words are used, as the business search does now.
7. A word matches when it is found in:
   - **Events:** title, description, host organization name, category label, venue, city or country.
   - **Businesses:** what the current search covers (name, description, address, type and kind), plus city and country.
   - **Quizzes:** title or a tag name. Only published quizzes are shown.

### Matching a place

8. The typed place must be looked up in the standard list by its standard name or any other known name. Letter case and accents are ignored. The whole name must match: "London" must not match "Londonderry".
   - One part, such as "Leeds" or "Ghana", can be a town or a country. If it is both, such as "Singapore", both count.
   - Two parts, such as "London, Canada", are a town and its country.
   - When several towns share the name, all of them count.
   - A standard name wins over other names. GeoNames also lists "Bristol" as another name of three US towns, so other names are used only when no place has the typed text as its standard name.
9. A business with no town saved, and that is not online only, must instead match when every typed part is found as whole words in its address. This is less exact: "Bristol" can match "Bristol Road, Birmingham", and other spellings are not tried.
10. The place "online" must match online events and online-only businesses.
11. The place field on `/search` must suggest "Online" and the standard names of towns and countries that have upcoming events or businesses. Members can also type any other place.
12. When the place is not in the standard list, the page must say "We do not know a place called “…”. Check the spelling, or try the nearest larger town." beside the form and must not run the search.

### Matching a date

13. An event matches when any part of it falls inside the range. An event from Friday to Sunday matches a search for Saturday.
14. Both end dates are included. Days are UTC days, as everywhere else on the site, and the page must say so.
15. The shortcuts mean:
    - **Today:** the current day.
    - **This weekend:** the coming Saturday and Sunday. On a Saturday it is that day and the next; on a Sunday it is that day only.
    - **Next 7 days / Next 30 days:** today and the following 6 / 29 days.
16. When the "to" date is before the "from" date, the page must show "The end date is before the start date." beside the form and must not run the search.
17. Search covers only events that have not ended. A range entirely in the past finds nothing, and the empty message must say that ended events are not included.

### Results page

18. The search form must be at the top of `/search`, filled in with the current search, with a "Clear search" link when anything is set.
19. With no words, place or date, the page must show the form and links to `/events`, `/businesses` and `/quizzes`, and run no search. This also applies when only `type` is set.
20. Below the form, a content type filter must offer **All**, **Events**, **Businesses** and **Quizzes**, each with its number of results. Each is a link that keeps the rest of the search and goes back to page 1.
21. **All** must show a section for each type that has results, in the order events, businesses, quizzes. Each shows at most 4 items and, when there are more, a link such as "See all 12 events".
22. **One type** must show every result of that type, 20 to a page, with previous and next links that keep the search.
23. Events are listed soonest first, businesses by name, and quizzes newest first.
24. When a place is set, quizzes must be left out: "Quizzes have no place, so they are not shown."
25. When a date is set, businesses and quizzes must be left out: "Only events have a date, so businesses and quizzes are not shown." This replaces the line in requirement 24 when both are set.
26. A type that is left out must not appear in the filter. If the address asks for it, the page shows the types that can match, with the explanation. When only events can match, the page shows the full events list and no type filter.
27. When nothing matches, the page must repeat what was searched for, suggest removing a filter, and keep the form visible.
28. When one type fails to load, its section must show the error and the other sections must still show.

### Access

29. Signed-out visitors must see `ListSignIn`. After login they return to the same search.
30. `/search` must not be indexed by search engines.

### Town and country for businesses

31. `Organization` must get an optional link to a place in the standard list.
32. The create and edit form must have a **Town or city** field that finds places as the owner types. Each choice shows town, region and country, so places with the same name can be told apart. The hint is "Used to find you in search. If yours is not listed, pick the nearest one." The owner must pick from the list, unless the business is online only.
33. The API must accept requests without a place, reject a place that does not exist, and clear it when the business is online only.
34. Existing businesses keep working with no place.
35. An owner whose business is not online only and has no place must see a prompt: "Add your town or city so people nearby can find you." It links to the edit form. Show it beside that business on `/account/organizations` and on the business's own page. Only the owner sees it, and it goes away once a place is saved.

### Standard place names

36. The database must hold every country, and the GeoNames cities with over 15,000 people plus capitals, with their other names.
37. City districts must not be imported. GeoNames lists some as towns, such as Islington and Brooklyn, so London and New York City need their own rule. A business in Brixton picks London, and a search for London finds it.
38. Countries must also be found by their two-letter and three-letter codes and by common other names, such as "UK", "USA" and "Holland".
39. Events at a physical place must use the same list. When an event is saved, its city and country are looked up and stored under their standard names. If the town is not in the list, the API must answer 400 and say to use the nearest listed town. The venue and street keep the exact address.
40. When a name fits several towns in the same country, the event API must use the state to choose, and otherwise answer 400 asking for a `place_id`.
41. Staff must be able to add a place, and add other names to a place or country, in Django admin. Loading a newer list must not change or remove what staff added.
42. The footer must credit GeoNames, with links to geonames.org and the CC BY 4.0 licence. The licence requires this.

## 5. Non-Goals (Out of Scope)

- Distance search ("within 10 km"), maps, or using the visitor's location.
- Results while typing, spelling correction, relevance ranking, or saved searches.
- Place names shown in the reader's own language. The site shows one standard name for each place.
- Searching by region, postcode or city district.
- Updating the place list automatically. A developer refreshes it when needed.
- Filling in the town automatically from old business addresses.
- Search for signed-out visitors, for past events, or for members and legal pages.
- Adding date or place filters to the existing `/events` and `/businesses` pages.

## 6. Design Considerations

- Follow the List page recipe in `guide/RECIPES.md` and the "Two looms" design system. Both themes must work, and components use no raw hex colours.
- Use the `list-filters` form style. The Search button is the one gold button on the page.
- Show the from and to fields only when "Choose dates" is selected. Do this in CSS with `:has()`, so the form needs no browser code and works before JavaScript loads.
- The type filter is the "filter chips" item that `guide/COMPONENT_GUIDE.md` lists as designed but not built. Make it a `nav` labelled "Content type", mark the current link with `aria-current="page"`, and document it in the guide.
- In mixed lists a pattern means a quiz. So on **All**, events and businesses use plain `rows` with a topic mark, and only quizzes use `QuizBlocks` with its `title`.
- With one type chosen, reuse that type's own view: `WeekLoom`, `KindRows` or `QuizBlocks`.
- Copy and examples must not suggest that the site covers one region.

## 7. Technical Considerations

### Approach

Extend the three existing list endpoints and let the Next.js server call them in parallel. Each already has its own permissions, serializer, paging and `count`, so a combined search endpoint would repeat them. Use ordinary Django filters: production runs PostgreSQL but the tests run SQLite, so PostgreSQL-only search would go untested.

### API changes (all additions, all under `/api/v1/`)

| Endpoint | Change |
|---|---|
| `GET /events/` | New `search`, `place`, `date_from`, `date_to`. Returns 400 when `date_to` is before `date_from`. Both lists return 400 on `place` for an unknown name. |
| `GET /organizations/` | New `place`; `search` also covers town and country names. |
| `GET /organizations/places/` | New. Lists the towns that have businesses, in the same shape as `/events/places/`. |
| `GET /places/?search=` | New, signed-in only. At most 10 places whose name starts with the text, largest first: id, name, region and country. Used by the business form. |
| `GET /quizzes/` | `search` matches every word against title and tag names, not just the title as one phrase. |
| `POST /organizations/`, `PATCH /organizations/{id}/` | Accept `place_id`. |
| `POST /events/`, `PATCH /events/{id}/` | Look up city and country in the standard list; accept an optional `location.place_id`. |
| Organization list and detail responses | Include `place` (id, name, region, country) or null. The public summary does not change. |

The existing `country` and `city` filters on `/events/` stay, because `/events` uses them. The admin quiz list shares `quiz_list`, so its search widens in the same way.

### Standard place list

New Django app `backend/apps/places/`, in the usual HackSoft layout:

- `Country`: two-letter code (primary key), three-letter code, name.
- `Place`: GeoNames id (empty for places staff add), name, region, country, population, `is_active`.
- `PlaceName`: a name for one place **or** one country, with an indexed `key`. The standard name gets a row too, so a lookup reads one table.
- `normalize_place_name()` makes the `key`: lower case, no accents, single spaces. Do this in Python, for both stored and typed names, so SQLite and PostgreSQL behave the same.
- `places_resolve(text)` is the only place that turns typed text into towns and countries. The list filters and the event service all use it.

Loading the data:

- `places_build_data` (run by a developer) downloads `cities15000.zip`, `countryInfo.txt` and `admin1CodesASCII.txt` from GeoNames and writes one compressed file to `backend/apps/places/data/`, which is committed. It drops districts and places that no longer exist (feature codes `PPLX`, `PPLH`, `PPLQ`, `PPLW`), and every other place inside Greater London and the five New York City counties. The extra country names are a short list in the same folder.
- `places_load` reads that file into the database. It can be run again safely: it matches on GeoNames id, does nothing when the version is unchanged, and marks removed places inactive instead of deleting them.
- `infra/swarm/deploy.sh` runs `places_load` right after `migrate` in the release job, so a release never depends on GeoNames being reachable. `seed_dev` and the local start script `backend/docker/start` run it too.
- Django admin does not use the event service, so its event form must do the same place lookup.
- `places_link` links events saved before this feature, and lists those it could not match so staff can fix them.

The source has about 34,300 rows. About 31,800 remain after the feature codes are dropped, with about 330,000 names, and compress to about 2.5 MB (checked 2026-12-25). Load them in batches.

### Backend files

- `backend/apps/common/search.py` (new; a plain module, no models or app config): `search_words()`, moved from `_search_filter` in `organizations/selectors.py`.
- `events/selectors.py`, `serializers.py`, `apis.py`: new filters on `event_list`. The date filter is `start_at < day after date_to` and `end_at > start of date_from`. It is added to the existing "has not ended" rule.
- `events/models.py`, `services.py` and a new migration: a nullable link to `Place`. `validate_event_location` does the lookup and writes the standard names to `location_city` and `location_country`, so the filters on `/events` keep working and also get clean names.
- `organizations/models.py` and a new migration: a nullable link to `Place` (`PROTECT`). Nullable links are safe for blue/green releases because the previous release ignores them.
- `organizations/selectors.py`, `services.py`, `serializers.py`, `apis.py`, `urls.py`, `admin.py`, `seeds.py`: the link, place filter and places list. Clear the link for online-only businesses, next to `validate_presence_mode`.
- `quizzes/selectors.py`: match tags with an `Exists` subquery. A plain join would repeat quizzes and distort `active_question_count`.

For the address fallback, escape the typed place with `re.escape` and use `iregex` with explicit separators, such as `(^|[\s,;])leeds($|[\s,;])`. Do not use `\b`: it means something else in PostgreSQL.

### Frontend files

- `frontend/src/app/search/page.tsx`: server component that reads the address, calls Django and renders the results.
- `frontend/src/app/search/_lib/params.ts`: parse the address, turn shortcuts into dates (pass in "now" so it can be tested), and build each API query and link.
- `frontend/src/app/search/_components/`: `SearchForm`, `TypeFilter`, `ResultSections`.
- `frontend/src/components/search-modal.tsx`: a `next/form` that goes to `/search`. Close the dialog on submit, because the header stays mounted between pages. It has no place suggestions, so opening it makes no request.
- `frontend/src/app/account/organizations/_lib/schemas.ts` and `_components/OrganizationForm.tsx`: the town field.
- `frontend/src/app/account/organizations/_components/PlacePicker.tsx`: a client component that calls a server action as the owner types, waits briefly between key presses, and submits the chosen `place_id`. Follow the ARIA combobox pattern: arrow keys, Enter, Escape, and a spoken result count.
- `frontend/src/components/page-shell.tsx`: the GeoNames credit in the footer.
- `frontend/src/app/account/organizations/page.tsx` and `frontend/src/app/businesses/[businessId]/page.tsx`: the owner's prompt. Reuse `isOrganizationOwner`.

Reuse `djangoGet`, `readAccessToken`, `ListPage`, `ListSignIn`, `EmptyPage`, `FormMessage`, `parsePage`, `pageHref`, and the event, organization and quiz list schemas.

Details to get right:

- Always make one request for each type that can match. Ask for 4 items on **All**; with one type chosen, ask for 20 of that type and 1 of the others, which is enough for their counts.
- Merge the two places lists on the server and remove duplicates. If they fail to load, the form still works without suggestions.
- `ListSignIn` gets the full address, including the search. The proxy header `x-afrourban-pathname` holds only the path, so a session rejected by Django partway through would lose the search. Add the query in a separate header and use it in `currentPathname()`.
- `KindRows` and `WeekLoom` have their own headings. Check that heading levels stay in order on `/search`.

### Tests

- **Backend (pytest):** each filter alone and combined; whole-name places; other spellings, accents and shared town names; unknown places; the address fallback; "online"; events that cross the edge of a range; reversed dates; events saved with a known, unknown and ambiguous town; loading the list twice and keeping staff changes; no duplicate quizzes; query counts that do not grow; authentication on the new endpoint; API docs.
- **Frontend (Vitest):** parsing and bad values; every shortcut, including Saturday, Sunday and the turn of the year; links that keep the search; types that are left out; empty, error and signed-out states; the organization form and place picker, including keyboard use; the prompt, shown to the owner only and gone once a place is saved.
- **Browser (Playwright):** replace the "nothing to find yet" test in `homepage.spec.ts`; search from the dialog; narrow by type; signed-out search, login and return.
- Tests use a small set of places from a factory, not the full list. Existing event tests need those places too, because an event's town must now be in the list.
- SQLite ignores letter case only for unaccented letters. This affects word search, not place search.

### Documentation to update

`docs/features.md` (also correct its claim that there is no event list API), `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md`, `backend/docs/api/`, new docs for the places app, the events, organizations and quizzes app docs, `infra/docs/deployment.md`, `frontend/src/app/docs/`, and `AGENTS.md`.

### Decisions made while building

- **Ranking in the town field:** a town whose whole standard name was typed comes first, then a whole other name, then standard names that start with the text, then the rest. Without this, "manch" listed Richmond, Virginia second.
- **Commas narrow the search:** "accra, gh" finds towns called Accra in a region or country that starts with "gh".
- **Countries and towns with the same name:** a country name longer than two letters wins over other names of towns. A two-letter text such as "LA" matches both.
- **Names staff add** may repeat a GeoNames name, so the unique rule includes `is_custom`.
- **Address shown for a business:** the town is added when the address does not name it.
- **The prompt for a town** stays off when Django does not send `place` at all, as during a release.
- **One set of fields:** the dialog and the results page share `SearchFields`. The from and to dates show only for "Choose dates".
- **Letter case:** the word search uses the database's own rules. SQLite, used in tests, ignores case only for unaccented letters; PostgreSQL has no such limit.

### After the first release

`places_load` runs by itself on every release. Run `manage.py places_link` once in every environment that already has events. It links them to the standard list and names those it could not match.

## 8. Success Metrics

- With the development seed data, a search for the place "Leeds" returns every upcoming Leeds event and Leeds business, and nothing from another city.
- "København", "kobenhavn" and "Copenhagen" return the same results.
- A date search returns only events that overlap the range.
- Every search can be reproduced by opening its address in a new tab.
- No request goes from the browser to Django.
- Backend tests, lint and type checks, frontend tests and `next build` pass.

## 9. Open Questions

None.

### Resolved

- **Is a list of standard place names needed?** Yes (2026-12-25). See requirements 36 to 42.
- **Should owners of existing businesses be prompted to add their town?** Yes (2026-12-25). See requirement 35.

## Verification

1. Run `task test:backend`, `task lint:backend` and `task typecheck:backend`.
2. In `frontend/`, run `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` and `npm run test:e2e`.
3. Run `task up`, load the seed data with `manage.py seed_dev`, and sign in. Then check:
   - The place "Leeds" shows events and businesses, and explains why quizzes are missing.
   - "Next 7 days" shows only events.
   - "jollof" shows a section for each type that matches.
   - The type filter, paging, Back button and a copied address all keep the search.
   - "UK" and "United Kingdom" give the same results, and a made-up town gives the "We do not know a place" message.
   - The town field on the business form finds "København" and works with only a keyboard.
   - A business with no town prompts its owner, and nobody else, to add it.
   - A signed-out visitor returns to the same search after login.
4. Check `/search` and the dialog in both themes, at phone width, and with only a keyboard.
5. Run the address fallback and place search once against PostgreSQL, because the automated tests use SQLite.
