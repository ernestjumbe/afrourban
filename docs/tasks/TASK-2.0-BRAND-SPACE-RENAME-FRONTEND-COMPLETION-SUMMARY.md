# Task 2.0: "Brand Space" on every page and in every address

**Feature:** [Brand Space rename](../features/brand-space-rename/design.md) · **Completed:** 2026-12-28 · **Branch:** `feat/brand-space-rename`

## What was changed

- The pages moved to `/brand-spaces`, `/account/brand-spaces` and `/og/brand-spaces/<id>.png`. The search type is `brand-spaces`. Old addresses give "not found".
- Every text of FR-6 to FR-9: menus, pages, forms, messages, labels for screen readers, share texts and share images.
- The link for a missing town ends in `#brand-space-edit-place`, and so does the ID of the field.
- The route docs and the "Words" rule in the account docs.

## Decisions

- `TYPE_NAMES` is in `search/_lib/params.ts`, with `heading` and `inSentence`. No code changes the case of the name.
- Names in the code, file names, the folder `[businessId]` and the test folders stay.

## Results

- ESLint and TypeScript found nothing. 1072 unit tests passed. The production build works.
- Browser tests without Django: 45 passed, 16 skipped.
- New tests: capitals inside sentences, old search types, the town link and its field, and the words in `SHARE_PAGES`.
