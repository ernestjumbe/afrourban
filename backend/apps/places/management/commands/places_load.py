"""Load the committed list of places into the database (idempotent)."""

from __future__ import annotations

import gzip
import json
from collections.abc import Iterator
from itertools import batched
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.places.models import Country, Place, PlaceDataset, PlaceName
from apps.places.names import normalize_place_name
from apps.places.services import regions_load

BATCH_SIZE = 5000


class Command(BaseCommand):
    """Match on GeoNames ids and leave everything that staff added alone."""

    help = "Load the standard place names. Does nothing when they are up to date."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        """Load the file named in ``PLACES_DATA_FILE``."""

        with gzip.open(settings.PLACES_DATA_FILE, "rt", encoding="utf-8") as file:
            version = json.loads(next(file))["version"]
            if PlaceDataset.objects.filter(version=version).exists():
                # Regions have no version, and older databases have none yet.
                regions_load()
                self.stdout.write(f"Places are up to date ({version}).")
                return
            records = [json.loads(line) for line in file]

        countries = [record[1:] for record in records if record[0] == "country"]
        places = [record[1:] for record in records if record[0] == "place"]

        Country.objects.bulk_create(
            [
                Country(code=code, code3=code3, name=name)
                for code, code3, name, _ in countries
            ],
            update_conflicts=True,
            unique_fields=["code"],
            update_fields=["code3", "name"],
        )
        # `is_active` is not updated: staff may have hidden a place.
        Place.objects.bulk_create(
            [
                Place(
                    geoname_id=geoname_id,
                    name=name,
                    region=region,
                    country_id=country,
                    population=population,
                    timezone=timezone,
                    latitude=latitude,
                    longitude=longitude,
                )
                for (
                    geoname_id,
                    name,
                    region,
                    country,
                    population,
                    timezone,
                    latitude,
                    longitude,
                    _,
                ) in places
            ],
            batch_size=BATCH_SIZE,
            update_conflicts=True,
            unique_fields=["geoname_id"],
            update_fields=[
                "name",
                "region",
                "country",
                "population",
                "timezone",
                "latitude",
                "longitude",
            ],
        )

        ids = dict(
            Place.objects.filter(geoname_id__isnull=False).values_list(
                "geoname_id", "pk"
            )
        )
        removed = ids.keys() - {place[0] for place in places}
        for batch in batched(sorted(removed), BATCH_SIZE):
            Place.objects.filter(geoname_id__in=batch).update(is_active=False)

        PlaceName.objects.filter(is_custom=False).delete()
        names = self._names(countries, places, ids)
        for name_batch in batched(names, BATCH_SIZE):
            PlaceName.objects.bulk_create(name_batch)

        PlaceDataset.objects.all().delete()
        PlaceDataset.objects.create(version=version)
        regions_load()
        self.stdout.write(
            f"Loaded {len(places)} places in {len(countries)} countries ({version}); "
            f"{len(removed)} are no longer in the list."
        )

    @staticmethod
    def _names(
        countries: list[list[Any]], places: list[list[Any]], ids: dict[int, int]
    ) -> Iterator[PlaceName]:
        """Yield the standard name and the other names of everything loaded."""

        def rows(
            standard: str, others: list[str], **owner: int | str
        ) -> Iterator[PlaceName]:
            for name in [standard, *others]:
                yield PlaceName(
                    name=name,
                    key=normalize_place_name(name),
                    is_standard=name is standard,
                    is_custom=False,
                    **owner,
                )

        for code, _, name, others in countries:
            yield from rows(name, others, country_id=code)
        for geoname_id, name, *_, others in places:
            yield from rows(name, others, place_id=ids[geoname_id])
