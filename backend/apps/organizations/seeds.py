"""Development seed organizations (used by ``manage.py seed_dev``)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.organizations.models import Organization, OrganizationType
from apps.organizations.services import organization_create
from apps.places.services import place_for_event


@dataclass(frozen=True)
class SeedOrganization:
    key: str
    owner: str
    name: str
    description: str
    organization_type: str
    physical_address: str | None
    # A town in the United Kingdom, unless the organization is online only.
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
        physical_address="12 Mare Street, London E8 4RP, United Kingdom",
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
        physical_address=None,
        website_url="https://example.com/diaspora-beats",
    ),
    SeedOrganization(
        key="barber",
        owner="kwame",
        name="Mensah Barber Studio",
        description="Fades, line-ups and hot towel shaves in the Northern Quarter.",
        organization_type=str(OrganizationType.BARBER),
        physical_address="40 Oldham Street, Manchester M1 1JN, United Kingdom",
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
        physical_address="18 Atlantic Road, London SW9 8HY, United Kingdom",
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
        physical_address="7 Stokes Croft, Bristol BS1 3PL, United Kingdom",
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
        physical_address="22 Digbeth High Street, Birmingham B5 6DY, United Kingdom",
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
        physical_address="5 Call Lane, Leeds LS1 7BT, United Kingdom",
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
        physical_address="31 Rye Lane, London SE15 5EX, United Kingdom",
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
        physical_address="64 Tib Street, Manchester M4 1LG, United Kingdom",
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
        physical_address=None,
        website_url="https://example.com/griot-book-club",
        contact_email="griot-book-club@example.com",
    ),
    SeedOrganization(
        key="market",
        owner="kwame",
        name="Mama Efua's Pantry",
        description="An online grocer delivering plantain, spices and pantry staples across the UK.",
        organization_type=str(OrganizationType.RETAIL_STORE),
        physical_address=None,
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
        physical_address="9 Chapeltown Road, Leeds LS7 3DX, United Kingdom",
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
                is_online_only=spec.physical_address is None,
                physical_address=spec.physical_address,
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
        organizations[spec.key] = organization
    return organizations, created
