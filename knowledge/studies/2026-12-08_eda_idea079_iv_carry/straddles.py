"""IDEA-079 EDA: the monthly delta-hedged short at-the-money EW straddle, from the settles.

2026-12-08: written by Claude (researcher event-flows, plan G76), definitions fixed in eda_plan.md
("Fixed definitions") before any data run. A research P&L series: the native engine has no options
P&L model (the card's `blocked by:`).

Per month m (2010-07 on): S_m = last session of month m-1, E_m = first session of month m,
X_m = second-to-last session of month m. At E_m: the EW call and put expiring in month m at the
listed strike nearest the forward (ties: lower strike). Short both; hedge daily at the settle with
h_t = delta_call + delta_put futures (Black-76 forward deltas from each leg's own implied vol). A leg
with no settle on a session keeps its last settle and delta. P&L per month in index points and in
bp of the entry forward. Costs: 1 tick (0.25) per option per trade, 0.5 tick (0.125) per future on
|change in h| (opening and closing hedge included); 2x doubles both.

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea079_iv_carry/straddles.py
writes data/straddles.csv (every month to the exploratory cutoff; the P7 looks cut it at the
training end themselves).
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data import lake
from alpha_research.quant_data.options.black76 import black76_delta, implied_vol
from alpha_research.quant_data.options.surface import (
    OPTION_COLUMNS,
    attach_forwards,
    attach_rates,
    fred_rate,
    prepare_options,
)

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "straddles.csv"
FIRST_MONTH = pd.Period("2010-07", "M")
LAST_MONTH = pd.Period("2025-09", "M")  # exploratory cutoff 2025-09-30
OPT_TICK = 0.25
FUT_HALF_TICK = 0.125
log = logging.getLogger("idea079")


def _sessions(start: str, end: str) -> pd.DatetimeIndex:
    fut = lake.get_futures_chain(
        ["ES"], start, end, columns=["instrument_id", "settle"]
    )
    d = pd.to_datetime(fut.loc[fut["settle"].notna(), "reference_date"])
    return pd.DatetimeIndex(sorted(d.unique()))


def _month_chain(month: pd.Period, sessions: pd.DatetimeIndex, futures, rates):
    lo, hi = sessions[0], sessions[-1]
    raw = lake.get_option_chain("EW", lo, hi, columns=OPTION_COLUMNS)
    if raw.empty:
        return pd.DataFrame()
    exp = pd.to_datetime(raw["expiration"], utc=True)
    raw = raw[(exp.dt.year == month.year) & (exp.dt.month == month.month)]
    if raw.empty:
        return pd.DataFrame()
    d = prepare_options(raw)
    if d.empty:
        return d
    d = attach_forwards(d, futures)
    d["asof"] = d[["date", "forward_date"]].max(axis=1)
    d["asof"] = d.groupby("reference_date")["asof"].transform("max")
    d = attach_rates(d, rates)
    return d


def one_month(month: pd.Period, sess_all: pd.DatetimeIndex, futures, rates) -> dict:
    in_m = sess_all[(sess_all.year == month.year) & (sess_all.month == month.month)]
    prev = sess_all[sess_all < in_m[0]] if len(in_m) else sess_all[:0]
    row = {"month": str(month)}
    if len(in_m) < 4 or not len(prev):
        return {**row, "status": "no_sessions"}
    S, E, X = prev[-1], in_m[0], in_m[-2]
    row.update(
        S=S.date(),
        E=E.date(),
        X=X.date(),
        n_sessions=int(((in_m >= E) & (in_m <= X)).sum()),
    )
    d = _month_chain(month, in_m[in_m <= X], futures, rates)
    if d.empty:
        return {**row, "status": "no_chain"}
    d["reference_date"] = pd.to_datetime(d["reference_date"])
    e = d[d["reference_date"] == E]
    pair = e.pivot_table(
        index="strike", columns="option_type", values="settle", aggfunc="last"
    )
    if not {"C", "P"} <= set(pair.columns):
        return {**row, "status": "no_pair_at_entry"}
    pair = pair.dropna()
    if pair.empty:
        return {**row, "status": "no_pair_at_entry"}
    F_E = float(e["forward"].median())
    k = pair.index.to_numpy()
    K = float(k[np.lexsort((k, np.abs(k - F_E)))[0]])
    legs = d[d["strike"] == K].copy()
    days = in_m[(in_m >= E) & (in_m <= X)]
    piv = {}
    for col in ("settle",):
        piv[col] = legs.pivot_table(
            index="reference_date", columns="option_type", values=col, aggfunc="last"
        )
    px = piv["settle"].reindex(days)
    meta = (
        legs.sort_values("reference_date")
        .groupby("reference_date")[
            ["forward", "T", "rate", "forward_source", "underlying_id"]
        ]
        .last()
        .reindex(days)
    )
    # the forward on a day with no leg settle: the same future's settle that day
    fut = futures[futures["settle"].notna()].copy()
    fut["reference_date"] = pd.to_datetime(fut["reference_date"])
    uid = legs["underlying_id"].mode().iloc[0]
    fser = (
        fut[fut["instrument_id"] == uid]
        .groupby("reference_date")["settle"]
        .last()
        .reindex(days)
    )
    F = fser.where(fser.notna(), meta["forward"]).ffill()
    missing_leg_days = int(px.isna().any(axis=1).sum())
    px = px.ffill()
    T = meta["T"].interpolate().bfill().ffill()
    r = meta["rate"].ffill().bfill()
    if px.iloc[0].isna().any() or F.isna().iloc[0]:
        return {**row, "status": "no_pair_at_entry"}
    ivc = implied_vol(
        px["C"].to_numpy(), F.to_numpy(), K, T.to_numpy(), r.to_numpy(), "C"
    )
    ivp = implied_vol(
        px["P"].to_numpy(), F.to_numpy(), K, T.to_numpy(), r.to_numpy(), "P"
    )
    ivc = pd.Series(ivc, index=days).ffill()
    ivp = pd.Series(ivp, index=days).ffill()
    iv_fail = int(
        np.isnan(
            implied_vol(
                px["C"].to_numpy(), F.to_numpy(), K, T.to_numpy(), r.to_numpy(), "C"
            )
        ).sum()
    )
    dc = black76_delta(F.to_numpy(), K, T.to_numpy(), ivc.to_numpy(), "C")
    dp = black76_delta(F.to_numpy(), K, T.to_numpy(), ivp.to_numpy(), "P")
    h = pd.Series(np.nan_to_num(dc + dp), index=days)
    V = px["C"] + px["P"]
    dV = V.diff().shift(-1).iloc[:-1]
    dF = F.diff().shift(-1).iloc[:-1]
    pnl_days = -dV + h.iloc[:-1] * dF
    pnl = float(pnl_days.sum())
    h_path = h.iloc[:-1]
    turnover = float(
        abs(h_path.iloc[0]) + h_path.diff().abs().sum() + abs(h_path.iloc[-1])
    )
    cost1 = 4 * OPT_TICK + FUT_HALF_TICK * turnover
    prem = float(V.iloc[0])
    row.update(
        status="ok",
        K=K,
        F_E=F_E,
        F_X=float(F.iloc[-1]),
        fwd_source_E=str(meta["forward_source"].iloc[0]),
        premium_pts=prem,
        premium_bp=prem / F_E * 1e4,
        iv_entry=float(np.nanmean([ivc.iloc[0], ivp.iloc[0]])),
        T_entry_days=float(T.iloc[0] * 365),
        missing_leg_days=missing_leg_days,
        iv_fail_days=iv_fail,
        hedge_turnover=turnover,
        pnl_pts=pnl,
        cost1_pts=cost1,
        pi_gross_bp=pnl / F_E * 1e4,
        pi_net1_bp=(pnl - cost1) / F_E * 1e4,
        pi_net2_bp=(pnl - 2 * cost1) / F_E * 1e4,
        es_ret_bp=(float(F.iloc[-1]) / float(F.iloc[0]) - 1) * 1e4,
        worst_day_bp=float(pnl_days.min()) / F_E * 1e4,
    )
    return row


def build(first=FIRST_MONTH, last=LAST_MONTH) -> pd.DataFrame:
    start = (first - 1).start_time.strftime("%Y-%m-%d")
    end = last.end_time.strftime("%Y-%m-%d")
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
        print(pd.Series(build(m, m).iloc[0]).to_string())
    else:
        out = build()
        OUT.parent.mkdir(exist_ok=True)
        out.to_csv(OUT, index=False)
        print(out["status"].value_counts().to_string())
