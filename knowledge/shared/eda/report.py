"""Turn check results into the implication table of ``eda.md``, and read ``eda_plan.md``.

The table sits between :data:`START` and :data:`END` in ``eda.md``. ``eda run`` writes it
from the checks it just ran; :func:`fill_table` (``eda fill``, and ``eda summary`` after it
writes the template) rebuilds it from the saved ``eda_results.json`` without running any
check again, so the order of ``run`` and ``summary`` does not matter (G7, PP-018, PP-140).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import ModuleType
from typing import Any, Dict, List, Optional, Sequence

from knowledge.shared.eda.checks import Check, Outcome, Result, collect

START, END = "<!-- eda-checks:start -->", "<!-- eda-checks:end -->"
RESULTS_FILE = "eda_results.json"
#: What the template holds between the markers until the table is written.
PLACEHOLDER = "(filled by `python -m knowledge.shared.eda run <folder>`)"
_CONCLUDED = re.compile(r"^Concluded:[ \t]*\*{0,2}\d{4}-\d{2}-\d{2}", re.M)


class FillError(RuntimeError):
    """The table cannot be filled from the saved results."""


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
        banner.append(
            f"> **Failure rows refuted by their own line (read each row for which way it was asked):** {items}."
        )
    if banner:
        out.insert(0, "\n".join(banner) + "\n")
    return "\n".join(out)


def results_json(results: Sequence[Result]) -> List[Dict[str, Any]]:
    return [
        {
            "check": r.check.name,
            "link": r.check.link,
            "implication": r.check.implication,
            "refuted_if": r.check.refuted_if,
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
        _write_table(md, implication_table(results))
        if is_concluded(
            md.read_text()
        ):  # the card's one HTML report, made with the Markdown (G224, DX173)
            from alpha_research.research_pack.home import mdhtml

            mdhtml.refresh(md)
            from knowledge.shared.eda import notebook

            notebook.refresh(
                folder
            )  # the walkthrough notebook of the saved outputs (G232)
    return folder / RESULTS_FILE


def _write_table(md: Path, table: str) -> bool:
    """Put ``table`` between the markers of ``md``; False when the markers are missing."""
    text = md.read_text()
    if START not in text or END not in text:
        return False
    pre, rest = text.split(START, 1)
    _, post = rest.split(END, 1)
    md.write_text(f"{pre}{START}\n{table}\n{END}{post}")
    return True


def table_text(md_text: str) -> Optional[str]:
    """What stands between the markers, stripped, or None when the markers are missing."""
    if START not in md_text or END not in md_text:
        return None
    return md_text.split(START, 1)[1].split(END, 1)[0].strip()


def table_unfilled(md_text: str) -> bool:
    """True when ``eda.md`` has the markers and only the placeholder (or nothing) between them."""
    body = table_text(md_text)
    return body is not None and body in ("", PLACEHOLDER)


def is_concluded(md_text: str) -> bool:
    """``eda.md`` section 8 carries a ``Concluded:`` date (the template's ``YYYY-MM-DD`` is not one)."""
    return bool(_CONCLUDED.search(md_text))


def _checks_module(folder: Path) -> Optional[ModuleType]:
    """The folder's ``checks.py`` imported for its check declarations only: no context is
    built and no check is called."""
    path = Path(folder) / "checks.py"
    if not path.exists():
        return None
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        f"eda_checks_{Path(folder).name}", path
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def saved_results(folder: Path, module: Optional[ModuleType] = None) -> List[Result]:
    """The results of the last ``eda run``, rebuilt from ``eda_results.json``.

    The implication and refutation text come from the saved file (runs since G7 save them)
    or else from the declarations in ``checks.py`` (imported, never run), so the table reads
    as the run wrote it. Nothing is computed again.
    """
    folder = Path(folder)
    path = folder / RESULTS_FILE
    if not path.exists():
        raise FillError(
            f"{path} does not exist: run `python -m knowledge.shared.eda run {folder}` first"
        )
    rows = json.loads(path.read_text())
    declared: Dict[str, Check] = {}
    if any("implication" not in r or "refuted_if" not in r for r in rows):
        mod = module if module is not None else _checks_module(folder)
        if mod is not None:
            declared = {fn.__eda_check__.name: fn.__eda_check__ for fn in collect(mod)}
    out: List[Result] = []
    for i, r in enumerate(rows):
        d = declared.get(r["check"])
        implication = r.get("implication") or (d.implication if d else "")
        refuted_if = r.get("refuted_if") or (d.refuted_if if d else "")
        if not implication or not refuted_if:
            raise FillError(
                f"{r['check']}: no implication text in {RESULTS_FILE} or checks.py; "
                "the table cannot be rebuilt without running the checks"
            )
        chk = Check(
            r["check"],
            r["link"],
            implication,
            refuted_if,
            r.get("tier", "descriptive"),
            bool(r.get("post_hoc", False)),
            i,
        )
        if r["status"] == "error":
            out.append(Result(chk, None, r.get("error"), float(r.get("seconds") or 0)))
        else:
            outcome = Outcome(
                r["status"], dict(r.get("numbers") or {}), r.get("note") or ""
            )
            out.append(Result(chk, outcome, None, float(r.get("seconds") or 0)))
    return out


def fill_table(folder: Path, module: Optional[ModuleType] = None) -> Path:
    """Write the implication table of ``eda.md`` from the saved ``eda_results.json``.

    Runs no check. Raises :class:`FillError` when ``eda.md``, its markers or the results are
    missing. Writing the same results twice gives the same table, so it is safe to repeat.
    """
    folder = Path(folder)
    md = folder / "eda.md"
    if not md.exists():
        raise FillError(
            f"{md} does not exist: `python -m knowledge.shared.eda summary` writes it"
        )
    table = implication_table(saved_results(folder, module))
    if not _write_table(md, table):
        raise FillError(f"{md} has no {START} ... {END} markers for the table")
    from knowledge.shared.eda import notebook

    notebook.refresh(
        folder
    )  # a concluded EDA gets its walkthrough notebook with its filled table (G232)
    return md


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
    "PLACEHOLDER",
    "RESULTS_FILE",
    "START",
    "FillError",
    "fill_table",
    "implication_table",
    "is_concluded",
    "plan_rows",
    "results_json",
    "saved_results",
    "table_text",
    "table_unfilled",
    "write_results",
]
