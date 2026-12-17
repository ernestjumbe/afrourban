# Frontend testing

## Quality commands

Run from `frontend/`, using the environment described in [setup](setup.md) for build/runtime checks:

```bash
npm run lint
npm run typecheck
npm run test
npm run test:e2e
NODE_ENV=production FRONTEND_PORT=3030 SITE_URL=http://localhost:3030 npm run build
```

[ESLint](../eslint.config.mjs) uses Next.js core-web-vitals with zero allowed warnings. [TypeScript](../tsconfig.json) enables strict mode; the build uses [standalone output](../next.config.ts).

## Unit tests

[Vitest configuration](../vitest.config.ts) selects `tests/unit/**/*.test.ts` and `*.test.tsx`, uses jsdom, React transformation, and TypeScript path aliases. [Setup](../tests/vitest.setup.ts) loads jest-dom matchers.

- Library tests exercise runtime configuration and navigation defaults.
- Component tests render shell/navigation with Next.js module mocks.
- Registration tests cover schemas, result contracts, password controls, basic form rendering, and verification state components.
- The files named [actions.test.ts](../tests/unit/registration/actions.test.ts) and [verify-actions.test.ts](../tests/unit/registration/verify-actions.test.ts) construct result objects and validate schemas. They do not invoke the real actions or prove Django integration.

For focused feedback:

```bash
npm run test -- tests/unit/registration
npm run test:watch
```

## Browser tests

[Playwright configuration](../playwright.config.ts) runs Chromium, fully parallel, with two retries in CI and traces on the first retry.

- Without `PLAYWRIGHT_BASE_URL`, it starts or reuses a development server on `FRONTEND_PORT` (default 3030), setting matching `SITE_URL` and `NODE_ENV=test`.
- With `PLAYWRIGHT_BASE_URL`, no server is managed; the caller must supply a reachable configured instance.
- [Homepage](../tests/e2e/homepage.spec.ts) and [startup](../tests/e2e/local-startup.spec.ts) checks cover rendering, mobile overflow, and an API-blocked homepage.
- [Registration browser checks](../tests/e2e/registration.spec.ts) cover shell/form rendering, default passkey selection, empty-submit behavior, and error-free page loads. They do not complete registration, email delivery, or WebAuthn.
- [Account deletion browser checks](../tests/e2e/account-deletion.spec.ts) cover the signed-out redirect from `/settings/account`, both cancel-page states, and the homepage notice. Signed-in flows call Django from the server and are not covered here.
- Account deletion unit tests: [actions, schemas and error mapping](../tests/unit/settings/account-deletion.test.ts), [form behavior](../tests/unit/settings/delete-forms.test.tsx), and [the Django client calls](../tests/unit/lib/auth/account-deletion-client.test.ts).
- Infrastructure unit tests: [liveness](../tests/unit/api/live-route.test.ts) and [readiness](../tests/unit/api/health-route.test.ts) routes (mocked `fetch`, Node environment), [optional Sentry](../tests/unit/instrumentation.test.ts), production port rules in [env tests](../tests/unit/lib/env.test.ts), and the footer release ID in the [shell test](../tests/unit/components/page-shell.test.tsx).

If Chromium is missing, install the configured browser with `npx playwright install chromium` before rerunning. Select a single file with `npm run test:e2e -- tests/e2e/registration.spec.ts`.

## Known checkout drift

Existing assertions are not a clean-baseline guarantee: [site-config tests](../tests/unit/lib/site-config.test.ts) and homepage browser tests still expect Home-only navigation, while current source exposes category links. The [shell test](../tests/unit/components/page-shell.test.tsx) expects a trim test ID absent from the current shell, whose top trim is commented out. These discrepancies predate this documentation and should be reconciled in implementation work.

## CI

[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) runs two frontend jobs on
every pull request into `main`, on the Node version in [`.nvmrc`](../.nvmrc):

- `Frontend (eslint, tsc, vitest, build)`: `npm run lint`, `npm run typecheck`,
  `npm test`, then `npm run build` with the same settings as the image's build stage.
- `Frontend end-to-end (Playwright)`: installs Chromium and runs `npm run test:e2e`.
  Playwright starts `next dev` itself; the specs need no Django backend. The HTML report
  is uploaded only when the job fails. The whole suite takes under a minute locally.
