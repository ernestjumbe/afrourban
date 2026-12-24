"""Staff emails from the Wagtail CMS use the shared layout.

Wagtail renders notification HTML outside its error handling, so a broken
template would break "Submit for moderation". These tests guard that.
"""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
import wagtail.admin
from django.template.loader import get_template, render_to_string
from django.test import Client
from wagtail.models import GroupApprovalTask, Workflow, WorkflowTask

from apps.legal.tests.factories import make_legal_page
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

CMS_URL = "https://admin.afrourban.test"
OUR_TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
WAGTAIL_TEMPLATES = Path(wagtail.admin.__file__).parent / "templates"
NOTIFICATIONS = sorted(
    path.relative_to(WAGTAIL_TEMPLATES).as_posix()
    for path in (WAGTAIL_TEMPLATES / "wagtailadmin/notifications").glob("*.html")
    if path.name != "base.html"
)


@pytest.fixture(autouse=True)
def _urls(settings):
    settings.WAGTAILADMIN_BASE_URL = CMS_URL
    settings.USERS_EMAIL_VERIFICATION_BASE_URL = "https://afrourban.test"


@pytest.fixture
def moderator():
    return UserFactory(username="ama_mod", is_staff=True, is_superuser=True)


@pytest.fixture
def editor():
    return UserFactory(username="kofi_editor", is_staff=True, is_superuser=True)


@pytest.fixture
def workflow():
    workflow = Workflow.objects.create(name="Legal review")
    task = GroupApprovalTask.objects.create(name="Lawyer check")
    WorkflowTask.objects.create(workflow=workflow, task=task, sort_order=1)
    return workflow


def _assert_branded(html: str) -> None:
    assert "https://afrourban.test/brand/email-logo-ink.png" in html
    assert "#f3efe8" in html
    assert "email-header.jpg" not in html
    assert html.count("<h1") == 1
    assert html.count("<!DOCTYPE") == 1
    links = re.findall(r'href="([^"]*)"', html)
    assert links
    assert all(link.startswith("https://") for link in links), links


def test_our_base_replaces_wagtails():
    template = get_template("wagtailadmin/notifications/base.html")

    assert OUR_TEMPLATES in Path(template.origin.name).parents


def test_wagtail_still_has_notification_templates():
    assert "wagtailadmin/notifications/task_state_submitted.html" in NOTIFICATIONS


@pytest.mark.parametrize("name", NOTIFICATIONS)
def test_every_notification_extends_our_base(name):
    source = (WAGTAIL_TEMPLATES / name).read_text(encoding="utf-8")

    assert get_template(name)
    assert re.search(r"extends ['\"]wagtailadmin/notifications/base.html['\"]", source)


@pytest.mark.parametrize("outcome", ["approve", "reject"])
def test_moderation_sends_html(
    outcome,
    workflow,
    editor,
    moderator,
    mailoutbox,
    django_capture_on_commit_callbacks,
):
    page = make_legal_page(publish=False)
    page.save_revision(user=editor)

    with django_capture_on_commit_callbacks(execute=True):
        state = workflow.start(page, editor)
    submitted = list(mailoutbox)
    with django_capture_on_commit_callbacks(execute=True):
        getattr(state.current_task_state, outcome)(user=moderator)

    assert any(moderator.email in message.to for message in submitted)
    decided = mailoutbox[len(submitted) :]
    assert any(editor.email in message.to for message in decided)
    for message in mailoutbox:
        [(html, mimetype)] = message.alternatives
        assert mimetype == "text/html"
        assert message.body.strip()
        assert page.title in html
        assert "An update from the CMS" in html
        _assert_branded(html)
    if outcome == "approve":
        [(html, _)] = decided[0].alternatives
        assert 'href="https://afrourban.test/legal/terms"' in html
        assert "https://afrourban.test/legal/terms" in decided[0].body


def test_comment_notification_renders(editor, moderator):
    page = make_legal_page()
    comment = SimpleNamespace(text="Is this date right?")
    reply = SimpleNamespace(text="Yes, checked.")

    html = render_to_string(
        "wagtailadmin/notifications/updated_comments.html",
        {
            "page": page,
            "editor": editor,
            "user": moderator,
            "new_comments": [comment],
            "replied_comments": [{"comment": comment, "replies": [reply]}],
        },
    )

    assert comment.text in html
    assert reply.text in html
    assert f'href="{CMS_URL}/cms/pages/{page.pk}/edit/"' in html
    _assert_branded(html)


def test_cms_password_reset_sends_html_and_text(editor, mailoutbox):
    response = Client().post("/cms/password_reset/", {"email": editor.email})

    assert response.status_code == 302
    [message] = mailoutbox
    [(html, mimetype)] = message.alternatives
    assert mimetype == "text/html"
    _assert_branded(html)
    match = re.search(rf"{CMS_URL}(/cms/password_reset/confirm/\S+)", message.body)
    assert match
    assert html.count(f'href="{match.group(0)}"') >= 2
    assert Client().get(match.group(1), follow=True).context["validlink"]


def test_cms_password_reset_without_a_base_url(settings, editor, mailoutbox):
    settings.WAGTAILADMIN_BASE_URL = None

    Client().post("/cms/password_reset/", {"email": editor.email})

    [message] = mailoutbox
    match = re.search(r"http://\S+/cms/password_reset/confirm/\S+", message.body)
    assert match
    assert f'href="{match.group(0)}"' in message.alternatives[0][0]
