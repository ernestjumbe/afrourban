# Task 3.0: address search in Django

**Feature:** [address search, event form and local times](../features/address-search/design.md) · **Completed:** 2026-12-28 · **Branch:** `feat/address-search`

## What was built

- `POST /api/v1/places/addresses/` finds streets, buildings and venues in every country, each with its town in our list. Without a key it answers `available: false`.
- A business stores its street, postcode and coordinates apart. `physical_address` is built from them, and a client that sends only that still works.
- An event stores coordinates. Postcode and state are optional, so an address in Ghana can be saved. Full event answers have the town as `place`.
- Changing an address without new coordinates removes the saved ones, in the API and in the Django admin.
- The key and the daily limit can reach the production backend, and never the frontend.

No page uses any of this yet. That is Phase 4 and 5.

## Decisions made while building

These go into design.md in task 6.5.

1. **Traces are filtered in `before_send_span`.** Sentry SDK 3 sends each span by itself and has no `before_send_transaction`.
2. **Outgoing requests get no Sentry trace headers.** The SDK adds them to every request by default, so Geoapify would have received them. This holds for all outside services.
3. **Redirects from Geoapify are not followed**, because the key would go along to the new address.
4. **The label has the real town**, also when `place` is only the nearest one. Otherwise people in a village would not know their own address.
5. **A result with neither a street nor a venue is left out.** It would only name a town.
6. **`physical_address` with the same text also removes the parts**, as FR-34 says. A blank one is still an error.
7. **Terraform had to allow the new secret.** `app_secrets` refuses names it does not know, so the key could not have been set.
8. **Coordinates are read-only in the admin.** Street and postcode of a business can be edited there.

## Key files

- `backend/apps/places/geoapify.py`, `selectors.py` (`address_search`, `address_place_match`, `place_nearest`), `services.py` (`coordinates_validate`)
- `backend/apps/organizations/services.py` (`resolve_address`), `backend/apps/events/services.py`
- `backend/config/sentry.py`, `infra/swarm/env/backend.keys`, `infra/terraform/variables.tf`
- Migrations `organizations.0004_address_parts` and `events.0007_coordinates`. Both only add columns that may be empty, and a constraint.

## Checks

- 2,078 backend tests passed, 65 skipped. Ruff, mypy and the migration check are clean.
- PostgreSQL 17: 535 tests of events, places, notifications and organizations passed.
- Terraform (format, validate, 6 tests), shellcheck and 50 infra tests passed.
- Each Sentry filter was switched off in turn, and a test failed each time.
- A running server on PostgreSQL without a key: `available: false` when signed in, 401 when signed out, and the typed text was not in the server's log. The database came from before this phase, with a business written without the new columns.
- With the full list of 31,758 towns, matching one address took 2 to 50 ms.
- The public OpenAPI file did not change.

## Known limits

- **Geoapify itself was never called.** The sample answers are written by hand from its documentation. Task 4.7 compares them with real ones, and needs AfroUrban's own key.
- After a rollback, the older release changes only `physical_address`. The street and postcode of a business that is edited there stay behind.
- In the local stack, all containers read the same settings file, so there the frontend container also has the key. In production it does not.
