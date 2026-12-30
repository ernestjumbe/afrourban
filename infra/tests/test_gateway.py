"""Exercise the Swarm gateway template (infra/swarm/nginx/gateway.conf.template).

The nginx image renders the template with envsubst at start-up exactly as in
infra/swarm/edge.stack.yml. Stand-in upstreams answer as frontend-blue and backend-blue
on an isolated Docker network, and requests are sent from inside the gateway container.

Routing rules under test (docs/features/infrastructure/design.md, FR-18):
  - the public host reaches only the frontend, never the backend (BFF rule)
  - www redirects to the primary host
  - the admin host needs Cloudflare Access's header, and serves only /admin/, /cms/,
    /documents/, /static/, the staff quiz API (except publishing) and its sign-in
  - unknown hosts get no answer (444)
  - every answer from a routed host carries X-Afrourban-Color
"""

import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import pytest

from conftest import SWARM, docker_available

IMAGE = "nginx:1.28-alpine"
APP_HOST = "afrourban.example.test"
WWW_HOST = "www.afrourban.example.test"
ADMIN_HOST = "admin.afrourban.example.test"
ACCESS_HEADER = {"Cf-Access-Jwt-Assertion": "header.payload.signature"}
TEMPLATE = SWARM / "nginx" / "gateway.conf.template"
ENVSUBST_FILTER = (
    "^(ACTIVE_COLOR|ADMIN_HOSTNAME|APP_HOSTNAMES|PRIMARY_HOSTNAME|REDIRECT_HOSTNAMES)$"
)

UPSTREAMS = """
client_max_body_size 0;
server {
    listen 3000;
    add_header X-Upstream frontend always;
    location / { return 200 "frontend"; }
}
server {
    listen 8000;
    add_header X-Upstream backend always;
    add_header X-Seen-Uri $request_uri always;
    add_header X-Seen-Proto $http_x_forwarded_proto always;
    location / { return 200 "backend"; }
}
"""


def docker(*args: str) -> str:
    return subprocess.check_output(
        ["docker", *args], text=True, stderr=subprocess.STDOUT
    ).strip()


class Gateway:
    def __init__(self, container: str):
        self.container = container

    def request(self, path: str, host: str, headers: dict | None = None, port: int = 80):
        """Returns (status, lower-cased headers, body) as seen from inside the gateway.

        A closed connection (nginx 444) is returned as status 444.
        """
        command = [
            "docker", "exec", self.container, "curl", "--silent", "--show-error",
            "--include", "--path-as-is", "--http1.1", "--max-time", "3",
            "--header", f"Host: {host}",
        ]
        for key, value in (headers or {}).items():
            command.extend(["--header", f"{key}: {value}"])
        command.append(f"http://127.0.0.1:{port}{path}")
        completed = subprocess.run(command, capture_output=True, text=True, timeout=15)
        if completed.returncode == 52:  # curl: empty reply from server
            return 444, {}, ""
        if completed.returncode:
            raise OSError(completed.stderr)
        head, _, body = completed.stdout.replace("\r\n", "\n").partition("\n\n")
        lines = head.split("\n")
        status = int(lines[0].split()[1])
        parsed = {}
        for line in lines[1:]:
            key, _, value = line.partition(":")
            parsed[key.strip().lower()] = value.strip()
        return status, parsed, body


@pytest.fixture(scope="module")
def gateway():
    if not docker_available():
        pytest.skip("needs a running Docker daemon")
    network = f"afrourban-gateway-test-{uuid.uuid4().hex[:12]}"
    containers: list[str] = []
    docker("network", "create", network)
    with tempfile.TemporaryDirectory() as temp:
        upstream_conf = Path(temp) / "upstream.conf"
        upstream_conf.write_text(UPSTREAMS)
        try:
            containers.append(
                docker(
                    "run", "-d", "--network", network,
                    "--network-alias", "frontend-blue", "--network-alias", "backend-blue",
                    "-v", f"{upstream_conf}:/etc/nginx/conf.d/default.conf:ro", IMAGE,
                )
            )
            container = docker(
                "run", "-d", "--network", network,
                "-e", "ACTIVE_COLOR=blue",
                "-e", f"ADMIN_HOSTNAME={ADMIN_HOST}",
                "-e", f"APP_HOSTNAMES={APP_HOST}",
                "-e", f"PRIMARY_HOSTNAME={APP_HOST}",
                "-e", f"REDIRECT_HOSTNAMES={WWW_HOST}",
                "-e", f"NGINX_ENVSUBST_FILTER={ENVSUBST_FILTER}",
                "-v", f"{TEMPLATE}:/etc/nginx/templates/default.conf.template:ro",
                IMAGE,
            )
            containers.append(container)
            gw = Gateway(container)
            _wait_until_ready(gw)
            yield gw
        finally:
            for name in containers:
                subprocess.run(["docker", "rm", "-f", name], capture_output=True)
            subprocess.run(["docker", "network", "rm", network], capture_output=True)


def _wait_until_ready(gw: Gateway) -> None:
    # The request helper runs curl inside the gateway container; install it if the image
    # lacks it (the gateway in Swarm never needs it).
    subprocess.run(
        ["docker", "exec", gw.container, "sh", "-c", "command -v curl || apk add --no-cache -q curl"],
        capture_output=True, text=True, timeout=120, check=True,
    )
    last_error: Exception | None = None
    for _ in range(50):
        try:
            status, _, _ = gw.request("/", APP_HOST)
            if status == 200:
                return
            last_error = RuntimeError(f"gateway answered HTTP {status}")
        except (OSError, subprocess.SubprocessError) as error:
            last_error = error
        time.sleep(0.2)
    logs = subprocess.run(["docker", "logs", gw.container], capture_output=True, text=True)
    raise RuntimeError(f"test gateway did not become ready:\n{logs.stderr}") from last_error


def test_rendered_config_passes_nginx_t(gateway):
    output = subprocess.run(
        ["docker", "exec", gateway.container, "nginx", "-t"],
        capture_output=True, text=True,
    )
    assert output.returncode == 0, output.stderr
    rendered = docker("exec", gateway.container, "cat", "/etc/nginx/conf.d/default.conf")
    # envsubst replaced our variables and left nginx's own ($host, $request_uri) alone.
    assert "${" not in rendered
    assert "$request_uri" in rendered and "$host" in rendered


def test_healthz_reports_the_active_colour(gateway):
    status, _, body = gateway.request("/healthz", "anything", port=8080)
    assert status == 200
    assert body.strip() == "ok blue"


@pytest.mark.parametrize(
    "path",
    ["/", "/events", "/api/live", "/api/health", "/api/v1/health/", "/api/v1/auth/token/", "/api/v1/admin/quizzes/", "/admin/", "/cms/", "/documents/1/x.pdf", "/static/x.css"],
)
def test_public_host_only_ever_reaches_the_frontend(gateway, path):
    status, headers, body = gateway.request(path, APP_HOST, ACCESS_HEADER)
    assert status == 200
    assert headers.get("x-upstream") == "frontend"
    assert body == "frontend"
    assert headers.get("x-afrourban-color") == "blue"


def test_www_redirects_to_the_primary_host(gateway):
    status, headers, _ = gateway.request("/events?page=2", WWW_HOST)
    assert status == 301
    assert headers["location"] == f"https://{APP_HOST}/events?page=2"
    assert headers.get("x-afrourban-color") == "blue"


def test_unknown_host_gets_no_answer(gateway):
    status, headers, _ = gateway.request("/", "evil.example.test")
    assert status == 444
    assert "x-upstream" not in headers


@pytest.mark.parametrize(
    "path",
    [
        "/admin/", "/cms/", "/documents/1/terms.pdf", "/static/admin/css/base.css", "/",
        "/api/v1/admin/quizzes/questions/", "/api/v1/auth/token/",
    ],
)
def test_admin_host_without_access_header_is_refused(gateway, path):
    status, headers, _ = gateway.request(path, ADMIN_HOST)
    assert status == 403
    assert "x-upstream" not in headers


@pytest.mark.parametrize(
    "path",
    [
        "/admin/",
        "/admin/login/?next=/admin/",
        "/static/admin/css/base.css",
        "/cms/",
        "/cms/pages/3/edit/",
        "/documents/1/terms.pdf",
        "/static/wagtailadmin/css/core.css",
    ],
)
def test_admin_paths_reach_the_backend_with_access_header(gateway, path):
    status, headers, body = gateway.request(path, ADMIN_HOST, ACCESS_HEADER)
    assert status == 200
    assert body == "backend"
    assert headers["x-seen-uri"] == path
    assert headers["x-seen-proto"] == "https"
    assert headers.get("x-afrourban-color") == "blue"


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/auth/token/",
        "/api/v1/admin/quizzes/",
        "/api/v1/admin/quizzes/questions/?page=2&search=E.T.%20Mensah",
        "/api/v1/admin/quizzes/questions/68/choices/",
        "/api/v1/admin/quizzes/questions/68/activate/",
        "/api/v1/admin/quizzes/9/",
        "/api/v1/admin/quizzes/9/questions/",
    ],
)
def test_quiz_tool_paths_reach_the_backend_with_access_header(gateway, path):
    status, headers, body = gateway.request(path, ADMIN_HOST, ACCESS_HEADER)
    assert status == 200
    assert body == "backend"
    assert headers["x-seen-uri"] == path
    assert headers["x-seen-proto"] == "https"


@pytest.mark.parametrize(
    "path",
    [
        # Near the two allowed paths, but not them.
        "/api/v1/auth/token",
        "/api/v1/auth/token/refresh/",
        "/api/v1/auth/token/verify/",
        "/api/v1/auth/register/",
        "/api/v1/admin/quizzes",
        "/api/v1/admin/quizzesx/",
        "/api/v1/admin/users/",
        "/api/v1/quizzes/",
        "/x/api/v1/auth/token/",
        "/API/v1/auth/token/",
        # Leaving an allowed path.
        "/api/v1/admin/quizzes/../users/",
        "/api/v1/admin/quizzes/%2e%2e/users/",
        "/api/v1/admin/quizzes/..%2fusers/",
        "/api/v1/admin/quizzes%2f..%2fusers/",
        "/api/v1/auth/token/../register/",
        # Arriving at an allowed path in disguise: nginx and Django could disagree.
        "/api/v1/quizzes/../admin/quizzes/",
        "/api/v1/users/%2e%2e/auth/token/",
        "/admin/../api/v1/auth/token/",
        "/api/v1/auth%2ftoken/",
        "/api/v1//auth/token/",
        "/api/v1/auth/token/%0a",
        "/api/v1/admin/quizzes/%252e%252e/users/",
        "/api/v1/admin/quizzes/./questions/",
    ],
)
def test_nothing_else_of_the_api_is_reachable(gateway, path):
    status, headers, _ = gateway.request(path, ADMIN_HOST, ACCESS_HEADER)
    assert status == 404
    assert "x-upstream" not in headers


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/admin/quizzes/9/publish/",
        "/api/v1/admin/quizzes/9/publish",
        "/api/v1/admin/quizzes/9/unpublish/",
        "/api/v1/admin/quizzes/9/publish/?x=1",
        "/api/v1/admin/quizzes/9/%70ublish/",
        "/api/v1/admin/quizzes/9//publish/",
        "/api/v1/admin/quizzes/9/questions/../publish/",
        "/api/v1/admin/quizzes/9%2fpublish/",
    ],
)
def test_the_quiz_tool_cannot_publish(gateway, path):
    """People publish, in the Django admin."""
    status, headers, _ = gateway.request(path, ADMIN_HOST, ACCESS_HEADER)
    assert status == 403
    assert "x-upstream" not in headers


def test_publishing_in_the_django_admin_is_not_affected(gateway):
    status, headers, _ = gateway.request(
        "/admin/quizzes/quiz/9/change/", ADMIN_HOST, ACCESS_HEADER
    )
    assert status == 200
    assert headers["x-upstream"] == "backend"


def test_admin_root_redirects_to_admin(gateway):
    status, headers, _ = gateway.request("/", ADMIN_HOST, ACCESS_HEADER)
    assert status == 302
    assert headers["location"].endswith("/admin/")


@pytest.mark.parametrize(
    "path",
    ["/api/v1/health/", "/api/live", "/events", "/administrator", "/admin/../api/v1/health/", "/cmsx", "/legal/terms"],
)
def test_admin_host_serves_nothing_else(gateway, path):
    status, headers, _ = gateway.request(path, ADMIN_HOST, ACCESS_HEADER)
    assert status == 404
    assert "x-upstream" not in headers


@pytest.mark.parametrize(
    ("host", "path", "megabytes", "expected"),
    [
        (ADMIN_HOST, "/admin/quizzes/question/add/", 12, 200),
        (ADMIN_HOST, "/admin/quizzes/question/add/", 44, 200),
        (ADMIN_HOST, "/admin/quizzes/question/add/", 46, 413),
        (APP_HOST, "/account/profile", 10, 200),
        (APP_HOST, "/account/profile", 12, 413),
    ],
)
def test_body_limits(gateway, host, path, megabytes, expected):
    """Staff send up to four 10 MB pictures in one form; the public site stays at 11 MB."""
    script = (
        f"head -c {megabytes * 1024 * 1024} /dev/zero | curl --silent --output /dev/null "
        "--write-out '%{http_code}' --http1.1 --max-time 20 --header 'Expect:' "
        f"--header 'Host: {host}' --header 'Cf-Access-Jwt-Assertion: header.payload.signature' "
        f"--data-binary @- http://127.0.0.1{path}"
    )
    completed = subprocess.run(
        ["docker", "exec", gateway.container, "sh", "-c", script],
        capture_output=True, text=True, timeout=40,
    )
    assert completed.stdout == str(expected), completed.stderr


def test_template_never_proxies_the_public_server_to_the_backend():
    """Static check that also runs without Docker."""
    text = TEMPLATE.read_text()
    servers = text.split("server {")
    app_server = next(block for block in servers if "server_name ${APP_HOSTNAMES};" in block)
    assert "$backend" not in app_server
    assert "8000" not in app_server
    admin_server = next(block for block in servers if "server_name ${ADMIN_HOSTNAME};" in block)
    assert "location / {\n        return 404;" in admin_server
    assert text.count("add_header X-Afrourban-Color") >= 3

