"""Integrity checkers: links to git-ignored (local-only) files are not dead links (2026-10-24)."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("name", ["check_ideas_integrity", "check_brain_integrity"])
def test_git_ignored(name):
    mod = _load(name)
    # report PDFs are local-only (.gitignore: knowledge/reports/**/*.pdf), present or not
    assert mod.git_ignored(ROOT / "knowledge/reports/2099/01/not_here.pdf")
    # a missing markdown file is not ignored: a link to it stays a dead link
    assert not mod.git_ignored(ROOT / "knowledge/reports/2099/01/not_here.md")
    assert not mod.git_ignored(ROOT / "knowledge/reports/IDEAS.md")


@pytest.mark.parametrize("name", ["check_ideas_integrity", "check_brain_integrity"])
def test_checkers_pass_on_the_committed_library(name):
    run = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / f"{name}.py")],
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stdout
