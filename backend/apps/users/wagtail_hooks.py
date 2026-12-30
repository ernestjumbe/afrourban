"""Fit Wagtail's list actions for users and its account page to our accounts."""

from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.views.account import NameEmailSettingsPanel

from apps.users.cms import (
    CmsEmailForm,
    SuperuserAssignRole,
    SuperuserDelete,
    SuperuserSetActiveState,
)

# Wagtail keeps the last action registered under each name. A higher order runs later
# than Wagtail's own, wherever the apps stand in INSTALLED_APPS.
for action in (SuperuserAssignRole, SuperuserDelete, SuperuserSetActiveState):
    hooks.register("register_bulk_action", action, order=100)

# Wagtail has no setting for this section of /cms/account/. Changing the section keeps
# Wagtail's own view, with its access checks. Our accounts have no first or last name.
NameEmailSettingsPanel.form_class = CmsEmailForm
NameEmailSettingsPanel.title = _("Email")
