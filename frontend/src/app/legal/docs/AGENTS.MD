# Legal routes

Public legal pages and the Terms of Service re-accept screen. Content is edited in the Wagtail CMS and read from Django through the BFF; see [backend legal architecture](../../../../../backend/apps/legal/docs/architecture.md) and the [feature design](../../../../../docs/features/legal-pages/design.md).

## Structure

- [[slug]/page.tsx](../[slug]/page.tsx): `/legal/terms`, `/legal/privacy` and `/legal/cookies` (rendered on every request, with the text cached for 5 minutes). Unknown slugs and unpublished pages call `notFound()`.
- [accept/](../accept/page.tsx): `/legal/accept`, the re-accept screen. [actions.ts](../accept/actions.ts) holds the server action and [AcceptForm](../accept/_components/AcceptForm.tsx) the client form.
- [_components](../_components/): `LegalDocument` (Story Detail recipe) and `LegalBlocks` (StreamField renderer).
- [_lib](../_lib/):
  - `schemas.ts`: Zod schemas for the API
  - `fetch-legal-page.ts`: server-side fetch
  - `slugs.ts`
  - `sanitize.ts`: HTML allow-list
  - `format.ts`: date formatting

## Documentation

- [Implementation](implementation.md): data flow, sanitising, the re-accept gate and session update.
