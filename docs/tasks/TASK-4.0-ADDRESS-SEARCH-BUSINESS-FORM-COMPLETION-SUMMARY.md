# Task 4.0: address search on the business form

**Feature:** [address search, event form and local times](../features/address-search/design.md) · **Completed:** 2026-12-28 · **Branch:** `feat/address-search`

## What was built

- The business form has "Find the address". Choosing a suggestion fills in street, postcode, town and coordinates. Every field can still be edited.
- The address box is now "Street and number" and "Postcode (optional)".
- Without a key the form says that search is not available, and works by hand.
- Map links of events and businesses open the exact point when it is known.
- The footer credits OpenStreetMap. The field credits Geoapify and OpenStreetMap.
- `AddressPicker` can already show "Used before". Phase 5 uses that for events.

## 4.7: the check with a real key

Done after phase 6, with public places in 13 countries, among them Ghana, Nigeria, South Africa, Kenya, Hong Kong, Brazil, Japan and the United Arab Emirates.

- **Towns:** a sensible town of our list was found for every address looked at. Lacock, a village, got Melksham with "We picked the nearest town in our list."
- **Without postcodes:** Lagos and Hong Kong worked.
- **Venues by name:** O2 Academy Brixton, Freedom Park in Lagos and the National Theatre in Accra were found.
- **In both forms:** an address was found, chosen and saved. The browser asked only our own site. Neither the text nor the key was in a log.

Corrected because real answers differed:

1. **The time limit is 6 seconds, not 3.** Of 23 answers, two took longer than 3 seconds, and the slowest took 4.
2. **The house number could stand on the wrong side** when the street has a comma ("1 Hospital Road, Broad Street") or the district has the name of the street ("Marechal Hermes 12, Marechal Hermes"). The first place where both stand together now counts.
3. **Six real answers** are in the samples, in `real.json`.

## Decisions made while building

These go into design.md in task 6.5.

1. **A single suggestion is not marked by itself**, as a single town is. Tab would otherwise replace the address fields with something nobody chose.
2. **Enter in the search field never sends the form**, also when the list is closed. People press Enter to search.
3. **The credits stand between the field and its list**, so that they can be read while suggestions show.
4. **"Not available" stays after leaving the field**, because it says what to do next. The town field's messages now stay too.
5. **A building without a street puts its name in the street field.** A business has no venue field.
6. **Choosing a town by hand clears the coordinates, also when the town was still empty.** The map link then searches for the address text.
7. **An address names its town only when the town stands on its own**, as in "1 High Street, Leeds" or "LS1 4AP Leeds". "12 Leeds Road" used to hide the town.
8. **An event's address leaves out a state or country that repeats the town**, as with Singapore.
9. **`is_mine` is optional in `EventSchema`** until Django sends it in Phase 5.

## Key files

- `frontend/src/components/address/`: `use-combobox.ts`, `AddressPicker.tsx`, `PlacePicker.tsx`, `schemas.ts`, `actions.ts`
- `frontend/src/app/account/organizations/`: `_components/OrganizationForm.tsx`, `_lib/schemas.ts`, `actions.ts`
- `frontend/src/app/events/_lib/schemas.ts` (`eventAddress`, `mapUrl`)

## Checks

- 953 unit tests passed. `eslint`, `tsc` and `next build` clean.
- Browser tests without Django, as in CI: 44 passed, 12 skipped.
- Browser tests with a separate Django and PostgreSQL 17, without a key: businesses, search, profile, saved events, event news and members passed.
- In Chromium with the hand-written sample answers: an address found, chosen and saved with only the keyboard, then shown on the business page. Looked at in both themes and at phone width, with and without search.
- The browser sent requests only to our own site. The typed text was not in Django's log.

## Known limits

- Geoapify does not find everything. "Sunset Boulevard 8000 Los Angeles" gave no address, and "Hauptstraße 5 Oberammergau" gave that street in other towns nearby. People can then enter the address by hand.
- Without a town, a short text such as "12 Mare" gives addresses anywhere in the world. People have to type the town too.
- Two suggestions can look the same: Soweto has several streets called Vilakazi Street with one postcode. The label does not have the district.
- "We picked the nearest town" also shows for a few London addresses, where Geoapify says "Greater London". The town is right.

- Lists get only the whole address from Django, so there the postcode stands before the town.
- An old address of more than 200 characters is cut when its owner opens the form and saves.
- In development, Next.js prints the arguments of server actions, so typed addresses show in the terminal of `next dev`. It does not in production.
