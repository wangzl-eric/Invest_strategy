# 2026-12-11: written by researcher ml-lit-basis (goal G93) on the plan committed in f36d25c (goal G92) before any
# data run.
"""IDEA-085 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2, plus the points
the card must settle (plan §2, second table) and the power read of plan §6.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-11_eda_tail-hedge
    PYTHONPATH=. python knowledge/studies/2026-12-11_eda_tail-hedge/checks.py panels   # P1-P4/P8 + figures

Descriptive data stop at 2025-09-30 (DX42). Every row is descriptive: the put, Treasury, gold and dollar legs are
fixed positions, and the trend rows read only the session the trend state turns, never a return grouped by it
(plan §4: no P7 look).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from scipy import stats

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel, load_fred, load_regimes

HERE = Path(__file__).resolve().parent
CUTOFF = pd.Timestamp("2025-09-30")
TRAIN_END = pd.Timestamp("2021-12-31")
DATASETS = (
    "yfinance/bars/etf_us/1d",
    "fred/macro/global/native",
    "databento/futures_chain/cme/1d",
    "databento/options_chain/cme_ew/1d",
    "databento/options_chain/cme_es/1d",
)
REGIMES = (
    "equity_drawdown",
    "vol_spike",
    "bear_rebound",
    "stock_bond_corr_positive",
    "low_vol",
)
# plan §5, fixed before any data
W_EQ, W_BD = 0.60, 0.40
HEDGE_SHARE = 0.50  # half of the equity notional in puts: 0.30 of the book
MONEYNESS = 0.95
DEPTH = -0.10
DEPTH_15 = -0.15
FAST, SLOW = 63, 126  # fast <= 63 < middle <= 126 < slow
LOOKBACKS = (63, 126, 252)
CRISIS_Q = 0.10
# plan §6
PRIOR_D = 0.25
N_TRIALS = 3
P_LINE = 0.067
POWER_START = pd.Timestamp("2003-08-01")
POWER_LINE = 0.20


# ----------------------------------------------------------------------------- inputs
def book_daily(ret: pd.DataFrame) -> pd.Series:
    """60/40 SPY/IEF, rebalanced to target at each month-end, weights drift inside the month."""
    r = ret[["SPY", "IEF"]].dropna()
    out = []
    for _, g in r.groupby(r.index.to_period("M")):
        grow = (1 + g).cumprod()
        v = W_EQ * grow["SPY"] + W_BD * grow["IEF"]
        out.append(v / v.shift(1).fillna(1.0) - 1)
    return pd.concat(out)


def monthly(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def catalogue(tr: pd.Series) -> pd.DataFrame:
    """Plan §5: episodes from a running all-time high to the first close at or above it; depth <= -10%."""
    tr = tr.dropna()
    rows, peak_d, peak_v = [], tr.index[0], tr.iloc[0]
    trough_d, trough_v, in_dd = None, None, False
    for d, v in tr.items():
        if v >= peak_v:
            if in_dd:
                rows.append((peak_d, trough_d, d, peak_v, trough_v))
            peak_d, peak_v, in_dd, trough_d, trough_v = d, v, False, None, None
        else:
            if not in_dd or v < trough_v:
                trough_d, trough_v = d, v
            in_dd = True
    if in_dd:
        rows.append((peak_d, trough_d, pd.NaT, peak_v, trough_v))
    cat = pd.DataFrame(
        rows, columns=["peak", "trough", "recovery", "peak_v", "trough_v"]
    )
    cat["depth"] = cat["trough_v"] / cat["peak_v"] - 1
    cat = cat[cat["depth"] <= DEPTH].reset_index(drop=True)
    pos = {d: i for i, d in enumerate(tr.index)}
    cat["sessions"] = [pos[t] - pos[p] for p, t in zip(cat["peak"], cat["trough"])]
    cat["bucket"] = np.where(
        cat["sessions"] <= FAST,
        "fast",
        np.where(cat["sessions"] <= SLOW, "middle", "slow"),
    )
    cat["deep15"] = cat["depth"] <= DEPTH_15
    r21 = tr / tr.shift(21) - 1
    cat["fastest21"] = [
        float(r21.loc[p:t].min()) for p, t in zip(cat["peak"], cat["trough"])
    ]
    return cat.drop(columns=["peak_v", "trough_v"])


def _settle_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Settled rows known on the session's primary date, no conflicts (as options.surface does)."""
    d = df[df["settle"].notna()].copy()
    if "settle_conflict" in d:
        d = d[~d["settle_conflict"].fillna(False).astype(bool)]
    d["reference_date"] = pd.to_datetime(d["reference_date"])
    d["date"] = pd.to_datetime(d["date"])
    first = d.groupby("reference_date")["date"].transform("min")
    return d[d["date"] == first]


def es_futures() -> pd.DataFrame:
    from alpha_research.quant_data.lake import get_futures_chain

    f = get_futures_chain(
        "ES", "2010-05-01", str((CUTOFF + pd.Timedelta(days=62)).date())
    )
    f = _settle_rows(f)
    return f.drop_duplicates(["reference_date", "instrument_id"]).set_index(
        ["reference_date", "instrument_id"]
    )["settle"]


def ew_expiries() -> pd.DataFrame:
    """End-of-month ES option expiries (EW) and, as the plan's fallback, quarterly ES options."""
    from alpha_research.quant_data.lake import get_option_chain

    out = []
    for parent in ("EW", "ES"):
        for y in range(2010, CUTOFF.year + 1):
            o = get_option_chain(
                parent,
                f"{y}-01-01",
                f"{y}-12-31",
                option_type="P",
                columns=["session_date", "expiration", "underlying_id"],
            )
            if len(o):
                o = o.assign(parent=parent)
                out.append(o[["expiration", "parent"]].drop_duplicates())
    e = pd.concat(out).drop_duplicates()
    e["exp_day"] = (
        pd.to_datetime(e["expiration"])
        .dt.tz_convert("America/Chicago")
        .dt.normalize()
        .dt.tz_localize(None)
    )
    return e.sort_values("exp_day")


def put_leg(fut: pd.Series, vix: pd.Series) -> tuple[pd.DataFrame, pd.Series]:
    """Plan §5's monthly put roll. Returns one row per roll and the daily mark (per unit of the futures settle
    at the roll), both from CME settles only."""
    from alpha_research.quant_data.lake import get_option_chain

    exps = ew_expiries()
    # one expiry per calendar month: EW first, the quarterly ES option where no EW lists that month
    exps["ym"] = exps["exp_day"].dt.to_period("M")
    exps["rank"] = exps["parent"].map({"EW": 0, "ES": 1})
    per_month = (
        exps.sort_values(["ym", "rank"]).drop_duplicates("ym").reset_index(drop=True)
    )
    rolls, marks = [], {}
    for i in range(len(per_month) - 1):
        roll_day = per_month.loc[i, "exp_day"]
        nxt = per_month.loc[i + 1]
        if roll_day < pd.Timestamp("2010-06-01") or nxt[
            "exp_day"
        ] > CUTOFF + pd.Timedelta(days=40):
            continue
        hold = get_option_chain(
            nxt["parent"],
            str(roll_day.date()),
            str(nxt["exp_day"].date()),
            option_type="P",
            expirations=[nxt["exp_day"]],
        )
        hold = _settle_rows(hold)
        hold = hold[
            pd.to_datetime(hold["expiration"])
            .dt.tz_convert("America/Chicago")
            .dt.normalize()
            .dt.tz_localize(None)
            == nxt["exp_day"]
        ]
        at_roll = hold[hold["reference_date"] == roll_day]
        row = {
            "roll": roll_day,
            "expiry": nxt["exp_day"],
            "parent": nxt["parent"],
            "vix": float(vix.asof(roll_day)) if len(vix.loc[:roll_day]) else np.nan,
        }
        if at_roll.empty:
            rolls.append({**row, "missing": True})
            continue
        uid = int(at_roll["underlying_id"].mode().iloc[0])
        f0 = fut.get((roll_day, uid), np.nan)
        if not np.isfinite(f0):
            rolls.append({**row, "missing": True})
            continue
        strikes = at_roll["strike"].drop_duplicates()
        k = float(strikes.iloc[(strikes - MONEYNESS * f0).abs().argmin()])
        prem = float(at_roll.loc[at_roll["strike"] == k, "settle"].iloc[0])
        path = (
            hold[(hold["strike"] == k) & (hold["underlying_id"] == uid)]
            .drop_duplicates("reference_date")
            .set_index("reference_date")["settle"]
            .sort_index()
        )
        ft = fut.get((nxt["exp_day"], uid), np.nan)
        intrinsic = max(k - ft, 0.0) if np.isfinite(ft) else np.nan
        last = (
            float(path.iloc[-1])
            if len(path) and path.index[-1] == nxt["exp_day"]
            else np.nan
        )
        payoff = intrinsic if np.isfinite(intrinsic) else last
        rolls.append(
            {
                **row,
                "missing": False,
                "underlying_id": uid,
                "f0": f0,
                "strike": k,
                "strike_off": k / f0 - MONEYNESS,
                "premium": prem,
                "premium_pct": prem / f0,
                "f_expiry": ft,
                "payoff": payoff,
                "payoff_pct": payoff / f0,
                "net_pct": (payoff - prem) / f0,
                "last_settle": last,
                "below_intrinsic": bool(
                    np.isfinite(last)
                    and np.isfinite(intrinsic)
                    and last < intrinsic - 0.01
                ),
                "n_marks": int(len(path)),
            }
        )
        # the daily mark of the held put, ending at its expiry value; per unit of f0
        val = path.copy()
        val.loc[nxt["exp_day"]] = payoff
        marks[roll_day] = val.sort_index() / f0
    r = pd.DataFrame(rolls)
    # daily P&L of the leg per unit of hedged notional: the change in the held put's value
    pnl = []
    for roll_day, v in marks.items():
        pnl.append(v.diff().iloc[1:])
    daily = (
        pd.concat(pnl).groupby(level=0).sum().sort_index()
        if pnl
        else pd.Series(dtype=float)
    )
    return r, daily


def build_context(clock=None):
    from alpha_research.quant_data import research

    used, _ = research.check_verified(list(DATASETS))
    panel = load_etf_panel(["SPY", "IEF", "TLT", "GLD"], clock=str(CUTOFF.date()))
    ret = panel["ret"]
    fred = load_fred(["VIXCLS", "DTWEXBGS", "DTB3"], clock=str(CUTOFF.date()))
    reg = load_regimes(list(REGIMES), clock=str(CUTOFF.date()))
    spy_tr = (1 + ret["SPY"].dropna()).cumprod()
    cash = (fred["DTB3"].reindex(ret.index, method="ffill") / 100 / 252).fillna(0.0)
    book = book_daily(ret)
    cat = catalogue(spy_tr)
    fut = es_futures()
    vix = fred["VIXCLS"].dropna()
    rolls, put_daily = put_leg(fut, vix)
    return SimpleNamespace(
        used=used,
        ret=ret,
        fred=fred,
        reg=reg,
        spy_tr=spy_tr,
        cash=cash,
        book=book,
        cat=cat,
        rolls=rolls,
        put_daily=put_daily,
    )


# ----------------------------------------------------------------------------- helpers on the context
def crash_window_mask(ctx, index) -> pd.Series:
    m = pd.Series(False, index=index)
    for p, t in zip(ctx.cat["peak"], ctx.cat["trough"]):
        m |= (index >= p) & (index <= t)
    return m


def ok_rolls(ctx) -> pd.DataFrame:
    r = ctx.rolls
    return r[~r["missing"].astype(bool)].copy()


def crisis_months(ctx, start=None, end=CUTOFF) -> pd.Series:
    mb = monthly(ctx.book.loc[start:end])
    return mb[mb <= mb.quantile(CRISIS_Q)]


def episodes_of(months: pd.PeriodIndex) -> int:
    ords = sorted(m.year * 12 + m.month for m in months)
    return 0 if not ords else 1 + sum(b - a > 2 for a, b in zip(ords, ords[1:]))


def trend_state(ctx, L: int) -> pd.Series:
    """SPY's trailing L-session total return minus cash's over the same sessions (negative = would cut)."""
    r = ctx.ret["SPY"].dropna()
    c = ctx.cash.reindex(r.index).fillna(0.0)
    sr = (1 + r).rolling(L).apply(np.prod, raw=True) - 1
    cr = (1 + c).rolling(L).apply(np.prod, raw=True) - 1
    return sr - cr


def latency_table(ctx) -> pd.DataFrame:
    if hasattr(ctx, "_lat"):
        return ctx._lat
    rows = []
    idx = ctx.ret["SPY"].dropna().index
    pos = {d: i for i, d in enumerate(idx)}
    states = {L: trend_state(ctx, L) for L in LOOKBACKS}
    for _, e in ctx.cat.iterrows():
        row = {
            "peak": e["peak"],
            "trough": e["trough"],
            "bucket": e["bucket"],
            "sessions": e["sessions"],
        }
        for L in LOOKBACKS:
            s = states[L].loc[e["peak"] :]
            # the first session after the peak at which the state is negative
            neg = s[(s < 0) & (s.index > e["peak"])]
            flip = neg.index[0] if len(neg) else pd.NaT
            row[f"lag{L}"] = pos[flip] - pos[e["peak"]] if pd.notna(flip) else np.nan
            row[f"in_time{L}"] = bool(pd.notna(flip) and flip < e["trough"])
            # after the trough: the first session the state turns back non-negative
            after = states[L].loc[e["trough"] :]
            back = after[after >= 0]
            row[f"back{L}"] = (
                pos[back.index[0]] - pos[e["trough"]] if len(back) else np.nan
            )
        rows.append(row)
    ctx._lat = pd.DataFrame(rows)
    return ctx._lat


def put_by_episode(ctx) -> pd.DataFrame:
    """Rolls whose holding period overlaps an episode's peak-to-trough window (from 2010-06)."""
    r = ok_rolls(ctx)
    rows = []
    for _, e in ctx.cat.iterrows():
        if e["trough"] < pd.Timestamp("2010-07-01"):
            continue
        m = (r["expiry"] > e["peak"]) & (r["roll"] <= e["trough"])
        sub = r[m]
        if sub.empty:
            continue
        rows.append(
            {
                "peak": e["peak"],
                "trough": e["trough"],
                "bucket": e["bucket"],
                "depth": e["depth"],
                "n_rolls": len(sub),
                "payoff": float(sub["payoff_pct"].sum()),
                "premium": float(sub["premium_pct"].sum()),
                "net": float(sub["net_pct"].sum()),
                "ratio": float(sub["payoff_pct"].sum() / sub["premium_pct"].sum()),
            }
        )
    return pd.DataFrame(rows)


def _f(x, n=4):
    return (
        None
        if x is None or (isinstance(x, float) and not np.isfinite(x))
        else round(float(x), n)
    )


# ----------------------------------------------------------------------------- chain rows (plan §2)
@eda_check(
    link="who",
    implication="Put buyers pay sellers a premium for crash cover: mean payoff over mean premium of the rolled 95% put",
    refuted_if="payoff / premium >= 1 over 2010-06 to 2025-09",
)
def who_put_premium(ctx):
    r = ok_rolls(ctx)
    r = r[r["expiry"] <= CUTOFF]
    ratio = r["payoff_pct"].mean() / r["premium_pct"].mean()
    return Outcome(
        "holds" if ratio < 1 else "refuted",
        {
            "rolls": int(len(r)),
            "mean_premium_pct": _f(r["premium_pct"].mean(), 5),
            "mean_payoff_pct": _f(r["payoff_pct"].mean(), 5),
            "payoff_over_premium": _f(ratio, 3),
            "net_per_roll_pct": _f(r["net_pct"].mean(), 5),
            "net_per_year_pct": _f(12 * r["net_pct"].mean(), 4),
            "share_paying": _f((r["payoff_pct"] > 0).mean(), 3),
        },
        "per unit of the ES futures settle at the roll; net per year = 12 x mean net per roll",
    )


@eda_check(
    link="pressure",
    implication="The put leg loses in normal months, and costs more when VIX is high at the roll",
    refuted_if="net >= 0 outside crash windows, or rank corr of premium with VIX < 0.2",
)
def pressure_put_cost_normal(ctx):
    r = ok_rolls(ctx)
    r = r[r["expiry"] <= CUTOFF]
    inside = pd.Series(False, index=r.index)
    for p, t in zip(ctx.cat["peak"], ctx.cat["trough"]):
        inside |= (r["expiry"] > p) & (r["roll"] <= t)
    n = r[~inside]
    rho = stats.spearmanr(r["premium_pct"], r["vix"], nan_policy="omit").correlation
    net, lose = n["net_pct"].mean(), (n["net_pct"] < 0).mean()
    if net >= 0 or rho < 0.2:
        status = "refuted"
    elif lose > 0.6 and rho > 0.5:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "normal_rolls": int(len(n)),
            "crash_rolls": int(inside.sum()),
            "normal_net_per_roll_pct": _f(net, 5),
            "normal_net_per_year_pct": _f(12 * net, 4),
            "normal_losing_share": _f(lose, 3),
            "crash_net_per_roll_pct": _f(r.loc[inside, "net_pct"].mean(), 5),
            "rank_corr_premium_vix": _f(rho, 3),
        },
        "normal = the roll's holding period overlaps no episode's peak-to-trough window",
    )


@eda_check(
    link="trace",
    implication="Both fast and slow crashes occur, each a material share (episodes and the 60/40's crisis months)",
    refuted_if="a bucket with under 2 episodes or under 15% of the crisis months",
)
def trace_crash_mix(ctx):
    cat = ctx.cat
    counts = (
        cat["bucket"]
        .value_counts()
        .reindex(["fast", "middle", "slow"])
        .fillna(0)
        .astype(int)
    )
    cm = crisis_months(ctx)
    lab = {}
    for m in cm.index:
        s, e = m.start_time, m.end_time
        hit = cat[(cat["peak"] <= e) & (cat["trough"] >= s)]
        lab[str(m)] = hit["bucket"].iloc[0] if len(hit) else "none"
    lab = pd.Series(lab)
    share = (
        lab.value_counts(normalize=True)
        .reindex(["fast", "middle", "slow", "none"])
        .fillna(0)
    )
    fs = counts[["fast", "slow"]]
    sh = share[["fast", "slow"]]
    if (fs < 2).any() or (sh < 0.15).any():
        status = "refuted"
    elif (fs >= 3).all() and (sh >= 0.25).all():
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "episodes": int(len(cat)),
            "episodes_by_bucket": counts.to_dict(),
            "deep15_by_bucket": cat[cat["deep15"]]["bucket"].value_counts().to_dict(),
            "crisis_months": int(len(cm)),
            "crisis_month_window": f"{cm.index.min()} to {cm.index.max()}",
            "crisis_month_share_by_bucket": {k: _f(v, 3) for k, v in share.items()},
        },
        "crisis months = worst 10% of 60/40 months 2002-08 to 2025-09; a month is in an episode if it overlaps its peak-to-trough window",
    )


@eda_check(
    link="trace",
    implication="The 126-session trend state turns negative before the trough in slow crashes and after it in fast ones",
    refuted_if="in time for fast and slow alike, or for neither (majority of episodes)",
)
def trace_trend_latency(ctx):
    lat = latency_table(ctx)
    out = {}
    for L in LOOKBACKS:
        for b in ("fast", "middle", "slow"):
            s = lat[lat["bucket"] == b]
            out[f"in_time_share_{L}_{b}"] = (
                _f(s[f"in_time{L}"].mean(), 3) if len(s) else None
            )
            out[f"median_lag_{L}_{b}"] = (
                _f(s[f"lag{L}"].median(), 1) if len(s) else None
            )
    # plan: holds if most slow episodes are in time and most fast ones late; refuted if most of both are in time,
    # or most of both late; a 50% share is neither "most" (corrected 2026-12-11 after the first run: the first
    # version scored a 3-of-6 tie in the fast bucket as "in time")
    s_in, f_in = out["in_time_share_126_slow"] or 0, out["in_time_share_126_fast"] or 0
    if s_in > 0.5 and f_in < 0.5:
        status = "holds"
    elif (s_in > 0.5 and f_in > 0.5) or (s_in < 0.5 and f_in < 0.5):
        status = "refuted"
    else:
        status = "undecided"
    return Outcome(
        status,
        out,
        "lag = sessions from the peak to the first session the state is negative; no return read",
    )


@eda_check(
    link="returns",
    implication="The rolled put pays most per unit of premium in fast crashes",
    refuted_if="pooled payoff / premium no higher in fast than in slow episodes (from 2010-06)",
)
def returns_put_by_speed(ctx):
    pe = put_by_episode(ctx)
    pooled = pe.groupby("bucket")[["payoff", "premium", "net"]].sum()
    pooled["ratio"] = pooled["payoff"] / pooled["premium"]
    rf = pooled["ratio"].get("fast", np.nan)
    rs = pooled["ratio"].get("slow", np.nan)
    if not (np.isfinite(rf) and np.isfinite(rs)):
        status = "undecided"
    else:
        status = "holds" if rf > rs else "refuted"
    return Outcome(
        status,
        {
            "episodes": [
                {
                    "peak": str(r.peak.date()),
                    "bucket": r.bucket,
                    "depth": _f(r.depth, 3),
                    "rolls": int(r.n_rolls),
                    "payoff_over_premium": _f(r.ratio, 2),
                    "net_pct": _f(r.net, 4),
                }
                for r in pe.itertuples()
            ],
            "pooled_ratio_by_bucket": {k: _f(v, 2) for k, v in pooled["ratio"].items()},
        },
        "rolls whose holding period overlaps the peak-to-trough window; payoff and premium per unit of the futures settle",
    )


@eda_check(
    link="returns",
    implication="Treasuries, gold and the dollar pay by crash type (peak-to-trough excess returns)",
    refuted_if="- (reported, no single expectation)",
)
def returns_static_by_crash(ctx):
    rows = []
    dx = ctx.fred["DTWEXBGS"].dropna()
    for _, e in ctx.cat.iterrows():
        w = slice(e["peak"] + pd.Timedelta(days=1), e["trough"])
        c = (1 + ctx.cash.loc[w]).prod() - 1
        row = {
            "peak": str(e["peak"].date()),
            "bucket": e["bucket"],
            "spy": _f(e["depth"], 3),
        }
        for t in ("TLT", "GLD"):
            r = ctx.ret[t].loc[w]
            row[t.lower()] = (
                _f((1 + r).prod() - 1 - c, 3)
                if r.notna().sum() > 0.8 * len(r) and len(r)
                else None
            )
        a, b = dx.asof(e["peak"]), dx.asof(e["trough"])
        row["dollar"] = _f(b / a - 1, 3) if np.isfinite(a) and np.isfinite(b) else None
        rows.append(row)
    df = pd.DataFrame(rows)
    pre22 = df[pd.to_datetime(df["peak"]) < pd.Timestamp("2022-01-01")]
    tlt_pos = (pre22["tlt"].dropna() > 0).mean()
    return Outcome(
        "holds" if tlt_pos > 0.5 else "undecided",
        {
            "episodes": rows,
            "tlt_positive_share_pre2022": _f(tlt_pos, 3),
            "gld_positive_share": _f((df["gld"].dropna() > 0).mean(), 3),
            "dollar_up_share": _f((df["dollar"].dropna() > 0).mean(), 3),
        },
        "excess of cash over the peak-to-trough window; the dollar is DTWEXBGS (PIT), a reference only",
    )


# ----------------------------------------------------------------------------- failure rows
@eda_check(
    link="failure:equity_drawdown",
    implication="A decline of middling speed (64-126 sessions) falls between the legs",
    refuted_if="cover in the middle bucket no worse than in both other buckets",
)
def fail_middle_speed(ctx):
    lat = latency_table(ctx)
    pe = put_by_episode(ctx)
    ratio = pe.groupby("bucket").apply(lambda g: g["payoff"].sum() / g["premium"].sum())
    intime = lat.groupby("bucket")["in_time126"].mean()
    reg = ctx.reg.loc[:CUTOFF]
    me = reg.resample("ME").last()
    share = ((me["equity_drawdown"] == 1) & (me["vol_spike"] != 1)).mean()
    mid_r, mid_t = ratio.get("middle", np.nan), intime.get("middle", np.nan)
    worse_put = np.isfinite(mid_r) and mid_r < min(
        ratio.get("fast", np.inf), ratio.get("slow", np.inf)
    )
    worse_trend = np.isfinite(mid_t) and mid_t < max(
        intime.get("fast", -np.inf), intime.get("slow", -np.inf)
    )
    if not (np.isfinite(mid_r) or np.isfinite(mid_t)):
        status = "undecided"
    else:
        status = "holds" if (worse_put and worse_trend) else "refuted"
    return Outcome(
        status,
        {
            "middle_episodes": int((lat["bucket"] == "middle").sum()),
            "put_ratio_by_bucket": {k: _f(v, 2) for k, v in ratio.items()},
            "trend126_in_time_by_bucket": {k: _f(v, 3) for k, v in intime.items()},
            "share_month_ends_drawdown_no_spike": _f(share, 3),
        },
        "holds = the middle bucket is covered worse than the better of the other two by trend and worse than both by puts",
    )


@eda_check(
    link="failure:bear_rebound",
    implication="After the trough the 126-session state turns back only months later (the whipsaw setting)",
    refuted_if="- (reported; the cost is a return grouped by the state, not read here)",
)
def fail_bear_rebound(ctx):
    lat = latency_table(ctx)
    me = ctx.reg.loc[:CUTOFF].resample("ME").last()
    med = lat["back126"].median()
    return Outcome(
        "holds" if med > 21 else "undecided",
        {
            "share_month_ends_bear_rebound": _f((me["bear_rebound"] == 1).mean(), 3),
            "median_sessions_trough_to_back126": _f(med, 1),
            "by_bucket": {
                b: _f(g["back126"].median(), 1) for b, g in lat.groupby("bucket")
            },
        },
    )


@eda_check(
    link="failure:vol_spike",
    implication="Puts bought inside a volatility spike cost the most",
    refuted_if="premium at rolls inside vol_spike no higher than at other rolls",
)
def fail_vol_spike(ctx):
    r = ok_rolls(ctx)
    r = r[r["roll"] <= CUTOFF]
    st = ctx.reg["vol_spike"].reindex(r["roll"], method="ffill").to_numpy()
    ins = r[st == 1]
    out = r[st != 1]
    a, b = ins["premium_pct"].mean(), out["premium_pct"].mean()
    return Outcome(
        "undecided" if len(ins) < 3 else ("holds" if a > b else "refuted"),
        {
            "rolls_inside": int(len(ins)),
            "rolls_share_inside": _f(len(ins) / len(r), 3),
            "premium_inside_pct": _f(a, 5),
            "premium_outside_pct": _f(b, 5),
            "net_inside_pct": _f(ins["net_pct"].mean(), 5),
            "net_outside_pct": _f(out["net_pct"].mean(), 5),
        },
    )


@eda_check(
    link="failure:stock_bond_corr_positive",
    implication="When stocks and bonds fall together the 60/40's crash months take more of their loss from bonds",
    refuted_if="no larger IEF share of the crisis-month loss inside the regime",
)
def fail_stock_bond_corr(ctx):
    cm = crisis_months(ctx)
    mi = monthly(ctx.ret["IEF"].dropna())
    st = ctx.reg["stock_bond_corr_positive"].resample("ME").last()
    st.index = st.index.to_period("M")
    rows = []
    for m in cm.index:
        prior = st.get(m - 1, np.nan)
        rows.append(
            {
                "month": str(m),
                "book": cm[m],
                "bond_share": (W_BD * mi.get(m, np.nan)) / cm[m],
                "inside": prior == 1,
            }
        )
    df = pd.DataFrame(rows)
    a = df[df["inside"]]["bond_share"].mean()
    b = df[~df["inside"]]["bond_share"].mean()
    return Outcome(
        "undecided" if df["inside"].sum() < 3 else ("holds" if a > b else "refuted"),
        {
            "crisis_months_inside": int(df["inside"].sum()),
            "crisis_months_outside": int((~df["inside"]).sum()),
            "bond_share_of_loss_inside": _f(a, 3),
            "bond_share_of_loss_outside": _f(b, 3),
            "inside_months": df[df["inside"]]["month"].tolist(),
        },
        "regime read at the prior month-end; bond share = 0.4 x IEF's month / the book's month (negative = IEF gained)",
    )


@eda_check(
    link="failure:low_vol",
    implication="Long calm spells bleed the put premium: the worst cumulative put losses sit in runs of low_vol rolls",
    refuted_if="the run with the largest cumulative loss is not a low_vol run",
)
def fail_low_vol_bleed(ctx):
    r = ok_rolls(ctx)
    r = r[r["expiry"] <= CUTOFF].reset_index(drop=True)
    st = ctx.reg["low_vol"].reindex(r["roll"], method="ffill").to_numpy() == 1
    run_id = np.cumsum(np.r_[True, st[1:] != st[:-1]])
    g = pd.DataFrame({"run": run_id, "low": st, "net": r["net_pct"], "roll": r["roll"]})
    runs = g.groupby("run").agg(
        low=("low", "first"),
        n=("net", "size"),
        cum=("net", "sum"),
        start=("roll", "min"),
    )
    worst = runs.sort_values("cum").head(3)
    return Outcome(
        "holds" if bool(worst.iloc[0]["low"]) else "refuted",
        {
            "rolls_in_low_vol_share": _f(st.mean(), 3),
            "net_per_roll_low_vol_pct": _f(g[g["low"]]["net"].mean(), 5),
            "net_per_roll_other_pct": _f(g[~g["low"]]["net"].mean(), 5),
            "longest_low_vol_run_rolls": int(runs[runs["low"]]["n"].max())
            if runs["low"].any()
            else 0,
            "worst_runs": [
                {
                    "start": str(w.start.date()),
                    "low_vol": bool(w.low),
                    "rolls": int(w.n),
                    "cum_net_pct": _f(w.cum, 4),
                }
                for w in worst.itertuples()
            ],
        },
        "runs = consecutive rolls with the same low_vol state at the roll",
    )


# ----------------------------------------------------------------------------- points to settle
@eda_check(
    link="failure:catalogue_table",
    implication="The crash catalogue by the fixed rule",
    refuted_if="- (fixed by rule)",
)
def catalogue_table(ctx):
    cat = ctx.cat
    return Outcome(
        "holds",
        {
            "episodes": [
                {
                    "peak": str(e.peak.date()),
                    "trough": str(e.trough.date()),
                    "recovery": None if pd.isna(e.recovery) else str(e.recovery.date()),
                    "depth": _f(e.depth, 3),
                    "sessions": int(e.sessions),
                    "bucket": e.bucket,
                    "fastest21": _f(e.fastest21, 3),
                }
                for e in cat.itertuples()
            ]
        },
        "SPY total-return index 1993-01-29 to 2025-09-30",
    )


@eda_check(
    link="failure:coverage",
    implication="The inputs cover the window",
    refuted_if="- (missing rolls reported, never filled)",
)
def coverage(ctx):
    first = {t: str(ctx.ret[t].first_valid_index().date()) for t in ctx.ret.columns}
    fred = {s: str(ctx.fred[s].first_valid_index().date()) for s in ctx.fred.columns}
    r = ctx.rolls
    return Outcome(
        "holds" if r["missing"].sum() == 0 else "undecided",
        {
            "etf_first": first,
            "fred_first": fred,
            "rolls": int(len(r)),
            "rolls_missing": int(r["missing"].sum()),
            "first_roll": str(r["roll"].min().date()),
            "last_expiry": str(r["expiry"].max().date()),
            "quarterly_fallback_rolls": int((r["parent"] == "ES").sum()),
            "verified": {k: str(v) for k, v in dict(ctx.used).items()}
            if isinstance(ctx.used, dict)
            else str(ctx.used),
        },
    )


@eda_check(
    link="failure:put_pricing",
    implication="The option settles are usable",
    refuted_if="2% or more of rolls off",
)
def put_pricing(ctx):
    r = ok_rolls(ctx)
    below = r["below_intrinsic"].mean()
    off = (r["strike_off"].abs() > 0.01).mean()
    nolast = r["last_settle"].isna().mean()
    return Outcome(
        "holds" if below < 0.02 and off < 0.02 else "refuted",
        {
            "share_last_settle_below_intrinsic": _f(below, 4),
            "share_strike_off_over_1pct": _f(off, 4),
            "share_no_settle_on_expiry": _f(nolast, 4),
            "median_marks_per_roll": _f(r["n_marks"].median(), 1),
            "max_abs_last_minus_intrinsic_pct": _f(
                ((r["last_settle"] - r["payoff"]).abs() / r["f0"]).max(), 5
            ),
        },
        "payoff at expiry = intrinsic against the ES settle on the expiry session",
    )


def _stats(r: pd.Series, rf: pd.Series, spy: pd.Series) -> dict:
    ex = r - rf.reindex(r.index).fillna(0.0)
    v = (1 + r).cumprod()
    dd = (v / v.cummax() - 1).min()
    cagr = v.iloc[-1] ** (252 / len(r)) - 1
    m = monthly(r)
    beta = (
        np.cov(r, spy.reindex(r.index).fillna(0.0))[0, 1] / spy.reindex(r.index).var()
    )
    return {
        "sharpe": ex.mean() / ex.std() * np.sqrt(252),
        "cagr": cagr,
        "vol": r.std() * np.sqrt(252),
        "max_dd": dd,
        "calmar": cagr / abs(dd) if dd < 0 else np.nan,
        "skew_monthly": stats.skew(m),
        "beta_spy": beta,
    }


@eda_check(
    link="failure:book_yardstick",
    implication="The static put hedge on the owner's yardstick (Sharpe, drawdown, Calmar, skew, beta, crisis months)",
    refuted_if="- (reported, not a test)",
)
def book_yardstick(ctx):
    start = ok_rolls(ctx)["roll"].min() + pd.Timedelta(days=1)
    b = ctx.book.loc[start:CUTOFF]
    p = ctx.put_daily.reindex(b.index).fillna(0.0)
    h = b + W_EQ * HEDGE_SHARE * p
    rf = ctx.cash
    spy = ctx.ret["SPY"]
    k_vol = h.std() / b.std()
    beta_h = np.cov(h, spy.reindex(h.index))[0, 1] / spy.reindex(h.index).var()
    beta_b = np.cov(b, spy.reindex(b.index))[0, 1] / spy.reindex(b.index).var()
    k_beta = beta_h / beta_b
    rfx = rf.reindex(b.index).fillna(0.0)
    b_vol = rfx + k_vol * (b - rfx)
    b_beta = rfx + k_beta * (b - rfx)
    mb = monthly(b)
    worst = mb[mb <= mb.quantile(CRISIS_Q)].index
    crash = crash_window_mask(ctx, b.index)
    out = {}
    for name, s in {
        "book": b,
        "hedged": h,
        "book_vol_matched": b_vol,
        "book_beta_matched": b_beta,
    }.items():
        st = _stats(s, rf, spy)
        st["crisis_month_mean"] = monthly(s).reindex(worst).mean()
        st["normal_day_mean_ann"] = s[~crash].mean() * 252
        out[name] = {k: _f(v, 4) for k, v in st.items()}
    d = (monthly(h) - monthly(b_vol)).reindex(worst)
    out["k_vol"], out["k_beta"] = _f(k_vol, 3), _f(k_beta, 3)
    out["crisis_delta_vs_vol_matched"] = _f(d.mean(), 5)
    out["crisis_t_vs_vol_matched"] = _f(d.mean() / (d.std(ddof=1) / np.sqrt(len(d))), 2)
    out["crisis_months"] = int(len(worst))
    out["window"] = f"{b.index[0].date()} to {b.index[-1].date()}"
    return Outcome(
        "holds",
        out,
        "puts on 0.30 of the book (half the equity notional); no trend half (a signal)",
    )


@eda_check(
    link="failure:power_measured",
    implication="Pass probability at the measured count of crisis months",
    refuted_if="under 0.20",
)
def power_measured(ctx):
    cm = crisis_months(ctx, start=POWER_START, end=TRAIN_END)
    n = len(cm)
    tc = stats.t.isf(P_LINE / N_TRIALS, df=n - 1)
    p = float(stats.nct.sf(tc, df=n - 1, nc=PRIOR_D * np.sqrt(n)))
    eps = episodes_of(cm.index)
    p_eps = float(
        stats.nct.sf(
            stats.t.isf(P_LINE / N_TRIALS, df=eps - 1),
            df=eps - 1,
            nc=PRIOR_D * np.sqrt(eps),
        )
    )
    return Outcome(
        "holds" if p >= POWER_LINE else "refuted",
        {
            "crisis_months": n,
            "episodes": eps,
            "t_crit": _f(tc, 3),
            "power_months": _f(p, 3),
            "power_if_episodes_were_the_sample": _f(p_eps, 3),
            "prior_d": PRIOR_D,
            "n_trials": N_TRIALS,
        },
        "upper reading: months in one episode are not independent; the episode count is shown beside it",
    )


# ----------------------------------------------------------------------------- panels and figures
def panels(ctx) -> dict:
    out = {}
    # P1
    r = ok_rolls(ctx)
    out["P1"] = {
        "rolls": int(len(r)),
        "premium_pct_median": _f(r["premium_pct"].median(), 5),
    }
    # P2/P3: each leg's beta to SPY, in and out of crash windows; downside beta on SPY's worst 5% days
    legs = pd.DataFrame(
        {
            "TLT": ctx.ret["TLT"],
            "GLD": ctx.ret["GLD"],
            "PUT": ctx.put_daily,
            "SPY": ctx.ret["SPY"],
        }
    ).loc[:CUTOFF]
    crash = crash_window_mask(ctx, legs.index)
    p23 = {}
    for leg in ("TLT", "GLD", "PUT"):
        d = legs[[leg, "SPY"]].dropna()
        if leg == "PUT":
            d = d.loc[d.index >= r["roll"].min()]
        c = crash.reindex(d.index)
        q = d["SPY"].quantile(0.05)
        tail = d[d["SPY"] <= q]
        p23[leg] = {
            "beta_all": _f(np.polyfit(d["SPY"], d[leg], 1)[0], 3),
            "beta_crash": _f(np.polyfit(d.loc[c, "SPY"], d.loc[c, leg], 1)[0], 3),
            "beta_normal": _f(np.polyfit(d.loc[~c, "SPY"], d.loc[~c, leg], 1)[0], 3),
            "tail_beta_worst5pct": _f(np.polyfit(tail["SPY"], tail[leg], 1)[0], 3),
            "exceedance_corr_worst5pct": _f(tail[leg].corr(tail["SPY"]), 3),
        }
    out["P2_P3"] = p23
    # P4: proxies' share of month-ends by year
    me = ctx.reg.loc[:CUTOFF].resample("ME").last()
    out["P4"] = {
        k: {str(y): _f(v, 2) for y, v in me[k].groupby(me.index.year).mean().items()}
        for k in REGIMES
    }
    # P8: put leg's monthly net vs others
    pm = monthly(ctx.put_daily.loc[:CUTOFF])
    vix = ctx.fred["VIXCLS"].dropna().resample("ME").last()
    vix.index = vix.index.to_period("M")
    tr = trend_state(ctx, 126).resample("ME").last()
    tr.index = tr.index.to_period("M")
    frame = pd.DataFrame(
        {
            "put": pm,
            "book": monthly(ctx.book),
            "spy": monthly(ctx.ret["SPY"].dropna()),
            "minus_dvix": -vix.diff(),
            "trend126_level": tr.shift(1),
            "tlt": monthly(ctx.ret["TLT"].dropna()),
            "gld": monthly(ctx.ret["GLD"].dropna()),
        }
    ).dropna()
    out["P8"] = {
        k: _f(frame["put"].corr(frame[k]), 3) for k in frame.columns if k != "put"
    }
    return out


def figures(ctx, folder: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder.mkdir(exist_ok=True)
    col = {"fast": "#c0392b", "middle": "#e67e22", "slow": "#2c3e50"}
    # 1 catalogue
    fig, ax = plt.subplots(figsize=(10, 4.2))
    tr = ctx.spy_tr.loc[:CUTOFF]
    dd = tr / tr.cummax() - 1
    ax.fill_between(dd.index, dd.values, 0, color="#bbb", lw=0)
    for e in ctx.cat.itertuples():
        ax.axvspan(e.peak, e.trough, color=col[e.bucket], alpha=0.35, lw=0)
    for b, c in col.items():
        ax.plot(
            [],
            [],
            color=c,
            lw=8,
            alpha=0.5,
            label=f"{b} ({(ctx.cat['bucket'] == b).sum()})",
        )
    ax.set_title(
        "SPY drawdown from its high, episodes of -10% or worse by speed (peak to trough)"
    )
    ax.set_ylabel("drawdown")
    ax.legend(loc="lower left", frameon=False)
    fig.tight_layout()
    fig.savefig(folder / "crash_catalogue.png", dpi=120)
    plt.close(fig)
    # 2 latency vs length
    lat = latency_table(ctx)
    fig, ax = plt.subplots(figsize=(6.4, 5))
    for b, c in col.items():
        s = lat[lat["bucket"] == b]
        ax.scatter(s["sessions"], s["lag126"], color=c, label=b, s=40)
    m = max(lat["sessions"].max(), np.nanmax(lat["lag126"]))
    ax.plot([0, m], [0, m], color="#888", lw=1, ls="--")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("sessions from peak to trough")
    ax.set_ylabel("sessions until the 126-day trend turns negative")
    ax.set_title("Trend is in time below the line, late above it")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(folder / "trend_latency.png", dpi=120)
    plt.close(fig)
    # 3 put leg: cumulative net and premium vs VIX
    r = ok_rolls(ctx)
    r = r[r["expiry"] <= CUTOFF]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    axes[0].plot(r["expiry"], r["net_pct"].cumsum() * 100, color="#2c3e50")
    for e in ctx.cat.itertuples():
        if e.trough >= r["roll"].min():
            axes[0].axvspan(e.peak, e.trough, color=col[e.bucket], alpha=0.3, lw=0)
    axes[0].set_title("Monthly 95% ES put, cumulative net (% of notional)")
    axes[0].set_ylabel("% of the futures settle")
    axes[1].scatter(r["vix"], r["premium_pct"] * 100, s=12, color="#2c3e50")
    axes[1].set_xlabel("VIX at the roll")
    axes[1].set_ylabel("premium, % of the futures settle")
    axes[1].set_title("The put costs more when VIX is high")
    fig.tight_layout()
    fig.savefig(folder / "put_leg.png", dpi=120)
    plt.close(fig)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "panels":
    c = build_context()
    out = panels(c)
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(json.dumps(out, indent=1, default=str))
    figures(c, HERE / "figures")
    print(json.dumps(out, indent=1, default=str)[:3000])
