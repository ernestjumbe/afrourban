# Project documentation

Cross-component orientation for AfroUrban. Use component docs for implementation
details and existing API/design references for their established contracts.

## Quick reference

- **Stack**: Django 5.1.2/DRF backend; Next.js 16/React 19 frontend.
- **Commands**: root [Taskfile.yml](../Taskfile.yml) (`task --list`).
- **Entrypoints**: [backend](../backend/manage.py), [frontend](../frontend/src/app/layout.tsx),
  and [local stack](../infra/docker-compose.local.yml).
- **Patterns**: HackSoft-style Django apps in `backend/apps/`, App Router, and server-side API calls.

## Structure

- This directory contains flat project guides.
- [backend/docs/api/](../backend/docs/api/) contains the existing endpoint inventory, schemas, and deprecation policy.
- [Backend docs](../backend/docs/AGENTS.MD) and
  [frontend docs](../frontend/docs/AGENTS.MD) own technical details.

## Documentation

- [Architecture](architecture.md): system boundaries and component relationships.
- [Setup](setup.md): choose native or container development.
- [Features](features.md): current behavior and explicit implementation gaps.
- [API reference](../backend/docs/api/README.md): existing API documentation.
- [Infrastructure](../infra/docs/AGENTS.MD): local containers, production on DigitalOcean
  and Cloudflare, [deployment and releases](../infra/docs/deployment.md).
- [Root instructions](../AGENTS.md): project-wide constraints.
- [Design guides](../guide/README.md): existing visual language and recipes.

## Key concepts

- Source is evidence of behavior; [specs](../specs/) describe intent and history.
- Backend capabilities are not automatically available as frontend screens.
- Authentication requirements exceed the current frontend implementation.
- Keep new project docs flat; preserve existing documentation and link to it.
