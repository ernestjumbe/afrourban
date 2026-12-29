# Search implementation

## Address

`/search?q=&place=&date=&from=&to=&type=&page=`

| Value | Meaning |
|---|---|
| `q` | Words, up to 100 characters |
| `place` | Town, city or country as typed, or `online`; up to 200 characters |
| `date` | `today`, `weekend`, `7-days`, `30-days` or `custom` |
| `from`, `to` | `YYYY-MM-DD`, only with `custom`; one of them is enough |
| `type` | `events`, `brand-spaces`, `quizzes` or `people`; empty means all |
| `page` | Only used when one type is shown |

`searchHref()` builds every link. It drops empty values and goes back to page 1 unless a page is given. A type alone is not a search.

## Which types can match

A date leaves only events. A place leaves events and Brand Spaces: quizzes have countries and regions, but not towns, so their places are filters on [`/quizzes`](../../docs/architecture.md#quiz-filters). Words also find quizzes by the names of their countries and regions. People need a word of at least 2 letters, because Django finds nobody with less. The line under the title says why the others are missing. When only one type can match, it is shown in full and there is no type filter.

## What the page says

- `TYPE_NAMES` in `_lib/params.ts` has the words of each type: `heading`, and `inSentence` for use in a sentence. Never change their case in code, because "Brand Space" is a name.
- The title is the search in words (`describeSearch()`), such as "Events and Brand Spaces in Ghana". Without a search it is "Search".
- With no results, the line under the title says so once and suggests what to change. Types with no results are left out of the filter, except the chosen one.
- Rows leave out the country when the search is for that country (`_lib/places.ts`). A search for a town keeps it, because "London" alone does not say which one.
- On a phone, the form above results is one "Change search" button ([`CollapsibleForm`](../../../components/collapsible-form.tsx), shared with `/quizzes`). It stays open when there is an error or nothing is found, and when JavaScript is off.

## Requests

- All types: 4 items of each. One type: 20 items of it, and 1 of each other type, only for its count.
- Results and the two place lists for suggestions are requested at the same time. When the suggestions fail, the search still works.
- An event matches on the days where it takes place. The shortcuts start from the day in UTC, because the server does not know the reader's time zone. "This weekend" is Saturday and Sunday, or only Sunday on a Sunday.
- Django answers an unknown place with a `place` field error. The page shows it once beside the form, with no results.
- People are matched by the start of their username or of a word in their name, never by email. Those you follow come first.
- One type that fails shows its error in its own section; the others stay.

## Header dialog

`SearchModal` shares the fields. On `/search` it starts with the search in the address. It asks for place suggestions with the `suggestPlaces` server action, which returns none to signed-out visitors.

## Login

Signed-out visitors get `ListSignIn` with the full address. When a session ends while a page loads, `currentPathname()` in [access-token.ts](../../../lib/api/access-token.ts) adds the query string from the `x-afrourban-search` header that the [proxy](../../../proxy.ts) sets.

## Styles

`styles/search.css` has the form and `styles/search-results.css` the type filter and sections. With `:has()`, the from and to fields show only for "Choose dates", side by side, and "Days are local to each event." only when a date is set.

## Tests

`tests/unit/search/` covers the address, dates, requests and every page state. `tests/e2e/homepage.spec.ts` covers the dialog without Django; `tests/e2e/search.spec.ts` needs `E2E_DJANGO_MANAGE`.
