# Search route orientation

`/search`: events, Brand Spaces, quizzes and people by word, place and date, for signed-in users.

## Quick reference

- Stack: Next.js server components, `next/form`, Zod.
- Entrypoints: [page.tsx](../page.tsx), [params.ts](../_lib/params.ts), [results.ts](../_lib/results.ts).
- Patterns: the address holds the whole search; no client state, and no request from the browser to Django.

## Structure

- `page.tsx`: chooses between the login prompt, the empty form, an error, all types, and one type.
- `_lib/params.ts`: reads the address, works out the days and which types can match, and builds links and Django requests. No I/O.
- `_lib/results.ts`: asks Django for results and for the places to suggest.
- `_components/`: `SearchForm`, `TypeFilter`, `ResultSections`, `PeopleRows`.

## Documentation

- [Implementation](implementation.md)
- [Design](../../../../../docs/features/site-search/design.md)
- [Places app](../../../../../backend/apps/places/docs/AGENTS.MD): how a place name is matched

## Key concepts

- An invalid value in the address counts as not set. Only reversed dates and an unknown place show an error.
- Place names are matched in Django, never here.
- The header dialog ([search-modal.tsx](../../../components/search-modal.tsx)) shares its fields with this page through [search-fields.tsx](../../../components/search-fields.tsx).
