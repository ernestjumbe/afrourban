# Places architecture

## Models

- `Country`: two-letter code (primary key), three-letter code, name.
- `Place`: GeoNames id (empty for places that staff added), name, region, country, population, `is_active`.
- `PlaceName`: one name of a place **or** a country. The standard name has a row too, so every lookup reads this one table through its indexed `key`.
- `PlaceDataset`: one row with the version of the list that is loaded.

`PlaceName.is_custom` marks names that staff added. A staff name and a loaded name with the same key can both exist.

## Matching

`normalize_place_name()` makes the key: lower case, no accents, and single spaces for punctuation. It runs in Python for stored and typed names, so SQLite and PostgreSQL agree. Letters such as "ø" are not accents and stay: "Kobenhavn" works because GeoNames lists it as another name.

`places_resolve()` follows these rules:

1. One part is a town, a country or both. Two parts are a town and its country.
2. The whole name must match.
3. A town's **standard name wins**. GeoNames also lists "Bristol" for three US towns, so other names count only when no place has the text as its standard name.
4. When the text names a country, other names of towns do not count: "USA" is not Yokkaichi in Japan. Two-letter codes are the exception, because "LA" can be Laos and Los Angeles.

`place_search()`, for the business form, lists whole-name matches first, then places whose standard name starts with the text, then the rest, each group from the largest. Without that, Bo in Sierra Leone would never make the top ten. Text after a comma narrows by country or region.

## The list

`places_build_data` keeps GeoNames cities with over 15,000 people, and capitals. It drops districts by feature code (`PPLX`, `PPLH`, `PPLQ`, `PPLW`). GeoNames lists some districts as towns, so `CITY_DISTRICTS` also drops everything inside Greater London and New York City except the city itself.

`places_load` runs in one transaction, so readers see the old list until the new one is complete. It matches on GeoNames id, replaces only the names that came from GeoNames, and marks missing places inactive. It never makes a place active again, because staff may have hidden it.

A full load takes about 15 seconds on a local PostgreSQL database (2026-12-25). When the version is already loaded, it stops at once.
