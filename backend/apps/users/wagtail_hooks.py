"""Replace Wagtail's list actions for users with ours, which only superusers can use."""

from wagtail import hooks

from apps.users.cms import (
    SuperuserAssignRole,
    SuperuserDelete,
    SuperuserSetActiveState,
)

# Wagtail keeps the last action registered under each name. A higher order runs later
# than Wagtail's own, wherever the apps stand in INSTALLED_APPS.
for action in (SuperuserAssignRole, SuperuserDelete, SuperuserSetActiveState):
    hooks.register("register_bulk_action", action, order=100)
