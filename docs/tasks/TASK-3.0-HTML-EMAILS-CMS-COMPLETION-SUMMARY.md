# TASK 3.0: CMS emails — Completion Summary

**Feature:** [Branded HTML emails](../features/html-emails/design.md) · [task list](../features/html-emails/tasks.md) (Phase 3)
**Date:** 2026-12-24

**Status:** Completed

- Wagtail's workflow, comment and password reset emails now have branded HTML beside their plain text.
- Tests run real submit, approve and reject workflows, and check every notification template that Wagtail ships.
- **Found and fixed:** the "page approved" email linked to "None". `LegalPage.full_url` now returns the public address.
