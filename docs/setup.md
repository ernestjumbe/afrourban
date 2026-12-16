# Project setup

## Prerequisites

- Git and access to this repository.
- Native development: Python 3.13, Poetry, Node.js 24 LTS and npm.
- Container development: Docker Engine/Desktop with Compose v2, and Task. The
  Compose stack includes PostgreSQL, Valkey and Mailpit, so nothing else is needed.
- Appropriate local configuration and access to required external services.
  Do not commit credentials or copy secret values into documentation.

## Getting started

Choose a workflow rather than starting duplicate servers on the same ports:

1. **Native**: follow [backend setup](../backend/docs/setup.md), then
   [frontend setup](../frontend/docs/setup.md).
2. **Containers**: `cp infra/env/.env.local.example infra/env/.env.local`, then
   `task up`. Details in [Compose setup](../infra/docs/setup.md).
3. Visit the frontend at `http://localhost:3030` and backend at
   `http://localhost:8000` with the default local ports.

The [existing README](../README.md) retains startup and pre-commit instructions.

## Configuration

Backend, frontend, and container configuration are separate concerns:

- [Backend configuration](../backend/docs/setup.md#configuration) owns Django
  settings selection, database/cache/email configuration, and local paths.
- [Frontend configuration](../frontend/docs/setup.md) owns validated runtime
  values and the server-side API base URL.
- [Container configuration](../infra/docs/setup.md#configuration) owns injected
  environment files, container DNS, and published ports.

Use the API address reachable by the Next.js server, which differs between a
native process and a container. Do not expose server-only credentials to the browser.

## Development workflow

- Read [root constraints](../AGENTS.md) and the component's local orientation
  before changing code.
- Use [backend checks](../backend/docs/testing.md) and
  [frontend checks](../frontend/docs/testing.md) for the affected component.
- Preserve the [design system](../guide/FRONTEND_DESIGN_SYSTEM.md) and
  [recipes](../guide/RECIPES.md) for UI changes.
- Confirm [feature status](features.md) before assuming a route, session, or
  product screen is implemented.
