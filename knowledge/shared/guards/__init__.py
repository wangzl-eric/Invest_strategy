"""Checks that stop a mistake we have already made from being made again (goal G291, 2026-12-24).

The review of all experiments (2026-12-23) found twenty kinds of mistake; ``alpha_research/research/lessons.yaml`` lists
them as E-01 to E-20. Each module here holds the checks of some kinds::

    dates.py     E-01 E-02 E-03 E-04    which day is which, later data, missing rows, closed years
    stats.py     E-05 E-06 E-17         standard errors, number of looks, a rule that never acted
    compare.py   E-07 E-08 E-09 E-16 E-18   Sharpe wording, equal risk, fair rivals, flat books, costs and cash
    conclude.py  E-10 to E-15           what a conclusion may rest on, and the second reader's record
    record.py    E-19 E-20              one number and one name in every place

``python -m knowledge.shared.guards check`` runs them over the repository. A place that was wrong before its check
existed stands in ``known/<module>.yaml``; those lists may only get shorter. ``tests/unit/test_guards_repo.py`` runs the same thing
in CI, so a pull request that brings an old mistake back cannot be merged.
"""

from __future__ import annotations

import hashlib
import html
import importlib
import re
import subprocess
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import yaml

ROOT = Path(__file__).resolve().parents[3]
KNOWN = Path(__file__).with_name("known")
MODULES = ("dates", "stats", "compare", "conclude", "record")
_DAY = re.compile(r"(20\d\d-\d\d-\d\d)")
_DROP = re.compile(r"(?is)<(script|style|svg|math)\b[^>]*>.*?</\1>")
_TAG = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class Hit:
    """One place where an old mistake stands again, with the words the person who made it needs."""

    kind: str  # E-01 … E-20
    path: str  # relative to the repository
    line: int  # 0 when the whole file is meant
    what: str  # the offending words or number, as they stand in the file
    fix: str  # what to write or do instead, one plain sentence

    @property
    def key(self) -> str:
        """The place without its line number, so moving a line does not make a known place new."""
        words = re.sub(r"\s+", " ", self.what).strip()
        return f"{self.path}#{hashlib.sha1(words.encode('utf-8')).hexdigest()[:10]}"

    def __str__(self) -> str:
        at = f"{self.path}:{self.line}" if self.line else self.path
        return f"{self.kind} {at}: {self.what.strip()[:160]}\n     fix: {self.fix}"


@dataclass
class Repo:
    """What the checks read. ``only`` limits the files a check looks at; the known list still covers everything."""

    root: Path = ROOT
    only: Optional[Sequence[str]] = None
    _text: Dict[str, str] = field(default_factory=dict)

    def files(self, *patterns: str) -> List[str]:
        """Files git knows (tracked or new, not ignored) that match one of the glob patterns, sorted."""
        out = [
            p for p in _tracked(self.root) if any(Path(p).match(g) for g in patterns)
        ]
        return [p for p in out if self.only is None or p in set(self.only)]

    def text(self, path: str) -> str:
        if path not in self._text:
            self._text[path] = (self.root / path).read_text(encoding="utf-8")
        return self._text[path]

    def visible(self, path: str) -> List[Tuple[int, str]]:
        """(line, words) of an HTML page as a reader sees it: no scripts, styles or drawings."""
        raw = _DROP.sub(lambda m: "\n" * m.group(0).count("\n"), self.text(path))
        # a tag may run over several lines: keep its line breaks, so line numbers stay those of the file
        said = html.unescape(
            _TAG.sub(lambda m: " " + "\n" * m.group(0).count("\n"), raw)
        )
        rows = ((n, " ".join(s.split())) for n, s in enumerate(said.splitlines(), 1))
        return [(n, s) for n, s in rows if s]


def day_of(path: str) -> str:
    """The date a study folder, page or spec carries in its own path, the last one; '' when it has none."""
    found = _DAY.findall(path)
    return found[-1] if found else ""


@lru_cache(maxsize=4)
def _tracked(root: Path) -> Tuple[str, ...]:
    said = subprocess.run(
        ["git", "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return tuple(sorted(p for p in said.stdout.splitlines() if (root / p).is_file()))


Guard = Callable[[Repo], Iterable[Hit]]


def guards() -> Dict[str, Guard]:
    """Every check by the kind of mistake it stops. A kind may have only one entry; it may look in many places."""
    out: Dict[str, Guard] = {}
    for name in MODULES:
        module = importlib.import_module(f"{__name__}.{name}")
        for kind, check in module.GUARDS.items():
            if kind in out:
                raise ValueError(f"{kind} has two checks")
            out[kind] = check
    return dict(sorted(out.items()))


def known(folder: Path = KNOWN) -> Dict[str, Dict[str, str]]:
    """{kind: {key: why the place may stay}}: places older than their check, from one file per module."""
    out: Dict[str, Dict[str, str]] = {}
    for path in sorted(folder.glob("*.yaml")):
        for kind, rows in (
            yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        ).items():
            out.setdefault(kind, {}).update(rows or {})
    return out


def run(repo: Optional[Repo] = None, kinds: Sequence[str] = ()) -> List[Hit]:
    """Every hit, known places included."""
    repo = repo or Repo()
    return [
        h
        for k, check in guards().items()
        if not kinds or k in kinds
        for h in check(repo)
    ]


def fresh(
    hits: Iterable[Hit], old: Optional[Dict[str, Dict[str, str]]] = None
) -> List[Hit]:
    """The hits that are not on the known list: these stop a commit or a pull request."""
    old = known() if old is None else old
    return [h for h in hits if h.key not in (old.get(h.kind) or {})]


def stale(
    hits: Iterable[Hit], old: Optional[Dict[str, Dict[str, str]]] = None
) -> List[str]:
    """Known places that are gone: take them off the list, so it only gets shorter."""
    old = known() if old is None else old
    here = {(h.kind, h.key) for h in hits}
    return [
        f"{k} {key}"
        for k, rows in old.items()
        for key in rows or {}
        if (k, key) not in here
    ]
