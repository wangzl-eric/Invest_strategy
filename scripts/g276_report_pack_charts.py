"""One-off (G276, 2026-12-23, research team): the strategy charts of the saved screen reports at the same 10% volatility.

The report template draws them that way for a new test; this brings the reports already committed along. For each report:
the committed picture is kept as ``<chart>_raw.png`` behind the fold 原样, the same saved returns are drawn at 10% volatility,
and only that block of ``report.md`` changes. Nothing is run again: the returns are the ones the recorded run saved, and a
report is skipped unless they give the volatilities printed in it.

    python scripts/g276_report_pack_charts.py [--write] <folder of a spec ...>
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from alpha_research.research_pack import iplots, plots
from alpha_research.research_pack.condition_pack import (
    BOOKS,
    _same_volatility,
    condition_run_dir,
)
from alpha_research.research_pack.home import mdhtml
from alpha_research.research_pack.report import _save_png
from alpha_research.research_pack.stages import StageStore
from alpha_research.signals import condition as C
from alpha_research.signals.spec import load_signal_manifest
from alpha_research.signals.store import run_dir


def _agree(printed: str, value: float) -> bool:
    """The printed percentage is this number, to its last digit."""
    digits = len(printed.partition(".")[2])
    return abs(float(printed) - 100 * value) <= 0.51 * 10**-digits


def screen(folder: Path, text: str):
    store = StageStore(run_dir(load_signal_manifest(folder / "signal.yaml")))
    books = {
        e["name"].replace("portfolio_", ""): store.get(e["stage"], e["name"])
        for e in store.manifest()["entries"]
        if e["name"].startswith("portfolio_") and e["kind"] != "json"
    }
    checked = 0
    for name, pf in books.items():
        label = "equal_weight_long" if name == "equal_weight" else f"{name} (net)"
        m = re.search(
            rf"^\| {re.escape(label)} \| [-\d.]+% \| ([\d.]+)% \|", text, re.M
        )
        if m:  # the equal-weight row is before costs in the older reports
            cols = ("net", "gross") if name == "equal_weight" else ("net",)
            vols = [pf[c].std(ddof=1) * np.sqrt(252) for c in cols if c in pf]
            if not any(_agree(m[1], v) for v in vols):
                raise ValueError(
                    f"{name}: saved returns do not give the printed volatility {m[1]}%"
                )
            checked += 1
    if not checked:
        raise ValueError("no volatility in the report to check the saved returns with")
    old = ["![cumulative](report_assets/cumulative.png)", ""]
    new = plots.same_volatility_block(
        {"cumulative": "cumulative"}, plots.multiples(books)
    )
    return old, new, {"cumulative": lambda: plots.fig_cumulative(books)}, checked


def condition(folder: Path, text: str):
    store = StageStore(
        condition_run_dir(C.load_condition_spec(folder / "condition.yaml"))
    )
    m = re.search(r"^\| volatility \| ([\d.]+)% \| ([\d.]+)% \|", text, re.M)
    for name, printed in zip(BOOKS, m.groups()):
        r = store.get("05_portfolio", f"returns_{name}")
        if not _agree(printed, r.std(ddof=1) * np.sqrt(252)):
            raise ValueError(
                f"{name}: saved returns do not give the printed volatility {printed}%"
            )
    same, k = _same_volatility(store)
    charts = {"books": "books", "drawdown": "drawdown"}
    old = [line for s in charts for line in (f"![{s}](report_assets/{s}.png)", "")]
    figs = {
        "books": lambda: plots.fig_books(same, iplots.SAME_BOOKS),
        "drawdown": lambda: plots.fig_drawdowns(same, iplots.SAME_DRAWDOWN),
    }
    return old, plots.same_volatility_block(charts, k), figs, 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    bad = 0
    for folder in args.folders:
        report = folder / "report.md"
        text = report.read_text(encoding="utf-8")
        if "_raw.png)" in text:
            print(f"{folder.name}: done already")
            continue
        try:
            read = condition if (folder / "condition.yaml").exists() else screen
            old, new, figs, checked = read(folder, text)
            a, b = "\n".join(old), "\n".join(new)
            if text.count(a) != 1:
                raise ValueError("the chart's place in the report was not found once")
        except (
            Exception
        ) as e:  # noqa: BLE001: one report that cannot be done does not stop the others
            bad += 1
            print(f"{folder.name}: skipped, {type(e).__name__}: {e}")
            continue
        said = next(line for line in new if line.startswith("每条线"))
        print(f"{folder.name}: {checked} volatilities agree. {said}")
        if not args.write:
            continue
        assets = folder / "report_assets"
        for stem, draw in figs.items():
            (assets / f"{stem}_raw.png").write_bytes(
                (assets / f"{stem}.png").read_bytes()
            )
            fig = draw()
            _save_png(fig, assets / f"{stem}.png")
            plt.close(fig)
        report.write_text(text.replace(a, b), encoding="utf-8")
        if list(folder.glob("*.html")):  # a report without a page gets none here
            print(f"    page: {mdhtml.refresh(report)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
