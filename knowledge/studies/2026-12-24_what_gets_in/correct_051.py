"""The saved book of IDEA-051 with the dollar index read only after its release (G296, 2026-12-24).

Accounting correction of a recorded run (signal ledger row 20, 2026-11-08, FAIL), not a new trial: the same card, the
same saved scores rule, positions, rebalance days and cost; only the day a value of DTWEXBGS can first be used changes,
from one day after its date to the weekly release (``pit.available_dates``, G286). The verdict does not change.

    python knowledge/studies/2026-12-24_what_gets_in/correct_051.py

Reads the recorded run and the FRED series in the main checkout (IBKR_SHARED_ROOT), nothing after 2025-09-30. First it
proves that with the old dates it gets back the saved scores and the saved net series (largest gap below 1e-9). Then it
writes ``results/idea051_corrected.csv.gz`` (the long-only book) and ``results/idea051_corrected_long_short.csv.gz``:
date, gross, net, exposure (money held that day), to the last day of the saved run.
"""

from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data import pit
from alpha_research.signals import evaluate as ev

HERE = Path(__file__).resolve().parent
END = pd.Timestamp("2025-09-30")
OUT = {
    "long_flat": "results/idea051_corrected.csv.gz",
    "signal": "results/idea051_corrected_long_short.csv.gz",
}


def saved_run() -> Path:
    """The folder of the recorded run of 2026-11-08 in the main checkout."""
    shared = Path(os.environ.get("IBKR_SHARED_ROOT", str(HERE.parents[2])))
    found = glob.glob(str(shared / "data/signal_runs/dollar_trend_idea051/*/"))
    assert len(found) == 1, found
    return Path(found[0])


def scores_twice(run: Path):
    """(the scores with the old dates, the corrected scores); the old ones must be the saved ones, or nothing is given."""
    scores = pd.read_parquet(run / "stages/03_scores/scores.parquet")
    assert scores.index.max() <= END
    raw = pd.read_parquet(
        run.parents[3]
        / "data_lake/clean/fred/macro/global/native/series_id=DTWEXBGS/part-000.parquet",
        columns=["date", "value"],
    )
    dollar = pd.Series(
        raw["value"].to_numpy(float), index=pd.to_datetime(raw["date"])
    ).sort_index()
    dollar = dollar.loc[:END].dropna()

    def score_with(available):
        """The card's signal (minus the 63-session log change) with each value usable from ``available``."""
        level = pd.Series(dollar.to_numpy(), index=available).groupby(level=0).last()
        level = level.reindex(level.index.union(scores.index)).ffill()
        level = level.reindex(scores.index)
        s = -(np.log(level) - np.log(level.shift(63)))
        return pd.DataFrame({c: s for c in scores.columns}).where(scores.notna())

    old = score_with(dollar.index + pd.Timedelta(days=1))
    gap = float((old - scores).abs().max().max())
    assert gap < 1e-9 and (old.isna() == scores.isna()).all().all(), f"scores: {gap}"
    new = score_with(pit.available_dates("DTWEXBGS", dollar.index))
    return old, new


def main() -> None:
    run = saved_run()
    told = json.loads((run / "signal_eval.json").read_text())
    assert told["scope"] == "time_series" and not told.get("no_trade_band"), told

    def stage(rel):
        return pd.read_parquet(run / "stages" / rel)

    roo = stage("04_eval/open_to_open.parquet")
    rf = stage("04_eval/risk_free_daily.parquet").iloc[:, 0]
    assert max(roo.index.max(), rf.index.max()) <= END
    old, new = scores_twice(run)

    def book(sc, which):
        if which == "signal":
            w = ev.positions(sc, told["scope"], told["kind"])
        else:
            w = ev.long_only_book(sc, told["scope"], len(roo.columns))[1]
        w = w.reindex(columns=roo.columns).fillna(0.0)
        out = ev.portfolio_returns(
            w,
            roo,
            rf,
            rebalance_days=told["rebalance_days"],
            cost_bps=told["cost_bps_one_way"],
            self_financing=False,
        )
        money = ev.held(w, told["rebalance_days"]).shift(2)
        money = money.where(roo.notna()).sum(axis=1)
        return out.assign(exposure=money.reindex(out.index))[
            ["gross", "net", "exposure"]
        ]

    (HERE / "results").mkdir(exist_ok=True)
    for which, name in OUT.items():
        saved = stage(f"05_portfolio/portfolio_{which}.parquet")
        again = book(old, which)
        assert again.index.equals(saved.index), which
        gap = float(
            (again[["gross", "net"]] - saved[["gross", "net"]]).abs().max().max()
        )
        assert gap < 1e-9, (which, gap)
        fixed = book(new, which)
        assert fixed.index.equals(saved.index), which
        fixed.rename_axis("date").to_csv(
            HERE / name,
            float_format="%.12g",
            compression={"method": "gzip", "mtime": 0},
        )
        print(
            f"{which}: old dates give back the saved net, largest gap {gap:.1e}; "
            f"corrected {len(fixed)} days {fixed.index[0].date()} to {fixed.index[-1].date()} -> {name}"
        )


if __name__ == "__main__":
    main()
