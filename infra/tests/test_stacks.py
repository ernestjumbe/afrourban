"""Check the Swarm stack files (infra/swarm/*.stack.yml).

`docker stack config` merges and interpolates a stack file exactly as
`docker stack deploy` would, without needing a Swarm. It fails on a missing required
variable or an invalid file. The dummy values below stand in for what deploy.sh sets.
"""

import os
import subprocess

import pytest
import yaml

from conftest import SWARM, requires_docker

DUMMY_ENV = {
    # app.stack.yml
    "COLOR": "blue",
    "RELEASE_ID": "v0.0.0-test",
    "BACKEND_IMAGE": "ghcr.io/ernestjumbe/afrourban-backend:sha-test",
    "FRONTEND_IMAGE": "ghcr.io/ernestjumbe/afrourban-frontend:sha-test",
    "BACKEND_ENV_SECRET": "afrourban_backend_env_test",
    "FRONTEND_ENV_SECRET": "afrourban_frontend_env_test",
    "LOAD_ENV_CONFIG": "afrourban_load_env_test",
    # edge.stack.yml
    "ACTIVE_COLOR": "blue",
    "APP_HOSTNAMES": "afrourban.example.test",
    "PRIMARY_HOSTNAME": "afrourban.example.test",
    "REDIRECT_HOSTNAMES": "www.afrourban.example.test",
    "ADMIN_HOSTNAME": "admin.afrourban.example.test",
    "GATEWAY_CONFIG": "afrourban_gateway_test",
    "TUNNEL_TOKEN_SECRET": "afrourban_tunnel_token_test",
    # data.stack.yml
    "VALKEY_PASSWORD_SECRET": "afrourban_valkey_password_test",
}

STACKS = ["app.stack.yml", "edge.stack.yml", "data.stack.yml"]


def load(name: str) -> dict:
    return yaml.safe_load((SWARM / name).read_text())


def stack_config(name: str, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["docker", "stack", "config", "-c", str(SWARM / name)],
        capture_output=True,
        text=True,
        cwd=SWARM,
        env={"PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "/tmp"), **env},
        timeout=60,
    )


@requires_docker
@pytest.mark.parametrize("name", STACKS)
def test_stack_config_renders(name):
    result = stack_config(name, DUMMY_ENV)
    assert result.returncode == 0, result.stderr
    rendered = yaml.safe_load(result.stdout)
    assert rendered["services"]


@requires_docker
def test_app_stack_refuses_a_missing_image():
    env = {k: v for k, v in DUMMY_ENV.items() if k != "BACKEND_IMAGE"}
    result = stack_config("app.stack.yml", env)
    assert result.returncode != 0
    assert "BACKEND_IMAGE is required" in result.stderr


@pytest.mark.parametrize("name", STACKS)
def test_no_stack_publishes_a_port(name):
    # Traffic only enters through the Cloudflare tunnel (cloudflared dials out).
    for service_name, service in load(name)["services"].items():
        assert "ports" not in service, f"{name}: {service_name} publishes ports"


def test_app_stack_shape():
    services = load("app.stack.yml")["services"]
    assert set(services) == {"backend", "celery-worker", "celery-beat", "frontend"}
    for name, service in services.items():
        assert "volumes" not in service, f"{name} mounts a volume (media lives in Spaces)"
        limit = service["deploy"]["resources"]["limits"]["memory"]
        # The worker resizes images, which needs more memory than serving requests.
        expected = {"celery-beat": "256M", "celery-worker": "1G"}.get(name, "512M")
        assert limit == expected, name
    # Workers and beat start stopped; deploy.sh hands them over after the switch.
    assert services["celery-worker"]["deploy"]["replicas"] == "${WORKER_REPLICAS:-0}"
    assert services["celery-beat"]["deploy"]["replicas"] == "${BEAT_REPLICAS:-0}"
    assert services["celery-beat"]["deploy"]["update_config"]["order"] == "stop-first"
    assert services["backend"]["networks"]["app"]["aliases"] == ["backend-${COLOR}"]
    assert services["frontend"]["networks"]["app"]["aliases"] == ["frontend-${COLOR}"]
    assert "/livez" in " ".join(services["backend"]["healthcheck"]["test"])
    assert "/api/live" in " ".join(services["frontend"]["healthcheck"]["test"])
    assert services["frontend"]["environment"]["API_URL"] == "http://backend:8000/api/v1"
    assert services["backend"]["environment"]["DJANGO_ENV"] == "production"


def test_data_stack_valkey_settings():
    valkey = load("data.stack.yml")["services"]["valkey"]
    script = valkey["command"][0]
    assert "--maxmemory 256mb --maxmemory-policy noeviction" in script
    # The password is read from the secret inside the container, never put on the
    # command line.
    assert "/run/secrets/valkey_password" in script
    assert valkey["deploy"]["resources"]["limits"]["memory"] == "384M"
    assert valkey["networks"]["blue"]["aliases"] == ["valkey"]
    assert valkey["networks"]["green"]["aliases"] == ["valkey"]


def test_edge_stack_joins_both_colours():
    gateway = load("edge.stack.yml")["services"]["gateway"]
    assert set(gateway["networks"]) == {"edge", "blue", "green"}
    assert "volumes" not in gateway
