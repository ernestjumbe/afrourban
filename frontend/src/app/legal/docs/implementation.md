# Legal implementation

## Overview

Legal pages are server components. `fetchLegalPage(documentType)` calls `GET {API_URL}/legal/pages/<type>/` on the server with `next.revalidate = 300` and validates the response with `LegalPageSchema`. It returns `null` on any failure, and the page then renders `notFound()`. The pages are rendered on every request (`force-dynamic`): the image is built without Django, so prerendered pages would answer 404 after every release.

## Key patterns

- **Sanitised rich text.** Wagtail rich text arrives as HTML. `sanitizeLegalHtml` (sanitize-html) allows only the tags the CMS editor can produce: `p`, `br`, `b`, `strong`, `i`, `em`, `a`, `ol`, `ul`, `li`, `h3` and `h4`. Links may use http, https, mailto and tel. External links get `rel="noopener noreferrer" target="_blank"`. Never render API HTML without it.
- **Anchors are validated.** Section anchors must match `^[a-z0-9]+(?:-[a-z0-9]+)*$` in the Zod schema before they become element ids and table-of-contents links.
- **Design.** `LegalDocument` follows the long text recipe (`guide/RECIPES.md`):
  - a title and one plain line with the version and date
  - a prose column limited to `34em`
  - a sticky side rail holding the table of contents and links to the other legal documents

  Styles are the `legal-*` classes in `src/app/styles/legal.css`; both themes come from the tokens.
- **Footer links** come from `legalNavigation` in `src/lib/site-config.ts`. `LEGAL_LINKS` reuses it.

## Re-accept flow

1. Django puts `terms_needs_acceptance` in the access token. `decodeAccessClaims` (`src/lib/auth/django.ts`) reads it, and `src/auth.ts` copies it to `token.termsNeedsAcceptance` and `session.termsNeedsAcceptance` on login and on every refresh.
2. `src/proxy.ts` redirects signed-in users with the flag to `/legal/accept?callbackUrl=<path>`, unless the path is exempt (`isTermsGateExemptPath`: `/legal*`, `/login`, `/registration*`, `/api*`).
3. `/legal/accept` (dynamic):
   - Redirects signed-out users to login and users without the flag to `callbackUrl`. `callbackUrl` is cleaned by `getSafeRedirectPath`, so it can only be a same-site path.
   - Shows the version, effective date and summary of changes.
4. `acceptTermsAction`:
   - Reads the Django access token with `getDjangoAccessToken()` (which refreshes a near-expiry token through the proxy's shared cache), then calls `acceptTerms()`. No token, or a 401, sends the user to `/login`.
   - On 201, it calls `updateSession({ termsNeedsAcceptance: false })` from `src/auth.ts` and redirects to `callbackUrl`. A 409 `terms_version_outdated` reloads the page with `outdated=1`.
   - On 409 `terms_version_outdated`, it reloads the page with `outdated=1` so the user sees the newest version.
   - Prefetches already in flight cannot restore the old flag: session reads do not write the cookie (see [session cookie writes](../../../lib/docs/architecture.md)).
5. "Sign out" is always available as a secondary action.

## Registration

The registration page fetches the current Terms version on the server and passes it to `RegistrationForm`. The form submits it as a hidden `termsVersion` field. See [registration implementation](../../registration/docs/implementation.md).

## Tests

- Unit:
  - `tests/unit/legal/legal-lib.test.ts`: schemas, slugs, sanitiser, dates
  - `tests/unit/lib/auth/terms.test.ts`: gate paths, claim, `acceptTerms`
  - `tests/unit/lib/auth/session-cookie-writes.test.ts`: which responses write the session cookie, with the real Auth.js
- E2E: `tests/e2e/legal.spec.ts`
  - footer links, 404s, registration consent
  - reading a page leaves the session cookie unchanged
  - the gate redirect, using a session cookie minted with `next-auth/jwt` `encode`
  - Recording an acceptance needs Django and is covered by backend API tests.
