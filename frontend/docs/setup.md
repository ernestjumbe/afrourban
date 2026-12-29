# Frontend setup

## Prerequisites

- Node.js 24 LTS (`engines.node >=24` in [package.json](../package.json); [.nvmrc](../.nvmrc) says `24`) and npm 11. With nvm: `nvm use`. With Homebrew: `brew install node@24`, then put `/opt/homebrew/opt/node@24/bin` first on `PATH` for this project.
- npm 11 blocks dependency install scripts by default. `esbuild`, `sharp` and `unrs-resolver` only run checks there; the prebuilt binaries install without them, so leave them blocked.
- The repository checkout and its committed [npm lockfile](../package-lock.json).
- A running Django API only when exercising registration or verification, not for rendering the homepage. Use the [project README](../../README.md) for backend setup.

## Getting started

From the repository root:

```bash
cd frontend
npm ci
NODE_ENV=development FRONTEND_PORT=3030 SITE_URL=http://localhost:3030 npm run dev -- --hostname 0.0.0.0 --port 3030
```

Open the configured site URL. Next.js does not automatically use `FRONTEND_PORT` as its listening port: pass the matching `--port`.

## Configuration

[env.ts](../src/lib/env.ts) validates and caches these server runtime variables:

| Variable | Current behavior |
| --- | --- |
| `NODE_ENV` | Required: `development`, `test`, or `production`. |
| `SITE_URL` | Required URL. Outside production its parsed port must match `FRONTEND_PORT`. |
| `FRONTEND_PORT` | Defaults to 3030. Development and test: 3030 through 4000. Production: any TCP port (the container uses 3000). |
| `API_URL` | Optional for the shell, required by login, registration, and verification; include Django's `/api/v1` prefix and omit the trailing slash. |
| `AUTH_SECRET` | Encrypts the Auth.js session cookie. Required for login; without it public pages still work and login reports a configuration error. Generate one with `openssl rand -base64 33`. |
| `AUTH_TRUST_HOST` | Read by Auth.js; set to `true` when running a production build behind a proxy or in a container. Default false. |
| `RELEASE_ID` | Optional. The deployed image tag (`sha-<commit>`), shown in the footer and sent to Sentry. Defaults to `dev`. |
| `SENTRY_FRONTEND_DSN` | Optional. Turns on server-side Sentry ([instrumentation.ts](../src/instrumentation.ts)); unset means Sentry never loads. The browser's errors go through Tag Manager ([Sentry](../../docs/features/google-tag-manager/sentry.md)). |
| `NEXT_PUBLIC_EVENTS_AND_BRAND_SPACES_ENABLED` | Optional, read at build time by [features.ts](../src/lib/features.ts), not `env.ts`. `true` opens events and Brand Spaces; set the backend's switch too. |
| `NEXT_PUBLIC_GTM_ID` | Optional, read at build time by [tag-manager.ts](../src/lib/tag-manager.ts), not `env.ts`. AfroUrban's Google Tag Manager container; empty means no tags and no cookie banner, a wrong format fails the build. See [Tag Manager](../../docs/features/google-tag-manager/launch.md). |
| `SENTRY_ENVIRONMENT` | Optional Sentry environment name; defaults to `production`. |

Production reads these from the stack: the full list, with required keys marked, is `infra/swarm/env/frontend.keys` (infrastructure Phase 6). The stack itself sets `NODE_ENV`, `API_URL`, `FRONTEND_PORT=3000` and `RELEASE_ID`.

Port rules per mode:

| Mode | `FRONTEND_PORT` | `SITE_URL` port must match |
| --- | --- | --- |
| development / test | 3030–4000 | yes |
| production | 1–65535 | no (public URL is `https://afrourban.co`, the container listens on 3000) |

Use environment injection or uncommitted Next.js environment files. Never expose backend URLs or credentials through public client variables. Outside production, the port check treats a URL without an explicit port as port 80, including HTTPS URLs.

## Development workflow

Keep the environment consistent across development, builds, and startup:

```bash
NODE_ENV=production FRONTEND_PORT=3030 SITE_URL=http://localhost:3030 npm run build
NODE_ENV=production FRONTEND_PORT=3030 SITE_URL=http://localhost:3030 npm run start -- --hostname 0.0.0.0 --port 3030
```

## Container image

[frontend/Dockerfile](../Dockerfile) (build context `frontend/`) has `dev` (`next dev`,
used by the local Compose stack with a bind mount) and `prod` targets. `prod` copies
the standalone output, `.next/static` and `public/` onto `node:24-alpine` and runs
`node server.js` as user `node` on port 3000. Pass `RELEASE_ID` as a build argument:
prerendered pages bake it in at build time. They also bake in `SITE_URL`, which link previews
need; the build argument defaults to `https://afrourban.co`, so change it when the domain changes.

```bash
docker build --target prod --build-arg RELEASE_ID=sha-local -t afrourban-frontend:local frontend
```

The production image runs the standalone server: `node .next/standalone/server.js`, which listens on `PORT` and `HOSTNAME` (not `FRONTEND_PORT`). Health routes: `/api/live` (liveness) and `/api/health` (readiness); see [architecture](architecture.md#health-routes). Restart the server after changing cached runtime settings. Follow [testing](testing.md) for quality commands and [the existing frontend README](../README.md) for the original workspace entrypoint.
