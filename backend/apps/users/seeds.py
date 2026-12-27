"""Development seed accounts (used by ``manage.py seed_dev``).

Every account is email-verified and shares one password: ``DEV_SEED_PASSWORD`` from
the environment, or ``DEFAULT_DEV_PASSWORD`` below. Emails use the reserved ``.test``
domain, so they can never reach a real inbox.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from apps.legal.models import TermsVersion
from apps.legal.services import terms_accept
from apps.profiles.age import latest_birth_date
from apps.profiles.services import date_of_birth_set
from apps.users.services import user_create

User = get_user_model()

DEFAULT_DEV_PASSWORD = "afrourban-dev-pass"
LEGAL_EDITORS_GROUP = "Legal editors"
SEED_IP = "127.0.0.1"
SEED_USER_AGENT = "seed_dev"


@dataclass(frozen=True)
class SeedUser:
    key: str
    email: str
    username: str
    display_name: str
    bio: str
    role: str = "member"  # member | superuser | legal_editor
    accepts_current_terms: bool = True
    # Set for members who must stay under 18: the date is worked out from today.
    age: int | None = None
    born: date = date(1990, 5, 17)

    @property
    def date_of_birth(self) -> date:
        if self.age is None:
            return self.born
        return latest_birth_date(self.age, date.today())


SEED_USERS = [
    SeedUser(
        key="admin",
        email="admin@afrourban.test",
        username="admin",
        display_name="AfroUrban Admin",
        bio="Runs the Django admin and the CMS locally.",
        role="superuser",
    ),
    SeedUser(
        key="editor",
        email="editor@afrourban.test",
        username="legal_editor",
        display_name="Legal Editor",
        bio="Edits the Terms, Privacy and Cookie pages in the CMS.",
        role="legal_editor",
    ),
    SeedUser(
        key="amara",
        email="amara@afrourban.test",
        username="amara",
        display_name="Amara Okafor",
        bio="Chef and supper club host in East London.",
    ),
    SeedUser(
        key="kwame",
        email="kwame@afrourban.test",
        username="kwame.mensah",
        display_name="Kwame Mensah",
        bio="Barber in Manchester. Organizes Sunday football.",
    ),
    SeedUser(
        key="zainab",
        email="zainab@afrourban.test",
        username="zainab",
        display_name="Zainab Bello",
        bio="Accepted an older Terms version, so she is asked to re-accept.",
        accepts_current_terms=False,
    ),
    SeedUser(
        key="thabo",
        email="thabo@afrourban.test",
        username="thabo_n",
        display_name="Thabo Ndlovu",
        bio="Plays amapiano sets and every music quiz.",
        born=date(1996, 11, 2),
    ),
    SeedUser(
        key="nia",
        email="nia@afrourban.test",
        username="nia.w",
        display_name="Nia Wanjiru",
        bio="At school in Leeds. Likes history quizzes.",
        age=16,
    ),
]


def seed_password() -> str:
    return os.environ.get("DEV_SEED_PASSWORD") or DEFAULT_DEV_PASSWORD


def _create(
    spec: SeedUser,
    *,
    password: str,
    current_terms: TermsVersion | None,
    previous_terms: TermsVersion | None,
):
    user = user_create(
        email=spec.email,
        password=password,
        username=spec.username,
        date_of_birth=spec.date_of_birth,
        display_name=spec.display_name,
        terms_version=current_terms if spec.accepts_current_terms else None,
        ip_address=SEED_IP,
        user_agent=SEED_USER_AGENT,
    )
    user.is_email_verified = True
    update_fields = ["is_email_verified"]
    if spec.role == "superuser":
        user.is_staff = True
        user.is_superuser = True
        update_fields += ["is_staff", "is_superuser"]
    user.save(update_fields=update_fields)

    if spec.role == "legal_editor":
        group, _ = Group.objects.get_or_create(name=LEGAL_EDITORS_GROUP)
        user.groups.add(group)

    if not spec.accepts_current_terms and previous_terms is not None:
        terms_accept(
            user=user,
            terms_version=previous_terms,
            ip_address=SEED_IP,
            user_agent=SEED_USER_AGENT,
            source="registration",
        )

    user.profile.bio = spec.bio
    user.profile.save(update_fields=["bio", "updated_at"])
    return user


def seed_users(
    *,
    current_terms: TermsVersion | None,
    previous_terms: TermsVersion | None,
) -> tuple[dict[str, object], list[str]]:
    """Create the seed accounts that do not exist yet. Idempotent.

    Accounts seeded before the date of birth was required get theirs now.

    Returns every seed account by key, and the emails created on this run.
    """
    password = seed_password()
    users: dict[str, object] = {}
    created: list[str] = []
    for spec in SEED_USERS:
        user = User.objects.filter(email__iexact=spec.email).first()
        if user is None:
            user = _create(
                spec,
                password=password,
                current_terms=current_terms,
                previous_terms=previous_terms,
            )
            created.append(spec.email)
        elif user.profile.date_of_birth is None:
            profile = user.profile
            date_of_birth_set(profile=profile, date_of_birth=spec.date_of_birth)
            if spec.age is None:
                # Private only because the date was missing: nobody chose it.
                profile.is_private = False
                profile.save(update_fields=["is_private", "updated_at"])
        users[spec.key] = user
    return users, created
