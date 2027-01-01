# afrourban Development Guidelines

Auto-generated from all feature plans. Last updated: 2026-04-27

AfroUrban combines a Django API with a Next.js editorial frontend. This file
preserves project-wide development constraints; component documentation describes
the current implementation rather than treating feature plans as shipped behavior.

## Quick reference

- **Stack**: Python 3.13 (Poetry constraint `^3.13`), Django 5.1 (`~5.1.3`), DRF,
  PostgreSQL/SQLite; Node 24 LTS, Next.js 16, React 19, TypeScript, Zod.
- **Entrypoints**: [backend/manage.py](backend/manage.py), [backend routes](backend/config/urls.py),
  [frontend layout](frontend/src/app/layout.tsx), and
  [local Compose stack](infra/docker-compose.local.yml).
- **Patterns**: Django services/selectors, versioned REST API, App Router with
  server components by default, and server-side frontend API integration.

## Active Technologies
- Python 3.11 (project constraint `^3.11`) + Django 5.1.2, Django REST Framework, SimpleJWT, drf-spectacular, structlog (006-add-username-privacy)
- Django ORM on PostgreSQL (production) / SQLite (dev+test), with new user-field migration (006-add-username-privacy)
- Python 3.11 (project constraint `^3.11`) + Django 5.1.2, Django REST Framework 3.17.1, drf-spectacular 0.29.0, structlog, SimpleJWT (existing project auth stack) (007-health-endpoint)
- Existing PostgreSQL (production) / SQLite (dev+test); no new persistent tables or migrations required (007-health-endpoint)
- Python 3.11 (project constraint `^3.11`) + Django 5.1.2, Poetry, pytest, Ruff, mypy, plus new `pre-commit` dev dependency (008-backend-precommit-hooks)
- Python 3.11 (project constraint `^3.11`) + Django 5.1.2, Django REST Framework 3.17.1, drf-spectacular 0.29.0, SimpleJWT 5.5.1, Pillow 12.1.1, structlog 25.2.0 (009-organization-profiles)
- Django ORM on PostgreSQL (production) / SQLite (dev+test), with one new `organizations_organization` table and media file references for logo/cover assets (009-organization-profiles)
- Django ORM on PostgreSQL (production) / SQLite (dev+test), with new `events_event` and `events_eventauditentry` tables plus media file references for optional cover images (010-add-events-app)
- Python 3.11 (project constraint `^3.11`) + Django 5.1.2, Django REST Framework 3.17.1, drf-spectacular 0.29.0, SimpleJWT 5.5.1, Pillow 12.1.1, structlog 25.2.0 (quiz-app)
- Django ORM on PostgreSQL (production) / SQLite (dev+test), with new `quizzes_*` tables (tags, questions, choices, quizzes, quiz questions, attempts, attempt questions) and media file references for optional choice images (quiz-app)

- Python 3.11 (project constraint `^3.11`) + Django 5.1.2, Wagtail 7 (headless CMS; Wagtail 8 needs Django 5.2), DRF, SimpleJWT; frontend adds `sanitize-html` (legal-pages)
- Django ORM with Wagtail page tables plus `legal_termsversion` and `legal_termsacceptance` (legal-pages)

- Python 3.11 + Django 5.1.2, Django REST Framework, SimpleJWT, drf-spectacular, structlog (005-api-url-versioning-docs)

- Python 3.13 (`^3.13`) + Django 5.1 (`~5.1.3`), Node 24 LTS + Next.js 16; Docker (per-app `backend/Dockerfile`, `frontend/Dockerfile`), Docker Swarm, nginx 1.28, cloudflared; Terraform ≥ 1.17 (DigitalOcean, Cloudflare, GitHub providers), Packer, Ansible; GitHub Actions (infrastructure)
- Managed PostgreSQL 17 and Valkey 8 in production; DigitalOcean Spaces for media via django-storages; Resend SMTP for email (infrastructure)

## Project Structure

```text
backend/                     Django project (HackSoft styleguide); run Python commands here
backend/config/              Settings, URLs, WSGI, Celery, schema, and error handling
backend/apps/users/          Accounts, authentication, and roles
backend/apps/profiles/       User profiles and policy checks
backend/apps/members/        Member pages, following, blocking, privacy and profile reports
backend/apps/notifications/  Notifications inside the site
backend/apps/organizations/  Organization profiles and branding
backend/apps/events/         Events and change auditing
backend/apps/quizzes/        Quizzes, question bank, and attempts
backend/apps/images/         Image uploads, sizes, and deleting images that nothing uses
backend/apps/places/         Standard list of towns and countries (GeoNames)
backend/apps/common/         Code shared by the domain apps (search words)
backend/apps/legal/          Legal pages (Wagtail CMS, headless) and Terms acceptance
backend/apps/emails/         Shared HTML email layout, email sending, and CMS email templates
backend/apps/health/         Application-process health endpoint
backend/tests/               Repository-level backend workflow tests
backend/docs/                Backend docs and API contracts (backend/docs/api/)
frontend/                    Next.js App Router application (source in frontend/src/)
infra/                       Compose files, env templates (infra/env/), Packer, Ansible, Terraform,
                             Swarm stacks and deploy.sh (infra/swarm/), infra tests
.github/workflows/          CI (pull requests), CD (v* tags), reusable deploy, Rollback
docs/                        Cross-component orientation
guide/                       Frontend design system and recipes
specs/                       Feature specifications and plans
Taskfile.yml                 Developer commands (task --list)
```

## Commands

Use the root Taskfile, or run Poetry from `backend/`:

```bash
task test:backend        # cd backend && poetry run pytest
task lint:backend        # cd backend && poetry run ruff check .
task typecheck:backend   # cd backend && poetry run mypy .
task up                  # docker compose (base + local override) up --build -d
task infra:validate      # terraform checks, shellcheck, infra tests
```

Backend apps follow the HackSoft layout: `apis.py` (`*Api` classes), `services.py`
(writes), `selectors.py` (reads), `serializers.py`, `models.py`, `urls.py`.

See [backend testing](backend/docs/testing.md) for runner differences and
[frontend setup](frontend/docs/setup.md) for frontend commands.

## Code Style

Python 3.13: Follow standard conventions

## Recent Changes
- access-passkeys: People sign in to Cloudflare Access with passkeys instead of emailed one-time codes (`infra/terraform/passkeys.tf`, [steps](infra/docs/deployment.md#passkeys-for-people)); the deploy check and the quiz tool keep their service tokens
- sample-questions: Staff can choose the question of the day for visitors without an account (`SampleQuestion` in the Django admin), optionally compared by chance with the automatic one, with daily totals of shown, answered and new accounts (`SampleQuestionResult`, `POST /api/v1/quizzes/question-of-the-day/events/`, frontend `/api/question-of-the-day/shown`, `/registration?question=<id>`)
- question-images: Added an optional image for a quiz question (`Question.image`, `image_description`, `image_credit`, upload kind `quiz_question`), shown under the question when playing alone, in live games, in the reviewed answers and in the question of the day, with a larger view that zooms (`QuestionImage`). The description is required, and the credit shows only after answering
- social-links: Added links to AfroUrban on Instagram, TikTok, Facebook, YouTube and X to the footer (`socialLinks` in `frontend/src/lib/site-config.ts`), in words, not icons ([design](docs/features/social-links/design.md))
- quiz-bookmarks: Added private quiz bookmarks (`QuizBookmark`, `/api/v1/quizzes/bookmarks/`, `/api/v1/quizzes/{quiz_id}/bookmark/`), the bookmark button on `/quizzes/[quizId]` and on the result of a quiz played alone, "Saved quizzes" on one's own profile page and at `/account/quizzes`, and `BookmarkToggle`, shared with events. Works with events switched off
- quiz-filters: Added filters on `/quizzes` (words, topic, country or region, difficulty, length, period, not played yet; `/api/v1/quizzes/filters/`), kinds and colours for tags (`TagKind`, `TopicColour`), countries and regions on quizzes, `Region` in `apps/places` (28 regions, filled by `places_load`), the topic "General" for published quizzes without one, "More like this" links on quiz pages, and `CollapsibleForm`, shared with `/search`
- google-tag-manager: Added an optional Google Tag Manager container (`NEXT_PUBLIC_GTM_ID` at the frontend build, Terraform `gtm_container_id`), off when empty, and with it a cookie banner (Silktide Consent Manager, copied into `frontend/src/vendor/silktide/`) and "Cookie settings" in the footer. Tags for Google Analytics, PostHog and Sentry live in `docs/features/google-tag-manager/`, and CD uploads the frontend's source maps to Sentry (repository secret `SENTRY_AUTH_TOKEN`)
- quizzes-only-launch: Switched off events and Brand Spaces for the launch with one switch per side (`EVENTS_AND_BRAND_SPACES_ENABLED` in Django, `NEXT_PUBLIC_EVENTS_AND_BRAND_SPACES_ENABLED` at the frontend build, both off by default): their pages and API routes answer 404, no menu, search or text names them, and the sample legal pages cover quizzes only (version 1.1)
- brand-space-rename: Renamed the feature people knew as "business" and "organization" to "Brand Space" in every text, share image, message and the Django admin, and moved its pages to `/brand-spaces`, `/account/brand-spaces`, `/og/brand-spaces/*.png` and `/search?type=brand-spaces` (no redirects); the code, API and database keep "organization"
- image-uploads: Added `apps/images` (`/api/v1/images/uploads/`, signed browser uploads straight to Spaces up to 10 MB, two WebP sizes made in the worker, a deletion list with a daily cleanup at 04:00 UTC, `images_resize_existing`, `IMAGE_UPLOAD_DIRECT`), `upload_id` instead of files in the avatar, logo, cover and quiz choice APIs, small image addresses in every answer, and an upload field with progress
- address-search: Added address suggestions from Geoapify (`apps/places/geoapify.py`, `/api/v1/places/addresses/`, `GEOAPIFY_API_KEY`, `GEOAPIFY_DAILY_LIMIT`), local times for events (`timezone`, `starts_on`, `ends_on`, `start_local`/`end_local`, `events_set_local_days` on every start and release), separate street, postcode and coordinates, `/api/v1/events/mine/` and `/api/v1/events/addresses/`, and frontend `/account/hosting` to create and edit events
- event-change-notifications: Added news about bookmarked events (kinds `event_changed` and `event_removed`, `event` in `/api/v1/notifications/`, `apps/events/announcements.py`, a `pre_delete` signal on `Event`), `HidePrivateRelationsMixin` for admin delete pages, and rows for them on `/notifications`
- event-bookmarks: Added private event bookmarks (`EventBookmark`, `/api/v1/events/bookmarks/`, `/api/v1/events/{event_id}/bookmark/`, `is_bookmarked` in every full event), the bookmark button on `/events` and `/events/[eventId]`, a section on one's own profile page, and frontend `/account/events`
- member-profiles: Added `apps/members` (`/api/v1/members/`: profiles, follows, requests, blocks, privacy, reports) and `apps/notifications` (`/api/v1/notifications/`, 90 days, daily cleanup at 03:30 UTC), a required date of birth (13 or older) at registration, a required username for every new account (`DJANGO_SUPERUSER_USERNAME`), game invites, people in `/search`, and frontend `/members/[username]`, `/notifications`, `/account/followers` and `/account/privacy` with a bell in the header
- multiplayer-quiz: Added live games for up to six players (`QuizGame`, `/api/v1/quizzes/games/`, `QUIZZES_GAME_MAX_TIME_LIMIT_SECONDS`, name reports in the Django admin), frontend `/quizzes/join` and `/quizzes/games/[code]` with short polling, and a private story image of the ranking
- share-previews: Added Open Graph and Twitter tags to every page (`frontend/src/lib/share/`, `pageMetadata`) and share images with a call to action at `/og/*.png` (`frontend/src/app/og/`); the frontend image is built with the public `SITE_URL`
- site-search: Added `/search` (events, businesses and quizzes by word, place and date), the `apps/places` standard place list (GeoNames, `places_load` on every start and release, `places_link` once for older events), a town on organizations and events, and search filters on the list APIs
- html-emails: Added `apps/emails` (one "Two looms" layout, `email_send`, branded Wagtail emails, the DEBUG-only `send_sample_emails` command), a working password reset (`users.send_password_reset_email` Celery task, frontend `/password-reset` and `/password-reset/confirm`), and logo PNGs built by `npm run build:email-logos`
- legal-pages: Added Wagtail 7 as a headless CMS (`/cms/`) for Terms, Privacy and Cookie pages (`apps/legal`, `/api/v1/legal/`), Terms version tracking with required acceptance at registration, a `terms_needs_acceptance` JWT claim, and frontend `/legal/[slug]` and `/legal/accept` routes with a proxy re-accept gate
- profile-editing: Added the signed-in `/account` frontend (profile, organizations, settings) via server actions, a `username` JWT claim, a same-origin `/media/` proxy, and the DEBUG-only `create_test_user` command for Django-backed Playwright specs
- infrastructure: Added production infrastructure (DigitalOcean droplet built by Packer and Ansible, Terraform for DigitalOcean, Cloudflare and the GitHub `production` environment, blue/green Docker Swarm behind a Cloudflare Tunnel, `infra/swarm/deploy.sh`), backend liveness `/livez` and readiness `/api/v1/health/ready/`, frontend `/api/live` and `/api/health`, per-app Dockerfiles, and GitHub Actions CI (pull requests), CD (`v*` tags) and Rollback; Python 3.13 and Node 24
- account-deletion: Added staged account deletion (`AccountDeletionRequest`, 30-day `USERS_ACCOUNT_DELETION_GRACE_DAYS`, emailed cancel link, daily Celery beat purge plus `purge_account_deletions` command, superuser admin endpoint), immediate organization deletion by owner or superuser, nullable `EventAuditEntry.actor`, and the frontend `/settings/account` and `/account-deletion/cancel` pages
- quiz-app: Added the backend-only `apps/quizzes` app (staff authoring API at `/api/v1/admin/quizzes/`, user quiz and attempt API at `/api/v1/quizzes/`, Django admin, `QUIZZES_ANSWER_GRACE_SECONDS` setting); no quiz frontend
- 010-add-events-app: Added Python 3.11 (project constraint `^3.11`) + Django 5.1.2, Django REST Framework 3.17.1, drf-spectacular 0.29.0, SimpleJWT 5.5.1, Pillow 12.1.1, structlog 25.2.0
- 009-organization-profiles: Added Python 3.11 (project constraint `^3.11`) + Django 5.1.2, Django REST Framework 3.17.1, drf-spectacular 0.29.0, SimpleJWT 5.5.1, Pillow 12.1.1, structlog 25.2.0
- 008-backend-precommit-hooks: Added Python 3.11 (project constraint `^3.11`) + Django 5.1.2, Poetry, pytest, Ruff, mypy, plus new `pre-commit` dev dependency

## Documentation

- [Project documentation](docs/AGENTS.MD): architecture, setup, and feature inventory.
- [Backend](backend/docs/AGENTS.MD): layout, routing, settings, errors, and tests.
- Domain ownership: [users](backend/apps/users/docs/AGENTS.MD), [profiles](backend/apps/profiles/docs/AGENTS.MD),
  [members](backend/apps/members/docs/AGENTS.MD) and
  [notifications](backend/apps/notifications/docs/AGENTS.MD) ([design](docs/features/member-profiles/design.md);
  frontend [members](frontend/src/app/members/docs/AGENTS.MD) and
  [notifications](frontend/src/app/notifications/docs/AGENTS.MD)),
  [organizations](backend/apps/organizations/docs/AGENTS.MD) (shown as "Brand Spaces", [design](docs/features/brand-space-rename/design.md)), [events](backend/apps/events/docs/AGENTS.MD)
  (bookmarks [design](docs/features/event-bookmarks/design.md), change notifications
  [design](docs/features/event-change-notifications/design.md), addresses, hosting and local times
  [design](docs/features/address-search/design.md)),
  [quizzes](backend/apps/quizzes/docs/AGENTS.MD) ([design](docs/features/quiz-app/design.md); bookmarks
  [design](docs/features/quiz-bookmarks/design.md); filters
  [design](docs/features/quiz-filters/design.md) and [how to tag a quiz](docs/features/quiz-filters/tagging.md); sample questions
  [design](docs/features/sample-questions/design.md); question images
  [design](docs/features/question-images/design.md) and [how to add one](docs/features/question-images/writing.md); multiplayer
  [design](docs/features/multiplayer-quiz/design.md) and
  [frontend](frontend/src/app/quizzes/games/docs/AGENTS.MD)),
  [images](backend/apps/images/docs/AGENTS.MD) ([design](docs/features/image-uploads/design.md),
  [launch steps](docs/features/image-uploads/launch.md)),
  [places](backend/apps/places/docs/AGENTS.MD) (search [design](docs/features/site-search/design.md); frontend
  [search route](frontend/src/app/search/docs/AGENTS.MD)),
  [legal](backend/apps/legal/docs/AGENTS.MD) ([design](docs/features/legal-pages/design.md); frontend
  [legal routes](frontend/src/app/legal/docs/AGENTS.MD)),
  [emails](backend/apps/emails/docs/AGENTS.MD) ([design](docs/features/html-emails/design.md)),
  and [health](backend/apps/health/docs/AGENTS.MD).
- [Frontend](frontend/docs/AGENTS.MD) and [infrastructure](infra/docs/AGENTS.MD): local
  containers, [deployment and releases](infra/docs/deployment.md),
  [DigitalOcean provisioning](infra/docs/digitalocean.md) and
  [rebuilding production](infra/docs/rebuild-production.md).
- [Repository tests](backend/tests/docs/AGENTS.MD) and
  [existing API reference](backend/docs/api/README.md).
- Frontend design: [design system](guide/FRONTEND_DESIGN_SYSTEM.md),
  [component guide](guide/COMPONENT_GUIDE.md), and [recipes](guide/RECIPES.md).
- [Existing README](README.md) retains pre-commit and local startup guidance;
  [specs](specs/) retain design history and intended work.

## Key concepts

- **Only quizzes are open.** Events and Brand Spaces are built but switched off ([what that means and how to open them](docs/features/quizzes-only-launch/launch.md)).
  What this file says about them is true with the switch on. A new page, link or text about them must check
  `EVENTS_AND_BRAND_SPACES_ENABLED` (`frontend/src/lib/features.ts`, `backend/config/settings/base.py`). Tests run with it on.
- Google Tag Manager uses AfroUrban's own container and loads only after the visitor accepts analytics or marketing in the cookie banner
  ([how, and launch steps](docs/features/google-tag-manager/launch.md)). Tags send page addresses to Google, so it never loads after arriving with
  a `token` in the address. Members under 18 or without a date of birth never get marketing (`session.user.isAdult`), members under 15 or without one never get analytics either (`session.user.mayChooseAnalytics`), and no age goes to the browser
  or to a tag. Browser errors reach Sentry through a tag in that container, never through site code
  ([Sentry](docs/features/google-tag-manager/sentry.md)), and visits reach Google Analytics and PostHog the same way ([Analytics](docs/features/google-tag-manager/analytics.md), never with Tag Manager's own "Google tag"; [PostHog](docs/features/google-tag-manager/posthog.md)); a new address that holds something private must be cleaned in all three tags: `sentry-tag.html`, `posthog-tag.html` and `analytics-tag.html`. Never tie a visit to an account. Call any new one-time secret in an address `token` too. Never edit `frontend/src/vendor/`.
- People see "Brand Space", always with both capitals. Code and the API say "organization", and older frontend code also says
  "business". Never change the case of the name in code. Addresses say `brand-spaces`.
- Django apps live in `backend/apps/<domain>/` (`AppConfig.name = "apps.<domain>"`,
  label `<domain>`); `backend/config/` is project configuration only.
- The frontend homepage shows the first quizzes and events to signed-in users and one public question of the day to everyone else (the four topics when there is none). `/quizzes`, `/events` and
  `/brand-spaces` are lists for signed-in users with a page for each item, and quizzes
  can be played at `/quizzes/attempts/[attemptId]`. Registration does not sign the user in; `/login` does.
- Frontend login uses Auth.js v5 (`frontend/src/auth.ts`) with encrypted session
  cookies and server-side refresh rotation against the Django token endpoints. Both Django tokens are in that cookie,
  so never put permissions or other long lists in a token: over 16 KB of headers, Node answers 431.
- Multiplayer quizzes: the server owns the clock and players' syncs move the game on. The browser never has
  two game requests open at once, and players' names never go to a font or emoji service.
- Who sees what of a member is decided only in `apps/members/selectors.py`. Members are named by username:
  never send another member's user ID, email address, age or date of birth.
- A quiz tag has a kind: topic, period or other. Only topics have a colour. Every published quiz has a topic: any code that changes the tags or
  the publishing of a quiz must go through `apps/quizzes/services.py`, or call `quizzes_ensure_topic`, which adds "General".
- Quizzes have countries and regions from `apps/places`, not towns. A region finds the countries in it, and a country never finds its region.
- An image of a question always has a description, for people who cannot see it. Its `image_credit` can give the answer away: send it only with the review of a
  finished attempt, with the result of the question of the day, and to staff.
- The sample question keeps totals only ([design](docs/features/sample-questions/design.md)). Never store or log who saw or answered it, and never send Django an account together with a question ID.
- Bookmarks of events and quizzes are private to the user who made them: never in the members API, the admin, a count or a log.
  `is_bookmarked` is about the caller, so load events with their viewer (`with_bookmarked`). A quiz never says it, because
  the quiz endpoint is public: ask `/quizzes/{quiz_id}/bookmark/`.
- News about an event is deleted and made again, never updated in place: reading marks every ID up to the
  newest one shown. `events` may import `notifications`, never the reverse. Never log who was told or how many.
- `start_at` and `end_at` are exact moments, for order and "has ended". People enter and see the clock at the
  event, in the event's `timezone`, and date searches use its local days. Format times only with `formatEvent*`.
- Only `apps/places/geoapify.py` knows Geoapify. It gets the typed text and nothing about the person, and tests
  never call it. Every address form must work by hand, because search can be off. Never log typed addresses.
- `is_mine` in a full event says who may use the hosting pages. It is false for staff who do not own the event.
  Addresses used before are private to the account.
- The bell's request must never refresh the login. Use `peekDjangoAccessToken()` for anything in the background.
- Only `apps/images` writes, resizes or deletes image files. Other apps take an `upload_id` and call `image_upload_use`.
  A replaced image waits 7 days on a list, and `QuerySet.update()` on an image field skips that list. Every image
  field must be in `IMAGE_FIELDS`. Never log a file name. `images` names the models of other apps only as text, except the user model.
- The browser sends image files straight to storage with a form that Django signed. This is the one exception to the
  BFF rule: it still never calls Django.
- Towns come only from the standard list in `apps/places`; use `place_for_event` or a `place_id`, never
  free text. `/search` keeps the whole search in its address, and every filter runs in Django.
- Health reports application-process availability only, not dependency readiness.
- Wagtail is headless: editors use `/cms/`, Next.js renders `/legal/*` from
  `/api/v1/legal/`. A new Terms version label forces users to re-accept.
- Keep backend, frontend, and container implementation details in their local docs.
- Production releases come only from `v*` tags (blue/green on Docker Swarm). Database
  migrations must be backward compatible with the previous release (expand/contract).

<!-- MANUAL ADDITIONS START -->
## Constitution Overrides

- Frontend work MUST use Next.js App Router under `frontend/src/app`; Pages Router usage is forbidden.
- Frontend route segments MUST colocate route-local components, logic, and types.
- React Server Components MUST be the default; add `'use client'` only for browser APIs, event handlers, or client hooks.
- The Next.js server MUST act as the BFF. Client code MUST NOT call the external Django API directly.
- Frontend authentication MUST use Auth.js v5 Credentials against the Django API with encrypted session token storage and server-side refresh rotation.
- Frontend validation and quality gates MUST use Zod, TypeScript strict mode, ESLint `next/core-web-vitals`, Vitest, Playwright, and `next build` with `output: 'standalone'`.
- Frontend UI MUST follow the AfroUrban design system ("Two looms") in `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, and `guide/RECIPES.md`.
- Pages MUST use the closest documented recipe and the shared tokens and classes in `frontend/src/app/styles/`. Colour means topic, gold is the one main action, corners are square, text is sentence case, and both the night and day themes must work. No raw hex colours in components.
- Pages MUST NOT show made-up content. A section with nothing in it says so.
<!-- MANUAL ADDITIONS END -->
