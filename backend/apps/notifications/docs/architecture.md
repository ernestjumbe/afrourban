# Notifications architecture

## Kinds

| Kind | Made by | Shown while |
| --- | --- | --- |
| `new_follower` | following a public member | the follow exists |
| `follow_request` | asking to follow a private member | the request waits |
| `request_accepted` | accepting, or opening a private profile | the follow exists |
| `quiz_invite` | the host of a game | the invite exists |

All of them also need an actor whom the recipient can see: no block, and an account with a profile page. The rule for that is in the [members app](../../members/docs/architecture.md).

## Key design decisions

1. **At most one in 24 hours** for the same recipient, actor and kind. Invites also compare the game, so each game tells once. The callers hold the locks of both profiles, so two requests at once cannot both create one.
2. **The state of an invite is worked out when it is read.** An old lobby is only closed when somebody opens it, so [apis.py](../apis.py) asks `game_is_expired`. The game code is sent only while the invite is `open`.
3. **Reading marks up to an ID.** The page sends the newest one it shows, so one that arrives meanwhile stays unread.
4. **Accounts without a profile page** get an empty list and a count of 0, not an error, because the bell is on every page.
5. Rows are deleted after 90 days, and with either account or the game.
