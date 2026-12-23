"""The model registry ``alpha_research/research/lineage/models.yaml`` and its check (G146)."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import yaml

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "alpha_research/research/lineage/models.yaml"
IDEAS = ROOT / "knowledge/reports/IDEAS.md"

KINDS = ("book", "candidate", "rung", "module", "signal", "overlay", "benchmark")
STATUSES = (
    "recorded",
    "tested",
    "rejected",
    "benchmark",
    "superseded",
    "running",
    "not_run",
)
FIELDS = (
    "id",
    "name",
    "kind",
    "parent",
    "change",
    "card",
    "studies",
    "prs",
    "status",
    "first_seen",
)
OPTIONAL = (
    "strategy_id",
    "runner",
    "run",
    "curve",
    "on_branch",
    "uncertain",
    "short",  # what a legend writes after the id, at most SHORT characters (G284)
)
SHORT = 12
ID_RE = re.compile(r"^M-\d{3}$")
CARD_RE = re.compile(r"^IDEA-\d{3}$")
# A name must say in Chinese what the model is: not a rank, a code or a ticker alone (same rule as book_chart).
RANK_ONLY = re.compile(
    r"^\s*(第[一二三四五六七八九十\d]+名?|候选(?:主角|[一二三四五六七八九十\d]+|[A-Za-z]\d*)?|主角|冠军|亚军|[A-Za-z]{0,3}[-_ ]?\d+|[A-Za-z0-9_\-. ]+)\s*$"
)
RANK_WORDS = re.compile(r"第[一二三四五六七八九十\d]+名|候选主角|主角|冠军|亚军")
CJK = re.compile(r"[一-鿿]")
EXCESS = ":excess"  # ends a ``curve``'s column when the file holds its return above cash already


@dataclass
class Model:
    id: str
    name: str
    kind: str
    parent: Optional[str]
    change: str
    card: Optional[str]
    studies: List[str]
    prs: List[int]
    status: str
    first_seen: str
    extra: Dict[str, str] = field(default_factory=dict)

    @property
    def label(self) -> str:
        """How a chart names the curve: ``M-010 旧底仓：…``."""
        return f"{self.id} {self.name}"


def load(path: Path = REGISTRY) -> List[Model]:
    """The registry as a list of :class:`Model`, in file order."""
    rows = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []
    out = []
    for r in rows:
        out.append(
            Model(
                id=str(r.get("id")),
                name=str(r.get("name", "")),
                kind=str(r.get("kind", "")),
                parent=r.get("parent"),
                change=str(r.get("change", "")),
                card=r.get("card"),
                studies=list(r.get("studies") or []),
                prs=list(r.get("prs") or []),
                status=str(r.get("status", "")),
                first_seen=str(r.get("first_seen", "")),
                extra={k: str(r[k]) for k in OPTIONAL if r.get(k) is not None},
            )
        )
    return out


def model_ids(path: Path = REGISTRY) -> Dict[str, Model]:
    return {m.id: m for m in load(path)}


def card_ids(ideas: Path = IDEAS) -> set:
    return set(
        re.findall(r"^### (IDEA-\d{3})", Path(ideas).read_text(encoding="utf-8"), re.M)
    )


def name_problem(name: str) -> Optional[str]:
    """Why a model name is refused, or None."""
    if not CJK.search(name) or RANK_ONLY.match(name):
        return "must say in Chinese what the model is, not only a rank or a code"
    if RANK_WORDS.search(name):
        return "names a rank (第一名, 主角, ...): say what the model is instead"
    return None


def curve_problems(spec: str, root: Path, has_run: bool) -> List[str]:
    """Why a ``curve`` (``<repo path>#<column>[-<column>][:excess][@<from>:<to>]``, G237) is refused: no run, no file, no
    column."""
    import gzip

    out = []
    if not has_run:
        out.append("needs the entry's run")
    path, _, expr = spec.partition("#")
    expr = expr.partition("@")[0].removesuffix(EXCESS)
    f = root / path
    if not expr or not f.is_file() or not path.endswith((".csv", ".csv.gz")):
        return out + [
            f"{spec!r} must be <path to a committed .csv or .csv.gz>#<column>"
        ]
    head = (
        (gzip.open(f, "rt") if path.endswith(".gz") else open(f))
        .readline()
        .rstrip("\n")
        .split(",")
    )
    cols = {c for c in head[1:]}
    if expr not in cols and not all(p in cols for p in expr.split("-", 1)):
        out.append(f"column {expr!r} is not in {Path(path).name}")
    return out


def check(path: Path = REGISTRY, ideas: Path = IDEAS, root: Path = ROOT) -> List[str]:
    """Every problem in the registry: fields, unique ids, parents that exist, no cycles, names, cards, studies."""
    problems: List[str] = []
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []
    if not isinstance(raw, list):
        return [f"{path}: a list of models is expected"]
    seen: Dict[str, int] = {}
    for n, r in enumerate(raw):
        where = (
            f"entry {n + 1} ({r.get('id', '?')})"
            if isinstance(r, dict)
            else f"entry {n + 1}"
        )
        if not isinstance(r, dict):
            problems.append(f"{where}: not a mapping")
            continue
        missing = [k for k in FIELDS if k not in r]
        unknown = [k for k in r if k not in FIELDS + OPTIONAL]
        if missing:
            problems.append(f"{where}: missing {', '.join(missing)}")
        if unknown:
            problems.append(f"{where}: unknown field {', '.join(unknown)}")
        mid = str(r.get("id"))
        if not ID_RE.match(mid):
            problems.append(f"{where}: id must look like M-001")
        if mid in seen:
            problems.append(f"{where}: id {mid} used twice")
        seen[mid] = n
        why = name_problem(str(r.get("name", "")))
        if why:
            problems.append(f"{where}: name {r.get('name')!r} {why}")
        if r.get("kind") not in KINDS:
            problems.append(
                f"{where}: kind {r.get('kind')!r} is not one of {', '.join(KINDS)}"
            )
        if r.get("status") not in STATUSES:
            problems.append(
                f"{where}: status {r.get('status')!r} is not one of {', '.join(STATUSES)}"
            )
        if not str(r.get("change") or "").strip():
            problems.append(f"{where}: change is empty")
        try:
            dt.date.fromisoformat(str(r.get("first_seen")))
        except ValueError:
            problems.append(
                f"{where}: first_seen {r.get('first_seen')!r} is not a date"
            )
        if not all(isinstance(p, int) for p in r.get("prs") or []):
            problems.append(f"{where}: prs are PR numbers")
        if r.get("curve") is not None:
            for why in curve_problems(str(r["curve"]), root, bool(r.get("run"))):
                problems.append(f"{where}: curve {why}")
        if "short" in r:
            said = str(r["short"] or "")
            if not CJK.search(said) or len(said) > SHORT:
                problems.append(
                    f"{where}: short {said!r} is Chinese, at most {SHORT} characters"
                )
        if "uncertain" in r and not str(r["uncertain"]).strip():
            problems.append(f"{where}: uncertain needs its reason")
    ids = set(seen)
    cards = card_ids(ideas) if Path(ideas).exists() else set()
    for r in raw:
        if not isinstance(r, dict):
            continue
        mid, parent, card = str(r.get("id")), r.get("parent"), r.get("card")
        if parent is not None and parent not in ids:
            problems.append(f"{mid}: parent {parent} is not in the registry")
        if parent == mid:
            problems.append(f"{mid}: is its own parent")
        if card is not None and (
            not CARD_RE.match(str(card)) or (cards and card not in cards)
        ):
            problems.append(f"{mid}: card {card} is not an IDEAS card")
        if not r.get("on_branch"):
            for s in r.get("studies") or []:
                if not (root / s).exists():
                    problems.append(
                        f"{mid}: study {s} does not exist (on an unmerged branch? say on_branch)"
                    )
    runs = {
        str(r["run"]): str(r.get("id"))
        for r in raw
        if isinstance(r, dict) and r.get("run")
    }
    for run, mid in runs.items():
        # the home page looks a card's own book up under the bare run: IDEA-070's sat under "#signal" and was not drawn
        if "#" in run and run.split("#")[0] not in runs:
            problems.append(
                f"{mid}: run {run} has no entry for the run itself: the book it tests is named `{run.split('#')[0]}`, "
                "the line it has to beat `<run>#对照`"
            )
    parents = {str(r.get("id")): r.get("parent") for r in raw if isinstance(r, dict)}
    for start in parents:
        walk, node = [], start
        while node is not None and node in parents:
            if node in walk:
                problems.append(
                    f"{start}: parent chain loops ({' -> '.join(walk + [node])})"
                )
                break
            walk.append(node)
            node = parents[node]
    return problems


def children(models: List[Model]) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {m.id: [] for m in models}
    for m in models:
        if m.parent in out:
            out[m.parent].append(m.id)
    return out
