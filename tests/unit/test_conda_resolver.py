"""Launchers follow the shell's conda, or ``IBKR_CONDA`` (scripts/conda_env.sh)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[2]
RESOLVER = REPO / "scripts" / "conda_env.sh"


def _fake_conda(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n")
    path.chmod(0o755)
    return path


def _resolve(home: Path, path: str = "/usr/bin:/bin", **env: str):
    return subprocess.run(
        [shutil.which("bash") or "/bin/bash", "-c", f'source "{RESOLVER}"; ibkr_conda'],
        env={"HOME": str(home), "PATH": path, **env},
        capture_output=True,
        text=True,
    )


def test_with_nothing_set_the_anaconda_install_still_wins(tmp_path):
    old = _fake_conda(tmp_path / "opt/anaconda3/bin/conda")
    _fake_conda(tmp_path / "miniforge3/bin/conda")
    assert _resolve(tmp_path).stdout.strip() == str(old)


def test_the_shell_then_the_path_then_the_variable(tmp_path):
    _fake_conda(tmp_path / "opt/anaconda3/bin/conda")
    shell = _fake_conda(tmp_path / "shell/bin/conda")
    on_path = _fake_conda(tmp_path / "onpath/conda")
    forced = _fake_conda(tmp_path / "forced/conda")
    path = f"{on_path.parent}:/usr/bin:/bin"

    assert _resolve(tmp_path, path).stdout.strip() == str(on_path)
    assert _resolve(tmp_path, path, CONDA_EXE=str(shell)).stdout.strip() == str(shell)
    got = _resolve(tmp_path, path, CONDA_EXE=str(shell), IBKR_CONDA=str(forced))
    assert got.stdout.strip() == str(forced)


def test_a_wrong_ibkr_conda_is_an_error_not_a_fallback(tmp_path):
    _fake_conda(tmp_path / "opt/anaconda3/bin/conda")
    got = _resolve(tmp_path, IBKR_CONDA=str(tmp_path / "missing/conda"))
    assert got.returncode != 0 and got.stdout == ""
    assert "IBKR_CONDA" in got.stderr


def test_only_the_resolver_names_a_conda_install():
    files = [
        *REPO.glob("bin/*.sh"),
        *REPO.glob("scripts/*.sh"),
        *REPO.glob("scripts/*.plist"),
        REPO / "pyrightconfig.json",
    ]
    named = [
        f.name
        for f in files
        if "anaconda3" in f.read_text() or "miniforge3" in f.read_text()
    ]
    assert named == ["conda_env.sh"]
