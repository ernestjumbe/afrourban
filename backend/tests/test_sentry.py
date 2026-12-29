"""Error reports do not say who bookmarked an event or a quiz, or which address somebody
looks for.

Reports are made by the real SDK and caught just before they would be sent.
"""

from __future__ import annotations

import json
import logging
import socket
import threading
from collections.abc import Callable, Iterator
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest
import sentry_sdk
from django.core.cache import cache
from django.db import IntegrityError, connection
from django.utils import timezone
from rest_framework.test import APIClient
from sentry_sdk.envelope import Envelope
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.transport import Transport

from apps.events.models import Event, EventBookmark
from apps.events.services import event_update
from apps.events.tests.factories import EventBookmarkFactory, EventFactory
from apps.notifications.models import Notification
from apps.places import geoapify
from apps.quizzes.models import Quiz, QuizBookmark
from apps.quizzes.tests.factories import QuizBookmarkFactory
from apps.users.models import CustomUser
from apps.users.tests.factories import UserFactory
from config.sentry import sentry_init

# Unlike any other number in a report. Not in a local variable of a test, because
# the report has those too.
HOLDER_ID = 987_654_321
DETAIL = f"DETAIL:  Key (recipient_id)=({HOLDER_ID}) is not present in table."

Reports = list[dict[str, Any]]


class _Caught(Transport):
    """Keeps the reports instead of sending them."""

    def __init__(self, reports: Reports) -> None:
        super().__init__()
        self.reports = reports
        self.sent: list[bytes] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        self.sent.append(envelope.serialize())
        event = envelope.get_event()
        if event is not None:
            self.reports.append(dict(event))


@pytest.fixture
def reports() -> Iterator[Reports]:
    caught: Reports = []
    scope = sentry_sdk.get_global_scope()
    before = scope.client
    with sentry_sdk.isolation_scope():
        sentry_init(
            dsn="https://key@sentry.example.test/1",
            transport=_Caught(caught),
            # Off in production, where a failed removal is only in the server's log.
            # On here, so that the filter holds when somebody turns it on.
            integrations=[LoggingIntegration(event_level=logging.ERROR)],
        )
        yield caught
        sentry_sdk.get_client().close()
        scope.set_client(before)


@pytest.fixture
def event() -> Event:
    event = EventFactory.create(start_at=timezone.now() + timedelta(days=7))
    EventBookmarkFactory.create(event=event, user=UserFactory.create(pk=HOLDER_ID))
    return event


def _refuse_notifications(execute: Any, sql: str, params: Any, *args: Any) -> Any:
    """Fail as PostgreSQL does, with the row in the text of the error."""

    if sql.startswith("INSERT INTO") and Notification._meta.db_table in sql:
        raise IntegrityError(f"violates foreign key constraint\n{DETAIL}")
    return execute(sql, params, *args)


def _rename(event: Event) -> None:
    event_update(event=event, actor=event.owner, title="Another title")


def _frames(report: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        frame
        for error in report["exception"]["values"]
        for frame in error["stacktrace"]["frames"]
    ]


def _fail(method: str, url: str, *, caller: CustomUser, table: str) -> None:
    """Send a request whose queries on this table fail."""

    def refuse(execute: Any, sql: str, params: Any, *args: Any) -> Any:
        if f'"{table}"' in sql:
            raise IntegrityError("refused")
        return execute(sql, params, *args)

    client = APIClient(raise_request_exception=False)
    client.force_authenticate(caller)
    with connection.execute_wrapper(refuse):
        assert client.generic(method.upper(), url).status_code == 500


def _assert_names_nobody(reports: Reports, caller: CustomUser) -> None:
    [report] = reports
    text = json.dumps(report)
    assert str(HOLDER_ID) not in text
    assert caller.email not in text


@pytest.mark.django_db
def test_a_failed_change_names_nobody(reports: Reports, event: Event) -> None:
    with connection.execute_wrapper(_refuse_notifications):
        try:
            _rename(event)
        except IntegrityError as error:
            sentry_sdk.capture_exception(error)

    [report] = reports
    assert str(HOLDER_ID) not in json.dumps(report)
    # What went wrong, and where, is still there.
    assert report["exception"]["values"][-1]["value"] == (
        "violates foreign key constraint [Filtered]"
    )
    assert "event_change_notify" in [frame["function"] for frame in _frames(report)]


@pytest.mark.django_db
def test_a_failed_removal_names_nobody(
    reports: Reports,
    event: Event,
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    with connection.execute_wrapper(_refuse_notifications):
        with django_capture_on_commit_callbacks(execute=True):
            event.delete()

    [report] = reports
    assert "in on_commit()" in report["logentry"]["message"]
    assert str(HOLDER_ID) not in json.dumps(report)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method", "path", "table"),
    [
        ("post", "{event_id}/bookmark/", EventBookmark._meta.db_table),
        ("delete", "{event_id}/bookmark/", EventBookmark._meta.db_table),
        ("get", "bookmarks/", EventBookmark._meta.db_table),
        # Before the bookmark service runs.
        ("post", "{event_id}/bookmark/", Event._meta.db_table),
        # Says whether the caller bookmarked it.
        ("get", "{event_id}/", Event._meta.db_table),
    ],
)
def test_a_failed_events_request_does_not_name_the_caller(
    reports: Reports, event: Event, method: str, path: str, table: str
) -> None:
    holder = event.bookmarks.get().user
    url = "/api/v1/events/" + path.format(event_id=event.pk)

    _fail(method, url, caller=holder, table=table)

    _assert_names_nobody(reports, holder)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method", "path", "table"),
    [
        ("get", "bookmarks/", QuizBookmark._meta.db_table),
        ("get", "{quiz_id}/bookmark/", QuizBookmark._meta.db_table),
        ("post", "{quiz_id}/bookmark/", QuizBookmark._meta.db_table),
        ("delete", "{quiz_id}/bookmark/", QuizBookmark._meta.db_table),
        # Before the bookmark service runs.
        ("post", "{quiz_id}/bookmark/", Quiz._meta.db_table),
    ],
)
def test_a_failed_quiz_bookmark_request_does_not_name_the_caller(
    reports: Reports, method: str, path: str, table: str
) -> None:
    bookmark = QuizBookmarkFactory.create(user=UserFactory.create(pk=HOLDER_ID))
    url = "/api/v1/quizzes/" + path.format(quiz_id=bookmark.quiz_id)

    _fail(method, url, caller=bookmark.user, table=table)

    _assert_names_nobody(reports, bookmark.user)


@pytest.mark.django_db
def test_a_later_error_does_not_bring_the_queries_values(
    reports: Reports, event: Event
) -> None:
    _rename(event)
    sentry_sdk.capture_exception(ValueError("something else"))

    [report] = reports
    queries = [crumb["message"] for crumb in report["breadcrumbs"]["values"]]
    assert any(Notification._meta.db_table in query for query in queries)
    assert str(HOLDER_ID) not in json.dumps(report)


def test_an_error_at_the_commit_has_no_row_values(reports: Reports) -> None:
    def commit() -> None:
        text = f"violates foreign key constraint\n{DETAIL}"
        copies = [IntegrityError(text)]
        raise copies[0]

    try:
        commit()
    except IntegrityError as error:
        sentry_sdk.capture_exception(error)

    [report] = reports
    assert str(HOLDER_ID) not in json.dumps(report)


def test_other_reports_keep_their_variables(reports: Reports) -> None:
    def fail() -> None:
        quiz_title = "Highlife legends"
        raise ValueError(f"no questions in {quiz_title}")

    try:
        fail()
    except ValueError as error:
        sentry_sdk.capture_exception(error)

    [report] = reports
    assert _frames(report)[-1]["vars"]["quiz_title"] == "'Highlife legends'"


class _Geoapify(BaseHTTPRequestHandler):
    """Geoapify on this computer, so that Sentry sees a real request."""

    status = 200
    seen: list[dict[str, str]] = []

    def do_GET(self) -> None:
        self.seen.append({name.lower(): text for name, text in self.headers.items()})
        body = b'{"results": []}'
        self.send_response(self.status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: Any) -> None:
        pass


@pytest.fixture
def address_search(
    monkeypatch: pytest.MonkeyPatch, settings: Any
) -> Iterator[type[_Geoapify]]:
    server = HTTPServer(("127.0.0.1", 0), _Geoapify)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(_Geoapify, "seen", [])
    monkeypatch.setattr(
        "urllib3.util.connection.create_connection",
        lambda address, *args, **options: socket.create_connection(
            ("127.0.0.1", server.server_port), timeout=5
        ),
    )
    monkeypatch.setattr(
        geoapify,
        "AUTOCOMPLETE_URL",
        "http://api-eu.geoapify.com/v1/geocode/autocomplete",
    )
    settings.GEOAPIFY_API_KEY = "very-secret-key"
    cache.clear()
    yield _Geoapify
    server.shutdown()
    server.server_close()
    cache.clear()


# Not in a test's own variables, because reports have those too.
SEARCH = "Hemmeligvej 7"
SEARCH_WORD = SEARCH.split()[0]


def _look_for_address() -> None:
    try:
        geoapify.address_autocomplete(text=SEARCH)
    except geoapify.AddressSearchUnavailable:
        pass


def test_a_later_error_does_not_bring_the_typed_address(
    reports: Reports, address_search: type[_Geoapify]
) -> None:
    _look_for_address()
    sentry_sdk.capture_exception(ValueError("something else"))

    [report] = reports
    [crumb] = [
        crumb
        for crumb in report["breadcrumbs"]["values"]
        if crumb.get("category") == "httplib"
    ]
    # That there was a request, and how it went, is still there.
    assert crumb["data"]["url.full"].endswith("/v1/geocode/autocomplete")
    assert crumb["data"]["http.response.status_code"] == 200
    text = json.dumps(report)
    assert SEARCH_WORD not in text
    assert "very-secret-key" not in text


def test_traces_do_not_hold_the_typed_address(
    reports: Reports, address_search: type[_Geoapify]
) -> None:
    client = sentry_sdk.get_client()
    client.options["traces_sample_rate"] = 1.0
    with sentry_sdk.start_span(name="request", parent_span=None):
        _look_for_address()
    client.flush()

    transport = client.transport
    assert isinstance(transport, _Caught)
    sent = b"".join(transport.sent).decode()
    assert "/v1/geocode/autocomplete" in sent
    assert SEARCH_WORD not in sent
    assert "very-secret-key" not in sent
    [headers] = address_search.seen
    assert not {"sentry-trace", "baggage", "traceparent"} & set(headers)


@pytest.mark.django_db
def test_an_error_while_searching_holds_no_variables(
    reports: Reports,
    address_search: type[_Geoapify],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(result: Any) -> None:
        raise RuntimeError("broken")

    monkeypatch.setattr(geoapify, "_request", lambda text: [{"street": text}])
    monkeypatch.setattr(geoapify, "_read", broken)
    try:
        geoapify.address_autocomplete(text=SEARCH)
    except RuntimeError as error:
        sentry_sdk.capture_exception(error)

    [report] = reports
    assert "address_autocomplete" in [frame["function"] for frame in _frames(report)]
    assert SEARCH_WORD not in json.dumps(report)
