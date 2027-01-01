# Page recipes

The root layout already gives every page its header, footer and side margins. Pages render only their content.

## Homepage

`frontend/src/app/page.tsx`

1. One large headline, one supporting line, one gold button.
2. Something to play. Signed in, the cloth: `QuizBlocks` with a `title`. Signed out, `DailyQuestion`: one question anyone can answer, with a new one every day. When there is nothing to play, the topic cloth.
3. `HomeEvents`: the next four events. Left out when there are none.
4. For visitors who are not signed in, section rows that say what is in each part. Ask for a login once, not on every row. Signed-in visitors are never asked to log in or sign up.
5. `HomeBand`: open to every country, and one or two links. Never describe the site as limited to one region.

Quizzes and events need an account in the API, so signed-out visitors get the question of the day and the section rows. The question's block is plain topic colour with the pattern on its edge, and its buttons take the block's colours. When stories exist they join the quizzes in the cloth: width is minutes, and only quizzes have a pattern.

## List page (quizzes, events, Brand Spaces, later stories)

1. `title`, and one line that says what is here.
2. Filters, if there is more than one screen of items: one `list-filters` form with a labelled field for each. Keep them in the address, and say what was chosen when nothing matches. With filters set, the title is the number of results ("12 quizzes") and the line below it names the filters ("Filtered by Music, Ghana."). On a phone the form is one button above the items: "Filter quizzes", or "Change filters" when some are set.
3. The items, edge to edge.

Signed-out visitors get `ListSignIn`; on the quizzes page it also has the question of the day.

With nothing to list, use `EmptyPage` instead. Example: the empty case in `frontend/src/app/quizzes/page.tsx`. With items, use `ListPage` and the cloth for that kind of item:

| Page | Cloth | Size means |
| --- | --- | --- |
| Events | `WeekLoom`, one for each week | Days |
| Quizzes | `QuizBlocks` | Short, medium or long |
| Brand Spaces | `KindRows` | Nothing: blocks share the row |

Example: `frontend/src/app/events/page.tsx`.

## Search results

`frontend/src/app/search/page.tsx`

1. `title`: the search in words. The line under it says which types are left out and why, or that nothing was found.
2. The search form, with one gold button. Errors stand under the fields. On a phone, results come first and the form is one "Change search" button.
3. The type filter, without types that have no results.
4. All: a section for each type with up to four items. One type: the same cloth as that type's own page, with previous and next links.

Keep the whole search in the address. With nothing to search for, show the form and links to the three lists. With no results, keep the form open and suggest what to change.

## Detail page (one quiz, event or Brand Space)

1. A link back to the list.
2. The name in a topic block (`detail-hero`) with the facts and the main button (`btn-on-topic`) under it, or for a Brand Space its cover or pattern band, picture, name and description, then its main button (`btn`) and, for the owner, an edit link (`btn btn-line`). An event and a quiz also have the bookmark button (`btn-on-topic-line`), last, for signed-in visitors; an event keeps it after it has ended. Example: `frontend/src/app/brand-spaces/[businessId]/page.tsx`.
3. The facts, as a `facts` list.
4. What belongs to it: the host, upcoming events, past events, earlier results.
5. On a quiz page, "More like this": links to the list, narrowed to one topic, place, period or tag.

Leave out a part with nothing in it, unless people would look for it ("No events are coming up."). Example: `frontend/src/app/events/[eventId]/page.tsx`.

## Member page

`frontend/src/app/members/[username]/page.tsx`

1. The identity header with the follow button and "More" (blocking and reporting, in a panel below the header that says first what each does), or on one's own page "Edit profile", "Choose what people see" and "Copy link".
2. The bio, then on one's own page "Saved quizzes" and "Saved events", each with "Only you see this." They cannot be shown to others, so they stand above the line about parts that can.
3. One section for each part the visitor may see, with its first items and "See all". Leave out a hidden part without a word. On one's own page show it, with "Only you see this.", and one link to the settings when everything is off.

Someone who does not exist, has blocked the visitor, or has no page gives the same "not found" page. Signed out, never name the member.

## Notifications

`frontend/src/app/notifications/page.tsx`

1. `title` and one line on what is here and for how long.
2. A list, newest first: picture, one sentence, and when. News about an event has a square in the colour of its topic with a calendar instead of a picture, and a line for each thing that is new, followed by what it was before in `--ink-muted`. The picture stands beside the first line. On a phone the buttons of every row stand below the text, in line with it. A removed event has a neutral square with a crossed-out calendar, no link and no button. Say that it is not on AfroUrban any more, never "cancelled". An unread row has a bar in the margin and the word "Unread". The newest game that can be joined has the gold button, and all other buttons are line buttons. The action stands in the row, so nothing has to be opened.
3. When an action removes a row, the focus moves to the list, and a message says what happened. An empty list says so.

## Playing a quiz

The question and its answers beside the cloth. An image of the question stands above the cloth, or between the question and its answers on a phone. On a phone the question comes first while playing, and the cloth comes first when done. Example: `frontend/src/app/quizzes/attempts/[attemptId]/page.tsx`.

## Playing together

One address for joining, the lobby, playing and the results, so a shared link always works. Opening it never joins by itself. The lobby has the code in large type and the main button on the left, the players on the right. What can grow, such as the list of followers to invite, comes after the main button. During play use the quiz layout above. In the results the outcome is the heading and the quiz's title the line below it. Then come the ranking, the image to share, the way back, and "Your answers" with the player's own cloth. When the state changes, replace the content: nothing slides or fades. Example: `frontend/src/app/quizzes/games/[code]/page.tsx`.

## Sign-up and login

`frontend/src/app/login/page.tsx`, `frontend/src/app/registration/page.tsx`

1. Left: `title`, what the account gives you, a link to the other page.
2. Right: one panel with the form.

On a phone the intro comes first. Add `registration-page--panel-first` when the form matters more, as on the account deletion page.

The password reset pages (`frontend/src/app/password-reset/`) use the same layout.

## Account page

`frontend/src/app/account/`

1. `title` and the section links (from the account layout).
2. For a person or Brand Space, the identity header.
3. One `AccountSection` for each thing that is saved on its own.

The page to edit an event or Brand Space has a link back to the list, the name with a link to its page, a section for the images, then the details. Images come after creating, because they need something to belong to. A new event or Brand Space opens its edit page with a message that says so.

`/account/hosting` and `/account/events` have two sections, "Coming up" and "Past", each with its own page links (`EventLists`). "Create event" is the gold button there. On `/events` it is a line button.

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
