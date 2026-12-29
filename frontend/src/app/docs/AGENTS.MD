# App route orientation

This directory owns App Router pages, root metadata, global styles, and route-local feature composition.

## Quick reference

- Stack: Next.js App Router, React Server Components, client islands, server actions.
- Entrypoints: [layout.tsx](../layout.tsx), [page.tsx](../page.tsx), [registration/page.tsx](../registration/page.tsx), [login/page.tsx](../login/page.tsx).
- Patterns: default server rendering, local `_components` and `_lib`, shared shell from the root layout.

## Structure

- `layout.tsx`: runtime validation, HTML document, metadata, SessionProvider, and PageShell.
- `page.tsx`: homepage copy, which differs for signed-in visitors.
- `globals.css` and `styles/`: Tailwind import, design tokens, fonts, and shared styles.
- `quizzes/`, `events/`, `brand-spaces/`: paginated lists for signed-in users, built with `ListPage` and a cloth of their own (`WeekLoom`, `QuizBlocks`, `KindRows`). `/brand-spaces` also takes `?search=` and `?kind=`, and `/quizzes` has [filters](architecture.md#quiz-filters).
- `quizzes/[quizId]/`, `events/[eventId]/`, `brand-spaces/[businessId]/`: one item each, for signed-in users. A quiz also shows its name, facts and "More like this" links to everyone else, and an event or Brand Space its public summary.
- `quizzes/attempts/[attemptId]/`: plays an attempt (`QuizPlayer`) or shows its result (`QuizResult`). Server actions in `quizzes/actions.ts` ask Django for each question; asking starts its timer, so that never happens while a page renders. When the time runs out the player stops and waits: the next question is only asked for when the player goes on. Django hides right answers until the attempt is completed.
- `quizzes/games/[code]/` and `quizzes/join/`: multiplayer quizzes for up to six people ([docs](../quizzes/games/docs/AGENTS.MD)).
- `search/`: results for events, Brand Spaces, quizzes and people by word, place and date, for signed-in users ([docs](../search/docs/AGENTS.MD)).
- `members/[username]/`: a member's page and its lists ([docs](../members/docs/AGENTS.MD)).
- `notifications/` and `api/notifications/count/`: the list, and the number on the bell ([docs](../notifications/docs/AGENTS.MD)).
- `not-found.tsx`: the 404 page.
- `registration/`: account creation and nested email verification.
- `login/`: password and passkey login.
- `password-reset/`: request a reset link, and set a new password ([docs](../password-reset/docs/AGENTS.MD)).
- `account/`: signed-in profile, followers, privacy, bookmarked quizzes and events, hosted events (create and edit), Brand Space and settings editing.
- `og/`: the images shown with shared links ([docs](../og/docs/implementation.md)).
- `api/auth/[...nextauth]/`: Auth.js session, sign-in callback, and sign-out endpoints.

## Documentation

- [Route architecture](architecture.md)
- [Registration implementation](../registration/docs/implementation.md)
- [Login implementation](../login/docs/implementation.md)
- [Account area](../account/docs/AGENTS.MD)
- [Search](../search/docs/AGENTS.MD)
- [Frontend architecture](../../../docs/architecture.md)
- [Canonical page recipes](../../../../guide/RECIPES.md)

## Key concepts

- Do not add a Pages Router or repeat PageShell inside a page.
- Keep route-specific state, types, and validation alongside the route.
- Add client boundaries only for interactions, browser APIs, or client hooks.
- Server actions, not browser-to-Django fetches, own external mutations.
- Every new page needs an entry in `src/lib/share/pages.ts` and `pageMetadata()`; a unit test fails without it.
- A navigation item does not create a route; create the route too.
