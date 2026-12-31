# Frontend test orientation

This tree separates fast schema/component checks from browser coverage. The login tests mock Django and Auth.js; the account specs (`e2e/account-*.spec.ts`) `e2e/member-profiles.spec.ts` and `e2e/search.spec.ts` run real Django-backed sign-in and editing journeys when `E2E_DJANGO_MANAGE` is set.

## Quick reference

- Stack: Vitest 3, jsdom, Testing Library, jest-dom, Playwright Chromium.
- Entrypoints: [Vitest config](../../vitest.config.ts), [Playwright config](../../playwright.config.ts), [test setup](../vitest.setup.ts).
- Patterns: unit files under `unit/`, browser specs under `e2e/`, Next.js module mocks for isolated rendering.

## Structure

- `unit/lib/`: environment parsing and site configuration.
- `unit/components/`: shell and navigation rendering.
- `unit/registration/`: schemas, fabricated action results, form controls, and verification panels.
- `unit/account/`: account navigation and the profile, organizations and settings schemas, actions and forms.
- `unit/search/`: the search address, dates and Django requests, and the results page.
- `unit/lib/api/`: access token, Django client and media proxy.
- `unit/account/hosting/` and `unit/address/`: the event form, its data, actions and pages, and the address fields.
- Events and Brand Spaces are switched off by default ([launch notes](../../../docs/features/quizzes-only-launch/launch.md)). Vitest runs with them on, except `unit/lib/quizzes-only.test.tsx`. Playwright skips their specs unless `NEXT_PUBLIC_EVENTS_AND_BRAND_SPACES_ENABLED=true` and the backend has them on too.
- `e2e/account-hosting.spec.ts`: creating, editing and branding events, and using an address again; signed-in parts need `E2E_DJANGO_MANAGE`, with a backend that has no Geoapify key.
- `e2e/quiz-filters.spec.ts`: the filters on `/quizzes` and the "More like this" links; signed-in parts need `E2E_DJANGO_MANAGE`. It makes its own quizzes with `djangoShell()`.
- `e2e/question-images.spec.ts`: the image of a question at phone and computer width, its larger view and its credit; needs `E2E_DJANGO_MANAGE`. It makes its own quizzes with `djangoShell()`.
- `e2e/quiz-bookmarks.spec.ts`: bookmarking a quiz and its privacy, with events on or off; signed-in parts need `E2E_DJANGO_MANAGE`.
- `e2e/event-bookmarks.spec.ts`: bookmarking an event and its privacy; signed-in parts need `E2E_DJANGO_MANAGE`.
- `e2e/event-change-notifications.spec.ts`: news about a bookmarked event that changes and is removed; needs `E2E_DJANGO_MANAGE`. It makes its own event with `djangoShell()`.
- `e2e/`: homepage/startup smoke checks, registration presentation, and Django-backed account and search journeys (`support/django.ts` creates users, signs in and makes test pictures: use `noisePng()` where the page shows the image in two sizes, because a one-pixel image then reports a width of 0).

## Documentation

- [Testing commands, configuration, and known drift](../../docs/testing.md)
- [Runtime setup](../../docs/setup.md)
- [Registration implementation limits](../../src/app/registration/docs/implementation.md)

## Key concepts

- Run npm scripts from the frontend workspace; browser tests manage a dev server unless given `PLAYWRIGHT_BASE_URL`.
- Vitest uses jsdom and the shared jest-dom setup, not a real browser or Django instance.
- Action-named unit tests validate result/schema contracts without invoking the real server actions.
- Browser registration tests do not create an account, verify delivered email, or register a passkey.
- Existing navigation and shell assertions disagree with current source; see the testing guide before interpreting failures.
