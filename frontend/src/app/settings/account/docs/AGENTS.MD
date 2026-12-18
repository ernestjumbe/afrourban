# Account settings orientation

This route lets a signed-in user delete their account, after first deleting any organizations they own. The public cancel page lives at [/account-deletion/cancel](../../../account-deletion/cancel/page.tsx).

## Quick reference

- Stack: React Server Component page, client forms with `useActionState`, Next.js Server Actions, Zod.
- Entrypoints: [page.tsx](../page.tsx), [actions.ts](../actions.ts), [cancel page](../../../account-deletion/cancel/page.tsx), [cancel action](../../../account-deletion/cancel/actions.ts).
- Patterns: the page and actions read the Django access token on the server; the browser only calls Server Actions.

## Structure

- `_components/deletion-blockers.tsx`: plain-language blockers (server component).
- `_components/delete-organization-form.tsx`: an inline, typed-name confirmation for each owned organization.
- `_components/delete-account-form.tsx`: password plus typed `DELETE`.
- `_lib/`: input schemas, action state, the redirect constant, and the Problem Details mapping.
- `actions.ts`: `requestAccountDeletionAction` and `deleteOrganizationAction`.

## Documentation

- [Implementation](implementation.md)
- [Feature design](../../../../../../docs/features/account-deletion/design.md)
- [Frontend testing](../../../../../docs/testing.md)

## Key concepts

- Deleting an organization is immediate. Deleting an account is scheduled; the account is switched off at once and the user is signed out.
- Staff and superusers see an `admin_managed` blocker instead of the form.
- The cancel page is public, because a pending account cannot log in. It acts only on a button press, so mail scanners that open the link cancel nothing.
