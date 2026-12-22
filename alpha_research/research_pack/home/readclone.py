"""The reading clone JupyterLab serves (G232): a separate clone of the repository that only ever fast-forwards.

The owner opens an EDA's notebook in JupyterLab from ``~/PA Investment/Invest_strategy_read`` (default; set
``RESEARCH_READING_CLONE``). That clone is not the main checkout and not the jobs clone: nothing else runs from it and
nothing is written into those two. :func:`sync` brings it to ``origin/main`` **only when it is clean**. A notebook the owner
changed there stays as they left it: the sync skips, and the home page names the files in red. It never resets,
stashes, checks out over or deletes anything.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

DEFAULT = Path.home() / "PA Investment" / "Invest_strategy_read"
LAB = "http://localhost:8888"


@dataclass
class Status:
    state: str = "unknown"  # current | updated | dirty | missing | error | unknown
    dirty: List[str] = field(
        default_factory=list
    )  # tracked files the owner changed in the clone
    detail: str = ""
    sha: str = ""


def clone_path() -> Path:
    return Path(os.environ.get("RESEARCH_READING_CLONE") or DEFAULT)


def _git(clone: Path, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(clone), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def sync(clone: Optional[Path] = None) -> Status:
    """Fetch, then fast-forward the clone to ``origin/main`` when it has no changes of its own."""
    clone = Path(clone) if clone else clone_path()
    if not (clone / ".git").exists():
        return Status("missing", detail=f"no reading clone at {clone.name}")
    try:
        got = _git(clone, "fetch", "-q", "origin", "main")
        if got.returncode:
            return Status("error", detail=f"fetch: {got.stderr.strip()[:200]}")
        dirty = [
            line[3:].strip()
            for line in _git(
                clone, "status", "--porcelain", "--untracked-files=no"
            ).stdout.splitlines()
        ]
        head = _git(clone, "rev-parse", "HEAD").stdout.strip()
        target = _git(clone, "rev-parse", "origin/main").stdout.strip()
        if dirty:
            return Status(
                "dirty",
                dirty,
                "your changes in the reading clone are kept; it is not updated",
                head,
            )
        if head == target:
            return Status("current", sha=head)
        ff = _git(clone, "merge", "--ff-only", "origin/main")
        if ff.returncode:
            return Status(
                "error",
                detail=f"fast-forward refused: {ff.stderr.strip()[:200]}",
                sha=head,
            )
        return Status("updated", sha=target)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return Status("error", detail=str(exc)[:200])


def create(source_repo: Path, clone: Optional[Path] = None) -> Path:
    """Make the clone from the main checkout's ``origin`` URL (the setup script calls this; it is never called by the server)."""
    clone = Path(clone) if clone else clone_path()
    url = subprocess.run(
        ["git", "-C", str(source_repo), "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    subprocess.run(["git", "clone", "-q", url, str(clone)], check=True)
    return clone
