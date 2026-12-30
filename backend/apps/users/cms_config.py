"""App configuration for Wagtail's user and role pages, used in ``INSTALLED_APPS``.

It has its own module because Django reads ``apps.py`` to find the users app itself.
"""

from wagtail.users.apps import WagtailUsersAppConfig


class CmsUsersConfig(WagtailUsersAppConfig):
    """Wagtail's users app, with pages that only superusers can open."""

    user_viewset = "apps.users.cms.SuperuserUserViewSet"
    group_viewset = "apps.users.cms.SuperuserGroupViewSet"
