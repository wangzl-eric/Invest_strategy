"""Turn check results into the implication table of ``eda.md``, and read ``eda_plan.md``."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Sequence

from knowledge.shared.eda.checks import Result

START, END = "<!-- eda-checks:start -->", "<!-- eda-checks:end -->"
RESULTS_FILE = "eda_results.json"
_MARK = {
    "holds": "holds",
    "refuted": "**refuted**",
    "undecided": "undecided",
    "error": "**error**",
}


def _fmt(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.3g}"
    return str(v)


def implication_table(results: Sequence[Result]) -> str:
    """Markdown table: one row per check; post-hoc checks are listed separately."""
    head = (
        "| check | link | implication | refuted if | result | key numbers |\n"
        "|---|---|---|---|---|---|"
    )
    pre = [r for r in results if not r.check.post_hoc]
    post = [r for r in results if r.check.post_hoc]

    def row(r: Result) -> str:
        nums = (
            ""
            if r.outcome is None
            else ", ".join(f"{k} {_fmt(v)}" for k, v in r.outcome.numbers.items())
        )
        note = "" if r.outcome is None else r.outcome.note
        cell = f"{_MARK[r.status]}" + (f" — {note}" if note else "")
        tier = " (P7)" if r.check.tier == "predictive" else ""
        return (
            f"| `{r.check.name}`{tier} | {r.check.link} | {r.check.implication} | "
            f"{r.check.refuted_if} | {cell} | {nums} |"
        )

    out = [head] + [row(r) for r in pre]
    if post:
        out += [
            "",
            "*Post hoc (added after the plan; not primary evidence):*",
            "",
            head,
        ]
        out += [row(r) for r in post]
    refuted = [r.check for r in pre if r.status == "refuted"]
    chain = [c for c in refuted if not c.link.startswith("failure:")]
    fails = [c for c in refuted if c.link.startswith("failure:")]
    banner = []
    if chain:
        items = ", ".join(f"{c.name} ({c.link})" for c in chain)
        banner.append(f"> **Chain links refuted:** {items}.")
    if fails:
        items = ", ".join(f"{c.name} ({c.link.split(':', 1)[1]})" for c in fails)
        banner.append(f"> **Failure conditions not found in the data:** {items}.")
    if banner:
        out.insert(0, "\n".join(banner) + "\n")
    return "\n".join(out)


def results_json(results: Sequence[Result]) -> List[Dict[str, Any]]:
    return [
        {
            "check": r.check.name,
            "link": r.check.link,
            "tier": r.check.tier,
            "post_hoc": r.check.post_hoc,
            "status": r.status,
            "numbers": {} if r.outcome is None else r.outcome.numbers,
            "note": "" if r.outcome is None else r.outcome.note,
            "error": r.error,
            "seconds": round(r.seconds, 2),
        }
        for r in results
    ]


def write_results(results: Sequence[Result], folder: Path) -> Path:
    """``eda_results.json`` in the folder, and the table between the markers of ``eda.md``."""
    folder = Path(folder)
    (folder / RESULTS_FILE).write_text(
        json.dumps(results_json(results), indent=2, default=str) + "\n"
    )
    md = folder / "eda.md"
    if md.exists():
        text = md.read_text()
        if START in text and END in text:
            pre, rest = text.split(START, 1)
            _, post = rest.split(END, 1)
            md.write_text(f"{pre}{START}\n{implication_table(results)}\n{END}{post}")
    return folder / RESULTS_FILE


def plan_rows(plan_path: Path) -> List[Dict[str, str]]:
    """Rows of the implication table in ``eda_plan.md`` (the first table whose header has a
    ``link`` column)."""
    rows: List[Dict[str, str]] = []
    header: List[str] = []
    for line in Path(plan_path).read_text().splitlines():
        if not line.strip().startswith("|"):
            if header and rows:
                break
            header = [] if not rows else header
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not header:
            if any(c.lower() == "link" for c in cells):
                header = [c.lower() for c in cells]
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        rows.append(dict(zip(header, cells)))
    return rows


__all__ = [
    "END",
    "RESULTS_FILE",
    "START",
    "implication_table",
    "plan_rows",
    "results_json",
    "write_results",
]
