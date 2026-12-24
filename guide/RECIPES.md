# Page recipes

The root layout already gives every page its header, footer and side margins. Pages render only their content.

## Homepage

`frontend/src/app/page.tsx`

1. One large headline, one supporting line, one gold button.
2. The topic cloth.
3. Section rows with their real state.

When stories and quizzes are published, they replace the topic cloth: rows of blocks where width is minutes and pattern is a quiz.

## List page (stories, quizzes, events, businesses)

1. `title`, and one line that says what is here.
2. Filters, if there is more than one screen of items.
3. The items, edge to edge.

With nothing to list, use `EmptyPage` instead. Example: `frontend/src/app/stories/page.tsx`.

## Sign-up and login

`frontend/src/app/login/page.tsx`, `frontend/src/app/registration/page.tsx`

1. Left: `title`, what the account gives you, a link to the other page.
2. Right: one panel with the form.

On a phone the intro comes first. Add `registration-page--panel-first` when the form matters more, as on the account deletion page.

The password reset pages (`frontend/src/app/password-reset/`) use the same layout.

## Account page

`frontend/src/app/account/`

1. `title` and the section links (from the account layout).
2. For a person or organization, the identity header.
3. One `AccountSection` for each thing that is saved on its own.

## Long text (legal pages, later stories)

`frontend/src/app/legal/_components/LegalDocument.tsx`

1. `title` and one line of facts.
2. Text in Source Sans 3, at most 34em wide.
3. A list of sections at the side on wide screens.

Nothing decorative inside the text column.

## Email

`backend/apps/emails/docs/implementation.md`

1. Logo on the page background.
2. One panel: a heading that says what happened, one or two sentences, one gold button.
3. A line, then what to do if the reader did not ask for this, and the link as text.
4. Footer: why they got the email.

## Short status page (email sent, link expired, not found)

1. `title` that says what happened.
2. One or two sentences on what to do.
3. One button.

Example: `frontend/src/app/registration/email-verification/_components/VerificationSuccess.tsx`.
