"""IDEA-113 EDA: SPY's overnight and day returns and the books (eda_plan.md §1).

2026-12-21: written by researcher session rf-team-g160-bond-state (G231) on the lead's go, by the plan committed in
8135d085 (PR #410).

Readings fixed before any return was read, where the plan's words leave a choice:
- Cash: DTB3 per session (``load_cash``). In excess of cash, the all-day hold earns r^A - c and the overnight book
  w (r^N - c): the session's financing is charged to the position held over the night (the capital sits in cash in
  the day session, so the book's excess return in the day is zero).
- Costs: the overnight book buys w at the close and sells w at the open, so it pays 2 w x (cost a side) a session.
  The equal-beta book pays 2 x (cost a side). The all-day hold pays nothing.
- The edge of session t+1 is the book's excess return minus the all-day hold's; a month's edge is the sum over its
  sessions (plan §5).
- A year is dropped (plan §3 open_print_quality, amended in §3a on 2026-12-22) only when over 1% of its sessions
  have a missing open or an open outside [low, high]; opens equal to the previous close are reported beside the
  share the tick would give.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

START = "1993-02-01"
CUTOFF = pd.Timestamp("2025-09-30")
TRAIN_END = pd.Timestamp("2021-12-31")
SPLIT = pd.Timestamp("2009-12-31")
COST_1X = 0.5e-4
COST_FLOOR = 2.0e-4
CAP = 2.0
VOL_WIN = 63
EPISODES = {
    "G1": ("1997-10-24", "1997-10-31"),
    "G2": ("2001-09-10", "2001-09-21"),
    "G3": ("2008-09-26", "2008-11-21"),
    "G4": ("2011-08-01", "2011-08-12"),
    "G5": ("2015-08-20", "2015-08-26"),
    "G6": ("2018-02-01", "2018-02-09"),
    "G7": ("2020-02-21", "2020-03-23"),
}


def load(clock=CUTOFF) -> SimpleNamespace:
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    p = load_etf_panel(["SPY"], start=START, clock=str(pd.Timestamp(clock).date()))
    d = pd.DataFrame(
        {k: p[k]["SPY"] for k in ("open", "close", "high", "low", "volume", "ret")}
    ).dropna(subset=["close"])
    d = d[d.index >= START]
    prev = d["close"].shift(1)
    d["div"] = ((1 + d["ret"]) * prev - d["close"]).where(lambda x: x > 1e-6, 0.0)
    d["rN"] = (d["open"] + d["div"]) / prev - 1
    d["rD"] = d["close"] / d["open"] - 1
    d["rA"] = d["ret"]
    d["cash"] = load_cash(d.index, clock=str(pd.Timestamp(clock).date()))
    return SimpleNamespace(d=d.iloc[1:])


TICKS = {"1/8": 1 / 8, "1/16": 1 / 16, "1/32": 1 / 32, "1/64": 1 / 64, "1 cent": 0.01}


def year_tick(px: pd.Series) -> tuple:
    """The coarsest grid on which at least 90% of the year's prints sit (plan §3a)."""
    for name, t in TICKS.items():
        on = (np.abs(px / t - np.round(px / t)) < 0.02).mean()
        if on >= 0.9:
            return name, t
    return "1 cent", 0.01


def print_quality(d: pd.DataFrame) -> pd.DataFrame:
    """Per year (plan §3 as amended in §3a): drop only for missing opens or opens outside [low, high]; report the
    share of opens equal to the previous close beside the share the tick and the overnight move would give.
    """
    prev = d["close"].shift(1)
    bad_range = (d["open"] > d["high"] + 1e-9) | (d["open"] < d["low"] - 1e-9)
    stale = (d["open"] - prev).abs() < 1e-6
    missing = d["open"].isna() | (d["open"] <= 0)
    rows = {}
    for y, g in d.groupby(d.index.year):
        name, t = year_tick(pd.concat([g["open"], g["close"]]).dropna())
        sd = (g["open"] - prev.reindex(g.index)).std()
        n = len(g)
        rows[y] = {
            "sessions": n,
            "outside": int(bad_range.reindex(g.index).sum()),
            "missing": int(missing.reindex(g.index).sum()),
            "equal_prev_close": int(stale.reindex(g.index).sum()),
            "tick": name,
            "sd_gap_dollars": float(sd),
            "observed_share": float(stale.reindex(g.index).mean()),
            "expected_share": float(t / (2.5 * sd)) if sd > 0 else float("nan"),
        }
    by = pd.DataFrame(rows).T
    by["dropped"] = (by["outside"] + by["missing"]) / by["sessions"] > 0.01
    by["flagged"] = (by["observed_share"] > 2 * by["expected_share"]) & (
        by["observed_share"] > 0.01
    )
    return by


def books(d: pd.DataFrame, dropped_years=()) -> pd.DataFrame:
    """Daily excess returns of the books and the edges (session t+1 rows)."""
    sA = d["rA"].rolling(VOL_WIN, min_periods=VOL_WIN).std()
    sN = d["rN"].rolling(VOL_WIN, min_periods=VOL_WIN).std()
    # weight set at the close of t from vol through t-1, earned on the night into t+1
    w = np.minimum(CAP, sA.shift(1) / sN.shift(1)).shift(1)
    c = d["cash"]
    out = pd.DataFrame(index=d.index)
    out["w"] = w
    out["hold"] = d["rA"] - c
    out["night_gross"] = w * (d["rN"] - c)
    out["night_1x"] = out["night_gross"] - 2 * w * COST_1X
    out["night_floor"] = out["night_gross"] - 2 * w * COST_FLOOR
    out["beta1_gross"] = d["rN"] - c
    out["beta1_1x"] = out["beta1_gross"] - 2 * COST_1X
    out["day"] = d["rD"]
    for k in ("gross", "1x", "floor"):
        out[f"edge_{k}"] = out[f"night_{k}"] - out["hold"]
    out["edge_beta1_1x"] = out["beta1_1x"] - out["hold"]
    out = out.dropna(subset=["w"])
    if len(dropped_years):
        out = out[~out.index.year.isin(list(dropped_years))]
    return out


def monthly(b: pd.DataFrame, cols) -> pd.DataFrame:
    return (
        b[list(cols)]
        .groupby(b.index.to_period("M"))
        .sum()
        .set_axis(
            b[list(cols)].groupby(b.index.to_period("M")).sum().index.to_timestamp("M"),
            axis=0,
        )
    )
