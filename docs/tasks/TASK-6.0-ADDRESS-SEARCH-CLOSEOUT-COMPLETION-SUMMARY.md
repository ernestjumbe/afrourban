# Task 6.0: closeout of address search, event form and local times

**Feature:** [address search, event form and local times](../features/address-search/design.md) · **Completed:** 2026-12-28, except 6.6 · **Branch:** `feat/address-search`

## What was done

- A lasting browser test, `frontend/tests/e2e/account-hosting.spec.ts`: a member creates an event in Lagos with a browser in Los Angeles, uses its address for a second one, edits it and adds a cover. Another member is refused.
- Project docs, guides and `AGENTS.md` describe the feature. Two older designs say that UTC days and times were replaced.
- A [launch list](../features/address-search/launch.md) with the message to Geoapify, the proposed privacy text, and how to switch the search on and off. The sample privacy page of the development data has a short version.
- design.md has a section with everything decided while building.

## Not done

- **6.6, handing over the launch list.** The check with a real key (4.7) was done afterwards: see the [phase 4 summary](TASK-4.0-ADDRESS-SEARCH-BUSINESS-FORM-COMPLETION-SUMMARY.md).

## Checks

| Check | Result |
| --- | --- |
| Backend tests on SQLite | 2,095 passed, 65 skipped |
| Backend tests on PostgreSQL 17 | 2,160 passed, none skipped |
| Ruff, mypy, migration check, `task infra:validate` | clean |
| Frontend unit tests, ESLint, `tsc`, `next build` | 1,016 passed, clean |
| Browser tests as in CI | 45 passed, 13 skipped |
| Browser tests with Django and PostgreSQL | 54 passed. The 4 tests of the Terms gate in `legal.spec.ts` failed there, because that site ran with the login secret of `.env.local`. They pass in the run as in CI. |

**Upgrade.** A PostgreSQL database was built with the code of `main` and its development data, and then upgraded. All 26 events, 12 businesses, 4 bookmarks, 11 notifications and the audit entry kept every old value. Nobody was notified. An event that the previous release saved after the migration got its time zone and days from the command. A second run changed nothing.

**Times.** Events at 18:00 in Lagos, Leeds and Los Angeles, and an online one in London time, showed 18:00 on the event page and in the week view, in a browser in Tokyo. The Los Angeles event was found by its local day. Homepage, search, saved events, profile and hosting showed the right day, and the Lagos share image its time. Moving the bookmarked Lagos event made one notification. New coordinates alone made none.

## Every requirement and its check

Backend tests are in `backend/apps/*/tests/`, frontend tests in `frontend/tests/`.

| Requirement | Checked by |
| --- | --- |
| FR-1, FR-2 | `unit/address/address-picker.test.tsx`; limit of 5 in `places/test_geoapify.py` |
| FR-3 | `places/test_geoapify.py` with sample and real answers |
| FR-4 | `unit/account/hosting/event-form.test.tsx`, `unit/account/organizations/organization-form.test.tsx`. The state is not shown: Django takes it from the town |
| FR-5 | `places/test_selectors.py`, `places/test_api_addresses.py`; the sentence in `organization-form.test.tsx` |
| FR-6 | `events/test_address.py`, `organizations/test_address.py`, both form tests |
| FR-7, FR-14 | `address-picker.test.tsx`, both form tests, `e2e/account-hosting.spec.ts` |
| FR-8 | `address-picker.test.tsx`, `unit/components/page-shell.test.tsx` |
| FR-9, FR-13 | `address-picker.test.tsx`, `event-form.test.tsx`, `e2e/account-hosting.spec.ts` |
| FR-10 to FR-12, FR-36 | `events/test_api_hosting.py`; the other member in `e2e/account-hosting.spec.ts` |
| FR-15 | `OrganizationForm` gives `AddressFields` no earlier addresses (read in the code) |
| FR-16, FR-18 | `unit/account/hosting/pages.test.tsx`, `actions.test.ts`, `unit/account/account-nav.test.tsx`, `unit/lists/list-pages.test.tsx` |
| FR-17, FR-21 | `event-form.test.tsx`, `schemas.test.ts` |
| FR-19 | `actions.test.ts`, `pages.test.tsx`, `e2e/account-hosting.spec.ts` |
| FR-20 | `unit/details/detail-pages.test.tsx` |
| FR-22 | `events/test_announcements.py`, `events/test_address.py`, `actions.test.ts` |
| FR-23 to FR-26 | `events/test_times.py`, `events/test_local_time.py`, `actions.test.ts` |
| FR-27, FR-28 | `unit/events/format.test.ts`, `unit/lists/`, and the look at every page above |
| FR-29, FR-30 | `events/test_times.py` |
| FR-31 | `unit/notifications/event-news.test.tsx`, `notifications/test_event_services.py` |
| FR-32 | `events/test_times.py`, and the upgrade above |
| FR-33 to FR-35 | `organizations/test_address.py`, `events/test_api_hosting.py`, `organization-form.test.tsx` |
| FR-37 | `places/test_api_addresses.py` |
| FR-38, FR-39 | `places/test_geoapify.py` |
| FR-40, FR-41 | `places/test_geoapify.py`, `backend/tests/test_sentry.py`, `infra/tests/test_keys.py` |
| FR-42 | **Open.** The text is proposed in the launch list. The maintainer approves and publishes it |
