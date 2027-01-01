# Components

Paths are from `frontend/src/`. Use these before making something new.

## Page frame

| Component | File | Notes |
| --- | --- | --- |
| `PageShell` | `components/page-shell.tsx` | Header, main area and footer around every page. Used once, in the root layout. |
| `SiteNavigation` | `components/site-navigation.tsx` | Menu items come from `lib/site-config.ts`. Below 900px they move into a full-width menu. |
| `NotificationBell` | `components/notification-bell.tsx` | In the header for signed-in users: a link with the number of unread notifications, or "9+". Its label says the number in words. No number when there is none. |
| `SearchModal` | `components/search-modal.tsx` | A native `<dialog>` with a form that opens `/search`. It shares its fields with the results page through `SearchFields`. |
| `Logo` | `components/logo.tsx` | `lockup` in the header, `stacked` in the footer. Holds both the white and ink file; the theme shows one. Do not recolour, outline or stretch it. |

## Headings and text

| Class | Use |
| --- | --- |
| `title` | The page's `h1` |
| `heading` | Section headings |
| `heading-sm` | Panel headings and row titles |
| `reading` | Running text |
| `text-link` | A link on its own or inside text |
| `text-link--tall` | Added to a `text-link` that stands alone, so it is 44px high to press |

Add `displayFontClass(text)` when a heading holds a name or CMS text.

## Buttons

`btn` is gold and is the main action: one per form or page intro. `btn btn-line` is for everything else. `btn btn-danger` deletes something. In account code use `buttonClassName('primary' | 'secondary' | 'danger')` from `components/account/styles.ts`.

A disabled button must have a reason the person can see.

## Panel

`panel` is one flat surface. Do not put a panel inside a panel, and do not wrap a whole page of text in one. Inside a panel, notes and messages use `--ground`.

## Messages

`FormMessage` (`components/account/form-message.tsx`) after an action, `FieldError` under a field, `HomeNotice` after a redirect to the homepage. Say what happened and what to do next. In a form longer than a screen put `FormMessage` just above the button and use `useFormResult` (`components/account/use-form-result.ts`), which moves the focus to the first wrong field or back to the button.

## Fields

Styled by the `registration-*` classes in `app/styles/forms.css`, which every form shares. Label above, help text below, error below that. The label stays visible while typing. Connect help and errors with `aria-describedby`. Use `FormField` (`components/account/form-field.tsx`) for new forms.

For a day and time use a native `datetime-local` field, and say whose time it is under it: "The time at the venue." or "In London time."

To choose between kinds of the same thing, such as at a place or online, use radio buttons and show only the fields that belong to the choice. Keep what was typed in the others.

## Topic cloth

`TopicCloth` (`components/topic-cloth.tsx`): the four topics as woven blocks. `span` sets each block's share of the row. Choose spans so the seams of two rows do not line up. The blocks are plain, because pattern means quiz.

## Homepage events and band

`HomeEvents` (`components/home-events.tsx`): the next few events as rows with topic colour, day, title and place. `HomeBand` (`components/home-band.tsx`): a full-width band in the opposite of the current theme, once, at the end of the homepage. It has one or two links: a `btn`, and a `btn btn-line` for the second. Both take the band's colours, so gold stays with the main button.

## Section rows

`HomeSections` (`components/home-sections.tsx`): one row per part of the site, with a few words on what is there.

## Empty page

`EmptyPage` (`components/empty-page.tsx`): title, what is missing, a way on, and bare threads. Used by the sections that have nothing yet and by the 404 page.

## List page

`ListPage` and `ListSignIn` (`components/list-page.tsx`): title, one line, an optional `aside` (such as a search field), the woven items from `renderItems`, then previous and next links. Use `EmptyPage` when the whole list is empty, and `ListSignIn` when the visitor has to log in first. Put `bleed` on the cloth so it runs to the edge of the page.

## Topic of an item

`lib/topics.ts` is the only place that decides which topic an event category, quiz tag or kind of Brand Space belongs to. Anything that is not clearly one of the four topics gets `topic-none`, which is the panel colour. Do not pick a topic class in a page. Always write the topic or category in words too.

## Patterns

`pattern-diamond`, `pattern-check`, `pattern-weft` and `pattern-bars` take their two colours from the topic class on the same element or around it. Use them in a band or an edge, never behind words, with `aria-hidden="true"`. On the homepage and in mixed lists a pattern means a quiz. On the events and Brand Spaces pages it only marks an edge.

## Week loom

`WeekLoom` (`app/events/_components/WeekLoom.tsx`): one week of events, a column a day. `weaveWeeks()` in `app/events/_lib/weeks.ts` sorts events into weeks and rows. Width is how many days an event runs, and bare threads are free days. Each block starts with its start time, and an online event says whose time it is: "20:00 New York time". Nothing is open at first: pressing an event opens its details below the week, and pressing it again closes them. Under 1200px the blocks stack in date order, name their day, and open their details right below themselves.

## Quiz blocks

`QuizBlocks` (`app/quizzes/_components/QuizBlocks.tsx`): quizzes with a patterned band. Give it a `title` when it is one part of a page. Width is the length of the quiz, with the same limits as the Length filter (`LENGTHS`): a quarter of a row for short (up to 5 questions), a third for medium (6 to 10) and half for long (11 or more). What is left of a row shows bare threads. On a phone the cloth turns: two columns, and height is the length. The whole block is a link (`block-link`). It shows the player's best score, or that they have not finished. `weaveQuizzes()` fills the rows and puts the quizzes in the order they are drawn: never reorder blocks with CSS (`order`, `dense`), because the keyboard does not follow.

## Kind rows

`KindRows` (`app/brand-spaces/_components/KindRows.tsx`): one row for each kind of Brand Space, with a pattern band, the kind, then its Brand Spaces. Kinds with no Brand Space on the page are left out. `BUSINESS_KINDS` in `lib/topics.ts` says which types share a row: organizers and dance crews are Music, and shops have a row without a topic colour. It mirrors `ORGANIZATION_KIND_TYPES` in the API, so change both.

## Block link

`block-link` on a link makes the whole block around it pressable and draws the focus outline on the block. The block needs `position: relative`. Use one per block.

## Button on a topic block

`btn btn-on-topic` for the main action on a topic colour, because gold would vanish on a food block. `btn btn-on-topic-line` for the second one.

## Start again

When a second button would lose someone's work, use `<details className="start-again">` with the button as its `summary`: pressing it says what is lost and shows a `btn btn-danger` to go ahead. Keep it away from the main button. Example: `app/quizzes/[quizId]/page.tsx`.

## Event blocks and rows

`EventBlocks` and `EventRows` (`app/events/_components/EventRows.tsx`): a host's upcoming events as full-width topic blocks, and past or bookmarked events as quiet `rows` with a topic mark, which is thread-coloured for an event without a topic. `renderAction` puts a button in each row, above the link that covers the row. `detailLines` puts lines of your own below the title, with the button beside them at every width. Without it, the button stands below the text on a phone.

## Saved quiz rows

`SavedQuizRows` (`app/quizzes/_components/SavedQuizRows.tsx`): the viewer's own bookmarked quizzes as quiet `rows` with a topic mark. The note has the facts and then how they did: "Music quiz, Ghana, easy, 5 questions. Your best: 3 of 5". `renderAction` puts a button in each row, as in `EventRows`.

## Bookmark button

`BookmarkButton` for events (`app/events/_components/BookmarkButton.tsx`) and `QuizBookmarkButton` for quizzes (`app/quizzes/_components/QuizBookmarkButton.tsx`). Both are `BookmarkToggle` (`components/bookmark-button.tsx`), so change how it works only there: "Bookmark" and "Bookmarked", with a bookmark icon that is an outline and then filled in. It is a line button, and `btn btn-on-topic-line` on a topic block. It asks no question, because a second press undoes it. It keeps the focus, tells screen readers what happened, and says when it failed. Its hidden label has the title of the event or quiz. `refreshes` loads the page again, so that coming back shows the right state. Leave it off in a list of bookmarks, or the row goes away before a wrong press can be undone. In such a list `inList` makes it "Remove", and then "Undo" with "Removed" beside it. Put it last among buttons: its width changes, and its error takes the line below. Show it only to signed-in visitors.

## Facts

`facts` on a `dl`: a small label and a strong value. `facts--row` puts them side by side.

## Quiz answers and cloth

`answer`: a real `button` while playing. In the review add `is-right` or `is-missed`, and always write "Right answer" or "Your answer" too.

`QuestionImage` (`app/quizzes/_components/QuestionImage.tsx`): the image of a question. It comes after the heading and before the answers. From 900px, `quiz-play` shows it in the second column, above the cloth, so that the answers stay on a laptop screen. Its space has a fixed height (360px, and 120 to 220px on a phone, depending on the screen), so the answers never move when it arrives. Nothing is cut off or stretched. The button "Enlarge image" covers the image, and is left out when there is nothing more to see. The larger view is a `dialog` on the ground of the page, with "Close" and, when the file has more to show, "Zoom in". Give it the `clock` while one runs, because the larger view covers the one on the page, and give `credit` only once the question is answered. It draws nothing without an image. Give it the question's ID as `key` where one question replaces another.

`quiz-play__time` and `quiz-play__bar`: the countdown as a number and a bar. Add `is-low` for the last 5 seconds. When the time runs out, stop and say so; never start the next clock without the player. A multiplayer game is the one exception: everyone moves on together, after a countdown of 4 seconds.

`QuizCloth` (`app/quizzes/_components/QuizCloth.tsx`): one strip for each question, in the quiz's topic colours. Patterned is right, plain grey is missed, plain topic colour is answered but not marked yet, and bare threads are still to come. Describe it in `label`.

## Lobby and ranking

`game-seats` (`app/quizzes/games/_components/GameLobby.tsx`): six strips. A player fills one with the quiz's topic colour, and a free place is bare threads with "Free place" in words. "Host", "You" and "Away" are words too. The host has one "Manage" button on each strip. It opens a panel below the strip, on the ground, that says what each choice does.

`game-ranking` (`GameResults.tsx`): an ordered list with the place on the topic colour, then name, "2 of 5 right" and the time. The winner's place fills the whole row; nobody wins without a right answer. Equal results share a place. Those who left come last. Keep buttons out of the rows.

`ConfirmAction` (`ConfirmAction.tsx`): "Start again" with a server action: it says what happens, asks, and shows the error. `ActionButton` is its button alone, for a panel that already says what happens.

Hover styles of answers are inside `@media (hover: hover)`. On a touch screen they stay where the finger was, and the next answer there would look chosen.

## Identity header

`IdentityHeader` (`components/account/identity-header.tsx`): cover, picture, name, one plain line. A round picture is a person, a square one a Brand Space. A Brand Space without a cover has bare threads; a person has no cover at all, and no picture means initials.

## Member rows

`MemberRow` (`components/members/MemberRow.tsx`) in a `ul` with `member-rows`: a round picture or initials, the name as a link, the username, and its buttons (`btn btn-line`, smaller in a row) on the right. Long names wrap, and one button stays beside them. The name can be tapped 44px high. Use it for every list of people.

## Follow button

`FollowButton` (`components/members/FollowButton.tsx`): "Follow", "Ask to follow" for a private profile, "Requested" and "Following". It is a line button in lists. On a profile page `isMain` makes it gold, until the visitor follows. Pressing "Following" asks before it stops. For oneself it is the word "You". It keeps the focus, tells screen readers what happened, and says when it failed. Its hidden label has the member's name, because a list has many of these buttons.

## Image upload

`ImageUploadField` (`components/account/image-upload-field.tsx`): choose, preview, then upload. It says which files it takes, so do not repeat that above it. Use `hidesLabel` when the heading above has the same words.

While it works it says "Uploading…" with a gold bar, then "Preparing image…". Screen readers hear the words, not every percentage. After an error the file stays chosen, so that Upload can be pressed again. `kind` decides the stored sizes.

Show covers and quiz pictures with `imageSources` (`lib/images/`), which lets the browser choose between the small and the large file. For portraits use the small address and fall back to the large one, because older images have no small file.

## Search fields

`SearchFields` (`components/search-fields.tsx`): "Search for", "Town, city or country", When, and the from and to dates. Use it for every form that opens `/search`. Every field has a visible label. The dates show only for "Choose dates", as a pair.

`CollapsibleForm` (`components/collapsible-form.tsx`): wraps a search or filter form when there are results. On a phone it is one button until it is pressed, such as "Change search", "Filter quizzes" or "Change filters". Give it the search in the address, so that a new one closes it. Its form needs the words in a field named `q`, which takes the focus. Without JavaScript the form always shows.

## Filter form

A `next/form` with `list-filters`, as in `EventFilterForm` and `QuizFilterForm`. Every field has a visible label, and the choice is kept in the address. The button is a line button that says what it shows ("Show quizzes"), and "Clear filters" is a text link that only shows when something is set.

- **Fields that few people need** go in a `details` with `list-filters__more` and the words "More filters". It is open when one of them is set. Closed, it shares a row with the button. Its fields are sent when it is closed too.
- **A checkbox** is a `label` with `choice-line` in the row of fields. The whole line can be pressed. `choice-line` draws every checkbox square.
- **A choice that is not offered any more** stays selected as "Kenya (no quizzes now)", so that people see why nothing is found.
- **A tag that a link set** shows above the button as "Tagged: Football" with a "Remove" link.

## Tag links

`QuizTagLinks` (`app/quizzes/_components/QuizTagLinks.tsx`): "More like this" on a quiz page, one square link (`tag-links`) for each topic, place, period and other tag, with a line for each kind. Links, not buttons, because each one opens a filtered list.

## Type filter

`TypeFilter` (`app/search/_components/TypeFilter.tsx`): the content types as links with their counts. The current one is filled and has `aria-current="page"`. Use links, not buttons, because each choice has its own address. Leave out a type that cannot match, and say why in a sentence. Leave out a type with no results too, unless it is the chosen one.

## Result sections

`ResultSections` (`app/search/_components/ResultSections.tsx`): up to four items of each type that matches, and one "See all" link when there are more. Events and Brand Spaces are `rows` with a topic mark, quizzes are `QuizBlocks`, and people are member rows. People come last, or first when the search is exactly someone's name. A type that failed to load says so in its own section.

## Place picker

`PlacePicker` (`components/address/PlacePicker.tsx`): type a few letters, then choose a town from the standard list. Use it wherever a town is saved. Typing something else clears the choice. Nothing is marked by itself unless only one town matches. It says how many towns were found, and says so when there are none or the search failed.

## Address fields

`AddressFields` (`components/address/AddressFields.tsx`): "Find the address" above the venue, street, postcode and town. Use it wherever an address is saved. Choosing an address fills in the fields, and all of them stay visible and can be changed. When the town is only the nearest one in our list, it says so. `onTownChange` gets the name of the chosen town, which the event form uses to say whose clock the times go by.

Put the parts of a long form in `form-group` blocks, each with an `h3` in `form-group__title`. `EventForm` is the example.

`AddressPicker` (`components/address/AddressPicker.tsx`) is the search on its own. It lists "Used before", when it gets such addresses, and then "Suggestions" from 3 characters. Nothing is ever marked by itself. The credits to Geoapify and OpenStreetMap always show between the label and the field: they are required. There they never lie under the list, and Tab goes from the field straight to the fields it fills in. After half a second without an answer it says "Searching…", and after a choice that the address is filled in below. When search is not available it says to enter the address below.

## Cookie banner

`TagManager` (`components/tag-manager.tsx`, styles in `consent.css`): a flat bar along the bottom until the visitor chooses. "Accept all" and "Reject all" are both line buttons of the same size, because neither is the main thing to do on the page and one must not be easier than the other. Gold is only for "Save settings".

The settings fill the screen, like search. For members under 18 there is no marketing switch, and a sentence says why. A switch is square and says "On" or "Off". They open again with "Cookie settings" in the footer, so nothing floats over the page. The banner does not move, take the focus or dim the page.

## Still to come

Story blocks are designed but not built. Add them with the page that first needs them.
