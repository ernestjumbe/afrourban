"""Shared helpers for the infrastructure tests (run with `task test:infra`).

Tests that need Docker are skipped when no Docker daemon answers, so the suite still
runs (partly) on a machine without it. CI has Docker.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SWARM = ROOT / "infra" / "swarm"


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        result = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


requires_docker = pytest.mark.skipif(
    not docker_available(), reason="needs a running Docker daemon"
)
