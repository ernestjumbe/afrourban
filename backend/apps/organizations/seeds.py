"""Development seed organizations (used by ``manage.py seed_dev``)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.organizations.models import Organization, OrganizationType
from apps.organizations.services import organization_create


@dataclass(frozen=True)
class SeedOrganization:
    key: str
    owner: str
    name: str
    description: str
    organization_type: str
    physical_address: str | None


SEED_ORGANIZATIONS = [
    SeedOrganization(
        key="kitchen",
        owner="amara",
        name="Afro Kitchen Collective",
        description="West African supper clubs and cooking classes in Hackney.",
        organization_type=str(OrganizationType.RESTAURANT),
        physical_address="12 Mare Street, London E8 4RP, United Kingdom",
    ),
    SeedOrganization(
        key="beats",
        owner="amara",
        name="Diaspora Beats Online",
        description="An online community for Afrobeats and Amapiano listeners.",
        organization_type=str(OrganizationType.ONLINE_COMMUNITY),
        physical_address=None,
    ),
    SeedOrganization(
        key="barber",
        owner="kwame",
        name="Mensah Barber Studio",
        description="Fades, line-ups and hot towel shaves in the Northern Quarter.",
        organization_type=str(OrganizationType.BARBER),
        physical_address="40 Oldham Street, Manchester M1 1JN, United Kingdom",
    ),
    SeedOrganization(
        key="salon",
        owner="amara",
        name="Crown & Coil Hair Studio",
        description="Braids, locs, silk presses and natural hair care, by appointment.",
        organization_type=str(OrganizationType.HAIR_SALON),
        physical_address="18 Atlantic Road, London SW9 8HY, United Kingdom",
    ),
    SeedOrganization(
        key="bar",
        owner="amara",
        name="Palmwine Social",
        description="A neighbourhood bar pouring palm wine, hibiscus cocktails and alcohol-free chapman.",
        organization_type=str(OrganizationType.BAR),
        physical_address="7 Stokes Croft, Bristol BS1 3PL, United Kingdom",
    ),
    SeedOrganization(
        key="club",
        owner="kwame",
        name="Club Sankofa",
        description="Late-night Afrobeats, dancehall and Afro house across two rooms.",
        organization_type=str(OrganizationType.NIGHT_CLUB),
        physical_address="22 Digbeth High Street, Birmingham B5 6DY, United Kingdom",
    ),
    SeedOrganization(
        key="promoter",
        owner="kwame",
        name="Baobab Live",
        description="Independent promoter of concerts, comedy nights and day parties in the North.",
        organization_type=str(OrganizationType.EVENT_ORGANIZER),
        physical_address="5 Call Lane, Leeds LS1 7BT, United Kingdom",
    ),
    SeedOrganization(
        key="dance",
        owner="amara",
        name="Ankara Steps Crew",
        description="A dance crew teaching Afro fusion and Azonto to beginners and performers.",
        organization_type=str(OrganizationType.DANCE_CREW),
        physical_address="31 Rye Lane, London SE15 5EX, United Kingdom",
    ),
    SeedOrganization(
        key="shop",
        owner="kwame",
        name="Kente & Co.",
        description="Wax prints, handwoven cloth and homeware from independent makers.",
        organization_type=str(OrganizationType.RETAIL_STORE),
        physical_address="64 Tib Street, Manchester M4 1LG, United Kingdom",
    ),
    SeedOrganization(
        key="books",
        owner="amara",
        name="Griot Book Club",
        description="A monthly online book club for African and Caribbean writing.",
        organization_type=str(OrganizationType.ONLINE_COMMUNITY),
        physical_address=None,
    ),
    SeedOrganization(
        key="market",
        owner="kwame",
        name="Mama Efua's Pantry",
        description="An online grocer delivering plantain, spices and pantry staples across the UK.",
        organization_type=str(OrganizationType.RETAIL_STORE),
        physical_address=None,
    ),
    SeedOrganization(
        key="hub",
        owner="kwame",
        name="Ubuntu Community Hub",
        description="Low-cost rooms, a youth club and advice sessions run by volunteers.",
        organization_type=str(OrganizationType.OTHER),
        physical_address="9 Chapeltown Road, Leeds LS7 3DX, United Kingdom",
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
        if organization is None:
            organization = organization_create(
                owner=users[spec.owner],
                name=spec.name,
                description=spec.description,
                organization_type=str(spec.organization_type),
                is_online_only=spec.physical_address is None,
                physical_address=spec.physical_address,
            )
            created.append(spec.name)
        organizations[spec.key] = organization
    return organizations, created
