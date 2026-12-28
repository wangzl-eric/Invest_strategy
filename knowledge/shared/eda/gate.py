"""The mechanical half of spec-check item 7 ``eda`` (design §6).

``python -m knowledge.shared.eda check IDEA-0NN [--spec <signal.yaml|condition.yaml>]``
prints one finding per rule and exits 1 on any hold. The spec-check agent runs it and
copies the findings into ``precheck.json`` (judging the content of the analyses stays
the agent's job).

Rules, for alpha, conditioner and risk cards from :data:`EDA_REQUIRED_FROM` on (older cards
and method cards are exempt; owner DX42, risk cards added by DX106 on 2026-12-11):

1. the card has an ``*eda:*`` line linking ``../studies/<folder>/``; the folder exists with
   ``study.yaml`` ``kind: eda`` and ``card`` = this card;
2. ``eda_plan.md`` was committed before the data run (plan first, data second), and the
   data run before the spec. The data run is the first commit of ``eda_results.json`` (what
   ``eda run`` writes), or of ``eda.md`` in a folder without one: since G7 ``eda new``
   scaffolds ``eda.md`` with the plan, so ``eda.md``'s first commit no longer marks the data;
2b. a concluded ``eda.md`` (a ``Concluded:`` date) has its implication table filled, not the
   placeholder of the template (G7, PP-140: ``eda fill <folder>`` writes it from the saved
   results);
2c. from card IDEA-094 on, an ``eda.md`` that recommends ``close`` carries its failure review
   (``failure_review.py``, owner 2026-12-13, G132): where it failed, why in the data, what to
   add, and the choices the hypothesis fixed compared on the same events;
3. the plan's implication table covers who / pressure / trace / returns, and has at least as
   many ``failure:`` rows as the card's thesis lists failure conditions; it says for P2, P3,
   P5 and P6 whether each is used;
4. the P7 looks in the ledger match ``p7_looks.json`` and ``eda.md`` section 7, number at most
   three, each read the training period only (to the train end of the fixed split,
   2021-12-31, owner decision DX52), and the spec's ``n_trials`` is at least the number of
   looks + 1.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from knowledge.shared.eda.checks import CHAIN
from knowledge.shared.eda.data import train_end
from knowledge.shared.eda.failure_review import REQUIRED_FROM as REVIEW_FROM
from knowledge.shared.eda.failure_review import SKILL as REVIEW_SKILL
from knowledge.shared.eda.failure_review import problems as review_problems
from knowledge.shared.eda.failure_review import recommends_close
from knowledge.shared.eda.predictive import (
    LOOKS_FILE,
    MAX_LOOKS,
    card_looks,
    late_looks,
    wrong_family,
)
from knowledge.shared.eda.report import (
    PLACEHOLDER,
    RESULTS_FILE,
    is_concluded,
    plan_rows,
    table_unfilled,
)

REPO = Path(__file__).resolve().parents[3]
IDEAS = REPO / "knowledge" / "reports" / "IDEAS.md"
#: First card number that needs an EDA (the go-live of UP-21 on 2026-11-30; IDEA-062 was
#: the last card written before it).
EDA_REQUIRED_FROM = 63
_EDA_LINE = re.compile(
    r"^\*eda:\*.*?\.\./studies/([0-9]{4}-[0-9]{2}-[0-9]{2}_[A-Za-z0-9_.-]+)/", re.M
)
_ROLE = re.compile(r"role `([a-z_]+)`")
_FAMILY = re.compile(r"^\*card:\*.*?family `([a-z_]+)`", re.M)


def card_block(card: str, ideas: Path = IDEAS) -> str:
    text = Path(ideas).read_text()
    m = re.search(rf"^### {re.escape(card)} .*?(?=^### IDEA-|\Z)", text, re.S | re.M)
    if not m:
        raise KeyError(f"{card} not found in {ideas}")
    return m.group(0)


def card_number(card: str) -> int:
    return int(card.split("-")[1])


#: Card roles that need an EDA before their spec: alpha and conditioner (DX42), risk since
#: DX106 (2026-12-11, tightening only). Method and any other role stay exempt.
EDA_ROLES = ("alpha", "conditioner", "risk")


def eda_required(card: str, block: str) -> bool:
    role = _ROLE.search(block)
    if role and role.group(1) not in EDA_ROLES:
        return False
    return card_number(card) >= EDA_REQUIRED_FROM


def failure_conditions(block: str) -> int:
    """Number of bullets under the thesis's ``*When it fails:*``."""
    m = re.search(r"\*When it fails:\*\s*\n((?:[ \t]+- .*\n?)+)", block)
    return len(re.findall(r"^[ \t]+- ", m.group(1), re.M)) if m else 0


def _git(*args: str, cwd: Path = REPO) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def first_commit(path: Path) -> str:
    out = _git("log", "--diff-filter=A", "--format=%H", "--", str(path))
    return out.splitlines()[-1] if out else ""


def is_ancestor(a: str, b: str) -> bool:
    r = subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=REPO)
    return r.returncode == 0 and a != b


def _looks_in_md(md: Path) -> Optional[int]:
    """The count written in section 7 of eda.md (``Predictive looks: N``), or None."""
    m = re.search(r"Predictive looks:\s*(\d+|none|无)", md.read_text(), re.I)
    if not m:
        return None
    return 0 if m.group(1).lower() in ("none", "无") else int(m.group(1))


def gate(
    card: str, spec_path: Optional[Path] = None, ledger=None, ideas: Path = IDEAS
) -> Dict[str, Any]:
    block = card_block(card, ideas)
    findings: List[Dict[str, str]] = []

    def add(result: str, detail: str) -> None:
        findings.append({"result": result, "detail": detail})

    if not eda_required(card, block):
        add(
            "ok",
            f"{card} predates the EDA step (first card IDEA-{EDA_REQUIRED_FROM:03d}) or is not "
            "an alpha / conditioner / risk card: not required",
        )
        return {"card": card, "required": False, "status": "ok", "findings": findings}

    m = _EDA_LINE.search(block)
    if not m:
        add("hold", f"{card} has no *eda:* line linking ../studies/<folder>/")
        return {"card": card, "required": True, "status": "hold", "findings": findings}
    folder = REPO / "knowledge" / "studies" / m.group(1)
    sy = folder / "study.yaml"
    if not sy.exists():
        add("hold", f"{folder.relative_to(REPO)}/study.yaml is missing")
        return {"card": card, "required": True, "status": "hold", "findings": findings}
    meta = yaml.safe_load(sy.read_text()) or {}
    if meta.get("kind") != "eda" or meta.get("card") != card:
        add("hold", f"study.yaml must say kind: eda and card: {card}")
    else:
        add("ok", f"EDA folder {folder.relative_to(REPO)} (kind: eda, card {card})")

    plan, md = folder / "eda_plan.md", folder / "eda.md"
    for f in (plan, md):
        if not f.exists():
            add("hold", f"{f.relative_to(REPO)} is missing")
    if plan.exists() and md.exists():
        results = folder / RESULTS_FILE
        data = results if results.exists() else md
        cp, cm = first_commit(plan), first_commit(data)
        if not cp or not cm:
            add("hold", f"eda_plan.md and {data.name} must both be committed")
        elif not is_ancestor(cp, cm):
            add(
                "hold",
                f"eda_plan.md ({cp[:8]}) was not committed before the data run "
                f"({data.name} {cm[:8]})",
            )
        else:
            add(
                "ok",
                f"plan {cp[:8]} committed before the data run ({data.name} {cm[:8]})",
            )
        if spec_path and cm:
            cs = _git("log", "-1", "--format=%H", "--", str(spec_path))
            if not cs:
                add("hold", f"{spec_path} is not committed")
            elif not (cm == cs or is_ancestor(cm, cs)):
                add(
                    "hold",
                    f"the data run ({data.name} {cm[:8]}) was not committed before the spec ({cs[:8]})",
                )
            else:
                add("ok", f"the data run committed before the spec ({cs[:8]})")
    if md.exists():
        text = md.read_text()
        if is_concluded(text) and table_unfilled(text):
            add(
                "hold",
                f"eda.md is concluded but section 2 still holds the placeholder {PLACEHOLDER!r}: "
                f"python -m knowledge.shared.eda fill {folder.relative_to(REPO)}",
            )
        if is_concluded(text):
            from knowledge.shared.eda import notebook

            nb_state = notebook.state(folder)
            if nb_state != "fresh":
                add(
                    "hold",
                    f"the walkthrough notebook of the saved outputs is {nb_state}: "
                    f"python -m knowledge.shared.eda notebook {folder.relative_to(REPO)} (G232)",
                )
            else:
                add("ok", "the walkthrough notebook of the saved outputs is up to date")
        if card_number(card) >= REVIEW_FROM and recommends_close(text):
            owed = review_problems(text)
            if owed:
                add(
                    "hold",
                    "eda.md recommends close without its failure review: "
                    + "; ".join(owed)
                    + f". How: {REVIEW_SKILL}",
                )
            else:
                add("ok", "the close carries its failure review and scope comparison")

    if plan.exists():
        rows = plan_rows(plan)
        links = [r.get("link", "") for r in rows]
        missing = [c for c in CHAIN if c not in links]
        n_fail = failure_conditions(block)
        got_fail = sum(1 for lk in links if lk.startswith("failure"))
        if missing:
            add("hold", f"the plan has no implication for: {', '.join(missing)}")
        if got_fail < n_fail:
            add(
                "hold",
                f"the thesis lists {n_fail} failure conditions; the plan tests {got_fail}",
            )
        if not missing and got_fail >= n_fail:
            add(
                "ok",
                f"plan covers the chain and {got_fail} failure rows ({n_fail} in the thesis)",
            )
        text = plan.read_text()
        unstated = [
            p for p in ("P2", "P3", "P5", "P6") if not re.search(rf"\b{p}\b", text)
        ]
        if unstated:
            add("hold", f"the plan does not say whether {', '.join(unstated)} are used")

    looks_file = folder / LOOKS_FILE
    local = json.loads(looks_file.read_text()) if looks_file.exists() else []
    try:
        held = card_looks(card, ledger)
        n_ledger = len(held)
    except (
        Exception
    ) as exc:  # noqa: BLE001 — a missing ledger is a finding, not a crash
        n_ledger = None
        add("hold", f"the signal ledger could not be read ({type(exc).__name__})")
    if n_ledger is not None:
        n_md = _looks_in_md(md) if md.exists() else None
        if n_ledger > MAX_LOOKS:
            add("hold", f"{n_ledger} predictive looks in the ledger (cap {MAX_LOOKS})")
        if n_ledger != len(local):
            add(
                "hold",
                f"ledger holds {n_ledger} P7 looks, {LOOKS_FILE} lists {len(local)}",
            )
        if n_md is None:
            add("hold", "eda.md section 7 has no 'Predictive looks: N' line")
        elif n_md != n_ledger:
            add(
                "hold",
                f"eda.md says {n_md} predictive looks, the ledger holds {n_ledger}",
            )
        else:
            add("ok", f"{n_ledger} predictive look(s), ledger = {LOOKS_FILE} = eda.md")
        late = late_looks(held)
        if len(late):
            named = ", ".join(
                f"{sid} (clock {clock})"
                for sid, clock in zip(late["signal_id"], late["research_clock"])
            )
            add(
                "hold",
                f"a P7 look reads the training period only, to {train_end().date()} "
                f"(DX52); later or undated: {named}",
            )
        elif n_ledger:
            add(
                "ok",
                f"every P7 look stops at the train end {train_end().date()} or earlier",
            )
        family = _FAMILY.search(block)
        family = family.group(1) if family else None
        wrong = wrong_family(held, family)
        if len(wrong):
            named = ", ".join(
                f"{sid} ({got})"
                for sid, got in zip(wrong["signal_id"], wrong["family"])
            )
            add(
                "hold",
                f"a P7 look is recorded under the card's family ({family}); under another one: {named}",
            )
        elif n_ledger:
            add("ok", f"every P7 look is in the card's family {family}, or known")
        if spec_path:
            spec = yaml.safe_load(Path(spec_path).read_text()) or {}
            n_trials = int(spec.get("n_trials") or 0)
            if n_trials < n_ledger + 1:
                add(
                    "hold",
                    f"spec n_trials {n_trials} < {n_ledger} P7 looks + this spec",
                )
            else:
                add("ok", f"spec n_trials {n_trials} ≥ {n_ledger} P7 looks + 1")

    status = "hold" if any(f["result"] == "hold" for f in findings) else "ok"
    return {
        "card": card,
        "required": True,
        "status": status,
        "findings": findings,
        "folder": str(folder.relative_to(REPO)),
    }


__all__ = [
    "EDA_REQUIRED_FROM",
    "EDA_ROLES",
    "card_block",
    "eda_required",
    "failure_conditions",
    "gate",
]
