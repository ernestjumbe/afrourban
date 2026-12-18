# TASK Registration & JWT integration — Completion Summary

**Feature**: [Legal pages & ToS acceptance](../features/legal-pages/design.md) · **Completed**: 2026-12-18

## What was implemented

- `RegisterInputSerializer` accepts `accept_terms` and `terms_version`. Once a Terms version exists, both are required and a stale version raises 409.
- `user_create` records the acceptance (source `registration`, with IP and user agent) in the same transaction.
- `build_token_claims` adds `terms_needs_acceptance`.
- New `CustomTokenRefreshSerializer` recomputes that claim on refresh.
- The user admin shows the acceptance history inline.

## Design decisions

- The refresh serializer was added beyond the task list. Without it, the claim copied from the refresh token stays stale after accepting.

## Key files

- `backend/apps/users/{serializers,services,apis,claims,admin}.py`

## Testing

- `apps/users/tests/test_register_terms.py` and `test_claims_terms.py`.
- The full backend suite passes: 1011 tests, plus ruff and mypy.
