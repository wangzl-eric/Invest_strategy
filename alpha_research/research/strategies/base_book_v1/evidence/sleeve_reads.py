# 2026-12-13: created by researcher ml-lit-basis (lead goal G125, theme base-book).
"""Two reads behind evidence_by_sleeve.md: weights and co-movement only, no average return is computed or printed.

1. What the commodity sleeve holds: month-end weights of the recorded book's own sleeve rule (inverse volatility,
   63 sessions) on its six funds.
2. How much of each core sleeve's weekly ups and downs is the move of the 7-10 year Treasury fund (IEF) or of SPY:
   the R-squared of one regression each.

Both read the prices saved by the recorded run d8cba4eb (rp_trend_book_v1), which end at the review's clock. Nothing of
base_book_v1 is built here: its trend and carry sleeves are not touched.

    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/evidence/sleeve_reads.py --runs <backtest_runs folder>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from alpha_research.portfolio.allocator import inverse_vol_sleeve

HERE = Path(__file__).resolve().parent
RUN = "d8cba4eb"
VOL_WINDOW = 63
WEEK = 5
SLEEVES: Dict[str, List[str]] = {
    "equity": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "rates": ["SHY", "IEF", "TLT"],
    "inflation": ["TIP"],
    "credit": ["LQD", "HYG", "EMB"],
    "commodity": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
}


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(index, index=index)
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).last().values)


def commodity_weights(prices: pd.DataFrame) -> Dict[str, Any]:
    names = SLEEVES["commodity"]
    w = inverse_vol_sleeve(prices, names, VOL_WINDOW).reindex(month_ends(prices.index))
    w = w[w.sum(axis=1) > 0]
    w = w.div(w.sum(axis=1), axis=0) * 100.0

    def read(part: pd.DataFrame) -> Dict[str, Any]:
        metal = part[["GLD", "SLV"]].sum(axis=1)
        return {
            "month_ends": int(len(part)),
            "first": str(part.index[0].date()),
            "last": str(part.index[-1].date()),
            "mean_weight": {t: round(float(part[t].mean()), 1) for t in names},
            "gold_and_silver": {
                "mean": round(float(metal.mean()), 1),
                "min": round(float(metal.min()), 1),
                "max": round(float(metal.max()), 1),
            },
        }

    return {"all": read(w), "since_all_six_trade": read(w[w["CPER"].fillna(0) > 0])}


def r_squared(y: pd.Series, x: pd.Series) -> Dict[str, Any]:
    both = pd.concat([y, x], axis=1).dropna()
    c = float(np.corrcoef(both.iloc[:, 0], both.iloc[:, 1])[0, 1])
    return {
        "r2": round(c * c, 2),
        "sign": "+" if c > 0 else "-",
        "weeks": int(len(both)),
    }


def co_movement(prices: pd.DataFrame, start: str) -> Dict[str, Any]:
    ret = prices.pct_change(fill_method=None)
    series = {t: ret[t] for t in ["TIP", "LQD", "HYG", "EMB"]}
    for name, names in SLEEVES.items():
        w = inverse_vol_sleeve(prices, names, VOL_WINDOW)
        w = w.div(w.sum(axis=1), axis=0)
        series[f"sleeve:{name}"] = (w.shift(1) * ret[names]).sum(axis=1, min_count=1)
    frame = (
        pd.DataFrame({**series, "IEF": ret["IEF"], "SPY": ret["SPY"]})
        .loc[start:]
        .dropna()
    )
    block = np.arange(len(frame)) // WEEK
    weekly = (1 + frame).groupby(block).prod() - 1
    return {
        "from": str(frame.index[0].date()),
        "to": str(frame.index[-1].date()),
        "share_explained": {
            k: {
                "by_IEF": r_squared(weekly[k], weekly["IEF"]),
                "by_SPY": r_squared(weekly[k], weekly["SPY"]),
            }
            for k in series
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--runs",
        type=Path,
        required=True,
        help="folder that holds the saved review runs",
    )
    prices = pd.read_parquet(
        ap.parse_args().runs / RUN / "stages/01_data/prices.parquet"
    )
    out = {
        "run": RUN,
        "prices_to": str(prices.index[-1].date()),
        "commodity_sleeve_weights_pct": commodity_weights(prices),
        # EMB, the last of the credit funds, starts in December 2007
        "co_movement_weekly": co_movement(prices, "2008-01-01"),
    }
    (HERE / "sleeve_reads.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
