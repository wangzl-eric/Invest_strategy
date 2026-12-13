# 2026-12-13: written by researcher ml-lit-basis (IDEA-091 EDA, theme base-book).
"""The baselines IDEA-091 would be judged against: the core without the rule, 60/40 and SPY. Not the idea's own curve.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_won_back_falls/baseline.py   # data/baseline.csv, baseline.json

* **core**: the five asset-class sleeves of the draft ``base_book_v1`` at a 2.1% volatility target, usual one-year window
  (``checks.Core``), weights fixed on the month's last close and held from the next session.
* **sixty_forty**: SPY 60 / IEF 40, back to target at each month's last close, drifting in between.
* **spy**: SPY bought once and held.

All three pay 5 bp on what they trade (``base_book_v1``'s slippage); commissions are not counted. Returns are total returns;
idle money of the core sits in the cash ETF. Data to 2025-09-30 (DX42). Two common scales are constant multiples of the
return over cash, after the fact: 10% volatility a year, and a 10% deepest fall.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
COST = 0.0005
TRAIN_END = pd.Timestamp("2021-12-31")


def checks() -> Any:
    spec = importlib.util.spec_from_file_location("won_back_checks", HERE / "checks.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["won_back_checks"] = mod
    spec.loader.exec_module(mod)
    return mod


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


def main() -> None:
    m = checks()
    ctx = m.build_context()
    rebal = ctx.weights.index
    cash = m.cash_return(ctx)
    frame = pd.DataFrame(
        {
            "core": core_net(ctx),
            "sixty_forty": monthly_mix(ctx.ret, rebal, {"SPY": 0.6, "IEF": 0.4}),
            "spy": monthly_mix(ctx.ret, rebal[:1], {"SPY": 1.0}),
        }
    ).dropna()
    frame["cash"] = cash.reindex(frame.index)
    if frame["cash"].isna().any():
        raise ValueError("a day of the baselines has no T-bill rate")
    parts = {
        "all": frame,
        "to_2021": frame.loc[:TRAIN_END],
        "from_2022": frame.loc[frame.index > TRAIN_END],
    }
    out = {
        "made_on": "2026-12-13",
        "from": str(frame.index[0].date()),
        "to": str(frame.index[-1].date()),
        "stats": {
            p: {k: stats(f[k], f["cash"]) for k in ("core", "sixty_forty", "spy")}
            for p, f in parts.items()
        },
    }
    data = HERE / "data"
    data.mkdir(exist_ok=True)
    frame.round(8).to_csv(data / "baseline.csv", index_label="date")
    (data / "baseline.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out["stats"]["all"], indent=1))


if __name__ == "__main__":
    main()
