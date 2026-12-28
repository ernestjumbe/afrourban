# Task 3.0: guides, check in the browser and closeout

**Feature:** [Brand Space rename](../features/brand-space-rename/design.md) · **Completed:** 2026-12-28 · **Branch:** `feat/brand-space-rename`

## What was changed

- The naming rule is in the design system, `AGENTS.md` and the account docs. Current docs use the new name and addresses.
- The two privacy texts that wait to be published use the new name. The message to Geoapify is as it was.

## Checked with Django

A separate backend without a Geoapify key ran beside the local stack.

- **Whole browser suite:** 59 of 61 passed at first. One failure was an old address in `account-organizations.spec.ts`, which passes since it was corrected. The other is a test in `legal.spec.ts` that expects no Django, and passes without it.
- **By script and by eye:** adding, searching, opening signed out, hosting an event for a Brand Space, and deleting. Adding a logo is covered by the browser test. After deleting, its page is "not found".
- **Old words:** the script read every page it opened. Only texts from the FR-6 table were left.
- **Widths:** at 375, 900, 920, 960 and 1000px, signed in, nothing in the header overlaps or leaves the page.
- **Themes, share images and admin** look right. The day theme was looked at on the list and the account page.

## Goals of the design

1. One name on pages, messages, share images and the admin: yes, with the two small exceptions in design section 7.
2. No old word in a page address: yes.
3. API paths, fields, values and tables unchanged: yes.
4. Nothing works differently: the test suites pass with only words and addresses changed.

## Left for the maintainer

- Run `migrate` on the local database, or `task up`.
- Legal pages already in a local database keep the old words until edited in `/cms/`.
- A legal review of the privacy texts, and whether the Terms should explain "Brand Space".
- Check that the name "Brand Space" is free to use in the countries of the launch.
