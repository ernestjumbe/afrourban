# How a game page works

## Syncing

[GameSyncer](../_lib/game-syncer.ts) asks for the state every 2 seconds in the lobby and every 1.5 seconds during play, once more just after a phase ends, and at once when the tab becomes visible. It stops when the game is over.

- **One queue.** Syncs and actions wait for each other. Django's refresh tokens work once and production has two frontend copies, so two requests at once can sign a player out. For the same reason the story image loads only after the reviewed answers.
- **`run()` and `load()`.** `run()` is for actions that answer with a game state. `load()` puts any other request in the same queue and returns its answer. It also works after the game, when the syncs have stopped.
- **Lost.** `401`, `403`, `404`, `409` and redirects (login, new Terms) mean that this page no longer fits, so it reloads and the server decides what to show.
- **Failed.** Anything else keeps the last state, shows "Reconnecting…" and retries after 2, 4 and then every 8 seconds.
- It is a route handler, because Next.js runs server actions one after another and may refresh the page after each.

## Clocks

Django sends the milliseconds left, not a time, so a wrong clock on a device does not matter. `endsAt` keeps the earliest estimate for a phase, because every answer took some time to arrive. The next question starts by itself, unlike in a solo quiz.

## Focus and announcements

The question's heading takes the focus when it opens, and the result's heading when the game ends. Other players never move the focus, and never close the larger view of a question's image; the next question does. Joins, waiting, closing and "10 seconds left" are polite live regions.

## Reviewed answers

They come from the server only after the end. `GameRoom` refreshes the page once, and the page then passes [GameReview](../_components/GameReview.tsx) in.

## Inviting and following

- `InviteFollowers` asks for nothing until the host opens it, and searches when the form is sent, not on each key. Opening it again loads the list again. It is gone when the game is full. It stands below the start button, so that its list never pushes that button away. On a phone the players' strips are further down, so a line at the start button names who is here.
- Django decides who can be invited and says why not. An invite holds no place: it leads to the normal join page.
- `FollowPlayers` waits for the reviewed answers, like the story image. It shows the others who have a page, and nothing when the player follows them all. `member` in the results is optional, because an older API does not send it.

## Story image

[StoryCard](../../../og/_lib/StoryCard.tsx) is drawn by `next/og`, but served from the game's own address: only players who finished get it, and it is never cached. [story-words](../_lib/story-words.ts) writes the headline: `Leo won our quiz`, or `Our quiz results` when the first place is shared, nobody got one right, or the name is missing or longer than 12 characters. Text stays out of the top 270 and bottom 380 pixels.

`next/og` sends letters that our fonts lack, and emoji, to Google Fonts or an emoji CDN. [storyName](../_lib/story-name.ts) therefore removes emoji and turns a name with any other uncovered letter into `Player` and the seat number. The covered letters are in `src/app/fonts/share-font-coverage.json`, written by `scripts/build-share-fonts.py`. They are Latin (Source Sans 3) and Ethiopic (Noto Sans Ethiopic), so Amharic and Tigrinya names are drawn and Arabic ones are not. Letters with two marks, such as ọ̀, are drawn with the second mark slightly to the right.

[StoryShare](../_components/StoryShare.tsx) loads the file before anyone presses "Share image", because browsers open the share sheet only right after a press.
