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
- [Legal pages](../legal/docs/AGENTS.MD) (`/legal/[slug]`, ISR every 5 minutes) render Wagtail CMS content fetched server-side. `/legal/accept` is the dynamic Terms re-accept screen that the proxy sends users to.
- [Multiplayer quizzes](../quizzes/games/docs/implementation.md) keep one page up to date by asking a route handler for the game's state. They share the countdown, cloth and reviewed answers with solo quizzes.
- [Address fields](../../components/docs/AGENTS.MD) live in `components/address/`. Events and Brand Spaces share its `PlaceSchema`, and `mapUrl` in [schemas.ts](../events/_lib/schemas.ts) makes the map link of both.
- [Search](../search/docs/implementation.md) reads the whole search from its address and reuses the lists' `WeekLoom`, `KindRows` and `QuizBlocks`. The header dialog is only a form that opens it.
- [format.ts](../events/_lib/format.ts) writes every event time, by the clock where the event is: "local time" at a place, "London time" online. Never format `start_at` or `end_at` without the event's `timezone`. Whether an event has ended goes by the exact moment.
- [Bookmark actions](../events/actions.ts) are shared by the event pages and [`/account/events`](../account/docs/implementation.md), which lists the bookmarked events. They do not revalidate: `BookmarkButton` refreshes the pages that need it, so that a removed row stays in the list.
- [Member pages](../members/docs/implementation.md) show what Django lets the viewer see. Their server actions are shared with the account pages, games and notifications.
- [Email verification page](../registration/email-verification/page.tsx) provides a Suspense boundary for client query-parameter reading and calls a separate verification action.

## Patterns in use

- Server-composed children pass through a client shell without requiring page modules to become client components.
- Route-specific Zod schemas validate form input and external response shapes; see [registration implementation](../registration/docs/implementation.md).
- No category index pages exist in the current route tree; links to them are future-facing UI. Handlers under `/api` are Auth.js, the health probes, the [bell's count](../notifications/docs/implementation.md) and [`/api/uploads/images/[id]`](../api/uploads/images/[id]/route.ts). That last one stands in for the storage in local development, skips the proxy, checks the session itself, and answers 404 in production.
- [Login](../login/docs/implementation.md) signs users in through server actions; [the adjacent proxy](../../proxy.ts) refreshes sessions and guards reserved prefixes. `/login`, `/password-reset/confirm` and `/legal/accept` are the only dynamic pages; the rest stay static because session state reaches the shell through the client `SessionProvider`. See [library architecture](../../lib/docs/architecture.md).
- [Password reset](../password-reset/docs/implementation.md) requests an emailed link and sets a new password. Both pages are public.
