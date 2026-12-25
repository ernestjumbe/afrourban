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

## List page

`ListPage` and `ListSignIn` (`components/list-page.tsx`): title, one line, an optional `aside` (such as a search field), the woven items from `renderItems`, then previous and next links. Use `EmptyPage` when the whole list is empty, and `ListSignIn` when the visitor has to log in first. Put `bleed` on the cloth so it runs to the edge of the page.

## Topic of an item

`lib/topics.ts` is the only place that decides which topic an event category, quiz tag or kind of business belongs to. Anything that is not clearly one of the four topics gets `topic-none`, which is the panel colour. Do not pick a topic class in a page. Always write the topic or category in words too.

## Patterns

`pattern-diamond`, `pattern-check`, `pattern-weft` and `pattern-bars` take their two colours from the topic class on the same element or around it. Use them in a band or an edge, never behind words, with `aria-hidden="true"`. On the homepage and in mixed lists a pattern means a quiz. On the events and businesses pages it only marks an edge.

## Week loom

`WeekLoom` (`app/events/_components/WeekLoom.tsx`): one week of events, a column a day. `weaveWeeks()` in `app/events/_lib/weeks.ts` sorts events into weeks and rows. Width is how many days an event runs, and bare threads are free days. Pressing an event shows its details below the week. Under 1200px the blocks stack in date order and name their day.

## Quiz blocks

`QuizBlocks` (`app/quizzes/_components/QuizBlocks.tsx`): quizzes with a patterned band. Width is the number of questions, from 3 to 12 parts of a twelve-part row, and what is left of a row shows bare threads. On a phone the cloth turns: two columns, and height is the number of questions. The whole block is a link (`block-link`).

## Kind rows

`KindRows` (`app/businesses/_components/KindRows.tsx`): one row for each kind of business, with a pattern band, the kind, then its businesses. Kinds with no business on the page are left out.

## Block link

`block-link` on a link makes the whole block around it pressable and draws the focus outline on the block. The block needs `position: relative`. Use one per block.

## Button on a topic block

`btn btn-on-topic` for the main action on a topic colour, because gold would vanish on a food block.

## Event blocks and rows

`EventBlocks` and `EventRows` (`app/events/_components/EventRows.tsx`): a host's upcoming events as full-width topic blocks, and past events as quiet `rows` with a topic mark.

## Facts

`facts` on a `dl`: a small label and a strong value. `facts--row` puts them side by side.

## Quiz answers and cloth

`answer`: a real `button` while playing. In the review add `is-right` or `is-missed`, and always write "Right answer" or "Your answer" too.

`QuizCloth` (`app/quizzes/_components/QuizCloth.tsx`): one strip for each question, in the quiz's topic colours. Patterned is right, plain grey is missed, plain topic colour is answered but not marked yet, and bare threads are still to come. Describe it in `label`.

## Identity header

`IdentityHeader` (`components/account/identity-header.tsx`): cover, picture, name, one plain line. A round picture is a person, a square one an organization. No cover means bare threads, and no picture means initials.

## Image upload

`ImageUploadField` (`components/account/image-upload-field.tsx`): choose, preview, then upload.

## Still to come

Story blocks and filter chips are designed but not built. Add each with the page that first needs it.
