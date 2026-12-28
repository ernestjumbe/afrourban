# Share previews

What apps show when someone shares a link: Open Graph and Twitter tags, and an image with a call to action.

## Add a page

1. Add an entry to [pages.ts](../../../lib/share/pages.ts): title, description, address and `action`, the words on the button. Its image is then at `/og/<key>.png`.
2. In the page: `export const metadata = pageMetadata('<key>')`. Pass `robots` and the like as the second argument.

A unit test fails for a page without them.

## How it works

- [metadata.ts](../../../lib/share/metadata.ts) builds the tags. A page's `openGraph` replaces its layout's, so each page gets the full set. Addresses never include the query: it can hold a token or a search.
- General images are drawn once, during the build ([route](../[card]/route.ts)).
- A quiz, event or Brand Space has its own image at `/og/quizzes/<id>.png` and so on. It uses only what the public API endpoints say, also for signed-in visitors, and can be cached for an hour. When Django does not answer, the general image is sent and not cached. An event's time is local to the event, as on its page.
- The [proxy](../../../proxy.ts) skips `/og/`, so the login and terms redirects never reach an image. Signed-out visitors, link previews included, are sent from `/account` and `/settings` to `/login`, so a shared link there shows the login preview.
- `htmlLimitedBots` in [next.config.ts](../../../../next.config.ts) keeps the tags in `<head>` for every reader.
- Prerendered pages take `SITE_URL` from the build (`SITE_URL` build argument in the [Dockerfile](../../../../Dockerfile)); the rest read it when they run.

## Fonts

`next/og` cannot read WOFF2, so `src/app/fonts/` also has TTF copies made by [build-share-fonts.py](../../../../scripts/build-share-fonts.py). `NotoSansEthiopic-700.ttf` covers Ethiopic letters, in bold; its source file is not in the repository, and the script says where to get it. For letters in none of them, such as Arabic, and for emoji, `next/og` asks Google Fonts or an emoji CDN from the server. Only the public words on the image are sent.

Players' names are not public. The script also writes `share-font-coverage.json`, the letters a name may have in the [story image](../../quizzes/games/docs/implementation.md#story-image) of a multiplayer quiz. Run it again when a font changes.
