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
- [Homepage](../tests/e2e/homepage.spec.ts) and [startup](../tests/e2e/local-startup.spec.ts) checks cover rendering, mobile overflow, and an API-blocked homepage, the main menu pages, the login prompt on the lists, the phone menu, search, and that the day theme survives a reload.
- [Registration browser checks](../tests/e2e/registration.spec.ts) cover shell/form rendering, default passkey selection, empty-submit behavior, and error-free page loads. They do not complete registration, email delivery, or WebAuthn.
- [Account deletion browser checks](../tests/e2e/account-deletion.spec.ts) cover the signed-out redirect from `/settings/account`, both cancel-page states, and the homepage notice. Signed-in flows call Django from the server and are not covered here.
- Account deletion unit tests: [actions, schemas and error mapping](../tests/unit/settings/account-deletion.test.ts), [form behavior](../tests/unit/settings/delete-forms.test.tsx), and [the Django client calls](../tests/unit/lib/auth/account-deletion-client.test.ts).
- [Share preview tests](../tests/unit/share/share.test.ts): every page has share tags and a call to action, the images are drawn, and their colours match the tokens.
- Infrastructure unit tests: [liveness](../tests/unit/api/live-route.test.ts) and [readiness](../tests/unit/api/health-route.test.ts) routes (mocked `fetch`, Node environment), [optional Sentry](../tests/unit/instrumentation.test.ts), production port rules in [env tests](../tests/unit/lib/env.test.ts), and the footer release ID in the [shell test](../tests/unit/components/page-shell.test.tsx).
- Tag Manager tags, which live in `docs/` and not in the site's code: [Google Analytics](../tests/unit/lib/analytics-tag.test.ts), [Sentry](../tests/unit/lib/sentry-tag.test.ts) and [PostHog](../tests/unit/lib/posthog-tag.test.ts).

- Account specs (`account-*.spec.ts`) and the [search spec](../tests/e2e/search.spec.ts) sign in against a real Django backend. They skip unless `E2E_DJANGO_MANAGE` is set to a command prefix that runs the backend's `manage.py`; each test creates fresh verified users with the DEBUG-only `create_test_user` command. Example with the managed dev server talking to a local backend on port 8010:

  ```bash
  FRONTEND_PORT=3031 API_URL=http://localhost:8010/api/v1 AUTH_TRUST_HOST=true \
  E2E_DJANGO_MANAGE="docker exec -i afrourban-backend-1 python manage.py" npm run test:e2e
  ```

  `PLAYWRIGHT_BASE_URL=https://localhost:<port>` also works (self-signed certificates are accepted for `https://localhost`). An nginx in front of Next.js needs `proxy_buffer_size`/`proxy_buffers` large enough for Auth.js session cookies (16k or more), or server actions that update the session fail with 502 "upstream sent too big header".

- [Session cookie tests](../tests/unit/lib/auth/session-cookie-writes.test.ts) run the real Auth.js through the proxy, `/api/auth/session` and `updateSession`. They also check that a payload posted to `/api/auth/session` cannot change the Terms flag or the username. `vitest.config.ts` inlines `next-auth` for them, because it imports `next/server` without an extension.
- [Member profiles](../tests/e2e/member-profiles.spec.ts): without Django, the login prompts. With Django, two members go from a follow request to an invite, a game, the profile and a block.
- [Quiz filters](../tests/e2e/quiz-filters.spec.ts): without Django, the login link keeps the filter. With Django, a member filters by topic, place and difficulty, opens a quiz, follows one of its tags, clears the filters and goes back.
- [Event bookmarks](../tests/e2e/event-bookmarks.spec.ts): without Django, the login prompt. With Django, a member bookmarks an event, finds it on their profile and in the account area and removes it, while a second member sees nothing.
- [Quiz bookmarks](../tests/e2e/quiz-bookmarks.spec.ts): without Django, the login prompt. With Django, a member bookmarks a quiz, finds it on their profile and in the account area, removes it and undoes that, while a second member sees nothing. It runs with events off too, and needs at least one published quiz.
- [Hosting](../tests/e2e/account-hosting.spec.ts): without Django, the login prompt. With Django, a member creates an event in Lagos with a browser in Los Angeles, uses its address for a second one, edits it and adds a cover, while another member is refused. The backend must have no `GEOAPIFY_API_KEY`: the test expects the message that search is not available, and tests must not call Geoapify.
- [Event change notifications](../tests/e2e/event-change-notifications.spec.ts): needs Django. A bookmarked event of the test's own changes, changes again and is removed, and the bell and `/notifications` say so. `djangoShell()` sends Python to `manage.py shell` for this, because no command edits an event.
- To check for session races, publish a Terms version in the test backend and repeat the account specs against a production build, where links are prefetched: `npx playwright test account-profile account-organizations --repeat-each=5 --workers=2`.

If Chromium is missing, install the configured browser with `npx playwright install chromium` before rerunning. Select a single file with `npm run test:e2e -- tests/e2e/registration.spec.ts`.

## CI

[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) runs two frontend jobs on
every pull request into `main`, on the Node version in [`.nvmrc`](../.nvmrc):

- `Frontend (eslint, tsc, vitest, build)`: `npm run lint`, `npm run typecheck`,
  `npm test`, then `npm run build` with the same settings as the image's build stage.
- `Frontend end-to-end (Playwright)`: installs Chromium and runs `npm run test:e2e`.
  Playwright starts `next dev` itself; the specs need no Django backend. The HTML report
  is uploaded only when the job fails. The whole suite takes under a minute locally.
