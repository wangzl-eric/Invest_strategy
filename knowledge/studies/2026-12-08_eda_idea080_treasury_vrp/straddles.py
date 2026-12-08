"""IDEA-080 EDA: the delta-hedged short at-the-money OZB straddle per expiry cycle, from the settles.

2026-12-08: written by Claude (researcher afml-etf-meta for the event-flows theme, plan G78), with the
definitions fixed in eda_plan.md ("Fixed definitions") before any data run, and the DATA-4 sign-off's
exceptions (docs/data/history/2026-12-08_cme_ozb_options_verification.md). A research P&L series:
the native engine has no options P&L model (the card's `blocked by:`).

Cycle m runs between two standard OZB expiries e_{m-1} < e_m:
- S_m is the session of e_{m-1} (the score), E_m the next session (entry), X_m the session before e_m (exit).
- At E_m: short the call and the put of expiry e_m at the listed strike nearest F_{E_m}, the settle of
  the ZB contract the options settle into (ties: lower strike).
- Hedge daily with h_t = delta_c + delta_p ZB futures. Deltas are Black-76 forward deltas at each
  leg's own BAW American implied vol.
- The rate is the discount factor of that session's put-call parity regression on the expiry
  (DTB3 when fewer than 5 pairs).

P&L, in bp of F_{E_m}, is computed only for cycles with X_m <= 2021-12-31 (the training period).
Later cycles carry entry, score and hedge-turnover fields only: their P&L is not read (plan header).
Costs:
- 1/64 per option per trade (4 a cycle);
- 1/64 per future on the hedge turnover;
- 2x doubles both.

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea080_treasury_vrp/straddles.py
writes data/cycles.csv (every cycle to the exploratory cutoff).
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
    fred_rate,
    prepare_options,
)

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "cycles.csv"
FIRST_EXPIRY_AFTER = pd.Timestamp("2010-07-01")
CUTOFF = pd.Timestamp("2025-09-30")  # exploratory cutoff (DX42)
TRAIN_END = pd.Timestamp("2021-12-31")  # P&L read only for cycles ending by here (DX52)
TICK = 1 / 64  # OZB premium tick; also half a ZB tick (1/32)
INTRINSIC_TOL = (
    2 * TICK
)  # verification P3c: an American settle below intrinsic - 2 ticks is missing
# DATA-4 sign-off exceptions
MISSING_SESSIONS = pd.DatetimeIndex(
    ["2014-03-11", "2014-03-12", "2014-06-12", "2014-09-23", "2014-09-24", "2014-09-25"]
)
NON_SESSIONS = pd.DatetimeIndex(["2015-07-03"])
ZERO_SETTLE = (
    "ZBU5",
    "2015-06-29",
    110.0,
    "C",
)  # OZBU5 C0110: treated as missing (VA-010)
PARITY_MIN_PAIRS = 5
PARITY_BAND = 0.05  # strikes within 5% of F enter the parity regression
RATE_BOUNDS = (-0.01, 0.10)  # a parity rate outside this is noise: fall back to DTB3
RV_WINDOW, RV_MIN = 21, 15
log = logging.getLogger("idea080")


# ---------------------------------------------------------------- inputs


def zb_futures(start, end) -> pd.DataFrame:
    f = lake.get_futures_chain(
        ["ZB"],
        start,
        end,
        universe="cme_ext",
        columns=["raw_symbol", "rank", "settle", "open_interest"],
    )
    f["session_date"] = pd.to_datetime(f["reference_date"])
    f = f[f["settle"].notna() & ~f["session_date"].isin(NON_SESSIONS)].copy()
    f["settle"] = f["settle"].astype(float)
    f["open_interest"] = pd.to_numeric(f["open_interest"], errors="coerce").astype(
        float
    )
    return f


def expiries(start, end) -> pd.Series:
    """Distinct OZB expiries (from the definitions' `expiration`), as session dates."""
    out = []
    for y in range(pd.Timestamp(start).year, pd.Timestamp(end).year + 1):
        c = lake.get_option_chain(
            "OZB", f"{y}-01-01", f"{y}-12-31", columns=["expiration"]
        )
        if not c.empty:
            out.append(pd.to_datetime(c["expiration"], utc=True).unique())
    e = pd.DatetimeIndex(np.unique(np.concatenate(out))).tz_convert("America/Chicago")
    return pd.Series(e.tz_localize(None).normalize().unique()).sort_values()


def cme_rule_expiry(contract_month: pd.Period, bdays: pd.DatetimeIndex) -> pd.Timestamp:
    """Last Friday preceding, by at least two business days, the last business day of the month before."""
    prev = contract_month - 1
    in_prev = bdays[(bdays.year == prev.year) & (bdays.month == prev.month)]
    last_bd = in_prev[-1]
    cut = in_prev[in_prev < last_bd]
    cut = cut[:-1] if len(cut) else cut  # two business days before the last one
    fridays = cut[cut.day_of_week == 4]
    return fridays[-1] if len(fridays) else pd.NaT


def option_rows(expiry_day: pd.Timestamp, lo, hi) -> pd.DataFrame:
    raw = lake.get_option_chain(
        "OZB", lo, hi, columns=OPTION_COLUMNS + ["settle_theoretical", "open_interest"]
    )
    if raw.empty:
        return raw
    ex = (
        pd.to_datetime(raw["expiration"], utc=True)
        .dt.tz_convert("America/Chicago")
        .dt.tz_localize(None)
        .dt.normalize()
    )
    raw = raw[ex == expiry_day].copy()
    raw["open_interest"] = pd.to_numeric(raw["open_interest"], errors="coerce").astype(
        float
    )
    raw["reference_date"] = pd.to_datetime(raw["reference_date"])
    raw = raw[~raw["reference_date"].isin(MISSING_SESSIONS.union(NON_SESSIONS))]
    return raw


def prep(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Settled, non-theoretical rows; the sign-off's conflicts kept as resolved; zero ITM settle missing."""
    audit = {}
    r = raw.copy()
    if "settle_theoretical" in r:
        audit["theoretical_rows"] = int(r["settle_theoretical"].fillna(False).sum())
        r = r[~r["settle_theoretical"].fillna(False).astype(bool)]
    # the 9 settle conflicts are resolved in the lake (later value kept): keep them
    r["settle_conflict"] = False
    z = (
        (r["underlying"] == ZERO_SETTLE[0])
        & (r["reference_date"] == pd.Timestamp(ZERO_SETTLE[1]))
        & (r["strike"] == ZERO_SETTLE[2])
        & (r["option_type"] == ZERO_SETTLE[3])
    )
    r.loc[z, "settle"] = np.nan
    d = prepare_options(r)
    return d, audit


def parity_discount(day: pd.DataFrame, F: float) -> tuple[float, int]:
    """Discount factor D from C - P = D (F - K) across strikes near F: slope of C - P on K is -D."""
    piv = day.pivot_table(
        index="strike", columns="option_type", values="settle", aggfunc="last"
    )
    if not {"C", "P"} <= set(piv.columns):
        return np.nan, 0
    piv = piv.dropna()
    piv = piv[(piv["C"] > 0) & (piv["P"] > 0)]
    piv = piv[(piv.index / F - 1).__abs__() <= PARITY_BAND]
    n = len(piv)
    if n < PARITY_MIN_PAIRS:
        return np.nan, n
    k = piv.index.to_numpy(dtype=float)
    y = (piv["C"] - piv["P"]).to_numpy()
    slope = np.polyfit(k, y, 1)[0]
    return float(-slope), n


# ---------------------------------------------------------------- one cycle


def _iv(price, F, K, T, r, cp):
    return implied_vol(
        np.asarray(price, float),
        np.asarray(F, float),
        K,
        np.asarray(T, float),
        np.asarray(r, float),
        cp,
        american=True,
    )


def session_state(day: pd.DataFrame, F: float, T: float, r_fallback: float):
    """Rate, ATM IV (mean of call and put at the strike nearest F) and the 25-delta risk reversal."""
    D, n_pairs = parity_discount(day, F)
    r = -np.log(D) / T if (D == D and D > 0 and T > 0) else np.nan
    src = "parity"
    if not (r == r and RATE_BOUNDS[0] <= r <= RATE_BOUNDS[1]):
        r, src = r_fallback, "dtb3"
    piv = day.pivot_table(
        index="strike", columns="option_type", values="settle", aggfunc="last"
    )
    out = {"rate": r, "rate_source": src, "parity_pairs": n_pairs}
    if not {"C", "P"} <= set(piv.columns):
        return out
    both = piv.dropna()
    if both.empty:
        return out
    k = both.index.to_numpy(dtype=float)
    K = float(k[np.lexsort((k, np.abs(k - F)))[0]])
    ivc = _iv([both.loc[K, "C"]], [F], K, [T], [r], "C")[0]
    ivp = _iv([both.loc[K, "P"]], [F], K, [T], [r], "P")[0]
    out.update(K_atm=K, iv_atm=float(np.nanmean([ivc, ivp])))
    # 25-delta risk reversal from out-of-the-money legs
    rr = {}
    for cp, side in (("C", piv["C"].dropna()), ("P", piv["P"].dropna())):
        side = side[side.index >= F] if cp == "C" else side[side.index <= F]
        side = side[side > TICK]
        if len(side) < 2:
            continue
        ks = side.index.to_numpy(dtype=float)
        iv = _iv(
            side.to_numpy(),
            np.full(len(ks), F),
            ks,
            np.full(len(ks), T),
            np.full(len(ks), r),
            cp,
        )
        ok = np.isfinite(iv)
        if ok.sum() < 2:
            continue
        dl = np.abs(black76_delta(F, ks[ok], T, iv[ok], cp))
        o = np.argsort(dl)
        if dl[o][0] <= 0.25 <= dl[o][-1]:
            rr[cp] = float(np.interp(0.25, dl[o], iv[ok][o]))
    if {"C", "P"} <= set(rr):
        out["rr25"] = rr["C"] - rr["P"]
    return out


def realised_vol(zb: pd.DataFrame, symbol: str, upto: pd.Timestamp) -> float:
    s = (
        zb[(zb["raw_symbol"] == symbol) & (zb["session_date"] <= upto)]
        .groupby("session_date")["settle"]
        .last()
        .sort_index()
    )
    ch = np.log(s).diff().dropna().iloc[-RV_WINDOW:]
    if len(ch) < RV_MIN:
        return np.nan
    return float(ch.std() * np.sqrt(252))


def one_cycle(e_prev, e_m, sess, zb, dtb3) -> dict:
    row = {"e_prev": e_prev.date(), "e_m": e_m.date()}
    S = sess[sess <= e_prev]
    after = sess[sess > e_prev]
    before = sess[sess < e_m]
    if not len(S) or not len(after) or not len(before):
        return {**row, "status": "no_sessions"}
    S, E, X = S[-1], after[0], before[-1]
    row.update(S=S.date(), E=E.date(), X=X.date())
    if X <= E:
        return {**row, "status": "no_sessions"}
    days = sess[(sess >= E) & (sess <= X)]
    row["n_sessions"] = int(len(days))
    raw = option_rows(e_m, S, X)
    if raw.empty:
        return {**row, "status": "no_chain"}
    d, audit = prep(raw)
    row["theoretical_rows"] = audit.get("theoretical_rows", 0)
    d["reference_date"] = pd.to_datetime(d["reference_date"])
    und = d["underlying"].mode().iloc[0]
    row["underlying"] = und
    fz = (
        zb[zb["raw_symbol"] == und]
        .groupby("session_date")
        .agg(
            settle=("settle", "last"),
            rank=("rank", "min"),
            oi=("open_interest", lambda x: x.sum(min_count=1)),
        )
    )

    def r_fb(t):
        v = dtb3.loc[:t].dropna()
        return float(v.iloc[-1]) if len(v) else np.nan

    # ---- score at S_m
    dS = d[d["reference_date"] == S]
    F_S = fz["settle"].get(S, np.nan)
    if len(dS) and F_S == F_S:
        T_S = float(dS["T"].median())
        stS = session_state(dS, F_S, T_S, r_fb(S))
        rv = realised_vol(zb, und, S)
        row.update(
            F_S=F_S,
            T_S_days=T_S * 365,
            iv_S=stS.get("iv_atm", np.nan),
            rv_S=rv,
            s=(stS.get("iv_atm", np.nan) - rv) * 100,
            rr25_S=stS.get("rr25", np.nan) * 100,
            rate_S=stS["rate"],
            rate_src_S=stS["rate_source"],
            dtb3_S=r_fb(S),
        )
        oi = raw[raw["reference_date"] == S]["open_interest"]
        row["opt_oi_S_expiry_m"] = float(oi.sum()) if oi.notna().any() else np.nan
        row["fut_oi_S"] = float(fz["oi"].get(S, np.nan))
    # ---- entry at E_m
    if E not in fz.index or fz.loc[E, "rank"] > 1:
        return {**row, "status": "underlying_not_rank_0_1"}
    F_E = float(fz.loc[E, "settle"])
    e = d[d["reference_date"] == E]
    pair = e.pivot_table(
        index="strike", columns="option_type", values="settle", aggfunc="last"
    )
    if not {"C", "P"} <= set(pair.columns) or pair.dropna().empty:
        return {**row, "status": "no_pair_at_entry"}
    pair = pair.dropna()
    k = pair.index.to_numpy(dtype=float)
    K = float(k[np.lexsort((k, np.abs(k - F_E)))[0]])
    near = raw[(raw["reference_date"] == E) & ((raw["strike"] / F_E - 1).abs() <= 0.03)]
    row["near_money_theoretical_at_E"] = int(
        near["settle_theoretical"].fillna(False).sum()
    )
    legs = d[d["strike"] == K]
    px = legs.pivot_table(
        index="reference_date", columns="option_type", values="settle", aggfunc="last"
    ).reindex(days)
    # VA-010: an American settle below intrinsic (less 2 ticks) is missing
    F = fz["settle"].reindex(days)
    below = 0
    for cp, sgn in (("C", 1), ("P", -1)):
        intr = np.maximum(sgn * (F - K), 0)
        bad = px[cp] < intr - INTRINSIC_TOL
        below += int(bad.sum())
        px.loc[bad, cp] = np.nan
    row["below_intrinsic"] = below
    if px.iloc[0].isna().any():
        return {**row, "status": "no_pair_at_entry"}
    missing_leg_days = int(px.isna().any(axis=1).sum())
    fut_missing = int(F.isna().sum())
    px, F = px.ffill(), F.ffill()
    T = (
        legs.groupby("reference_date")["T"]
        .median()
        .reindex(days)
        .interpolate()
        .bfill()
        .ffill()
    )
    # rate per session from that session's parity regression on the whole expiry
    rates, srcs = [], []
    for t in days:
        dt = d[d["reference_date"] == t]
        if dt.empty:
            rates.append(np.nan)
            srcs.append("none")
            continue
        Dp, _ = parity_discount(dt, F[t])
        r = -np.log(Dp) / T[t] if (Dp == Dp and Dp > 0) else np.nan
        if r == r and RATE_BOUNDS[0] <= r <= RATE_BOUNDS[1]:
            rates.append(r)
            srcs.append("parity")
        else:
            rates.append(r_fb(t))
            srcs.append("dtb3")
    r = pd.Series(rates, index=days).ffill().bfill()
    ivc = pd.Series(_iv(px["C"], F, K, T, r, "C"), index=days)
    ivp = pd.Series(_iv(px["P"], F, K, T, r, "P"), index=days)
    iv_fail = int(ivc.isna().sum() + ivp.isna().sum())
    ivc, ivp = ivc.ffill(), ivp.ffill()
    dc = black76_delta(F.to_numpy(), K, T.to_numpy(), ivc.to_numpy(), "C")
    dp = black76_delta(F.to_numpy(), K, T.to_numpy(), ivp.to_numpy(), "P")
    h = pd.Series(np.nan_to_num(dc + dp), index=days)
    h_path = h.iloc[:-1]
    turnover = float(
        abs(h_path.iloc[0]) + h_path.diff().abs().sum() + abs(h_path.iloc[-1])
    )
    cost1 = 4 * TICK + TICK * turnover
    V = px["C"] + px["P"]
    prem = float(V.iloc[0])
    row.update(
        status="ok",
        K=K,
        F_E=F_E,
        F_X=float(F.iloc[-1]),
        premium_pts=prem,
        premium_bp=prem / F_E * 1e4,
        iv_entry=float(np.nanmean([ivc.iloc[0], ivp.iloc[0]])),
        T_entry_days=float(T.iloc[0] * 365),
        rate_E=float(r.iloc[0]),
        rate_src_E=srcs[0],
        dtb3_E=r_fb(E),
        parity_sessions_share=float(np.mean([s == "parity" for s in srcs])),
        missing_leg_days=missing_leg_days,
        fut_missing_days=fut_missing,
        iv_fail_days=iv_fail,
        hedge_turnover=turnover,
        cost1_pts=cost1,
        cost1_bp=cost1 / F_E * 1e4,
        deep_itm_at_X=bool(abs(K / float(F.iloc[-1]) - 1) > 0.03),
    )
    if X <= TRAIN_END:  # P&L only for training cycles (plan header)
        dV = V.diff().shift(-1).iloc[:-1]
        dF = F.diff().shift(-1).iloc[:-1]
        pnl_days = -dV + h_path * dF
        pnl = float(pnl_days.sum())
        row.update(
            pnl_pts=pnl,
            pi_gross_bp=pnl / F_E * 1e4,
            pi_net1_bp=(pnl - cost1) / F_E * 1e4,
            pi_net2_bp=(pnl - 2 * cost1) / F_E * 1e4,
            zb_ret_bp=(float(F.iloc[-1]) / F_E - 1) * 1e4,
            worst_day_bp=float(pnl_days.min()) / F_E * 1e4,
        )
    return row


def build(last=CUTOFF) -> pd.DataFrame:
    zb = zb_futures("2010-03-01", last + pd.Timedelta(days=40))
    sess = pd.DatetimeIndex(sorted(zb["session_date"].unique()))
    sess = sess.difference(MISSING_SESSIONS)
    ex = expiries("2010-06-01", last + pd.Timedelta(days=40))
    ex = ex[ex <= last + pd.Timedelta(days=40)].reset_index(drop=True)
    dtb3 = fred_rate("DTB3", start="2010-01-01").set_index("date")["rate"].sort_index()
    rows = []
    for i in range(1, len(ex)):
        e_prev, e_m = ex.iloc[i - 1], ex.iloc[i]
        if e_m <= FIRST_EXPIRY_AFTER:
            continue
        try:
            row = one_cycle(e_prev, e_m, sess, zb, dtb3)
        except Exception as exc:  # noqa: BLE001 — counted in P1, never silently dropped
            row = {
                "e_prev": e_prev.date(),
                "e_m": e_m.date(),
                "status": f"error: {type(exc).__name__}: {exc}"[:200],
            }
        rows.append(row)
        log.info("%s %s", e_m.date(), row.get("status"))
        if pd.Timestamp(row.get("X", e_m)) > last:
            rows.pop()
            break
    out = pd.DataFrame(rows)
    # CME rule check per expiry (contract month = month after the expiry's month)
    bdays = sess.union(MISSING_SESSIONS)
    out["cme_rule_expiry"] = [
        cme_rule_expiry(pd.Period(pd.Timestamp(e), "M") + 1, bdays).date()
        for e in out["e_m"]
    ]
    out["cme_rule_match"] = pd.to_datetime(out["cme_rule_expiry"]) == pd.to_datetime(
        out["e_m"]
    )
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if len(sys.argv) > 1 and sys.argv[1] == "one":
        last = pd.Timestamp(sys.argv[2])
        out = build(last)
        print(out.tail(2).T.to_string())
    else:
        out = build()
        OUT.parent.mkdir(exist_ok=True)
        out.to_csv(OUT, index=False)
        print(out["status"].value_counts().to_string())
