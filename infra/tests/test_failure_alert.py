"""The emails about failed server checks (infra/ansible/roles/failure_alert)."""

import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

FILES = Path(__file__).resolve().parents[1] / "ansible/roles/failure_alert/files"
AIDE = "aide-check.service"
CLAMAV = "clamav-scan.service"


@pytest.fixture
def alert(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    path = str(FILES / "afrourban-failure-alert")
    loader = importlib.machinery.SourceFileLoader("failure_alert", path)
    spec = importlib.util.spec_from_loader("failure_alert", loader)
    assert spec
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setattr("sys.dont_write_bytecode", True)
    loader.exec_module(module)
    monkeypatch.setenv("ALERT_FROM", "alerts@example.com")
    monkeypatch.setenv("ALERT_TO", "me@example.com")
    return module


def failed(status: int, result: str = "exit-code") -> dict[str, str]:
    return {"Result": result, "ExecMainStatus": str(status)}


def test_changed_files_name_the_updated_packages(
    alert: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(alert, "updated_packages", lambda: ["curl", "openssl"])
    email = alert.build_email(AIDE, failed(5))
    assert email["subject"] == "[AfroUrban server] Files changed on the server"
    assert "curl, openssl" in email["text"]


def test_changed_files_without_updates_are_urgent(
    alert: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(alert, "updated_packages", list)
    assert "look at this today" in alert.describe(AIDE, failed(4))[1]


@pytest.mark.parametrize(
    "state", [failed(17), failed(9, "signal"), failed(0, "timeout")]
)
def test_a_check_that_broke_is_not_called_a_finding(
    alert: ModuleType, state: dict[str, str]
) -> None:
    assert alert.describe(AIDE, state)[0] == "File integrity check did not finish"


def test_a_check_that_never_ran(alert: ModuleType) -> None:
    subject, _ = alert.describe(CLAMAV, failed(0, "success"))
    assert subject == "Virus scan could not start"


def test_virus_count_comes_from_the_newest_log(
    alert: ModuleType, tmp_path: Path
) -> None:
    (tmp_path / "scan-20260101-000000.log").write_text("Infected files: 9\n")
    (tmp_path / "scan-20260102-000000.log").write_text("Infected files: 2\n")
    assert alert.infected_files(str(tmp_path / "scan-*.log")) == 2


@pytest.mark.parametrize(
    ("log", "code"),
    [("Infected files: 0\n", 0), ("Infected files: 1\n", 1), ("cut off", 1), (None, 1)],
)
def test_verdict_fails_unless_the_scan_was_clean(
    tmp_path: Path, log: str | None, code: int
) -> None:
    if log is not None:
        (tmp_path / "scan-20260102-000000.log").write_text(log)
    result = subprocess.run(
        [str(FILES / "afrourban-clamav-verdict"), str(tmp_path)],
        env={"PATH": os.environ["PATH"]},
        capture_output=True,
    )
    assert result.returncode == code
