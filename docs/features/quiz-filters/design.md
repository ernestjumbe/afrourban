# Quiz Filters and Tags: Design Document

Last Updated: 2026-12-29

Status: built on `feat/quiz-filters` on 2026-12-29, not released. See [the tasks](tasks.md) and, for staff, [how to tag a quiz](tagging.md).

## Context

Members see quizzes at `/quizzes` as one list, newest first. They cannot narrow it. Django can already filter quizzes by tag, difficulty and words, but the page sends only the page number.

Tags are also too simple to filter with. A tag has only a name, so nothing says that "Music" is a topic and "Ghana" is a country. Quizzes are the only feature open at launch, so finding a good one matters now.

## 1. Introduction / Overview

Add filters to `/quizzes`, and give every quiz tags that say what it is about: topic, place, time period and anything else. The goal is that a member finds a quiz they want to play without paging through the whole list.

### Decisions made with the product owner (2026-12-29)

| Subject | Decision |
|---|---|
| Filters | Words, topic, place, difficulty, length, time period, and "not played yet". |
| Place | Countries from the standard list, plus regions such as West Africa. A region finds quizzes about any country in it. |
| Topics | A list that staff manage. Each topic has one of the four topic colours, or none. |
| Required tags | Every published quiz has a topic. "General" is a topic for general knowledge, and is set when staff choose no topic. |
| Other tags | Free tags such as "Football", shown on the quiz page as links to similar quizzes. |

## 2. Goals

1. A member can combine any of the filters and see only quizzes that match all of them.
2. Every published quiz has at least one topic.
3. A place is always chosen from the standard list, so one country never has two spellings.
4. Staff can add topics, periods and other tags without a code change.
5. A filtered list can be bookmarked and shared, because the filters are in the page address.

## 3. User Stories

- As a member, I want easy music quizzes, so I can start with something I know.
- As a member, I want quizzes about Ghana, so I can test what I know about it.
- As a member, I want quizzes about West Africa, including those about one country there.
- As a member, I want to hide quizzes I have finished, so I always find something new.
- As a member with five minutes, I want only short quizzes.
- As a member who liked a football quiz, I want to press "Football" and see more.
- As a member of staff, I want to add the topic "Sport" and give it a colour.
- As a member of staff, I want to see which quizzes still need better tags.

## 4. Functional Requirements

### What a quiz is tagged with

1. Every tag must have a **kind**: `topic`, `period` or `other`. A new tag is `other` unless staff choose another kind.
2. A topic must have a **colour**: `music`, `food`, `style`, `history`, or empty for none. Tags of other kinds never have a colour.
3. A period must have a **position**, a whole number. Periods are listed by position, so they stand in order of time.
4. A quiz can have any number of topics, periods, other tags, countries and regions. Difficulty stays a separate, required field.
5. Staff must be able to change all of these on a published quiz. Question count and questions stay frozen, as now.
6. Questions keep their tags. Members cannot filter by a question's tags.

### Topics and "General"

7. One topic must be marked as the default. It is called "General" and has no colour.
8. A published quiz that has no topic must get the default topic automatically. This applies when:
   - staff publish it;
   - staff save it while it is published;
   - its last topic is deleted, or changed to another kind.
9. The default topic can be renamed. It cannot be deleted or changed to another kind. The API answers 409, and Django admin does not offer it.
10. Publishing must never fail because of a missing topic.
11. "General" is not removed automatically when staff add another topic, because a quiz can be both.

### Places

12. Regions must form a tree: Africa contains North, West, Central, East and Southern Africa. The Americas contain the Caribbean, and so on for the whole world. Each country belongs to one smallest region.
13. The groups must follow the United Nations M49 list. Countries that are not in it, such as Kosovo and Taiwan, are placed by hand.
14. Choosing a **region** must find quizzes tagged with that region, with a region inside it, or with a country inside any of those.
15. Choosing a **country** must find only quizzes tagged with that country. A quiz about all of West Africa is not shown for Ghana.

### Filters on `/quizzes`

16. The page must read these values from its address. A value with the wrong form counts as not set.

| Name | Values | Example |
|---|---|---|
| `q` | Words, trimmed, at most 100 characters | `highlife` |
| `topic` | Slug of a topic | `music` |
| `place` | Two-letter country code, or region code | `GH`, `west-africa` |
| `difficulty` | `easy`, `intermediate`, `difficult` | `easy` |
| `length` | `short`, `medium`, `long` | `short` |
| `period` | Slug of a period | `before-1500` |
| `new` | `1` | `1` |
| `tag` | Slug of any other tag; only set by links | `football` |
| `page` | Positive whole number | `2` |

17. Filters must combine: a quiz is shown only when it matches every one.
18. **Length** means the number of questions in one round: short is 5 or fewer, medium is 6 to 10, long is 11 or more.
19. **Not played yet** must hide quizzes the member has finished, alone or with others. A quiz they started but did not finish is still shown.
20. **Words** must match as they do now (every word, in the title or a tag name), and also match names of the quiz's countries and regions. Other country names of three letters or more count too ("Holland"), and two-letter names when typed in capitals ("UK").
21. Topic, place and period must offer only choices that at least one published quiz has. A region is also offered when a country inside it has one.
22. Words, topic, place and difficulty must always be visible. Length, period and "Not played yet" are under **More filters**, which is open when one of them is set.
23. The form must have one button, **Show quizzes**, and a **Clear filters** link when anything is set. Using it goes back to page 1. Previous and next links keep the filters.
24. When `tag` is set, the page must show "Tagged: Football" with a **Remove** link, and submitting the form must keep the tag.
25. With filters set, the title must be the number of results, such as "12 quizzes". Quizzes stay newest first.
26. When nothing matches, the page must name what was chosen, suggest removing a filter, and keep the form visible.
27. When the choices cannot be loaded, the list and the remaining filters must still work.
28. A chosen value that is no longer offered must stay selected in its field as "Kenya (no quizzes now)", so the member can see why nothing is found.
29. Signed-out visitors see the login prompt as now, and return to the same filters after login.

### Quiz page and quiz blocks

30. `/quizzes/[quizId]` must show a **More like this** section that lists the quiz's topics, places, periods and other tags as links to `/quizzes` with that one filter. Signed-out visitors see it too.
31. The line of facts must name topics and places only: "Music quiz, Ghana, easy, 5 questions". With more than two places it says how many: "Music quiz, 4 places, easy, 5 questions".
32. A quiz's colour must come from its first topic, by name, that has a colour. Without one, it uses the plain colour.

### Staff tools

33. The Django admin tag page must let staff set kind, colour and position, and the tag list must filter by kind.
34. The quiz page in Django admin must let staff choose tags, countries and regions, each with a search box.
35. The quiz list in Django admin must have filters for topic and for quizzes that are "General only" or have no place, so staff can find what needs tagging.
36. The staff API must accept and return the same data.

### Existing data

37. The migration must turn the tag names that have a colour today into topics with that colour. All other existing tags become `other`.
38. The migration must create "General", or use an existing tag with that slug, and give it to every published quiz without a topic. No quiz is taken down.
39. The migration must create these periods, which staff can change: "Before 1500", "1500 to 1799", "1800s", "1900 to 1945", "1946 to 1999", "2000 to today".

## 5. Non-Goals (Out of Scope)

- Choosing several values in one filter, such as Music or Food.
- Sorting, popularity, recommendations or saved filters.
- Quizzes in the **place** search on `/search`. Its word search does find quizzes by country. The place field there is hidden while events and Brand Spaces are off.
- Tagging quizzes with towns.
- Tags made by members, or tags guessed from the questions.
- A staff page outside Django admin.
- A main topic for each quiz.

## 6. Design Considerations

- Follow the List page recipe in `guide/RECIPES.md` and copy `EventFilterForm`: a `next/form` with the `list-filters` styles, so it works without JavaScript.
- **Place** is one `select`. Each large region is an `optgroup` with "All of Africa", then its smaller regions, then its countries by name.
- **More filters** is a `details` element. Its fields are sent even when it is closed.
- On a phone, use the same pattern as `/search`: results first, and one button above them: "Filter quizzes", or "Change filters" when filters are set. Move `CollapsibleSearch` to `frontend/src/components/` and give it the button text as a prop.
- "Not played yet" is a checkbox. `list-filters` has no checkbox style yet, so add one and document it in `guide/COMPONENT_GUIDE.md`.
- The colour key above the blocks stays at four topics. Colour never stands alone: the facts line names the topic.
- Both themes must work, corners are square, text is sentence case, and components use no raw hex colours.
- Copy, regions and periods must work for the whole world, not one market.

## 7. Technical Considerations

### Approach

Keep the one `Tag` table and add a kind to it, because the API, admin and questions already use it. Use the `Country` table in `apps/places` for places instead of tags, because it already has every country and its other names. Difficulty, length and "not played yet" need no new data.

### Data model

| Model | Change |
|---|---|
| `quizzes.Tag` | `kind` (`db_default="other"`), `colour` (`db_default=""`), `position` (`db_default=0`), `is_default` (`db_default=False`). Constraints: at most one default, a default must be a topic, and only topics have a colour. |
| `quizzes.Quiz` | `countries` (many-to-many to `places.Country`) and `regions` (many-to-many to `places.Region`), both optional. |
| `places.Region` (new) | `code` (primary key, such as `west-africa`; always longer than two letters), `name`, `parent` (to itself, optional). |
| `places.Country` | `region`, an optional link to its smallest region. |

All changes are additions, so the previous release keeps working during a blue/green release. The database defaults matter: the previous release adds tags without the new columns.

### Regions

- Commit `backend/apps/places/data/regions.json` with the regions and the countries in each.
- Add `regions_load()` to `apps/places/services.py` and call it from `places_load` on **every** run, also when the place list is already up to date. `places_load` stops early in that case, so without this, existing databases would never get regions. It already runs on every start and release.
- Add `region_codes_within(code)` to `apps/places/selectors.py`. It returns the region and everything below it.
- A test must check that every country in the committed place list has a region.

### API (all under `/api/v1/`, all additions)

| Endpoint | Change |
|---|---|
| `GET /quizzes/` | New `country`, `region`, `length` and `not_played`. The page sends `topic`, `period` and `tag` in the existing `tags`, which already requires all of them. An unknown code finds nothing. |
| `GET /quizzes/filters/` (new, signed-in) | In one answer: topics, periods, regions (with `parent`) and countries (with `region`) that published quizzes use, plus the used other tags. |
| Every answer with a quiz's tags | Tags also have `kind`, `colour` and `position`. On a member's profile they have no `position`. |
| `GET /quizzes/`, `GET /quizzes/{id}/` | Also `countries` and `regions`, each with `code` and `name`. |
| `/admin/quizzes/` | Accept `country_codes` and `region_codes`; unknown codes give 400. Leaving them out of a `PATCH` changes nothing. |
| `/admin/quizzes/tags/` | Accept `kind`, `colour` and `position`; filter by `kind`. |

### Backend files

- `quizzes/models.py` and two migrations: one for the schema, one for the data in requirements 37 to 39.
- `quizzes/services.py`: one new function, `quizzes_ensure_topic(quiz_ids)`, does requirement 8. Call it from `quiz_publish`, `quiz_update`, `tag_update` and `tag_delete`. Before deleting a tag or changing its kind, collect the published quizzes that use it.
- `quizzes/admin.py`: the admin saves without the services, so call the same function from `QuizAdmin.save_related`, `TagAdmin.save_model`, `delete_model` and `delete_queryset`. Use `filter_horizontal` for countries and regions, as tags do.
- `quizzes/selectors.py`: new filters on `quiz_list`, and `quiz_filter_options()`. Use `Exists` subqueries, not joins, as the word search does: joins repeat quizzes and distort `active_question_count`. Prefetch countries and regions.
- `quizzes/serializers.py`, `apis.py`, `urls.py`: as in the table above.
- `members/serializers.py`: `QuizTagSerializer` also needs `kind` and `colour`. Game answers already use `TagSummarySerializer`.
- `quizzes/seeds.py`: give the seed quizzes topics, places and periods. For example, "Black British History and Culture" gets History, United Kingdom and the tag "Black British".

### Frontend files

- `app/quizzes/_lib/filters.ts` (new): read the address, build the Django query and the links, and name the filters. No I/O. Model: `app/events/_lib/filters.ts`.
- `app/quizzes/_components/QuizFilterForm.tsx` and `QuizTagLinks.tsx` (new).
- `app/quizzes/page.tsx`: load the list and the choices in parallel.
- `app/quizzes/[quizId]/page.tsx`: "More like this", for both signed-in and signed-out visitors.
- `app/quizzes/_lib/schemas.ts`: the new fields, all optional, because Django and Next.js are not always released at the same second. `quizFacts` uses topics and places.
- `lib/topics.ts`: `quizTopic` takes tags instead of names and uses their `colour`. When the answer has no `kind`, it falls back to today's name list; remove that list one release later. Update every caller: the member profile, games, attempts, story image and share image.
- `app/search/_lib/params.ts`: "Quizzes have no place" is no longer true. Say "Place search covers events and Brand Spaces only."
- The browser never calls Django. All requests stay on the Next.js server.

### Privacy

- "Not played yet" is about the caller only. It never changes what others see, and is never logged.
- The analytics, PostHog and Sentry tags already remove everything after `?`, so search words and filters do not reach them. Add a `/quizzes?q=…` case to their three tests.

### Tests

- **Backend:** each filter alone and combined; region trees; a country that does not find its region; "not played" for solo, game, unfinished and other members' attempts; every way a quiz can lose its last topic, through the API and the admin; the protected default; the migration with existing tags; `regions_load` when places are up to date; no repeated quizzes; query counts that do not grow; API docs.
- **Frontend (Vitest):** reading good and bad addresses; links that keep the filters; empty, error, signed-out and "no longer available" states; the facts line; colours with and without the new fields.
- **Browser (Playwright):** filter, open a quiz, press a tag, clear the filters, and use the Back button.
- Run the filters once against PostgreSQL, because the automated tests use SQLite.

### Documentation to update

`backend/apps/quizzes/docs/`, `backend/apps/places/docs/`, `backend/docs/api/`, `frontend/src/app/docs/`, `frontend/src/app/search/docs/`, `guide/COMPONENT_GUIDE.md`, `docs/features.md` and `AGENTS.md`.

### After the first release

Staff look at the "General only" and "no place" filters in Django admin and tag existing quizzes. Until then, those quizzes are only found by their other values.

## 8. Success Metrics

- Every published quiz has at least one topic, checked with one query after the release.
- With the seed data, "West Africa" returns every quiz about a West African country and none about only other places.
- Opening a filtered address in a new tab gives the same list.
- Within a month of launch, at least 80% of published quizzes have a topic other than "General", or are general knowledge on purpose.
- No request goes from the browser to Django.

How often people use the filters is not measured, because the analytics tags remove them from addresses.

## 9. Found while planning and building

### Found while planning

- **Another worktree changes the same files.** `feat/question-review-fields` has uncommitted work in `apps/quizzes`. The features do not contradict each other, but its migration is numbered `0002`, which `main` already uses. Whichever lands second merges and renumbers its migration.
- **The data migration also runs in tests**, so every test database starts with "General" and six periods. Code must still create "General" when it is missing.
- **`PATCH` on a tag no longer requires `name`**, so staff can change only its kind or colour.
- **On a phone without JavaScript, the search form was hidden** behind a button that did nothing. It now always shows there. This also fixed `/search`.
- **Seed quizzes are only added when their title is missing.** An existing local database keeps its old quizzes, with the topics that the migration gives their tags, but without places.
- **Antarctica is a region of its own.** The UN list has no region for it. Taiwan is in East Asia and Kosovo in Southern Europe.
- **During a blue/green release, the old version can still publish a quiz without a topic.** The admin filter therefore has a "No topic" choice.

### Decided while building

- **Other names of countries match by whole word.** "Holland" finds the Netherlands, and "brit" finds Great Britain, but a part from the middle of a word does not count. Two letters count only in capitals.
- **Deleting several tags at once** in the admin leaves out "General" and says so.
- **"Join with a code"** on `/quizzes` first moved below the title, because the filters took the place beside it. The design review moved it back.
- **"More like this" also links to "General"**, because it is a real topic.
- **A place or tag that Django does not name** is named from its code: "Kenya" for `KE`, "Football" for `football`.
- **On a phone the form is always one button above the quizzes**, also without filters. The first plan collapsed it only when filters were set, which pushed the first quiz off the screen. Changed with the product owner on 2026-12-29.

### Changed after a design review

On 2026-12-29 the product owner asked for these changes to the pages for members:

- **The line below the title names the filters**, such as "Filtered by “jazz”, Music, Ghana, easy." Only typed words are in quotation marks. Visitors who are not signed in read it too: "Log in to see quizzes filtered by Music." Only members can load the names of tags, so there the name comes from the address: `food-culture` reads "Food culture".
- **Quizzes start higher.** "Join with a code" is beside the title on wide screens, not below it, and "More filters" shares a row with "Show quizzes". On most phones the two buttons above the quizzes are side by side.
- **A quiz about more than two places names the one that was asked for**: "Ghana and 3 more places". A region also finds the countries in it here.
- **A place or tag that no quiz has now keeps its name** in the form: "Kenya (no quizzes now)".
- **"More like this" has a line for each kind**, with periods in order of time. For that, `position` is part of every tag in the quiz API.
- **Checkboxes with `choice-line` are square**, also on the privacy page.
- **The field for words is labelled "Search for"**, here and in the main search. The label was "Words".

## 10. Open Questions

None that block the release. Two defaults can still be changed:

- The limits for short, medium and long (requirement 18).
- The list of periods (requirement 39). Staff can also change it later in Django admin.

## Verification

1. Run `task test:backend`, `task lint:backend` and `task typecheck:backend`.
2. In `frontend/`, run `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` and `npm run test:e2e`.
3. Run `task up` and `manage.py seed_dev`, sign in, and check on `/quizzes`:
   - each filter alone, then topic, place and difficulty together;
   - that "West Africa" includes a quiz tagged only with Ghana;
   - that "Not played yet" hides a quiz after you finish it;
   - that "UK" finds quizzes about the United Kingdom.
4. In Django admin, publish a quiz without a topic and check that it gets "General". Delete a quiz's only topic and check the same.
5. Check `/quizzes` and a quiz page in both themes, at phone width, with only a keyboard, and with JavaScript off.
