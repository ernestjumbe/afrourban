# TASK 4.0: Profile and account pages — Completion Summary

**Feature:** [Member profiles](../features/member-profiles/design.md) · [task list](../features/member-profiles/tasks.md) (Phase 4)
**Date:** 2026-12-26

**Status:** Completed

- `/members/[username]` shows what the viewer may see, with following, blocking, reporting and a link to copy. The full lists are below it. Signed-out visitors get a login prompt that names nobody.
- `/account/followers` has requests, followers and the people you follow. `/account/privacy` has the private switch, the four parts and blocked people. Both are hidden for staff.
- **Looked at against the real backend** with five accounts, one of them staff, on a phone and a wide screen, in both themes, by keyboard, and with a name of 100 characters.
- **Fixed after looking:** saved checkboxes looked cleared, the header covered "Blocked people", and buttons wrapped badly beside long names.
