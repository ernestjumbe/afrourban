# Frontend test orientation

This tree separates fast schema/component checks from browser smoke coverage. The login tests mock Django and Auth.js; no automated test runs a complete Django-backed authentication journey.

## Quick reference

- Stack: Vitest 3, jsdom, Testing Library, jest-dom, Playwright Chromium.
- Entrypoints: [Vitest config](../../vitest.config.ts), [Playwright config](../../playwright.config.ts), [test setup](../vitest.setup.ts).
- Patterns: unit files under `unit/`, browser specs under `e2e/`, Next.js module mocks for isolated rendering.

## Structure

- `unit/lib/`: environment parsing and site configuration.
- `unit/components/`: shell and navigation rendering.
- `unit/registration/`: schemas, fabricated action results, form controls, and verification panels.
- `e2e/`: homepage/startup smoke checks and registration presentation.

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
