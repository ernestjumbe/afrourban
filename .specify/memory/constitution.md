<!--
  Sync Impact Report
  ==================
  Version change: 1.3.0 → 2.0.0
  Modified principles:
    - IX. UI Styling & Design System Fidelity (redefined: the "Two looms"
      design system replaces Design 4)
  Added sections: None
  Removed sections: None
  Templates requiring updates:
    - .specify/templates/plan-template.md ✅ updated
    - .specify/templates/spec-template.md ✅ updated
    - .specify/templates/tasks-template.md ✅ updated
    - .specify/templates/commands/*.md ⚠ directory not present (no action taken)
    - AGENTS.md ✅ updated
    - .github/agents/copilot-instructions.md ✅ updated
    - README.md ✅ no changes required
  Follow-up TODOs: None. Specs and task records written under Design 4 are
    history and stay as they are.
-->

# Afrourban Constitution

## Core Principles

### I. HackSoftware Django Styleguide Compliance (NON-NEGOTIABLE)

All Django application code MUST adhere to the
[HackSoftware Django Styleguide](https://github.com/HackSoftware/Django-Styleguide).

- Business logic MUST reside in services and selectors, never in views
  or serializers.
- Models MUST remain thin — no business logic in model methods beyond
  simple property accessors and validation.
- APIs MUST use dedicated input/output serializers; reuse of model
  serializers across boundaries is prohibited.
- Custom exceptions MUST follow the styleguide's error-handling
  patterns.
- All new Django apps MUST follow the prescribed directory layout:
  `services.py`, `selectors.py`, `models.py`, `urls.py`, `views.py`.

**Rationale**: A single authoritative style eliminates architectural
debates and keeps the codebase uniform as the team grows.

### II. API-First Design

Every feature MUST be designed as an API endpoint before any
presentation layer is built, following the
[Microsoft REST API Design Guidelines](https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design).

- Resources MUST be modelled around business entities, not database
  tables.
- Endpoints MUST use standard HTTP methods (GET, POST, PUT, PATCH,
  DELETE) with correct status codes.
- Collection endpoints MUST support filtering, pagination, and sorting.
- API documentation MUST be generated and maintained with
  `drf-spectacular`, and the published schema MUST use OpenAPI 3.0+.
- APIs MUST be explicitly versioned with URL namespaces such as
  `/api/v1/`, `/api/v2/`, and so on.
- All API URL routes MUST be registered in an `api_urlpatterns` list in
  the main `urls.py`, then included under the `/api/` namespace.
- Breaking API changes MUST be introduced in a new version namespace
  rather than replacing existing versioned endpoints in place.
- Deprecated API versions MUST include a documented deprecation policy
  with deprecation date, planned removal date, and migration path.
- Error responses MUST use a consistent JSON envelope with `type`,
  `title`, `status`, and `detail` fields (RFC 9457 Problem Details).

**Rationale**: API-first decouples frontend from backend and enables
third-party integrations from day one while keeping contracts explicit
and safely evolvable over time.

### III. Test-First Development

Tests MUST be written before production code using the Red-Green-Refactor
cycle. Testing MUST be sensible and proportionate — not excessive.

- Backend tests MUST use pytest and be invoked via `poetry run pytest`.
- Frontend unit and component tests MUST use Vitest.
- Frontend end-to-end tests MUST use Playwright for route protection,
  authentication journeys, and critical BFF flows.
- Every backend service function and selector MUST have at least one
  happy-path test and one error-path test.
- Frontend route segments, server actions, route handlers, and shared
  validation schemas MUST each have behavior-focused tests at the most
  appropriate layer.
- Integration tests MUST cover API endpoint request/response contracts.
- Unit tests MUST NOT hit the database or external APIs; use mocks,
  fakes, or contract fixtures when necessary.
- Factories (e.g., `factory_boy`) MUST be used over hand-crafted
  backend fixtures.
- Coverage targets SHOULD aim for meaningful coverage of business logic
  and user-critical frontend paths rather than arbitrary percentage
  thresholds.

**Rationale**: Test-first development catches defects early and serves
as living documentation without burdening the team with bureaucratic
coverage mandates.

### IV. Code Quality Enforcement

All code MUST pass automated quality gates before merge.

- **Backend linting**: Ruff MUST be the sole Python linter and
  formatter. Backend code MUST produce zero Ruff warnings under the
  project's configured rule set.
- **Backend typing**: mypy MUST be run in strict mode on Python
  application code. All function signatures MUST include type
  annotations. `type: ignore` comments MUST include an error code and
  justification.
- **Frontend typing**: TypeScript strict mode MUST be enabled for all
  frontend code. Unsafe casts, `any`, and unchecked external payloads
  MUST be isolated behind explicit Zod parsing boundaries.
- **Frontend linting**: ESLint MUST enforce the `next/core-web-vitals`
  configuration for the frontend.
- **Validation**: Zod MUST be used for frontend environment variables,
  form inputs, and external API response validation.
- Quality checks MUST run in CI and locally. Backend checks MUST use
  `poetry run ruff check .` and `poetry run mypy .`. Frontend checks
  MUST include lint, typecheck, Vitest, Playwright coverage for changed
  flows, and a production `next build`.

**Rationale**: Automated static analysis eliminates entire classes of
bugs and enforces consistency without manual review overhead.

### V. Structured Observability

All runtime output MUST use structured JSON-formatted logging.

- Python's `logging` module MUST be configured with a JSON formatter
  (e.g., `python-json-logger` or `structlog`).
- Every log entry MUST include at minimum: `timestamp`, `level`,
  `logger`, and `message` fields.
- Request-scoped context (e.g., `request_id`, `user_id`) MUST be
  attached to log entries via middleware or context variables.
- Print statements MUST NOT appear in production code.

**Rationale**: Structured logs enable machine parsing, dashboarding, and
alerting — critical for operating a production platform.

### VI. Simplicity & Reuse

Code MUST remain simple, maintainable, and free of unnecessary
abstraction.

- Existing, well-maintained third-party packages MUST be preferred
  over writing new functionality. Before implementing any utility,
  search PyPI for an established solution.
- YAGNI: features or abstractions MUST NOT be added speculatively.
  Every line of code MUST serve a current, concrete requirement.
- Functions MUST be short and single-purpose. If a function exceeds
  ~30 lines, it SHOULD be decomposed.
- Comments MUST explain *why*, not *what*. Self-documenting naming is
  required.

**Rationale**: Simplicity reduces onboarding time, lowers defect rates,
and keeps velocity sustainable.

### VII. Poetry-Managed Toolchain

All Python commands MUST be executed through Poetry.

- Dependencies MUST be managed exclusively via `pyproject.toml` using
  Poetry. Direct `pip install` is prohibited.
- All development commands (tests, linting, type checking, migrations,
  management commands) MUST be run via `poetry run <command>`.
- Lock file (`poetry.lock`) MUST be committed to version control.
- Dependency groups MUST be used to separate dev, test, and production
  dependencies.

**Rationale**: A single dependency manager ensures reproducible
environments across development, CI, and production.

### VIII. Frontend Server-First BFF Architecture (NON-NEGOTIABLE)

All frontend work MUST follow modern Next.js App Router practices and
use the Next.js server as the Backend-for-Frontend for the Django API.

- The frontend MUST use the App Router exclusively under
  `frontend/src/app`. The Pages Router is forbidden.
- Route segments MUST colocate their components, logic, and route-local
  types. Shared UI MUST live under `frontend/src/components`, shared
  utilities under `frontend/src/lib`, shared hooks under
  `frontend/src/hooks`, shared types under `frontend/src/types`, and
  route protection in `frontend/src/middleware.ts`.
- React Server Components MUST be the default. `'use client'` MAY be
  added only for browser APIs, event handlers, or React client hooks.
- The Next.js server MUST broker external API access. Client code MUST
  NOT call the Django REST API directly. Mutations MUST use Server
  Actions. Client-side data fetching MUST use internal Route Handlers
  under `frontend/src/app/api/` when a browser request is required.
- Server Components MUST fetch data with native `fetch`, use Next.js
  caching and revalidation intentionally, and provide explicit loading
  and error boundaries.
- Sensitive credentials, API keys, refresh tokens, and server-only URLs
  MUST NEVER be exposed to the client bundle.
- Authentication MUST use Auth.js v5 with the Credentials provider
  against the Django `/api/v1/auth/login/` endpoint.
- Django-issued access and refresh tokens MUST be stored in the
  encrypted Auth.js session token via callbacks. Token refresh MUST be
  implemented in the Auth.js `jwt` callback using
  `/api/v1/auth/refresh/`, and expired refresh tokens MUST force
  re-authentication.
- Protected frontend routes MUST use Auth.js middleware and redirect
  unauthenticated users to login.
- Server Components and Route Handlers calling external APIs MUST load
  the user session via `auth()`, attach
  `Authorization: Bearer <accessToken>`, and fail closed when the
  session is absent or invalid.
- Frontend deployments MUST validate required environment variables at
  build time with Zod, including `AUTH_SECRET`, `AUTH_TRUST_HOST`,
  `API_URL`, and any `NEXT_PUBLIC_*` values intentionally exposed.
- The frontend build output for container deployment MUST set
  `output: 'standalone'` in `next.config.js`.

**Rationale**: A server-first BFF keeps authentication, authorization,
and API contracts on the trusted server boundary while aligning the
frontend with current Next.js operational and performance best
practices.

### IX. UI Styling & Design System Fidelity (NON-NEGOTIABLE)

All frontend UI work MUST follow the AfroUrban design system ("Two
looms") and the guide documents that define its tokens, components, and
page recipes.

- Frontend styling decisions MUST follow `guide/FRONTEND_DESIGN_SYSTEM.md`,
  `guide/COMPONENT_GUIDE.md`, and `guide/RECIPES.md` before inventing
  new patterns.
- Colours, fonts, and shared classes MUST come from
  `frontend/src/app/styles/`. Components MUST NOT contain raw colour
  values.
- Night is the default theme and day is the reader's choice. Every page
  and component MUST work in both.
- Block colour MUST mean topic: music, food, art and style, or history
  and community. In lists of stories, quizzes, and events, block width
  MUST mean time. On the homepage and in mixed lists, pattern MUST mean
  a quiz. Bare threads MUST mean there is nothing there yet. None of
  these may be used as decoration.
- The gold button MUST be kept for the main action: one per form or
  page introduction.
- Headings, buttons, labels, and menus MUST use Familjen Grotesk, and
  running text MUST use Source Sans 3. Text MUST be in sentence case and
  at least 16px. Uppercase tracked labels and small labels above
  headings are prohibited.
- Headings that hold names or CMS text MUST go through
  `displayFontClass()`, so letters the headline font lacks never mix two
  fonts in one name.
- Corners MUST be square, except on a person's photo. Shadows,
  gradients, blur, translucent panels, and background patterns are
  prohibited.
- Motion MUST only answer something the person did, and MUST respect
  reduced-motion settings.
- Text contrast MUST be at least 4.5:1 in both themes, focus MUST stay
  visible, and colour MUST NOT be the only sign of anything.
- Pages MUST NOT show made-up content or controls that do nothing. An
  empty section MUST say that it is empty.
- Page composition MUST follow the closest recipe, and components MUST
  reuse the closest documented pattern, before anything new is added. A
  new pattern MUST be added to the guides in the same pull request.
- Mobile layouts MUST keep the menu, search, and filters easy to reach.
- Frontend reviews MUST verify that the implemented page cites the
  closest matching recipe or documented component pattern whenever a
  full page or shared component is introduced.

**Rationale**: When each colour, width, and pattern has one meaning,
people learn to read the site at a glance. One shared set of tokens and
components keeps those meanings the same on every page.

## Technology Stack

| Layer | Technology | Version Constraint |
|-------|-----------|-------------------|
| Language | Python | ^3.11 |
| Framework | Django | 5.1.x |
| Database | PostgreSQL | (via psycopg2-binary) |
| Package Manager | Poetry | latest stable |
| Test Runner | pytest | latest stable |
| Linter/Formatter | Ruff | latest stable |
| Type Checker | mypy | latest stable |
| API Schema | drf-spectacular | OpenAPI 3.0+ |
| Logging | structlog or python-json-logger | latest stable |
| Frontend Framework | Next.js | App Router-only current stable |
| Frontend Auth | Auth.js | v5 |
| Frontend Validation | Zod | latest stable |
| Frontend Unit/Component Testing | Vitest | latest stable |
| Frontend E2E Testing | Playwright | latest stable |
| Frontend Design System | AfroUrban "Two looms" guides | current repo version |
| WSGI Server (prd) | Gunicorn | latest stable |
| Containerisation | Docker + docker-compose | per compose files |

- New dependencies MUST be evaluated against the simplicity principle
  before adoption: check maintenance status, license compatibility,
  and community traction.
- Framework upgrades MUST be accompanied by a migration plan and full
  test suite pass.

## Development Workflow

### Local Development

1. Clone the repository and run `poetry install`.
2. When a frontend workspace is present, install frontend dependencies
  with the frontend package manager and commit the lock file.
3. Copy environment variables from the template and configure backend
  and frontend settings, including the Auth.js and API URL variables
  required by the frontend.
4. Run migrations: `poetry run python manage.py migrate`.
5. Start the backend dev server with `poetry run python manage.py
  runserver` or use `docker-compose -f docker-compose.local.yml up`.
6. When frontend work is in scope, run the Next.js dev server from the
  frontend workspace and verify middleware-protected routes locally.

### Code Change Lifecycle

1. **Branch**: Create a feature branch from `main`.
2. **Write tests first**: Add failing tests for the new behaviour.
3. **Implement**: Write the minimal code to make tests pass.
4. **Quality gates**: Run `poetry run ruff check .`,
  `poetry run mypy .`, and `poetry run pytest` for backend changes.
  Frontend changes MUST also pass lint, TypeScript strict typecheck,
  Vitest, the relevant Playwright coverage, and `next build`. For API
  contract changes, `poetry run python manage.py spectacular --file
  schema.yaml --validate` MUST also pass.
5. **Review**: Open a pull request; reviewers MUST verify constitution
   compliance.
6. **Merge**: Squash-merge into `main` after approval.

### CI Quality Gates (required to pass before merge)

- `poetry run ruff check .` — zero warnings
- `poetry run mypy .` — zero errors
- `poetry run pytest` — all tests green
- Frontend lint, TypeScript strict typecheck, Vitest, Playwright, and
  `next build` — required when frontend code changes; all MUST pass
- `poetry run python manage.py spectacular --file schema.yaml --validate`
  — required for API changes; schema validation MUST pass

## Governance

This constitution is the authoritative source of engineering standards
for the Afrourban project. It supersedes all other conventions,
informal agreements, or ad-hoc practices.

- **Compliance**: Every pull request MUST be reviewed against these
  principles. Violations MUST be resolved before merge.
- **API compliance evidence**: Pull requests that add or modify APIs
  MUST show `drf-spectacular` schema updates, versioned path compliance,
  `api_urlpatterns` registration in main `urls.py`, and deprecation
  policy updates when applicable.
- **Frontend compliance evidence**: Pull requests that add or modify
  frontend code MUST show App Router placement, server/client boundary
  justification, Auth.js v5 token handling, Zod validation coverage,
  Vitest/Playwright evidence for the affected flows, and the design
  system recipe or component pattern that the UI follows.
- **Amendments**: Any change to this constitution MUST be proposed via
  pull request, reviewed by at least one maintainer, and documented
  with a version bump.
- **Versioning**: The constitution follows Semantic Versioning:
  - MAJOR: Principle removed or fundamentally redefined.
  - MINOR: New principle or section added, or material expansion.
  - PATCH: Clarifications, wording fixes, non-semantic refinements.
- **Complexity justification**: Any deviation from these principles
  MUST be documented in the relevant plan's Complexity Tracking table
  with a clear rationale and rejected alternatives.

**Version**: 2.0.0 | **Ratified**: 2026-03-19 | **Last Amended**: 2026-12-24
