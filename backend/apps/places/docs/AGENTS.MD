# Places

The standard list of towns, cities and countries. Search, events and businesses all use it, so one place has one name on the site and is found by its other names too. See the [feature design](../../../../docs/features/site-search/design.md) and the [project orientation](../../../../docs/AGENTS.MD).

## Quick reference

- **Stack**: Django ORM, DRF, data from [GeoNames](https://www.geonames.org/) (CC BY 4.0; the site footer credits it).
- **Entrypoints**: `GET /api/v1/places/?search=` (signed-in only), the commands `places_load` and `places_build_data`, and Django admin.
- **Patterns**: HackSoft layout, as in the [events app](../../events/docs/AGENTS.MD).

## Structure

- [names.py](../names.py): `normalize_place_name()`, the form in which all names are compared.
- [models.py](../models.py): `Country`, `Place`, `PlaceName` and `PlaceDataset`.
- [selectors.py](../selectors.py): `places_resolve()` (typed text to towns and countries), `places_named()`, `place_search()` and `is_online()`.
- [services.py](../services.py): `place_for_event()` and `place_get_active()`, which raise API validation errors.
- [admin.py](../admin.py): staff add places and names, and hide places.
- [management/commands](../management/commands/): `places_build_data` (developers only) and `places_load`.
- [data](../data/): the committed list, and `country_names.json` with extra country names.
- [tests](../tests/): `factories.py` has `make_place()` and `make_country()`; `data/` holds a small sample list.

## Documentation

- [Architecture](architecture.md): models, matching rules and loading.
- [Setup](setup.md): load or refresh the list, and add a missing town.

## Key concepts

- `places_resolve()` is the only code that reads a place a member typed. Do not compare place names anywhere else.
- "online" is not a place in the list. List selectors check `is_online()` first.
- Tests use the factories or the sample list, never the full list.
