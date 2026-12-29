# Places architecture

## Models

- `Region`: a code such as `west-africa` (primary key, at least three characters), a name, and the larger region it is part of.
- `Country`: two-letter code (primary key), three-letter code, name, and its smallest `region`.
- `Place`: GeoNames id (empty for places that staff added), name, region, country, population, `is_active`, `timezone` (an IANA name such as `Africa/Lagos`; empty means that it is not known) and `latitude` and `longitude` (both or neither).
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

`place_search()`, for the Brand Space form, lists whole-name matches first, then places whose standard name starts with the text, then the rest, each group from the largest. Without that, Bo in Sierra Leone would never make the top ten. Text after a comma narrows by country or region.

## Regions

[regions.json](../data/regions.json) holds two levels: Africa, The Americas, Antarctica, Asia, Europe and Oceania, and the regions inside them. The groups follow the [United Nations M49 list](https://unstats.un.org/unsd/methodology/m49/), with everyday names ("Central Africa" for "Middle Africa"). Three things are ours: Taiwan is in East Asia, Kosovo is in Southern Europe, and Antarctica is a region of its own. A test checks that every country in the list has exactly one region.

`regions_load()` adds and updates regions and links the countries that are in the database. It never deletes a region, because quizzes may use it. `Place.region` is something else: the state or province of a town, as text.

## Address search

`POST /api/v1/places/addresses/` turns typed text into at most five addresses. It runs in three steps:

1. [geoapify.py](../geoapify.py) asks Geoapify. No other code knows that service. It keeps streets, buildings and named venues, because the town field covers towns.
2. `address_place_match()` finds the town in our list, always inside the country of the address: the one town with that name; the closest when several have it; otherwise the closest town within 50 km, and only then is `place_is_nearest` true. A town across a border never counts.
3. `address_label()` writes the line to choose from, with the real town, also when only a nearby one is in the list.

`place_nearest()` narrows by a box in the database and measures in Python, so SQLite and PostgreSQL agree. The box continues across longitude 180 and covers every longitude at a pole.

Search is an extra: people can always enter an address by hand. So every failure is one `AddressSearchUnavailable`, and the endpoint answers 200 with `available: false`:

| Situation | What happens |
| --- | --- |
| No `GEOAPIFY_API_KEY` | No request is made. |
| The same text within 24 hours | Answered from the cache, also when nothing was found. Failures are not kept. |
| 401 or 429 from Geoapify | No requests for 5 minutes. Saved answers still work. |
| Over `GEOAPIFY_DAILY_LIMIT` requests in a UTC day | No requests until the next day. Each request counts before it is made, also when it fails. |
| Timeout (3 seconds to connect, 6 to answer: real answers took up to 4), redirect, other status, unreadable answer | This search fails. It is not tried again. |

Each person can search 30 times a minute.

**Privacy.** What people type can be where they live. Geoapify gets the text and nothing about the person. The endpoint is a `POST`, because access logs keep web addresses. Cache keys are hashes. Logs say only what kind of failure it was, and its status. [sentry.py](../../../config/sentry.py) removes the text from reports and traces. The key is only in a header, and redirects are not followed, so no other host can get it.

`coordinates_validate()` in [services.py](../services.py) checks the coordinates that events and Brand Spaces save. They come from a browser, so they are only good for a map link.

## The list

`places_build_data` keeps GeoNames cities with over 15,000 people, and capitals. It drops districts by feature code (`PPLX`, `PPLH`, `PPLQ`, `PPLW`). GeoNames lists some districts as towns, so `CITY_DISTRICTS` also drops everything inside Greater London and New York City except the city itself.

The file is gzipped JSON lines. After a header with the version, a town is `["place", geonames_id, name, region, country, population, timezone, latitude, longitude, names]`. A town that staff add must have a time zone, and has no coordinates.

Python has to know every time zone in the list ([timezones.py](../../common/timezones.py)); a test checks that. Events copy the time zone of their town, so [events_set_local_days](../../events/management/commands/events_set_local_days.py) must run after every load.

`places_load` runs in one transaction, so readers see the old list until the new one is complete. It matches on GeoNames id, replaces only the names that came from GeoNames, and marks missing places inactive. It never makes a place active again, because staff may have hidden it.

A full load takes about 15 seconds on a local PostgreSQL database (2026-12-25). When the version is already loaded, it only loads the regions, which have no version of their own.
