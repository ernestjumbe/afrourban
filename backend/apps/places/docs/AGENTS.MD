# Places

The standard list of towns, cities, countries and regions of the world. Search, events, Brand Spaces and quizzes all use it, so one place has one name on the site and is found by its other names too. See the [feature design](../../../../docs/features/site-search/design.md) and the [project orientation](../../../../docs/AGENTS.MD).

## Quick reference

- **Stack**: Django ORM, DRF, data from [GeoNames](https://www.geonames.org/) (CC BY 4.0; the site footer credits it).
- **Entrypoints**: `GET /api/v1/places/?search=` and `POST /api/v1/places/addresses/` (signed-in only), the commands `places_load` and `places_build_data`, and Django admin.
- **Patterns**: HackSoft layout, as in the [events app](../../events/docs/AGENTS.MD).

## Structure

- [names.py](../names.py): `normalize_place_name()`, the form in which all names are compared.
- [models.py](../models.py): `Region`, `Country`, `Place`, `PlaceName` and `PlaceDataset`.
- [selectors.py](../selectors.py): `places_resolve()` (typed text to towns and countries), `places_named()`, `place_search()`, `is_online()`, `region_codes_within()` (a region and everything inside it), and for addresses `address_search()`, `address_place_match()` and `place_nearest()`.
- [geoapify.py](../geoapify.py): address suggestions from Geoapify, with cache, daily limit and pause.
- [services.py](../services.py): `place_for_event()`, `place_get_active()` and `coordinates_validate()`, which raise API validation errors, and `regions_load()`.
- [admin.py](../admin.py): staff add places and names, and hide places.
- [management/commands](../management/commands/): `places_build_data` (developers only) and `places_load`.
- [data](../data/): the committed list, `country_names.json` with extra country names, and `regions.json` with the regions and their countries.
- [tests](../tests/): `factories.py` has `make_place()`, `make_country()` and `make_region()`; `data/` holds a small sample list.

## Documentation

- [Architecture](architecture.md): models, matching rules, address search and loading.
- [Setup](setup.md): load or refresh the list, add a missing town, and turn on address search.

## Key concepts

- `places_resolve()` is the only code that reads a place a member typed. Do not compare place names anywhere else.
- A region code always has at least three characters, so it never looks like a country code.
- "online" is not a place in the list. List selectors check `is_online()` first.
- Only `geoapify.py` knows Geoapify. Never log or report what somebody typed, an address or the key.
- Address search may be off at any time. Nothing may depend on it.
- Tests use the factories or the sample list, never the full list.
