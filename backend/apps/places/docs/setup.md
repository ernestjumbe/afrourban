# Places setup

## Load the list

```bash
poetry run python manage.py places_load
poetry run python manage.py events_set_local_days
```

The second command gives events the time zone of their town. Both run by themselves when the local backend container starts, in `seed_dev`, and in the release job of every deploy. It reads the file named in the `PLACES_DATA_FILE` setting. Tests use a small sample.

## Add a missing town or name

In Django admin, open **Places**:

- **Add place** for a missing town. Give a region when another place in that country has the same name. The time zone is required. After changing the time zone of a town, run `events_set_local_days`, or wait for the next release.
- Open a place or country and add a row under **Names added by staff** for another spelling.
- Clear **Is active** to hide a place. Content that already uses it keeps it.

A newer list does not change any of this.

## Refresh the list

1. Run `poetry run python manage.py places_build_data`. It downloads three files from `download.geonames.org` and rewrites `data/places.jsonl.gz`, with today's date as its version.
2. Look at the reported number of places. A large change needs a closer look. Compare the towns with the old file before you keep it, because newer GeoNames data can also remove towns.
3. Commit the file. The next release loads it.

To treat the districts of another city as part of that city, add it to `CITY_DISTRICTS` in [places_build_data.py](../management/commands/places_build_data.py) and rebuild. Add country names to [country_names.json](../data/country_names.json).

If you rebuild twice on one day, databases that loaded the first file skip the second, because the version is the same. Run this first in those databases: `PlaceDataset.objects.all().delete()`.

## Change a region

Edit [regions.json](../data/regions.json) and commit it. A larger region stands before the regions inside it, and each country is listed once. Every run of `places_load` applies the file, also when the places are up to date. Do not change a `code` that quizzes or shared links use: that adds a new region and leaves the old one without countries.

## Turn on address search

Without a key, `POST /api/v1/places/addresses/` answers `available: false`, and everything else works.

1. Create a key at [geoapify.com](https://www.geoapify.com/), in an account that belongs to AfroUrban. The free plan allowed 3,000 requests a day when this was written.
2. Locally, set `GEOAPIFY_API_KEY` in `infra/env/.env.local`, or in `backend/.env` without Docker. Production: see [deployment](../../../../infra/docs/deployment.md).
3. Optional: `GEOAPIFY_DAILY_LIMIT` (default 2800) is for everyone together.

Before production, the privacy page must name Geoapify (FR-42 in the [design](../../../../docs/features/address-search/design.md)).

Tests never call Geoapify. [conftest.py](../tests/conftest.py) takes the place of the network, and the sample answers in `tests/data/geoapify/` are written by hand from its documentation.

## Licence

GeoNames data is under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), which requires the credit in the site footer.
