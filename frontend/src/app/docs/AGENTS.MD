# App route orientation

This directory owns App Router pages, root metadata, global styles, and route-local feature composition.

## Quick reference

- Stack: Next.js App Router, React Server Components, client islands, server actions.
- Entrypoints: [layout.tsx](../layout.tsx), [page.tsx](../page.tsx), [registration/page.tsx](../registration/page.tsx), [login/page.tsx](../login/page.tsx).
- Patterns: default server rendering, local `_components` and `_lib`, shared shell from the root layout.

## Structure

- `layout.tsx`: runtime validation, HTML document, metadata, SessionProvider, and PageShell.
- `page.tsx`: homepage copy and intentional empty-state composition.
- `globals.css` and `styles/`: Tailwind import, design tokens, fonts, and shared styles.
- `stories/`, `quizzes/`, `events/`, `businesses/`: placeholders until each section has content.
- `not-found.tsx`: the 404 page.
- `registration/`: account creation and nested email verification.
- `login/`: password and passkey login.
- `password-reset/`: request a reset link, and set a new password ([docs](../password-reset/docs/AGENTS.MD)).
- `account/`: signed-in profile, organization and settings editing.
- `api/auth/[...nextauth]/`: Auth.js session, sign-in callback, and sign-out endpoints.

## Documentation

- [Route architecture](architecture.md)
- [Registration implementation](../registration/docs/implementation.md)
- [Login implementation](../login/docs/implementation.md)
- [Account area](../account/docs/AGENTS.MD)
- [Frontend architecture](../../../docs/architecture.md)
- [Canonical page recipes](../../../../guide/RECIPES.md)

## Key concepts

- Do not add a Pages Router or repeat PageShell inside a page.
- Keep route-specific state, types, and validation alongside the route.
- Add client boundaries only for interactions, browser APIs, or client hooks.
- Server actions, not browser-to-Django fetches, own external mutations.
- A navigation item does not create a route; the category destinations are not implemented.
