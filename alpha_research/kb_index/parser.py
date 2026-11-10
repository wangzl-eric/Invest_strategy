"""The single grammar for the research brain's markdown.

Markdown is the source of truth. This module reads it; nothing here writes.
Writing goes through scripts/triage_inbox.py, which is transactional and
checker-gated.

The grammar here deliberately mirrors the one in scripts/check_ideas_integrity.py
and scripts/check_brain_integrity.py. Two implementations of one grammar is how
corpora rot, so ``agreement()`` asserts this parser and the checkers still agree
on the counts they can both compute. If that assertion ever fails, this file is
wrong until proven otherwise — the checkers are the enforcement point.
"""
from __future__ import annotations

import dataclasses
import pathlib
import re
from typing import Iterator, NamedTuple

ROOT = pathlib.Path(__file__).resolve().parents[2]
IDEAS = ROOT / "knowledge/reports/IDEAS.md"
BRAIN = ROOT / "knowledge/brain"
CONCEPTS_DIR = BRAIN / "concepts"
VERDICTS = BRAIN / "VERDICTS.md"
CAPTURES = pathlib.Path.home() / "Dropbox/thought-inbox"

SECTIONS = ("Statement", "Mechanism", "Evidence so far", "To test later")


@dataclasses.dataclass
class Edge:
    src: str
    dst: str
    reason: str


@dataclasses.dataclass
class Atom:
    id: str
    type: str  # mechanism | concept | verdict | capture
    slug: str
    path: str  # repo-relative, or absolute for captures
    kind: str | None = None  # signal/method/regime/risk/structure  (mechanisms)
    domain: str | None = None  # concepts, verdicts
    status: str | None = None
    econ: int | None = None
    dur: int | None = None
    test: int | None = None
    total: int | None = None
    body: str = ""
    sources: tuple = ()
    edges: tuple = ()
    card: "Card | None" = None  # mechanisms only (WP-2.4)


class Screen(NamedTuple):
    """One ``*screen:*`` line: ``date · **VERDICT** · signal · spec `hash` · summary``."""

    date: str
    verdict: str
    signal: str = ""
    spec: str = ""
    summary: str = ""


@dataclasses.dataclass
class Card:
    """The funnel fields of a mechanism (legend: IDEAS.md "Card fields and lifecycle")."""

    tradable_via: str
    evidence_tier: str
    family: str
    data: str
    role: str = (
        "alpha"  # alpha | conditioner | risk | method (owner decision 2026-10-24)
    )
    sketch: str = ""
    screens: tuple = ()  # Screen per *screen:* line, oldest first
    role_note: str = ""  # the *role:* line: why a non-alpha card is kept as an input
    # RF-TAXO-1 (2026-11-10): how the idea is built — descriptive, `family` stays the trial
    # grouping. `none` construction / style on a method card; "" on a card without the axes.
    construction: str = ""
    style: str = ""
    asset: str = ""


CARD_RE = re.compile(
    r"^\*card:\* tradable via `(\w+)` · evidence `(\w+)` · family `(\w+)` · data `(\w+)`"
    r" · role `(\w+)`"
    # RF-TAXO-1: the three axes; optional here so the parser reads any card (the checker
    # requires them)
    r"(?: · construction `(\w+)` · style `(\w+)` · asset `(\w+)`)?$",
    re.M,
)
# the label is `id` or [`id`](path to signal.yaml); signal / spec / summary are optional so
# a hand-written line still yields its date and verdict
SCREEN_RE = re.compile(
    r"^\*screen:\* (\d{4}-\d{2}-\d{2}) · \*\*(\w+)\*\*"
    r"(?: · \[?`([^`]+)`(?:\]\([^)]*\))?)?(?: · spec `(\w+)`)?(?: · (.+))?$",
    re.M,
)
ROLE_RE = re.compile(r"^\*role:\* (\d{4}-\d{2}-\d{2} · .+)$", re.M)


def _frontmatter(text: str) -> dict:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end < 0:
        return {}
    out = {}
    for line in text[4:end].split("\n"):
        if ":" in line:
            k, _, v = line.partition(":")
            out[k.strip()] = v.strip()
    return out


def mechanisms() -> Iterator[Atom]:
    """Parse the single-file mechanism pool (knowledge/reports/IDEAS.md)."""
    text = IDEAS.read_text(encoding="utf-8")
    parts = re.split(r'\n<a id="idea-(\d{3})"></a>\n### IDEA-\d{3} · (\S+)\n', text)
    rel = str(IDEAS.relative_to(ROOT))
    for i in range(1, len(parts), 3):
        nnn, slug, body = parts[i], parts[i + 1], parts[i + 2]
        # 2026-11-07: a card ends at the next level-2 section; the last card used to absorb
        # the trailing sections (Merges, study passes) and their links
        body = re.split(r"\n(?:---\n+)?## ", body, maxsplit=1)[0]
        atom = Atom(id=f"IDEA-{nnn}", type="mechanism", slug=slug, path=rel, body=body)
        m = re.search(
            r"^`(\w+)` · \*\*status: ([^*]+)\*\* · \*\*(\d+)/15\*\*", body, re.M
        )
        if m:
            atom.kind, atom.status, atom.total = (
                m.group(1),
                m.group(2).strip(),
                int(m.group(3)),
            )
        scores = dict(
            re.findall(
                r"\| (Economic rationale|Durability|Testability) \| \*\*(\d)/5\*\*",
                body,
            )
        )
        atom.econ = (
            int(scores["Economic rationale"])
            if "Economic rationale" in scores
            else None
        )
        atom.dur = int(scores["Durability"]) if "Durability" in scores else None
        atom.test = int(scores["Testability"]) if "Testability" in scores else None
        atom.sources = tuple(
            src
            for _label, src in re.findall(
                r"\[([^\]]+)\]\((\d{4}(?:/\d{2})?/[^)]+\.md)\)", body
            )
        )
        card = CARD_RE.search(body)
        if card:
            sketch = re.search(r"^\*sketch:\* (.+)$", body, re.M)
            note = ROLE_RE.search(body)
            cg = card.groups()
            atom.card = Card(
                *cg[:5],
                sketch=sketch.group(1).strip() if sketch else "",
                screens=tuple(
                    Screen(*(g or "" for g in m.groups()))
                    for m in SCREEN_RE.finditer(body)
                ),
                role_note=note.group(1).strip() if note else "",
                construction=cg[5] or "",
                style=cg[6] or "",
                asset=cg[7] or "",
            )
        line = re.search(r"^\*related:\*(.*)$", body, re.M)
        if line:
            atom.edges = tuple(
                Edge(atom.id, f"IDEA-{d}", " ".join(r.split()))
                for d, r in re.findall(
                    r"\[IDEA-(\d{3})\]\(#idea-\d{3}\)\s+([^·\n]+)", line.group(1)
                )
            )
        yield atom


def concepts() -> Iterator[Atom]:
    for f in sorted(CONCEPTS_DIR.glob("CONCEPT-*.md")):
        text = f.read_text(encoding="utf-8")
        fm = _frontmatter(text)
        yield Atom(
            id=fm.get("id", f.stem[:11]),
            type="concept",
            slug=fm.get("slug", f.stem),
            path=str(f.relative_to(ROOT)),
            domain=fm.get("domain"),
            status=fm.get("status"),
            body=text,
            edges=tuple(
                Edge(fm.get("id", ""), t.strip(), "related")
                for t in re.findall(r"\[\[([^\]|#]+)", text)
            ),
        )


def verdicts() -> Iterator[Atom]:
    if not VERDICTS.exists():
        return
    text = VERDICTS.read_text(encoding="utf-8")
    parts = re.split(
        r'\n<a id="verdict-(\d{3})"></a>\n### VERDICT-\d{3} · (.+)\n', text
    )
    rel = str(VERDICTS.relative_to(ROOT))
    for i in range(1, len(parts), 3):
        nnn, title, body = parts[i], parts[i + 1], parts[i + 2]
        m = re.search(r"^`([\w/-]+)`", body, re.M)
        yield Atom(
            id=f"VERDICT-{nnn}",
            type="verdict",
            slug=title.strip(),
            path=rel,
            domain=m.group(1) if m else None,
            body=body,
        )


def captures() -> Iterator[Atom]:
    if not CAPTURES.exists():
        return
    for f in sorted(CAPTURES.glob("*.md")):
        if f.name == "README.md":
            continue
        text = f.read_text(encoding="utf-8")
        fm = _frontmatter(text)
        yield Atom(
            id=f.stem,
            type="capture",
            slug=f.stem,
            path=str(f),
            domain=fm.get("lens"),
            status=fm.get("status", "open"),
            body=text,
        )


def all_atoms() -> list[Atom]:
    return [*mechanisms(), *concepts(), *verdicts(), *captures()]


def agreement() -> dict:
    """Cross-check this grammar against the checkers' own counts.

    Two implementations of one grammar is how a corpus rots. These are the
    numbers both sides can compute independently; they must match.
    """
    text = IDEAS.read_text(encoding="utf-8")
    mechs = list(mechanisms())
    directed = sum(len(a.edges) for a in mechs)
    return {
        "entries_parser": len(mechs),
        "entries_checker": len(re.findall(r"^### IDEA-\d{3} · ", text, re.M)),
        "edges_parser": directed,
        "edges_checker": sum(
            len(re.findall(r"#idea-\d{3}", m.group(1)))
            for m in re.finditer(r"^\*related:\*(.*)$", text, re.M)
        ),
        "scores_sum_ok": sum(
            1
            for a in mechs
            if None not in (a.econ, a.dur, a.test)
            and a.econ + a.dur + a.test == a.total
        ),
        "cards_parser": sum(1 for a in mechs if a.card is not None),
        "cards_checker": sum(
            1
            for chunk in re.split(r"^### IDEA-", text, flags=re.M)[1:]
            if CARD_RE.search(chunk)
        ),
        "inputs_parser": sum(
            1 for a in mechs if a.card and a.card.role in ("conditioner", "risk")
        ),
        "inputs_checker": sum(
            1
            for chunk in re.split(r"^### IDEA-", text, flags=re.M)[1:]
            for m in CARD_RE.finditer(chunk)
            if m.group(5) in ("conditioner", "risk")
        ),
        "concepts": len(list(concepts())),
        "verdicts": len(list(verdicts())),
        "captures": len(list(captures())),
    }
