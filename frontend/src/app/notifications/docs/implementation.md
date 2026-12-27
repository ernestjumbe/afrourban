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
