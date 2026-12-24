"""Template tags used by the shared email layout."""

import pytest

from apps.emails.templatetags.email_tags import email_logo_url


@pytest.mark.parametrize("base_url", ["https://a.test", "https://a.test/"])
@pytest.mark.parametrize("variant", ["ink", "white"])
def test_logo_url_is_absolute(settings, base_url, variant):
    settings.USERS_EMAIL_VERIFICATION_BASE_URL = base_url

    assert email_logo_url(variant) == f"https://a.test/brand/email-logo-{variant}.png"


def test_unknown_logo_variant_is_refused():
    with pytest.raises(ValueError, match="gold"):
        email_logo_url("gold")
