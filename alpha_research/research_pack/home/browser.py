"""Keeps the research browser's test pages current while the server runs (G224).

The browser (``data/research_browser/``, git-ignored) is built from the saved stages, with no backtest, no trial and no
re-run. It used to be built by hand, so every test after the last build had no page. Now the server rebuilds it when
``origin/main`` moves and the last build took under :data:`QUICK` seconds; a slower build runs once a night. A build that
fails leaves the old pages standing and is shown on the home page; it never stops the server.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

from alpha_research.research_pack.home.gitsrc import SGT

QUICK = 120.0  # seconds: a build faster than this follows every move of main
NIGHT = 3  # hour (SGT) from which a slow build may run, once a day


@dataclass
class Status:
    built_at: Optional[datetime] = None
    sha: str = ""  # the commit of main the build followed
    seconds: float = 0.0
    tests: int = 0
    problem: str = ""
    running: bool = False


def build_index() -> int:
    """The real build: ``research_pack index --browser-only``. Returns the number of tests."""
    from alpha_research.research_pack.index import build_index as run

    return int(run(browser=True, markdown=False)["tests"])


class Rebuilder:
    """``tick(sha)`` is called whenever the server has looked at main; it starts a build in a thread when one is due."""

    def __init__(
        self,
        build: Callable[[], int] = build_index,
        now: Callable[[], datetime] = lambda: datetime.now(SGT),
        wait: bool = False,
    ):
        self.build, self.now, self.wait = build, now, wait
        self.status = Status()
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

    def due(self, sha: str) -> bool:
        s = self.status
        if s.running or sha == s.sha:
            return False
        if s.built_at is None or s.seconds < QUICK:
            return True
        now = self.now()
        return now.hour >= NIGHT and now.date() > s.built_at.date()

    def tick(self, sha: str) -> bool:
        """Start a build if one is due. Returns whether it started."""
        with self._lock:
            if not self.due(sha):
                return False
            self.status.running = True
        self._thread = threading.Thread(target=self._run, args=(sha,), daemon=True)
        self._thread.start()
        if self.wait:
            self._thread.join()
        return True

    def _run(self, sha: str) -> None:
        t0 = time.monotonic()
        try:
            tests = self.build()
            done = Status(self.now(), sha, time.monotonic() - t0, tests)
        except Exception as exc:  # noqa: BLE001 — a failed build is shown, never fatal
            old = self.status
            done = Status(
                old.built_at,
                old.sha,
                old.seconds,
                old.tests,
                f"{type(exc).__name__}: {exc}"[:300],
            )
            done.sha = sha  # do not retry the same commit every ten minutes; the next move of main tries again
        with self._lock:
            self.status = done
