# System architecture

## Overview

AfroUrban is one repository with a Django REST backend and a separately built
Next.js frontend. Django domain apps live in `backend/apps/`, beside [backend/manage.py](../backend/manage.py);
[backend/config/](../backend/config/) contains shared configuration. The frontend is an
editorial shell with registration and verification server actions in the current
checkout, not a complete city-guide application.

## Key design decisions

1. **Separate presentation and domain logic**: Next.js owns rendered pages;
   Django owns account and domain persistence.
2. **Server-side frontend integration**: the Next.js server acts as the BFF.
   Current registration actions call Django from the server, not directly from
   browser code.
3. **Domain-oriented backend**: accounts, profiles, members, notifications,
   organizations, events, quizzes, standard place names, and process health have separate apps and local documentation.
5. **Headless CMS for legal content**: Wagtail (admin at `/cms/`) stores legal
   pages; Django serves them as JSON at `/api/v1/legal/` and Next.js renders
   them. Wagtail never renders public HTML. See the
   [legal app](../backend/apps/legal/docs/architecture.md).
6. **One email layout**: `apps/emails` renders and sends every email as HTML and
   text, including Wagtail's staff emails. See
   [emails](../backend/apps/emails/docs/architecture.md).
4. **Intent is not implementation**: the root constitution requires Auth.js v5
   encrypted sessions and refresh rotation, but the
   [frontend manifest](../frontend/package.json) has no Auth.js dependency.

## Component relationships

```text
Browser -> Next.js pages and server actions -> Django API
                                             -> relational database
                                             -> media storage and email
                                             -> Geoapify (address suggestions, optional)
Browser -> media storage (image uploads, with a form that Django signed)
Celery worker -> media storage (makes both sizes, deletes what nothing uses)
Django configuration -> Redis-compatible cache and Celery infrastructure
```

[Local containers](../infra/docs/setup.md) assemble frontend, Django, Celery
worker/beat, and Flower. Their presence does not establish any business task
workloads or prove external services are available.

## Production

Production runs on one DigitalOcean droplet behind Cloudflare. Nothing on the droplet
listens on the internet: Cloudflare reaches it through an outbound tunnel.

```text
Browser ─HTTPS─► Cloudflare (DNS, TLS, Access) ─tunnel─► cloudflared ─► gateway (nginx)
                                                                          │ live colour
                                    afrourban.co, www ──► frontend (Next.js) ─► backend (Django)
                                    admin.afrourban.co ─► backend: staff paths only
backend, Celery ─► managed PostgreSQL 17 (VPC) · Valkey (in the swarm) · Spaces (media) · Resend · Geoapify
```

- **The BFF boundary holds at the edge.** The public hostnames are routed only to the
  Next.js server. Django is reachable from outside only on the admin hostname, behind
  Cloudflare Access: for `/admin/`, `/cms/`, `/documents/` and `/static/`, and for the staff
  quiz API and its sign-in, which the quiz tool (`afrourban-content`) uses with its own service token. The frontend calls Django
  inside the swarm at `http://backend:8000/api/v1`.
- **Images do not pass through the BFF.** This is the one exception. A server action asks Django for a signed
  form, and the browser sends the file to Spaces with it. A private original becomes two public files in the
  worker. See the [images app](../backend/apps/images/docs/architecture.md).
- **Blue/green.** Two complete copies of the app (blue and green) run on a single-node
  Docker Swarm. A release deploys to the idle copy, checks it, then switches the
  gateway. The database is shared, so migrations must work with the previous release.
- **Releases come only from `v*` tags.** CI runs on pull requests; CD builds images and
  deploys when a `v*` tag is pushed.
- Infrastructure is code: Packer and Ansible build the host image, Terraform creates
  everything else and writes the app's settings into GitHub. See
  [infrastructure](../infra/docs/AGENTS.MD), [deployment](../infra/docs/deployment.md)
  and [infrastructure architecture](../infra/docs/architecture.md).

## Data model

Accounts connect to user profiles and owned organizations. Events belong either
to a person or an organization and record selected changes in audit entries.
Django owns these relationships; the frontend does not maintain a separate
persistent domain model. Quizzes use a shared question bank (tags, questions,
choices) attached to quizzes, plus per-user attempts that snapshot the served
questions, timing, and outcomes; no frontend consumes them yet. Legal pages are
Wagtail pages; each published Terms of Service version is recorded, and users'
acceptances of those versions form an append-only audit trail. See
[backend relationships](../backend/docs/architecture.md) and the
[quizzes architecture](../backend/apps/quizzes/docs/architecture.md).

Multiplayer quizzes use short polling, not WebSockets: each browser asks for the game's
state every 1.5 to 2 seconds. Django stays a plain WSGI application, and both colours of a
release can serve the same game. The server owns the clock, and players' own requests move
the game forward. See the [multiplayer design](features/multiplayer-quiz/design.md).

Events store exact moments and the time zone of the place. Django works out the local days when it saves an
event, because SQLite and PostgreSQL cannot both do so in a query. Pages turn the moment back into local time.

Address suggestions go from the browser to Next.js, to Django, to Geoapify. **The browser never contacts
Geoapify**, and Geoapify gets only the typed text. Django caches the answers, limits the requests of each
person and of everyone together, and matches each address to a town of its own list. Towns, time zones and
the forms do not depend on Geoapify. See the [design](features/address-search/design.md).

Members follow and block each other in `apps/members`. **One place decides who sees what:** its
selectors. Other apps ask them and do not repeat the rules. `quizzes` may import `members` and
`notifications`, never the other way round, except in the two apps' `apis.py`. `events` may import
`notifications`, and `notifications` never imports `events`.

Notifications use polling too: the bell asks the Next.js server for a number once a minute.
**That request must never refresh the login.** Refresh tokens work once, and the frontend runs as
two copies that do not share a new one. See
[how notifications work](../frontend/src/app/notifications/docs/implementation.md).

## Patterns in use

- [Backend](../backend/docs/AGENTS.MD): DRF `*Api` classes, input/output serializers,
  read selectors, and write services.
- [Frontend](../frontend/docs/architecture.md): App Router, server components,
  Zod validation, and route-local interactive components.
- [Registration](../frontend/src/app/registration/docs/implementation.md):
  server-action integration with incomplete passkey orchestration.
- [Design guidance](../guide/FRONTEND_DESIGN_SYSTEM.md): dark-first editorial UI,
  with [documented recipes](../guide/RECIPES.md), not dashboard conventions.
