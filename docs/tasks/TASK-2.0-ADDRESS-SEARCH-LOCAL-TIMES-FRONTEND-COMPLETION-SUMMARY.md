# Task 2.0: local times on every page

**Feature:** [address search, event form and local times](../features/address-search/design.md) · **Completed:** 2026-12-28 · **Branch:** `feat/address-search`

## What was built

- Every page shows an event's time by the clock where the event is: event pages, lists, the week view, homepage, search, saved events, profiles, notifications and share images.
- An event at a place says "local time". An online event names its zone, such as "London time". An event in `UTC` says "UTC".
- The week view places an event under its local day.
- "Times are in UTC." is now "Times are local to each event.", and "Days are in UTC." is now "Days are local to each event."

## Decisions made while building

These go into design.md in task 6.5.

1. **Notifications go by the clock when an event moves between places.** Django compares moments. An event at 18:00 that moves from Leeds to Lagos and stays at 18:00 only says "has moved", because "New time: 18:00, Before: 18:00" helps nobody. If it becomes 19:00 in Lagos, which is the same moment, the row does tell the new time. A move to or from "online" follows Django.
2. **A time zone that Node.js does not know is shown in UTC.** Django can have a newer list. One event must not break a whole page. On 2026-12-28 Node.js knew all 597 names that Django accepts.
3. **`weaveWeeks` sorts the events by local day first**, not only the weeks at the end. Within a day they keep the order of their moments.

## Key files

- `frontend/src/app/events/_lib/format.ts`: all event times. `eventTimes()` in `schemas.ts` gives it what it needs.
- `frontend/src/app/events/_lib/weeks.ts`, `frontend/src/app/notifications/_components/EventNews.tsx`

## Checks

- 906 unit tests passed. `eslint`, `tsc` and `next build` clean.
- Browser tests without Django, as in CI: 44 passed, 12 skipped.
- Browser tests with a separate Django and PostgreSQL 17: all passed but one. `legal.spec.ts` ("does not gate the legal pages themselves") expects that no legal pages exist, and passes without Django. Earlier summaries report the same.
- In Chromium, with events in Lagos, Leeds, Los Angeles, online in New York and online in UTC: the same local time or day on every page in FR-28. The homepage shows only the next few events, so there it was checked with the one in Lagos. A search for one day finds an event on its local day and not on its UTC day.
- The share image with the longest zone name fits on its two lines.

## Known limits

- "Today" and "This weekend" in search still start from the day in UTC, because the server does not know the reader's zone (design 7.7).
- Lists follow the exact moment, so 12:00 in New York stands below 12:00 in UTC.
