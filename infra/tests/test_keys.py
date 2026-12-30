"""Check the settings allow-lists (infra/swarm/env/*.keys) and `deploy.sh render-env`.

Only names listed in a keys file reach a service. The frontend list must never contain
database, storage, email or Django secrets.
"""

import json
import os
import re
import shutil
import subprocess

import pytest

from conftest import SWARM

DEPLOY = SWARM / "deploy.sh"
BACKEND_KEYS = SWARM / "env" / "backend.keys"
FRONTEND_KEYS = SWARM / "env" / "frontend.keys"
NAME = re.compile(r"^[A-Z][A-Z0-9_]*\??$")
FRONTEND_DENY = ("SQL_", "AWS_", "RESEND", "SECRET_KEY", "VALKEY", "REDIS", "CELERY", "CF_ACCESS",
                 "GEOAPIFY")


def parse(path) -> dict[str, bool]:
    """Returns {name: required} for a keys file, with the same rules as render-env."""
    names: dict[str, bool] = {}
    for line in path.read_text().splitlines():
        entry = line.split("#", 1)[0].strip()
        if not entry:
            continue
        assert NAME.match(entry), f"{path.name}: bad entry {entry!r}"
        name = entry.rstrip("?")
        assert name not in names, f"{path.name}: {name} listed twice"
        names[name] = not entry.endswith("?")
    return names


def test_backend_keys_match_the_shared_contract():
    keys = parse(BACKEND_KEYS)
    required = {name for name, req in keys.items() if req}
    assert required == {
        "DJANGO_ENV", "SECRET_KEY", "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
        "ADMIN_HOSTNAME", "CF_ACCESS_TEAM_DOMAIN", "CF_ACCESS_ADMIN_AUD",
        "SQL_HOST", "SQL_PORT", "SQL_DATABASE", "SQL_USER", "SQL_PASSWORD",
        "REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND",
        "MEDIA_S3_BUCKET", "MEDIA_S3_REGION", "MEDIA_S3_ENDPOINT_URL",
        "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
        "RESEND_API_KEY", "DEFAULT_FROM_EMAIL", "USERS_EMAIL_VERIFICATION_BASE_URL",
    }
    assert {"SENTRY_DSN", "SQL_SSLMODE", "GUNICORN_WORKERS"} <= set(keys) - required
    # Without it, the quiz tool's API paths answer 403 on the admin hostname.
    assert "CF_ACCESS_CONTENT_AUD" in set(keys) - required
    # Without them, address search is off and nothing else changes.
    assert {"GEOAPIFY_API_KEY", "GEOAPIFY_DAILY_LIMIT"} <= set(keys) - required


def test_frontend_keys_hold_no_backend_secrets():
    keys = parse(FRONTEND_KEYS)
    assert {name for name, req in keys.items() if req} == {
        "SITE_URL", "AUTH_SECRET", "AUTH_URL", "AUTH_TRUST_HOST",
    }
    for name in keys:
        assert not name.startswith(FRONTEND_DENY) and not any(
            bad in name for bad in FRONTEND_DENY
        ), f"{name} must not reach the frontend"


needs_jq = pytest.mark.skipif(shutil.which("jq") is None, reason="needs jq")


def render(keys_file, out, secrets: dict, variables: dict | None = None):
    env = {
        "PATH": os.environ["PATH"],
        "SECRETS_JSON": json.dumps(secrets),
        "VARS_JSON": json.dumps(variables or {}),
    }
    return subprocess.run(
        ["bash", str(DEPLOY), "render-env", str(keys_file), str(out)],
        capture_output=True, text=True, env=env, timeout=60,
    )


@needs_jq
def test_render_env_writes_listed_names_only(tmp_path):
    keys = tmp_path / "test.keys"
    keys.write_text("# comment\nREQUIRED_ONE\nFROM_VARS\nOPTIONAL_SET?\nOPTIONAL_MISSING?\n")
    out = tmp_path / "out.env"
    result = render(
        keys, out,
        secrets={"REQUIRED_ONE": "a value with spaces $HOME 'quotes'", "OPTIONAL_SET": "x",
                 "NOT_LISTED": "leak"},
        variables={"FROM_VARS": "from-vars", "REQUIRED_ONE": "loses-to-secret"},
    )
    assert result.returncode == 0, result.stderr
    assert out.read_text().splitlines() == [
        "REQUIRED_ONE=a value with spaces $HOME 'quotes'",
        "FROM_VARS=from-vars",
        "OPTIONAL_SET=x",
    ]
    assert oct(out.stat().st_mode & 0o777) == "0o600"


@needs_jq
def test_render_env_fails_when_a_required_key_is_missing(tmp_path):
    out = tmp_path / "frontend.env"
    result = render(FRONTEND_KEYS, out, secrets={"AUTH_SECRET": "s"}, variables={"SITE_URL": "x"})
    assert result.returncode != 0
    assert "missing in the GitHub Environment" in result.stderr
    assert "AUTH_URL" in result.stderr and "AUTH_TRUST_HOST" in result.stderr
    assert "AUTH_SECRET" not in result.stderr.split("missing", 1)[1]


@needs_jq
def test_render_env_refuses_multiline_values(tmp_path):
    keys = tmp_path / "test.keys"
    keys.write_text("KEY\n")
    result = render(keys, tmp_path / "out.env", secrets={"KEY": "line1\nline2"})
    assert result.returncode != 0
    assert "line break" in result.stderr


def test_load_env_exports_lines_verbatim(tmp_path):
    env_file = tmp_path / "app.env"
    env_file.write_text(
        "# comment\n\nPLAIN=value\nTRICKY=a b $(touch pwned) `id` \"q\"\n"
        "PRESET=from-file\n1BAD=x\n"
    )
    result = subprocess.run(
        ["sh", str(SWARM / "load-env.sh"), "sh", "-c",
         'printf "%s|%s|%s\\n" "$PLAIN" "$TRICKY" "$PRESET"'],
        capture_output=True, text=True, cwd=tmp_path, timeout=30,
        env={"PATH": os.environ["PATH"], "APP_ENV_FILE": str(env_file), "PRESET": "from-env"},
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'value|a b $(touch pwned) `id` "q"|from-env'
    assert not (tmp_path / "pwned").exists()
    assert "ignoring a line" in result.stderr
