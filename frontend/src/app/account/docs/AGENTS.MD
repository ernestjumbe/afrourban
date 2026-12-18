# Account area orientation

Signed-in pages under `/account` for editing the person profile, the organizations a user owns, and account settings. See the [feature design](../../../../../docs/features/profile-editing/design.md).

## Quick reference

- Stack: App Router server components, client form islands with `useActionState`, server actions, Zod.
- Entrypoints: [layout.tsx](../layout.tsx) (session check, header, section nav), [page.tsx](../page.tsx) (redirects to `/account/profile`).
- Patterns: pages fetch with `djangoGet`; forms submit to route-local `actions.ts`; actions validate with Zod, call `djangoSend`, then `revalidatePath`.

## Structure

- `profile/`: display name, bio, phone, date of birth, avatar.
- `organizations/`: list (`?page=N`), `new/`, and `[id]/edit/` with logo and cover.
- `settings/`: username and password forms.
- `_components/AccountNav.tsx`, `_lib/sections.ts`: section navigation.

## Documentation

- [Implementation notes](implementation.md)
- [Shared API client and session](../../../lib/docs/architecture.md)
- [Shared account components](../../../components/docs/AGENTS.MD)
- [Page recipes](../../../../../guide/RECIPES.md) (§5 identity detail)

## Key concepts

- The browser never calls Django; every read and write runs on the Next.js server with the session's access token.
- Organization edit pages and actions are owners only, even for staff (staff use Django admin).
- Self-declared age is shown as "Self-declared", never "Verified".
- Password change keeps the user signed in; username change updates the session via `unstable_update`.
