# Registration implementation

## Overview

[The server page](../page.tsx) composes an introduction and [RegistrationForm](../_components/RegistrationForm.tsx) inside the root shell. The form defaults to passkey mode, tracks password/confirmation and accepted terms, validates locally, and calls [registerUser](../actions.ts) through a React transition.

## Key patterns

- [Schemas](../_lib/schemas.ts) trim usernames, lowercase trimmed email, require accepted terms, and check password equality. Password mode requires at least eight characters.
- The username schema accepts 3-30 ASCII letters, digits, underscores, and dots, requires a letter, and forbids a leading dot.
- The server action validates again, maps `passwordConfirm` to `password_confirm`, and checks the success response with Zod.
- The date of birth is required for passkey and password alike. [date-of-birth.ts](../../../lib/date-of-birth.ts) checks it in the browser and in the action, and refuses under 13 without asking Django. It is never logged; the form uses `method="post"`, so a submit before hydration does not put it in the address.
- [parseApiErrors](../_lib/parse-errors.ts) understands Django's RFC 9457 Problem Details bodies (field errors under `errors`, metadata keys ignored) as well as flat DRF bodies. It normalizes field keys (`password_confirm` → `passwordConfirm`, `date_of_birth` → `dateOfBirth`, `accept_terms`/`terms_version` → `acceptedTerms`) and maps `detail`/`non_field_errors` to `_form`. The current form displays `_form` through PasskeyTab, not a common error panel for both methods.
- **Terms of Service consent.**
  - [The page](../page.tsx) fetches the current Terms version server-side (`fetchLegalPage('terms')`, 5-minute revalidation) and passes it to the form, which posts it as the hidden `termsVersion` field. The page is rendered on every request (`force-dynamic`): the image is built without Django, so a prerendered page would have no version, and Django would refuse every registration.
  - The required checkbox links to `/legal/terms` and `/legal/privacy` in new tabs.
  - The action sends `accept_terms: true` and, when a version exists, `terms_version`.
  - A 409 `terms_version_outdated` becomes a form error asking the user to refresh.
  - See [legal implementation](../../legal/docs/implementation.md).

### Passkey implementation limit

[PasskeyTab](../_components/PasskeyTab.tsx) is explanatory UI only. Neither it nor RegistrationForm invokes `navigator.credentials.create()`, and no frontend action requests or completes a WebAuthn challenge.

Comments describe a generated server-side password, but `registerUser` actually forwards the submitted password and confirmation unchanged. In passkey mode, password inputs are unmounted; a fresh submission supplies null values from `FormData`, which the server schema rejects as nonstrings. The schema skips the password minimum for passkey mode if strings are supplied, but that does not make the browser flow functional. Do not describe this as working passwordless registration.

## Integration points

- Both server actions read `API_URL` through [getReservedServerConfig](../../../lib/env.ts). It must include Django's `/api/v1` base prefix without a trailing slash.
- Registration posts JSON to `/auth/register/` and expects `id`, `email`, `profile.display_name`, nullable `profile.avatar`, and `created_at`.
- [Verification content](../email-verification/_components/EmailVerificationContent.tsx), rendered under Suspense, reads the `token` query parameter and calls [verifyEmail](../email-verification/actions.ts). The action posts `{ token }` to `/auth/email-verification/verify/` and accepts `{ status: "ok" }`.
- Missing tokens show instructions; other states show loading, success, or an error. Verification and registration do not establish sessions.
- Backend routes, including separate passkey endpoints not used by this frontend, are in [backend/apps/users/urls.py](../../../../../backend/apps/users/urls.py). Consult [API documentation](../../../../../backend/docs/api/endpoints.md) rather than duplicating backend contracts here.
- Success/error instructions link to `/login` and advertise resend there, but no frontend login or resend implementation exists.

## Common tasks

- Change validation in `_lib/schemas.ts`, keep UI hints aligned, and extend [schema tests](../../../../tests/unit/registration/schemas.test.ts).
- Change backend response handling in actions and the error parser; add tests invoking those actual functions. Existing action-named tests only check schemas and fabricated result objects.
- Adjust form presentation through route-local components using the [Auth Page recipe](../../../../../guide/RECIPES.md) and [Auth Form guidance](../../../../../guide/COMPONENT_GUIDE.md).
- Before enabling passkey claims, implement challenge creation/completion, credential creation, and a valid account-creation strategy; verify against Django rather than relying on current comments or UI assertions.
