# TASK 7.0: GitHub Actions (CI, CD, deploy, rollback) — Completion Summary

**Feature:** [Infrastructure](../features/infrastructure/design.md) ·
[task list](../features/infrastructure/tasks.md) (Phase 7)
**Date:** 2026-12-16
**Status:** Complete. Linted locally; not yet run on GitHub (see "Not verified").

## What was implemented

Four workflows in `.github/workflows/`. They follow lostapp's workflows, with only one
environment (production), tags-only deploys and AfroUrban's names.

| File | Trigger | Does |
| --- | --- | --- |
| `ci.yml` | pull request into `main`; `workflow_call` | Five jobs: **backend** (Ruff, mypy, missing migrations, pytest on Python 3.13), **frontend** (ESLint, `tsc`, Vitest, `next build` on Node 24), **e2e** (Playwright, Chromium), **infra** (`terraform fmt`/`validate`/`test`, ShellCheck, `infra/tests`), **images** (`docker build --target prod` for both apps, not pushed). |
| `cd.yml` | push of a `v*` tag; Run workflow | **Plan:** refuses any ref that is not a `v*` tag; runs CI only when the commit is not on `main`. **Build:** pushes `ghcr.io/<owner>/afrourban-{backend,frontend}:sha-<commit>`, skipping an image that already exists. **Deploy:** calls `deploy.yml`. Does nothing until Terraform has set `PRODUCTION_ENABLED`. |
| `deploy.yml` | `workflow_call` only | Uses the `production` environment, queued on `deploy-production`. Checks its inputs and that production is provisioned, then logs in to GHCR. Opens TCP 22 on the deploy firewall to the runner's IP only, first removing stale rules. Connects to the droplet over SSH with the pinned host key and runs `deploy.sh render-env` and `deploy.sh deploy` or `swap`. Always runs `status`, closes port 22 and deletes the key files. |
| `rollback.yml` | Run workflow (`mode`: `swap` or `version`, plus `version`) | Refuses to run unless started from a `v*` tag. `swap` calls `deploy.yml` with `mode: swap`. `version` resolves the tag to its commit, checks that both images exist in GHCR (it never rebuilds), and redeploys them. |

The names match Terraform's GitHub environment (`infra/terraform/github.tf`):
`DROPLET_IP`, `DEPLOY_FIREWALL_ID`, `SSH_KNOWN_HOSTS`, `PUBLIC_URL`, the hostnames and
replica settings (variables); `DEPLOY_SSH_KEY`, `DEPLOY_FIREWALL_TOKEN`,
`CLOUDFLARE_TUNNEL_TOKEN`, `VALKEY_PASSWORD`, `CF_ACCESS_CLIENT_ID` and
`CF_ACCESS_CLIENT_SECRET` (secrets); and the repository variable `PRODUCTION_ENABLED`.

Every third-party action is pinned to a commit SHA with its version in a comment.

## Decisions (and where they differ from the task list)

1. **CD's manual run has no `ref` input.** Production admits only `v*` tags, so the run
   must start from a tag anyway. "Use workflow from" picks it, and Plan rejects anything
   else. An input would only allow a mismatch between the run's ref and the deployed
   commit.
2. **No candidate/promote step and no image scan** (lostapp has both). Build waits for CI
   instead, so a `sha-` image still means "CI passed". An image scan (for example grype)
   can be added to the build job later.
3. **The frontend image gets `RELEASE_ID=<tag>` at build time.** Prerendered pages need
   it. A second tag on the same commit reuses the image, so those pages keep the first
   tag; server-rendered pages and Sentry use the deployed tag. This is documented in
   `infra/docs/deployment.md`.
4. **The infra job installs only `pytest` and `PyYAML`** (versions from
   `backend/poetry.lock`), not the backend's whole environment. The 40 infra tests pass
   that way.
5. **Playwright runs in CI.** The suite needs no Django and took 33 s locally (20 tests),
   well under the 10-minute limit.
6. **`ruff format --check` is not in CI.** About 50 existing backend files are not
   formatted with it, so the check would fail on code this phase did not touch.
7. **Deploy fails fast on an unprovisioned environment**, including when
   `SSH_KNOWN_HOSTS` is still Terraform's placeholder comment. It also stops at once on
   a host-key mismatch, because retries would get the runner banned by fail2ban.

## Validation

- `actionlint .github/workflows/*.yml` (1.7.12, with ShellCheck for `run:` scripts): clean.
  It flagged one `docker info | grep -q` race under `pipefail`, which is now fixed.
- CI's infra commands, run locally in a fresh venv with only pytest and PyYAML:
  `pytest infra/tests` gave 40 passed, and ShellCheck on the job's file list is clean.
- `npx playwright test`: 20 passed in 33 s.
- The backend and frontend gates (Ruff, mypy, pytest, ESLint, `tsc`, Vitest, `next
  build`) passed in earlier phases and are unchanged by this one.

## Not verified

- **No workflow has run on GitHub.** Nothing is committed or pushed. The next step is a
  pull request with Phases 1–7, to watch CI run (task 7.5).
- **CD, deploy and rollback cannot run until Phase 8** has provisioned production.
- **(user)** Add a branch ruleset on `main` that requires the CI jobs. CD skips CI for
  commits on `main` on the assumption that this ruleset exists.

## Files

- New: `.github/workflows/ci.yml`, `cd.yml`, `deploy.yml`, `rollback.yml`
- Docs: `infra/docs/deployment.md` (status note, files table, new section "The pipeline:
  CI → CD → deploy" with releasing, images and the ruleset, rollback how-to),
  `infra/docs/AGENTS.MD`, `backend/docs/testing.md` and `frontend/docs/testing.md` (CI
  sections)

## Notes for Phase 8

- After `terraform apply`, `PRODUCTION_ENABLED=true` turns CD on. The first `v0.1.0` tag
  pushed before the host key is pinned fails in "Check the inputs" with
  `missing: SSH_KNOWN_HOSTS`. That is expected: pin the key, apply again, and re-run.
- The first image push creates the GHCR packages `afrourban-backend` and
  `afrourban-frontend`. They are private, which is fine, because the runner's login is
  forwarded to Swarm.
