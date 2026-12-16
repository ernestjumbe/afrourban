# Deployment: Docker Swarm blue/green behind Cloudflare

How a release reaches production, what is checked before traffic moves, and how to
roll back. For why it is built this way and how requests are routed, read
[architecture](architecture.md). Building the host and running Terraform are in
[DigitalOcean](digitalocean.md).

> **Status (2026-12-16).** The Swarm stacks, `deploy.sh` (Phase 6) and the GitHub Actions
> workflows (Phase 7) exist. Production has not been provisioned yet: the first real
> deploy is Phase 8. Until Terraform has run, CD does nothing (it waits for the
> `PRODUCTION_ENABLED` repository variable).

## Overview

```text
            v* tag pushed
                 │
   GitHub Actions (cd.yml): build images → GHCR (sha-<commit>)
                 │  SSH as `deploy` (docker system dial-stdio only)
                 ▼
   infra/swarm/deploy.sh deploy ───────────────────────────────────────────┐
                                                                            │
   Droplet (single-node Swarm)                                              │
   ┌──────────────────────────────────────────────────────────────────┐    │
   │ afrourban-edge:  cloudflared ×2 ──► gateway (nginx) ×2           │◄───┘ switch
   │                                        │ ACTIVE_COLOR             │
   │                      ┌─────────────────┴─────────────────┐       │
   │ afrourban-blue:  frontend ×2, backend ×2, worker, beat           │
   │ afrourban-green: frontend ×2, backend ×2, worker, beat (standby) │
   │ afrourban-data:  valkey (on both colour networks)                │
   └──────────────────────────────────────────────────────────────────┘
        │ private VPC                    │ HTTPS
   Managed PostgreSQL 17           DigitalOcean Spaces (media)
```

Two complete copies of the app, **blue** and **green**, run side by side. The gateway
sends every request to one of them (the *live* colour). A deploy replaces the other one
(the *idle* colour), checks it, and only then moves the gateway over.

## Files

| File | What it is |
| --- | --- |
| [`swarm/app.stack.yml`](../swarm/app.stack.yml) | One colour: `backend`, `celery-worker`, `celery-beat`, `frontend` |
| [`swarm/edge.stack.yml`](../swarm/edge.stack.yml) | `gateway` (nginx) and `cloudflared`, shared by both colours |
| [`swarm/data.stack.yml`](../swarm/data.stack.yml) | Valkey (cache and Celery broker), shared by both colours |
| [`swarm/nginx/gateway.conf.template`](../swarm/nginx/gateway.conf.template) | Routing rules ([architecture](architecture.md#routing)) |
| [`swarm/env/backend.keys`](../swarm/env/backend.keys), [`frontend.keys`](../swarm/env/frontend.keys) | Allow-lists: the only settings each service receives |
| [`swarm/load-env.sh`](../swarm/load-env.sh) | Loads a service's settings file at container start |
| [`swarm/deploy.sh`](../swarm/deploy.sh) | `deploy`, `switch`, `swap`, `status`, `render-env` |
| [`tests/`](../tests/) | Gateway, stack and allow-list tests (`task test:infra`) |
| [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) | Quality gates on every pull request into `main` |
| [`.github/workflows/cd.yml`](../../.github/workflows/cd.yml) | On a `v*` tag: build the images, then deploy |
| [`.github/workflows/deploy.yml`](../../.github/workflows/deploy.yml) | Reusable: opens SSH, runs `deploy.sh deploy` or `swap`, closes SSH |
| [`.github/workflows/rollback.yml`](../../.github/workflows/rollback.yml) | Manual: `swap` or redeploy an older `version` |

## How a deploy works

`deploy.sh deploy` does these steps in order. Traffic moves only after every check has
passed, so **a failed deploy leaves the live colour untouched**.

1. **Settings.** Before the deploy, `deploy.sh render-env` writes one settings file per
   service from the GitHub `production` environment, keeping only the names listed in the
   allow-lists. Each file becomes a Swarm secret named after its content
   (`afrourban_backend_env_<hash>`).
2. **Shared objects.** The overlay networks `afrourban-blue` and `afrourban-green` and the
   volume `afrourban_valkey` are created if missing.
3. **Data stack.** Valkey (`afrourban-data`) is deployed. If nothing about it changed,
   Swarm leaves it running.
4. **Pick the idle colour.** The colour the gateway does not serve. On the very first
   deploy that is blue.
5. **Release job.** A one-off container runs `python manage.py migrate --noinput` with
   the **new** backend image and settings, while the live colour keeps serving. See
   [expand/contract](#what-is-and-isnt-bluegreen): the old code must still work after it.
6. **Deploy the idle colour** with the new images. Workers and beat start at 0 replicas.
   The script waits until every backend and frontend task is running and healthy.
7. **Smoke test** from inside that colour's own network:
   - backend `GET /api/v1/health/ready/` must return 200 (PostgreSQL and Valkey reachable)
   - frontend `GET /api/health` must return 200 (frontend can reach the backend)
   - frontend `GET /` must answer below 400
8. **Switch.** The gateway's `ACTIVE_COLOR` is changed with a rolling, start-first update,
   so a healthy gateway is serving at every moment. Then:
   - a job checks the gateway's `/healthz` says the new colour and that `/api/live`
     comes back with `X-Afrourban-Color: <new colour>`
   - if `PUBLIC_URL` is set, the runner fetches `PUBLIC_URL/api/live` **through
     Cloudflare** and checks the same header. While the site is behind Cloudflare Access
     it sends the deploy service token (`CF_ACCESS_CLIENT_ID` / `CF_ACCESS_CLIENT_SECRET`).

   If either check fails, the gateway is switched straight back and the deploy fails.
9. **Celery hand-over.** The old colour's worker and beat are scaled to 0 first, then the
   new colour's worker (`WORKER_REPLICAS`) and beat (1) start. Two beats never run at
   once, so scheduled jobs (such as the daily account-deletion purge) never run twice.
10. **Standby.** With `STANDBY=running` (the default) the old colour's web services stay
    up, so a switch back takes seconds. With `STANDBY=stopped` they are scaled to 0 to
    save memory.
11. **Clean-up.** Settings secrets and configs that no service uses any more are removed.
    Swarm refuses to remove one in use, so the standby keeps its own.

### Liveness and readiness

Two kinds of check, kept apart on purpose:

- **Liveness** is Swarm's `healthcheck`, every 10 seconds. It asks "is the process
  serving?". A failure makes Swarm restart the container, so it must not touch the
  database: otherwise a database hiccup would get every healthy container restarted.
  - backend: `/livez`, answered in the WSGI layer before Django ([`config/wsgi.py`](../../backend/config/wsgi.py))
  - frontend: `/api/live`, which never calls Django
  - gateway: `:8080/healthz`
- **Readiness** is checked only by `deploy.sh` before a switch. It asks "are the
  dependencies reachable?".
  - backend: `/api/v1/health/ready/` runs `SELECT 1` and a cache `PING`
  - frontend: `/api/health` calls the backend's readiness route

A database outage therefore shows up as errors and a failing readiness check, never as
a restart loop.

`RELEASE_ID` (the `v*` tag, or `manual-<timestamp>` for a hand-run deploy) reaches the
backend as `SENTRY_RELEASE` and the frontend as `RELEASE_ID`, which the footer shows.

### What is and isn't blue/green

- **Web traffic** (frontend and admin) is fully blue/green, with an instant switch back.
- **The database is shared.** Migrations run before the switch and a rollback does not
  undo them. Every migration must work with the previous release's code. This is called
  **expand/contract** (also in [backend setup](../../backend/docs/setup.md)):
  - add columns as nullable or with a default
  - rename = add the new column, backfill, switch the code, drop the old column in a
    *later* release
  - drop a column or table only once no live or standby release reads it
- **Celery hands over** instead of overlapping. A task queued by the new code but run
  after a rollback runs on the old code, so task arguments must stay compatible too.
- **Valkey and Spaces are shared.** Valkey runs in `afrourban-data` on both colour
  networks as `valkey`, with append-only storage, `maxmemory 256mb` and `noeviction` (a
  full Valkey refuses writes instead of dropping queued tasks). It is not blue/green:
  changing its image or password restarts it, which briefly interrupts Celery and the
  cache.

## The pipeline: CI → CD → deploy

**Production deploys only from `v*` tags.** The GitHub `production` environment has a
deployment policy that admits tags matching `v*` and nothing else, and no required
reviewers (design decision 2). A workflow run from any other ref never receives the
environment's secrets, and `cd.yml` and `rollback.yml` stop such a run in their first job
with a clear error.

```text
pull request ──► ci.yml (backend, frontend, e2e, infra, images)
                     │ merge (make CI a required check on main)
                     ▼
git tag v0.2.0 && git push origin v0.2.0
                     │
                cd.yml: Plan ──► CI again only if the commit is not on main
                     │
                Build: ghcr.io/<owner>/afrourban-{backend,frontend}:sha-<commit>
                     │   (skipped when the image already exists)
                     ▼
                deploy.yml (environment: production, queue "deploy-production")
                     1. check inputs and that Terraform has provisioned production
                     2. log in to GHCR (credentials go to Swarm, not the droplet)
                     3. open TCP 22 on the deploy firewall to this runner's IP only
                     4. write the deploy key and the pinned host key
                     5. DOCKER_HOST=ssh://deploy@<DROPLET_IP>, wait for Swarm
                     6. deploy.sh render-env, then deploy.sh deploy
                     7. always: deploy.sh status, close TCP 22, delete the key files
```

| Workflow | Runs on | What it does |
| --- | --- | --- |
| `ci.yml` | pull request into `main`; called by `cd.yml` | **backend:** Ruff, mypy, missing migrations, pytest (SQLite). **frontend:** ESLint, `tsc`, Vitest, `next build`. **e2e:** Playwright against `next dev`; the specs need no Django. **infra:** `terraform fmt`, `validate` and `test`, ShellCheck, `infra/tests`. **images:** `docker build --target prod` for both apps, not pushed. |
| `cd.yml` | push of a `v*` tag; **Run workflow** from a `v*` tag | Plan → CI (only for a commit not on `main`) → build and push the images → `deploy.yml` with `mode: deploy`. |
| `deploy.yml` | called only | The steps in the diagram. Its job summary shows the release, both images and the previous colour. |
| `rollback.yml` | **Run workflow**, from a `v*` tag | `swap` or `version`, see [Rolling back](#rolling-back). |

### Releasing

1. Merge the pull request into `main` once CI is green.
2. Tag the merge commit and push the tag:

   ```bash
   git switch main && git pull
   ```

   ```bash
   git tag -a v0.2.0 -m "v0.2.0" && git push origin v0.2.0
   ```

3. Watch **Actions → CD**. The run's summary names the new live colour.

A tag on a commit that is not on `main` (a hotfix branch, for example) also works: CD
runs CI first and builds nothing until it passes.

### Images

- Images are tagged by commit (`sha-<full commit>`), not by release. A commit's images
  are built once: a re-run, a second tag on the same commit, and a rollback all reuse
  them, so a rollback runs exactly the bytes that ran before.
- The frontend's `RELEASE_ID` is baked into the prerendered pages at build time. A second
  tag on the same commit reuses the image, so those pages show the first tag;
  server-rendered pages show the tag being deployed.
- The first push creates the `afrourban-backend` and `afrourban-frontend` packages in
  GHCR, private and linked to the repository through the image's `source` label.

### Why a commit on `main` is not tested again

CI ran on its pull request. That only holds if CI is a **required check** on `main`:
add a branch ruleset in GitHub (Settings → Rules → Rulesets) that requires the jobs
`Backend (ruff, mypy, pytest)`, `Frontend (eslint, tsc, vitest, build)`,
`Frontend end-to-end (Playwright)`, `Infra (terraform, shellcheck, infra tests)` and both
`Images (docker build, not pushed)` jobs. Until then, tag only commits whose pull request
showed green CI.

## Settings and secrets

- Terraform writes every value into the GitHub `production` environment
  ([`terraform/github.tf`](../terraform/github.tf)). Nothing is typed into the GitHub UI.
- A name reaches a service **only if it is listed** in
  [`env/backend.keys`](../swarm/env/backend.keys) or
  [`env/frontend.keys`](../swarm/env/frontend.keys). `NAME` is required (the deploy stops
  if it is missing or empty), `NAME?` is optional.
- The frontend list must never contain database, storage, email or Django secrets.
  [`tests/test_keys.py`](../tests/test_keys.py) fails if it does.
- [`load-env.sh`](../swarm/load-env.sh) reads the settings file line by line and exports
  each `KEY=VALUE` **without evaluating it**, so values may contain spaces, quotes or `$`.
  A value can't contain a line break (`render-env` refuses it).
- Values under `environment:` in `app.stack.yml` win over the settings file:
  `DJANGO_ENV=production`, `DJANGO_SETTINGS_MODULE`, `SENTRY_RELEASE`, and for the
  frontend `NODE_ENV`, `FRONTEND_PORT=3000`, `API_URL=http://backend:8000/api/v1` and
  `RELEASE_ID`.
- **Changing a value:** edit the tfvars, `terraform apply`, then deploy again. The new
  value becomes a new Swarm secret; the standby keeps the old one, so a switch back
  restores the old configuration too.
- **Adding a new setting:** add it to Terraform (`app_settings` or `app_secrets`) **and**
  to the right keys file, in the same pull request.

## Rolling back

Use **Actions → Rollback → Run workflow**. Under **Use workflow from**, open the
**Tags** tab and pick a `v*` tag (the release that is live now is fine): production is
tags-only, and a run from `main` stops in its first job. Then choose the mode:

| Mode | What happens | When |
| --- | --- | --- |
| `swap` | Traffic goes back to the standby colour, after the same smoke, switch and public checks. Seconds when the standby is running; with `STANDBY=stopped` it is started first. | The release just deployed is bad. Works until the next deploy replaces the standby. |
| `version` + a `v*` tag in **version** | A normal blue/green deploy of that release's images (never rebuilt). The run fails if CD never built them. | Anything older than the standby. |

A switch back does **not** undo migrations (see expand/contract above).

### By hand

From a trusted IP, as the admin user (it is in the `docker` group). The values come from
`terraform output` and the GitHub `production` environment; never paste them into chat
or commit them.

```bash
export DOCKER_HOST=ssh://afrourban@<droplet_ip>
infra/swarm/deploy.sh status
```

```bash
TUNNEL_TOKEN=... APP_HOSTNAMES=afrourban.co PRIMARY_HOSTNAME=afrourban.co \
  REDIRECT_HOSTNAMES=www.afrourban.co ADMIN_HOSTNAME=admin.afrourban.co \
  PUBLIC_URL=https://afrourban.co CF_ACCESS_CLIENT_ID=... CF_ACCESS_CLIENT_SECRET=... \
  infra/swarm/deploy.sh swap
```

`swap` and `switch` re-deploy the edge stack, so they need the same edge inputs as a
deploy. `switch blue` or `switch green` names the colour instead of taking the other one.

## `deploy.sh` reference

| Input | Needed by | Meaning |
| --- | --- | --- |
| `BACKEND_IMAGE`, `FRONTEND_IMAGE` | deploy | Image references (`ghcr.io/ernestjumbe/afrourban-*:sha-<commit>`) |
| `BACKEND_ENV_FILE`, `FRONTEND_ENV_FILE` | deploy | Files written by `render-env` |
| `VALKEY_PASSWORD` | deploy | Valkey password (stored as a Swarm secret) |
| `TUNNEL_TOKEN` | deploy, switch | Cloudflare Tunnel connector token |
| `APP_HOSTNAMES`, `PRIMARY_HOSTNAME` | deploy, switch | Site hostnames (space-separated) and the canonical one |
| `REDIRECT_HOSTNAMES`, `ADMIN_HOSTNAME` | optional | `www` host(s) that redirect; the admin host |
| `PUBLIC_URL` | optional | Enables the public check through Cloudflare |
| `CF_ACCESS_CLIENT_ID`, `CF_ACCESS_CLIENT_SECRET` | optional | Deploy service token, needed for the public check while the site is behind Access |
| `RELEASE_ID` | optional | Shown in the footer and Sentry; default `manual-<timestamp>` |
| `BACKEND_REPLICAS`, `FRONTEND_REPLICAS`, `WORKER_REPLICAS` | optional | 2, 2, 1 |
| `STANDBY` | optional | `running` (default) or `stopped` |
| `READY_TIMEOUT`, `JOB_TIMEOUT` | optional | 300 s, 900 s |
| `SECRETS_JSON`, `VARS_JSON` | render-env | `toJSON(secrets)` and `toJSON(vars)` of the environment |

In GitHub Actions the script writes collapsible log groups, error annotations, a step
summary and the outputs `target_color` and `previous_color`.

## Checks

```bash
task test:infra
```

```bash
shellcheck infra/swarm/*.sh
```

`task test:infra` renders the gateway in a real `nginx:1.28-alpine` container, runs
`nginx -t`, sends requests for every routing rule, runs `docker stack config` on each
stack and tests the allow-lists, `render-env` and `load-env.sh`. Tests that need Docker
are skipped when no Docker daemon is running. `task infra:validate` runs these plus the
Terraform checks.
