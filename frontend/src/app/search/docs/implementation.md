# Search implementation

## Address

`/search?q=&place=&date=&from=&to=&type=&page=`

| Value | Meaning |
|---|---|
| `q` | Words, up to 100 characters |
| `place` | Town, city or country as typed, or `online`; up to 200 characters |
| `date` | `today`, `weekend`, `7-days`, `30-days` or `custom` |
| `from`, `to` | `YYYY-MM-DD`, only with `custom`; one of them is enough |
| `type` | `events`, `businesses` or `quizzes`; empty means all |
| `page` | Only used when one type is shown |

`searchHref()` builds every link. It drops empty values and goes back to page 1 unless a page is given. A type alone is not a search.

## Which types can match

A date leaves only events. A place leaves events and businesses. The page says why the others are missing. When only one type can match, it is shown in full and there is no type filter.

## Requests

- All types: 4 items of each. One type: 20 items of it, and 1 of each other type, only for its count.
- Results and the two place lists for suggestions are requested at the same time. When the suggestions fail, the search still works.
- Days are in UTC, like the event pages. "This weekend" is Saturday and Sunday, or only Sunday on a Sunday.
- Django answers an unknown place with a `place` field error. The page shows it once beside the form, with no results.
- One type that fails shows its error in its own section; the others stay.

## Login

Signed-out visitors get `ListSignIn` with the full address. When a session ends while a page loads, `currentPathname()` in [access-token.ts](../../../lib/api/access-token.ts) adds the query string from the `x-afrourban-search` header that the [proxy](../../../proxy.ts) sets.

## Styles

`styles/search.css` has the form and `styles/search-results.css` the type filter and sections. The from and to fields show only for "Choose dates", with `:has()`.

## Tests

`tests/unit/search/` covers the address, dates, requests and every page state. `tests/e2e/homepage.spec.ts` covers the dialog without Django; `tests/e2e/search.spec.ts` needs `E2E_DJANGO_MANAGE`.
