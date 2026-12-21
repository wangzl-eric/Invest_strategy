"""IDEA-106's three counted P7 looks (eda_plan.md §5), recorded once each through ``run_look`` (G208, 2026-12-21).

Run once, after the owner's go-ahead (2026-12-21 09:27 SGT, relayed by the lead, recorded as the data sign-off of
``fred/macro/alfred_us/native``). Each look reads the training period only (run_look cuts at 2021-12-31, DX52), at the
base cell (12-month momentum, threshold 0, Michigan in the soft set), horizon 21 sessions, time series.

Score: the last trading day of month t carries +1 if the state is off (hold all) and -1 if on (hold half); other days
are blank. Returns: daily total return over the three-month bill (DTB3, ``load_cash``).

- P7-1: SPY, month ends 2001-06 to 2021-11.
- P7-2: LQD HYG EMB equal weight (daily rebalanced, all three present), month ends 2008-01 to 2021-11.
- P7-3: P7-1 kept only where SPY's month-end close is above the average of its last 10 month-end closes (this one
  included); blank otherwise.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_soft-hard-momentum/p7_looks.py --selftest   # made-up data
    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_soft-hard-momentum/p7_looks.py --record     # the one run
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
CARD, FAMILY, TIER, HORIZON = "IDEA-106", "macro_regime", "novel", 21


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def month_end_score(
    state: pd.Series, days: pd.DatetimeIndex, start: str, end: str = "2021-11-30"
) -> pd.Series:
    """+1 state off, -1 state on, on the month-end trading days from ``start`` to ``end``; blank elsewhere."""
    s = state.dropna()
    s = s[(s.index >= pd.Timestamp(start)) & (s.index <= pd.Timestamp(end))]
    out = pd.Series(np.nan, index=days)
    assert s.index.isin(days).all(), "a month end is not a trading day"
    out.loc[s.index] = np.where(s == 1, -1.0, 1.0)
    return out


def trend_on(close: pd.Series, ends: pd.DatetimeIndex) -> pd.Series:
    """SPY's month-end close above the mean of its last 10 month-end closes (this one included)."""
    idx = close.dropna().index
    me_days = pd.DatetimeIndex(
        pd.Series(idx, index=idx).groupby(idx.to_period("M")).max().to_numpy()
    )
    me = close.reindex(me_days)
    avg10 = me.rolling(10, min_periods=10).mean()
    return (me > avg10).where(avg10.notna()).reindex(ends)


def inputs():
    """Score and return frames for the three looks (returns may run past 2021: run_look cuts them)."""
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    st = _load("idea106_state", HERE / "state.py")
    cells = pd.read_csv(st.OUT / "state_monthly.csv.gz", index_col=0, parse_dates=True)
    state = cells[f"state|{st.BASE_CELL}"]
    panel = load_etf_panel(
        ["SPY", "LQD", "HYG", "EMB"], start="2000-08-01", clock=st.TRAIN_END
    )
    days = panel["close"].index
    cash = load_cash(days, clock=st.TRAIN_END)
    ret = panel["ret"]
    spy = (ret["SPY"] - cash).to_frame("SPY")
    sleeve = ret[["LQD", "HYG", "EMB"]]
    sleeve = sleeve.mean(axis=1).where(sleeve.notna().all(axis=1))
    credit = (sleeve - cash).to_frame("credit")
    s1 = month_end_score(state, days, "2001-06-01")
    s2 = month_end_score(state, days, "2008-01-01")
    on = trend_on(panel["close"]["SPY"], state.index)
    s3 = s1.copy()
    keep = on.reindex(s3.index).fillna(False).astype(bool)
    s3[~keep] = np.nan
    return {"P7-1": (s1.to_frame("SPY"), spy), "P7-2": (s2.to_frame("credit"), credit),
            "P7-3": (s3.to_frame("SPY"), spy)}  # fmt: skip


def look(look_id: str):
    from knowledge.shared.eda.predictive import Look, declared_looks

    q = declared_looks(PLAN)[look_id]
    return Look(card=CARD, look_id=look_id, family=FAMILY, evidence_tier=TIER, horizon=HORIZON, question=q,
                scope="time_series")  # fmt: skip


def selftest() -> int:
    """Made-up daily returns with a planted effect (DX156: code check with a known answer); reads no market data."""
    from knowledge.shared.eda.predictive import statistic

    rng = np.random.default_rng(0)
    days = pd.bdate_range("2001-06-01", "2021-12-31")
    ends = pd.DatetimeIndex(
        pd.Series(days, index=days).groupby(days.to_period("M")).max().to_numpy()
    )
    state = pd.Series(rng.integers(0, 2, len(ends)).astype(float), index=ends)
    r = pd.Series(rng.normal(0.0004, 0.01, len(days)), index=days)
    for (
        t,
        s,
    ) in state.items():  # the 21 sessions after a state-on month end lose 0.2% a day
        i = days.get_loc(t)
        if s == 1:
            r.iloc[i + 1 : i + 22] -= 0.002
    score = month_end_score(state, days, "2001-06-01")
    stat = statistic(look("P7-1"), score.to_frame("x"), r.to_frame("x"))
    on, off = [], []
    for t, s in state[state.index <= "2021-11-30"].items():
        i = days.get_loc(t)
        fr = np.expm1(np.log1p(r.iloc[i + 1 : i + 22]).sum())
        (on if s == 1 else off).append(fr)
    half_diff = (np.mean(off) - np.mean(on)) / 2
    print(
        json.dumps(
            {
                "slope": stat["slope"],
                "half_mean_difference": half_diff,
                "t": stat["t"],
                "n": stat["n"],
            }
        )
    )
    assert (
        stat["slope"] > 0 and abs(stat["slope"] - half_diff) < 1e-9
    ), "slope is not half the held-minus-cut gap"
    assert stat["n"] == len(state[state.index <= "2021-11-30"]), "one row per month end"
    tr = trend_on(pd.Series(np.arange(len(days), dtype=float), index=days), ends)
    assert tr.iloc[12:].all(), "a rising price is above its 10-month average"
    print("selftest ok")
    return 0


def record() -> int:
    from knowledge.shared.eda.predictive import run_look

    data = inputs()
    out = []
    for lid in ("P7-1", "P7-2", "P7-3"):
        score, ret = data[lid]
        res = run_look(look(lid), score, ret, plan_path=PLAN, record=True)
        out.append(res)
        print(
            lid,
            json.dumps(
                {
                    k: res[k]
                    for k in (
                        "slope",
                        "t",
                        "p_value",
                        "bh_adjusted_p",
                        "n",
                        "ledger_id",
                    )
                }
            ),
        )
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--selftest", action="store_true")
    g.add_argument("--record", action="store_true")
    a = ap.parse_args()
    sys.exit(selftest() if a.selftest else record())
