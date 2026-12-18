# TASK 3.0: Profile editing pages - completion summary

**Feature**: Profile editing pages - [design](../features/profile-editing/design.md), [tasks](../features/profile-editing/tasks.md)
**Phase**: 2 - Editing pages

## What was implemented

- `/account/profile`: identity header, read-only account details (age status shown as "Self-declared", never "Verified" for self-declared ages), avatar upload/remove, and the profile form (display name, bio with counter, phone, date of birth).
- `/account/organizations`: owner-scoped, paginated list; `new/` create form that redirects to the edit page; `[id]/edit/` with logo, cover and details. Edit page and every mutating action are owners only, even for staff.
- `/account/settings`: username change (cooldown shown as a readable date, session updated with `unstable_update`) and password change (user stays signed in).
- Same-origin media proxy: `publicMediaUrl` (`src/lib/api/media.ts`) and `src/app/media/[...path]/route.ts`.

## Issues found during integration and fixed

1. A Server Component passed a plain function (`validateImageFile`) to a client component; `ImageUploadField` now uses it by default.
2. Two `<h1>`s per page; `IdentityHeader` now renders `<h2>` under the layout's `<h1>`.
3. React 19 resets forms after an action and a `<select>` only applies `defaultValue` on mount, so the organization type was lost after a failed submit; the select now remounts per submission.
4. Django media URLs named the internal Docker host (`http://backend:8000`), so images never loaded in the browser; fixed with the media proxy.
5. The page rendered right after a username change still read the old session cookie; the form now shows the saved username.

## Testing

- 261 unit tests in 36 files pass; ESLint (`--max-warnings=0`), `tsc --noEmit` and `next build` pass.
- Manual browser check against the local stack (https://localhost:3443) with locally created test users: sign-in redirect, profile save, organization create (address error then success), logo upload and display, username change.
