"""Read one commit of the repository without a working tree (G191).

The main checkout can be weeks behind ``origin/main`` and hold someone's uncommitted files, so the page reads the commit
itself. Everything here is read-only except :meth:`GitSource.fetch`, which moves the remote-tracking ref only.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SGT = timezone(timedelta(hours=8))
_MERGE = re.compile(r"^Merge pull request #(\d+) from \S+?/(\S+)")
_SQUASH = re.compile(r"^(.*) \(#(\d+)\)$")


def when(iso: str) -> datetime:
    """An ISO time with its zone, in SGT. Python 3.10 does not read the ``Z`` that git writes for UTC."""
    return datetime.fromisoformat(re.sub(r"Z$", "+00:00", iso.strip())).astimezone(SGT)


@dataclass
class Commit:
    """One first-parent commit of the branch: a merged PR, or a direct commit."""

    sha: str
    at: datetime  # SGT
    title: str  # the PR's title for a merge
    pr: Optional[int]
    files: List[Tuple[str, str]] = field(default_factory=list)  # (A | M | D, path)

    @property
    def date(self) -> str:
        return self.at.date().isoformat()


class GitSource:
    def __init__(self, repo: Path, ref: str = "origin/main"):
        self.repo, self.ref = Path(repo), ref

    def _git(self, *args: str, data: Optional[bytes] = None) -> bytes:
        r = subprocess.run(
            ["git", "-C", str(self.repo), "-c", "core.quotepath=off", *args],
            input=data,
            capture_output=True,
            timeout=120,
        )
        if r.returncode:
            raise RuntimeError(
                f"git {args[0]}: {r.stderr.decode('utf-8', 'replace').strip()[:200]}"
            )
        return r.stdout

    def sha(self) -> str:
        return (
            self._git("rev-parse", "--verify", f"{self.ref}^{{commit}}")
            .decode()
            .strip()
        )

    def commit_time(self, sha: str) -> datetime:
        out = self._git("log", "-1", "--format=%cI", sha).decode().strip()
        return when(out)

    def paths(self, sha: str) -> List[str]:
        out = self._git("ls-tree", "-r", "-z", "--name-only", sha)
        return [p for p in out.decode("utf-8", "replace").split("\0") if p]

    def sizes(self, sha: str, folder: str) -> Dict[str, int]:
        """Bytes of every committed file under ``folder``."""
        out = self._git("ls-tree", "-r", "-l", "-z", sha, "--", folder)
        got = {}
        for rec in out.decode("utf-8", "replace").split("\0"):
            meta, _, path = rec.partition("\t")
            parts = meta.split()
            if path and len(parts) >= 4 and parts[3].isdigit():
                got[path] = int(parts[3])
        return got

    def blobs(self, sha: str, paths: Sequence[str]) -> Dict[str, str]:
        """The content id of every given file that exists: it changes only when the file does."""
        if not paths:
            return {}
        out = self._git("ls-tree", "-r", "-z", sha, "--", *paths)
        got = {}
        for rec in out.decode("utf-8", "replace").split("\0"):
            meta, _, path = rec.partition("\t")
            if path:
                got[path] = meta.split()[2]
        return got

    def read(self, specs: Iterable[str]) -> Dict[str, bytes]:
        """``<commit>:<path>`` -> content, for every one that exists, in one git call."""
        specs = list(specs)
        if not specs:
            return {}
        out = self._git("cat-file", "--batch", data="\n".join(specs).encode() + b"\n")
        found, pos = {}, 0
        for spec in specs:
            end = out.index(b"\n", pos)
            head, pos = out[pos:end], end + 1
            if head.endswith(b" missing"):
                continue
            size = int(head.rsplit(b" ", 1)[1])
            found[spec] = out[pos : pos + size]
            pos += size + 1
        return found

    def texts(self, sha: str, paths: Iterable[str]) -> Dict[str, str]:
        got = self.read(f"{sha}:{p}" for p in paths)
        return {
            k.split(":", 1)[1]: v.decode("utf-8", "replace") for k, v in got.items()
        }

    def history(self, sha: str) -> List[Commit]:
        """First-parent history, newest first, each with the files it changed against its first parent."""
        raw = self._git(
            "log",
            "--first-parent",
            "-m",
            "--no-renames",
            "--name-status",
            "--format=%x1e%H%x1f%cI%x1f%s%x1f%b%x1f",
            sha,
        ).decode("utf-8", "replace")
        out = []
        for record in raw.split("\x1e")[1:]:
            h, stamp, subject, body, files = record.split("\x1f", 4)
            title, pr = subject, None
            m, s = _MERGE.match(subject), _SQUASH.match(subject)
            if m:
                pr = int(m[1])
                first = body.strip().splitlines()
                title = first[0] if first else m[2]
            elif s:
                title, pr = s[1], int(s[2])
            changed = [
                (line[0], line.split("\t", 1)[1])
                for line in files.splitlines()
                if "\t" in line
            ]
            at = when(stamp)
            out.append(Commit(h, at, title, pr, changed))
        return out

    def last_fetch(self) -> Optional[datetime]:
        """When this machine last fetched ``main``: the newest FETCH_HEAD, of any worktree, that names it."""
        common = Path(self._git("rev-parse", "--git-common-dir").decode().strip())
        root = self.repo / common
        heads = [root / "FETCH_HEAD", *root.glob("worktrees/*/FETCH_HEAD")]
        times = []
        for h in heads:
            try:
                if "branch 'main' of" in h.read_text(errors="replace"):
                    times.append(h.stat().st_mtime)
            except OSError:  # a worktree that never fetched, or went away
                continue
        return datetime.fromtimestamp(max(times), SGT) if times else None

    def fetch(self) -> str:
        """Update ``origin/main``. Returns '' or the reason it failed."""
        try:
            self._git("fetch", "-q", "origin", "main")
            return ""
        except (RuntimeError, subprocess.SubprocessError, OSError) as exc:
            return str(exc)[:200]
