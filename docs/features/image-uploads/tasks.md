# Direct image uploads: tasks

**Design document**: [design.md](design.md)
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF
(`.github/copilot/project-config.md`, `task-workflow.md` and `documentation-organization.md` do not exist in this repository.)

## Context

Images pass through Next.js and Django, are limited to 5 MB, are stored at full size, and are often left in storage when nobody uses them. This list builds the approved design: uploads straight to DigitalOcean Spaces with a visible 10 MB limit, two resized files per image, and a list of images waiting to be deleted. Phase 1 tests whether Spaces can do what the design needs. Phases 2 to 5 build it, Phase 6 checks everything together, and Phase 7 releases it.

## How to use this list

- Status markers: `[ ]` not started, `[>]` in progress, `[x]` completed.
- Timestamp format: `YYYY-MM-DD HH:MM:SS UTC+-X`.
- Backend commands run from `backend/` with `poetry run`, frontend commands from `frontend/`.
- `FR-n` means requirement n in design.md section 4. "Design 7.4" means section 7.4 there.
- Every task includes its own tests. A task is done when its tests pass.
- Sub-tasks under a `**Parallel Group**` marker can run at the same time. Everything else runs in the order listed.
- **Before starting:** merge `feat/address-search` into `main`. This work changes the same event, organization and account files.
- **Branch:** `feat/image-uploads` from the updated `main`, with design.md and this file as the first commit. Commit and push only when the maintainer asks.
- **Needs the maintainer:** creating the scratch bucket (1.2), applying Terraform and everything else in Phase 7.

### Phase order

| Phase | Needs | Can run at the same time as |
| --- | --- | --- |
| 1 Spaces test | Maintainer's OK for a scratch bucket | none: it can change the design |
| 2 Images app | 1 | 4, 5 |
| 3 Connect the apps | 2 | 4, 5 |
| 4 Frontend | 1, and the contracts below (mocked answers) | 2, 3, 5 |
| 5 Infrastructure | 1 | 2, 3, 4 |
| 6 Check together and documentation | 2 to 5 | none |
| 7 Release | 6, and the maintainer | none |

### Rules for parallel work

1. Each sub-task owns the files it names. Do not edit a file that another sub-task in the same group owns.
2. If a test finds a defect in someone else's file, record it and fix it in the check sub-task after the group.
3. When phases run together, 2 and 3 own `backend/`, 4 owns `frontend/`, and 5 owns `infra/`.
4. Shared docs (root `AGENTS.md`, `docs/`, `guide/`) are edited only in Phase 6.

## Found while planning

Checked against the code on 2026-12-28. Points 1 to 3 correct the design; design.md is updated together with this file.

1. **Staff forms cannot use an `ImageUpload` row made by the form.** Django admin runs a whole save in one database transaction, so the worker would not see that row until the wait is over. The form instead stores the original, starts a task with only the file name and kind, and reads the answer from Celery's result backend. The worker creates the row itself, so an abandoned form is still cleaned up.
2. **The signed address must use the bucket's own hostname.** With our endpoint, boto3 makes a path-style address unless `addressing_style` is `virtual`. Checked by signing a form without contacting Spaces.
3. **Wagtail connects its delete signal when it starts.** `apps.images` must come after `wagtail.images` in `INSTALLED_APPS`, or replacing the signal has no effect.
4. **Originals need their own folder locally.** Django serves `backend/media/` publicly, so use `backend/incoming/` and add it to `.gitignore` and `backend/.dockerignore`.
5. **Tests do not commit.** Queueing a task happens after commit, so tests need the `django_capture_on_commit_callbacks` fixture, as in `apps/events/tests/test_removal.py`.
6. **Local uploads need the Celery worker.** `task up` starts it. Without it, an upload stays "being prepared".

## Shared contracts (fixed; parallel work relies on them)

**API:** as in design 7.4. Kinds are `avatar`, `organization_logo`, `organization_cover`, `event_cover` and `quiz_choice`.

- Start answers 201: `{"id": "<uuid>", "url": "…", "fields": {"key": "…"}, "expires_at": "…", "max_bytes": 10485760}`. Locally `url` is `/api/uploads/images/<id>` and `fields` is `{}`.
- Finish and status answer `{"id", "status", "failure_code"}`. `status` is `pending`, `processing`, `ready`, `failed` or `used`. `failure_code` is `""`, `too_large`, `wrong_type`, `too_many_pixels` or `unreadable`.
- Errors use the existing problem format, with the codes `upload_missing` (409), `upload_not_ready` (409) and `upload_not_usable` (400).
- Small images: `avatar_small`, `logo_small_url`, `cover_image_small_url`, `image_small_url`. Each is a string or `null`.

**Backend**, keyword arguments only:

- `images/kinds.py`: `MAX_IMAGE_BYTES`, `ALLOWED_CONTENT_TYPES`, `IMAGE_HINT`, `ImageKind`, `KINDS` (sizes per kind), `IMAGE_FIELDS` (`"app.Model.field"` labels), `HOLDS`
- `images/processing.py`: `image_process(*, data: bytes, kind: str) -> ProcessedImage` (`large`, `small`: WebP bytes), `ImageRejected(code)`
- `images/storage.py`: `original_sign`, `original_save`, `original_size`, `original_read`, `original_delete`, `image_save(*, kind, image) -> str`, `image_delete(*, name)`, `small_image_name(name) -> str | None`
- `images/services.py`: `image_upload_start(*, user, kind, content_type, size)`, `image_upload_finish(*, upload)`, `image_upload_use(*, user, upload_id, kind) -> str` (the file name; call it inside a transaction), `image_deletion_list(*, name, reason, source, due_now=False)`, `image_deletions_expedite(*, names)`, `images_cleanup(*, now)`
- `images/selectors.py`: `image_is_used(*, name)`, `image_is_held(*, name)`, `small_image_url(*, file) -> str | None`
- `images/forms.py`: `ProcessedImageField(kind=…)`
- Tasks: `images.process_upload(upload_id)`, `images.process_original(upload_id, kind)` (staff), `images.cleanup`

**Frontend:**

- `lib/forms/image-file.ts`: `MAX_IMAGE_BYTES`, `IMAGE_HINT`, `IMAGE_ACCEPT`, `validateImageFile`
- `lib/images/actions.ts`: `startImageUpload(kind, contentType, size)`
- `lib/images/send.ts` (browser): `sendImage(file, target, onProgress): Promise<void>`
- `lib/images/ready.ts` (server): `waitForImage(uploadId): Promise<{ ok: true } | { ok: false; pending: boolean; message: string }>`
- `ImageUploadField`: new prop `kind`; `uploadAction: (uploadId: string) => Promise<ImageUploadResult>`; `ImageUploadResult` gets `pending?: boolean`; `maxBytes`, `accept` and `validate` go away.

## Tasks

### Phase 1: Test Spaces

**Status**: Completed
**Progress**: 5/5 tasks complete (100%)
**Phase Started**: 2026-12-28 17:49:01 UTC+1
**Phase Completed**: 2026-12-28 17:52:26 UTC+1

No parallel groups: each step needs the one before it.

- [x] 1.0 Find out whether Spaces does what the design needs (design 7.9)
  - **Relevant Documentation:**
    - `infra/docs/AGENTS.MD`, `infra/docs/architecture.md`, `infra/docs/digitalocean.md` - the media bucket and its key
    - `docs/features/image-uploads/design.md` - sections 7.5, 7.8 and 7.9
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
    - **Skipped (budget):** `infra/docs/deployment.md`, `infra/docs/rebuild-production.md`
  - [x] 1.1 Write a throwaway test, outside the repository.
    - A Python script that signs forms with boto3: `addressing_style: virtual`, `acl: private`, one content type, `content-length-range` 1 to 10,485,760, 10 minutes.
    - A small web page on `http://localhost` that sends a chosen file with a signed form and shows the answer.
    - It reads the bucket and key from environment variables. Never write a key into a file.
    - **Notes**: Signing was checked offline with dummy values. Nothing has contacted Spaces yet.
    - **Started**: 2026-12-28 17:49:01 UTC+1 · **Completed**: 2026-12-28 17:49:45 UTC+1 · **Duration**: 1 min
  - [x] 1.2 Ask the maintainer, then create the scratch bucket.
    - Name it `afrourban-scratch-uploads`, in `ams3`, private, with versioning on. Give it a key that has `readwrite` on this bucket only, like the app's key.
    - Add a CORS rule for `POST` from `http://localhost:<port>`, and rules that remove old versions under `tmp/` and `media/`.
    - Never use the production bucket.
    - **Notes**: Approved by the maintainer on 2026-12-28. The setup key was deleted after the bucket was configured. The test key was kept in the macOS keychain until it was deleted.
    - **Started**: 2026-12-28 17:52:26 UTC+1 · **Completed**: 2026-12-28 17:52:26 UTC+1 · **Duration**: 1 min
  - [x] 1.3 Run the checks from a real browser and write down each answer.
    - Accepted: 1 byte, and exactly 10,485,760 bytes. The file cannot be opened without signing.
    - Refused: one byte more; an empty file; another content type; another key; a public ACL; a form after it expired.
    - With the app-like key: list and delete all versions of a file, then confirm that none is left.
    - Read the lifecycle rules back and confirm that both prefixes and their old-version rules were kept.
    - **Notes**: Every check passed. Results are in design.md 7.9 and the completion summary.
    - **Started**: 2026-12-28 17:52:26 UTC+1 · **Completed**: 2026-12-28 17:52:26 UTC+1 · **Duration**: 1 min
  - [x] 1.4 Decide.
    - All pass: go on. If the upload or the refusals fail: **stop** and ask the maintainer about the presigned PUT fallback. If only deleting versions fails: set the rule for old versions under `media/` to 1 day in task 5.1.
    - Record the results in design.md 7.9 and close Open Question 1.
    - Ask the maintainer before deleting the scratch bucket and its key.
    - **Notes**: All pass, so the presigned POST design stands and old versions under `media/` keep 30 days. The scratch bucket and its key were deleted on 2026-12-28, after the maintainer approved it.
    - **Started**: 2026-12-28 17:52:26 UTC+1 · **Completed**: 2026-12-28 17:52:26 UTC+1 · **Duration**: 1 min
  - [x] 1.5 Create `docs/tasks/TASK-1.0-IMAGE-UPLOADS-SPACES-TEST-COMPLETION-SUMMARY.md` with the results table. No code was added, so no component docs change.
    - **Started**: 2026-12-28 17:52:26 UTC+1 · **Completed**: 2026-12-28 17:52:26 UTC+1 · **Duration**: 1 min

### Phase 2: The images app

**Status**: Completed
**Progress**: 12/12 tasks complete (100%)
**Phase Started**: 2026-12-28 17:52:26 UTC+1
**Phase Completed**: 2026-12-28 18:12:49 UTC+1

- [x] 2.0 Build `backend/apps/images/` without connecting it to other apps
  - **Relevant Documentation:**
    - `backend/config/docs/AGENTS.MD` - settings and storage
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md` - layout, errors and test runners
    - `backend/docs/api/README.md` - schema files
    - `backend/apps/places/docs/architecture.md` - an app that hides an outside service in one file
    - `backend/apps/notifications/docs/architecture.md` - a daily cleanup task
    - `docs/features/image-uploads/design.md` - sections 4 and 7.1 to 7.6
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
    - **Skipped (budget):** `backend/docs/setup.md`, `backend/docs/api/endpoints.md`
  - [x] 2.1 Create the app: `apps.py`, `kinds.py`, `models.py`, the first migration, and settings.
    - Models as in design 7.3. Index `ImageDeletion.delete_after` and `ImageUpload.created_at`.
    - Put `apps.images` after `wagtail.images` in `INSTALLED_APPS`.
    - `HOLDS` names `members.ProfileReport.reported_avatar` with the condition that `handled_at` is empty. Use labels only: never import another domain app.
    - Add a `STORAGES` entry `incoming_images`. Production: `S3Storage`, location `tmp/uploads`, private, signed, virtual addressing. Elsewhere: a folder `backend/incoming/`, also in `.gitignore` and `.dockerignore`. Keep the `default` and `staticfiles` entries as they are.
    - Add `IMAGE_UPLOAD_DIRECT` (true only in production) and the throttle rate `"image_upload": "30/hour"`.
    - Test: the production settings test covers the new storage; the kinds match the table in design section 4.
    - **Started**: 2026-12-28 17:52:26 UTC+1 · **Completed**: 2026-12-28 17:54:58 UTC+1 · **Duration**: 3 min
  - **Parallel Group A** (after 2.1 completes):
    - [x] 2.2 Write `processing.py` and its tests (FR-14 to FR-17). Pillow only: no database, no storage.
      - Open with the three formats only. Read the size and refuse too many pixels **before** decoding. Catch Pillow's own decompression bomb error too.
      - Use `draft` for JPEG, turn upright, convert the colour profile to sRGB, keep transparency, take the first frame. Save without EXIF, XMP or profile.
      - Centred square crop for `avatar`. Never enlarge: a small original gives two files of its own size.
      - Test each case in the "Backend unit" row of design 7.11. Make test images in memory.
      - **Notes**: Phone photos of the MPO kind (a JPEG with more pictures behind it) count as JPEG.
      - **Started**: 2026-12-28 17:54:59 UTC+1 · **Completed**: 2026-12-28 17:58:55 UTC+1 · **Duration**: 4 min
    - [x] 2.3 Write `storage.py` and its tests. The only file that knows S3.
      - Sign as confirmed in Phase 1. Locally return `/api/uploads/images/<id>` and no fields.
      - `original_read` stops after 10 MB + 1 byte. `image_save` writes small first, then large, and returns the large name.
      - `image_delete` removes both files. On S3 list the versions, keep only exact key matches, and delete every version and delete marker. A missing file is success. For older names without a small file, delete that one file.
      - Turn boto3's `ClientError` and connection errors, and `OSError`, into one `ImageStorageError`.
      - Test with botocore's `Stubber` and a temporary folder. No test contacts Spaces.
      - **Notes**: Tested with `Stubber`. `image_save` takes a name from `image_name_new`, stored before the files are written, so that a crash leaves nothing untracked.
      - **Started**: 2026-12-28 17:54:59 UTC+1 · **Completed**: 2026-12-28 17:58:55 UTC+1 · **Duration**: 4 min
    - [x] 2.4 Write `selectors.py` and its tests (FR-23, FR-28).
      - `image_is_used` checks every field in `IMAGE_FIELDS`. `image_is_held` checks `HOLDS`.
      - Test each field once, a handled and an open report, and an unknown name.
      - **Started**: 2026-12-28 17:54:59 UTC+1 · **Completed**: 2026-12-28 17:58:55 UTC+1 · **Duration**: 4 min
  - **Parallel Group B** (after Parallel Group A completes):
    - [x] 2.5 Uploads: `upload_services.py`, `tasks.py` and their tests (FR-1 to FR-6, FR-9, FR-18).
      - Start checks type, size and, for `quiz_choice`, staff with `quizzes.change_question`. Finish checks the file, sets `processing`, and queues after commit. Repeating finish does nothing, except when processing began over 2 minutes ago.
      - `process_upload`: take the Valkey lock with `cache.add` (90 seconds) and release it only if it is still ours. When it is taken, retry after one second. Time limit 60 seconds.
      - Save the result with a condition on the status, so a task that ran twice cannot replace a finished one; list its files as unused instead.
      - `process_original` does the same for staff files, creates the `ImageUpload` row itself with no owner, and returns `{file_name, failure_code}`.
      - Always delete the original at the end. Log the outcome and duration, never a file name.
      - `image_upload_use`: lock the row, check owner, kind and status, set `used`, return the name.
      - Test: every rule, two people, a taken lock, a crash halfway, a task that runs twice.
      - **Started**: 2026-12-28 17:58:55 UTC+1 · **Completed**: 2026-12-28 18:03:36 UTC+1 · **Duration**: 5 min
    - [x] 2.6 Deletions: `deletion_services.py`, `signals.py` and their tests (FR-20 to FR-28).
      - `pre_save`: when the stored name differs from the new one, list the old one. Skip fixtures (`raw`) and saves whose `update_fields` leave the image out. `post_delete`: list the name. Also list the files of a deleted `ImageUpload` that was never used.
      - Connect the signals for `IMAGE_FIELDS` in `ready()`. Replace Wagtail's `post_delete_file_cleanup` for its `Image` model only.
      - Listing a name twice keeps one row and the earlier date.
      - `images_cleanup`: first uploads older than 24 hours, then due rows. Lock each row in its own transaction. In use: drop the row. Held: leave it. Failed: raise `attempts`, store the error type, go on. Log an error from the fifth attempt.
      - Until Phase 3, the old code also deletes files at once. That is harmless: a missing file counts as deleted.
      - Test: the "Deletion" row of design 7.11 except the parts that need Phase 3.
      - **Started**: 2026-12-28 17:58:55 UTC+1 · **Completed**: 2026-12-28 18:03:37 UTC+1 · **Duration**: 5 min
  - [x] 2.7 Join both service files in `services.py` as the contract names them, and add `images.cleanup` to `CELERY_BEAT_SCHEDULE` at 04:00 UTC (after Parallel Group B completes).
    - **Started**: 2026-12-28 18:01:34 UTC+1 · **Completed**: 2026-12-28 18:03:37 UTC+1 · **Duration**: 2 min
  - **Parallel Group C** (after 2.7 completes):
    - [x] 2.8 API: `serializers.py`, `apis.py`, `urls.py`, the route in `config/urls.py`, and tests (design 7.4).
      - Another person's upload answers 404. The `file/` endpoint answers 404 when `IMAGE_UPLOAD_DIRECT` is true, and otherwise checks owner, status and size.
      - Update `backend/docs/api/` with the four endpoints and regenerate the schema.
      - **Started**: 2026-12-28 18:01:34 UTC+1 · **Completed**: 2026-12-28 18:12:49 UTC+1 · **Duration**: 11 min
    - [x] 2.9 Django admin for the deletion list: `admin.py` and tests (FR-27, FR-28).
      - Read-only rows: picture, reason, source, both dates, attempts, last error, and "Kept by an open report".
      - One action, "Delete at the next cleanup". No adding, and no deleting of rows, which would lose track of the file. Do not register `ImageUpload`: it names people.
      - **Started**: 2026-12-28 18:01:34 UTC+1 · **Completed**: 2026-12-28 18:03:37 UTC+1 · **Duration**: 2 min
    - [x] 2.10 Staff form field: `forms.py` and tests (design 7.5, and point 1 above).
      - Check size and type, store the original, start `process_original`, wait. All fields of one form page share 20 seconds. Return the finished name, so the model does not save the file again.
      - Keep the "Clear" box and an unchanged image working. Show `IMAGE_HINT` as help text. Use the messages of design section 6.
      - Test: new, replaced, cleared, unchanged, refused and timed out.
      - **Started**: 2026-12-28 18:01:35 UTC+1 · **Completed**: 2026-12-28 18:03:37 UTC+1 · **Duration**: 2 min
  - [x] 2.11 Write `backend/apps/images/docs/AGENTS.MD`, `architecture.md` and `testing.md`, and update `backend/config/docs/AGENTS.MD` (after Parallel Group C completes). Run `task test:backend`, `task lint:backend` and `task typecheck:backend`.
    - **Started**: 2026-12-28 18:12:49 UTC+1 · **Completed**: 2026-12-28 18:12:49 UTC+1 · **Duration**: 1 min
  - [x] 2.12 Create `docs/tasks/TASK-2.0-IMAGE-UPLOADS-IMAGES-APP-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 18:12:49 UTC+1 · **Completed**: 2026-12-28 18:12:49 UTC+1 · **Duration**: 1 min

### Phase 3: Connect the apps

**Status**: Completed
**Progress**: 10/10 tasks complete (100%)
**Phase Started**: 2026-12-28 18:10:50 UTC+1
**Phase Completed**: 2026-12-28 18:12:49 UTC+1

- [x] 3.0 Use the images app everywhere an image is stored or shown
  - **Relevant Documentation:**
    - `backend/apps/images/docs/AGENTS.MD`, `backend/apps/images/docs/architecture.md` - written in 2.11
    - `backend/apps/profiles/docs/AGENTS.MD`, `backend/apps/profiles/docs/architecture.md` - avatars
    - `backend/apps/organizations/docs/AGENTS.MD`, `backend/apps/organizations/docs/architecture.md` - branding
    - `backend/apps/events/docs/AGENTS.MD`, `backend/apps/events/docs/architecture.md` - covers and event news
    - `backend/apps/quizzes/docs/AGENTS.MD`, `backend/apps/quizzes/docs/architecture.md` - choices are text or image
    - `backend/apps/members/docs/AGENTS.MD`, `backend/apps/members/docs/architecture.md` - reports and small avatars
    - `backend/apps/users/docs/AGENTS.MD`, `backend/apps/users/docs/architecture.md` - account purge
    - `backend/apps/legal/docs/AGENTS.MD` - the CMS
    - `backend/docs/AGENTS.MD`, `backend/docs/architecture.md`, `backend/docs/testing.md`, `backend/docs/api/README.md`
    - `docs/features/image-uploads/design.md` - sections 4 and 7.4 to 7.6
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
    - **Note:** each sub-task needs only its own app's docs, plus those of `images`.
    - **Skipped (budget):** `backend/apps/users/docs/testing.md`, `backend/docs/api/endpoints.md`
  - **For 3.1 to 3.4:** the endpoint takes JSON with an upload ID. The service checks access first, then in one transaction calls `image_upload_use` and saves the field. Remove the `validate_*_image` functions, file name generators and direct deletes. Add the small address to every answer that has the large one. Use `ProcessedImageField` in the admin form. Keep the existing log outcomes. No service lists a file itself: the signals do. Test: attach, replace (the old one is listed), remove, wrong kind, used twice, someone else's upload, no access, and an admin replacement.
  - **Parallel Group A** (can start at once):
    - [x] 3.1 Profile pictures. Owns `apps/profiles/`.
      - **Started**: 2026-12-28 18:10:50 UTC+1 · **Completed**: 2026-12-28 18:10:51 UTC+1 · **Duration**: 1 min
    - [x] 3.2 Business logos and covers. Owns `apps/organizations/`.
      - Remove `_delete_files_after_commit`. Deleting a business must list its images and those of its events.
      - **Started**: 2026-12-28 18:10:51 UTC+1 · **Completed**: 2026-12-28 18:10:51 UTC+1 · **Duration**: 1 min
    - [x] 3.3 Event covers. Owns `apps/events/`.
      - Changing a cover must still send no event news.
      - **Started**: 2026-12-28 18:10:51 UTC+1 · **Completed**: 2026-12-28 18:10:51 UTC+1 · **Duration**: 1 min
    - [x] 3.4 Quiz pictures. Owns `apps/quizzes/`.
      - Create and update take `image_upload_id`. A choice still has exactly one of text and image. When saving fails, the upload must stay usable: the transaction takes care of it.
      - Add `image_small_url` to questions, reviews and games, and `avatar_small` to game invites.
      - The inline admin form must save a new choice that has only a picture.
      - **Started**: 2026-12-28 18:10:51 UTC+1 · **Completed**: 2026-12-28 18:10:51 UTC+1 · **Duration**: 1 min
    - [x] 3.5 Members and reports. Owns `apps/members/` (FR-19, FR-29).
      - Add `avatar_small` wherever `avatar` is returned.
      - The report page shows the reported picture, or "The picture is no longer stored." Check storage only on the page of one report, not in the list.
      - **Started**: 2026-12-28 18:10:51 UTC+1 · **Completed**: 2026-12-28 18:10:51 UTC+1 · **Duration**: 1 min
    - [x] 3.6 Account purge and user answers. Owns `apps/users/` (FR-25).
      - Collect the names of the avatar, personal event covers and unused uploads. After `user.delete()` call `image_deletions_expedite`. Remove `_delete_files_after_commit`. Add `avatar_small` where users are returned.
      - Test: rows are due at once; a rolled-back purge lists nothing; a reported account.
      - **Started**: 2026-12-28 18:10:51 UTC+1 · **Completed**: 2026-12-28 18:10:51 UTC+1 · **Duration**: 1 min
    - [x] 3.7 CMS settings. Owns the Wagtail part of `config/settings/base.py` and a test in `apps/legal/tests/` (design 7.5).
      - Set the three `WAGTAILIMAGES_*` settings. Extensions: `jpg`, `jpeg`, `png`, `webp`.
      - Test: the field text names 10 MB; a GIF and a file that is too large are refused; replacing and deleting an image lists the old file.
      - **Started**: 2026-12-28 18:10:51 UTC+1 · **Completed**: 2026-12-28 18:10:52 UTC+1 · **Duration**: 1 min
  - [x] 3.8 Write `images_resize_existing` in `apps/images/management/commands/` (FR-30; after Parallel Group A completes).
    - Go through the five fields in `IMAGE_FIELDS`, not the CMS. Skip names that already have a small file. Take the same lock as the worker for each image.
    - Save with `filter(pk=…, <field>=<old name>).update(…)`. When nothing was updated, list the **new** files as unused; otherwise list the old one as `resized`.
    - `--dry-run` writes nothing. At the end, print how many were resized, skipped, missing and unreadable.
    - Test: the "Command" row of design 7.11, and that no event news is sent and `updated_at` stays the same.
    - **Started**: 2026-12-28 18:10:52 UTC+1 · **Completed**: 2026-12-28 18:10:52 UTC+1 · **Duration**: 1 min
  - [x] 3.9 Check the backend as a whole, and update its documentation.
    - Search for direct deletes, `MAX_IMAGE_FILE_SIZE`, "5MB" and `MultiPartParser`. Only `images` may delete image files or take them in.
    - Regenerate the API schema. Update `backend/docs/api/`, `backend/docs/architecture.md` and the `docs/architecture.md` of the seven apps above.
    - Run the three backend `task` commands, and the PostgreSQL tests for row locks (`backend/docs/testing.md`).
    - **Started**: 2026-12-28 18:10:52 UTC+1 · **Completed**: 2026-12-28 18:12:49 UTC+1 · **Duration**: 2 min
  - [x] 3.10 Create `docs/tasks/TASK-3.0-IMAGE-UPLOADS-CONNECT-APPS-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 18:12:49 UTC+1 · **Completed**: 2026-12-28 18:12:49 UTC+1 · **Duration**: 1 min

### Phase 4: Frontend

**Status**: Completed
**Progress**: 10/10 tasks complete (100%)
**Phase Started**: 2026-12-28 17:52:27 UTC+1
**Phase Completed**: 2026-12-28 17:58:58 UTC+1

- [x] 4.0 Upload from the browser and show the right size
  - **Relevant Documentation:**
    - `frontend/src/app/account/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md` - account pages and image actions
    - `frontend/src/components/docs/AGENTS.MD` - shared components
    - `frontend/src/lib/docs/AGENTS.MD`, `frontend/src/lib/docs/architecture.md` - API client, media and forms
    - `frontend/src/app/docs/AGENTS.MD`, `frontend/src/app/docs/architecture.md` - routes and the proxy
    - `frontend/src/app/members/docs/implementation.md`, `frontend/src/app/quizzes/games/docs/implementation.md` - avatars and quiz pictures
    - `frontend/docs/AGENTS.MD`, `frontend/docs/architecture.md`, `frontend/docs/testing.md`, `frontend/tests/docs/AGENTS.MD`
    - `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md` - look, tokens and forms
    - `docs/features/image-uploads/design.md` - sections 4, 6, 7.1, 7.4 and 7.7
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
    - **Skipped (budget):** `guide/RECIPES.md`, `frontend/docs/setup.md`
  - [x] 4.1 Set the limit and hint in `lib/forms/image-file.ts`, and write the Zod schemas in `lib/images/schemas.ts`.
    - Test exactly 10,485,760 bytes and one byte more.
    - **Notes**: The limit check is a plain function; `ImageFileSchema` is gone because no server action takes a file any more.
    - **Started**: 2026-12-28 17:52:27 UTC+1 · **Completed**: 2026-12-28 17:54:47 UTC+1 · **Duration**: 2 min
  - **Parallel Group A** (after 4.1 completes):
    - [x] 4.2 Write `startImageUpload` and `waitForImage` in `lib/images/`, with tests.
      - `waitForImage` calls finish, then asks for the status every 500 ms for up to 20 seconds. Give each `failure_code` its message from design section 6. After a timeout return `pending: true`.
      - Accept only an `https` address or our own `/api/uploads/images/` path from start.
      - **Notes**: Django being away for a moment counts as still preparing, so the upload is kept.
      - **Started**: 2026-12-28 17:54:48 UTC+1 · **Completed**: 2026-12-28 17:58:57 UTC+1 · **Duration**: 4 min
    - [x] 4.3 Write `sendImage` in `lib/images/send.ts`, with tests.
      - Use `XMLHttpRequest`. Add the signed fields first and the file last. Send no cookies to another site and no extra headers, or the browser's CORS check fails.
      - Any refusal, network error or 2 minutes without progress gives "The upload did not finish. Try again."
      - **Started**: 2026-12-28 17:54:48 UTC+1 · **Completed**: 2026-12-28 17:58:57 UTC+1 · **Duration**: 4 min
    - [x] 4.4 Local upload route `app/api/uploads/images/[id]/route.ts`, the matcher in `proxy.ts`, and tests.
      - 404 in production. Otherwise require a session, check that the ID is a UUID, and pass the file to Django's `file/` endpoint.
      - Leave `api/uploads/` out of the proxy matcher and explain why in the comment there. Test that a 10 MB file arrives whole.
      - **Notes**: Also checked with a real `next dev`: 10 MB arrived whole at a stand-in for Django.
      - **Started**: 2026-12-28 17:54:48 UTC+1 · **Completed**: 2026-12-28 17:58:57 UTC+1 · **Duration**: 4 min
  - [x] 4.5 Change `ImageUploadField` (FR-10 to FR-13; after Parallel Group A completes).
    - Start, send, then `uploadAction(uploadId)`. Show the steps in one `role="status"` line, and a progress bar with existing tokens. Do not announce every percent.
    - Keep the upload ID when the result is `pending`, so Upload checks again without sending. Forget it when another file is chosen or the upload fails. Keep the file after a failure.
    - Test every message, the second press, a file that is refused at once, and the hint's `aria-describedby`.
    - **Notes**: The `name` prop is gone too: nothing is sent under a field name any more.
    - **Started**: 2026-12-28 17:54:48 UTC+1 · **Completed**: 2026-12-28 17:58:57 UTC+1 · **Duration**: 4 min
  - **Parallel Group B** (after 4.5 completes):
    - [x] 4.6 Account pages and actions. Owns `app/account/` and `components/account/identity-header.tsx`.
      - The four upload actions take an upload ID, check that it is a UUID, call `waitForImage`, then attach. Pass `kind` on the profile, business and event pages.
      - Add the small fields to the schemas. Use the small logo in the list of businesses, and `srcSet` for the cover in the header.
      - **Started**: 2026-12-28 17:58:57 UTC+1 · **Completed**: 2026-12-28 17:58:57 UTC+1 · **Duration**: 1 min
    - [x] 4.7 Public pages. Owns `app/events/`, `app/businesses/`, `app/quizzes/`, `app/members/`, `app/registration/`, `components/members/` and `lib/members/`.
      - `srcSet` and `sizes` for event and business covers and quiz pictures. Small avatar in `MemberRow` and quiz invites. Use the large image when the small one is `null`.
      - Pass every small address through `publicMediaUrl`, also in the game's public state.
      - **Notes**: Quiz pictures now have a fixed height of 220 px, so their size does not depend on which file the browser picks.
      - **Started**: 2026-12-28 17:58:57 UTC+1 · **Completed**: 2026-12-28 17:58:57 UTC+1 · **Duration**: 1 min
  - [x] 4.8 Run lint, type check, Vitest and `next build` (after Parallel Group B completes). Search for "5 MB", `maxBytes` and `ImageFileSchema`.
    - **Notes**: Lint, type check and build pass; 1068 unit tests pass.
    - **Started**: 2026-12-28 17:58:58 UTC+1 · **Completed**: 2026-12-28 17:58:58 UTC+1 · **Duration**: 1 min
  - [x] 4.9 Update `account/docs/implementation.md`, `components/docs/AGENTS.MD`, `lib/docs/architecture.md` and `app/docs/architecture.md` under `frontend/src/`.
    - **Started**: 2026-12-28 17:58:58 UTC+1 · **Completed**: 2026-12-28 17:58:58 UTC+1 · **Duration**: 1 min
  - [x] 4.10 Create `docs/tasks/TASK-4.0-IMAGE-UPLOADS-FRONTEND-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 17:58:58 UTC+1 · **Completed**: 2026-12-28 17:58:58 UTC+1 · **Duration**: 1 min

### Phase 5: Infrastructure

**Status**: Completed
**Progress**: 5/5 tasks complete (100%)
**Phase Started**: 2026-12-28 17:52:27 UTC+1
**Phase Completed**: 2026-12-28 17:53:50 UTC+1

- [x] 5.0 Prepare the bucket, worker and gateway. Change files only: nothing is applied here.
  - **Relevant Documentation:**
    - `infra/docs/AGENTS.MD`, `infra/docs/architecture.md`, `infra/docs/digitalocean.md` - bucket, containers and Terraform
    - `infra/docs/deployment.md` - the parts on the stacks and the gateway
    - `docs/features/image-uploads/design.md` - sections 7.5, 7.8 and 7.10
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
    - **Skipped (budget):** `infra/docs/rebuild-production.md`, `infra/docs/setup.md`
  - **Parallel Group A** (can start at once):
    - [x] 5.1 Bucket rules in `infra/terraform/spaces.tf` and `tests/plan.tftest.hcl`.
      - Allow `POST` for the site's own addresses. Remove old versions after 1 day under `tmp/`, and after 30 days under `media/` (or as decided in 1.4). Current files under `media/` must never expire.
      - Rewrite the comments there that say `media/` is never touched.
      - **Notes**: Checked with mocked providers only; nothing was planned or applied. A test also proves that current files outside `tmp/` never expire.
      - **Started**: 2026-12-28 17:52:27 UTC+1 · **Completed**: 2026-12-28 17:53:49 UTC+1 · **Duration**: 1 min
    - [x] 5.2 Worker memory 1 GB in `infra/swarm/app.stack.yml`. Check the limits in `infra/tests/test_stacks.py`.
      - **Notes**: Only the worker changed. The real use is measured in 6.3.
      - **Started**: 2026-12-28 17:52:27 UTC+1 · **Completed**: 2026-12-28 17:53:49 UTC+1 · **Duration**: 1 min
    - [x] 5.3 Admin limit 45 MB in `infra/swarm/nginx/gateway.conf.template`, with a new comment on both limits. Leave the public limit. Add a gateway test that admin takes a body over 11 MB.
      - **Notes**: Gateway tests send 12, 44 and 46 MB to admin and 10 and 12 MB to the public site.
      - **Started**: 2026-12-28 17:52:27 UTC+1 · **Completed**: 2026-12-28 17:53:49 UTC+1 · **Duration**: 1 min
  - [x] 5.4 Run `task infra:validate`, and update `infra/docs/digitalocean.md`, `infra/docs/architecture.md` and `infra/docs/deployment.md` (after Parallel Group A completes).
    - **Notes**: Every command of `task infra:validate` passes: Terraform 6 of 6, infra tests 55 of 55, shellcheck. `rebuild-production.md` was updated too.
    - **Started**: 2026-12-28 17:53:49 UTC+1 · **Completed**: 2026-12-28 17:53:50 UTC+1 · **Duration**: 1 min
  - [x] 5.5 Create `docs/tasks/TASK-5.0-IMAGE-UPLOADS-INFRA-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 17:53:50 UTC+1 · **Completed**: 2026-12-28 17:53:50 UTC+1 · **Duration**: 1 min

### Phase 6: Check together and documentation

**Status**: Completed
**Progress**: 7/7 tasks complete (100%)
**Phase Started**: 2026-12-28 18:12:49 UTC+1
**Phase Completed**: 2026-12-28 18:36:25 UTC+1

- [x] 6.0 Prove that the parts work together
  - **Relevant Documentation:**
    - `backend/apps/images/docs/AGENTS.MD`, `backend/apps/images/docs/architecture.md`, `backend/apps/images/docs/testing.md`
    - `frontend/tests/docs/AGENTS.MD`, `frontend/docs/testing.md`, `backend/docs/testing.md` - Django-backed Playwright specs
    - `frontend/src/app/account/docs/implementation.md`
    - `guide/COMPONENT_GUIDE.md` - the image field
    - `docs/features/image-uploads/design.md` - sections 7.10, 7.11 and 8
    - `docs/AGENTS.MD`, `docs/architecture.md`, `docs/features.md`, `AGENTS.md`
  - [x] 6.1 Start the stack with `task up` and try every image by hand.
    - Members: avatar, logo, business cover, event cover. Staff: each field in Django admin, one question with four new pictures, and an image in the CMS.
    - Use a real phone photo with a location. Check that the public files hold no metadata and that `incoming/` is empty afterwards.
    - Then replace and delete images, make the rows due, run the cleanup, and look at the files. Try an open report as well.
    - **Started**: 2026-12-28 18:12:49 UTC+1 · **Completed**: 2026-12-28 18:15:43 UTC+1 · **Duration**: 3 min
  - **Parallel Group A** (after 6.1 completes):
    - [x] 6.2 Playwright. Extend `account-profile`, `account-organizations` and `account-hosting`.
      - A file over 5 MB, one that is too large, a text file named `.png`, replacing, removing, keyboard only, and both themes.
      - **Started**: 2026-12-28 18:15:43 UTC+1 · **Completed**: 2026-12-28 18:17:58 UTC+1 · **Duration**: 2 min
    - [x] 6.3 Measure the worker container's memory with the four images of design 7.5 and several uploads at once. It must stay under 1 GB. Record the numbers in design.md.
      - **Started**: 2026-12-28 18:15:43 UTC+1 · **Completed**: 2026-12-28 18:15:43 UTC+1 · **Duration**: 1 min
  - [x] 6.4 Review the whole change and run every quality gate of design 7.11 (after Parallel Group A completes).
    - Look closely at: who may use an upload, whether anything still in use could be deleted, private originals, and names or people in logs.
    - **Started**: 2026-12-28 18:17:58 UTC+1 · **Completed**: 2026-12-28 18:36:24 UTC+1 · **Duration**: 18 min
  - [x] 6.5 Update the shared documentation: root `AGENTS.md`, `docs/architecture.md`, `docs/features.md` and `guide/COMPONENT_GUIDE.md`. Set the status of design.md and this file.
    - **Started**: 2026-12-28 18:36:24 UTC+1 · **Completed**: 2026-12-28 18:36:24 UTC+1 · **Duration**: 1 min
  - [x] 6.6 Write `docs/features/image-uploads/launch.md`: the steps of Phase 7 with their exact commands, what to expect, and how to go back.
    - Draft the text for the privacy page: stored pictures, 7 days, and pictures kept for an open report. The maintainer publishes it.
    - **Started**: 2026-12-28 18:36:24 UTC+1 · **Completed**: 2026-12-28 18:36:24 UTC+1 · **Duration**: 1 min
  - [x] 6.7 Create `docs/tasks/TASK-6.0-IMAGE-UPLOADS-CLOSEOUT-COMPLETION-SUMMARY.md`.
    - **Started**: 2026-12-28 18:36:25 UTC+1 · **Completed**: 2026-12-28 18:36:25 UTC+1 · **Duration**: 1 min

### Phase 7: Release

**Status**: Not Started
**Progress**: 0/6 tasks complete (0%)
**Phase Started**: TBD
**Phase Completed**: TBD

No parallel groups: each step depends on the result of the one before it. **`/prd implement` must stop before this phase.** The maintainer does each step or approves it separately.

- [ ] 7.0 Release (design 7.10)
  - **Relevant Documentation:**
    - `docs/features/image-uploads/launch.md` - written in 6.6
    - `infra/docs/AGENTS.MD`, `infra/docs/deployment.md`, `infra/docs/digitalocean.md` - Terraform, tags and rollback
    - `docs/features/image-uploads/design.md` - sections 7.8 and 7.10
    - `docs/architecture.md`, `AGENTS.md` - project-wide context
  - [ ] 7.1 Publish the privacy text, then review the Terraform plan and apply it.
    - Confirm first: the 30-day rule permanently removes old versions of deleted files that exist today. The plan must not replace the bucket.
    - **Started**: TBD · **Completed**: TBD · **Duration**: TBD
  - [ ] 7.2 Release with a `v*` tag.
    - **Started**: TBD · **Completed**: TBD · **Duration**: TBD
  - [ ] 7.3 Upload one real image of each member kind, and one in Django admin. In the browser's network tab, confirm that the file goes to Spaces only.
    - **Started**: TBD · **Completed**: TBD · **Duration**: TBD
  - [ ] 7.4 Run `images_resize_existing --dry-run` in the worker container, then with `--limit 10`, look at those images, then run it for all.
    - Do this only when no rollback is expected. The old files stay on the list for 7 days.
    - **Started**: TBD · **Completed**: TBD · **Duration**: TBD
  - [ ] 7.5 Check the deletion list the next day and after 7 days, and look for errors in Sentry. Compare with the success metrics in design section 8.
    - **Started**: TBD · **Completed**: TBD · **Duration**: TBD
  - [ ] 7.6 Record the result in `docs/tasks/TASK-7.0-IMAGE-UPLOADS-RELEASE-COMPLETION-SUMMARY.md` and set design.md to released. No component docs change unless something differed.
    - **Started**: TBD · **Completed**: TBD · **Duration**: TBD

## Where each requirement is built

| Requirements | Tasks |
| --- | --- |
| FR-1 to FR-6, FR-9 | 2.3, 2.5, 2.8, 4.2 to 4.5 |
| FR-7, FR-8 | 2.5, 3.1 to 3.4, 4.6 |
| FR-10 to FR-13 | 2.10, 3.7, 4.1, 4.5 |
| FR-14 to FR-18 | 2.2, 2.5 |
| FR-19 | 3.1 to 3.6, 4.6, 4.7 |
| FR-20 to FR-24, FR-26 | 2.3, 2.4, 2.6, 3.1 to 3.4, 3.7 |
| FR-25 | 3.6 |
| FR-27, FR-28 | 2.4, 2.6, 2.9 |
| FR-29 | 3.5 |
| FR-30 | 3.8, 7.4 |

## Verification

End to end: tasks 6.1 to 6.4 locally, then 7.3 to 7.5 in production. The gates are `task test:backend`, `task lint:backend`, `task typecheck:backend`, `task infra:validate`, and the frontend's lint, type check, Vitest, Playwright and `next build`.
