# 2026-12-13: written by researcher ml-lit-basis (IDEA-091 EDA, theme base-book).
"""The baselines IDEA-091 would be judged against: the core without the rule, 60/40 and SPY. Not the idea's own curve.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_won_back_falls/baseline.py   # data/baseline.json, data/clean/baseline.csv

* **core**: the five asset-class sleeves of the draft ``base_book_v1`` at a 2.1% volatility target, usual one-year window
  (``checks.Core``), weights fixed on the month's last close and held from the next session.
* **sixty_forty**: SPY 60 / IEF 40, back to target at each month's last close, drifting in between.
* **spy**: SPY bought once and held.

All three pay 5 bp on what they trade (``base_book_v1``'s slippage); commissions are not counted. Returns are total returns;
idle money of the core sits in the cash ETF. Data to 2025-09-30 (DX42). Two common scales are constant multiples of the
return over cash, after the fact: 10% volatility a year, and a 10% deepest fall.

Numbers are given on the prices as recorded and with untraded closes carried forward (``clean_prices.py``, added after the
first run); the daily file and the charts use the second. ``matched`` is SPY held at the core's own beta, the rest in cash.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd
from clean_prices import CLEAN, context, load_checks

HERE = Path(__file__).resolve().parent
COST = 0.0005
TRAIN_END = pd.Timestamp("2021-12-31")


def monthly_mix(
    ret: pd.DataFrame, rebal: pd.DatetimeIndex, mix: Dict[str, float]
) -> pd.Series:
    """A fixed mix set back to target at each rebalance, 5 bp on what it trades, from the session after the first."""
    cols = list(mix)
    target = np.array([mix[c] for c in cols])
    r = ret.loc[ret.index > rebal[0], cols].to_numpy()
    days = ret.index[ret.index > rebal[0]]
    on = set(rebal)
    v, out = target.copy(), []
    for i, d in enumerate(days):
        grown = v * (1.0 + r[i])
        gain = grown.sum() - 1.0
        v = grown / grown.sum()
        cost = 0.0
        if d in on:
            cost = COST * float(np.abs(v - target).sum())
            v = target.copy()
        out.append((1.0 + gain) * (1.0 - cost) - 1.0)
    return pd.Series(out, days)


def core_net(ctx: Any) -> pd.Series:
    """The core's daily return less 5 bp on the change of its weights at each rebalance."""
    daily = ctx.value.pct_change().dropna()
    change = ctx.weights.diff().abs().sum(axis=1)
    change.iloc[0] = ctx.weights.iloc[0].abs().sum()
    charge = (COST * change).reindex(daily.index).fillna(0.0)
    return daily - charge


def deepest(x: np.ndarray) -> float:
    level = np.r_[1.0, np.cumprod(1.0 + x)]
    return float((level / np.maximum.accumulate(level) - 1.0).min())


def stats(r: pd.Series, cash: pd.Series) -> Dict[str, float]:
    c = cash.reindex(r.index).to_numpy()
    x = r.to_numpy() - c
    vol = float(x.std(ddof=1) * np.sqrt(252))
    by_vol = 0.10 / vol
    low, high = 0.01, 40.0
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if deepest(c + mid * x) > -0.10 else (low, mid)
    by_fall = (low + high) / 2
    over = float(x.mean() * 252)
    return {
        "sharpe": over / vol,
        "over_cash_a_year": over,
        "volatility": vol,
        "max_drawdown": deepest(r.to_numpy()),
        "at_10_vol": {
            "multiple": by_vol,
            "over_cash_a_year": by_vol * over,
            "max_drawdown": deepest(c + by_vol * x),
        },
        "at_10_drawdown": {"multiple": by_fall, "over_cash_a_year": by_fall * over},
    }


STREAMS = ("core", "sixty_forty", "spy", "matched")


def baselines(m: Any, ctx: Any) -> pd.DataFrame:
    rebal = ctx.weights.index
    frame = pd.DataFrame(
        {
            "core": core_net(ctx),
            "sixty_forty": monthly_mix(ctx.ret, rebal, {"SPY": 0.6, "IEF": 0.4}),
            "spy": monthly_mix(ctx.ret, rebal[:1], {"SPY": 1.0}),
        }
    ).dropna()
    frame["cash"] = m.cash_return(ctx).reindex(frame.index)
    if frame["cash"].isna().any():
        raise ValueError("a day of the baselines has no T-bill rate")
    over = frame.sub(frame["cash"], axis=0)
    beta = float(over["core"].cov(over["spy"]) / over["spy"].var())
    frame["matched"] = frame["cash"] + beta * over["spy"]
    frame.attrs["beta"] = beta
    return frame


def summary(frame: pd.DataFrame) -> Dict[str, Any]:
    parts = {
        "all": frame,
        "to_2021": frame.loc[:TRAIN_END],
        "from_2022": frame.loc[frame.index > TRAIN_END],
    }
    return {
        "from": str(frame.index[0].date()),
        "to": str(frame.index[-1].date()),
        "beta_of_the_core": frame.attrs["beta"],
        "stats": {
            p: {k: stats(f[k], f["cash"]) for k in STREAMS} for p, f in parts.items()
        },
    }


def main() -> None:
    m = load_checks()
    recorded, clean = baselines(m, m.build_context()), baselines(m, context(m))
    out = {"made_on": "2026-12-13", "recorded": summary(recorded), **summary(clean)}
    clean.round(8).to_csv(CLEAN / "baseline.csv", index_label="date")
    (HERE / "data" / "baseline.json").write_text(json.dumps(out, indent=1) + "\n")
    for name, x in (("recorded", out["recorded"]), ("clean", out)):
        for p, part in x["stats"].items():
            print(
                name,
                p,
                {
                    k: (
                        round(v["sharpe"], 2),
                        round(100 * v["over_cash_a_year"], 2),
                        round(100 * v["volatility"], 2),
                        round(100 * v["max_drawdown"], 2),
                        round(v["at_10_drawdown"]["multiple"], 2),
                        round(100 * v["at_10_drawdown"]["over_cash_a_year"], 2),
                        round(100 * v["at_10_vol"]["max_drawdown"], 1),
                    )
                    for k, v in part.items()
                },
            )
        print(name, "beta", round(x["beta_of_the_core"], 3))


if __name__ == "__main__":
    main()
