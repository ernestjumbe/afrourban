"""Development seed organizations (used by ``manage.py seed_dev``)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.organizations.models import (
    Organization,
    OrganizationType,
    build_physical_address,
)
from apps.organizations.services import organization_create
from apps.places.services import place_for_event


@dataclass(frozen=True)
class SeedOrganization:
    key: str
    owner: str
    name: str
    description: str
    organization_type: str
    # An address in the United Kingdom. Without a street, it is online only.
    street: str | None = None
    postcode: str | None = None
    town: str | None = None
    # Reserved example domains and phone numbers, so nobody real is contacted.
    website_url: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None


SEED_ORGANIZATIONS = [
    SeedOrganization(
        key="kitchen",
        owner="amara",
        name="Afro Kitchen Collective",
        description="West African supper clubs and cooking classes in Hackney.",
        organization_type=str(OrganizationType.RESTAURANT),
        street="12 Mare Street",
        postcode="E8 4RP",
        town="London",
        website_url="https://example.com/afro-kitchen",
        contact_email="afro-kitchen@example.com",
        contact_phone="020 7946 0112",
    ),
    SeedOrganization(
        key="beats",
        owner="amara",
        name="Diaspora Beats Online",
        description="An online community for Afrobeats and Amapiano listeners.",
        organization_type=str(OrganizationType.ONLINE_COMMUNITY),
        website_url="https://example.com/diaspora-beats",
    ),
    SeedOrganization(
        key="barber",
        owner="kwame",
        name="Mensah Barber Studio",
        description="Fades, line-ups and hot towel shaves in the Northern Quarter.",
        organization_type=str(OrganizationType.BARBER),
        street="40 Oldham Street",
        postcode="M1 1JN",
        town="Manchester",
        website_url="https://example.com/mensah-barber",
        contact_phone="0161 496 0140",
    ),
    SeedOrganization(
        key="salon",
        owner="amara",
        name="Crown & Coil Hair Studio",
        description="Braids, locs, silk presses and natural hair care, by appointment.",
        organization_type=str(OrganizationType.HAIR_SALON),
        street="18 Atlantic Road",
        postcode="SW9 8HY",
        town="London",
        website_url="https://example.com/crown-and-coil",
        contact_email="crown-and-coil@example.com",
        contact_phone="020 7946 0118",
    ),
    SeedOrganization(
        key="bar",
        owner="amara",
        name="Palmwine Social",
        description="A neighbourhood bar pouring palm wine, hibiscus cocktails and alcohol-free chapman.",
        organization_type=str(OrganizationType.BAR),
        street="7 Stokes Croft",
        postcode="BS1 3PL",
        town="Bristol",
        website_url="https://example.com/palmwine-social",
        contact_email="palmwine-social@example.com",
        contact_phone="0117 496 0107",
    ),
    SeedOrganization(
        key="club",
        owner="kwame",
        name="Club Sankofa",
        description="Late-night Afrobeats, dancehall and Afro house across two rooms.",
        organization_type=str(OrganizationType.NIGHT_CLUB),
        street="22 Digbeth High Street",
        postcode="B5 6DY",
        town="Birmingham",
        website_url="https://example.com/club-sankofa",
        contact_email="club-sankofa@example.com",
    ),
    SeedOrganization(
        key="promoter",
        owner="kwame",
        name="Baobab Live",
        description="Independent promoter of concerts, comedy nights and day parties in the North.",
        organization_type=str(OrganizationType.EVENT_ORGANIZER),
        street="5 Call Lane",
        postcode="LS1 7BT",
        town="Leeds",
        website_url="https://example.com/baobab-live",
        contact_email="baobab-live@example.com",
    ),
    SeedOrganization(
        key="dance",
        owner="amara",
        name="Ankara Steps Crew",
        description="A dance crew teaching Afro fusion and Azonto to beginners and performers.",
        organization_type=str(OrganizationType.DANCE_CREW),
        street="31 Rye Lane",
        postcode="SE15 5EX",
        town="London",
        website_url="https://example.com/ankara-steps",
        contact_email="ankara-steps@example.com",
    ),
    SeedOrganization(
        key="shop",
        owner="kwame",
        name="Kente & Co.",
        description="Wax prints, handwoven cloth and homeware from independent makers.",
        organization_type=str(OrganizationType.RETAIL_STORE),
        street="64 Tib Street",
        postcode="M4 1LG",
        town="Manchester",
        website_url="https://example.com/kente-and-co",
        contact_email="kente-and-co@example.com",
        contact_phone="0161 496 0164",
    ),
    SeedOrganization(
        key="books",
        owner="amara",
        name="Griot Book Club",
        description="A monthly online book club for African and Caribbean writing.",
        organization_type=str(OrganizationType.ONLINE_COMMUNITY),
        website_url="https://example.com/griot-book-club",
        contact_email="griot-book-club@example.com",
    ),
    SeedOrganization(
        key="market",
        owner="kwame",
        name="Mama Efua's Pantry",
        description="An online grocer delivering plantain, spices and pantry staples across the UK.",
        organization_type=str(OrganizationType.RETAIL_STORE),
        website_url="https://example.com/mama-efua",
        contact_email="mama-efua@example.com",
        contact_phone="020 7946 0131",
    ),
    SeedOrganization(
        key="hub",
        owner="kwame",
        name="Ubuntu Community Hub",
        description="Low-cost rooms, a youth club and advice sessions run by volunteers.",
        organization_type=str(OrganizationType.OTHER),
        street="9 Chapeltown Road",
        postcode="LS7 3DX",
        town="Leeds",
        contact_phone="0113 496 0109",
    ),
]


def seed_organizations(
    *, users: dict[str, Any]
) -> tuple[dict[str, Organization], list[str]]:
    """Create the seed organizations that do not exist yet. Idempotent."""
    organizations: dict[str, Organization] = {}
    created: list[str] = []
    for spec in SEED_ORGANIZATIONS:
        organization = Organization.objects.filter(name__iexact=spec.name).first()
        place = (
            place_for_event(city=spec.town, country="United Kingdom", state=None)
            if spec.town
            else None
        )
        if organization is None:
            organization = organization_create(
                owner=users[spec.owner],
                name=spec.name,
                description=spec.description,
                organization_type=str(spec.organization_type),
                is_online_only=spec.street is None,
                address_street=spec.street,
                address_postcode=spec.postcode,
                website_url=spec.website_url,
                contact_email=spec.contact_email,
                contact_phone=spec.contact_phone,
                place_id=place.pk if place else None,
            )
            created.append(spec.name)
        else:
            # Organizations seeded before contact details existed get theirs now.
            Organization.objects.filter(
                pk=organization.pk,
                owner=users[spec.owner],
                website_url=None,
                contact_email=None,
                contact_phone=None,
            ).update(
                website_url=spec.website_url,
                contact_email=spec.contact_email,
                contact_phone=spec.contact_phone,
            )
            # The same goes for those seeded before towns existed.
            Organization.objects.filter(
                pk=organization.pk,
                owner=users[spec.owner],
                place=None,
                is_online_only=False,
            ).update(place=place)
            # And for those from when an address was one text.
            Organization.objects.filter(
                pk=organization.pk,
                owner=users[spec.owner],
                physical_address=(
                    f"{spec.street}, {spec.town} {spec.postcode}, United Kingdom"
                ),
                address_street=None,
            ).update(
                physical_address=build_physical_address(
                    street=spec.street or "", postcode=spec.postcode
                ),
                address_street=spec.street,
                address_postcode=spec.postcode,
            )
        organizations[spec.key] = organization
    return organizations, created
