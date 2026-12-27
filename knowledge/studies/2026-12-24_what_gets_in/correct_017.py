"""The saved "buy the best one" book of IDEA-017 with equal scores sharing the place (G302, 2026-12-27).

Accounting correction of a recorded run (2026-11-09, FAIL), not a new trial: the same saved scores, rebalance days,
timing and cost; only the booking of equal scores changes. HYG and LQD always carry one shared credit score. When the
rule prefers credit they tie for the single place, both get the average rank 1.5, and the saved book keeps neither: it
stood empty on 155 of 258 rebalance dates. Here each of the tied funds gets half of the place
(``guards.tied_books.share_equally``). The gates never read this book, so the verdict does not change, and how future
screens book equal scores stays as it is until the owner decides.

    python knowledge/studies/2026-12-24_what_gets_in/correct_017.py

Reads the recorded run in the main checkout (IBKR_SHARED_ROOT), nothing after 2025-09-30. First it proves that the old
booking gives back both saved net series (largest gap below 1e-9). Then it writes ``results/idea017_corrected.csv.gz``
(the long-only book) and ``results/idea017_long_short.csv.gz`` (the long-short book, which has no last place and is the
saved one unchanged; the basket page reads all books of a corrected run from here): date, gross, net, exposure (money held that
day; for the long-short book the sum of its weights, about zero), to the last day of the saved run.

HYG has scores before it has a price (first day of return 2007-04-12), so on earlier dates a half in HYG is empty and
earns nothing. The repaired book first buys at the open of 2003-10-02 (half in LQD), so its first day with a
return is 2003-10-03; the old booking has its first on 2004-02-04.
"""

from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import pandas as pd

from alpha_research.signals import evaluate as ev
from knowledge.shared.guards import tied_books

HERE = Path(__file__).resolve().parent
END = pd.Timestamp("2025-09-30")
OUT = {
    "top_1": "results/idea017_corrected.csv.gz",
    "signal": "results/idea017_long_short.csv.gz",
}


def main() -> None:
    shared = Path(os.environ.get("IBKR_SHARED_ROOT", str(HERE.parents[2])))
    found = glob.glob(str(shared / "data/signal_runs/credit_equity_wedge_idea017/*/"))
    assert len(found) == 1, found
    run = Path(found[0])
    told = json.loads((run / "signal_eval.json").read_text())
    assert told["scope"] == "cross_sectional" and not told.get("no_trade_band"), told

    def stage(rel):
        return pd.read_parquet(run / "stages" / rel)

    roo = stage("04_eval/open_to_open.parquet")
    rf = stage("04_eval/risk_free_daily.parquet").iloc[:, 0]
    scores = stage("03_scores/scores.parquet")[list(roo.columns)]
    assert max(scores.index.max(), roo.index.max(), rf.index.max()) <= END

    def book(w, long_short):
        w = w.reindex(columns=roo.columns).fillna(0.0)
        days = told["rebalance_days"]
        out = ev.portfolio_returns(
            w,
            roo,
            rf,
            rebalance_days=days,
            cost_bps=told["cost_bps_one_way"],
            self_financing=long_short,
        )
        money = ev.held(w, days).shift(2).where(roo.notna()).sum(axis=1)
        return out.assign(exposure=money.reindex(out.index))[
            ["gross", "net", "exposure"]
        ]

    name, best = ev.long_only_book(scores, told["scope"], len(roo.columns))
    assert name == "top_1", name
    both = ev.positions(scores, told["scope"], told["kind"])
    mended = tied_books.share_equally(scores, 1)
    tied = tied_books.at_the_cut(scores, 1)
    assert mended[~tied].equals(best[~tied]), "only the tied dates may change"
    print(f"best-one book: {tied_books.count(run)}")

    (HERE / "results").mkdir(exist_ok=True)
    for which, was, now in (("top_1", best, mended), ("signal", both, both)):
        saved = stage(f"05_portfolio/portfolio_{which}.parquet")
        again = book(was, which == "signal")
        assert again.index.equals(saved.index), which
        gap = float(
            (again[["gross", "net"]] - saved[["gross", "net"]]).abs().max().max()
        )
        assert gap < 1e-9, (which, gap)
        fixed = book(now, which == "signal")
        assert fixed.index.equals(saved.index), which
        fixed.rename_axis("date").to_csv(
            HERE / OUT[which],
            float_format="%.12g",
            compression={"method": "gzip", "mtime": 0},
        )
        print(
            f"{which}: the old booking gives back the saved net, largest gap {gap:.1e}; "
            f"{len(fixed)} days {fixed.index[0].date()} to {fixed.index[-1].date()} -> {OUT[which]}"
        )


if __name__ == "__main__":
    main()
