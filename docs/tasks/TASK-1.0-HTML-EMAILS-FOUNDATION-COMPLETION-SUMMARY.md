# TASK 1.0: Shared layout and member emails — Completion Summary

**Feature:** [Branded HTML emails](../features/html-emails/design.md) · [task list](../features/html-emails/tasks.md) (Phase 1)
**Date:** 2026-12-24

**Status:** Completed

- New `apps/emails` app: `email_send`, the shared "Two looms" layout, logo template tags and sample data.
- The verification, deletion requested and deletion cancelled emails use the new layout. The old Design 4 files are deleted.
- Logo PNGs built by `npm run build:email-logos`. `sharp` is pinned to the 0.34 line that Next.js already installs.
- The default site name and the production sender in Terraform now read "AfroUrban". **The maintainer still has to run `terraform apply`.**
- Tests require both versions of every email, a sample for each, and no other app importing Django's mail functions.
