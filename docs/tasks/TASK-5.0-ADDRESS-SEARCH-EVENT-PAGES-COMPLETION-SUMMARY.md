# Task 5.0: pages to create and edit events

**Feature:** [address search, event form and local times](../features/address-search/design.md) · **Completed:** 2026-12-28 · **Branch:** `feat/address-search`

## What was built

- "Hosting" in the account menu lists the events a member hosts, coming up and past, for themselves and for their businesses.
- Members can create an event, at a place or online, and then add a cover image. They can edit it later.
- "Find the address" on the event form offers the addresses the account used before, from its events and its businesses.
- `/events` has "Create event", and the page of an event has "Edit event" for its host.
- Django has `GET /events/mine/`, `GET /events/addresses/`, and `is_mine` in every full event.

## Decisions made while building

These go into design.md in task 6.5.

1. **All errors show at once.** Zod skips the checks between fields when one field is wrong, so details and location are checked apart and the errors are joined.
2. **Saving sends no times when neither they nor the zone changed.** A time that occurs twice when the clocks go back would otherwise move by an hour, and people with a bookmark would be told.
3. **Saving sends the saved state or region back.** The form does not show it. Without it, the location of an older event could count as changed.
4. **A failed list of businesses is shown on the form.** The host is final, so an event must not become a personal one by accident.
5. **A venue typed by hand stays when the chosen address has none.** Changing the venue keeps the coordinates. Changing street, postcode or town removes them.
6. **A browser zone that the server does not list is added to the choices**, such as `Asia/Calcutta`, the older name of `Asia/Kolkata`.
7. **Both forms share `AddressFields`**, and both account lists of events share `EventLists`.
8. **`is_mine` is now required in `EventSchema`.** The frontend and Django must be released together, as for phases 1 and 2.

## Key files

- `backend/apps/events/`: `selectors.py`, `permissions.py`, `serializers.py`, `apis.py`, `tests/test_api_hosting.py`
- `frontend/src/app/account/hosting/`: `actions.ts`, `_lib/`, `_components/EventForm.tsx`, and the three pages
- `frontend/src/components/address/AddressFields.tsx`, `frontend/src/components/account/form-field.tsx`, `frontend/src/lib/forms/fields.ts`

## Checks

- Backend: 2,095 tests passed and 65 skipped on SQLite. The events, places and organizations tests also passed on PostgreSQL 17 (498). Ruff, mypy and the migration check are clean.
- Frontend: 1,016 unit tests passed. `eslint`, `tsc` and `next build` clean.
- Browser tests without Django, as in CI: 44 passed, 12 skipped.
- Browser tests with a separate Django and PostgreSQL 17: profile, businesses, saved events, event news, search and members passed.
- In Chromium, without a Geoapify key: created an event in Lagos for a business, added a cover, changed the title, created an online event, and picked the used address with the keyboard. 18:00 stayed 18:00 on the event's page. Another member and a staff account got "not found" on the edit page and did not see the address.
- Looked at in both themes and at phone width. The browser sent requests only to our own site.
- **Found and corrected:** a chosen time zone went back to the first one after an error, and "Starts" and "Ends" did not line up when only one had an error.

## Known limits

- The browser check was a script that is not in the repository. Task 6.1 adds the lasting browser test.
- The search was not tried with a real key. That is still task 4.7.
- An event cannot be deleted by its host. The design leaves that out.
