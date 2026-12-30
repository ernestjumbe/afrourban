# Repository workflow tests

This directory tests backend contributor-workflow configuration and the
project-level `config/` package, not application features. Domain tests live with
their Django apps.

## Quick reference

- **Stack**: pytest, Python `pathlib`, and YAML parsing.
- **Entrypoint**: [test_pre_commit_config.py](../test_pre_commit_config.py).
- **Patterns**: read repository files as data and assert shared workflow contracts.

## Structure

- [test_pre_commit_config.py](../test_pre_commit_config.py) checks hook IDs,
  order, stages, repository-scoped Poetry commands, and README instructions.
- [test_liveness.py](../test_liveness.py): `GET /livez` in `config/wsgi.py` answers
  without Django; every other path is delegated.
- [test_admin_access.py](../test_admin_access.py): `AdminAccessMiddleware` with
  signed test JWTs (a locally generated RSA key replaces Cloudflare's certs), for the admin and the quiz
  tool's API paths.
- [test_production_settings.py](../test_production_settings.py): imports
  `config.settings.production` fresh from a dummy environment and checks each
  settings group; restores the original modules afterwards.
- [__init__.py](../__init__.py) marks the test package.

## Documentation

- [Backend testing](../../docs/testing.md): settings, runners, and gates.
- [Existing README](../../../README.md): contributor pre-commit workflow under test.
- [Frontend tests](../../../frontend/tests/docs/AGENTS.MD): separate UI test ownership.

## Key concepts

- Run from `backend/`:

  ```bash
  poetry run pytest tests/test_pre_commit_config.py
  ```

- Tests load [.pre-commit-config.yaml](../../../.pre-commit-config.yaml) and
  [README.md](../../../README.md) from the repository root (two levels above this package).
- Expected hooks run Ruff, mypy, then pytest, always across repository state.
- These tests assert configuration and guidance; they do not execute the hooks.
- Do not move app API/service tests here merely because this directory is named
  `tests`; follow the affected app's existing layout.
