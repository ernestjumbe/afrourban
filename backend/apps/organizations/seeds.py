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
