"""IDEA-082 EDA: one-session ES straddles that expire on scheduled release days and on ordinary expiry days.

2026-12-08: written by Claude (researcher event-flows, plan G80), definitions fixed in eda_plan.md
("Fixed definitions") before any data run. A research P&L series: the native engine has no options
P&L model (the card's `blocked by:`).

For every session t (2010-07 to 2025-09) on which an ES-family weekly or end-of-month option expires:
at the settle of t-1, the call and put of that expiry at the strike nearest the forward (both
settled; ties: lower strike); short both, hedge h = delta_c + delta_p futures; value at expiry
|F_t - K| with F_t the settle on t of the future the option settles into (the PM fixing's window).
P&L in bp of F_{t-1}. Costs: 1 tick per option at entry, half a tick to close the exercised future,
half a tick per future on |h| to open and to close; 2x doubles. t is an event day when a scheduled
NFP, CPI or FOMC release falls on it, an ordinary expiry day otherwise.

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea082_event_straddle/event_straddles.py
writes data/event_straddles.csv (to the exploratory cutoff; the P7 looks cut at the training end).
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from alpha_research.quant_data import lake
from alpha_research.quant_data.lake import scan
from alpha_research.quant_data.options.black76 import black76_delta, implied_vol
from alpha_research.quant_data.options.spec import session_close
from alpha_research.quant_data.options.surface import (
    attach_forwards,
    attach_rates,
    fred_rate,
    primary_rows,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "data" / "event_straddles.csv"
START, END = "2010-07-01", "2025-09-30"
OPT_TICK = 0.25
FUT_HALF_TICK = 0.125
COLS = [
    "asset",
    "underlying_id",
    "option_type",
    "strike",
    "expiration",
    "settle",
    "settle_conflict",
    "cleared_volume",
]
log = logging.getLogger("idea082")


def release_days() -> pd.DataFrame:
    ev = scan(
        kind="events",
        universe="us_macro",
        provider="official",
        start="2010-01-01",
        end=END,
        filters={"event": ["FOMC", "CPI", "NFP"]},
    )
    ev = ev[ev["scheduled"].astype(bool)].copy()
    d = pd.to_datetime(ev["reference_date"])
    if d.dt.tz is not None:
        d = d.dt.tz_localize(None)
    ev["day"] = d.dt.normalize()
    return (
        ev.groupby("day")["event"]
        .apply(lambda x: "+".join(sorted(set(x))))
        .rename("event_type")
    )


def expiry_days() -> dict:
    parents = [
        p
        for p in yaml.safe_load(
            (ROOT / "alpha_research/quant_data/options/parents.yaml").read_text()
        )["parents"]
        if p != "ES"
    ]
    out: dict = {}
    for p in parents:
        c = lake.get_option_chain(p, START, END, columns=["expiration"])
        if c.empty:
            continue
        for x in (
            pd.to_datetime(c["expiration"], utc=True)
            .dt.tz_localize(None)
            .dt.normalize()
            .unique()
        ):
            out.setdefault(pd.Timestamp(x), []).append(p)
    return out


def one_day(t, prev, parents, futures, rates) -> dict:
    row = {"t": t.date(), "t_prev": prev.date(), "parents_expiring": ",".join(parents)}
    best, best_n = None, -1
    for p in parents:
        raw = lake.get_option_chain(p, prev, prev, columns=COLS)
        if raw.empty:
            continue
        exp = (
            pd.to_datetime(raw["expiration"], utc=True)
            .dt.tz_localize(None)
            .dt.normalize()
        )
        raw = raw[exp == t]
        n = int(raw["settle"].notna().sum())
        if n > best_n:
            best, best_n = (p, raw), n
    if best is None or best_n == 0:
        return {**row, "status": "no_chain"}
    parent, raw = best
    row["parent"] = parent
    row["volume_expiry"] = float(
        pd.to_numeric(raw["cleared_volume"], errors="coerce").sum()
    )
    d = raw[raw["settle"].notna()].copy()
    if "settle_conflict" in d:
        d = d[~d["settle_conflict"].fillna(False).astype(bool)]
    d["date"] = pd.to_datetime(d["date"])
    d["reference_date"] = pd.to_datetime(d["reference_date"])
    d = primary_rows(d)
    expiration = pd.to_datetime(d["expiration"], utc=True)
    d["T"] = (
        expiration - session_close(d["reference_date"])
    ).dt.total_seconds().to_numpy() / (365.0 * 86400.0)
    d["exercise"] = "european"
    d = attach_forwards(d, futures)
    if d.empty:
        return {**row, "status": "no_forward"}
    d["asof"] = d[["date", "forward_date"]].max(axis=1)
    d = attach_rates(d, rates)
    pair = d.pivot_table(
        index="strike", columns="option_type", values="settle", aggfunc="last"
    )
    if not {"C", "P"} <= set(pair.columns) or pair[["C", "P"]].dropna().empty:
        return {**row, "status": "no_pair_at_entry"}
    pair = pair[["C", "P"]].dropna()
    F0 = float(d["forward"].median())
    k = pair.index.to_numpy()
    K = float(k[np.lexsort((k, np.abs(k - F0)))[0]])
    leg = d[d["strike"] == K]
    T = float(leg["T"].iloc[0])
    r = (
        float(leg["rate"].iloc[0])
        if "rate" in leg and pd.notna(leg["rate"].iloc[0])
        else 0.0
    )
    uid = leg["underlying_id"].mode().iloc[0]
    C, P = float(pair.loc[K, "C"]), float(pair.loc[K, "P"])
    ivc = float(
        implied_vol(
            np.array([C]), np.array([F0]), K, np.array([T]), np.array([r]), "C"
        )[0]
    )
    ivp = float(
        implied_vol(
            np.array([P]), np.array([F0]), K, np.array([T]), np.array([r]), "P"
        )[0]
    )
    dc = float(np.nan_to_num(black76_delta(F0, K, T, ivc, "C")))
    dp = float(np.nan_to_num(black76_delta(F0, K, T, ivp, "P")))
    h = dc + dp
    fut = futures[(futures["instrument_id"] == uid) & futures["settle"].notna()].copy()
    fut["reference_date"] = pd.to_datetime(fut["reference_date"])
    f1 = fut.loc[fut["reference_date"] == t, "settle"]
    f0 = fut.loc[fut["reference_date"] == prev, "settle"]
    if f1.empty or f0.empty:
        return {**row, "status": "no_future_settle"}
    F1, Fp = float(f1.iloc[-1]), float(f0.iloc[-1])
    V = C + P
    payoff = abs(F1 - K)
    pnl = V - payoff + h * (F1 - Fp)
    cost1 = (
        2 * OPT_TICK + (FUT_HALF_TICK if F1 != K else 0.0) + 2 * FUT_HALF_TICK * abs(h)
    )
    row.update(
        status="ok",
        K=K,
        F_prev=Fp,
        forward_source=str(leg["forward_source"].iloc[0]),
        strike_dist_bp=(K / Fp - 1) * 1e4,
        T_days=T * 365,
        iv_call=ivc,
        iv_put=ivp,
        iv=float(np.nanmean([ivc, ivp])),
        implied_move_bp=V / Fp * 1e4,
        hedge=h,
        cost1_bp=cost1 / Fp * 1e4,
        pi_gross_bp=pnl / Fp * 1e4,
        pi_net1_bp=(pnl - cost1) / Fp * 1e4,
        pi_net2_bp=(pnl - 2 * cost1) / Fp * 1e4,
        es_ret_bp=(F1 / Fp - 1) * 1e4,
    )
    return row


def build() -> pd.DataFrame:
    rel = release_days()
    exp = expiry_days()
    futures = lake.get_futures_chain(
        ["ES"], "2010-06-01", END, columns=["instrument_id", "settle"]
    )
    sess = pd.DatetimeIndex(
        sorted(
            pd.to_datetime(
                futures.loc[futures["settle"].notna(), "reference_date"]
            ).unique()
        )
    )
    rates = fred_rate("DFF", start="2010-05-01")
    days = [
        d
        for d in sorted(exp)
        if pd.Timestamp(START) <= d <= pd.Timestamp(END) and d in sess
    ]
    rows = []
    for t in days:
        prev = sess[sess < t]
        if not len(prev):
            continue
        try:
            row = one_day(t, prev[-1], sorted(exp[t]), futures, rates)
        except Exception as exc:  # noqa: BLE001 — counted in P1, never silently dropped
            row = {"t": t.date(), "status": f"error: {type(exc).__name__}: {exc}"[:200]}
        row["event_type"] = rel.get(t, "")
        row["is_event"] = int(bool(row["event_type"]))
        rows.append(row)
        log.info("%s %s %s", t.date(), row["event_type"] or "-", row.get("status"))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    out = build()
    OUT.parent.mkdir(exist_ok=True)
    out.to_csv(OUT, index=False)
    print(out.groupby(["is_event", "status"]).size().to_string())
