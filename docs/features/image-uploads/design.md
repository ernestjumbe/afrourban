# Direct Image Uploads Design

**Feature directory**: `docs/features/image-uploads/`
**Status**: Built on 2026-12-28, not released. See the [task list](tasks.md) and the [launch steps](launch.md).
**Last Updated**: 2026-12-28
**Scope**: a new `backend/apps/images/`; the image code in `profiles`, `organizations`, `events`, `quizzes`, `users`,
`members` and `legal` (CMS settings); the frontend image field and its pages; the media bucket, worker and gateway in `infra/`

## 1. Introduction / Overview

**Context.** A member's image now travels browser → Next.js server action → Django → DigitalOcean Spaces. It is limited
to 5 MB, stored at full size, and often left in storage when nobody uses it any more. We want uploads to go straight to
storage, following [Waracle's article](https://waracle.com/insights/development/direct-to-s3-file-upload-with-django/),
with a 10 MB limit that people can see, smaller images on the pages, and a list of images waiting to be deleted.

Problems found in the current code:

| Problem | Where |
| --- | --- |
| Images over 1 MB should already fail. Next.js refuses server action bodies above 1 MB unless configured, and `frontend/next.config.ts` does not raise it. Found by reading the code, not by trying it. | `ImageUploadField` and its server actions |
| The old file is deleted before the new one is saved. A failed save loses both. | `avatar_upload`, `organization_branding_upload`, `event_cover_upload` |
| Business, event and quiz images are checked only by the type the browser claims. | `validate_*_image` in three `services.py` files |
| Replacing or deleting in Django admin leaves the file in storage. | `admin.py` of four apps |
| Deleted files survive as old versions, because bucket versioning is on and no rule removes them. | `infra/terraform/spaces.tf` |
| The same limit is written in five places. | four backend files, `frontend/src/lib/forms/image-file.ts` |

### Decisions made with the product owner (2026-12-28)

| Question | Decision |
| --- | --- |
| Staff uploads (Django admin, Wagtail CMS) | Still pass through Django, as in the article, with the same limit, hint, resizing and cleanup. |
| Stored sizes | Two WebP files per image, large and small. The original is deleted. |
| Deletion delay | 7 days on the list. Images of deleted accounts go in the next cleanup. |
| Images uploaded earlier | Resized once, by a command run after the release. |
| Reported profile pictures | An open report keeps the picture until staff mark the report as handled. |

### Choices made in this design (say so if you disagree)

| Topic | Choice |
| --- | --- |
| "10 MB" | 10 × 1024 × 1024 bytes, counted the way the 5 MB limit is today. |
| Who calls the start and finish steps | Next.js server actions. The article's browser calls Django itself, which our rules forbid. Only the file goes from browser to storage. |
| Where resizing happens | In the Celery worker, one image at a time. Large images need too much memory for the web containers (section 7.5). |
| CMS images | Wagtail already makes its own smaller copies, so it keeps doing that. It gets our limits and our deletion list. |
| Avatars | Cropped to a centred square, as pages already show them. Logos and covers are never cropped. |
| After a report is handled | The picture goes in the next cleanup if its 7 days have passed, otherwise when they have. |

### Terms

| Term | Meaning |
| --- | --- |
| Original | The file exactly as the person chose it. Private and temporary. |
| Large, small | The two WebP files made from the original. Public, like images today. |
| Upload | One row in `ImageUpload`: a single attempt to send an image. |
| Deletion list | The `ImageDeletion` table: images nobody uses, each with a date to delete it. |
| Bucket | The storage container in DigitalOcean Spaces. |

## 2. Goals

1. No member image passes through Next.js or Django in production.
2. Images up to 10 MB work; larger ones are refused by the browser, by Django and by storage.
3. Every image field shows the formats and the maximum size before a file is chosen.
4. Pages load an image close to the size they show.
5. An image that is no longer used is on the deletion list, however it stopped being used.
6. An image still in use is never deleted.
7. Location data and other metadata in photos are never published, except in CMS images (section 7.5).

## 3. User Stories

- As a member, I want to upload a photo from my phone without shrinking it first.
- As a member, I want to know the size limit before I choose a file, and see progress while it uploads.
- As a visitor on a phone, I want pages to load small images.
- As a member who deletes an account, I want my pictures really gone.
- As staff, I want to see the picture a member was reported for, even if they have changed it since.
- As staff, I want to see which images will be deleted and when, and remove a harmful one sooner.
- As a developer, I want uploads to work on my machine without a Spaces account.

## 4. Functional Requirements

### Uploading

- **FR-1** A signed-in member can start an upload by sending the image kind, content type and size.
- **FR-2** Django must refuse a start for a type other than JPEG, PNG or WebP, a size of 0, or a size over 10 MB.
- **FR-3** Only staff who may change quiz questions can start an upload of kind `quiz_choice`.
- **FR-4** Start must return an address and form fields that work for 10 minutes, for one server-chosen file name, one
  content type, private access, and 1 byte to 10 MB.
- **FR-5** The browser sends the file to that address, without our cookies or tokens.
- **FR-6** Finish must check that the caller owns the upload and that the file exists with an allowed size. Calling it
  twice must do no harm. Somebody else's upload answers 404.
- **FR-7** An image is attached only when its upload is ready, belongs to the caller, has the right kind, and has not
  been used. Existing rules on who may edit the profile, business, event or question still apply.
- **FR-8** The existing image endpoints take `{"upload_id": "…"}` and stop taking files.
- **FR-9** Starting is limited to 30 uploads an hour per person.

### The image field

- **FR-10** Every image field must show: "JPEG, PNG or WebP, up to 10 MB." It is always visible and linked to the input
  with `aria-describedby`. This covers the website, Django admin and the CMS (in Wagtail's own wording).
- **FR-11** A wrong type or size must be refused as soon as the file is chosen, before anything is sent.
- **FR-12** The field must show "Uploading… 40%", then "Preparing image…", then the result, announced to screen readers.
- **FR-13** After a failure the chosen file stays selected, so the person can press Upload again.

### Checking and resizing

- **FR-14** The worker must open the file as an image and refuse it if the real format is not JPEG, PNG or WebP,
  whatever the browser claimed.
- **FR-15** It must refuse JPEGs over 50 megapixels and PNG or WebP over 25 megapixels, before decoding them.
- **FR-16** It must turn the image upright, convert colours to sRGB, keep transparency, use the first frame of an
  animation, and drop all metadata.
- **FR-17** It must save a large and a small WebP in the sizes below. An image is never enlarged.
- **FR-18** The original must be deleted once the image is ready or refused.

| Kind | Used by | Large | Small | Shape |
| --- | --- | --- | --- | --- |
| `avatar` | `Profile.avatar` | 512 × 512 | 128 × 128 | centred square crop |
| `organization_logo` | `Organization.logo` | fits 800 × 800 | fits 320 × 320 | kept |
| `organization_cover` | `Organization.cover_image` | fits 1920 × 1920 | fits 960 × 960 | kept |
| `event_cover` | `Event.cover_image` | fits 1920 × 1920 | fits 960 × 960 | kept |
| `quiz_choice` | `Choice.image` | fits 1200 × 1200 | fits 600 × 600 | kept |

- **FR-19** API answers must keep today's address field (now the large image) and add one for the small image. It is
  `null` for an image that has not been resized.

### Deleting

- **FR-20** An image must be put on the deletion list when it is replaced or removed, or when its owner, event,
  business, question or CMS entry is deleted. This must also work for changes made in Django admin.
- **FR-21** The new image must be saved before the old one is listed, in one database transaction.
- **FR-22** A daily job deletes listed images whose date has passed: both sizes and all stored versions.
- **FR-23** Right before deleting, the job must check that no image field uses the file. If one does, it takes the
  image off the list and keeps the file.
- **FR-24** A failed deletion stays on the list and is tried again the next day.
- **FR-25** When an account is purged, its pictures become due at once.
  Their reports are deleted with the account, so no report holds them back.
- **FR-26** Uploads never attached are removed after 24 hours, with their files.
- **FR-27** Staff can see the list in Django admin, with the reason and date, and mark images for the next cleanup.
- **FR-28** While an open profile report names a picture, cleanup must keep the file and leave its row on the list. This
  also applies when staff marked it for the next cleanup; the list shows "Kept by an open report".
- **FR-29** The report page in Django admin must show the reported picture, not only its file name. If the file is gone,
  it says so.

### Older images

- **FR-30** `images_resize_existing` must resize every image not yet resized and list the old files. It has `--dry-run`
  and `--limit`, can be run again, and reports files that are missing or unreadable without stopping.

## 5. Non-Goals (Out of Scope)

- Direct uploads from Django admin or the CMS.
- Cropping or editing in the browser, several files at once, pausing and resuming.
- HEIC, GIF, AVIF or SVG. (An iPhone usually converts HEIC to JPEG for a field that accepts only our types.)
- Virus scanning and automatic checks for unsuitable pictures.
- A website form for quiz pictures, or a CDN in front of the bucket.
- CMS documents: only images are covered.
- Finding files left behind before this feature. No record of them exists (see Open Questions).
- A one-click "restore". Staff can open a listed image and upload it again.

## 6. Design Considerations

- Keep `ImageUploadField` and its look: frame, "Choose image", "Upload", "Remove". Follow the design system and
  `guide/COMPONENT_GUIDE.md`. Both themes must work.
- Progress is text plus a thin bar in existing tokens, with no new colour.
- The `maxBytes` and `accept` props go away. The hint and check both come from `src/lib/forms/image-file.ts`, so a page
  cannot forget the limit.
- Pages use `srcSet` and `sizes` for covers and quiz pictures. Rows, lists and the bell use the small avatar or logo.

| Situation | Message |
| --- | --- |
| Too large | "Images must be 10 MB or smaller." |
| Wrong type, also when found later | "Use a JPEG, PNG or WebP image." |
| Too many pixels | "This image has too many pixels. Use a smaller version." |
| Damaged file | "We could not read this image. Try another one." |
| Upload failed or expired | "The upload did not finish. Try again." |
| Still preparing after 20 seconds | "Your image is still being prepared. Press Upload to check again." |
| Too many uploads | "You have uploaded many images. Try again later." |

## 7. Technical Considerations

### 7.1 Flow

```text
Browser                Next.js server            Django                Spaces            Worker
  │ choose file, check   │                         │                     │                 │
  │ startImageUpload ───►│ POST …/uploads/ ───────►│ row, signed form    │                 │
  │◄──── id, url, fields ┤◄────────────────────────┤                     │                 │
  │ POST file (progress) ─────────────────────────────────────────────► │ tmp/uploads/<id>│
  │ save(uploadId) ─────►│ POST …/finish/ ────────►│ HEAD ─────────────► │                 │
  │                      │                         │ queue ───────────────────────────────►│ resize
  │                      │ GET …/uploads/<id>/ ───►│ ready?              │◄── large, small ┤
  │                      │ POST existing endpoint ►│ attach, list old    │                 │
  │◄──── result ─────────┤                         │                     │                 │
```

`save` is today's action for that image (`uploadAvatar`, `uploadLogo`, `uploadCover`), now taking an upload ID. It asks
for the status every 500 ms for up to 20 seconds. If time runs out, the field keeps the ID, and pressing Upload calls
`save` again without sending the file again.

### 7.2 What we take from the article, and what we add

Taken: the start, upload, finish steps; a presigned **POST** from boto3; server-made names; a row per upload with
`upload_finished_at`; the same interface for local development; admin uploads through Django.

| The article | Here |
| --- | --- |
| No size limit | `content-length-range` in the signed form, plus checks at start, finish and in the worker |
| Finish trusts the caller | Checks the owner, and that the file exists |
| Any file type | Three types, confirmed by opening the file |
| Address works for 10 seconds | 10 minutes, for 10 MB on a slow phone connection |
| Final file goes straight to its place | Goes to a private temporary place first; only resized files become public |
| No cleanup | Deletion list and daily job |

### 7.3 New app `backend/apps/images/`

It uses the usual layout: `apis.py`, `services.py`, `selectors.py`, `serializers.py`, `models.py`, `tasks.py`,
`admin.py`, `urls.py`, plus `kinds.py` (limits, sizes and the list of image fields), `processing.py` (Pillow only),
`storage.py` (the only file that knows S3), `forms.py` and `signals.py`. Other apps may import `images`. `images` finds
their models by label through Django's app registry and never imports them.

**`ImageUpload`**

| Field | Notes |
| --- | --- |
| `id` | UUID, primary key |
| `owner` | User, `CASCADE`, nullable: empty for staff forms |
| `kind` | One of the five kinds |
| `content_type`, `declared_size` | As sent at start |
| `status` | `pending`, `processing`, `ready`, `failed`, `used` |
| `failure_code` | `too_large`, `wrong_type`, `too_many_pixels`, `unreadable`, or empty |
| `file_name` | Name of the large file once ready |
| `created_at`, `upload_finished_at`, `processing_started_at` | |

**`ImageDeletion`**

| Field | Notes |
| --- | --- |
| `file_name` | Unique. One row covers the large and the small file. |
| `reason` | `replaced`, `removed`, `owner_deleted`, `unused_upload`, `resized` |
| `source` | For staff, such as `events.Event.cover_image #12`. No names or email addresses. |
| `listed_at`, `delete_after` | `delete_after` is 7 days later, or now |
| `attempts`, `last_error` | For failed deletions |

**File names.** The existing `ImageField`s stay and hold the large name, `images/<kind>/<uuid>-large.webp`. The small
file always sits beside it as `<uuid>-small.webp`, and both are written before the name is saved. One helper,
`small_image_name(name)`, returns the small name only for names of exactly this form. No columns are added to existing
tables, and the previous release can still show the images after a rollback.

### 7.4 API

| Endpoint | Request | Answer |
| --- | --- | --- |
| `POST /api/v1/images/uploads/` | `{kind, content_type, size}` | 201 `{id, url, fields, expires_at, max_bytes}` |
| `POST /api/v1/images/uploads/{id}/finish/` | empty | 202 `{id, status}`; 409 `upload_missing` when no file arrived |
| `GET /api/v1/images/uploads/{id}/` | | `{id, status, failure_code}` |
| `POST /api/v1/images/uploads/{id}/file/` | multipart `file` | 204. Local development and tests only; otherwise 404. |

| Existing endpoint | New request |
| --- | --- |
| `POST /profiles/me/avatar/`, `POST /organizations/{id}/logo/`, organization cover, `POST /events/{id}/cover/` | `{upload_id}` |
| Create and update a quiz choice (staff) | `image_upload_id` instead of `image` |

Attaching answers 409 `upload_not_ready` while the image is being prepared, and 400 with a field error when the upload
failed, was used, or has another kind. Use `Conflict` from `apps/common/exceptions.py`.

New fields: `avatar_small` beside `avatar`, and `logo_small_url`, `cover_image_small_url` and `image_small_url` beside
theirs. Add them wherever the large one is returned, including members, users and quiz game invites.

Dropping file uploads is a breaking change to `/api/v1/`. In production only our own frontend can reach this API
(`gateway.conf.template`), and both are released together, so there is no transition period. Update `backend/docs/api/`.

### 7.5 Storage and resizing

**Two places in one bucket.** `media/` stays as it is: public to read, not listable. Originals go to `tmp/uploads/<id>`
with private access, through a second `STORAGES` entry named `incoming_images`. Terraform already expires `tmp/` as a
safety net. No new secrets are needed.

**Signing.** `storage.py` calls `generate_presigned_post` with the exact key, `acl: private`, the exact `Content-Type`
and `content-length-range` 1–10,485,760. It uses the bucket's own hostname as the address, which
needs `addressing_style: virtual`; boto3 would otherwise put the bucket name in the path.

**Memory.** Measured on 2026-12-28 on a Mac with the project's Pillow (whole process, about 0.5–0.75 s each):

| Image | Peak memory |
| --- | --- |
| JPEG, 50 megapixels | 173 MB |
| Progressive JPEG, 50 megapixels | 286 MB |
| PNG with transparency, 25 megapixels | 328 MB |
| WebP with transparency, 25 megapixels | 492 MB |

The web and worker containers each have 512 MB, shared by several processes. Therefore:

- `images.process_upload` runs in the existing Celery worker, one image at a time across all worker processes, using a
  lock in Valkey that expires after 90 seconds. A task that finds it taken tries again after one second.
- The worker's memory limit rises from 512 MB to 1 GB. In the container, with that limit and two worker
  processes (2026-12-28, local stack, 241 MB before the first image): the four images above one after the other
  reached 670 MB, and twelve of them sent at once 697 MB. Nothing was stopped for using too much memory. The last
  of the twelve was ready after 14 seconds.
- The task may run for 60 seconds. An upload in `processing` for over 2 minutes may be queued again by finish.
- JPEGs use Pillow's `draft` mode, which decodes them at a reduced size.

**Staff forms.** A shared form field for Django admin checks size and type, stores the original in `incoming_images`,
starts the task `images.process_original` with the file name and kind, and waits up to 20 seconds in total per form for
its answer from Celery's result backend. It then gives the model the finished file name. The form does not create the
`ImageUpload` row: Django admin saves inside one transaction, so the worker could not see it. The worker creates the
row, which lets cleanup find the files of a form that was never saved.
Resizing never runs in a web container. If time runs out, the form shows an error and saves nothing.

**CMS.** Set `WAGTAILIMAGES_MAX_UPLOAD_SIZE` to 10 MB, `WAGTAILIMAGES_MAX_IMAGE_PIXELS` to 25 million, and
`WAGTAILIMAGES_EXTENSIONS` to our formats. Wagtail's own field text then shows them. Wagtail stores the
original file, with any location data in it, at a public address. Staff should not upload such photos there.

### 7.6 The deletion list

- `kinds.py` lists the five model fields plus `wagtailimages.Image.file`. `signals.py` connects `pre_save` (the name
  changed) and `post_delete` for those models. Signals are used because Django admin, account purges and database
  cascades do not pass through one service. `Event` already uses `pre_delete` for the same reason.
- Remove every direct delete: `avatar_upload`, `avatar_delete`, the branding, cover and choice services, and both
  `_delete_files_after_commit` helpers in `users` and `organizations`.
- Replace Wagtail's delete signal for `Image` with ours. `apps.images` must come after `wagtail.images` in
  `INSTALLED_APPS`, because Wagtail connects its signal when it starts. Its smaller copies are still deleted by Wagtail at once.
- `QuerySet.update()` sends no signals. Code that changes an image field that way must list the old file itself.
- The account purge collects its image names as now, then calls `image_deletions_expedite(names)` after the delete.
- `kinds.py` also names what can hold a file back: `members.ProfileReport.reported_avatar`, where `handled_at` is empty.
  The report already stores the file name, so it needs no new column. A picture resized by the command keeps its old
  file too while an open report names it.
- `images.cleanup` runs daily at 04:00 UTC, after the account purge at 03:00. It first handles unused uploads, then
  images that are due. For each it locks the row, checks for use and for open reports, deletes the files, then deletes the row.
- Deleting removes **every version** of both files. Otherwise bucket versioning keeps them. A missing file counts as
  deleted. Catch boto3's `ClientError` too: today's code only catches `OSError`.
- After 5 failed attempts, log an error so Sentry reports it. Never log who owned an image.

While it is on the list, the image can still be opened by anyone who has its exact address. For a reported picture that
lasts until the report is handled, so staff should handle harmful ones quickly. Browsers may also keep a copy for
up to a day, as now.

### 7.7 Frontend

| File | Change |
| --- | --- |
| `src/lib/forms/image-file.ts` | 10 MB, and the hint text |
| `src/lib/images/` (new) | `startImageUpload` action, upload with progress (`XMLHttpRequest`, since `fetch` reports none), waiting for ready, Zod schemas |
| `src/components/account/image-upload-field.tsx` | The three steps. New prop `kind`; `uploadAction` takes an upload ID. |
| `account/profile`, `account/organizations`, `account/hosting` actions | Take an upload ID instead of `FormData` |
| `src/app/api/uploads/images/[id]/route.ts` (new) | Local development only: passes the file to Django. 404 in production. |
| `src/proxy.ts` | Leave `api/uploads/` out of the matcher. The proxy copies at most 10 MB of a body, which would cut off a 10 MB file plus its form fields. The route checks the session itself. |
| Pages that show images | Small addresses and `srcSet`, passed through `publicMediaUrl` |

Locally, start returns `/api/uploads/images/<id>` and no fields, so the browser code is the same everywhere and never
contacts Django. Local originals go to a folder outside `MEDIA_ROOT`, which Django serves publicly.

### 7.8 Infrastructure

- `infra/terraform/spaces.tf`: allow `POST` in the CORS rule for the site's own addresses only. Remove old versions
  after 1 day under `tmp/` and after 30 days under `media/`. Extend `infra/terraform/tests/plan.tftest.hcl`.
- `infra/swarm/app.stack.yml`: worker memory 1 GB.
- `infra/swarm/nginx/gateway.conf.template`: raise the **admin** limit from 11 MB to 45 MB, because one question form can
  hold several pictures (this fits four of 10 MB). Member uploads no longer pass the public gateway. Update its comment.

The 30-day rule for `media/` also removes old versions that exist today. This cannot be undone, so confirm it before
applying Terraform.

### 7.9 Check first: does Spaces support this?

DigitalOcean's [API reference](https://docs.digitalocean.com/reference/api/spaces/) lists form uploads (`PostObject`)
but does not mention `content-length-range`. Its compatibility page does not list form uploads, and
[some developers report failures](https://www.digitalocean.com/community/questions/spaces-presigned-post). The first
task is therefore a test on a scratch bucket, from a real browser:

1. A valid upload works, and the file is not public.
2. 10 MB + 1 byte, another content type, another key and an expired form are each refused.
3. The app's own key can list and delete all versions of a file.
4. The rules for old versions are accepted for a prefix.

**Result (2026-12-28): all four pass.** Sizes of 1 byte and exactly 10 MB were accepted and stayed private. One byte more, an
empty file, another type, another key, a public ACL and an expired form were each refused, and nothing was stored. Details are in the
[completion summary](../../tasks/TASK-1.0-IMAGE-UPLOADS-SPACES-TEST-COMPLETION-SUMMARY.md). The plan for a failure, no longer needed, was:

If 1 or 2 fails, stop and decide again. The fallback is a presigned **PUT** with a signed length: the same three steps,
with a different request to storage. If 3 fails, rely on the old-version rule, set to 1 day.

### 7.10 Release

1. Test Spaces (7.9), then apply Terraform. The CORS and version rules do not affect the running release.
2. Release. Migrations only add tables, so blue/green and rollback are safe.
3. Upload one real image of each member kind in production.
4. Run `images_resize_existing --dry-run`, then for real, inside the worker container. It uses the same lock, and changes
   a row only if its image is still the one it read. It sends no event news.
5. Check the deletion list in Django admin, and again after the first due date.

The privacy page should be checked for what it says about stored pictures, the 7 days, and pictures kept for an open report.

### 7.11 Verification

| Level | What |
| --- | --- |
| Backend unit | Processing with real small files: each format, rotated photo, CMYK, transparency, animation, damaged, renamed text file, too many pixels, location data removed |
| Backend API | Start limits, other people's uploads, finish twice, wrong kind, used twice, not ready, quiz staff only |
| Deletion | Replace, remove, admin edit, admin bulk delete, business and event cascade, account purge, CMS; still in use; open report, then handled; purge of a reported account; failed delete tried again; rolled-back transaction |
| Storage | The signed form's contents and version deletion, with botocore's `Stubber`. No test contacts Spaces. |
| Command | Dry run, second run, missing file, image changed meanwhile |
| Frontend unit (Vitest) | Hint, limit at exactly 10 MB and one byte over, progress, each message, second press after a timeout |
| End to end (Playwright) | Avatar, logo, business cover and event cover against local Django; a file over 5 MB; keyboard use; both themes |
| Quality gates | `task test:backend`, `task lint:backend`, `task typecheck:backend`, `task infra:validate`, and the frontend's lint, type check, tests and `next build` |
| By hand | 7.9 on a scratch bucket, 7.10 step 3 in production, and memory of the worker container with the four images above |

Documentation to update: `AGENTS.md`, a new `backend/apps/images/docs/`, the docs of the apps touched,
`backend/config/docs/AGENTS.MD`, `frontend/src/app/account/docs/implementation.md`, `infra/docs/digitalocean.md`.

## 8. Success Metrics

- A 10 MB phone photo uploads on every member image field.
- In production, no image file appears in requests to the public gateway.
- Preparing an image takes under 5 seconds for 95% of uploads (logged as a duration, without file names).
- A typical cover is under 400 KB large and 150 KB small.
- No image on a page is missing because of cleanup.
- No row on the deletion list is more than 2 days past its date, unless an open report keeps it.

## 9. Open Questions

1. ~~**Spaces support:** does it honour the size limit in the signed form?~~ Closed on 2026-12-28: yes (section 7.9).
2. **Old leftovers:** do we want a one-time report of files in `media/` that nothing uses? It is not included.
