# Design: Production infrastructure for AfroUrban

**Status:** Implemented (production not yet provisioned) · **Last Updated:** 2026-12-16 (§10: decisions changed during implementation)
**Reference implementation:** `lostapp/infra` (Veyndra): Packer, Ansible, Terraform, Docker Swarm blue/green, Cloudflare Tunnel, GitHub Actions

## Context

AfroUrban can only run on a developer's machine today:

- `infra/docker-compose.local.yml` is the only working topology. PostgreSQL, Redis/Valkey and email are not part of it and must already be running somewhere else.
- `infra/docker/{development,staging,production}` contain old, broken images. They point at a missing `/entrypoint`, and their `start` scripts run `makemigrations` in production.
- `backend/config/settings/production.py` is empty.
- There is no production frontend image.
- There are no CI/CD workflows. `.github/` holds only speckit prompts.
- There is no Terraform, Packer or Ansible.

Our other project, lostapp, has a proven hosting setup:

- a hardened DigitalOcean droplet
- managed PostgreSQL
- a Spaces bucket
- single-node Docker Swarm with blue/green deploys behind a Cloudflare Tunnel
- GitHub Environments managed by Terraform
- CI → CD → deploy → rollback workflows

This feature copies that setup into AfroUrban and cuts it down to what AfroUrban needs:

- **Kept:** Django (WSGI/gunicorn), Celery worker and beat, the Next.js BFF, PostgreSQL, Valkey, media uploads and transactional email.
- **Dropped:** OpenSearch, Channels/WebSockets, Wagtail, Stripe, Mailgun and PostGIS.

The result is a repeatable, secure path from a git tag to **https://afrourban.co**.

### Decisions already made (user answers, 2026-12-15)

| Topic | Decision |
| --- | --- |
| Hosting model | Mirror lostapp fully: DigitalOcean, Packer/Ansible hardened image, Terraform, Swarm blue/green, Cloudflare Tunnel, GitHub Actions |
| Environments | **Production only.** Staging can be added later as a second Terraform environment. |
| Email | **Resend** |
| Domain | **`afrourban.co`**, already a zone in AfroUrban's own Cloudflare account. `www.afrourban.co` redirects to the apex. |
| Staff admin | **`admin.afrourban.co`** behind Cloudflare Access |
| Media | **DigitalOcean Spaces** via `django-storages` |
| Local stack | Rebuild it as a base file plus a local override, with Postgres, Valkey and Mailpit included. Delete the old `infra/docker/*` folders. |
| Monitoring | Optional Sentry for backend and frontend. It is off when the DSN is blank. |
| Runtimes | **Python 3.13** and **Node 24 LTS** everywhere: `pyproject`, images, CI. |
| Production gate | No required reviewers (private repo on GitHub Free). Only `v*` tags may deploy to production. |
| Pre-launch | The whole site sits behind Cloudflare Access until launch, managed in Terraform. |
| Accounts | **Only GitHub and DigitalOcean are shared with lostapp.** Cloudflare, Resend, Sentry and every other service use AfroUrban's own accounts. |

### Account boundaries (added 2026-12-15)

AfroUrban shares exactly two accounts with lostapp (Veyndra). Everything else belongs to AfroUrban alone. Copying lostapp's files must never copy an account ID, token, team domain or key.

| Service | Account | What this means for the design |
| --- | --- | --- |
| **DigitalOcean** | **Shared** with lostapp (same team) | Resources from both projects sit side by side, so nothing may clash or reach across. See the rules below this table. |
| **GitHub** | **Shared** owner `ernestjumbe` | One owner and one GHCR namespace. See the rules below this table. |
| **Cloudflare** | AfroUrban's own | Own account ID, own API token (`AFROURBAN_CLOUDFLARE_API_TOKEN`), own Zero Trust organisation and team domain (`<team>.cloudflareaccess.com`), own one-time-PIN login method, own tunnel. Nothing in `cloudflare.tf`, `access.tf` or `admin_access.tf` may refer to Veyndra's account, zone or Access apps. |
| **Resend** | AfroUrban's own | Own Resend account and team, own domain (`mail.afrourban.co`) and own sending-only API key. |
| **Sentry** | AfroUrban's own | Own organisation and projects (backend and frontend). The DSNs are passed in through `production.secrets.tfvars`. |
| **Anything added later** (analytics, payments, …) | AfroUrban's own | Default rule: a new third party gets an AfroUrban account unless this table is updated. |

**DigitalOcean rules (shared team):**

- **Own DigitalOcean Project.** Terraform creates a DigitalOcean Project named `afrourban-production` (`digitalocean_project` in `network.tf`, as lostapp does). Every AfroUrban resource is assigned to it.
- **Unique names.** Every resource name and tag starts with `afrourban-`: droplet, tags, firewalls, database cluster, VPC, Packer snapshot (`afrourban-hardened-*`) and Spaces buckets. Spaces bucket names are global, so they must be unique anyway.
- **Picking the snapshot.** The droplet's image lookup must filter on the `afrourban-hardened-` prefix, so it can never pick a Veyndra snapshot.
- **Firewalls that cannot cross over:**
  - Firewalls and managed-database firewalls target **AfroUrban's droplet tag only** (`afrourban-production-app`).
  - The deploy workflow edits **only** the AfroUrban deploy firewall, identified by its ID from Terraform output.
- **Non-overlapping VPC range.** VPC ranges must not overlap within a team and region. The shared team is `zimzimba`. Its `ams3` VPCs, checked on 2026-12-16, are `default-ams3` `10.110.0.0/20`, `test` `10.110.16.0/20`, `veyndra-production-vpc` `10.110.32.0/20` and `zimzimba` `10.0.0.0/24`. lostapp also keeps `10.110.48.0/20` for a future staging. AfroUrban uses **`10.120.32.0/20`** (with `10.120.48.0/20` held for a future staging). `vpc_ip_range` has no default, so it must be set in `production.tfvars`.
- **Separate tokens.** Create AfroUrban's own tokens and keys, even though the team is shared, so either project can be revoked without breaking the other:
  - DigitalOcean API token (`AFROURBAN_DIGITALOCEAN_TOKEN`, exported as `DIGITALOCEAN_TOKEN` when running Terraform)
  - Spaces admin key
  - deploy firewall token (custom scope: `firewall` read and update)
- **Separate Terraform state.** State lives in AfroUrban's own private Spaces bucket (`afrourban-terraform-state`), not in lostapp's state bucket.
- **Billing.** Costs show up on the shared team invoice. The DigitalOcean Project grouping is how AfroUrban's spend is told apart.

**GitHub rules (shared owner):**

- **Image names.** Images are `ghcr.io/ernestjumbe/afrourban-backend` and `ghcr.io/ernestjumbe/afrourban-frontend`. Package access is linked to the `afrourban` repository only.
- **Terraform token.** Terraform's GitHub token is a fine-grained personal access token scoped to **`ernestjumbe/afrourban` only**, with Administration, Environments, Secrets and Variables set to read and write. Do not reuse lostapp's token.
- **Repository-level settings.** Environments, secrets and variables are set at repository level. Do not use account-level secrets, which would be visible to both projects.
- **Runners.** GitHub Actions minutes come from the shared account's allowance. Use GitHub-hosted runners only; there are no self-hosted runners shared with lostapp.

---

## 1. Introduction / overview

We will add four layers. Each tool has one job:

| Layer | Tool | Directory | Job |
| --- | --- | --- | --- |
| Images | Docker | `backend/Dockerfile`, `frontend/Dockerfile` | One multi-stage Dockerfile per app, with a `dev` target and a `prod` target |
| Host image | Packer + Ansible | `infra/packer/`, `infra/ansible/` | Build a hardened Ubuntu 24.04 snapshot (`afrourban-hardened-<timestamp>`) |
| Cloud resources | Terraform | `infra/terraform/` | Create the VPC, firewalls, droplet, managed PostgreSQL, Spaces, Cloudflare tunnel/DNS/Access, the GitHub Environment and Resend DNS records |
| Runtime and release | Docker Swarm + GitHub Actions | `infra/swarm/`, `.github/workflows/` | Blue/green deploys, smoke tests, traffic switch, rollback |

```text
  pull request ──► CI ──► merge to main (CI required)
  push tag v1.2.3 ──► CD ──► build images (GHCR, tagged by commit) ──► deploy.yml ──► production (approval)

  visitor ──HTTPS──► Cloudflare ──tunnel──► cloudflared ──► gateway (nginx) ──► frontend-<ACTIVE_COLOR>
  staff   ──HTTPS──► Cloudflare Access ──► same tunnel ──► gateway (admin.afrourban.co) ──► backend-<ACTIVE_COLOR> /admin/ /static/
                                                              afrourban-edge stack      afrourban-blue | afrourban-green
                                     both colours ──► valkey (afrourban-data stack) · managed PostgreSQL (VPC) · Spaces (media)
```

**The public hostnames route only to the frontend.** Because the Next.js server is the BFF, the browser never calls Django. Django's `/api/v1/…`, `/api/docs` and `/admin/` are therefore not reachable on `afrourban.co`. Next.js calls Django over the colour's private overlay network at `http://backend:8000/api/v1`.

## 2. Goals

1. A tagged release (`vX.Y.Z`) reaches production through CI, CD and approval, with no manual commands on the server.
2. **No downtime on deploy.** Traffic switches only after the new colour passes health, smoke and public checks. A failed check leaves the live colour untouched.
3. **Rollback in seconds:** a `swap` back to the standby colour. A `version` rollback to any earlier tag never rebuilds images.
4. **Rebuildable infrastructure.** `terraform apply` plus the documented one-time steps can rebuild production from nothing. Data lives in managed PostgreSQL and Spaces, so replacing the droplet loses no user data.
5. **Hardened host:** key-only SSH as the `afrourban` user, UFW, fail2ban, auditd, AIDE, unattended upgrades and OpenSCAP. The droplet publishes **no** HTTP ports.
6. **Secrets never live in git or the GitHub UI.** Terraform writes them to the `production` GitHub Environment. `deploy.sh` filters them through allow-lists into Swarm secrets that are named by their content.
7. **The local stack starts with one command** (`task up`), including Postgres, Valkey and Mailpit.

## 3. User stories

- As a **developer**, I want to run `task up` and get a working stack with database, cache and mail, so that I don't have to install services by hand.
- As a **maintainer**, I want to push `v1.0.0` and approve it, so that production updates without SSH.
- As a **maintainer**, I want to run the Rollback workflow, so that a bad release is undone in seconds.
- As a **staff member**, I want to open `https://admin.afrourban.co/admin/`, confirm my email with a one-time code, and sign in to Django, without SSH or VPN.
- As a **visitor**, I want the site to keep working while a deploy happens.
- As an **operator**, I want to rebuild production from Terraform and the docs if the droplet is lost.

## 4. Functional requirements

### 4.1 Application images

1. `backend/Dockerfile` must be multi-stage, built with `backend/` as the build context.
   - **`dev` target:** Python 3.13 (`python:3.13-slim`), Poetry 2.2.1, main and dev dependencies, non-root user. It replaces `infra/docker/local/django/Dockerfile`.
   - **`prod` target:** main and prd dependencies only (gunicorn), no compilers, no curl, non-root user. Run `collectstatic` at build time.
   - **Default command:** `gunicorn config.wsgi:application -b 0.0.0.0:8000 --workers ${GUNICORN_WORKERS:-3} --timeout 30`.
2. The `prod` image must not run `makemigrations` or `migrate` on start. Migrations run only in the release job (§4.6).
3. `frontend/Dockerfile` must be multi-stage, with `deps`, `build`, a `dev` target and a `prod` target.
   - The `prod` target copies the `.next/standalone`, `.next/static` and `public` outputs and runs `node server.js` as a non-root user on port 3000.
   - `next.config.ts` already sets `output: 'standalone'`.
   - Base image is Node 24 LTS (`node:24-alpine`). `package.json` `engines.node` becomes `>=24`, and a `.nvmrc` pins `24`.
   - `pyproject.toml` changes from `python = "^3.11"` to `python = "^3.13"`, and `poetry.lock` is regenerated. Last Updated: 2026-12-15.
4. Images are pushed to GHCR, tagged by commit:
   - backend: `ghcr.io/ernestjumbe/afrourban-backend:sha-<sha>`
   - frontend: `ghcr.io/ernestjumbe/afrourban-frontend:sha-<sha>`
   - An existing tag is never rebuilt.
   - The frontend is built once, because there is one environment and no `NEXT_PUBLIC_*` values today. If `NEXT_PUBLIC_*` values are added later, switch to per-environment tags as lostapp does.
5. Delete the old `infra/docker/development/`, `infra/docker/staging/`, `infra/docker/production/` and `infra/docker/local/` folders. Move the local start scripts into `backend/docker/` (or next to the Dockerfile). `frontend/Dockerfile.local` becomes the `dev` target of `frontend/Dockerfile`.

### 4.2 Backend production settings

6. Write `backend/config/settings/production.py`, importing from `base`:
   - **Basics:** `DEBUG = False`.
   - **Hosts and origins:** `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` come from comma-separated env vars (`DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`). They must include `backend`, `backend-blue`, `backend-green` and `admin.afrourban.co`.
   - **Proxy and cookies:** `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, secure session and CSRF cookies, and HSTS (start with a small value).
   - **Database:** PostgreSQL from the existing `SQL_*` secrets in `config/settings/secrets.py`, with `sslmode=require`, `connect_timeout=${SQL_CONNECT_TIMEOUT:-5}` and `CONN_MAX_AGE=60`.
   - **Static files:** WhiteNoise middleware (new dependency) for Django admin's static files.
   - **Media:** `STORAGES["default"]` = `storages.backends.s3.S3Storage` against the Spaces endpoint. Add `django-storages[s3]` and `boto3` as main dependencies. Settings come from `MEDIA_S3_BUCKET`, `MEDIA_S3_REGION`, `MEDIA_S3_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` (see §4.4 for object visibility).
   - **Email:** Resend over SMTP with Django's own SMTP backend, so no new dependency:
     - host `smtp.resend.com`, port 2587 (DigitalOcean blocks 25, 465 and 587 on droplets), STARTTLS on
     - user `resend`, password `RESEND_API_KEY`
     - `DEFAULT_FROM_EMAIL=noreply@mail.afrourban.co`
   - **Links in emails:** `USERS_EMAIL_VERIFICATION_BASE_URL=https://afrourban.co`.
   - **Celery:** `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` may override `REDIS_URL`, so the broker can use Valkey database 5 and the cache database 0. Change `base.py` to read both with `REDIS_URL` as the fallback, so local behaviour stays the same.
   - **Sentry (optional):** `sentry-sdk[django,celery]` is initialised only when `SENTRY_DSN` is set. `SENTRY_RELEASE` comes from `RELEASE_ID`.
   - **Logging:** structlog JSON to stdout (reuse the existing `LOGGING` config).
7. `SECRET_KEY` keeps its current contract: base64-encoded outside local and dev (see `decode_key` in `config/settings/secrets.py`). Terraform must generate the key and write it to GitHub **already base64-encoded**, with `DJANGO_ENV=production`.

### 4.3 Health checks: liveness vs readiness

8. **Backend liveness:** `config/wsgi.py` wraps the Django application. It answers `GET /livez` with `200 ok` *before* Django runs, so it never touches the database. Swarm's healthcheck calls it using Python's `urllib`, because the prod image has no curl.
9. **Backend readiness:** add `GET /api/v1/health/ready/` in `apps/health`, following the HackSoft layout (`apis.py`, `selectors.py`).
   - It checks the PostgreSQL `SELECT 1` and a Valkey `PING`, each with a short timeout.
   - It returns 200 or 503 with a per-dependency report.
   - The existing `/api/v1/health/` stays a process-only check, so its contract doesn't change.
   - Document the new endpoint in `backend/apps/health/docs/` and `backend/docs/api/`.
10. **Frontend liveness:** `GET /api/live` (an App Router route handler) returns 200 without calling Django.
11. **Frontend readiness:** `GET /api/health` calls Django's `/api/v1/health/ready/` on the server side. It returns 200 only if Django is ready, otherwise 503.
12. Swarm healthchecks use **liveness only**. `deploy.sh`'s smoke test uses **readiness** (lostapp learned this in its 2026-12-10 incident).

### 4.4 Frontend runtime configuration

13. Change `frontend/src/lib/env.ts`:
    - Allow port 3000 (the container port). Apply the 3030–4000 range only in development.
    - Drop the "SITE_URL port must match FRONTEND_PORT" rule when `NODE_ENV=production`, because the public URL is `https://afrourban.co` (port 443) behind the gateway.
    - Add Vitest cases for both modes.
14. Production frontend env: `NODE_ENV=production`, `SITE_URL=https://afrourban.co`, `API_URL=http://backend:8000/api/v1`, `AUTH_SECRET`, `AUTH_URL=https://afrourban.co` and `AUTH_TRUST_HOST=true`. Add optional `SENTRY_FRONTEND_DSN` and `RELEASE_ID` if the footer shows the version. The frontend must never receive database, Spaces, Resend or Django secrets.
15. **Media URLs:** organization logos and covers and event covers are public content. The bucket blocks listing, but media objects are written `public-read` with `querystring_auth=False`, so image URLs are stable and cacheable. The `tmp/` prefix (if used) expires after 2 days. The CORS origin is `https://afrourban.co`. Decided in §9 (decision 3).

### 4.5 Docker Swarm runtime (`infra/swarm/`)

16. **`app.stack.yml`** defines one colour (`afrourban-blue` or `afrourban-green`) on its own overlay network:
    - `backend`: gunicorn, 2 replicas, memory limit 512M, liveness healthcheck, start-first rolling updates. Aliases `backend` and `backend-<colour>`.
    - `celery-worker`: memory limit 512M, stop grace period 120s. **0 replicas by default.**
    - `celery-beat`: memory limit 256M, stop-first. **0 replicas by default.**
    - `frontend`: `node server.js`, 2 replicas, memory limit 512M, liveness healthcheck. Aliases `frontend` and `frontend-<colour>`.
    - Settings are loaded from one Swarm secret per service by `load-env.sh` (copied from lostapp). It exports `KEY=VALUE` lines without evaluating them.
    - Labels use `co.afrourban.color` and `co.afrourban.release`.
17. **`edge.stack.yml`** runs the long-lived front:
    - `gateway`: `nginx:1.28-alpine`, 2 replicas. It joins `edge`, `blue` and `green`, and `ACTIVE_COLOR` is set through env.
    - `cloudflared`: 2 replicas, reads its token from a Swarm secret.
    - **No ports are published.**
18. **`swarm/nginx/gateway.conf.template`** routing:
    - `afrourban.co` → `frontend-${ACTIVE_COLOR}:3000` for every path.
    - `www.afrourban.co` → 301 to `https://afrourban.co$request_uri`.
    - `admin.afrourban.co`:
      - requests without a `Cf-Access-Jwt-Assertion` header → 403
      - `/admin/` and `/static/` → `backend-${ACTIVE_COLOR}:8000`
      - everything else → 404
    - `:8080/healthz` → the gateway's own health.
    - Every response carries `X-Afrourban-Color`, which the deploy's public check uses.
    - Unknown hosts → 444.
19. **`data.stack.yml`** runs Valkey 8.1 on both colour networks as `valkey`:
    - Its password comes from a Swarm secret and is written into a config file, never onto the command line.
    - Append-only storage, `maxmemory 256mb` with `noeviction`, volume `afrourban_valkey`, stop-first updates.
20. **`swarm/env/backend.keys` and `swarm/env/frontend.keys`** are allow-lists. `NAME` means required and `NAME?` means optional. Only listed names reach a service.
21. **`swarm/deploy.sh`** is ported from lostapp with these changes:
    - names: `veyndra` → `afrourban`
    - release job: `python manage.py migrate --noinput` only (no search indexes)
    - smoke test: `/api/v1/health/ready/` on the backend, plus `/api/health` and `/` on the frontend
    - no chat or media volume
    - Subcommands stay the same: `deploy`, `switch`, `status`, `render-env`.
    - Celery hands over after the switch: stop the old colour's worker and beat, then start the new colour's, so two beats never run at once.
    - The standby colour defaults to `running`. See capacity in §7.
22. **Migrations must be expand/contract**, because both colours share one database. Document this rule in `backend/docs/` and in the PR template.

### 4.6 GitHub Actions (`.github/workflows/`)

23. **`ci.yml`** runs on pull requests into `main`, and is a required check:
    - **Backend:** Ruff, mypy, pytest.
    - **Frontend:** `npm ci`, ESLint, `tsc`, Vitest and `next build`. Playwright too, if it runs within a reasonable time.
    - **Infra:** `terraform fmt -check` and `validate`, ShellCheck on `infra/swarm/*.sh`, `docker stack config` on each stack, `nginx -t` on the rendered gateway template, and `pytest infra/tests`.
24. **`cd.yml`** runs on a `v*` tag push and on manual runs:
    - It runs CI if the commit is not on `main`.
    - It builds and pushes both images, then calls `deploy.yml` for `production`.
    - A push to `main` runs nothing beyond CI, because there is no staging.
25. **`deploy.yml`** is reusable and runs in the `production` GitHub Environment. It has **no required reviewers**, and its deployment policy allows **only tags matching `v*`** (no branches). Rollback is started from a `v*` tag too ("Use workflow from" → the tag), because a run from a branch cannot enter the environment. Last Updated: 2026-12-16.
    1. It opens SSH from the runner's IP on a deploy-only DigitalOcean firewall, using a token scoped to firewall read and update only.
    2. It connects as the `deploy` user, whose key may only run `docker system dial-stdio`, with the host key pinned.
    3. It runs `deploy.sh deploy`.
    4. It always removes the firewall rule at the end.
26. **`rollback.yml`** offers two modes: `swap` (back to the standby colour) or `version` (redeploy an earlier tag's images).

### 4.7 Terraform (`infra/terraform/`)

27. Port these files from lostapp, keeping their structure and naming:
    - `versions.tf`, `providers.tf`, `variables.tf`, `locals.tf`, `outputs.tf`
    - `network.tf`, `droplet.tf`, `databases.tf`, `spaces.tf`, `deploy.tf`
    - `cloudflare.tf`, `access.tf`, `admin_access.tf`, `github.tf`, `email_dns.tf`
    - `scripts/init-database.sh`, `scripts/list-dns-records.sh`
    - **Do not port** `mailgun.tf`, `stripe.tf`, OpenSearch resources, PostHog or Zoho. Existing mail records on `afrourban.co` are adopted through `dns_records` instead (§9, decision 5).
28. **Resources:**
    - **VPC.**
    - **Cloud firewall:** SSH only from `trusted_ssh_cidrs`, no inbound 80/443. Outbound only HTTP(S), DNS, NTP, Cloudflare Tunnel (7844) and PostgreSQL (25060) inside the VPC.
    - **Separate deploy firewall.**
    - **Droplet:** built from the newest `afrourban-hardened-*` snapshot, tag `afrourban-production-app`, reserved IP, monitoring on.
    - **Managed PostgreSQL 17:** database and user `afrourban`. Its firewall admits only the droplet tag.
    - **Spaces bucket** plus a key scoped to that bucket.
    - **Cloudflare:**
      - tunnel and its routes
      - DNS records for `afrourban.co`, `www` and `admin`
      - an Access application and policy for `admin.afrourban.co` (`admin_access_emails`), using email one-time codes
      - an Access service token for the deploy check
      - **pre-launch site protection** (`site_access.tf`, new): while `site_access_enabled = true` (the default), an Access application covers `afrourban.co` and `www.afrourban.co`. It allows the emails in `site_access_emails` (one-time PIN), and the deploy service token (service auth) so the deploy's public check still passes. To launch, set `site_access_enabled = false` and apply. Last Updated: 2026-12-15.
      - **existing records adopted:** `afrourban.co` already has mail DNS records. They are imported by record `id` through `dns_records` and `email_dns_record_ids` (find the IDs with `scripts/list-dns-records.sh`). Terraform never creates duplicates, and the first plan must show only imports plus comment or TTL changes.
    - **GitHub:** the `production` environment with every secret and variable.
    - **Resend DNS:** DKIM and the `send` and `rsend` CNAMEs for `mail.afrourban.co` (changed 2026-12-30: Resend's Forge replaced the SPF TXT and bounce MX).
    - **Generated secrets:** `random_password` for `SECRET_KEY` (written base64-encoded), `AUTH_SECRET`, the Valkey password, and an ed25519 deploy SSH key.
29. Only one environment exists, so `production.tfvars` owns the zone settings. Existing DNS records are adopted through `dns_records` with an `id` field, as in lostapp.
30. Remote state lives in AfroUrban's own private, versioned Spaces bucket (`afrourban-terraform-state`, configured in `backend.hcl`), separate from lostapp's state. `*.tfvars`, `*.secrets.tfvars`, `backend.hcl`, state and plan files are git-ignored. Commit only the `.example` files.
31. Third-party values passed in through `production.secrets.tfvars` → `app_secrets`: `RESEND_API_KEY`, `SENTRY_DSN` (optional), `SENTRY_FRONTEND_DSN` (optional) and `deploy_firewall_token`.

### 4.8 Host image and configuration (`infra/packer/`, `infra/ansible/`)

32. `packer/droplet.pkr.hcl` builds an Ubuntu 24.04 snapshot named `afrourban-hardened-<timestamp>`, running `ansible/site.yml` with `hardening_image_build=true`.
33. **Ansible roles:** `docker` (Docker CE from the noble repo, log rotation, `no-new-privileges`), `do_agent`, `hardening` (copied unchanged from lostapp) and `swarm_host`.
    - `group_vars/all.yml` sets `hardening_admin_user: afrourban`.
34. **Playbooks:**
    - `site.yml`: image build.
    - `hardening.yml`: re-apply hardening.
    - `swarm.yml`: turn off `live-restore`, start a single-node Swarm on the VPC address with an address pool that cannot clash with the VPC, create the `deploy` user, set `AllowUsers`, and install a weekly image prune.
    - `security_audit.yml`.
35. Inventory comes from `terraform output -raw ansible_inventory` and is git-ignored.

### 4.9 Local Compose

36. Split Compose the way lostapp does:
    - **`infra/docker-compose.yml` (base):**
      - `db`: `postgres:17-alpine`, `pg_isready` healthcheck
      - `valkey`: `valkey/valkey:8.1-alpine`
      - `mailpit`: SMTP on 1025, UI on 8025
      - `backend` (the service is now named `backend`, not `django`), `celery-worker`, `celery-beat`, `frontend`
    - **`infra/docker-compose.local.yml`:** the `dev` targets, bind mounts, published ports that can be changed through env vars (`BACKEND_HOST_PORT`, `FRONTEND_HOST_PORT`, `DB_HOST_PORT`, …), and Flower (local only).
    - **`infra/docker-compose.production.yml`:** the `prod` targets with no bind mounts. It is used to smoke-test production images locally, **not** to deploy.
37. `depends_on` uses `condition: service_healthy`:
    - backend waits for `db` and `valkey`
    - workers wait for `db` and `valkey`
    - frontend waits for backend
38. Change the `Taskfile.yml` `COMPOSE` var to `docker compose -f infra/docker-compose.yml -f infra/docker-compose.{{.ENV}}.yml --env-file infra/env/.env.{{.ENV}}`. Rename `django` to `backend` in the `migrate`, `makemigrations` and `shell:backend` tasks. Add `task infra:validate`, which runs `terraform validate`, `docker stack config` and the infra tests.
39. **Env templates (committed, placeholders only):**
    - `infra/env/.env.example`: the canonical list of every variable
    - `infra/env/.env.local.example`
    - `infra/env/.env.production.example`
    - The existing `infra/env/.local`, `.dev` and `.env.docker` are replaced by the git-ignored `infra/env/.env.local`. Verify that `.gitignore` covers them.
40. Fix the startup issue that `infra/docs/setup.md` already describes: the local `start` script references `EXIT_CODE` when the superuser email is unset.

### 4.10 Documentation

41. Write or update these docs (written for a junior developer, as lostapp's are):
    - `infra/docs/AGENTS.MD`
    - `infra/docs/architecture.md`
    - `infra/docs/setup.md`
    - `infra/docs/digitalocean.md`
    - `infra/docs/deployment.md`, including the one-time setup checklist: Cloudflare token scopes, DigitalOcean tokens, GitHub token, Terraform, `init-database.sh`, `swarm.yml`, Resend domain, first deploy, `createsuperuser`
    - `infra/docs/rebuild-production.md`
    - root `AGENTS.md` (Recent Changes, Documentation)
    - `docs/architecture.md`

## 5. Non-goals (out of scope)

- A staging environment. The Terraform variables are written per environment so it can be added later.
- Kubernetes (DOKS), multi-node Swarm and high availability across droplets. One droplet failing means an outage until `terraform apply -replace`.
- OpenSearch, Channels/WebSockets, Wagtail, Stripe, Mailgun, Zoho Mail and PostHog.
- A CDN or image resizing for media, beyond what Cloudflare and Spaces provide.
- Moving the app from SimpleJWT or Auth.js, or finishing the Auth.js frontend integration. `docs/architecture.md` notes Auth.js is not yet a dependency. This design only supplies `AUTH_SECRET` and `AUTH_URL`.
- Database backups beyond DigitalOcean managed PostgreSQL's built-in daily backups and point-in-time recovery.
- Making the public API reachable to third parties.

## 6. Design considerations

There is no new UI. The only user-visible additions are the optional release ID in the footer and Cloudflare's one-time-code page for staff, which is Cloudflare's own.

## 7. Technical considerations

- **Reuse from lostapp, mostly unchanged:**
  - `ansible/roles/hardening`, which is shared with zimzimba and must stay byte-for-byte the same
  - the `docker`, `do_agent` and `swarm_host` roles
  - `swarm/load-env.sh`
  - the structure of `deploy.sh`
  - Terraform's `network.tf`, `droplet.tf`, `access.tf`, `admin_access.tf`, `github.tf` and `deploy.tf` patterns
  - `infra/tests/test_swarm_gateway.py`
  - Rename `veyndra`/`VEYNDRA_` to `afrourban`/`AFROURBAN_` everywhere, including env var prefixes such as `AFROURBAN_CLOUDFLARE_API_TOKEN` and `AFROURBAN_ADMIN_SSH_PUBLIC_KEY`.
  - **Never copy account-specific values** from lostapp's tfvars or docs: Cloudflare account ID, zone, team domain, OTP IdP ID, Access app IDs, Resend DKIM keys, Sentry DSNs. Every one of them is AfroUrban's own (see "Account boundaries"). Only the `*.example` files are used as templates, and their placeholders are filled from AfroUrban's accounts.
- **Admin JWT check in Django:** the defence-in-depth check of `Cf-Access-Jwt-Assertion` (lostapp's `AdminAccessMiddleware`) goes in `backend/config/admin_access.py`.
  - It applies only on `ADMIN_HOSTNAME`, and lets `localhost` through for the SSH fallback.
  - It uses PyJWT, which already comes with SimpleJWT, plus `cryptography` for RS256.
  - It reads `CF_ACCESS_TEAM_DOMAIN` and `CF_ACCESS_ADMIN_AUD`.
- **`secrets.py` already reads `/run/secrets/<NAME>`.** We still use lostapp's single env-file secret plus `load-env.sh`, so that every service has one content-addressed secret.
- **Capacity:** there is no OpenSearch and no chat, so the load is lighter than lostapp's.
  - Recommended droplet: `s-2vcpu-4gb`.
  - Live colour: backend 2×512M + frontend 2×512M + worker 512M + beat 256M ≈ 2.8 GB.
  - Standby without workers ≈ 2 GB.
  - Valkey 384M, edge ≈ 0.5 GB.
  - The limits add up to more than 4 GB, but limits are ceilings, not reservations. Default `standby = "running"`, and fall back to `"stopped"` if memory graphs show pressure.
  - PostgreSQL: `db-s-1vcpu-1gb`, one node.
- **Region:** `ams3`, the same as lostapp (§9, decision 1).
- **Order of first rollout:** the backend that reads `CELERY_BROKER_URL`, the S3 storage and the readiness endpoint must be merged before the first deploy. `init-database.sh` only needs the `public` schema grant; there is no PostGIS here.
- **Tests:**
  - backend: readiness endpoint, `/livez` wrapper, admin-access middleware, production settings import
  - frontend: `env.ts` modes, `/api/live`, `/api/health`
  - infra: rendered gateway config with `nginx -t`, `docker stack config` on each stack, ShellCheck

## 8. Success metrics

- `git push origin v0.1.0` reaches https://afrourban.co with no manual SSH, and the run summary shows the switched colour.
- Over 10 consecutive deploys, no 5xx responses appear in Cloudflare analytics during the switch window.
- A `swap` rollback finishes in under 60 seconds when the standby is running.
- A rehearsal of `rebuild-production.md` restores service with no data loss (database and media intact).
- A `security_audit.yml` run reports no high-severity findings after hardening.
- On a clean clone, `task up` brings every local service to healthy with no services installed by hand.

## 9. Resolved decisions (2026-12-15)

These were the open questions. The user answered them on 2026-12-15.

| # | Question | Decision |
| --- | --- | --- |
| 1 | Region and budget | Accepted: `ams3`, `s-2vcpu-4gb` droplet, `db-s-1vcpu-1gb` PostgreSQL, Spaces. |
| 2 | GitHub plan | The repository is private. No required reviewers. Production deploys come only from `v*` tags (environment deployment policy, no branches). Rollback is run from a `v*` tag (confirmed 2026-12-16). |
| 3 | Media visibility | Media objects are `public-read`. Bucket listing stays off. |
| 4 | Resend | The sending subdomain is `mail.afrourban.co`, in AfroUrban's own Resend account. |
| 5 | Existing mail DNS | Mail records already exist on `afrourban.co`. Terraform adopts them by `id`; it never recreates them. **Corrected 2026-12-29:** public DNS shows only a verification TXT and DMARC. There are no Resend, MX or SPF records, so Terraform creates the Resend ones. |
| 6 | Admin access list | One address: the maintainer's own email. It is set only in the git-ignored `production.tfvars`, never in a committed file. |
| 7 | Site visibility before launch | The whole site is behind Cloudflare Access until launch, managed in Terraform (`site_access.tf`). |
| 8 | Runtimes | Upgrade both: Python 3.13 and Node 24 LTS. |

---

## 10. Decisions changed during implementation (Last Updated: 2026-12-16)

The design above was implemented in phases 1–7 of the [task list](tasks.md). Where the
implementation differs from the text above, this table wins. Each row links to the
phase summary that explains it.

| Area | Design said or implied | Implemented | Why | Phase |
| --- | --- | --- | --- | --- |
| Backend versions (§4.1) | Python 3.13 only | Also Django `~5.1.3` and psycopg2-binary `^2.9.10` | The pinned versions had no Python 3.13 support or wheels | [1](../../tasks/TASK-1.0-INFRA-BACKEND-READINESS-COMPLETION-SUMMARY.md) |
| Sentry (§4.2) | `send_default_pii=False` | `data_collection` with no user info and no request bodies | sentry-sdk 3 removed `send_default_pii` | 1 |
| Admin access (§4.2) | JWT check on the admin host | Only `/admin/` is checked; other paths on the admin host return 404; loopback passes | Same behaviour as the proven lostapp middleware | 1 |
| `poetry.lock` | Regenerated | Now committed (it was git-ignored) | Images must install pinned versions | 1 |
| Frontend Sentry (§4.4) | Optional Sentry | Server-side only, no `withSentryConfig` | No client bundle or build-time upload needed | [2](../../tasks/TASK-2.0-INFRA-FRONTEND-READINESS-COMPLETION-SUMMARY.md) |
| Database TLS (§4.2) | `sslmode=require` | `SQL_SSLMODE` setting, default `require` | The local PostgreSQL has no TLS, for the prod-image smoke test | [3](../../tasks/TASK-3.0-INFRA-IMAGES-AND-COMPOSE-COMPLETION-SUMMARY.md) |
| Swarm backend command (§4.5) | Image's `CMD` | Command written out in `app.stack.yml` | Setting `entrypoint` (for `load-env.sh`) drops the image's `CMD` | [6](../../tasks/TASK-6.0-INFRA-SWARM-RUNTIME-COMPLETION-SUMMARY.md) |
| Gateway (§4.5) | Unknown hosts fall through | Own `default_server` returning 444 | Never serve the app for a hostname that isn't ours | 6 |
| Rollback (§4.6) | `switch` | Also `deploy.sh swap` (= `switch` with no colour) | Clearer name for the Rollback workflow's instant mode | 6 |
| CD (§4.6) | Manual run with a `ref` input | No input: the run's own ref must be a `v*` tag | Production admits only `v*` tags anyway; an input could deploy a different commit than the ref | [7](../../tasks/TASK-7.0-INFRA-GITHUB-ACTIONS-COMPLETION-SUMMARY.md) |
| CD (§4.6) | Lostapp's candidate → scan → promote | Build waits for CI; no image scan | Simpler with one environment; a `sha-` image still means CI passed. A scan can be added later. | 7 |
| CI (§4.6) | Ruff | `ruff check` only, not `ruff format --check` | ~50 existing files are unformatted | 7 |
| CI runners | `ubuntu-latest` | Playwright job pinned to `ubuntu-24.04` | Playwright 1.59 can't install Chromium on Ubuntu 26.04 | 7 |
| Test settings | Key from the environment | Fixed test-only `SECRET_KEY` in `config.settings.test` | CI has no `backend/.env` | 7 |
| Terraform state (§4.7) | Uncomment `backend "s3" {}` by hand | Enabled in `versions.tf`; checks use `init -backend=false` | No uncommitted edit left on the maintainer's machine | 8 |
| Database (§4.7) | No protection mentioned | `prevent_destroy` on the PostgreSQL cluster, like the media bucket | `terraform destroy` or a forced replacement must never delete production data | 8 |
| Ansible inventory (§4.8) | `inventory/` folder | `ansible.cfg` loads only `inventory/production.ini` | Loading the folder also read `production.ini.example`, whose placeholder `<droplet_ip>` overrode the real address | 8 |
| Terraform outputs (§4.7) | — | `deploy_access_client_id` and `deploy_access_client_secret` (sensitive) | Lets the maintainer check the site by hand while it is behind Access | 8 |

## Verification (once implemented)

1. **Local:**
   - `task up`: every service healthy (`docker compose … ps`).
   - Mailpit shows the verification email after a registration.
   - `/api/v1/health/ready/` returns 200.
2. **Production images locally:**
   - `docker compose -f infra/docker-compose.yml -f infra/docker-compose.production.yml up`
   - `/livez`, `/api/live` and `/api/health` all return 200.
3. **CI:** a pull request runs the backend, frontend and infra jobs, all green.
4. **Infra checks:**
   - `terraform -chdir=infra/terraform validate`
   - `terraform plan -var-file=production.tfvars` shows only the expected resources
   - `pytest infra/tests`
   - `shellcheck infra/swarm/*.sh`
5. **First deploy:**
   - `deploy.sh status` shows the blue colour live.
   - `curl -sI https://afrourban.co` includes `X-Afrourban-Color: blue`.
   - `curl -i https://afrourban.co/admin/` returns 404.
   - `https://admin.afrourban.co/admin/` redirects to Cloudflare Access.
6. **Second deploy:** the switch to green happens with no failed requests (run a `hey` or `curl` loop during the deploy). Rollback `swap` returns to blue.
