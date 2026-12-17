# TASK-6.0: Infrastructure Phase 6 (Swarm runtime and deploy script): completion summary

- **Feature:** [infrastructure design](../features/infrastructure/design.md) · [tasks](../features/infrastructure/tasks.md)
- **Phase:** 6 of 8 · **Branch:** `feature/infrastructure`
- **Completed:** 2026-12-16 · **Status:** all 8 sub-tasks done
- **Guides:** [deployment](../../infra/docs/deployment.md) · [architecture](../../infra/docs/architecture.md)

## What was implemented

Lostapp's `infra/swarm/` and `infra/tests/test_swarm_gateway.py` were the templates.
Nothing account-specific exists in them, and none was added.

| File | What it does |
| --- | --- |
| `infra/swarm/app.stack.yml` | One colour: `backend` (gunicorn ×2, 512M), `celery-worker` (512M) and `celery-beat` (256M, both 0 replicas until hand-over), `frontend` (`node server.js` ×2, 512M). Liveness healthchecks on `/livez` and `/api/live`. Network `afrourban-<colour>`, aliases `backend-<colour>` / `frontend-<colour>`, labels `co.afrourban.*`. No volumes. |
| `infra/swarm/edge.stack.yml` | `gateway` (nginx 1.28 ×2, joins `edge`, blue and green) and `cloudflared` ×2. No published ports. |
| `infra/swarm/data.stack.yml` | Valkey 8.1 on both colour networks as `valkey`, password from a Swarm secret, AOF, `maxmemory 256mb` `noeviction`, 384M, volume `afrourban_valkey`. |
| `infra/swarm/nginx/gateway.conf.template` | Public host → frontend only; `www` → 301; admin host → 403 without the Access header, `/admin/` and `/static/` → backend, else 404; unknown hosts → 444; `:8080/healthz`; `X-Afrourban-Color` on every routed answer. |
| `infra/swarm/env/backend.keys`, `frontend.keys` | Allow-lists from Shared contracts (`NAME` required, `NAME?` optional). |
| `infra/swarm/load-env.sh` | Byte-identical copy of lostapp's loader: exports `KEY=VALUE` lines without evaluating them. |
| `infra/swarm/deploy.sh` | `deploy`, `switch [colour]`, `swap`, `status`, `render-env`. |
| `infra/tests/` | `conftest.py`, `test_gateway.py`, `test_stacks.py`, `test_keys.py` (40 tests). |
| `Taskfile.yml` | `test:infra` now runs `poetry -P backend run pytest infra/tests`. |
| `infra/docs/` | New `deployment.md` and `architecture.md`; `AGENTS.MD` updated. |

## How a deploy runs (short version)

Data stack → pick idle colour → `migrate` with the new image → start the idle colour →
smoke test (backend readiness, frontend `/api/health`, home page) → switch the gateway →
check the gateway and the public URL report the new colour (switch back on failure) →
hand Celery over → keep or park the standby → prune unused secrets. The full,
step-by-step version is in [deployment.md](../../infra/docs/deployment.md#how-a-deploy-works).

## Decisions and deviations

1. **The backend `command` is written out.** In a Swarm or Compose service, setting
   `entrypoint` (needed for `load-env.sh`) makes Docker ignore the image's `CMD`. The
   stack therefore repeats the prod image's gunicorn command. If `backend/Dockerfile`'s
   `CMD` changes, change `app.stack.yml` too.
2. **Entrypoint chain** is `load-env.sh` → the image's `entrypoint` (waits for
   PostgreSQL) → the command, for the web services, the workers and the release job.
3. **`swap` subcommand added.** It is `switch` with no colour. The Rollback workflow
   (Phase 7, mode `swap`) calls it.
4. **Unknown hosts get 444** from their own `default_server`. Lostapp made the app server
   the default; here a request for a host we do not serve never reaches the frontend.
5. **Public and gateway checks use `/api/live`**, not `/api/health`: the readiness of the
   new colour was already proven by the smoke test, and these checks only need to prove
   which colour answered.
6. **The home page check accepts any status below 400** (as lostapp does), so a redirect
   on `/` would not fail a deploy. Readiness routes must return exactly 200.
7. **`task test:infra` was broken** by `poetry -C`, which also changes directory (the
   path `infra/tests` then pointed inside `backend/`). It now uses `poetry -P`.

## Validation

| Check | Result |
| --- | --- |
| `shellcheck infra/swarm/deploy.sh infra/swarm/load-env.sh` | clean |
| `poetry -P backend run pytest infra/tests` | 40 passed, 0 skipped (Docker running) |
| `task infra:validate` (Terraform fmt/validate/test, ShellCheck, infra tests) | passed |
| `diff` of `load-env.sh` against lostapp | identical |

The gateway tests ran a real `nginx:1.28-alpine` with stand-in upstreams on a throwaway
Docker network, which the tests removed afterwards. No other containers were touched.

**Not verified yet:** a real `docker stack deploy` on a Swarm. That needs the droplet
(Phase 8). `docker stack config` only proves the files render.

## Notes for later phases

- **Phase 7 (`deploy.yml`):** render both files with
  `SECRETS_JSON: ${{ toJSON(secrets) }}` and `VARS_JSON: ${{ toJSON(vars) }}`, then call
  `deploy.sh deploy` with `TUNNEL_TOKEN` from `CLOUDFLARE_TUNNEL_TOKEN`,
  `CF_ACCESS_CLIENT_ID/SECRET`, `VALKEY_PASSWORD`, the hostname variables, `PUBLIC_URL`,
  the replica counts and `STANDBY`. `rollback.yml` calls `deploy.sh swap`, or the normal
  deploy for `version`. The script writes `target_color` and `previous_color` to
  `GITHUB_OUTPUT`. The runner needs `jq` (present on GitHub's Ubuntu images).
- **Phase 7 (`ci.yml`):** the infra job can run `task infra:validate`; it needs Docker,
  ShellCheck, Terraform and the backend Poetry environment (for pytest and PyYAML).
- **Phase 8:** `infra/docs/deployment.md` gets the one-time set-up and first-deploy
  sections; the "Status" note at its top should then be removed.
