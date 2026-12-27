"""Blocking and unblocking (FR-46 to FR-48)."""

from __future__ import annotations

from django.db import transaction
from django.db.models import Q

from apps.members.exceptions import cannot_do_to_self
from apps.members.locks import lock_profiles
from apps.members.models import Block, Follow
from apps.members.selectors import member_queryset, members_visible_to
from apps.members.services import log_member_outcome, require_member
from apps.users.models import CustomUser


@transaction.atomic
def member_block(*, user: CustomUser, username: str) -> None:
    """Block a member and end everything between the two. Twice changes nothing.

    Raises ``CustomUser.DoesNotExist`` also when they blocked the user first.
    """

    require_member(user)
    member = member_queryset().get(username__iexact=username)
    if member.pk == user.pk:
        raise cannot_do_to_self("block")

    lock_profiles(user.pk, member.pk)
    if Block.objects.filter(blocker=user, blocked=member).exists():
        return
    member = members_visible_to(user).get(pk=member.pk)

    Block.objects.create(blocker=user, blocked=member)
    Follow.objects.filter(
        Q(follower=user, followed=member) | Q(follower=member, followed=user)
    ).delete()
    # Through the reverse relation, because this app must not import `quizzes`.
    for host, guest in ((user, member), (member, user)):
        guest.quiz_game_invites.filter(game__host=host, game__status="lobby").delete()
    log_member_outcome(outcome="blocked", user_id=user.pk, other_id=member.pk)


@transaction.atomic
def member_unblock(*, user: CustomUser, username: str) -> None:
    """Remove the user's block. It brings no follows back.

    Says nothing when there is no such block or username, so that it does not tell
    whether an account exists.
    """

    require_member(user)
    block = Block.objects.filter(
        blocker=user, blocked__username__iexact=username
    ).first()
    if block is None:
        return
    lock_profiles(user.pk, block.blocked_id)
    block.delete()
    log_member_outcome(outcome="unblocked", user_id=user.pk, other_id=block.blocked_id)
