"""Models for the standard list of place names."""

from __future__ import annotations

from typing import Any

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Length
from django.db.models.lookups import GreaterThanOrEqual

from apps.common.timezones import TIMEZONE_MAX_LENGTH
from apps.places.names import MAX_KEY_LENGTH, normalize_place_name


class Region(models.Model):
    """A part of the world, such as Africa or West Africa. Regions form a tree."""

    code = models.SlugField(
        primary_key=True,
        max_length=50,
        help_text="Like west-africa. Never two letters, as country codes are.",
    )
    name = models.CharField(max_length=100, help_text="Standard name.")
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="children",
        blank=True,
        null=True,
        help_text="The larger region it is part of. Empty for the largest ones.",
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            # Country codes have two letters, so one web address can hold either.
            models.CheckConstraint(
                condition=GreaterThanOrEqual(Length("code"), 3),
                name="places_region_code_min_length",
            ),
        ]

    def __str__(self) -> str:
        """Return the standard name."""

        return self.name


class Country(models.Model):
    """A country, with the one name the site shows for it."""

    code = models.CharField(
        primary_key=True, max_length=2, help_text="Two-letter ISO code, like GB."
    )
    code3 = models.CharField(
        max_length=3, blank=True, help_text="Three-letter ISO code, like GBR."
    )
    name = models.CharField(max_length=100, help_text="Standard name.")
    region = models.ForeignKey(
        Region,
        on_delete=models.SET_NULL,
        related_name="countries",
        blank=True,
        null=True,
        help_text="The smallest region it is in.",
    )

    class Meta:
        verbose_name_plural = "countries"
        ordering = ["name"]

    def __str__(self) -> str:
        """Return the standard name."""

        return self.name


class Place(models.Model):
    """A town or city, with the one name the site shows for it."""

    geoname_id = models.PositiveBigIntegerField(
        unique=True,
        blank=True,
        null=True,
        help_text="GeoNames id. Empty for places that staff added.",
    )
    name = models.CharField(max_length=100, help_text="Standard name.")
    region = models.CharField(
        max_length=100,
        blank=True,
        help_text="State or region, to tell apart places that share a name.",
    )
    country = models.ForeignKey(
        Country, on_delete=models.PROTECT, related_name="places"
    )
    population = models.PositiveBigIntegerField(
        default=0, help_text="Larger places are listed first."
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Clear this to hide the place from searches and new content.",
    )

    timezone = models.CharField(
        max_length=TIMEZONE_MAX_LENGTH,
        blank=True,
        default="",
        # The previous release adds places without it.
        db_default="",
        help_text="Like Africa/Lagos. Events here use it. Empty counts as UTC.",
    )
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )

    class Meta:
        ordering = ["name", "country_id", "region", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(latitude__isnull=True, longitude__isnull=True)
                | Q(latitude__isnull=False, longitude__isnull=False),
                name="places_place_both_coordinates",
            ),
        ]

    def __str__(self) -> str:
        """Return the name with what tells it apart."""

        return ", ".join(
            part for part in (self.name, self.region, self.country.name) if part
        )


class PlaceName(models.Model):
    """One name of a place or of a country. Every lookup reads this table."""

    place = models.ForeignKey(
        Place, on_delete=models.CASCADE, related_name="names", blank=True, null=True
    )
    country = models.ForeignKey(
        Country, on_delete=models.CASCADE, related_name="names", blank=True, null=True
    )
    name = models.CharField(max_length=MAX_KEY_LENGTH)
    key = models.CharField(
        max_length=255,
        db_index=True,
        editable=False,
        help_text="The name as lookups compare it. Set from the name on save.",
    )
    is_standard = models.BooleanField(default=False, editable=False)
    is_custom = models.BooleanField(
        default=True,
        editable=False,
        help_text="Added by staff. Loading a newer list never changes these.",
    )

    class Meta:
        ordering = ["-is_standard", "name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(place__isnull=False, country__isnull=True)
                | Q(place__isnull=True, country__isnull=False),
                name="places_name_of_place_or_country",
            ),
            # Staff may add a name that a newer list also has, so each source
            # keeps its own row.
            models.UniqueConstraint(
                fields=["place", "key", "is_custom"], name="places_name_place_key_uniq"
            ),
            models.UniqueConstraint(
                fields=["country", "key", "is_custom"],
                name="places_name_country_key_uniq",
            ),
        ]

    def __str__(self) -> str:
        """Return the name."""

        return self.name

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Keep the key in step with the name."""

        self.key = normalize_place_name(self.name)
        super().save(*args, **kwargs)


class PlaceDataset(models.Model):
    """Which version of the committed list is loaded. Holds one row."""

    version = models.CharField(max_length=32)
    loaded_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        """Return the loaded version."""

        return self.version
