# Design system

## The idea

AfroUrban is woven on two looms: African strip cloth and Scandinavian weave. Pages are built from flat blocks of colour set edge to edge, with thin seams where rows meet.

Each visual choice carries one meaning:

| What you see | What it means |
| --- | --- |
| Colour of a block | Its topic |
| Width of a block | How long it takes (for a quiz: short, medium or long), or how many days it lasts |
| Pattern on a block | It is a quiz (on the homepage and in mixed lists) |
| Bare threads | Nothing here yet |
| Gold button | The main thing to do on this page |

Do not use these for decoration. A block that is green because green looked good there breaks the system.

## Where it lives

| File | Holds |
| --- | --- |
| `frontend/src/app/styles/tokens.css` | Colours for both themes, spacing, font names |
| `frontend/src/app/styles/fonts.css` | Self-hosted font files |
| `frontend/src/app/styles/base.css` | Page defaults, focus outline, reduced motion |
| `frontend/src/app/styles/components.css` | Headings, buttons, panels, messages, topics, threads |
| `shell.css`, `home.css`, `list.css`, `detail.css`, `forms.css`, `account.css`, `legal.css`, `consent.css` | Styles for those parts |

The token names also work as Tailwind classes: `bg-surface`, `text-ink-muted`, `border-line`, `font-text`. Never write a hex colour in a component.

## Colour

| Token | Night | Day | Use |
| --- | --- | --- | --- |
| `--ground` | `#0e0e0e` | `#f3efe8` | Page |
| `--surface` | `#1c1916` | `#ffffff` | Panels |
| `--ink` | `#ffffff` | `#1a1a1a` | Text |
| `--ink-muted` | `#d6d2ca` | `#5a5145` | Secondary text |
| `--line` | `#3a352e` | `#cfc8bc` | Dividers |
| `--line-strong` | `#8a8378` | `#7a7368` | Field and button outlines |
| `--thread` | `#4a443b` | `#cfc8bc` | Bare threads |
| `--link` | `#f5a623` | `#8c351e` | Links, current menu item |
| `--error` | `#e07a55` | `#a8452a` | Errors, deleting |
| `--action` | `#d4a017` | same | The main button |

Topics are the same in both themes. Set one with a class and use `--topic` and `--on-topic`:

| Class | Colour | Topic |
| --- | --- | --- |
| `topic-music` | `#2c3f8f` | Music |
| `topic-food` | `#d4a017` | Food |
| `topic-style` | `#a8452a` | Art and style |
| `topic-history` | `#1f6b52` | History and community |

Food is gold, so text on it is dark. The other three take white text.

An item that is not clearly one of these gets `topic-none`, the panel colour. `frontend/src/lib/topics.ts` decides.

## Themes

Night is the default. The reader can switch to day, and the choice is kept in their browser. The theme is `data-theme="dark"` or `"light"` on `<html>`. Because every colour is a token, a component that uses tokens works in both. Check both before you finish.

## Type

- **Familjen Grotesk** (`font-display`) for headings, buttons, labels and menus.
- **Source Sans 3** (`font-text`) for running text.
- 16px is the smallest size. Reading text is 18 to 21px.
- Sentence case everywhere. No all-caps labels, no widely spaced letters.
- "Brand Space" and "Brand Spaces" are the name of a feature, so they always have both capitals, also inside a sentence. Never write "business" or "organization" for it.
- No small label above a heading. If the page needs it, make it a line below.

### Names with letters the headline font lacks

Familjen Grotesk has no ɔ ɛ ɖ ṣ ṅ ɓ ɗ and some others. A heading that holds text from people or from the CMS must go through `displayFontClass()` in `frontend/src/lib/display-font.ts`. It moves the whole heading to Source Sans 3, so a name is never set in two fonts.

```tsx
<h2 className={`heading ${displayFontClass(name)}`}>{name}</h2>
```

## Shape

- Square corners. The one exception is a person's photo, which is a circle.
- No shadows, gradients, blur or see-through panels.
- 3px (`--gap-weave`) between woven rows. No gap between blocks in a row.
- No pattern behind text or as a page background.

## Motion

Only in answer to something the person did. Nothing moves on its own. Reduced-motion settings are respected in `base.css`.

## Emails

Every email uses `backend/apps/emails/templates/emails/_base.html`.

- Same colours as the site, day by default and night where the email app supports it.
- Email apps have no CSS variables, so the hex values are written in that template. This is an exception to the "no hex colours" rule.
- Fonts: Familjen Grotesk and Source Sans 3 by name, then Helvetica Neue and Arial. No web fonts are loaded.
- One flat panel, square corners, one gold button. No topic colours or patterns.

## Share images

The picture shown with a shared link, 1200 by 630, drawn by `frontend/src/app/og/_lib/ShareCard.tsx`.

- Always the night theme: logo, headline, one line, and one button with the call to action.
- A story image (1080 by 1920, `StoryCard`) has the topic's pattern at the top 270 and bottom 380 pixels, where apps put their own buttons, and all text between them on the topic colour. It must make sense to someone who was not there: what happened ("Leo won our quiz"), which quiz, labelled columns, a filled row for the winner, and the quiz's own address, because a picture cannot be tapped.
- A page of the site has the four topics along the bottom. A quiz or event fills the image with its topic. A Brand Space has its pattern at the edge.
- There is no stylesheet here, so the hex values are in `frontend/src/app/og/_lib/palette.ts`, the second exception to the "no hex colours" rule. A test compares them with the tokens.

## Accessibility

- Text contrast is at least 4.5:1 in both themes. The tokens above were measured.
- Colour is never the only sign: topic, state and errors are also written out.
- Focus is a 3px outline in `--ink`. Do not remove it.
- Anything you can press is at least 44px high.

## Words

- Plain words and short sentences. A button says what happens: "Save profile", not "Submit".
- No made-up content. If a section is empty, say so.
- No control that does nothing. Leave it out until it works.
