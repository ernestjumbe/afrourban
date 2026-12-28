# Task 3.0: Use the images app everywhere

**Completed**: 2026-12-28 · **Design**: [design.md](../features/image-uploads/design.md) sections 4 and 7.4 to 7.6

## What changed

| App | Change |
| --- | --- |
| `profiles`, `organizations`, `events` | Avatar, logo and covers take `{"upload_id"}`. The checks, file names and direct deletes are gone. |
| `quizzes` | Choices take `image_upload_id`. Staff can add a choice with only a picture in Django admin. |
| `members` | `avatar_small` beside every `avatar`. The report page shows the reported picture. |
| `users` | An account purge makes the images of the account due at once. |
| Settings | CMS images: 10 MB, 25 million pixels, JPEG, PNG and WebP. |
| `images` | The command `images_resize_existing` for older images. |

Every answer with an image has the small address too. It is null for older images. `profiles` has a migration that
only removes a help text; it does not change the database.

This is a breaking change to `/api/v1/`: backend and frontend must be released together (design 7.4).

## Checks

- The backend suite, Ruff, mypy and the migration check pass.
- On PostgreSQL 17, all tests of eight apps and `backend/tests/` pass, with those for row locks.
- [test_image_attachment.py](../../backend/tests/test_image_attachment.py) runs the same cases for all five fields, and
  [test_image_admin.py](../../backend/tests/test_image_admin.py) for every admin form.

## Found, not changed

- **Adding or editing an image in the CMS fails** with "The modelsearch app was not found in INSTALLED_APPS". This was
  so before this work. The rules for CMS images are tested on Wagtail's form and model instead.
  Fixed since in [#36](https://github.com/ernestjumbe/afrourban/pull/36).
- `openapi-public.yaml` had not been regenerated for the address search. This update includes that too.
