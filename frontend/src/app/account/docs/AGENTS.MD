# Account area orientation

Signed-in pages under `/account` for editing the person profile, the Brand Spaces a user owns, and account settings. See the [feature design](../../../../../docs/features/profile-editing/design.md).

## Quick reference

- Stack: App Router server components, client form islands with `useActionState`, server actions, Zod.
- Entrypoints: [layout.tsx](../layout.tsx) (session check, header, section nav), [page.tsx](../page.tsx) (redirects to `/account/profile`).
- Patterns: pages fetch with `djangoGet`; forms submit to route-local `actions.ts`; actions validate with Zod, call `djangoSend`, then `revalidatePath`.

## Structure

- `profile/`: display name, bio, phone, date of birth, avatar.
- `followers/`: follow requests, followers and the people the member follows.
- `privacy/`: private profile, what the profile shows, and blocked people.
- `quizzes/`: the quizzes the user bookmarked, the newest bookmark first. For staff too, and open while events are switched off.
- `events/`: the events the user bookmarked, coming up and past. For staff too.
- `hosting/`: the events the user hosts, coming up and past, `new/`, and `[eventId]/edit/` with the cover. For staff too, but only their own events.
- `brand-spaces/`: Brand Spaces, which the code calls organizations. List (`?page=N`), `new/`, and `[id]/edit/` with logo and cover.
- `settings/`: username and password forms.
- `_components/EventLists.tsx`: the two lists of `events/` and `hosting/`, each with its own page number.
- `_components/AccountNav.tsx`, `_lib/sections.ts`: section navigation. Followers and Privacy are hidden for staff, who have no profile page (`NoProfile`).

## Documentation

- [Implementation notes](implementation.md)
- [Shared API client and session](../../../lib/docs/architecture.md)
- [Shared account components](../../../components/docs/AGENTS.MD)
- [Member pages](../../members/docs/AGENTS.MD): profiles, following and blocking
- [Page recipes](../../../../../guide/RECIPES.md) (§5 identity detail)

## Key concepts

- The browser never calls Django; every read and write runs on the Next.js server with the session's access token.
- Organization and event edit pages and actions are owners only, even for staff (staff use Django admin). For an event, `is_mine` decides.
- Saving an event tells everyone who bookmarked it about a new title, time or place. `updateEvent` therefore sends nothing that was not changed by hand.
- Show the age as it is, and never call it verified: members declare it themselves.
- Bookmarks of quizzes and events are private, and a removed one stays in the list until the page is loaded again. Do not revalidate after a bookmark action.
- Password change keeps the user signed in; username change updates the session via `updateSession`.
