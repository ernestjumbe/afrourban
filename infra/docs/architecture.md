# Production architecture

What runs in production, how a request finds its way to the right container, and why it
is built this way. The step-by-step deploy is in [deployment](deployment.md); the cloud
resources are in [DigitalOcean](digitalocean.md). Design:
[infrastructure design](../../docs/features/infrastructure/design.md) (FR-16 to FR-22).

## Why Docker Swarm with blue/green

- **One droplet is enough** for AfroUrban today, and Swarm is built into Docker: no
  cluster to run, but it still gives rolling updates, health-based restarts, secrets,
  configs and overlay networks.
- **Blue/green** means the new release starts next to the old one and is checked before
  any visitor reaches it. If something is wrong, the old release is still running and a
  switch back takes seconds.
- **No open ports.** `cloudflared` dials out to Cloudflare, so the droplet's firewall
  keeps 80 and 443 closed. Only SSH from trusted IPs (and, during a deploy, from the
  GitHub runner) is allowed in.

## Stacks and networks

| Stack | Services | Networks |
| --- | --- | --- |
| `afrourban-edge` | `gateway` (nginx ×2), `cloudflared` (×2) | `edge`, `afrourban-blue`, `afrourban-green` |
| `afrourban-blue` | `backend` ×2, `frontend` ×2, `celery-worker`, `celery-beat` | `afrourban-blue` |
| `afrourban-green` | same as blue | `afrourban-green` |
| `afrourban-data` | `valkey` | `afrourban-blue`, `afrourban-green` |

- Each colour has its **own overlay network**. Inside it the short names `backend`,
  `frontend` and `valkey` are unambiguous, so the same settings work in both colours
  (for example the frontend's `API_URL=http://backend:8000/api/v1`).
- The **gateway joins both colour networks** and addresses a colour through extra aliases:
  `frontend-blue`, `backend-green` and so on.
- **Valkey joins both colour networks** with the alias `valkey`.
- PostgreSQL (managed) is reached over the private VPC; media goes to DigitalOcean
  Spaces over HTTPS. Neither runs in the swarm.
- **Members' images do not pass through the swarm.** The browser sends them straight to
  Spaces with a form that Django signed, and the Celery worker reads them from there.
  Staff images (Django admin and the CMS) do pass through the gateway and Django.
- The colour networks are *attachable*, so `deploy.sh`'s one-off jobs (migrations, smoke
  tests) can join them.

## Routing

Cloudflare's tunnel sends every hostname to `http://gateway:80`
([`terraform/cloudflare.tf`](../terraform/cloudflare.tf)). The gateway
([`gateway.conf.template`](../swarm/nginx/gateway.conf.template)) then decides:

| Hostname | Path | Goes to |
| --- | --- | --- |
| `afrourban.co` | every path | `frontend-<ACTIVE_COLOR>:3000` |
| `www.afrourban.co` | every path | `301` to `https://afrourban.co<same path>` |
| `admin.afrourban.co` | no `Cf-Access-Jwt-Assertion` header | `403` |
| `admin.afrourban.co` | `/` | `302` to `/admin/` |
| `admin.afrourban.co` | `/admin/…`, `/cms/…`, `/documents/…`, `/static/…` | `backend-<ACTIVE_COLOR>:8000` |
| `admin.afrourban.co` | `/api/v1/admin/quizzes/<id>/publish/` and `…/unpublish/` | `403` |
| `admin.afrourban.co` | the rest of `/api/v1/admin/quizzes/…` and exactly `/api/v1/auth/token/` | `backend-<ACTIVE_COLOR>:8000`, for the quiz tool |
| `admin.afrourban.co` | anything else | `404` |
| any other host | | `444` (connection closed, no answer) |
| port 8080 | `/healthz` | the gateway's own health (`ok <colour>`); not reachable through the tunnel |

Things to notice:

- **The public site never reaches Django directly.** Even `/api/v1/...` and `/admin/` on
  `afrourban.co` go to the frontend. The Next.js server is the BFF: it calls the backend
  over the colour's private network (AGENTS.md, constitution overrides).
- **Admin is behind Cloudflare Access twice.** Cloudflare only lets staff through and
  adds a signed `Cf-Access-Jwt-Assertion` header. The gateway refuses requests without
  the header, and Django verifies its signature ([`config/admin_access.py`](../../backend/config/admin_access.py)),
  which is the real security boundary.
- **The quiz tool has its own way in.** `afrourban-content` sends quiz drafts to the staff
  quiz API with a Cloudflare service token
  ([`terraform/content_access.tf`](../terraform/content_access.tf)), then signs in as its
  own staff account. Its token does not open the admin, and a staff member's one-time PIN
  does not open its two paths: Django checks a different audience for each. The gateway
  refuses these paths when they contain dots, encoded characters or double slashes,
  because nginx and Django could read such a path differently. It also refuses publishing
  and unpublishing: the permission the tool needs to add questions to a quiz allows both,
  and people publish in the Django admin.
- **Before launch the whole site is behind Cloudflare Access** too
  ([`terraform/site_access.tf`](../terraform/site_access.tf)). The gateway does not
  change at launch; only Cloudflare does.
- Every answer from a routed host carries **`X-Afrourban-Color`**. The deploy's checks
  use it to prove which colour actually served a request.
- nginx resolves `frontend-<colour>` and `backend-<colour>` **per request** through
  Docker's DNS (`resolver 127.0.0.11`), so it starts even when a colour does not exist
  yet and notices new containers within 10 seconds.
- **Request sizes:** the admin host accepts bodies up to 45 MB, because one quiz question
  form can hold several pictures of up to 10 MB. The public site accepts 11 MB, which is
  only a ceiling: no image is sent there.
- The visitor's IP comes from Cloudflare's `CF-Connecting-IP` header.

## Capacity

Droplet `s-2vcpu-4gb`. Memory **limits** (ceilings, not reservations):

| Part | Limit |
| --- | --- |
| Live colour: backend 2 × 512M, frontend 2 × 512M, worker 1G, beat 256M | ≈ 3.3 GB |
| Standby colour (no worker or beat) | ≈ 2 GB |
| Valkey (`maxmemory 256mb`) | 384M |
| Edge: gateway 2 × 128M, cloudflared 2 × 128M | 512M |
| Virus scanner, only during the daily scan ([details](digitalocean.md#virus-scanner)) | 1.5 GB, uses 1 to 1.4 GB |

The limits add up to more than 4 GB, but the processes use far less than their limits
when idle. `STANDBY=running` is the default. If the droplet's memory graphs show
pressure, set `STANDBY=stopped` (Terraform `deploy_settings.standby`): the old colour is
scaled to zero after a deploy and a switch back then takes a minute instead of seconds.

The worker has 1 GB because it resizes images: one large image can take about 500 MB. It
works on one image at a time, whatever its number of processes. The web containers never
resize.

PostgreSQL is a managed `db-s-1vcpu-1gb` single node.

## Settings flow

```text
Terraform ──► GitHub `production` environment (secrets + variables)
                  │  deploy.sh render-env + env/*.keys allow-lists
                  ▼
        settings file per service ──► Swarm secret (named after its content)
                  │  load-env.sh at container start
                  ▼
        process environment ──► Django settings / Next.js env.ts
```

Because secrets are named after their content, a colour keeps exactly the settings it
was started with. Switching back to the standby restores its old configuration as well
as its old code.
