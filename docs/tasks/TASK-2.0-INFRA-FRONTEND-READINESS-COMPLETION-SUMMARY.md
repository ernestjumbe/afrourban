# TASK-2.0: Infrastructure Phase 2 (frontend production readiness): completion summary

- **Feature:** [infrastructure design](../features/infrastructure/design.md) · [tasks](../features/infrastructure/tasks.md)
- **Phase:** 2 of 8 · **Branch:** `feature/infrastructure`
- **Completed:** 2026-12-16 · **Status:** all 8 sub-tasks done

## What was implemented

| Area | Change | Files |
| --- | --- | --- |
| Runtime | Node 24 LTS (`engines.node >=24`, `.nvmrc`), `@types/node ^24` | `frontend/package.json`, `frontend/package-lock.json`, `frontend/.nvmrc` |
| Config | production accepts any TCP port and a portless `SITE_URL`; development rules unchanged | `frontend/src/lib/env.ts` |
| Liveness | `GET /api/live` → `200 {"status":"ok"}`, no config or Django | `frontend/src/app/api/live/route.ts` |
| Readiness | `GET /api/health` → 200 only when Django `/health/ready/` answers 200 within 3 s, else 503 | `frontend/src/app/api/health/route.ts` |
| Proxy | health routes excluded from the Auth.js proxy matcher | `frontend/src/proxy.ts` |
| Sentry | optional, server-side only, from `SENTRY_FRONTEND_DSN` | `frontend/src/instrumentation.ts` |
| Release ID | footer shows `Release <RELEASE_ID>` (default `dev`) | `frontend/src/app/layout.tsx`, `frontend/src/components/page-shell.tsx` |

## Design decisions made during implementation

1. **Node 24 installed beside Node 22.** Homebrew `node@24` is keg-only, so the
   machine default is unchanged; use `nvm use` or put
   `/opt/homebrew/opt/node@24/bin` first on `PATH` for this project.
2. **npm 11 install scripts stay blocked.** `esbuild`, `sharp` and `unrs-resolver`
   only check for prebuilt binaries; lint, tests and `next build` all work without
   running them.
3. **Probes skip the proxy.** Without the matcher change, every healthcheck would
   run Auth.js and could touch session cookies.
4. **Readiness never forwards Django's body**, which names the failing dependency.
   Config errors count as "not ready" (503), not as a crash.
5. **No `sentry.*.config.ts` / `withSentryConfig`.** Server-side error capture only
   needs `instrumentation.ts`. There is no browser Sentry and no `NEXT_PUBLIC_*`
   DSN. `dataCollection` turns off user info, cookies (the Auth.js cookie holds the
   tokens) and request bodies (passwords).
6. **Release ID goes server → client as a prop.** `PageShell` is a client
   component, so the root layout reads `RELEASE_ID` and passes it down.

## Tests and gates

| Gate | Result |
| --- | --- |
| `npm run lint` | clean |
| `npm run typecheck` | clean |
| `npm run test` | 160 passed (146 before; +14 new) |
| `next build` | ok; `.next/standalone/server.js` present |
| Standalone smoke (production env, no backend) | `/api/live` 200, `/api/health` 503, footer `Release sha-test` |

New tests: `tests/unit/api/live-route.test.ts` (1), `tests/unit/api/health-route.test.ts` (5),
`tests/unit/instrumentation.test.ts` (3), 4 cases in `tests/unit/lib/env.test.ts`,
1 case in `tests/unit/components/page-shell.test.tsx`.

## Documentation updated

- `frontend/docs/setup.md`: Node 24, npm 11 install scripts, new variables, per-mode port rules, standalone server.
- `frontend/docs/architecture.md`: health routes and why they are separate, observability.
- `frontend/docs/AGENTS.MD`, `frontend/docs/testing.md`, root `AGENTS.md` stack line.

## Notes for later phases

- **Phase 3 (frontend image):**
  - Run with `node server.js` on `node:24` images. The standalone server listens on
    `PORT` and `HOSTNAME`, not `FRONTEND_PORT`, so set `PORT=3000` and
    `HOSTNAME=0.0.0.0` alongside `FRONTEND_PORT=3000`.
  - Copy `.next/static` and `public/` into the standalone folder.
  - Static pages (for example `/registration`) are prerendered at build time, so
    pass `RELEASE_ID` as a build argument too, or those pages show the build-time
    value.
- **Phase 3 and Phase 6 healthchecks:** containers use `/api/live`; `deploy.sh`'s
  smoke test uses `/api/health`.
- **Phase 7 (CI):** use Node 24 (`actions/setup-node` with `node-version-file: frontend/.nvmrc`).
