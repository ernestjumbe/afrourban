# TASK 1.0: Social media links in the footer — Completion Summary

**Feature:** [Social links](../features/social-links/design.md) · [task list](../features/social-links/tasks.md)
**Date:** 2026-12-30

**Status:** Completed. Built, not released.

## What was built

The footer of every page links to Instagram, TikTok, Facebook, YouTube and X, under the main footer links. The addresses are in `socialLinks` in `frontend/src/lib/site-config.ts`. The links are words, not icons ([why](../features/social-links/design.md#6-words-not-icons)).

## What was checked

- All 1209 unit tests, the type check, lint and the production build pass. The new test failed before the footer was changed.
- In Chromium, on the production build with events off: 1280 pixels in both themes, 390 pixels at night and 320 pixels by day. No sideways scrolling, and every link is 44 pixels high.
- The browser test suite was not run.

## Before release

Open each of the five links once by hand. All five addresses answered 200, but social media sites can also do that for a profile that does not exist.
