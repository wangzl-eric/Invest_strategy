"""IDEA-086's saved book against the falls of 60/40 (plan of IDEA-120, section 8): a reading, no new run, no try.

The recorded condition test trades at the next open and books every day close to close, so its saved days are already
marked at the close. :func:`saved_days` is the one place that takes a series from the repo: the saved targets go through
the review engine again and must give back the saved series, else nothing is shown. The fixed mix goes the same way.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd

START, END = "2006-08-01", "2021-12-31"
FULL = 0.6  # SPY's weight without the gate
RISKY, BILLS = ["SPY", "IEF"], ["SGOV", "BIL"]
RUN = (
    "signal_runs/cond_trend_gate_6040_equity_leg/"
    "b536673e126ec06cdb7ec9399ffba979b1a1025b62e8039cfe996d0ada522065"
)


def read(run: Path | None = None) -> Dict[str, pd.DataFrame]:
    """The files of the recorded run, cut at 2021-12-31 as they are read."""
    if run is None:
        import os

        run = Path(os.environ["IBKR_SHARED_ROOT"]) / "data" / RUN
    names = {
        "targets": "03_scores/weights_gated",
        "gate": "02_features/gate",
        "saved": "05_portfolio/returns_gated",
        "tr": "01_data/etf_bars.tr_index",
        "close": "01_data/etf_bars.close",
        "open": "01_data/etf_bars.open",
        "bill": "01_data/fred.value",
    }
    return {
        k: pd.read_parquet(run / "stages" / f"{v}.parquet").loc[:END]
        for k, v in names.items()
    }


def saved_days(x, targets: pd.DataFrame) -> pd.DataFrame:
    """Daily net return and held weights of month-end targets, as the recorded test booked them."""
    from alpha_research.backtests.costs.ibkr import COST_MODELS, IBKRFixedCost
    from alpha_research.factory.config import load_factory_config
    from alpha_research.review.engine import run_weights_backtest

    cfg, cols = load_factory_config(), [*RISKY, *BILLS]
    tr = x["tr"][cols]
    adj = x["open"][cols] * tr / x["close"][cols]
    rate = bill_a_session(x["bill"]["DTB3"], tr.index)
    r = run_weights_backtest(
        targets[cols],
        tr,
        shift_bars=1,
        open_prices=adj,
        cash_rate=rate,
        financing_spread=cfg.financing_spread(),
        cost_bps=5.0,
        cost_fn=IBKRFixedCost(
            nav=cfg.design_capital(), slippage_bps=5.0, **COST_MODELS["ibkr_tiered"]
        ),
    )
    return r.weights.assign(ret=r.daily_returns, cash=rate.reindex(r.weights.index))


def bill_a_session(level: pd.Series, days: pd.DatetimeIndex) -> pd.Series:
    """The saved DTB3 stands on the days it was available already; the last one known, a session."""
    every = days.union(level.index)
    return (level.reindex(every).ffill().reindex(days) / 100 / 252).fillna(0.0)


def mix_targets(targets: pd.DataFrame) -> pd.DataFrame:
    """The gated book's own average weights over the period, set at the same month ends; bills in the fund it held."""
    rows = targets.dropna(how="all")
    held = rows.reindex(targets.index).ffill().shift(1).loc[START:END]
    mean = held[RISKY].mean()
    out = pd.DataFrame(np.nan, targets.index, targets.columns)
    fund = (
        rows[BILLS].div(rows[BILLS].sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    )
    out.loc[rows.index, RISKY] = np.tile(mean.to_numpy(), (len(rows), 1))
    out.loc[rows.index, BILLS] = fund.mul(1 - mean.sum()).to_numpy()
    return out


def evaluate(x, falls: pd.DataFrame, days_of=saved_days) -> dict:
    """The two books in each fall, and when the gate had cut SPY below half its full weight and let it back."""
    import looks

    gated = days_of(x, x["targets"])
    kept = x["saved"].iloc[:, 0]
    if len(kept.index.symmetric_difference(gated.index)) or not np.allclose(
        gated["ret"], kept, rtol=0, atol=1e-10
    ):
        raise AssertionError("the saved weights do not give back the saved days")
    mix = days_of(x, mix_targets(x["targets"]))
    a, b = looks.points(gated["ret"], falls), looks.points(mix["ret"], falls)
    low = gated["SPY"] < FULL / 2
    rows = []
    for i, f in enumerate(falls.itertuples()):
        here = low[(low.index >= f.start) & (low.index <= f.low)]
        below = here.index[here.to_numpy()]
        cut = back = None
        if len(below):
            cut = below[0]
            if cut == f.start:  # it was cut before the high: say since when
                before = low[: f.start]
                full = before.index[~before.to_numpy()]
                cut = (
                    before.index[before.index > full[-1]][0]
                    if len(full)
                    else before.index[0]
                )
            after = low[low.index > below[0]]
            up = after.index[~after.to_numpy()]
            back = up[0] if len(up) else None
        rows.append(
            {
                "start": str(f.start.date()),
                "low": str(f.low.date()),
                "gated": float(a[i]),
                "fixed mix": float(b[i]),
                "avoided": float(a[i] - b[i]),
                "SPY below half from": None if cut is None else str(cut.date()),
                "back from": None if back is None else str(back.date()),
            }
        )
    early = (falls["start"].dt.year != 2008).to_numpy()
    g, m = gated.loc[START:END], mix.loc[START:END]
    return {
        "falls": rows,
        "avoided, all falls": float((a - b).sum()),
        "avoided, without the falls that begin in 2008": float((a - b)[early].sum()),
        "sharpe": {
            "gated": looks.sharpe(g["ret"], g["cash"]),
            "fixed mix": looks.sharpe(m["ret"], m["cash"]),
        },
        "average SPY": float(g["SPY"].mean()),
    }


def overlap(gate: pd.DataFrame, f: Dict[str, pd.DataFrame]) -> dict:
    """Panel P8: on what share of sessions both states, or neither, cut the shares."""
    out = {}
    for step in ("step 2", "step 3"):
        both = (
            pd.concat([f[step]["shares"], gate["SPY"]], axis=1, join="inner")
            .loc[START:END]
            .dropna()
        )
        a, b = both.iloc[:, 0] <= 0.5, both.iloc[:, 1] <= 0.5
        out[step] = {
            "both cut": float((a & b).mean()),
            "neither": float((~a & ~b).mean()),
        }
    return out
