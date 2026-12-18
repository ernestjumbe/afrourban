"""The Wagtail admin at /cms/ loads and can edit legal pages."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.legal.tests.factories import legal_index, make_legal_page

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client():
    user = get_user_model().objects.create_superuser(
        email="editor@example.com", password="TestPass123!", username="editor"
    )
    client = Client()
    client.force_login(user)
    return client


def test_cms_dashboard_loads(admin_client):
    assert admin_client.get("/cms/").status_code == 200


def test_add_legal_page_form_renders(admin_client):
    index = legal_index()
    response = admin_client.get(f"/cms/pages/add/legal/legalpage/{index.pk}/")
    assert response.status_code == 200
    assert b"document_type" in response.content


def test_edit_legal_page_form_renders(admin_client):
    page = make_legal_page()
    assert admin_client.get(f"/cms/pages/{page.pk}/edit/").status_code == 200


def test_anonymous_user_is_sent_to_login():
    response = Client().get("/cms/")
    assert response.status_code == 302
    assert "/cms/login/" in response["Location"]


def test_wagtail_does_not_serve_public_pages():
    make_legal_page(document_type="privacy")
    assert Client().get("/legal/privacy/").status_code == 404
