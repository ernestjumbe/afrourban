# TASK 4.0: Password reset pages — Completion Summary

**Feature:** [Branded HTML emails](../features/html-emails/design.md) · [task list](../features/html-emails/tasks.md) (Phase 4)
**Date:** 2026-12-24

**Status:** Completed

- `/password-reset` and `/password-reset/confirm`, reached from "Forgot your password?" on the login page.
- Both skip the Terms gate. The confirm page is kept out of search engines and sends no referrer.
- Sentry reports no longer include query strings or the referrer, which also protects the verification and deletion links.
- Unit and browser tests cover every state. Checked in both themes at 375px and 1280px.
