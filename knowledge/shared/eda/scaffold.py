"""``python -m knowledge.shared.eda new IDEA-0NN --slug <topic>``: a new EDA folder.

Creates ``knowledge/studies/<date>_eda_<slug>/`` with ``study.yaml`` (``kind: eda``),
``eda_plan.md`` (to fill and commit first), ``checks.py`` (the card's own analyses),
``eda.ipynb`` (standard panels + the checks) and ``eda.md`` from its template, with the
markers the implication table goes between (G7). ``eda run`` fills the table; the rest of
``eda.md`` is written after the data run. The EDA gate times the data run by
``eda_results.json``, so an ``eda.md`` scaffolded with the plan does not count as data.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Optional

import nbformat as nbf

from knowledge.shared.eda.data import cutoff, train_end

TEMPLATES = Path(__file__).with_name("templates")
REPO = Path(__file__).resolve().parents[3]
STUDIES = REPO / "knowledge" / "studies"

CHECKS_STUB = '''"""{card} EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2."""

from __future__ import annotations

from types import SimpleNamespace

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel

UNIVERSE: list = []  # tickers


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(UNIVERSE, clock=clock)
    # Interest and FRED values on the same trading days (both from knowledge.shared.eda.data):
    #   days = panel["ret"].index
    #   cash = load_cash(days, clock=clock)
    #   fred = load_fred(["VIXCLS", "DGS10"], on=days, clock=clock)
    return SimpleNamespace(panel=panel)


@eda_check(link="who", implication="...", refuted_if="...")
def example_check(ctx):
    return Outcome("undecided", {{}}, "not written yet")
'''

NOTEBOOK_CELLS = [
    (
        "markdown",
        "# EDA — {card}\n\nPlan: `eda_plan.md` (committed before this notebook ran). "
        "Lake data only. Descriptive cells read to {cutoff}; a P7 look reads the training "
        "period only, to {train_end} (DX52), and runs only through `predictive.run_look`. "
        "Every cell is descriptive unless it says P7.",
    ),
    (
        "code",
        "import sys, importlib.util, pathlib\n"
        "HERE = pathlib.Path.cwd()\n"
        "spec = importlib.util.spec_from_file_location('card_checks', HERE / 'checks.py')\n"
        "checks = importlib.util.module_from_spec(spec); spec.loader.exec_module(checks)\n"
        "from knowledge.shared.eda import panels as P, events as E, data as D\n"
        "ctx = checks.build_context()\n"
        "print('cutoff', D.cutoff().date())",
    ),
    ("markdown", "## P1 signal and input audit (required)"),
    (
        "code",
        "audit = P.audit({'close': ctx.panel['close']}, score=getattr(ctx, 'score', None))\n"
        "audit['inputs']['close']['coverage']",
    ),
    ("markdown", "## P4 events, regimes and change over time (required)"),
    (
        "code",
        "ev = E.load_events()\n"
        "P.event_windows(ctx.panel['close'].iloc[:, 0], ev)['table']",
    ),
    ("markdown", "## P8 redundancy (required)"),
    (
        "code",
        "# P.redundancy(ctx.score, {'vol': P.trailing_vol(ctx.panel['ret'])})['table']",
    ),
    ("markdown", "## The card's own checks (eda_plan.md §2)"),
    (
        "code",
        "from knowledge.shared.eda.checks import run_checks\n"
        "from knowledge.shared.eda.report import implication_table\n"
        "from IPython.display import Markdown\n"
        "results = run_checks(checks, ctx)\n"
        "Markdown(implication_table(results))",
    ),
]


def new_eda(
    card: str,
    slug: str,
    title: str = "",
    date: Optional[dt.date] = None,
    root: Path = STUDIES,
) -> Path:
    date = date or dt.date.today()
    folder = Path(root) / f"{date.isoformat()}_eda_{slug}"
    if folder.exists():
        raise FileExistsError(folder)
    folder.mkdir(parents=True)
    cut = cutoff().date().isoformat()
    fill = {
        "card": card,
        "title": title or slug.replace("_", " "),
        "date": date.isoformat(),
        "cutoff": cut,
        "train_end": train_end().date().isoformat(),
    }
    (folder / "study.yaml").write_text(
        f"id: {folder.name}\n"
        f"date: {date.isoformat()}\n"
        f"title: \"EDA: {fill['title']}\"\n"
        f'question: "Does the {card} mechanism hold up in the data, link by link?"\n'
        "status: active\n"
        "kind: eda\n"
        f"card: {card}\n"
        f"data_cutoff: {cut}\n"
        "inputs:\n"
        "  - name: fill in (each lake input)\n"
        "    source: fill in\n"
        "    series: fill in (codes this input reads)\n"
        "    read_from: fill in (first day the code reads)\n"
        "    # frequency: daily | weekly | monthly (required on a dataset whose sign-off limits it, SIGNOFF_LIMITS.yaml)\n"
        "    check: unverified\n"
        "report: eda_plan.md\n"
        f"ideas: [{card}]\n"
        'verdict: ""\n'
        'next_step: "fill eda_plan.md and commit it before any data run"\n'
    )
    for name in ("eda_plan.md", "eda.md"):
        (folder / name).write_text((TEMPLATES / name).read_text().format(**fill))
    (folder / "checks.py").write_text(CHECKS_STUB.format(**fill))
    nb = nbf.v4.new_notebook()
    nb.cells = [
        nbf.v4.new_markdown_cell(t.format(**fill))
        if k == "markdown"
        else nbf.v4.new_code_cell(t)
        for k, t in NOTEBOOK_CELLS
    ]
    nbf.write(nb, folder / "eda.ipynb")
    return folder


def write_summary_template(folder: Path, card: str, title: str = "") -> Path:
    """``eda.md`` from the template when it does not exist yet, then the implication table
    from the saved ``eda_results.json`` when the table is still the placeholder.

    It never writes over an existing ``eda.md`` and never puts the placeholder back over a
    filled table, so ``eda run`` and ``eda summary`` work in either order (G7, PP-140).
    """
    from knowledge.shared.eda.report import RESULTS_FILE, fill_table, table_unfilled

    folder = Path(folder)
    fill = {
        "card": card,
        "title": title,
        "date": dt.date.today().isoformat(),
        "cutoff": cutoff().date().isoformat(),
        "train_end": train_end().date().isoformat(),
    }
    out = folder / "eda.md"
    if not out.exists():
        out.write_text((TEMPLATES / "eda.md").read_text().format(**fill))
    if (folder / RESULTS_FILE).exists() and table_unfilled(out.read_text()):
        fill_table(folder)
    return out


__all__ = ["new_eda", "write_summary_template"]
