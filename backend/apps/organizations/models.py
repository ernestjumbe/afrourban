"""Models for organization entities."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from django.db.models.functions import Lower


class OrganizationType(models.TextChoices):
    """Supported organization classifications."""

    RESTAURANT = "restaurant", "Restaurant"
    BARBER = "barber", "Barber"
    HAIR_SALON = "hair_salon", "Hair Salon"
    BAR = "bar", "Bar"
    NIGHT_CLUB = "night_club", "Night Club"
    EVENT_ORGANIZER = "event_organizer", "Event Organizer"
    DANCE_CREW = "dance_crew", "Dance Crew"
    ONLINE_COMMUNITY = "online_community", "Online Community"
    RETAIL_STORE = "retail_store", "Retail Store"
    OTHER = "other", "Other"


class OrganizationKind(models.TextChoices):
    """Groups of organization types that people browse together. Not stored."""

    FOOD_DRINK = "food_drink", "Food and drink"
    HAIR_STYLE = "hair_style", "Hair and style"
    MUSIC = "music", "Music"
    COMMUNITY = "community", "Community"
    SHOPS = "shops", "Shops"
    OTHER = "other", "Other kinds"


# Every type belongs to exactly one kind. The frontend mirrors this in
# `frontend/src/lib/topics.ts`.
ORGANIZATION_KIND_TYPES: dict[str, tuple[str, ...]] = {
    str(OrganizationKind.FOOD_DRINK): (
        str(OrganizationType.RESTAURANT),
        str(OrganizationType.BAR),
    ),
    str(OrganizationKind.HAIR_STYLE): (
        str(OrganizationType.BARBER),
        str(OrganizationType.HAIR_SALON),
    ),
    str(OrganizationKind.MUSIC): (
        str(OrganizationType.NIGHT_CLUB),
        str(OrganizationType.EVENT_ORGANIZER),
        str(OrganizationType.DANCE_CREW),
    ),
    str(OrganizationKind.COMMUNITY): (str(OrganizationType.ONLINE_COMMUNITY),),
    str(OrganizationKind.SHOPS): (str(OrganizationType.RETAIL_STORE),),
    str(OrganizationKind.OTHER): (str(OrganizationType.OTHER),),
}


def validate_web_address(value: str) -> None:
    """Allow only links that open a web page. Pages link to this address."""

    if not value.lower().startswith(("http://", "https://")):
        raise ValidationError("Enter an address that starts with https:// or http://.")


def build_physical_address(*, street: str, postcode: str | None) -> str:
    """Write the parts of an address as one text. The town is kept apart."""

    return f"{street}\n{postcode}" if postcode else street


class Organization(models.Model):
    """Standalone organization profile owned by a registered user."""

    NAME_MAX_LENGTH = 255
    TYPE_MAX_LENGTH = 32
    WEBSITE_MAX_LENGTH = 300
    PHONE_MAX_LENGTH = 40
    STREET_MAX_LENGTH = 200
    POSTCODE_MAX_LENGTH = 32

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organizations",
        help_text="User who manages this organization profile.",
    )
    name = models.CharField(
        max_length=NAME_MAX_LENGTH,
        help_text="Public organization name.",
    )
    description = models.TextField(
        help_text="Public organization description or bio.",
    )
    organization_type = models.CharField(
        max_length=TYPE_MAX_LENGTH,
        choices=OrganizationType.choices,
        help_text="Primary organization category.",
    )
    is_online_only = models.BooleanField(
        default=False,
        help_text="Whether the organization operates online without a storefront.",
    )
    physical_address = models.TextField(
        blank=True,
        null=True,
        help_text=(
            "Physical organization address when not online-only. Made from the street "
            "and postcode when there is a street."
        ),
    )
    address_street = models.CharField(
        max_length=STREET_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="Street and number. Empty when only the whole address is known.",
    )
    address_postcode = models.CharField(
        max_length=POSTCODE_MAX_LENGTH,
        blank=True,
        null=True,
        help_text="Postcode or zipcode, if the address has one.",
    )
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
        help_text="Where the address is. Empty when it was entered by hand.",
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    place = models.ForeignKey(
        "places.Place",
        on_delete=models.PROTECT,
        related_name="organizations",
        blank=True,
        null=True,
        help_text="Town or city from the standard list. Empty when online-only.",
    )
    website_url = models.URLField(
        max_length=WEBSITE_MAX_LENGTH,
        blank=True,
        null=True,
        validators=[validate_web_address],
        help_text="Optional website or social media page. Only http and https.",
    )
    contact_email = models.EmailField(
        blank=True,
        null=True,
        help_text="Optional email address people can write to.",
    )
    contact_phone = models.CharField(
        max_length=PHONE_MAX_LENGTH,
        blank=True,
        null=True,
        validators=[
            RegexValidator(
                r"^[+(]?[0-9][0-9 ().+-]{4,}$",
                "Enter a phone number, like +44 20 7946 0000.",
            )
        ],
        help_text="Optional phone number people can call.",
    )
    logo = models.ImageField(
        upload_to="organizations/logos/",
        blank=True,
        null=True,
        help_text="Optional organization logo.",
    )
    cover_image = models.ImageField(
        upload_to="organizations/covers/",
        blank=True,
        null=True,
        help_text="Optional organization cover image.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "organization"
        verbose_name_plural = "organizations"
        ordering = ["-created_at", "name"]
        indexes = [
            models.Index(fields=["owner", "-created_at"]),
            models.Index(fields=["organization_type", "is_online_only"]),
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                "owner",
                Lower("name"),
                name="organizations_org_owner_name_ci_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(latitude__isnull=True, longitude__isnull=True)
                | models.Q(latitude__isnull=False, longitude__isnull=False),
                name="organizations_org_both_coordinates",
            ),
        ]

    def __str__(self) -> str:
        """Return the public organization name."""

        return self.name

    def clean(self) -> None:
        """Enforce core organization validation constraints."""

        super().clean()

        if self.is_online_only:
            self.physical_address = None
            self.place = None
            self.address_street = None
            self.address_postcode = None
            self.latitude = None
            self.longitude = None
        elif not (self.physical_address or "").strip():
            raise ValidationError(
                {
                    "physical_address": [
                        "Physical address is required for organizations with a physical presence."
                    ]
                }
            )
