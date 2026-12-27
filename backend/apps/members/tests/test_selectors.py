"""Who has a page and who sees what (FR-1, FR-2, FR-5, FR-7, FR-22 to FR-28)."""

from __future__ import annotations

from typing import Any

import pytest

from apps.members.models import Follow
from apps.members.selectors import (
    PARTS,
    follow_states,
    member_access,
    member_get,
    member_list_for,
    member_requests_for,
    member_search,
    members_blocked_by,
    members_visible_to,
)
from apps.members.tests.factories import (
    BlockFactory,
    FollowFactory,
    MemberFactory,
    PrivateMemberFactory,
    YoungMemberFactory,
    request_follow,
)
from apps.users.models import CustomUser
from apps.users.tests.factories import StaffUserFactory, UserFactory

pytestmark = pytest.mark.django_db

ALL_ON = {f"profile__show_{part}": True for part in PARTS}


def _names(people: Any) -> list[str]:
    return [person.username for person in people]


def _viewer(kind: str, member: CustomUser) -> CustomUser:
    if kind == "self":
        return member
    if kind == "staff":
        return StaffUserFactory.create(is_email_verified=True)
    viewer = MemberFactory.create()
    if kind == "follower":
        FollowFactory.create(follower=viewer, followed=member)
    if kind == "requested":
        request_follow(follower=viewer, followed=member)
    return viewer


@pytest.mark.parametrize("parts_on", [True, False])
@pytest.mark.parametrize(
    "factory", [MemberFactory, PrivateMemberFactory, YoungMemberFactory]
)
@pytest.mark.parametrize(
    ("kind", "state", "sees_private"),
    [
        ("self", "self", True),
        ("follower", "following", True),
        ("requested", "requested", False),
        ("stranger", "none", False),
        ("staff", None, False),
    ],
)
def test_who_sees_what(
    kind: str, state: str | None, sees_private: bool, factory: Any, parts_on: bool
) -> None:
    member = factory.create(**(ALL_ON if parts_on else {}))
    viewer = _viewer(kind, member)

    found = member_get(viewer=viewer, username=member.username)
    access = member_access(viewer=viewer, member=found)

    sees_details = sees_private or factory is MemberFactory
    assert access.is_self is (kind == "self")
    assert access.follow_state == state
    assert access.can_see_details is sees_details
    shows = kind == "self" or (sees_details and parts_on)
    assert access.parts == (set(PARTS) if shows else set())


def test_each_part_has_its_own_setting() -> None:
    viewer = MemberFactory.create()
    for part in PARTS:
        member = MemberFactory.create(**{f"profile__show_{part}": True})
        assert member_access(viewer=viewer, member=member).parts == {part}


@pytest.mark.parametrize("viewer_blocked", [True, False])
def test_a_block_hides_both_people_from_each_other(viewer_blocked: bool) -> None:
    viewer, member = MemberFactory.create(), MemberFactory.create()
    pair = (viewer, member) if viewer_blocked else (member, viewer)
    BlockFactory.create(blocker=pair[0], blocked=pair[1])

    with pytest.raises(CustomUser.DoesNotExist):
        member_get(viewer=viewer, username=member.username)
    assert member not in members_visible_to(viewer)
    assert list(member_search(viewer=viewer, search=member.username)) == []
    assert member in members_visible_to(MemberFactory.create())


@pytest.mark.parametrize(
    "fields",
    [
        {"is_active": False},
        {"is_email_verified": False},
        {"is_staff": True},
        {"is_superuser": True},
    ],
)
def test_who_has_no_page(fields: dict[str, bool]) -> None:
    viewer = MemberFactory.create()
    other = MemberFactory.create(username="someone", **fields)
    FollowFactory.create(follower=other, followed=viewer)

    with pytest.raises(CustomUser.DoesNotExist):
        member_get(viewer=viewer, username="someone")
    assert _names(member_search(viewer=viewer, search="someone")) == []
    assert (
        _names(member_list_for(viewer=viewer, member=viewer, direction="followers"))
        == []
    )


def test_an_account_without_a_profile_has_no_page() -> None:
    UserFactory.create(username="someone", is_email_verified=True)

    with pytest.raises(CustomUser.DoesNotExist):
        member_get(viewer=MemberFactory.create(), username="someone")


def test_a_username_is_found_in_any_case() -> None:
    member = MemberFactory.create(username="Amara_K")

    assert member_get(viewer=member, username="aMARA_k") == member


def test_staff_who_followed_before_are_no_longer_followers() -> None:
    member = PrivateMemberFactory.create()
    staff = _viewer("follower", member)
    staff.is_staff = True
    staff.save()

    assert not member_access(viewer=staff, member=member).can_see_details


def test_private_members_are_missing_from_other_peoples_lists_and_counts() -> None:
    owner = MemberFactory.create(username="owner")
    public = MemberFactory.create(username="public")
    private = PrivateMemberFactory.create(username="private")
    young = YoungMemberFactory.create(username="young")
    for person in (public, private, young):
        FollowFactory.create(follower=person, followed=owner)
        FollowFactory.create(follower=owner, followed=person)
    friend = MemberFactory.create()
    FollowFactory.create(follower=friend, followed=private)
    request_follow(follower=friend, followed=young)

    for direction in ("followers", "following"):

        def seen(viewer: CustomUser) -> list[str]:
            people = member_list_for(viewer=viewer, member=owner, direction=direction)
            assert people.count() == len(people)
            return _names(people)

        assert seen(owner) == ["young", "private", "public"]
        assert seen(MemberFactory.create()) == ["public"]
        assert seen(friend) == ["private", "public"]
        assert seen(young) == ["young", "public"]
        assert seen(StaffUserFactory.create()) == ["public"]


def test_lists_leave_out_requests_and_blocked_people() -> None:
    owner, viewer = MemberFactory.create(), MemberFactory.create()
    request_follow(follower=MemberFactory.create(), followed=owner)
    follow = FollowFactory.create(followed=owner)
    BlockFactory.create(blocker=follow.follower, blocked=viewer)

    people = member_list_for(viewer=viewer, member=owner, direction="followers")
    assert list(people) == []
    assert (
        member_list_for(viewer=owner, member=owner, direction="followers").count() == 1
    )


def test_a_list_takes_as_many_queries_for_ten_people_as_for_one(
    django_assert_num_queries: Any,
) -> None:
    owner = MemberFactory.create()

    def load() -> None:
        people = list(
            member_list_for(viewer=owner, member=owner, direction="followers")
        )
        follow_states(viewer=owner, user_ids=[person.pk for person in people])
        assert all(person.profile.display_name == "" for person in people)

    for total in (1, 10):
        for _ in range(total - Follow.objects.count()):
            FollowFactory.create(followed=owner)
        with django_assert_num_queries(3):
            load()


def test_own_requests_and_blocked_people() -> None:
    user = PrivateMemberFactory.create()
    asker, blocked = MemberFactory.create(), MemberFactory.create()
    request_follow(follower=asker, followed=user)
    FollowFactory.create(followed=user)
    BlockFactory.create(blocker=user, blocked=blocked)
    BlockFactory.create(blocked=user)

    assert list(member_requests_for(user=user)) == [asker]
    assert list(members_blocked_by(user=user)) == [blocked]


@pytest.mark.parametrize(
    ("search", "found"),
    [
        ("ama", ["amara", "zed"]),  # the username, then "Kojo Amadi"
        ("okafor", ["amara"]),
        ("amara oka", ["amara"]),
        ("oka ama", ["amara"]),
        ("amara mensah", []),
        ("mara", []),  # not the start of a word
        ("luc", ["jean"]),
        ("a", []),
        ("a o", []),
        ("am o", ["amara"]),
        ("%", []),
        ("example.com", []),
        ("hidden", []),
        ("hidden@example.com", []),
        ("mailname", ["mailname"]),
    ],
)
def test_search(search: str, found: list[str]) -> None:
    MemberFactory.create(username="amara", profile__display_name="Amara Okafor")
    MemberFactory.create(username="zed", profile__display_name="Kojo Amadi")
    MemberFactory.create(username="jean", profile__display_name="Jean-Luc")
    MemberFactory.create(
        username="mailname", profile__display_name="hidden@example.com"
    )

    assert _names(member_search(viewer=MemberFactory.create(), search=search)) == found


def test_search_order_exact_then_followed_then_by_shown_name() -> None:
    viewer = MemberFactory.create()
    for username, name in (
        ("sam_z", "Aaron"),
        ("sam_b", "z@example.com"),
        ("sam_c", "  "),
        ("sam_y", "Zola"),
        ("sam", "Zz"),
    ):
        MemberFactory.create(username=username, profile__display_name=name)
    FollowFactory.create(
        follower=viewer, followed=CustomUser.objects.get(username="sam_y")
    )

    found = _names(member_search(viewer=viewer, search="Sam"))
    assert found == ["sam", "sam_y", "sam_z", "sam_b", "sam_c"]


def test_private_members_are_found() -> None:
    private = PrivateMemberFactory.create(username="hidden_gem")

    found = member_search(viewer=MemberFactory.create(), search="hidden")
    assert list(found) == [private]
    assert found[0].is_private_now is True
