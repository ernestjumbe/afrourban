"""Reporting a profile, and how staff see it (FR-49 to FR-51)."""

from __future__ import annotations

from pathlib import Path

import pytest
from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from rest_framework.exceptions import APIException

from apps.images.storage import image_delete
from apps.images.tests.factories import stored_image
from apps.members.models import ProfileReport
from apps.members.report_services import profile_report_create
from apps.members.tests.factories import (
    BlockFactory,
    MemberFactory,
    PrivateMemberFactory,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory

pytestmark = pytest.mark.django_db

LIST_URL = "/admin/members/profilereport/"


def test_a_report_copies_the_profile_even_when_the_bio_is_hidden() -> None:
    member = PrivateMemberFactory.create(
        username="amara",
        profile__display_name="Rude name",
        profile__bio="Rude bio",
        profile__avatar="avatars/1_ab.png",
    )
    user = MemberFactory.create()

    profile_report_create(user=user, username="AMARA", reason="bio", note="Look")
    profile_report_create(user=user, username="amara", reason="name")

    report = ProfileReport.objects.get()
    assert (report.reported_user, report.reported_by) == (member, user)
    assert (report.reason, report.note) == ("bio", "Look")
    assert report.reported_name == "Rude name"
    assert report.reported_username == "amara"
    assert report.reported_bio == "Rude bio"
    assert report.reported_avatar == "avatars/1_ab.png"


def test_a_new_report_is_possible_after_staff_handled_the_first() -> None:
    member, user = MemberFactory.create(), MemberFactory.create()
    profile_report_create(user=user, username=member.username, reason="name")
    ProfileReport.objects.update(handled_at=timezone.now())

    profile_report_create(user=user, username=member.username, reason="name")

    assert ProfileReport.objects.count() == 2


def test_staff_can_report_but_nobody_reports_themselves_or_a_hidden_profile() -> None:
    user, blocker = MemberFactory.create(), MemberFactory.create()
    BlockFactory.create(blocker=blocker, blocked=user)

    profile_report_create(
        user=StaffUserFactory.create(), username=user.username, reason="other"
    )
    with pytest.raises(APIException) as error:
        profile_report_create(user=user, username=user.username, reason="name")
    assert error.value.get_codes() == ["cannot_report_self"]
    with pytest.raises(CustomUser.DoesNotExist):
        profile_report_create(user=user, username=blocker.username, reason="name")
    assert ProfileReport.objects.count() == 1


@pytest.fixture
def staff_client(client: Client) -> Client:
    staff = StaffUserFactory.create()
    staff.save()
    staff.user_permissions.set(
        Permission.objects.filter(codename__endswith="_profilereport")
    )
    client.force_login(staff)
    return client


def test_staff_see_open_reports_first_and_can_only_handle_them(
    staff_client: Client,
) -> None:
    handled, first, second = (
        ProfileReport.objects.create(
            reported_user=MemberFactory.create(),
            reason="name",
            reported_name=f"Name {number}",
            reported_username="x",
        )
        for number in range(3)
    )
    ProfileReport.objects.filter(pk=handled.pk).update(handled_at=timezone.now())

    page = staff_client.get(LIST_URL)
    assert [r.pk for r in page.context["cl"].result_list] == [
        second.pk,
        first.pk,
        handled.pk,
    ]
    assert reverse(
        "admin:profiles_profile_change", args=[first.reported_user_id]
    ) in str(page.content)

    staff_client.post(
        LIST_URL,
        {"action": "mark_as_handled", "_selected_action": [first.pk, second.pk]},
    )
    assert not ProfileReport.objects.filter(handled_at=None).exists()
    first.refresh_from_db()
    assert first.handled_by is not None

    change = f"{LIST_URL}{first.pk}/change/"
    staff_client.post(change, {"reported_name": "changed"})
    first.refresh_from_db()
    assert first.reported_name == "Name 1"
    assert staff_client.get(change).status_code == 200
    assert staff_client.get(f"{LIST_URL}add/").status_code == 403
    assert staff_client.get(f"{LIST_URL}{first.pk}/delete/").status_code == 403


@pytest.mark.parametrize("model", ["follow", "block"])
def test_follows_and_blocks_are_not_in_the_admin(model: str) -> None:
    with pytest.raises(NoReverseMatch):
        reverse(f"admin:members_{model}_changelist")


def test_staff_see_the_reported_picture_after_it_was_replaced(
    staff_client: Client, image_folders: Path
) -> None:
    name = stored_image(kind="avatar")
    member = MemberFactory.create(profile__avatar=name)
    profile_report_create(
        user=MemberFactory.create(), username=member.username, reason="picture"
    )
    member.profile.avatar = None
    member.profile.save()
    report = ProfileReport.objects.get()
    change = f"{LIST_URL}{report.pk}/change/"

    assert f'src="/media/{name}"' in staff_client.get(change).content.decode()

    image_delete(name=name)
    page = staff_client.get(change).content.decode()
    assert "The picture is no longer stored." in page

    ProfileReport.objects.update(reported_avatar="")
    page = staff_client.get(change).content.decode()
    assert "no longer stored" not in page and "<img" not in page
