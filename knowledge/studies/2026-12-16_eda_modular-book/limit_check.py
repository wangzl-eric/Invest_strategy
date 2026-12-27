# 2026-12-27: created for G302 (research lead). Arithmetic on saved series only: no backtest, no look, no trial.
"""What the 1.5x limit leaves of the 10% volatility target, and the other hand numbers of IDEA-096's pages.

    PYTHONPATH=. python knowledge/studies/2026-12-16_eda_modular-book/limit_check.py     # writes results/limit_check.json

Reads the saved daily returns and month-end weights of the two studies of 2026-12-16 (training years, to 2021-12-31).
``tests/unit/test_base_book_limit.py`` computes the numbers again and compares them with the committed file.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "limit_check.json"
SD = HERE.parent / "2026-12-16_eda_signal-decomposition" / "results"
YEAR = 252
TARGET, LIMIT = 0.10, 1.5
STOCKS = ["SPY", "IWM", "EFA", "EEM", "EWJ"]
FIRST = "2006-07-31"  # the month-end whose weights are held on the first day of the page's window


def vol(x: pd.Series) -> float:
    return float(x.std() * YEAR**0.5)


def at_target(x: pd.Series) -> dict:
    """Sharpe ratio and deepest fall of a daily stream above cash, held at 10% volatility."""
    x = x.dropna()
    v = vol(x)
    grown = (1 + x * TARGET / v).cumprod()
    peak = grown.cummax().clip(lower=1.0)
    return {
        "sharpe": round(float(x.mean() * YEAR / v), 5),
        "max_dd": round(float((grown / peak - 1).min()), 4),
    }


def compute() -> dict:
    daily = pd.read_csv(SD / "daily.csv.gz", index_col=0, parse_dates=True)
    steps = pd.read_csv(
        HERE / "results" / "r0_daily.csv.gz", index_col=0, parse_dates=True
    )
    weights = pd.read_csv(
        SD / "book_weights.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    old, cand = weights.loc["recorded"], weights.loc["candidate"]
    book = daily["recorded"]

    held = old.abs().sum(axis=1)
    times = TARGET / vol(book)
    # the multiple that reaches 10%, cut where the whole book would pass 1.5 times the capital
    cut = (LIMIT / held).clip(upper=times)
    # a month-end's weights are held from the next session on
    daily_cut = cut.reindex(book.index.union(cut.index)).ffill().shift(1)
    daily_cut = daily_cut.reindex(book.index)
    held_in = held[held.index >= FIRST]

    dia = json.loads((SD / "diagnosis.json").read_text())["trend_split"]
    score = {
        k: v["mean_score_notional"]
        for k, v in dia.items()
        if "mean_score_notional" in v
    }
    size = json.loads((HERE / "results" / "r0.json").read_text())["recorded"][
        "notional_mean"
    ]
    cand_in = cand[cand.index >= FIRST]
    return {
        "made_from": "saved series, training years to 2021-12-31",
        "limit": {
            "vol_now": round(vol(book), 4),
            "times_to_target": round(times, 2),
            "held_mean": round(float(held_in.mean()), 3),
            "held_max": round(float(held_in.max()), 3),
            "wanted_mean": round(float(times * held_in.mean()), 2),
            "months_over_limit": round(float((times * held_in > LIMIT).mean()), 3),
            "vol_with_limit": round(vol(book * daily_cut), 4),
            "times_with_limit": round(float(daily_cut.mean()), 2),
        },
        "trend_step_at_10": {
            "without_timing": at_target(steps["recorded|A1"]),
            "book": at_target(steps["recorded"]),
        },
        "trend_score": {
            "mean_of_six": round(sum(score.values()) / len(score), 3),
            "by_book_size": round(
                sum(score[k] * size[k] for k in score) / sum(size.values()), 3
            ),
            "lowest": round(min(score.values()), 3),
            "highest": round(max(score.values()), 3),
        },
        "candidate_held": {
            "stocks_mean": round(float(cand_in[STOCKS].sum(axis=1).mean()), 3),
            "all_mean": round(float(cand_in.abs().sum(axis=1).mean()), 3),
        },
    }


if __name__ == "__main__":
    OUT.write_text(json.dumps(compute(), indent=1) + "\n", encoding="utf-8")
    print(OUT.read_text())
