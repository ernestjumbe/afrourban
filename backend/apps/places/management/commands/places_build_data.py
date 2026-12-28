"""Build the committed list of places from GeoNames. Run by a developer."""

from __future__ import annotations

import csv
import gzip
import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.request import urlopen

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.places.names import MAX_KEY_LENGTH, normalize_place_name

SOURCE = "https://download.geonames.org/export/dump/"
COUNTRY_NAMES_FILE = Path(__file__).resolve().parents[2] / "data" / "country_names.json"

# Parts of a town, and places that no longer exist.
DROPPED_FEATURE_CODES = {"PPLX", "PPLH", "PPLQ", "PPLW"}
# Countries that no longer exist but are still in the source.
DROPPED_COUNTRIES = {"AN", "CS"}

# GeoNames lists the parts of some cities as towns of their own. For each such city,
# drop every other place in its area, so people pick (and find) the city itself.
# To add a city, give its country, first-level code, second-level codes and GeoNames
# id. The codes are columns 9, 11 and 12 of the city's row in cities15000.txt.
CITY_DISTRICTS: tuple[tuple[str, str, frozenset[str], int], ...] = (
    ("GB", "ENG", frozenset({"GLA"}), 2643743),  # London
    ("US", "NY", frozenset({"005", "047", "061", "081", "085"}), 5128581),  # New York
)


def _is_city_district(row: list[str]) -> bool:
    """Tell whether the row is a part of one of the cities above."""

    return any(
        row[8] == country
        and row[10] == first
        and row[11] in second
        and int(row[0]) != city_id
        for country, first, second, city_id in CITY_DISTRICTS
    )


def _other_names(names: list[str], *, standard: str) -> list[str]:
    """Drop names that are too long, cannot match, or compare as equal."""

    seen = {normalize_place_name(standard)}
    kept = []
    for name in (name.strip() for name in names):
        key = normalize_place_name(name)
        if not key or key in seen or max(len(key), len(name)) > MAX_KEY_LENGTH:
            continue
        seen.add(key)
        kept.append(name)
    return kept


def build_records(
    *, cities: str, countries: str, regions: str, country_names: dict[str, list[str]]
) -> list[list[Any]]:
    """Turn the three GeoNames files into the records that `places_load` reads."""

    records: list[list[Any]] = []
    for line in countries.splitlines():
        if not line or line.startswith("#"):
            continue
        row = line.split("\t")
        code, code3, name = row[0], row[1], row[4]
        if code in DROPPED_COUNTRIES:
            continue
        names = _other_names([code, code3, *country_names.get(code, [])], standard=name)
        records.append(["country", code, code3, name, names])
    records.sort(key=lambda record: record[1])
    codes = {record[1] for record in records}

    region_names = {
        row[0]: row[1] for row in (line.split("\t") for line in regions.splitlines())
    }
    places: list[list[Any]] = []
    for row in csv.reader(io.StringIO(cities), delimiter="\t", quoting=csv.QUOTE_NONE):
        if (
            row[7] in DROPPED_FEATURE_CODES
            or row[8] not in codes
            or _is_city_district(row)
        ):
            continue
        name = row[1]
        places.append(
            [
                "place",
                int(row[0]),
                name,
                region_names.get(f"{row[8]}.{row[10]}", ""),
                row[8],
                int(row[14] or 0),
                row[17],
                float(row[4]),
                float(row[5]),
                _other_names([row[2], *row[3].split(",")], standard=name),
            ]
        )
    places.sort(key=lambda record: record[1])
    return records + places


def write_records(path: Path, *, version: str, records: list[list[Any]]) -> None:
    """Write the records so that the same input always gives the same file."""

    lines = [json.dumps({"version": version, "source": SOURCE})]
    lines += [
        json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        for record in records
    ]
    data = ("\n".join(lines) + "\n").encode()
    path.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))


class Command(BaseCommand):
    """Download GeoNames and write the file that `places_load` reads."""

    help = "Download GeoNames cities and countries and build the committed list."

    def handle(self, *args: Any, **options: Any) -> None:
        """Download, build and write."""

        with zipfile.ZipFile(io.BytesIO(self._download("cities15000.zip"))) as archive:
            cities = archive.read("cities15000.txt").decode()
        records = build_records(
            cities=cities,
            countries=self._download("countryInfo.txt").decode(),
            regions=self._download("admin1CodesASCII.txt").decode(),
            country_names=json.loads(COUNTRY_NAMES_FILE.read_text()),
        )
        path = Path(settings.PLACES_DATA_FILE)
        write_records(
            path, version=datetime.now(UTC).strftime("%Y-%m-%d"), records=records
        )
        self.stdout.write(
            f"Wrote {len(records)} countries and places to {path} "
            f"({path.stat().st_size / 1_000_000:.1f} MB)."
        )

    def _download(self, name: str) -> bytes:
        self.stdout.write(f"Downloading {name}")
        try:
            with urlopen(SOURCE + name, timeout=60) as response:  # noqa: S310
                return response.read()
        except OSError as exc:
            raise CommandError(f"Could not download {name}: {exc}") from exc
