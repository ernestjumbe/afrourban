# Task 2.0: The images app

**Completed**: 2026-12-28 · **Design**: [design.md](../features/image-uploads/design.md) sections 7.3 to 7.6 · **Docs**: [apps/images](../../backend/apps/images/docs/AGENTS.MD)

## What was built

`backend/apps/images/` takes in, resizes, stores and deletes every image: four endpoints under
`/api/v1/images/uploads/`, three Celery tasks, a deletion list with a daily cleanup at 04:00 UTC, a Django admin page
for that list, and a form field for staff pages. Settings: `STORAGES["incoming_images"]`, `IMAGE_UPLOAD_DIRECT`, the
`image_upload` throttle and the `images-cleanup` schedule.

## Decisions made while building

- `ImageKind`, `FailureCode` and `DeletionReason` are `StrEnum`s with separate labels. mypy runs without a Django
  plugin here and reads the members of `TextChoices` as tuples.
- A phone's MPO file (a JPEG with extra pictures) counts as a JPEG.
- `image_upload_use` answers `400 upload_not_usable` as an error of the whole request, not of one field, because the
  field has a different name on quiz choices.
- The staff form does not limit the length of the uploaded file's name: the stored name is always ours.
- When a CMS editor replaces a file, Wagtail deletes the old one at once. The old version in the bucket goes after 7 days.

## Checks

Unit, API, admin, form, storage (`Stubber`) and deletion tests in `apps/images/tests/`. Ruff and mypy are clean.
On PostgreSQL, 24 rounds of simultaneous changes pass: an upload is used once, every replaced image is listed, and the
cleanup never deletes an image that is just being used.
