"""Address suggestions from Geoapify. The only code that knows this service.

What people type and the addresses they get are private. Do not log them, and keep
this module in ``_PRIVATE_MODULES`` of ``config/sentry.py``.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

import requests
import structlog
from django.conf import settings
from django.core.cache import cache

logger = structlog.get_logger(__name__)

AUTOCOMPLETE_URL = "https://api-eu.geoapify.com/v1/geocode/autocomplete"
# To connect, and to answer. Real answers took up to 4 seconds on 2026-12-28.
TIMEOUT_SECONDS = (3, 6)
# More than are shown, because unsuitable ones are left out. The price is the same.
REQUESTED_RESULTS = 10
MAX_RESULTS = 5
# Without towns, regions and countries: the town field finds those.
RESULT_TYPES = frozenset({"amenity", "building", "street"})

# Change the number when the fields of an address change: two releases can share a cache.
ANSWER_KEY = "places:geoapify:answer:1:"
ANSWER_SECONDS = 24 * 60 * 60
PAUSED_KEY = "places:geoapify:paused"
PAUSE_SECONDS = 5 * 60
COUNT_KEY = "places:geoapify:requests:"
COUNT_SECONDS = 2 * 24 * 60 * 60

# As many characters as events can store.
MAX_LENGTH = 200
STATE_MAX_LENGTH = 100
POSTCODE_MAX_LENGTH = 32


class AddressSearchUnavailable(Exception):
    """No suggestions can be given now. Never holds the reason or what was typed."""


@dataclass(frozen=True)
class GeoapifyAddress:
    """One suggested address. The country is a two-letter code in capitals."""

    venue: str | None
    street: str | None
    postcode: str | None
    city: str | None
    state: str | None
    country_code: str
    latitude: float
    longitude: float


def address_autocomplete(*, text: str) -> list[GeoapifyAddress]:
    """Return at most 5 addresses for what a person has typed so far.

    Raises ``AddressSearchUnavailable`` without a key, after too many requests today,
    and when Geoapify does not give a usable answer.
    """

    if not settings.GEOAPIFY_API_KEY:
        raise AddressSearchUnavailable

    text = " ".join(text.split())
    answer_key = ANSWER_KEY + hashlib.sha256(text.lower().encode()).hexdigest()
    saved = cache.get(answer_key)
    if saved is not None:
        return [GeoapifyAddress(**address) for address in saved]

    if cache.get(PAUSED_KEY):
        raise AddressSearchUnavailable
    _count_request()

    results = _request(text)
    addresses = [
        address for result in results if (address := _read(result)) is not None
    ][:MAX_RESULTS]
    cache.set(answer_key, [asdict(address) for address in addresses], ANSWER_SECONDS)
    return addresses


def _count_request() -> None:
    """Count one request before it is made, so that two at once cannot both pass."""

    key = f"{COUNT_KEY}{datetime.now(UTC).date().isoformat()}"
    cache.add(key, 0, COUNT_SECONDS)
    if cache.incr(key) > settings.GEOAPIFY_DAILY_LIMIT:
        logger.warning("geoapify_unavailable", kind="daily_limit")
        raise AddressSearchUnavailable


def _request(text: str) -> list[Any]:
    """Ask Geoapify. The text is the only thing it learns."""

    kind, status = "", None
    try:
        response = requests.get(
            AUTOCOMPLETE_URL,
            params={
                "text": text,
                "format": "json",
                "lang": "en",
                "limit": str(REQUESTED_RESULTS),
            },
            # Not in the address, which can end up in logs.
            headers={"x-api-key": settings.GEOAPIFY_API_KEY},
            timeout=TIMEOUT_SECONDS,
            # Another host must not get the key.
            allow_redirects=False,
        )
        status = response.status_code
        if status == 200:
            answer = response.json()
            if isinstance(answer, dict) and isinstance(answer.get("results"), list):
                return answer["results"]
            kind = "unreadable"
        else:
            kind = "refused"
    except requests.Timeout:
        kind = "timeout"
    except (requests.RequestException, ValueError):
        # Its text holds the whole address, with what was typed. An answer that is
        # not JSON also ends here.
        kind = "failed" if status is None else "unreadable"

    if status in (401, 429):
        cache.set(PAUSED_KEY, True, PAUSE_SECONDS)
    logger.warning("geoapify_unavailable", kind=kind, status=status)
    # Out of the `except`, so that the first error does not come along.
    raise AddressSearchUnavailable


def _read(result: Any) -> GeoapifyAddress | None:
    """Turn one result into an address, or ``None`` when it is not useful."""

    if not isinstance(result, dict) or result.get("result_type") not in RESULT_TYPES:
        return None

    country_code = _text(result, "country_code", 2)
    latitude = _number(result, "lat", 90)
    longitude = _number(result, "lon", 180)
    if country_code is None or latitude is None or longitude is None:
        return None

    # The name of a building or street only repeats its address.
    is_venue = result["result_type"] == "amenity"
    venue = _text(result, "name", MAX_LENGTH) if is_venue else None
    street = _street(result)
    if venue is None and street is None:
        return None

    return GeoapifyAddress(
        venue=venue,
        street=street,
        postcode=_text(result, "postcode", POSTCODE_MAX_LENGTH),
        city=_text(result, "city", MAX_LENGTH),
        state=_text(result, "state", STATE_MAX_LENGTH),
        country_code=country_code.upper(),
        latitude=latitude,
        longitude=longitude,
    )


def _street(result: dict[str, Any]) -> str | None:
    """Put the house number where the country puts it: "12 Mare Street", "Istedgade 12"."""

    street = _text(result, "street", MAX_LENGTH)
    number = _text(result, "housenumber", MAX_LENGTH)
    if street is None or number is None:
        return street

    # What comes first decides, because a district or postcode can repeat either one:
    # "Marechal Hermes 12, Marechal Hermes". Some countries write a comma between
    # them: "Calle Mayor, 12".
    formatted = str(result.get("formatted") or "")
    before = _position(formatted, number, street)
    after = _position(formatted, street, number)
    is_number_first = before is not None and (after is None or before < after)
    joined = f"{number} {street}" if is_number_first else f"{street} {number}"
    return joined if len(joined) <= MAX_LENGTH else street


def _position(text: str, first: str, second: str) -> int | None:
    """Return where the two stand together as whole words, or ``None``."""

    pattern = rf"(?<!\w){re.escape(first)},? {re.escape(second)}(?!\w)"
    match = re.search(pattern, text)
    return match.start() if match else None


def _text(result: dict[str, Any], key: str, max_length: int) -> str | None:
    """Return a text field, or ``None`` when it is missing or too long to store."""

    value = result.get(key)
    value = value.strip() if isinstance(value, str) else ""
    return value if 0 < len(value) <= max_length else None


def _number(result: dict[str, Any], key: str, limit: int) -> float | None:
    """Return a coordinate, or ``None`` when it is missing or cannot be right."""

    value = result.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    # About 10 cm, as exact as it is stored. NaN is not within the limit either.
    return round(float(value), 6) if abs(value) <= limit else None
