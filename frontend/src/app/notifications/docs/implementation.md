# How notifications work

## The bell

It asks for the number when the page changes, every minute while the tab is visible, when the tab is shown again, and when notifications were read. A newer request replaces one that is still open. `204` or an error means "keep the number you have".

**Why the count must not refresh the login.** Django's refresh tokens work once, and production has two frontend copies that do not share a new one. A background request that refreshes in one copy while a page loads in the other could sign the user out. With an expired login the route therefore answers `204`, and the next page load refreshes as usual.

## The page

- `MarkRead` marks the newest notification shown, and all older ones, after the page has appeared. Then it sends `afrourban:notifications-read` on `window`, and the bell asks again.
- "Unread" stays until the next visit. `NotificationRows` remembers what was unread, because the page can load again when a request is answered.
- Django leaves out what is no longer true, so an accepted request disappears. The focus then moves to the list, which stays also when it is empty. That is why the page does not use `ListPage`.
- The first day says how long ago (`_lib/time-ago.ts`), counted from when the server drew the page, so that both sides write the same words. Later it is the date.
- The newest game that can be joined has the page's one gold button.
- An invite has the game's code only while the game can be joined.

## News about events

- `kind` decides the type. News about people has an `actor` and `event: null`; `event_changed` and `event_removed` have the opposite. Only a removal has no `id` and no `new`, so it has no link and no button.
- **A changed event comes as a new notification with a new ID**, and the unread one before it is gone. So `MarkRead`, which marks every ID up to the newest one shown, never marks a change that came after the page was loaded. The bell, its count and the actions work as they did before.
- `changed` says what to write. The page writes the time, the place and then the title, because the first two decide whether somebody can come. Below a new time or place stands what it was before, in the muted colour. With one change the heading says it: "has a new time", "has moved" or "has a new name". The API leaves out the street, the postcode, the state and the web address. When `place` changed but both places look the same, the row therefore says "The address has changed." or "The link to join has changed."
- Each time is shown in the zone that the event had at that moment. When an event moves between two places, `toldChanges` compares the clock times and not the moments: 18:00 in Leeds and 18:00 in Lagos is no new time, but 19:00 in Lagos is.
- The square has the colour of the event's topic. A removed event has no category, so its square is neutral. So is that of a changed event in a category without a topic, and therefore the calendar of a removed event is crossed out.
- The button is a line button. The gold one stays with game invites.
- The lines below the title use the text font, which has every letter, so they do not need `displayFontClass`.
