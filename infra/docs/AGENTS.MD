# Infrastructure (`infra/`)

Everything that runs AfroUrban outside a developer's native processes: the local
Compose stack, the production host image (Packer, Ansible), Terraform, the Swarm
stacks and the deploy script. Drive it through the root
[Taskfile](../../Taskfile.yml): `task up`, `task down`, `task logs`, `task migrate`
(`ENV` defaults to `local`).

Design: [infrastructure design](../../docs/features/infrastructure/design.md) ·
[task list](../../docs/features/infrastructure/tasks.md).

## Quick reference

- **Stack**: Docker Compose (local and prod-image smoke test). Production runs on
  a single-node Docker Swarm on DigitalOcean behind Cloudflare.
- **Images**: [backend/Dockerfile](../../backend/Dockerfile) (`dev`, `prod`) and
  [frontend/Dockerfile](../../frontend/Dockerfile) (`dev`, `prod`). Each app owns its
  image; the build context is the app folder.
- **Compose**: [base](../docker-compose.yml) plus one override,
  [local](../docker-compose.local.yml) or [production](../docker-compose.production.yml).
- **Env files**: `env/.env.<ENV>`, copied from the committed `env/*.example`
  templates ([reference list](../env/.env.example)).

## Structure

- `docker-compose.yml`: services shared by every override (`db`, `valkey`,
  `mailpit`, `backend`, `celery-worker`, `celery-beat`, `frontend`), healthchecks and
  start order.
- `docker-compose.local.yml`: `dev` targets, bind mounts, published ports, Flower.
- `docker-compose.https.yml` and `nginx/local/`: optional local HTTPS gateway layered
  on the local override (`task up:https`); certificates are git-ignored.
- `docker-compose.production.yml`: `prod` targets against the local services, for
  smoke-testing images only.
- `env/`: `*.example` templates are committed; every other file there is
  git-ignored. Never commit or print real values.
- Container start scripts live with the backend: [backend/docker/](../../backend/docker/).
- `packer/droplet.pkr.hcl`: builds the hardened Ubuntu 24.04 snapshot
  `afrourban-hardened-*` by running `ansible/site.yml`.
- `ansible/`: roles `hardening` (shared with other projects, kept byte-identical;
  never edit here), `docker`, `do_agent`, `swarm_host`; playbooks `site.yml`,
  `hardening.yml`, `swarm.yml`, `security_audit.yml`; AfroUrban values in
  `group_vars/all.yml`; `inventory/production.ini.example` (the real `.ini` is
  git-ignored, and `ansible.cfg` loads only `inventory/production.ini`).
- `terraform/`: DigitalOcean (VPC, firewalls, droplet, PostgreSQL, Spaces),
  Cloudflare (tunnel, DNS adoption, Access for admin and the pre-launch site, Resend
  records) and the GitHub `production` environment, one file per concern;
  `*.example` inputs, `scripts/` (`init-database.sh`, `list-dns-records.sh`),
  `tests/plan.tftest.hcl` (offline, mocked providers).
- `swarm/`: production runtime. `app.stack.yml` (one colour: backend, celery-worker,
  celery-beat, frontend), `edge.stack.yml` (gateway nginx + cloudflared),
  `data.stack.yml` (Valkey), `nginx/gateway.conf.template` (routing),
  `env/backend.keys` and `env/frontend.keys` (settings allow-lists), `load-env.sh`
  (loads a settings file without evaluating it) and `deploy.sh` (`deploy`, `switch`,
  `swap`, `status`, `render-env`).
- `tests/`: pytest suite for the gateway (real nginx in Docker), stack files and
  allow-lists (`task test:infra`; Docker tests skip without a daemon).
- The GitHub Actions workflows that drive this folder live in
  [`.github/workflows/`](../../.github/workflows/): `ci.yml` (pull requests),
  `cd.yml` (`v*` tags), `deploy.yml` (reusable deploy job), `rollback.yml` (manual).

## Documentation

- [Setup](setup.md): prerequisites, commands, services and ports, env files,
  prod-image smoke test, troubleshooting.
- [Deployment](deployment.md): how a blue/green deploy works step by step, liveness
  vs readiness, expand/contract migrations, the CI → CD → deploy pipeline and
  releasing, settings allow-lists, rolling back, `deploy.sh` reference.
- [Architecture](architecture.md): why Swarm blue/green, stacks and networks, routing
  table, capacity, settings flow.
- [Deployment, one-time set-up](deployment.md#one-time-manual-set-up-first-deploy):
  the ordered checklist from accounts to the first deploy, checks, and
  [launch](deployment.md#launch).
- [DigitalOcean](digitalocean.md): what gets created, building the host image,
  Terraform (credentials, remote state, adopting DNS records, launch switch),
  re-applying hardening, preparing Swarm.
- [Rebuilding production](rebuild-production.md): where the data lives, replacing the
  droplet, restoring the database, tearing down.
- [Backend setup](../../backend/docs/setup.md) and
  [frontend setup](../../frontend/docs/setup.md).
- [Project setup](../../docs/setup.md): native or container workflow.

## Key concepts

- Liveness and readiness are separate. Container healthchecks use liveness
  (`/livez` on the backend, `/api/live` on the frontend), so a database outage never
  gets healthy containers restarted. Readiness (`/api/v1/health/ready/`,
  `/api/health`) is for deploy smoke tests.
- Migrations are never generated in containers. The local `start` script applies
  them; the production smoke test (and production) runs `migrate` as its own step.
- Celery uses Valkey database 5; the Django cache uses database 0.
- `task up` refreshes the frontend's anonymous `node_modules` volume from the image,
  so dependency changes need only a rebuild.
- Terraform owns every production secret and writes them to the GitHub `production`
  environment; nothing is set by hand there. Real tfvars, `backend.hcl` and state are
  git-ignored and must never be printed or committed.
- Production is blue/green: a deploy migrates (expand/contract only), starts the idle
  colour, smoke-tests its readiness, switches the gateway and checks the public URL's
  `X-Afrourban-Color` header, then hands Celery over. Any failed check leaves or puts
  traffic back on the old colour.
- A setting reaches a production container only if its name is in
  `swarm/env/backend.keys` or `swarm/env/frontend.keys`. The frontend list never holds
  backend secrets (`tests/test_keys.py`).
- The public hostnames only ever reach the frontend; Django is reachable from outside
  only on the admin hostname, behind Cloudflare Access: `/admin/`, the Wagtail CMS
  (`/cms/`, `/documents/`), `/static/`, and two API paths for the quiz tool
  (`/api/v1/admin/quizzes/…`, `/api/v1/auth/token/`) with its own service token.
- Production deploys only from `v*` tags: the GitHub `production` environment admits
  nothing else, with no reviewers. CD and Rollback must be run from a `v*` tag. Images
  are tagged `sha-<commit>`, built once and reused by re-runs and rollbacks.
- CI does not run again for a tagged commit already on `main`: it ran on the pull
  request. That relies on CI being a required check on `main`.
- The droplet holds no irreplaceable data: PostgreSQL and media are managed services
  protected by `prevent_destroy`, so a broken droplet is replaced, not repaired
  ([rebuild](rebuild-production.md)).
