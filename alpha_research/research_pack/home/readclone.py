"""The reading clone JupyterLab serves (G232, G254): a separate clone of the repository that follows ``origin/main``.

The owner opens an EDA's notebook in JupyterLab from ``~/PA Investment/Invest_strategy_read`` (default; set
``RESEARCH_READING_CLONE``). That clone is not the main checkout and not the jobs clone: nothing else runs from it and
nothing is written into those two.

:func:`sync` always brings it to ``origin/main``. A file changed in the clone stands in the way only when main changed the
same file, and git moves everything else around it. Where both changed it, the clone's version is first saved next to it
under another name (``eda_我的改动_2026-12-22_103241.ipynb``), then the file follows main. So nothing the owner wrote or ran is
lost, and nothing waits for them. JupyterLab rewrites a notebook's metadata when it is merely opened: a notebook whose
cells and outputs are all as committed needs no copy (before G254 that alone stopped every update).
"""

from __future__ import annotations

import fcntl
import json
import os
import subprocess
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator, List, Optional

DEFAULT = Path.home() / "PA Investment" / "Invest_strategy_read"
LAB = "http://localhost:8888"
MINE = "我的改动"  # in the name of every copy kept of the owner's version


@dataclass
class Status:
    state: str = "unknown"  # current | updated | missing | error | unknown
    mine: List[str] = field(
        default_factory=list
    )  # the owner's own versions in the clone, kept next to the file they came from
    detail: str = ""
    sha: str = ""


def clone_path() -> Path:
    return Path(os.environ.get("RESEARCH_READING_CLONE") or DEFAULT)


def _git(clone: Path, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(clone), *args],
        capture_output=True,
        timeout=timeout,
    )


def _say(got: subprocess.CompletedProcess) -> str:
    return got.stderr.decode("utf-8", "replace").strip()[:200]


def _names(clone: Path, *args: str) -> List[str]:
    """Paths of a git command that ends its names with NUL (``-z``), so that a Chinese name arrives as it is."""
    out = _git(clone, *args).stdout.decode("utf-8", "surrogateescape")
    return [p for p in out.split("\0") if p]


def _content(blob: bytes) -> Any:
    """What a reader sees of a notebook: every cell's text and outputs, without the metadata and the run counters."""
    nb = json.loads(blob)
    cells = []
    for c in nb["cells"]:
        outs = [
            {k: v for k, v in o.items() if k not in ("execution_count", "metadata")}
            for o in c.get("outputs", [])
        ]
        cells.append([c["cell_type"], "".join(c["source"]), outs])
    return cells


def _only_opened(committed: bytes, here: bytes) -> bool:
    """A notebook that was opened and saved by JupyterLab, with nothing written or run in it."""
    try:
        return _content(committed) == _content(here)
    except (ValueError, KeyError, TypeError):
        return False


@contextmanager
def _alone(clone: Path) -> Iterator[None]:
    """One update at a time: the home page and JupyterLab's own loop both make them."""
    with open(clone / ".git" / "reading-sync.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _make_way(clone: Path, rel: str) -> None:
    """Keep the clone's version of ``rel`` under another name if it holds anything of the owner's, then restore the file
    (or, for a file git does not know here yet, clear its name)."""
    path = clone / rel
    here = path.read_bytes()
    known = _git(clone, "show", f"HEAD:{rel}")
    new = known.returncode != 0
    if new or not (rel.endswith(".ipynb") and _only_opened(known.stdout, here)):
        when = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d_%H%M%S")
        copy, n = path.with_name(f"{path.stem}_{MINE}_{when}{path.suffix}"), 1
        while copy.exists() and copy.read_bytes() != here:
            n += 1
            copy = path.with_name(f"{path.stem}_{MINE}_{when}_{n}{path.suffix}")
        copy.write_bytes(here)
        if copy.read_bytes() != path.read_bytes():
            raise OSError(f"{rel} was saved again while it was being copied")
    if new:
        path.unlink()  # its copy stands beside it, checked byte for byte
        return
    got = _git(clone, "checkout", "HEAD", "--", rel)
    if got.returncode:
        raise OSError(f"restore {rel}: {_say(got)}")


def _mine(clone: Path) -> List[str]:
    found = _names(clone, "ls-files", "--others", "-z", "--", f":(glob)**/*_{MINE}_*")
    return sorted(p for p in found if ".ipynb_checkpoints/" not in p)


def sync(clone: Optional[Path] = None) -> Status:
    """Fetch, then bring the clone to ``origin/main``. The owner's own versions are kept under another name first."""
    clone = Path(clone) if clone else clone_path()
    if not (clone / ".git").is_dir():
        return Status("missing", detail=f"no reading clone at {clone.name}")
    try:
        with _alone(clone):
            return _follow(clone)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return Status("error", detail=str(exc)[:200])


def _follow(clone: Path) -> Status:
    got = _git(clone, "fetch", "-q", "origin", "main")
    if got.returncode:
        return Status("error", detail=f"fetch: {_say(got)}")
    head = _git(clone, "rev-parse", "HEAD").stdout.decode().strip()
    target = _git(clone, "rev-parse", "origin/main").stdout.decode().strip()
    if head == target:
        return Status("current", _mine(clone), sha=head)
    if _git(clone, "merge-base", "--is-ancestor", head, target).returncode:
        return Status(
            "error",
            _mine(clone),
            "the reading clone has commits of its own; nothing was changed",
            head,
        )
    ff = _git(clone, "merge", "--ff-only", "origin/main")
    if ff.returncode:
        # git refuses, and changes nothing, when main touches a file that was changed here
        changed = {
            *_names(clone, "diff", "--name-only", "-z", "HEAD"),
            *_names(clone, "ls-files", "--others", "-z"),
        }
        coming = _names(
            clone, "diff", "--name-only", "-z", "--no-renames", "HEAD", target
        )
        for rel in coming:
            if rel in changed and (clone / rel).is_file():
                _make_way(clone, rel)
        ff = _git(clone, "merge", "--ff-only", "origin/main")
    if ff.returncode:
        return Status(
            "error",
            _mine(clone),
            f"fast-forward refused: {_say(ff)}",
            head,
        )
    return Status("updated", _mine(clone), sha=target)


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
