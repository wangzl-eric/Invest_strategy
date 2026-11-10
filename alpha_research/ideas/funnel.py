"""Idea funnel over the IDEAS card fields (EXECUTION_PLAN v2 §3.5, WP-2.4, 2026-10-24).

The markdown pool is the source of truth: this module reads cards through
``alpha_research.kb_index.parser`` and writes only through :func:`_edit`, which runs
``scripts/check_ideas_integrity.py`` after every change and restores the file if the
checker goes red (the same snapshot → apply → verify → rollback rule as
``scripts/triage_inbox.py``).

Queue score = Σ weight × component, weights from ``factory_config.yaml`` ``queue_scoring``:

* evidence — economic-rationale score / 5;
* diversification — 1.0, or 0.4 when a card of the same family is already selected,
  screening, screened-pass, in proposal / formal review or pooled (the doubling while
  ``diversification_gap`` binds belongs to the control loop, not built yet);
* data_readiness — ``data_readiness_values`` for in_lake / reachable / gap
  (READY / CONDITIONAL / BLOCKED);
* capacity_fit — etf 1.0, futures and signal_only 0.5 (permissions pending / input only),
  options 0.25;
* implementation_cost_inverse — by kind: signal 1.0, regime 0.75, everything else 0.5.

Only ``unvalidated`` cards with role ``alpha`` are ranked (a ``process`` card never has
that role). A card is dispatchable when it clears ``dispatch_threshold``, its data is not
a gap, and the quick-screen queue (``selected`` + ``screening``) has a free slot of the
three.

Role (owner decision 2026-10-24) says what an idea is *for*: ``alpha`` (a standalone
return stream), ``conditioner`` (a state variable / gate on another signal), ``risk``
(sizing, hedging, drawdown control) or ``method`` (process). A ``screened-fail`` card with
a conditioner/risk role and a ``*role:*`` line is a research input, not the graveyard —
:func:`inputs` lists them.
"""

from __future__ import annotations

import dataclasses
import os
import re
import subprocess
import sys
from typing import Callable, Dict, List, Optional, Sequence

from alpha_research.factory.config import FactoryConfig, load_factory_config
from alpha_research.kb_index import parser

CHECKER = parser.ROOT / "scripts" / "check_ideas_integrity.py"

# Lifecycle — must equal STATUSES in scripts/check_ideas_integrity.py (tested).
STATUSES = (
    "unvalidated",
    "selected",
    "screening",
    "screened-pass",
    "screened-fail",
    "proposal",
    "formal-review",
    "pooled",
    "graveyard",
)
# Roles — must equal ROLES in scripts/check_ideas_integrity.py (tested).
ROLES = ("alpha", "conditioner", "risk", "method")
INPUT_ROLES = ("conditioner", "risk")
IN_FLIGHT = {"selected", "screening"}
OCCUPIES_FAMILY = IN_FLIGHT | {"screened-pass", "proposal", "formal-review", "pooled"}
MAX_IN_FLIGHT = 3
# verdict → (new status, statuses it may move). A card can carry several specs, so a FAIL
# never takes back a PASS; from proposal on the card is past the screen.
UNSCREENED = {"unvalidated"} | IN_FLIGHT
SCREEN_MOVES = {
    "PASS": ("screened-pass", UNSCREENED | {"screened-fail"}),
    "FAIL": ("screened-fail", UNSCREENED),
}

DATA_LEVEL = {"in_lake": "READY", "reachable": "CONDITIONAL", "gap": "BLOCKED"}
CAPACITY = {"etf": 1.0, "futures": 0.5, "signal_only": 0.5, "options": 0.25}
IMPLEMENTATION = {"signal": 1.0, "regime": 0.75}
CROWDED_FAMILY = 0.4


@dataclasses.dataclass(frozen=True)
class QueueEntry:
    idea_id: str
    slug: str
    kind: str
    family: str
    tradable_via: str
    data: str
    score: float
    components: Dict[str, float]
    dispatchable: bool
    sketch: str
    # RF-TAXO-1: how it is built (descriptive; `family` above drives the score)
    construction: str = ""
    style: str = ""
    asset: str = ""


@dataclasses.dataclass(frozen=True)
class InputEntry:
    idea_id: str
    slug: str
    role: str
    status: str
    family: str
    tradable_via: str
    last_screen: Optional[parser.Screen]  # the latest *screen:* line, or None
    note: str  # the *role:* line, else the sketch
    construction: str = ""
    style: str = ""
    asset: str = ""


def queue(
    cfg: Optional[FactoryConfig] = None,
    atoms: Optional[Sequence[parser.Atom]] = None,
) -> List[QueueEntry]:
    """Rank the screenable cards, best first; see the module docstring for the score."""
    cfg = cfg or load_factory_config()
    atoms = list(atoms) if atoms is not None else list(parser.mechanisms())
    weights = cfg.queue_weights()
    readiness = cfg.queue_data_readiness()
    threshold = cfg.queue_dispatch_threshold()

    # an input does not add a correlated return stream, so only alpha cards crowd a family
    taken = {
        a.card.family
        for a in atoms
        if a.card and a.card.role == "alpha" and a.status in OCCUPIES_FAMILY
    }
    slots = max(MAX_IN_FLIGHT - sum(a.status in IN_FLIGHT for a in atoms), 0)

    ranked = []
    for a in atoms:
        c = a.card
        if c is None or a.status != "unvalidated" or c.role != "alpha":
            continue
        comp = {
            "evidence": (a.econ or 0) / 5.0,
            "diversification": CROWDED_FAMILY if c.family in taken else 1.0,
            "data_readiness": readiness[DATA_LEVEL[c.data]],
            "capacity_fit": CAPACITY.get(c.tradable_via, 0.0),
            "implementation_cost_inverse": IMPLEMENTATION.get(a.kind or "", 0.5),
        }
        missing = set(weights) - set(comp)
        if missing:
            raise ValueError(
                f"queue_scoring weights without a component: {sorted(missing)}"
            )
        score = sum(weights[k] * comp[k] for k in weights)
        ranked.append((a, c, round(score, 4), comp))
    ranked.sort(key=lambda r: (-r[2], r[0].id))

    out = []
    for a, c, score, comp in ranked:
        ok = slots > 0 and score >= threshold and c.data != "gap"
        slots -= ok
        out.append(
            QueueEntry(
                a.id,
                a.slug,
                a.kind or "",
                c.family,
                c.tradable_via,
                c.data,
                score,
                comp,
                ok,
                c.sketch,
                c.construction,
                c.style,
                c.asset,
            )
        )
    return out


def inputs(atoms: Optional[Sequence[parser.Atom]] = None) -> List[InputEntry]:
    """Conditioner and risk cards — kept as research inputs whatever their screen said.

    Ordered conditioner before risk, screened cards first (they carry evidence), then id.
    """
    atoms = list(atoms) if atoms is not None else list(parser.mechanisms())
    out = [
        InputEntry(
            a.id,
            a.slug,
            a.card.role,
            a.status or "",
            a.card.family,
            a.card.tradable_via,
            a.card.screens[-1] if a.card.screens else None,
            a.card.role_note or a.card.sketch,
            a.card.construction,
            a.card.style,
            a.card.asset,
        )
        for a in atoms
        if a.card and a.card.role in INPUT_ROLES
    ]
    out.sort(
        key=lambda e: (INPUT_ROLES.index(e.role), e.last_screen is None, e.idea_id)
    )
    return out


# ---------------------------------------------------------------- writers


def _edit(change: Callable[[str], str]) -> None:
    """Apply ``change`` to IDEAS.md; roll back unless the integrity checker stays green."""
    path = parser.IDEAS
    before = path.read_text(encoding="utf-8")
    after = change(before)
    if after == before:
        return
    path.write_text(after, encoding="utf-8")
    run = subprocess.run(
        [sys.executable, str(CHECKER)], capture_output=True, text=True, cwd=parser.ROOT
    )
    if run.returncode != 0:
        path.write_text(before, encoding="utf-8")
        raise ValueError("IDEAS.md edit refused, rolled back:\n" + run.stdout.strip())


def _span(text: str, idea_id: str) -> tuple:
    m = re.search(rf'^<a id="{idea_id.lower()}"></a>\n### {idea_id} · ', text, re.M)
    if not m:
        raise KeyError(f"{idea_id} not in the idea pool")
    nxt = re.search(r'^(<a id="idea-\d{3}"></a>|---$|## )', text[m.end() :], re.M)
    return m.start(), m.end() + (nxt.start() if nxt else len(text) - m.end())


def set_axes(idea_id: str, construction: str, style: str, asset: str) -> None:
    """Write (or replace) a card's construction · style · asset (RF-TAXO-1).

    Descriptive only — the queue score, family and every gate ignore them. The checker
    enforces the enums and ``none`` construction / style on a ``method`` card.
    """
    tail = f" · construction `{construction}` · style `{style}` · asset `{asset}`"

    def change(text: str) -> str:
        a, b = _span(text, idea_id)
        block, n = re.subn(
            r"^(\*card:\* .* · role `\w+`)(?: · construction `\w+` · style `\w+` · asset `\w+`)?$",
            lambda m: m.group(1) + tail,
            text[a:b],
            count=1,
            flags=re.M,
        )
        if not n:
            raise ValueError(f"{idea_id} has no card")
        return text[:a] + block + text[b:]

    _edit(change)


def set_status(idea_id: str, status: str) -> None:
    """Move a card along the lifecycle (the checker enforces the queue cap)."""
    if status not in STATUSES:
        raise ValueError(f"status '{status}' not in {list(STATUSES)}")

    def change(text: str) -> str:
        a, b = _span(text, idea_id)
        block, n = re.subn(
            r"\*\*status: [^*]+\*\*", f"**status: {status}**", text[a:b], count=1
        )
        if not n:
            raise ValueError(f"{idea_id} has no status field")
        return text[:a] + block + text[b:]

    _edit(change)


def set_role(idea_id: str, role: str, *, date: str = "", note: str = "") -> None:
    """Set a card's role; with ``note`` also write (or replace) its ``*role:*`` line.

    The checker enforces the pairing rules: ``method`` only on a ``process`` card, never
    ``alpha`` on one, and a ``screened-fail`` / ``graveyard`` input needs the note.
    """
    if role not in ROLES:
        raise ValueError(f"role '{role}' not in {list(ROLES)}")
    if note and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError("a *role:* note needs date=YYYY-MM-DD")

    def change(text: str) -> str:
        a, b = _span(text, idea_id)
        block, n = re.subn(
            r"^(\*card:\* .* · role `)\w+(`(?: · .*)?)$",
            rf"\g<1>{role}\g<2>",
            text[a:b],
            count=1,
            flags=re.M,
        )
        if not n:
            raise ValueError(f"{idea_id} has no card")
        block = re.sub(r"^\*role:\* .*\n", "", block, flags=re.M)
        if role == "alpha":
            note_line = ""
        elif note:
            note_line = f"*role:* {date} · {note}"
        else:  # keep an existing note when only the role is restated
            old = re.search(r"^\*role:\* .*$", text[a:b], re.M)
            note_line = old.group(0) if old else ""
        if note_line:  # right under the card, away from where screens are appended
            at = re.search(r"^\*card:\* .*$", block, re.M).end()
            block = block[:at] + "\n" + note_line + block[at:]
        return text[:a] + block + text[b:]

    _edit(change)


def record_screen(
    idea_id: str,
    *,
    date: str,
    verdict: str,
    signal_id: str,
    spec_hash: str,
    summary: str,
    manifest_path: Optional[str] = None,
) -> None:
    """Append a ``*screen:*`` line to the card; PASS/FAIL may also move the status.

    The line is always written. The status moves only along ``SCREEN_MOVES``: a PASS
    lifts a ``screened-fail`` card, a FAIL leaves a ``screened-pass`` card where it is,
    and neither touches ``proposal`` onward. PROVISIONAL (no ledger row) is recorded but
    leaves the status alone: it is not a verdict the funnel may act on.
    """
    label = f"`{signal_id}`"
    if manifest_path:
        rel = os.path.relpath(os.path.abspath(manifest_path), parser.IDEAS.parent)
        label = f"[{label}]({rel.replace(os.sep, '/')})"
    line = f"*screen:* {date} · **{verdict}** · {label} · spec `{spec_hash[:12]}` · {summary}"
    status, movable = SCREEN_MOVES.get(verdict, (None, set()))

    def change(text: str) -> str:
        a, b = _span(text, idea_id)
        block = text[a:b]
        anchors = list(re.finditer(r"^\*(screen|sketch):\* .*$", block, re.M))
        if not anchors:
            raise ValueError(f"{idea_id} has no card to record a screen on")
        at = anchors[-1].end()
        block = block[:at] + "\n" + line + block[at:]
        current = re.search(r"\*\*status: ([^*]+)\*\*", block)
        if current and current.group(1) in movable:
            block = block.replace(current.group(0), f"**status: {status}**", 1)
        return text[:a] + block + text[b:]

    _edit(change)


def screen_summary(result: dict) -> str:
    """One line from a ``signals.screen`` result: the gate numbers and what failed."""
    p = result.get("primary", {})
    bh = result.get("fdr", {}).get("bh_adjusted_p")
    parts = [
        f"{result.get('gate_statistic', 'ic').upper()} {p.get('mean', float('nan')):.3f}"
        f" (NW t {p.get('tstat', float('nan')):.2f}, BH p {bh if bh is None else round(bh, 3)})"
    ]
    failed = result.get("checks", {}).get("baselines", {}).get("failed") or []
    if failed:
        parts.append("loses to " + ", ".join(failed))
    if not result.get("checks", {}).get("half_life", {}).get("passed", True):
        parts.append("half-life below the rebalance period")
    return "; ".join(parts)


__all__ = [
    "MAX_IN_FLIGHT",
    "InputEntry",
    "QueueEntry",
    "ROLES",
    "STATUSES",
    "inputs",
    "queue",
    "record_screen",
    "screen_summary",
    "set_axes",
    "set_role",
    "set_status",
]
