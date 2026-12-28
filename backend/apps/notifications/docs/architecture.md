# Notifications architecture

## Kinds

| Kind | Made by | Shown while |
| --- | --- | --- |
| `new_follower` | following a public member | the follow exists |
| `follow_request` | asking to follow a private member | the request waits |
| `request_accepted` | accepting, or opening a private profile | the follow exists |
| `quiz_invite` | the host of a game | the invite exists |
| `event_changed` | a new time, place or title of an event | the user's bookmark exists |
| `event_removed` | the deletion of an event that was not over | always, until it is deleted |

The first four are about people. All of them also need an actor whom the recipient can see: no block, and an account with a profile page. The rule for that is in the [members app](../../members/docs/architecture.md).

The last two are about events. They have no actor, which a check constraint requires, and the answer never says who made the change. They keep small copies of the event: `event_old`, as the person last knew it, and `event_new`. A removal keeps only the old title, times and time zone. Copies from before events had a time zone are sent as `UTC`. The API sends the venue, town and country, and never the street, postcode, state or web address: those are on the event itself.

## Key design decisions

1. **At most one in 24 hours** for the same recipient, actor and kind. Invites also compare the game, so each game tells once. The callers hold the locks of both profiles, so two requests at once cannot both create one.
2. **The state of an invite is worked out when it is read.** An old lobby is only closed when somebody opens it, so [apis.py](../apis.py) asks `game_is_expired`. The game code is sent only while the invite is `open`.
3. **Reading marks up to an ID.** The page sends the newest one it shows, so one that arrives meanwhile stays unread.
4. **Accounts without a profile page**, such as staff, get only news about events. They never get an error, because the bell is on every page.
5. **One unread row for each changed event.** `event_change_notify()` deletes the unread rows of the event and creates new ones, which keep each person's `event_old`. When that equals the new facts, no row is made (`event_facts_equal()`, which ignores the time zone), so a change that was undone leaves nothing. It never updates a row in place: reading marks up to an ID, so a changed row with its old ID would be marked as read before the person saw the change. The rule of 24 hours does not apply.
6. **News about a removal waits for the commit**, so that a deletion that fails tells nobody, and news that fails does not stop the deletion. The same deletion can also remove people who bookmarked the event, so users who are gone are left out.
7. **`events` may import this app, not the reverse.** The selector finds bookmarks through `user.event_bookmarks`.
8. Rows are deleted after 90 days, and with either account, the game or the event.
