# TASK 2.0: Following, privacy and safety in Django — Completion Summary

**Feature:** [Member profiles](../features/member-profiles/design.md) · [task list](../features/member-profiles/tasks.md) (Phase 2)
**Date:** 2026-12-26

**Status:** Completed

- New app `apps/members` with follows, blocks and profile reports, 17 operations under `/api/v1/members/`, and reports in the Django admin. All access rules are in `members/selectors.py`.
- The tables for notifications and game invites exist too, so blocking can already delete invites. Their endpoints follow in Phase 3.
- `profile_quiz_page` in `quizzes` gives the quizzes on a profile: one row for each quiz, with the best score compared as an exact share.
- `GET /api/v1/profiles/{user_id}/` now follows the same rules. Others no longer see an age, and people without a profile page are `404`.
- `seed_dev` lets the sample members follow each other. It does nothing once one of them follows someone.
- **Decided while building:** accepting a withdrawn request is `404`. Unblocking always answers `204`, so it does not tell whether a username exists. Staff cannot block, because they have no member profile. A follow from before someone became staff gives them nothing.
