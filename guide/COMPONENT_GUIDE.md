# Components

Paths are from `frontend/src/`. Use these before making something new.

## Page frame

| Component | File | Notes |
| --- | --- | --- |
| `PageShell` | `components/page-shell.tsx` | Header, main area and footer around every page. Used once, in the root layout. |
| `SiteNavigation` | `components/site-navigation.tsx` | Menu items come from `lib/site-config.ts`. Below 900px they move into a full-width menu. |
| `SearchModal` | `components/search-modal.tsx` | A native `<dialog>`. Says there is nothing to search until search exists. |
| `Logo` | `components/logo.tsx` | `lockup` in the header, `stacked` in the footer. Holds both the white and ink file; the theme shows one. Do not recolour, outline or stretch it. |

## Headings and text

| Class | Use |
| --- | --- |
| `title` | The page's `h1` |
| `heading` | Section headings |
| `heading-sm` | Panel headings and row titles |
| `reading` | Running text |
| `text-link` | A link on its own or inside text |

Add `displayFontClass(text)` when a heading holds a name or CMS text.

## Buttons

`btn` is gold and is the main action: one per form or page intro. `btn btn-line` is for everything else. `btn btn-danger` deletes something. In account code use `buttonClassName('primary' | 'secondary' | 'danger')` from `components/account/styles.ts`.

A disabled button must have a reason the person can see.

## Panel

`panel` is one flat surface. Do not put a panel inside a panel, and do not wrap a whole page of text in one. Inside a panel, notes and messages use `--ground`.

## Messages

`FormMessage` (`components/account/form-message.tsx`) after an action, `FieldError` under a field, `HomeNotice` after a redirect to the homepage. Say what happened and what to do next.

## Fields

Styled by the `registration-*` classes in `app/styles/forms.css`, which every form shares. Label above, help text below, error below that. The label stays visible while typing. Connect help and errors with `aria-describedby`. See `app/account/settings/_components/SettingsField.tsx`.

## Topic cloth

`TopicCloth` (`components/topic-cloth.tsx`): the four topics as woven blocks. `span` sets each block's share of the row. Choose spans so the seams of two rows do not line up. The blocks are plain, because pattern means quiz.

## Section rows

`HomeSections` (`components/home-sections.tsx`): one row per part of the site with its real state. Update the state in `app/page.tsx` when a section opens.

## Empty page

`EmptyPage` (`components/empty-page.tsx`): title, what is missing, a way on, and bare threads. Used by the sections that have nothing yet and by the 404 page.

## Identity header

`IdentityHeader` (`components/account/identity-header.tsx`): cover, picture, name, one plain line. A round picture is a person, a square one an organization. No cover means bare threads, and no picture means initials.

## Image upload

`ImageUploadField` (`components/account/image-upload-field.tsx`): choose, preview, then upload.

## Still to come

Story and quiz blocks, quiz answers, the week view of events, event rows and filter chips are designed but not built. Add each with the page that first needs it.
