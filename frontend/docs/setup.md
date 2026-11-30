# Frontend setup

## Prerequisites

- Node.js `>=20.9.0` and npm, per [package.json](../package.json).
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
| `SITE_URL` | Required URL whose parsed port must match `FRONTEND_PORT`. |
| `FRONTEND_PORT` | Integer from 3030 through 4000; defaults to 3030. |
| `API_URL` | Optional for the shell, required by login, registration, and verification; include Django's `/api/v1` prefix and omit the trailing slash. |
| `AUTH_SECRET` | Encrypts the Auth.js session cookie. Required for login; without it public pages still work and login reports a configuration error. Generate one with `openssl rand -base64 33`. |
| `AUTH_TRUST_HOST` | Read by Auth.js; set to `true` when running a production build behind a proxy or in a container. Default false. |

Use environment injection or uncommitted Next.js environment files. Never expose backend URLs or credentials through public client variables. The current port check treats a URL without an explicit parsed port as port 80, including HTTPS URLs; do not assume production-origin validation is deployment-ready.

## Development workflow

Keep the environment consistent across development, builds, and startup:

```bash
NODE_ENV=production FRONTEND_PORT=3030 SITE_URL=http://localhost:3030 npm run build
NODE_ENV=production FRONTEND_PORT=3030 SITE_URL=http://localhost:3030 npm run start -- --hostname 0.0.0.0 --port 3030
```

Standalone output is configured, but these commands use the existing npm scripts rather than describing a complete deployment pipeline. Restart the server after changing cached runtime settings. Follow [testing](testing.md) for quality commands and [the existing frontend README](../README.md) for the original workspace entrypoint.
