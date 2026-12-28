# Task 6.0: Checking image uploads together

**Completed**: 2026-12-28 · **Design**: [design.md](../features/image-uploads/design.md) · **Next**: [launch.md](../features/image-uploads/launch.md)

Checked on a separate copy of the local stack with its own database, a real worker, Valkey and PostgreSQL.

## By hand

- All four member images, every image field in Django admin, and a question with four new pictures (0.7 s).
- A photo with a location, a phone name and a rotation: the public files are upright and hold no metadata. No originals were left.
- Replacing and removing images and deleting a business: nothing was deleted early, and both sizes went when due. The picture
  of an open report stayed, and went after the report was handled.
- Worker memory at its limit of 1 GB: at most 697 MB with twelve large images at once (design 7.5).
- The image field in both themes. Quiz pictures at desktop and phone width, in the night theme.

The photo was made by a script, with the details a phone adds.

## Found and fixed

- **A staff picture replaced on the same day was deleted in the next cleanup instead of after 7 days.** The upload row of a
  staff form stays "ready", so the cleanup took it for unused. Fixed in [signals.py](../../backend/apps/images/signals.py),
  with a test that failed before.
- The hosting browser test read a width of 0. The page was right: a one-pixel test image is scaled down when a page offers
  two sizes. The test now uses a larger picture.

## Checks

| Gate | Result |
| --- | --- |
| `task test:backend`, `lint:backend`, `typecheck:backend` | pass (2,304 tests; 90 skipped, many because they need PostgreSQL) |
| PostgreSQL 17: `images`, `profiles`, `backend/tests` | pass, run after the fix (353 tests, 1 skipped) |
| Frontend ESLint, `tsc`, Vitest, `next build` | pass (1,068 tests) |
| Playwright with Django | all 61 passed: 58 in the full run, and 3 that need a quiz after `seed_dev` |
| `task infra:validate` | pass |

New browser tests: a picture over 5 MB, one that is too large, a text file named `.png`, replacing, the keyboard only in both
themes, and a business cover that is added and removed.

## Not checked

- **The CMS by hand.** Adding or editing an image there fails with "The modelsearch app was not found in INSTALLED_APPS", also
  before this work. Its rules are tested on Wagtail's form and model. Fixed since in
  [#36](https://github.com/ernestjumbe/afrourban/pull/36), with tests through the CMS pages.
- **The whole app against Spaces.** Signing, limits and deleting were tried there in Phase 1, and the app itself locally.
  Step 4 of the launch notes covers it.
- Whether Spaces really removes old versions by the expiry rules. They were only read back.
- A real phone, and a screen reader.
