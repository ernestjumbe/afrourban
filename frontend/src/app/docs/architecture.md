# App route architecture

## Overview

[layout.tsx](../layout.tsx) wraps every route with shared chrome and validates runtime configuration. [page.tsx](../page.tsx) renders the homepage: quizzes and coming events for signed-in visitors, one playable question for everyone else.

## Key design decisions

- Server pages own copy; interactive components own browser state. Titles, descriptions and share images come from [the share registry](../../lib/share/pages.ts); see [share previews](../og/docs/implementation.md).
- Registration and login follow the sign-up and login recipe from the [canonical recipes](../../../../guide/RECIPES.md), while reusing the root shell. Login reuses the `registration-*` form styles in `styles/forms.css` and the shared [AuthMethodTabs](../../components/auth/auth-method-tabs.tsx).
- Feature code lives in private `_components` and `_lib` folders rather than expanding shared modules prematurely.
- Styling comes from [globals.css](../globals.css) and the [canonical design system](../../../../guide/FRONTEND_DESIGN_SYSTEM.md). Tokens and shared classes are in `styles/`.

## Component relationships

- The root layout renders [PageShell](../../components/page-shell.tsx) around route children.
- The homepage feeds content props to [HomeHero](../../components/home-hero.tsx), [TopicCloth](../../components/topic-cloth.tsx) and [HomeSections](../../components/home-sections.tsx), which reside in shared components despite their homepage-specific role.
- [RegistrationPage](../registration/page.tsx) composes an introduction with a client form backed by a server action.
- [Legal pages](../legal/docs/AGENTS.MD) (`/legal/[slug]`, rendered on every request) show Wagtail CMS content fetched server-side and cached for 5 minutes. `/legal/accept` is the dynamic Terms re-accept screen that the proxy sends users to.
- [Multiplayer quizzes](../quizzes/games/docs/implementation.md) keep one page up to date by asking a route handler for the game's state. They share the countdown, cloth and reviewed answers with solo quizzes.
- [Address fields](../../components/docs/AGENTS.MD) live in `components/address/`. Events and Brand Spaces share its `PlaceSchema`, and `mapUrl` in [schemas.ts](../events/_lib/schemas.ts) makes the map link of both.
- [Search](../search/docs/implementation.md) reads the whole search from its address and reuses the lists' `WeekLoom`, `KindRows` and `QuizBlocks`. The header dialog is only a form that opens it.
- [format.ts](../events/_lib/format.ts) writes every event time, by the clock where the event is: "local time" at a place, "London time" online. Never format `start_at` or `end_at` without the event's `timezone`. Whether an event has ended goes by the exact moment.
- Bookmark actions for [events](../events/actions.ts) and [quizzes](../quizzes/actions.ts) are shared by the item pages and the [account lists](../account/docs/implementation.md). They do not revalidate: the button refreshes the pages that need it, so that a removed row stays in the list. `BookmarkButton` and `QuizBookmarkButton` only name their actions; [`BookmarkToggle`](../../components/bookmark-button.tsx) does the rest.
- The quiz itself is public in Django and does not say who bookmarked it. The quiz and result pages therefore ask `GET /quizzes/{id}/bookmark/` for signed-in visitors, and leave the button out when that fails.
- [Member pages](../members/docs/implementation.md) show what Django lets the viewer see. Their server actions are shared with the account pages, games and notifications.
- [Email verification page](../registration/email-verification/page.tsx) provides a Suspense boundary for client query-parameter reading and calls a separate verification action.

## Patterns in use

- Server-composed children pass through a client shell without requiring page modules to become client components.
- Route-specific Zod schemas validate form input and external response shapes; see [registration implementation](../registration/docs/implementation.md).
- No category index pages exist in the current route tree; links to them are future-facing UI. Handlers under `/api` are Auth.js, the health probes, the [bell's count](../notifications/docs/implementation.md) and [`/api/uploads/images/[id]`](../api/uploads/images/[id]/route.ts). That last one stands in for the storage in local development, skips the proxy, checks the session itself, and answers 404 in production.
- [Login](../login/docs/implementation.md) signs users in through server actions; [the adjacent proxy](../../proxy.ts) refreshes sessions and guards reserved prefixes. `/login`, `/password-reset/confirm` and `/legal/accept` are the only dynamic pages; the rest stay static because session state reaches the shell through the client `SessionProvider`. See [library architecture](../../lib/docs/architecture.md).
- [Password reset](../password-reset/docs/implementation.md) requests an emailed link and sets a new password. Both pages are public.

## Images in questions

- [QuestionImage](../quizzes/_components/QuestionImage.tsx) shows the image of a question when playing alone, in a live game, in the reviewed answers and in the question of the day.
- `toPublicQuestion` in [public-choice.ts](../quizzes/_lib/public-choice.ts) makes the addresses of the question and its choices public. Use it for every question that comes from Django.
- `nextQuestionAction` copies each field of a question by hand, so a new field must be added there too.
- `image_credit` can give the answer away. It comes only with the review and with the result of the question of the day.

## Quiz filters

`/quizzes?q=&topic=&place=&difficulty=&length=&period=&new=&tag=&page=`

| Value | Meaning |
|---|---|
| `q` | Words, up to 100 characters. Found in titles, tags, countries and regions |
| `topic`, `period`, `tag` | Slug of a tag of that kind. Only links set `tag` |
| `place` | A country as two capitals (`GH`), or the code of a region (`west-africa`) |
| `difficulty` | `easy`, `intermediate` or `difficult` |
| `length` | `short`, `medium` or `long` |
| `new` | `1` for quizzes that the member has not played yet |

- [filters.ts](../quizzes/_lib/filters.ts) reads the address, asks Django, builds the links and names the filters. A value with the wrong form counts as not set. Build every link to filtered quizzes with `quizFiltersHref()`.
- The choices come from `GET /quizzes/filters/`, which only names what published quizzes have. When that fails, topic, place and period are left out of the form, but what was chosen goes along in hidden fields.
- A chosen value that Django no longer offers stays in its field, such as "Kenya (no quizzes now)".
- With filters set, the line below the title names them (`filtersLabel`). Visitors who are not signed in read it too, with names made from the address, because only members can load the choices.
- A quiz about more than two places names one inside the chosen place (`placesWithin`).
- [QuizFilterForm](../quizzes/_components/QuizFilterForm.tsx) is a GET form, so it works without JavaScript. On a phone it is one button above results: "Filter quizzes", or "Change filters" when some are set.
- [QuizTagLinks](../quizzes/_components/QuizTagLinks.tsx) is "More like this" on a quiz page: one link for each topic, place, period and other tag, for everyone.
- Every field that came with the filters is optional in the schemas, because Django and Next.js are not always released at the same second.
