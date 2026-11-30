# afrourban Development Guidelines

Auto-generated from all feature plans. Last updated: 2026-05-10

## Active Technologies
- PostgreSQL (via psycopg2-binary) (001-user-profile-apps)
- Python ^3.11 + Django 5.1.x, djangorestframework, djangorestframework-simplejwt (from feature 001) (002-age-verification-field)
- Python ^3.11 + Django 5.1.x, Django REST Framework, `rest_framework_simplejwt`, `structlog`, `factory_boy` (tests) (003-email-verification-registration)
- PostgreSQL (SQLite for local dev) — new `EmailVerificationToken` table; `is_email_verified` field on `CustomUser` (003-email-verification-registration)
- Python 3.11+ + Django 5.1.2, Django REST Framework, SimpleJWT, py_webauthn (004-passkey-auth)
- PostgreSQL (prod), SQLite (local/test) — new `WebAuthnCredential` model (004-passkey-auth)
- Python 3.11 for the existing backend; Node.js 20 LTS + TypeScript 5.x for the new frontend + Next.js App Router, React 19, Zod, ESLint `next/core-web-vitals`, Vitest, Playwright, existing Docker Compose stack; Auth.js v5 reserved for future protected routes (011-nextjs-frontend-app)
- N/A for the delivered homepage; file-based frontend source, static assets, and environment configuration only (011-nextjs-frontend-app)
- Python 3.11 (backend), TypeScript 5.x (frontend, Next.js 16) + Django 5.1.2, Django REST Framework 3.17.1, SimpleJWT 5.5.1, drf-spectacular, structlog (backend); Next.js 16, React 19, Auth.js v5, Zod, Tailwind CSS (frontend) (012-frontend-registration-flow)
- PostgreSQL (production) / SQLite (dev+test); no new tables or migrations required (012-frontend-registration-flow)

- Python ^3.11 + Django 5.1.x, djangorestframework, djangorestframework-simplejwt, Pillow (profile images) (001-user-profile-apps)

## Project Structure

```text
afrourban/
frontend/
tests/
```

## Commands

- `docker compose -f docker-compose.local.yml up --build frontend django celery_worker celery_beat flower`
- `cd frontend && npm run build`
- `poetry run pytest`
- `poetry run ruff check .`

## Code Style

Python ^3.11: Follow standard conventions

## Recent Changes
- 012-frontend-registration-flow: Added Python 3.11 (backend), TypeScript 5.x (frontend, Next.js 16) + Django 5.1.2, Django REST Framework 3.17.1, SimpleJWT 5.5.1, drf-spectacular, structlog (backend); Next.js 16, React 19, Auth.js v5, Zod, Tailwind CSS (frontend)
- 011-nextjs-frontend-app: Added Python 3.11 for the existing backend; Node.js 20 LTS + TypeScript 5.x for the new frontend + Next.js App Router, React 19, Zod, ESLint `next/core-web-vitals`, Vitest, Playwright, existing Docker Compose stack; Auth.js v5 reserved for future protected routes
- 004-passkey-auth: Added Python 3.11+ + Django 5.1.2, Django REST Framework, SimpleJWT, py_webauthn


<!-- MANUAL ADDITIONS START -->
## Local Compose Workflow

- Local services run from the repository root via `docker-compose.local.yml`.
- The `frontend` service builds from `frontend/Dockerfile.local`, runs `npm run dev`, bind-mounts `./frontend` to `/app`, and uses the named volume `frontend_node_modules:/app/node_modules`.
- The `django` service exposes port `8000`; the `frontend` service exposes `${FRONTEND_PORT:-3030}` and depends on `django`.
- If frontend dependencies change and the running compose stack still reports missing Node modules, rebuild the `frontend` service and refresh the `frontend_node_modules` volume if needed so the container install state matches `frontend/package.json` and `frontend/package-lock.json`.

## Constitution Overrides

- Frontend work MUST use Next.js App Router under `frontend/src/app`; Pages Router usage is forbidden.
- Frontend route segments MUST colocate route-local components, logic, and types.
- React Server Components MUST be the default; add `'use client'` only for browser APIs, event handlers, or client hooks.
- The Next.js server MUST act as the BFF. Client code MUST NOT call the external Django API directly.
- Frontend authentication MUST use Auth.js v5 Credentials against the Django API with encrypted session token storage and server-side refresh rotation.
- Frontend validation and quality gates MUST use Zod, TypeScript strict mode, ESLint `next/core-web-vitals`, Vitest, Playwright, and `next build` with `output: 'standalone'`.
- Frontend UI MUST follow AfroUrban Design 4 guidance in `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, and `guide/RECIPES.md`.
- Pages MUST use the closest documented recipe and preserve the dark-first editorial visual language: gold trim, serif narrative headings, uppercase tracked sans UI, gold primary actions, terracotta category accents, restrained motion, and no dashboard/SaaS styling drift.
<!-- MANUAL ADDITIONS END -->
