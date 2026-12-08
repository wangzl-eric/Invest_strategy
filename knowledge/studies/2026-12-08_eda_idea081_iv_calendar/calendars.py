"""IDEA-081 EDA: the monthly vega-neutral EW calendar (short front ATM straddle, long next month's).

2026-12-08: written by Claude (researcher event-flows, plan G79), definitions fixed in eda_plan.md
("Fixed definitions") before any data run. A research P&L series: the native engine has no options
P&L model (the card's `blocked by:`). Reuses IDEA-079's chain helpers (same clock, same costs).

Per month m (2010-07 on): E_m = first session of month m, X_m = second-to-last session of month m.
At E_m: strike K nearest the front forward among strikes where the front (month m) and back
(month m+1) EW call and put all settle (ties: lower strike). Short 1 front straddle, long k back
straddles, k = front straddle vega / back straddle vega at E_m (Black-76, each leg's own IV).
Each leg's delta hedged daily at the settle in the future it settles into (netted per future).
P&L per month in index points and in bp of the front's entry forward. Costs: 1 tick (0.25) per
option per trade on 4(1+k) options; 0.125 per future on |change in h| per future, opening and
closing hedge included; 2x doubles both.

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea081_iv_calendar/calendars.py
writes data/calendars.csv (every month to the exploratory cutoff; the P7 look cuts it at the
training end itself).
"""

from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data import lake
from alpha_research.quant_data.options.black76 import (
    black76_delta,
    black76_vega,
    implied_vol,
)
from alpha_research.quant_data.options.surface import fred_rate

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "calendars.csv"
FIRST_MONTH = pd.Period("2010-07", "M")
LAST_MONTH = pd.Period("2025-09", "M")  # exploratory cutoff 2025-09-30
OPT_TICK = 0.25
FUT_HALF_TICK = 0.125
log = logging.getLogger("idea081")

_spec = importlib.util.spec_from_file_location(
    "idea079_straddles",
    HERE.parent / "2026-12-08_eda_idea079_iv_carry" / "straddles.py",
)
straddles = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(straddles)


def _leg_series(
    d: pd.DataFrame, K: float, days: pd.DatetimeIndex, futures: pd.DataFrame
) -> dict:
    """Settles, forward, T, rate, IVs and straddle delta of one expiry at strike K over the hold."""
    legs = d[d["strike"] == K].copy()
    px = legs.pivot_table(
        index="reference_date", columns="option_type", values="settle", aggfunc="last"
    )
    px = px.reindex(days)
    meta = (
        legs.sort_values("reference_date")
        .groupby("reference_date")[
            ["forward", "T", "rate", "forward_source", "underlying_id"]
        ]
        .last()
        .reindex(days)
    )
    uid = legs["underlying_id"].mode().iloc[0]
    fut = futures[futures["settle"].notna()].copy()
    fut["reference_date"] = pd.to_datetime(fut["reference_date"])
    fser = (
        fut[fut["instrument_id"] == uid]
        .groupby("reference_date")["settle"]
        .last()
        .reindex(days)
    )
    F = fser.where(fser.notna(), meta["forward"]).ffill()
    missing = int(px.isna().any(axis=1).sum())
    px = px.ffill()
    T = meta["T"].interpolate().bfill().ffill()
    r = meta["rate"].ffill().bfill()
    ivc_raw = implied_vol(
        px["C"].to_numpy(), F.to_numpy(), K, T.to_numpy(), r.to_numpy(), "C"
    )
    ivp_raw = implied_vol(
        px["P"].to_numpy(), F.to_numpy(), K, T.to_numpy(), r.to_numpy(), "P"
    )
    ivc = pd.Series(ivc_raw, index=days).ffill()
    ivp = pd.Series(ivp_raw, index=days).ffill()
    dc = black76_delta(F.to_numpy(), K, T.to_numpy(), ivc.to_numpy(), "C")
    dp = black76_delta(F.to_numpy(), K, T.to_numpy(), ivp.to_numpy(), "P")
    return {
        "V": px["C"] + px["P"],
        "F": F,
        "T": T,
        "r": r,
        "ivc": ivc,
        "ivp": ivp,
        "delta": pd.Series(np.nan_to_num(dc + dp), index=days),
        "uid": uid,
        "fwd_source": str(meta["forward_source"].iloc[0]),
        "missing": missing,
        "iv_fail": int(np.isnan(ivc_raw).sum() + np.isnan(ivp_raw).sum()),
    }


def one_month(month: pd.Period, sess_all: pd.DatetimeIndex, futures, rates) -> dict:
    in_m = sess_all[(sess_all.year == month.year) & (sess_all.month == month.month)]
    prev = sess_all[sess_all < in_m[0]] if len(in_m) else sess_all[:0]
    row = {"month": str(month)}
    if len(in_m) < 4 or not len(prev):
        return {**row, "status": "no_sessions"}
    S, E, X = prev[-1], in_m[0], in_m[-2]
    days = in_m[(in_m >= E) & (in_m <= X)]
    row.update(S=S.date(), E=E.date(), X=X.date(), n_sessions=int(len(days)))
    d1 = straddles._month_chain(month, days, futures, rates)
    d2 = straddles._month_chain(month + 1, days, futures, rates)
    if d1.empty or d2.empty:
        return {**row, "status": "no_chain_front" if d1.empty else "no_chain_back"}
    for d in (d1, d2):
        d["reference_date"] = pd.to_datetime(d["reference_date"])
    e1 = d1[d1["reference_date"] == E]
    e2 = d2[d2["reference_date"] == E]
    p1 = e1.pivot_table(
        index="strike", columns="option_type", values="settle", aggfunc="last"
    )
    p2 = e2.pivot_table(
        index="strike", columns="option_type", values="settle", aggfunc="last"
    )
    if not ({"C", "P"} <= set(p1.columns) and {"C", "P"} <= set(p2.columns)):
        return {**row, "status": "no_pair_at_entry"}
    common = p1[["C", "P"]].dropna().index.intersection(p2[["C", "P"]].dropna().index)
    if not len(common):
        return {**row, "status": "no_pair_at_entry"}
    F1_E = float(e1["forward"].median())
    k_ = common.to_numpy()
    K = float(k_[np.lexsort((k_, np.abs(k_ - F1_E)))[0]])
    a = _leg_series(d1, K, days, futures)
    b = _leg_series(d2, K, days, futures)
    if any(
        np.isnan(x)
        for x in (a["V"].iloc[0], b["V"].iloc[0], a["F"].iloc[0], b["F"].iloc[0])
    ):
        return {**row, "status": "no_pair_at_entry"}
    s1 = float(np.nanmean([a["ivc"].iloc[0], a["ivp"].iloc[0]]))
    s2 = float(np.nanmean([b["ivc"].iloc[0], b["ivp"].iloc[0]]))
    T1, T2 = float(a["T"].iloc[0]), float(b["T"].iloc[0])
    v1 = 2 * float(black76_vega(a["F"].iloc[0], K, T1, a["r"].iloc[0], s1))
    v2 = 2 * float(black76_vega(b["F"].iloc[0], K, T2, b["r"].iloc[0], s2))
    k = v1 / v2
    # hedge per future: short front straddle -> hold +delta1; long k back -> hold -k*delta2
    hold = {}
    hold[a["uid"]] = a["delta"].copy()
    hold[b["uid"]] = hold.get(b["uid"], 0.0) + (-k * b["delta"])
    fpath = {a["uid"]: a["F"], b["uid"]: b["F"]}
    pnl_days = (
        -a["V"].diff().shift(-1).iloc[:-1] + k * b["V"].diff().shift(-1).iloc[:-1]
    )
    turnover = 0.0
    for u, h in hold.items():
        hp = h.iloc[:-1]
        pnl_days = pnl_days + hp * fpath[u].diff().shift(-1).iloc[:-1]
        turnover += float(abs(hp.iloc[0]) + hp.diff().abs().sum() + abs(hp.iloc[-1]))
    pnl = float(pnl_days.sum())
    cost1 = 4 * (1 + k) * OPT_TICK + FUT_HALF_TICK * turnover
    var_f = (s2**2 * T2 - s1**2 * T1) / (T2 - T1)
    row.update(
        status="ok",
        K=K,
        F1_E=F1_E,
        F1_X=float(a["F"].iloc[-1]),
        two_futures=bool(a["uid"] != b["uid"]),
        fwd_source_front=a["fwd_source"],
        fwd_source_back=b["fwd_source"],
        strike_dist_bp=(K / F1_E - 1) * 1e4,
        k=k,
        iv_front=s1,
        iv_back=s2,
        iv_fwd=float(np.sqrt(var_f)) if var_f > 0 else np.nan,
        T1_days=T1 * 365,
        T2_days=T2 * 365,
        prem_front_bp=float(a["V"].iloc[0]) / F1_E * 1e4,
        prem_back_bp=float(b["V"].iloc[0]) / F1_E * 1e4,
        entry_cost_bp=(k * float(b["V"].iloc[0]) - float(a["V"].iloc[0])) / F1_E * 1e4,
        missing_leg_days=a["missing"] + b["missing"],
        iv_fail_days=a["iv_fail"] + b["iv_fail"],
        hedge_turnover=turnover,
        cost1_bp=cost1 / F1_E * 1e4,
        pnl_pts=pnl,
        pi_gross_bp=pnl / F1_E * 1e4,
        pi_net1_bp=(pnl - cost1) / F1_E * 1e4,
        pi_net2_bp=(pnl - 2 * cost1) / F1_E * 1e4,
        es_ret_bp=(float(a["F"].iloc[-1]) / float(a["F"].iloc[0]) - 1) * 1e4,
        worst_day_bp=float(pnl_days.min()) / F1_E * 1e4,
    )
    return row


def build(first=FIRST_MONTH, last=LAST_MONTH) -> pd.DataFrame:
    start = (first - 1).start_time.strftime("%Y-%m-%d")
    end = (last + 1).end_time.strftime("%Y-%m-%d")
    futures = lake.get_futures_chain(
        ["ES"],
        pd.Timestamp(start) - pd.Timedelta(days=7),
        end,
        columns=["instrument_id", "settle"],
    )
    sess = pd.DatetimeIndex(
        sorted(
            pd.to_datetime(
                futures.loc[futures["settle"].notna(), "reference_date"]
            ).unique()
        )
    )
    rates = fred_rate(
        "DFF", start=str((pd.Timestamp(start) - pd.Timedelta(days=30)).date())
    )
    rows = []
    for m in pd.period_range(first, last, freq="M"):
        try:
            rows.append(one_month(m, sess, futures, rates))
        except Exception as exc:  # noqa: BLE001 — counted in P1, never silently dropped
            rows.append(
                {"month": str(m), "status": f"error: {type(exc).__name__}: {exc}"[:200]}
            )
        log.info("%s %s", m, rows[-1].get("status"))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if len(sys.argv) > 1 and sys.argv[1] == "one":
        m = pd.Period(sys.argv[2], "M")
        out = pd.Series(build(m, m).iloc[0])
        print(
            out.drop(
                [c for c in out.index if c.startswith("pi_") or c == "pnl_pts"],
                errors="ignore",
            ).to_string()
        )
    else:
        out = build()
        OUT.parent.mkdir(exist_ok=True)
        out.to_csv(OUT, index=False)
        print(out["status"].value_counts().to_string())
