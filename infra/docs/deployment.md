# Deployment: Docker Swarm blue/green behind Cloudflare

How a release reaches production, what is checked before traffic moves, and how to
roll back. For why it is built this way and how requests are routed, read
[architecture](architecture.md). Building the host and running Terraform are in
[DigitalOcean](digitalocean.md).

> **Status (2026-12-16).** Everything in this document exists in the repository, but
> production has not been provisioned yet. Follow
> [One-time manual set-up](#one-time-manual-set-up-first-deploy) to create it. Until
> Terraform has run, CD does nothing (it waits for the `PRODUCTION_ENABLED` repository
> variable).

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
5. **Release job.** A one-off container runs `python manage.py migrate --noinput` and then
   `python manage.py places_load` and `python manage.py events_set_local_days` with the **new** backend image and settings, while the
   live colour keeps serving. `places_load` reads the
   [standard place names](../../backend/apps/places/docs/setup.md) from a file in the image
   and does nothing when they are up to date; a new list takes about 15 seconds. See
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
    save memory, after a deploy and after a swap; a switch back starts them first.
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
- **Both colours use one bucket.** Images saved by the new release still show after a
  rollback, because the fields hold ordinary file names. An older release does not know
  the image upload endpoints, but it brings its own frontend, which does not use them.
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
  to the right keys file, in the same pull request. A new name in `app_secrets` must also
  be allowed in [`variables.tf`](../terraform/variables.tf).
- **Address search** is off until `GEOAPIFY_API_KEY` is in `app_secrets`. To turn it off
  again, make it blank, apply and deploy. `GEOAPIFY_DAILY_LIMIT` (default 2800) goes in
  `app_settings`. The privacy page must name Geoapify before the key is set.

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

## One-time manual set-up (first deploy)

Do this once, in order, to go from nothing to a running production. Every step uses
**AfroUrban's own** accounts and tokens. GitHub and the DigitalOcean team are shared
with another project, so create **new** tokens named for AfroUrban, and never export
the other project's tokens in the same shell. Run the commands from the repository
root unless a step says otherwise. Never paste a token into chat, a commit or an issue.

The detail behind each step (what Packer installs, how DNS adoption works) is in
[DigitalOcean](digitalocean.md).

### 1. Accounts, tokens and keys

Create these in the dashboards:

| What | Where | Scopes or settings |
| --- | --- | --- |
| DigitalOcean API token | Shared team → API → Tokens, name it `afrourban-terraform` | Full access |
| Spaces access key | Shared team → API → Spaces Keys, name it `afrourban-terraform` | Full access (Terraform manages the media bucket and its own scoped key) |
| Firewall token | Shared team → API → Tokens → Custom scopes, name it `afrourban-deploy-firewall` | `firewall`: read and update, nothing else. Used only by the deploy workflow. |
| GitHub fine-grained token | github.com → Settings → Developer settings → Fine-grained tokens | Repository access: only `ernestjumbe/afrourban`. Repository permissions: Administration, Environments, Secrets and Variables, each read and write. |
| Cloudflare API token | AfroUrban's Cloudflare account → My Profile → API Tokens → Custom token | Account: Cloudflare Tunnel Edit; Access: Apps and Policies Edit; Access: Service Tokens Edit; Access: Organizations, Identity Providers, and Groups Edit. Zone `afrourban.co` only: DNS Edit, Zone Settings Edit. |
| Cloudflare Zero Trust | Zero Trust dashboard | Pick the team domain (`<team>.cloudflareaccess.com`). Terraform adds the passkey login. Note the account ID too. |
| Resend | AfroUrban's Resend account | Add the domain `mail.afrourban.co` in region `eu-west-1`, and copy the DKIM `p=` value. Create a **Sending access** API key restricted to that domain. |
| Sentry (optional) | AfroUrban's Sentry org | The projects exist. Copy the DSNs of `afrourban-backend` and `afrourban-frontend` ([Sentry](../../docs/features/google-tag-manager/sentry.md)). For readable frontend code lines, also add the repository secret `SENTRY_AUTH_TOKEN` in GitHub ([steps](../../docs/features/google-tag-manager/sentry.md#readable-code-lines)). |
| Admin SSH key | your machine | `ssh-keygen -t ed25519 -f ~/.ssh/afrourban_admin -C afrourban-admin` (skip it if the key exists) |

Store each token in the macOS keychain. The `-w` flag at the end makes `security`
**prompt** for the value, so it never appears in your shell history. Run each line and
paste the matching token at the prompt:

```bash
security add-generic-password -U -a "$USER" -s AFROURBAN_DIGITALOCEAN_TOKEN -w
```

```bash
security add-generic-password -U -a "$USER" -s AFROURBAN_SPACES_ACCESS_KEY_ID -w
```

```bash
security add-generic-password -U -a "$USER" -s AFROURBAN_SPACES_SECRET_ACCESS_KEY -w
```

```bash
security add-generic-password -U -a "$USER" -s AFROURBAN_GITHUB_TOKEN -w
```

```bash
security add-generic-password -U -a "$USER" -s AFROURBAN_CLOUDFLARE_API_TOKEN -w
```

The firewall token, the Resend key and the Sentry DSNs go straight into
`production.secrets.tfvars` in step 5. To check that an entry is stored without
printing it, count its characters:

```bash
security find-generic-password -a "$USER" -s AFROURBAN_DIGITALOCEAN_TOKEN -w | tr -d '\n' | wc -c
```

### 2. Load the credentials into your shell

Do this in every new terminal you use for steps 3 to 8:

```bash
k() { security find-generic-password -a "$USER" -s "$1" -w; }
export DIGITALOCEAN_TOKEN="$(k AFROURBAN_DIGITALOCEAN_TOKEN)"
export SPACES_ACCESS_KEY_ID="$(k AFROURBAN_SPACES_ACCESS_KEY_ID)"
export SPACES_SECRET_ACCESS_KEY="$(k AFROURBAN_SPACES_SECRET_ACCESS_KEY)"
export AWS_ACCESS_KEY_ID="$SPACES_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$SPACES_SECRET_ACCESS_KEY"
export GITHUB_TOKEN="$(k AFROURBAN_GITHUB_TOKEN)"
export TF_VAR_cloudflare_api_token="$(k AFROURBAN_CLOUDFLARE_API_TOKEN)"
export AFROURBAN_CLOUDFLARE_API_TOKEN="$TF_VAR_cloudflare_api_token"
```

`AWS_*` is what Terraform's state backend and the `aws` CLI read; they hold the
Spaces key, not an AWS account.

### 3. The Terraform state bucket

Terraform's state holds passwords and keys, so it lives in a private, versioned Spaces
bucket, created once by hand:

```bash
aws s3api create-bucket --bucket afrourban-terraform-state --endpoint-url https://ams3.digitaloceanspaces.com
```

```bash
aws s3api put-bucket-versioning --bucket afrourban-terraform-state --versioning-configuration Status=Enabled --endpoint-url https://ams3.digitaloceanspaces.com
```

Check it says `"Status": "Enabled"`:

```bash
aws s3api get-bucket-versioning --bucket afrourban-terraform-state --endpoint-url https://ams3.digitaloceanspaces.com
```

New buckets are private by default; don't change that in the dashboard.

### 4. Build the host image

```bash
ansible-galaxy collection install -r infra/ansible/requirements.yml
```

```bash
cd infra/packer && packer init droplet.pkr.hcl && packer build droplet.pkr.hcl
```

This takes about 15–25 minutes and leaves a snapshot named `afrourban-hardened-<time>`
in the shared team. The temporary build droplet is deleted at the end.

### 5. Terraform: first apply

```bash
cd infra/terraform
cp backend.hcl.example backend.hcl
cp production.tfvars.example production.tfvars
cp secrets.tfvars.example production.secrets.tfvars
```

All three copies are git-ignored. Fill in every `<...>` placeholder:

- **`production.tfvars`:**
  - The Cloudflare account ID and team domain.
  - The Resend DKIM value.
  - `trusted_ssh_cidrs`: your public IP as `<ip>/32`. Find it with `curl -4 https://ifconfig.me`.
  - `admin_access_emails` and `site_access_emails`: the maintainer's own email.
- **`production.secrets.tfvars`:**
  - The Resend key.
  - The firewall token.
  - The Sentry DSNs, or `""` to leave Sentry off.

List the DNS records `afrourban.co` already has:

```bash
scripts/list-dns-records.sh afrourban.co
```

On 2026-12-29 public DNS showed the Zoho verification TXT, the DMARC TXT, and address
records for `afrourban.co` and `www`. It showed no Resend records, and no MX or SPF record
on `afrourban.co`.

- Copy the verification TXT and DMARC records (and MX and SPF, if they have been added
  since) into `dns_records`. Each entry needs its `id`, so Terraform adopts it rather than
  creating a copy.
- Leave `email_dns_record_ids` empty, so Terraform creates the three Resend records. Only
  if the script lists Resend records, put their IDs there.
- Delete the A, AAAA or CNAME records of `afrourban.co`, `www` and `admin` in the
  Cloudflare dashboard first. Terraform creates its own for those names.

```bash
terraform init -backend-config=backend.hcl
```

```bash
terraform plan -var-file=production.tfvars -var-file=production.secrets.tfvars -out=tfplan
```

**Read the plan before applying.** Existing DNS records must say `will be imported`,
with at most a comment or TTL change, and **never** `will be destroyed`. Everything
else is a create. If anything is unexpected, stop and ask. Otherwise:

```bash
terraform apply tfplan
```

This creates the droplet, the database, Spaces, the tunnel, DNS, Access and the GitHub
`production` environment with every secret and variable. It also sets the
`PRODUCTION_ENABLED` repository variable, which switches CD on.

If Terraform created the Resend records, open `mail.afrourban.co` in Resend and verify the
domain. Emails are not sent until it is verified.

### 6. Pin the droplet's host key

From your trusted network, read the droplet's SSH host key:

```bash
ssh-keyscan -t ed25519 "$(terraform output -raw droplet_ip)"
```

Copy the line that starts with the IP into `production.tfvars` as
`ssh_known_hosts = "<that line>"`, then apply again:

```bash
terraform plan -var-file=production.tfvars -var-file=production.secrets.tfvars -out=tfplan && terraform apply tfplan
```

The deploy workflow refuses to connect until this is done.

### 7. Prepare the droplet (Ansible)

```bash
cd ../ansible
terraform -chdir=../terraform output -raw ansible_inventory > inventory/production.ini
```

Write your trusted IP into fail2ban's never-ban list, so a typo can't lock you out:

```bash
ansible-playbook hardening.yml --tags hardening_fail2ban
```

Set up Swarm and the restricted `deploy` user:

```bash
export AFROURBAN_DEPLOY_SSH_PUBLIC_KEY="$(terraform -chdir=../terraform output -raw deploy_ssh_public_key)"
ansible-playbook swarm.yml
```

### 8. Prepare the database

Give the app's database user its schema rights. This needs doing once; the script is
safe to run again:

```bash
cd ../terraform && scripts/init-database.sh
```

### 9. First deploy

1. Merge the infrastructure pull request into `main` once its CI is green.
2. Make CI a required check on `main`: Settings → Rules → Rulesets → New branch ruleset,
   target `main`, **Require status checks to pass**, add every CI job (see
   [why](#why-a-commit-on-main-is-not-tested-again)).
3. Tag the merge commit and push the tag:

   ```bash
   git switch main && git pull
   ```

   ```bash
   git tag -a v0.1.0 -m "v0.1.0" && git push origin v0.1.0
   ```

4. Watch **Actions → CD**. The first deploy builds both images, migrates the database
   and makes **blue** live.

### 10. Create the admin user and the legal pages

SSH to the droplet as the admin user:

```bash
ssh -i ~/.ssh/afrourban_admin afrourban@"$(terraform -chdir=infra/terraform output -raw droplet_ip)"
```

On the droplet, create the superuser inside a backend container of the live colour
(blue after the first deploy). `load-env.sh` loads the production settings first:

```bash
docker exec -it "$(docker ps -qf name=afrourban-blue_backend | head -1)" /bin/sh /etc/afrourban/load-env.sh python manage.py createsuperuser
```

It asks for an email address, a username (3-30 letters, numbers, `_` or `.`, never an
email address) and a password.

Then create the legal pages. A release does not do this; only local startup does:

```bash
docker exec -it "$(docker ps -qf name=afrourban-blue_backend | head -1)" /bin/sh /etc/afrourban/load-env.sh python manage.py legal_bootstrap
```

It creates **drafts** of the Terms, Privacy and Cookie pages with placeholder text, and is
safe to run again. Until you publish them, `/legal/*` answers 404 and nobody is asked to
accept the Terms. Replace the text and publish the pages at
`https://admin.afrourban.co/cms/` before [launch](#launch)
([texts](../../docs/features/quizzes-only-launch/launch.md#legal-texts-to-publish)).

### 11. Check production

- [ ] From the repository root, `deploy.sh status` shows **blue** live. Docker's SSH
      connection uses your SSH agent, so add the admin key to it first:

      ```bash
      ssh-add ~/.ssh/afrourban_admin
      ```

      ```bash
      DOCKER_HOST="ssh://afrourban@$(terraform -chdir=infra/terraform output -raw droplet_ip)" infra/swarm/deploy.sh status
      ```
- [ ] `https://afrourban.co` shows the Cloudflare Access login, and after you
      [set up a passkey](#passkeys-for-people) the site loads. The footer shows `v0.1.0`.
- [ ] `https://afrourban.co/admin/` returns 404 (Django isn't reachable on the public
      host). `https://admin.afrourban.co/admin/` reaches the Django login after the passkey.
- [ ] Registering an account sends a verification email from `noreply@mail.afrourban.co`.
- [ ] An uploaded Brand Space logo loads from the Spaces URL.
- [ ] Blue/green works: run the loop below in one terminal, tag and push `v0.1.1` on
      the same commit, and watch the colour change from blue to green with no `000` or
      `5xx` codes.

      First read the deploy service token from Terraform into this shell only (run
      from `infra/terraform`, with the credentials of step 2 loaded):

      ```bash
      ID="$(terraform output -raw deploy_access_client_id)" SECRET="$(terraform output -raw deploy_access_client_secret)"
      ```

      ```bash
      while true; do curl -s -o /dev/null -w '%{http_code} %header{x-afrourban-color}\n' -H "CF-Access-Client-Id: $ID" -H "CF-Access-Client-Secret: $SECRET" https://afrourban.co/api/live; sleep 0.5; done
      ```

      Stop the loop with Ctrl-C, then `unset ID SECRET`.
- [ ] Rollback works: **Actions → Rollback → Run workflow**, from tag `v0.1.1`, mode
      `swap`. The loop goes back to blue.

The site stays behind Cloudflare Access until [launch](#launch).

## Launch

Until launch, only `site_access_emails` (and the deploy token) get through Cloudflare
Access. To open the site to everyone:

1. In `infra/terraform/production.tfvars`, set `site_access_enabled = false`.
2. Load the credentials (step 2 above), then plan and apply:

   ```bash
   cd infra/terraform && terraform plan -var-file=production.tfvars -var-file=production.secrets.tfvars -out=tfplan && terraform apply tfplan
   ```

   The plan should only destroy the pre-launch Access application and its policies.
3. In a private browser window, `https://afrourban.co` loads with no login.
4. `https://afrourban.co/admin/` still returns 404, and `https://admin.afrourban.co`
   still asks for a passkey. The admin host stays behind Access.

Deploys keep working: the deploy service token simply isn't needed for the public check
any more.

## Passkeys for people

Staff (`admin_access_emails`) and testers (`site_access_emails`) sign in to Cloudflare
Access with a passkey ([`passkeys.tf`](../terraform/passkeys.tf)). The deploy check and the
quiz tool keep their service tokens.

**Before the first apply**, two things in AfroUrban's Cloudflare account:

- The API token needs **Access: Organizations, Identity Providers, and Groups Edit**.
- Look in Zero Trust → Integrations → Identity providers. If **Passkeys** is already listed,
  import it with its ID, or Terraform tries to add a second one:

  ```bash
  terraform import -var-file=production.tfvars -var-file=production.secrets.tfvars cloudflare_zero_trust_access_identity_provider.passkeys 'accounts/<account id>/<passkeys id>'
  ```

**First time, each person:** open the site or the admin host, choose **Sign in with a
passkey**, then **Don't have a passkey? Set one up**. Cloudflare emails a code once to
confirm the address. The device or password manager must ask for a fingerprint, face or PIN.

**Lost passkey:** set up a new one in the same way. Then delete the old one in Zero Trust →
Team & Resources → Users → the person → User identity → Passkeys. That does not end a
session that is already open, so after a theft revoke the person's sessions too.

Anyone who can read a listed person's email can set up a passkey for them, so each of those
mailboxes needs two-step sign-in. Staff still sign in to Django after Access.

## Quiz tool access

The quiz tool (`afrourban-content`) sends drafts to the staff quiz API on the admin host.
It needs a Cloudflare service token, then its own staff account. Both stay in the tool's
`.env` file and never in Git.

**First time:** run `terraform apply` before the release that contains the gateway change.
The release then receives `CF_ACCESS_CONTENT_AUD`. Without it, the tool's two paths answer
403 and nothing else changes.

Read the token in `infra/terraform`, with the credentials loaded (step 2 above):

```bash
terraform output -raw content_access_client_id
```

```bash
terraform output -raw content_access_client_secret
```

**Another tool on the same two paths:** create its service token in Cloudflare, then add its
name and token ID (not the client ID or secret) to `content_extra_service_tokens` in
`production.tfvars`, plan and apply. Don't add it to the policy in the dashboard: the next
apply would remove it. Like the quiz tool, it still needs its own staff account, and that
account's permissions decide what it may do.

**The quiz tool's token expires after a year.** Only the quiz tool stops then. See the date with:

```bash
terraform output -raw content_access_expires_at
```

- **Renew it:** in Cloudflare, open Zero Trust → Access controls → Service credentials →
  Service Tokens and choose refresh on `afrourban-production-content`. The ID and secret
  stay the same.
- **Replace it** (for example, after a lost laptop): plan with `-replace`, check that only
  this token and its policy change, then apply. The old token stops working. Copy the new
  ID and secret to the tool. No release is needed.

  ```bash
  terraform plan -var-file=production.tfvars -var-file=production.secrets.tfvars -replace=cloudflare_zero_trust_access_service_token.content -out=tfplan
  ```

  ```bash
  terraform apply tfplan
  ```

  Also change the password of the tool's staff account in the Django admin.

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
