# Account settings implementation

## Overview

`/settings/account` is a server component. The proxy already sends signed-out visitors to `/login` because `/settings` is a reserved prefix; the page also redirects to `/login?callbackUrl=%2Fsettings%2Faccount` when it has no session, no Django token, or Django answers `401`.

The page calls `fetchAccountDeletionStatus` from [django.ts](../../../../lib/auth/django.ts) and shows one of three things:

1. An error box when Django can't be reached.
2. [DeletionBlockers](../_components/deletion-blockers.tsx) when `can_delete` is false.
3. [DeleteAccountForm](../_components/delete-account-form.tsx) when it is true.

The intro copy states the grace period from `grace_days`, the immediate sign-out, and the emailed cancel link (design §6).

## Access token

The Auth.js session callback only gives the browser `id`, `email` and `isStaff`. Server code reads the Django access token with [getDjangoAccessToken](../../../../lib/auth/session-token.ts), which decodes the encrypted session cookie with `getToken`.

If that token is near expiry, it calls `refreshTokens`. The proxy will already have refreshed it during the same request, so this returns the proxy's cached result rather than spending the single-use refresh token a second time.

## Actions

- **`requestAccountDeletionAction`**
  - Validates `password` and `confirm` (exactly `DELETE`), then posts to `auth/account/deletion/`.
  - On success it returns `{ status: 'scheduled', redirectTo: '/?notice=account-deletion-scheduled' }`. The form then calls `signOut` from `next-auth/react`, as the header's Logout does. The homepage shows a notice for that value.
  - It does not sign out on the server, because both server-side options fail:
    - **With a redirect:** the redirect renders the homepage in the same request with the old cookie, so the header still says Logout.
    - **Without a redirect:** the cookie change makes Next refresh `/settings/account`, which redirects to `/login` first.
  - Django has already blacklisted the refresh tokens, so the sign-out event's Django logout call fails quietly.
- **`deleteOrganizationAction`**
  - Validates `organizationId` and `confirmName`, then sends `DELETE organizations/<id>/` with `confirm_name`.
  - On success it calls `revalidatePath('/settings/account')`, so the page reloads its blockers. When the last organization goes, the account form appears.
- **`cancelAccountDeletionAction`** (in `account-deletion/cancel/actions.ts`)
  - Posts the token with no session.
  - Every rejected token gets the same message.

## Error mapping

[parseDeletionFailure](../_lib/parse-errors.ts) turns the client's `DjangoApiFailure` into `{ fieldErrors, formError }`:

- DRF field errors from the Problem Details `errors` object land on their fields (`confirm_name` becomes `confirmName`).
- The codes `deletion_blocked`, `deletion_already_pending` and `deletion_link_invalid` get fixed messages.
- A `403` shows Django's `detail`.
- Anything else gets a generic message.

## UI rules

- Below 900px the action panel comes before the intro (`.registration-page--panel-first`, CSS `order` only; the DOM keeps intro-first order).
- Each organization's "Delete organization" button has the organization's name in its accessible name. Opening the confirmation moves focus to the name field; "Keep it" returns focus to the button.
- States with nothing to do offer a way out: "Back to AfroUrban" for admin-only blockers, and Log in for a refused cancel link instead of a retry that cannot work.

- These pages use the Auth Page recipe: the editorial intro on the left and a `registration-form` panel on the right.
- Destructive buttons use `.account-danger-button`, never gold: a dashed, faded outline while disabled, a terracotta tint once unlocked, and solid terracotta on hover. Buttons and text buttons are at least 2.75rem tall.
- They stay disabled until the input is valid: the password plus `DELETE`, or the organization name matched ignoring case and extra spaces.
- Warnings use `.account-warning`, with a terracotta tint.
- The cancel page's "Keep my account" is the primary gold action.

## Known limits

- **No signed-in browser tests.** The signed-in flows call Django from the Next.js server, which Playwright cannot intercept. Unit tests cover the actions and forms; the Phase 6 manual check covers the full flow.
- **Organization rows don't link to an organization page,** because the frontend has no organization pages yet. This differs from design FR-23.
- **The homepage is now rendered on demand rather than prerendered,** because it reads `?notice=`.
