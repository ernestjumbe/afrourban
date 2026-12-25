# Places setup

## Load the list

```bash
poetry run python manage.py places_load
```

This runs by itself when the local backend container starts, in `seed_dev`, and in the release job of every deploy. It reads the file named in the `PLACES_DATA_FILE` setting. Tests use a small sample.

## Add a missing town or name

In Django admin, open **Places**:

- **Add place** for a missing town. Give a region when another place in that country has the same name.
- Open a place or country and add a row under **Names added by staff** for another spelling.
- Clear **Is active** to hide a place. Content that already uses it keeps it.

A newer list does not change any of this.

## Refresh the list

1. Run `poetry run python manage.py places_build_data`. It downloads three files from `download.geonames.org` and rewrites `data/places.jsonl.gz`, with today's date as its version.
2. Look at the reported number of places. A large change needs a closer look.
3. Commit the file. The next release loads it.

To treat the districts of another city as part of that city, add it to `CITY_DISTRICTS` in [places_build_data.py](../management/commands/places_build_data.py) and rebuild. Add country names to [country_names.json](../data/country_names.json).

If you rebuild twice on one day, databases that loaded the first file skip the second, because the version is the same. Run this first in those databases: `PlaceDataset.objects.all().delete()`.

## Licence

GeoNames data is under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), which requires the credit in the site footer.
