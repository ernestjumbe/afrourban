# TASK-5.0: Infrastructure Phase 5 (Terraform): completion summary

- **Feature:** [infrastructure design](../features/infrastructure/design.md) · [tasks](../features/infrastructure/tasks.md)
- **Phase:** 5 of 8 · **Branch:** `feature/infrastructure`
- **Completed:** 2026-12-16 · **Status:** all 11 sub-tasks done
- **Guide:** [infra/docs/digitalocean.md](../../infra/docs/digitalocean.md), section 2

## What was implemented

All files are in `infra/terraform/`. Lostapp's files were used as templates: lostapp's
real tfvars, state and plan files were never opened, and none of its account values
were copied.

| File | What it manages |
| --- | --- |
| `versions.tf`, `providers.tf`, `.terraform.lock.hcl` | Terraform ≥ 1.17; DigitalOcean, Cloudflare 5.x, GitHub, random, tls; lock for macOS arm64 and Linux amd64 |
| `variables.tf`, `locals.tf` | Inputs with AfroUrban defaults and validation; names `afrourban-production-*` |
| `network.tf` | DigitalOcean project, VPC (`vpc_ip_range`), main firewall (SSH in from trusted CIDRs only) |
| `droplet.tf` | Droplet from the newest `afrourban-hardened-*` snapshot, tag, reserved IP |
| `deploy.tf` | Deploy SSH key (ed25519) and the deploy firewall the workflow opens per run |
| `databases.tf` | PostgreSQL 17 (`db-s-1vcpu-1gb`), database and user `afrourban`, firewall on the droplet tag |
| `spaces.tf` | Media bucket `afrourban-production-media` (private bucket, public-read objects), CORS, `tmp/` expiry, scoped key |
| `cloudflare.tf` | Tunnel, routes for apex/www/admin, CNAMEs, adoption of existing records, zone settings |
| `access.tf` | Deploy service token and its "deploy check" policy |
| `admin_access.tf` | Access app for `admin.afrourban.co` (one-time PIN, listed emails) |
| `site_access.tf` | **New:** pre-launch Access app for the apex and www (`site_access_enabled`) |
| `email_dns.tf` | Resend DKIM, SPF and bounce MX for `mail.afrourban.co`, adopted by id |
| `github.tf` | `production` environment, deployment policies, every secret and variable, generated `SECRET_KEY` / `AUTH_SECRET` / Valkey password |
| `outputs.tf` | IPs, inventory, deploy key, database, Spaces, tunnel, Access AUD |
| `*.example` | `production.tfvars`, `secrets.tfvars`, `backend.hcl` templates (placeholders only) |
| `scripts/` | `init-database.sh` (schema grant), `list-dns-records.sh` (prints existing records with ids) |
| `tests/plan.tftest.hcl` | Offline `terraform test` with mocked cloud providers |

## Decisions and deviations

1. **Production is tags-only.** The deployment policy allows `v*` tags and no branch
   (`github_deployment_branches = []`). GitHub checks the run's ref against that policy,
   so the Rollback workflow can no longer run from `main` as the design first said: it
   is started from a `v*` tag. The maintainer chose this on 2026-12-16; the design
   (FR-25, decision 2) and task 7.4 were updated to match.
2. **Outbound TCP 587** is open: production sends mail through Resend's SMTP endpoint.
   Lostapp sends through Resend's HTTP API, so its firewall has no such rule.
3. **`admin_hostname` is required.** The backend refuses to start without
   `ADMIN_HOSTNAME`, so the admin Access app always exists.
4. **Resend `rsend` CNAME is optional** (`resend.return_path`, default false). Lostapp's
   Resend account lists one; AfroUrban's could not be checked from here.
5. **Media URLs** use the bucket's own hostname (`MEDIA_S3_CUSTOM_DOMAIN`), e.g.
   `https://afrourban-production-media.ams3.digitaloceanspaces.com/media/...`.
   Override it in `app_settings` to put a CDN in front later.
6. **`DJANGO_ALLOWED_HOSTS`** lists only the admin hostname plus internal names
   (`backend`, `backend-blue`, `backend-green`, `localhost`, `127.0.0.1`): the gateway
   (Phase 6) sends the public hostnames to the frontend only.
7. **Offline tests added** (not in the task list): `terraform test` with mocked
   providers, wired into `task infra:validate`.

## Validation

| Check | Result |
| --- | --- |
| `terraform fmt -check -recursive` | pass |
| `terraform init -backend=false` / `validate` | pass |
| `terraform test` | 6 runs pass (3 assert behaviour, including tags-only; 3 expect validation failures) |
| `shellcheck infra/terraform/scripts/*.sh` | clean |
| `grep -rniE "veyndra\|lostapp\|10\.110\." infra/terraform` | nothing |
| `git check-ignore` | real tfvars, `backend.hcl`, `tfplan`, `.terraform/`, state ignored; examples and lock file trackable |

Nothing ran against any account: no plan or apply was made.

## For the maintainer (Phase 8)

- Create the `afrourban-terraform-state` bucket (private, versioning on) and the
  firewall-only DigitalOcean token.
- Fill in `production.tfvars` and `production.secrets.tfvars` from the examples. You
  need the Cloudflare account ID, the Zero Trust team domain and One-time PIN ID, the
  Resend DKIM value, your IP, and the admin and tester emails.
- Run `scripts/list-dns-records.sh afrourban.co` and adopt the existing records. The
  first plan must show only creates plus imports.
- The Cloudflare token in your keychain still failed verification earlier: fix it before
  the first plan.

## Notes for later phases

- **Phase 6:** the env key names in `github.tf` follow Shared contracts; `backend.keys`
  and `frontend.keys` must list the same names. The tunnel sends every hostname to
  `http://gateway:80`.
- **Phase 7:** production admits `v*` tags only. `rollback.yml` must be run from a `v*`
  tag that contains it, so it works for releases tagged after Phase 7 lands. Deploy reads `DROPLET_IP`, `DEPLOY_FIREWALL_ID`, `SSH_KNOWN_HOSTS`,
  `DEPLOY_SSH_KEY` and `DEPLOY_FIREWALL_TOKEN`; it is gated on the repository variable
  `PRODUCTION_ENABLED`. CI should run `terraform test` (no credentials needed).
- `task infra:validate` also runs `shellcheck infra/swarm/*.sh`, which fails until Phase 6
  adds that folder.
