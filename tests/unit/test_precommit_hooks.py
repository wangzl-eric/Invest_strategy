"""The commit hooks must not depend on which Python the shell happens to put first (TOOL-7, DX59)."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WRAPPER = ROOT / "scripts" / "hook_python.sh"


def _hooks():
    config = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
    return [hook for repo in config["repos"] for hook in repo["hooks"]]


@pytest.mark.unit
def test_local_hooks_run_through_a_script():
    entries = [h["entry"] for h in _hooks() if h.get("language") == "system"]
    assert entries
    for entry in entries:
        script = entry.split()[0]
        assert script.startswith("scripts/") and os.access(
            ROOT / script, os.X_OK
        ), entry


@pytest.mark.unit
def test_no_hook_pins_an_interpreter():
    pinned = [h["id"] for h in _hooks() if "language_version" in h]
    assert not pinned, "a pinned interpreter must exist on every shell that commits"


def _executable(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return path


def _run_wrapper(tmp_path: Path, python3_body: str) -> str:
    _executable(tmp_path / "bin/python3", python3_body)
    conda = _executable(tmp_path / "conda/bin/conda", 'echo "conda $*"')
    env = {
        "HOME": str(tmp_path),
        "PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin",
        "IBKR_CONDA": str(conda),
    }
    done = subprocess.run(
        [str(WRAPPER), "check.py"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


@pytest.mark.unit
def test_wrapper_uses_a_python3_that_has_the_libraries(tmp_path):
    assert (
        _run_wrapper(tmp_path, '[ "$1" = "-c" ] || echo "python3 $*"')
        == "python3 check.py"
    )


@pytest.mark.unit
def test_wrapper_falls_back_to_the_project_env(tmp_path):
    out = _run_wrapper(tmp_path, "exit 1")
    assert out == "conda run -n ibkr-analytics --no-capture-output python check.py"
