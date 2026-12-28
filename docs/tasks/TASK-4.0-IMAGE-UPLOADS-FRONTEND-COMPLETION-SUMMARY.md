# Task 4.0: Frontend for direct image uploads

**Completed**: 2026-12-28 · **Design**: [design.md](../features/image-uploads/design.md) sections 4, 6, 7.1, 7.4 and 7.7

## What changed

- **Upload:** the browser sends a chosen image straight to the address Django signs. Server actions get only the upload ID, wait for the resized files, and attach them.
- **Image field:** `ImageUploadField` always shows "JPEG, PNG or WebP, up to 10 MB.", refuses a wrong file at once, and shows "Uploading… 40%" with a thin bar and then "Preparing image…". A failure keeps the chosen file.
- **Local development:** `/api/uploads/images/[id]` passes the file to Django. It is outside the proxy and answers 404 in production.
- **Sizes:** covers and quiz pictures offer both files with `srcSet`. Member rows, quiz invites, notifications and the list of businesses show the small file, or the large one for an older image.

| New | Purpose |
| --- | --- |
| `frontend/src/lib/images/` | Start, send, wait, messages, schemas and `srcSet` |
| `frontend/src/app/api/uploads/images/[id]/route.ts` | Local uploads |
| `frontend/src/app/quizzes/_lib/public-choice.ts` | Both picture addresses of a choice |

## Decisions made while building

- **Django away for a moment** counts as still preparing. The upload is kept, so nobody has to send 10 MB again.
- **The local route only reads the login token.** It never refreshes it, because it cannot store the new one. The action just before it has been through the proxy, which refreshes.
- **The percentage is not read out** by screen readers. The steps are.
- **Quiz pictures have a fixed height of 220 px.** With `srcSet` their size would otherwise depend on which file the browser picks. A small picture is therefore enlarged to that height.
- **Removed:** `name`, `accept`, `maxBytes`, `validate` and `ImageFileSchema`. No server action takes a file now.

## Checks

- ESLint, type check and `next build` pass. Vitest: 1068 tests in 102 files pass.
- A real `next dev` passed a 10,485,760 byte file whole to a stand-in for Django, and answered 401 without a session.
- Not done here: Playwright, both themes in a browser, and anything against the real Django. That is Phase 6.
