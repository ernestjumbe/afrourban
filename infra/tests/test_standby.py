"""deploy.sh: STANDBY=stopped parks the colour that lost the traffic, after a swap too."""

import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "swarm" / "deploy.sh"

# Every step that needs a swarm is replaced; only the order of the steps is under test.
STUBS = """
docker() { echo "docker $*"; }
active_color() { echo green; }
service_exists() { return 0; }
service_label() { echo v0.1.0; }
desired_replicas() { echo 0; }
wait_ready() { echo "ready $1"; }
smoke_color() { echo "smoke $1"; }
switch_traffic() { echo "traffic $1"; }
handover_workers() { echo "workers $1 $2"; }
cmd_switch
"""


def swap(tmp_path: Path, standby: str) -> list[str]:
    source = SCRIPT.read_text().rstrip()
    assert source.endswith('main "$@"')
    script = tmp_path / "swap.sh"
    script.write_text(source.removesuffix('main "$@"') + STUBS)
    result = subprocess.run(
        ["bash", str(script)],
        env={"PATH": os.environ["PATH"], "STANDBY": standby},
        capture_output=True,
        text=True,
        check=True,
    )
    return (result.stdout + result.stderr).splitlines()


def parked(lines: list[str]) -> list[str]:
    return [
        x
        for x in lines
        if x.startswith("docker service scale") and "green_backend=0" in x
    ]


def test_swap_parks_the_old_colour(tmp_path: Path) -> None:
    lines = swap(tmp_path, "stopped")
    assert len(parked(lines)) == 1
    assert "green_frontend=0" in parked(lines)[0]


def test_swap_keeps_a_running_standby(tmp_path: Path) -> None:
    assert parked(swap(tmp_path, "running")) == []
