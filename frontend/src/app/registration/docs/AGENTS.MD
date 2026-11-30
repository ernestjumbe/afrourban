# Registration orientation

This route owns account-creation presentation and email-verification feedback, not session authentication.

## Quick reference

- Stack: React client form state, Next.js server actions, Zod contracts.
- Entrypoints: [page.tsx](../page.tsx), [actions.ts](../actions.ts), [email verification page](../email-verification/page.tsx).
- Patterns: local validation on both sides of the action boundary, structured results, Django field-error mapping.

## Structure

- `_components/`: introduction, auth-method tabs, form controls, and registration success.
- `_lib/`: schemas, result types, and DRF error normalization.
- `actions.ts`: server-side registration request.
- `email-verification/`: token query handling, verification action, and result panels.

## Documentation

- [Implementation](implementation.md)
- [App architecture](../../docs/architecture.md)
- [Frontend testing](../../../../docs/testing.md)
- [Registration specification](../../../../../specs/012-frontend-registration-flow/spec.md)

## Key concepts

- Password mode forwards user credentials through a server action.
- Passkey is the default UI mode but has no completed WebAuthn ceremony.
- Read executable code before trusting comments about generated passwords or passkey orchestration.
- Registration success displays verification instructions; it does not sign the user in.
- Verification links to `/login`, but that route and its resend UI are not implemented.
