"""IDEA-109 EDA: the level- and slope-neutral ZT/ZF/ZN butterfly (eda_plan.md §1), daily CME and weekly pysystemtrade.

2026-12-21: written by researcher session rf-team-g160-bond-state (G228), after the plan was committed (a4afd2ae,
§9 in 144b568f) and before any data run.

Daily (CME, 2010-06 on):
- r^X_t: continuous front-contract excess return of X in {ZT, ZF, ZN} (the continuous module's roll rule), settle to
  settle, dated on the session it was earned in.
- a_t, b_t: over the 252 sessions through t, the first two principal components of the covariance of the three
  return series; (a, 1, b) on (ZT, ZF, ZN) has zero loading on both.
- r^fly_t = r^ZF_t + a_{t-1} r^ZT_t + b_{t-1} r^ZN_t; k_t = 5% / (63-session vol of r^fly through t, annualised);
  r~_t = k_{t-1} r^fly_t.
- P_t = cumulative sum of r~; z_t = (P_t - mean) / sd over the 252 sessions through t.
- q_t = -clip(z_{t-1}, -2, 2) / 2, held from settle t to t+1: book_{t+1} = q_t r~_{t+1}.
- Costs (1x): meant as half a tick, charged as a full one (ZT 1/256, ZF 1/128, ZN 1/64 of a point; see HALF_TICK) plus USD 1.50 per contract traded, on the
  daily change of each leg's exposure and on both sides of each leg's roll.

Weekly (pysystemtrade US2/US5/US10, to 2010-05-31, SL-001): the same with 156-week factor windows, a 104-week z and
5% volatility on 26 weeks; weekly return = change of the back-adjusted price / the held contract's price a week before.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "data" / "signal_runs" / "_eda" / "IDEA-109"  # git-ignored
LEGS = ("ZT", "ZF", "ZN")
PST = {"ZT": "US2", "ZF": "US5", "ZN": "US10"}
START = "2010-06-01"
PST_START, PST_END = "1993-01-01", "2010-05-31"
# Correction, 2026-12-23: these are FULL ticks for ZF and ZN (and for ZT since 2019), so the saved run charged about
# twice the bid-ask cost. The values stay: they are what the recorded numbers were made with.
HALF_TICK = {"ZT": 1 / 256, "ZF": 1 / 128, "ZN": 1 / 64}  # points of 100
FACE = {"ZT": 200_000, "ZF": 100_000, "ZN": 100_000}
FEE = 1.50  # USD per contract
TARGET_VOL = 0.05
DAILY = dict(factor=252, vol=63, z=252, ann=252)
WEEKLY = dict(factor=156, vol=26, z=104, ann=52)


def _settings():
    from alpha_research.quant_data.qconfig import QuantDataSettings

    return QuantDataSettings.from_env()


# --------------------------------------------------------------------------- construction (shared)


def fly_weights(R: pd.DataFrame, window: int) -> pd.DataFrame:
    """a_t, b_t from the covariance of the ``window`` rows of R through t (rows with a missing leg skipped)."""
    X = R[list(LEGS)].dropna()
    vals = X.to_numpy()
    out = np.full((len(X), 4), np.nan)
    for i in range(window - 1, len(X)):
        C = np.cov(vals[i - window + 1 : i + 1].T)
        w, V = np.linalg.eigh(C)
        V = V[:, np.argsort(w)[::-1]]
        v1, v2 = V[:, 0], V[:, 1]
        M = np.array([[v1[0], v1[2]], [v2[0], v2[2]]])
        a, b = np.linalg.solve(M, -np.array([v1[1], v2[1]]))
        share = np.sort(w)[::-1] / w.sum()
        out[i] = (a, b, share[0], share[1])
    W = pd.DataFrame(out, index=X.index, columns=["a", "b", "pc1_share", "pc2_share"])
    return W.reindex(R.index)


def fly_series(R: pd.DataFrame, p: dict) -> pd.DataFrame:
    """r_fly, k, r~, P, z, q and the book (gross) on the rows of R."""
    W = fly_weights(R, p["factor"])
    d = pd.concat([R, W], axis=1)
    a1, b1 = d["a"].shift(1), d["b"].shift(1)
    d["r_fly"] = d["ZF"] + a1 * d["ZT"] + b1 * d["ZN"]
    vol = d["r_fly"].rolling(p["vol"], min_periods=p["vol"]).std() * np.sqrt(p["ann"])
    d["k"] = TARGET_VOL / vol
    d["r_tilde"] = d["k"].shift(1) * d["r_fly"]
    d["P"] = d["r_tilde"].cumsum()
    roll = d["P"].rolling(p["z"], min_periods=p["z"])
    d["z"] = (d["P"] - roll.mean()) / roll.std()
    d["q"] = -d["z"].clip(-2, 2).shift(1) / 2  # q_t uses z_{t-1}
    d["book_gross"] = d["q"].shift(1) * d["r_tilde"]  # q_{t-1} held over (t-1, t]
    return d


# --------------------------------------------------------------------------- daily CME


def cme_legs(clock: pd.Timestamp) -> tuple[pd.DataFrame, dict]:
    """Daily returns, unadjusted settles and roll sessions of the three legs, on their common sessions."""
    from alpha_research.quant_data.futures.continuous import by_session, continuous
    from alpha_research.quant_data.futures.returns import continuous_returns

    rets, px, rolls, info = {}, {}, {}, {}
    for leg in LEGS:
        cs = by_session(continuous(leg, START, clock, settings=_settings()))
        rets[leg] = continuous_returns(cs)
        px[leg] = cs.series["unadjusted"]
        rl = cs.rolls[cs.rolls["reason"] != "start"]
        rolls[leg] = pd.DatetimeIndex(pd.to_datetime(rl["date"]))
        info[leg] = {
            "first": str(rets[leg].index.min().date()),
            "last": str(rets[leg].index.max().date()),
            "sessions": int(len(rets[leg])),
            "missing_returns": int(rets[leg].isna().sum()),
            "rolls": int(len(rl)),
            "roll_reasons": rl["reason"].value_counts().to_dict(),
            "roll_spread_mean_pts": float((rl["to_settle"] - rl["from_settle"]).mean()),
            "roll_spread_abs_mean_pts": float(
                (rl["to_settle"] - rl["from_settle"]).abs().mean()
            ),
        }
    R = pd.DataFrame(rets)
    common = R.dropna().index
    info["sessions_all_three"] = int(len(common))
    info["sessions_dropped_a_leg_missing"] = int(len(R) - len(common))
    R = R.loc[common]
    PX = pd.DataFrame(px).reindex(common)
    PX.columns = [f"px_{c}" for c in PX.columns]
    for leg in LEGS:
        R[f"roll_{leg}"] = R.index.isin(rolls[leg])
    return pd.concat([R, PX], axis=1), info


def costs(d: pd.DataFrame, mult: float = 1.0) -> pd.Series:
    """Cost per session as a fraction of the book, charged on the return the new exposure earns (t+1)."""
    tot = pd.Series(0.0, index=d.index)
    for leg, w in (("ZF", 1.0), ("ZT", d["a"]), ("ZN", d["b"])):
        e = d["q"] * d["k"] * w  # exposure held from settle t to t+1, per unit of book
        px = d[f"px_{leg}"]
        c = HALF_TICK[leg] / px + FEE / (
            px / 100 * FACE[leg]
        )  # per unit notional traded
        trade = e.diff().abs() + 2 * e.abs() * d[f"roll_{leg}"].astype(float)
        tot = tot.add((c * trade).shift(1), fill_value=0.0)
    return mult * tot


def build(clock=None, use_cache: bool = True) -> pd.DataFrame:
    from knowledge.shared.eda.data import check_clock, cut

    when = check_clock(clock)
    path = CACHE / f"daily_{when.date()}.parquet"
    if use_cache and path.exists():
        return pd.read_parquet(path)
    R, info = cme_legs(when)
    d = fly_series(R, DAILY)
    d["cost1"] = costs(d, 1.0).where(d["book_gross"].notna())
    d["book_net1"] = d["book_gross"] - d["cost1"]
    d["book_net2"] = d["book_gross"] - 2 * d["cost1"]
    d = cut(d, when)
    CACHE.mkdir(parents=True, exist_ok=True)
    d.to_parquet(path)
    (CACHE / f"daily_{when.date()}_info.json").write_text(pd.Series(info).to_json())
    return d


def build_info(clock=None) -> dict:
    import json

    from knowledge.shared.eda.data import check_clock

    when = check_clock(clock)
    path = CACHE / f"daily_{when.date()}_info.json"
    if not path.exists():
        build(when, use_cache=False)
    return json.loads(path.read_text())


# --------------------------------------------------------------------------- weekly pysystemtrade


def pst_weekly() -> tuple[pd.DataFrame, dict]:
    """Weekly returns of US2/US5/US10 (Friday-ending weeks, last session of each), 1993-01 to 2010-05-31."""
    from alpha_research.quant_data.pipelines.ingest_pysystemtrade import (
        load_pysystemtrade,
    )

    adj = load_pysystemtrade("adjusted", list(PST.values()), daily=True)
    mult = load_pysystemtrade("multiple", list(PST.values()), daily=True)
    out, info = {}, {}
    for leg, inst in PST.items():
        a = adj[adj["instrument"] == inst].set_index("session_date")["price"]
        m = mult[mult["instrument"] == inst].set_index("session_date")["price"]
        a.index, m.index = pd.to_datetime(a.index), pd.to_datetime(m.index)
        a, m = (
            a[(a.index >= PST_START) & (a.index <= PST_END)],
            m[(m.index >= PST_START) & (m.index <= PST_END)],
        )
        info[leg] = {
            "instrument": inst,
            "first": str(a.index.min().date()),
            "last": str(a.index.max().date()),
        }
        wa = a.resample("W-FRI").last()
        wm = m.reindex(a.index).ffill().resample("W-FRI").last()
        out[leg] = wa.diff() / wm.shift(1)
    R = pd.DataFrame(out).dropna()
    info["weeks_all_three"] = int(len(R))
    info["first_week_all_three"] = str(R.index.min().date())
    return R, info


def build_weekly() -> tuple[pd.DataFrame, dict]:
    R, info = pst_weekly()
    return fly_series(R, WEEKLY), info


__all__ = [
    "build",
    "build_info",
    "build_weekly",
    "costs",
    "fly_series",
    "fly_weights",
    "LEGS",
]
