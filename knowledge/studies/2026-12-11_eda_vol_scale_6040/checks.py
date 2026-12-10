# 2026-12-11: written by researcher ml-lit-basis (goal G97) on the plan committed in 9111342 (goal G96) before any
# data run.
"""IDEA-087 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2, plus the points
the card must settle and the power read of plan §6.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-11_eda_vol_scale_6040
    PYTHONPATH=. python knowledge/studies/2026-12-11_eda_vol_scale_6040/checks.py panels   # P1/P4/P8 + figures
    PYTHONPATH=. python knowledge/studies/2026-12-11_eda_vol_scale_6040/checks.py look     # P7-1, only at power >= 0.20

Descriptive data stop at 2025-09-30 (DX42). The descriptive rows read the scale's level, the sessions it turns and
realized volatility, never a return grouped by the scale; P7-1 is the only predictive row (`run_look`, train only).
The book, catalogue, crisis months and trend gate are the IDEA-086 EDA's, copied here unchanged (plan §5).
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
ROOT = HERE.parents[2]
CUTOFF = pd.Timestamp("2025-09-30")
WINDOW_START = pd.Timestamp("2003-08-01")
DATASETS = ("yfinance/bars/etf_us/1d", "fred/macro/global/native")
REGIMES = ("vol_spike", "bear_rebound", "low_vol", "stock_bond_corr_positive")
COND = (
    ROOT / "alpha_research/research/conditions/cond_trend_gate_equity_rp/condition.yaml"
)
W = {"SPY": 0.60, "IEF": 0.40}
FAST, SLOW = 63, 126
CRISIS_Q = 0.10
BOND_LED_SHARE = 1 / 3
RV_WINDOW, MED_MIN = 21, 252
PRIOR_D, PRIOR_D_COMBINED, N_TRIALS, P_LINE, POWER_LINE = 0.15, 0.10, 3, 0.067, 0.20


# ----------------------------------------------------------------------------- inputs (plan §5)
def book_daily(ret: pd.DataFrame) -> pd.Series:
    r = ret[["SPY", "IEF"]].dropna()
    out = []
    for _, g in r.groupby(r.index.to_period("M")):
        grow = (1 + g).cumprod()
        v = W["SPY"] * grow["SPY"] + W["IEF"] * grow["IEF"]
        out.append(v / v.shift(1).fillna(1.0) - 1)
    return pd.concat(out)


def monthly(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def catalogue(tr: pd.Series, depth: float = -0.10) -> pd.DataFrame:
    """The IDEA-086 SPY catalogue: all-time high to the first close at or above it, depth <= -10%."""
    tr = tr.dropna()
    rows, peak_d, peak_v, trough_d, trough_v, in_dd = (
        [],
        tr.index[0],
        tr.iloc[0],
        None,
        None,
        False,
    )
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
    cat = cat[cat["depth"] <= depth].reset_index(drop=True)
    pos = {d: i for i, d in enumerate(tr.index)}
    cat["sessions"] = [pos[t] - pos[p] for p, t in zip(cat["peak"], cat["trough"])]
    cat["bucket"] = np.where(
        cat["sessions"] <= FAST,
        "fast",
        np.where(cat["sessions"] <= SLOW, "middle", "slow"),
    )
    return cat.drop(columns=["peak_v", "trough_v"])


def realized(tr: pd.Series, window: int = RV_WINDOW) -> pd.Series:
    from alpha_research.signals.features.price import realized_vol

    return realized_vol(tr.to_frame("x"), window)["x"]


def scale_frames(tr: pd.Series):
    """Daily scale s = min(1, expanding median / rv) and the held weekly scale (plan §5)."""
    rv = realized(tr)
    target = rv.expanding(min_periods=MED_MIN).median()
    s = (target / rv).clip(upper=1.0).where(target.notna() & rv.notna())
    weeks = s.dropna()
    ends = weeks.groupby(weeks.index.to_period("W")).tail(1).index
    held = s.loc[ends].reindex(s.index).ffill().where(s.index >= ends[0])
    return rv, target, s, held, ends


def build_gate() -> pd.Series:
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.condition import gate_frame, load_condition_spec
    from alpha_research.signals.spec import SignalInput

    spec = load_condition_spec(COND)
    b = load_bundle(
        [SignalInput(kind="etf_bars", ids=["SPY", "IEF"])],
        research_clock=CUTOFF,
        start="1993-01-01",
    )
    return gate_frame(spec.conditioner, b, ["SPY", "IEF"]).loc[:CUTOFF, "SPY"]


def build_context(clock=None):
    from alpha_research.quant_data import research

    used, _ = research.check_verified(list(DATASETS))
    panel = load_etf_panel(["SPY", "IEF", "SGOV", "BIL"], clock=str(CUTOFF.date()))
    ret = panel["ret"]
    fred = load_fred(["DTB3", "VIXCLS"], clock=str(CUTOFF.date()))
    reg = load_regimes(list(REGIMES), clock=str(CUTOFF.date()))
    cash = (fred["DTB3"].reindex(ret.index, method="ffill") / 100 / 252).fillna(0.0)
    tr = (1 + ret["SPY"].dropna()).cumprod()
    rv, target, s, held, ends = scale_frames(tr)
    return SimpleNamespace(
        used=used,
        ret=ret,
        fred=fred,
        reg=reg,
        cash=cash,
        tr=tr,
        book=book_daily(ret),
        cat=catalogue(tr),
        rv=rv,
        target=target,
        s=s,
        held=held,
        ends=ends,
        gate=build_gate(),
    )


# ----------------------------------------------------------------------------- helpers
def crisis_frame(ctx) -> pd.DataFrame:
    mb = monthly(ctx.book.loc[WINDOW_START:CUTOFF])
    worst = mb[mb <= mb.quantile(CRISIS_Q)]
    ms, mi = monthly(ctx.ret["SPY"].dropna()), monthly(ctx.ret["IEF"].dropna())
    df = pd.DataFrame({"book": worst})
    df["spy_leg"] = W["SPY"] * ms.reindex(df.index)
    df["ief_leg"] = W["IEF"] * mi.reindex(df.index)
    df["bond_led"] = (df["ief_leg"] < 0) & (
        df["ief_leg"] / df["book"] >= BOND_LED_SHARE
    )
    return df


def episodes_of(months) -> int:
    ords = sorted(m.year * 12 + m.month for m in months)
    return 0 if not ords else 1 + sum(b - a > 2 for a, b in zip(ords, ords[1:]))


def first_after(series: pd.Series, start, cond) -> pd.Timestamp:
    x = series.loc[series.index > start].dropna()
    hit = x[cond(x)]
    return hit.index[0] if len(hit) else pd.NaT


def timing(ctx) -> pd.DataFrame:
    """Per SPY episode: when the held scale first reaches <= 0.5 and when the trend gate first reaches 0."""
    idx = ctx.tr.index
    pos = {d: i for i, d in enumerate(idx)}
    rows = []
    for e in ctx.cat.itertuples():
        if e.peak < ctx.held.first_valid_index():
            continue
        s_hit = first_after(ctx.held, e.peak, lambda x: x <= 0.5)
        g_hit = first_after(ctx.gate, e.peak, lambda x: x <= 0)
        s_back = first_after(ctx.held, e.trough, lambda x: x >= 0.9)
        g_back = first_after(ctx.gate, e.trough, lambda x: x > 0.5)
        lag = lambda h, ref: pos[h] - pos[ref] if pd.notna(h) else np.nan  # noqa: E731
        rows.append(
            {
                "peak": e.peak,
                "trough": e.trough,
                "bucket": e.bucket,
                "sessions": int(e.sessions),
                "depth": float(e.depth),
                "scale_lag": lag(s_hit, e.peak),
                "scale_in_time": bool(pd.notna(s_hit) and s_hit < e.trough),
                "gate_lag": lag(g_hit, e.peak),
                "gate_in_time": bool(pd.notna(g_hit) and g_hit < e.trough),
                "scale_at_peak": float(ctx.held.asof(e.peak)),
                "scale_at_trough": float(ctx.held.asof(e.trough)),
                "gate_at_trough": float(ctx.gate.asof(e.trough)),
                "scale_back": lag(s_back, e.trough),
                "gate_back": lag(g_back, e.trough),
            }
        )
    t = pd.DataFrame(rows)
    t["combined_at_trough"] = t["scale_at_trough"] * t["gate_at_trough"]
    return t


def weekly(ctx) -> pd.Series:
    return ctx.s.loc[ctx.ends].loc[:CUTOFF].dropna()


def _f(x, n=4):
    return (
        None
        if x is None or (isinstance(x, float) and not np.isfinite(x))
        else round(float(x), n)
    )


def _by_bucket(t: pd.DataFrame, col: str, how="mean", n=3):
    out = {}
    for b in ("fast", "middle", "slow"):
        s = t.loc[t["bucket"] == b, col]
        out[b] = _f(getattr(s, how)(), n) if len(s) else None
    return out


# ----------------------------------------------------------------------------- chain rows (plan §2)
@eda_check(
    link="who",
    implication="The scale can reach the book's crisis months: most are equity-led",
    refuted_if="under half equity-led",
)
def who_equity_led(ctx):
    df = crisis_frame(ctx)
    share = float((~df["bond_led"]).mean())
    return Outcome(
        "holds" if share >= 2 / 3 else ("refuted" if share < 0.5 else "undecided"),
        {
            "crisis_months": int(len(df)),
            "episodes": episodes_of(df.index),
            "equity_led": int((~df["bond_led"]).sum()),
            "equity_led_share": _f(share, 3),
            "bond_led_months": [str(m) for m in df.index[df["bond_led"]]],
        },
        "lead leg by leg, as in the IDEA-086 EDA",
    )


@eda_check(
    link="pressure",
    implication="Last month's SPY volatility forecasts next month's",
    refuted_if="rank corr < 0.3",
)
def pressure_vol_clusters(ctx):
    r = np.log(ctx.tr).diff()
    fwd = r[::-1].rolling(RV_WINDOW, min_periods=RV_WINDOW).std()[::-1].shift(
        -1
    ) * np.sqrt(252)
    me = ctx.rv.loc[:CUTOFF].dropna()
    me = me.groupby(me.index.to_period("M")).tail(1).index
    d = pd.DataFrame(
        {"rv": ctx.rv.loc[me], "fwd_rv": fwd.loc[me], "gate": ctx.gate.reindex(me)}
    ).dropna()
    rho = d["rv"].corr(d["fwd_rv"], method="spearman")
    rho_g = d["gate"].corr(d["fwd_rv"], method="spearman")
    return Outcome(
        "holds" if rho >= 0.5 else ("refuted" if rho < 0.3 else "undecided"),
        {
            "rank_corr_rv_next_rv": _f(rho, 3),
            "rank_corr_trend_gate_next_rv": _f(rho_g, 3),
            "month_ends": int(len(d)),
        },
        "volatility only; the next month's realized vol is a variance forecast target, not a return",
    )


@eda_check(
    link="trace",
    implication="In fast crashes the scale falls only near or after the trough (IDEA-009's claim)",
    refuted_if="the scale is <= 0.5 before the trough in most fast crashes",
)
def trace_scale_latency(ctx):
    t = timing(ctx)
    fast = t[t["bucket"] == "fast"]
    slow = t[t["bucket"] == "slow"]
    f_in, s_in = fast["scale_in_time"].mean(), slow["scale_in_time"].mean()
    if f_in > 0.5:
        status = "refuted"
    elif f_in < 0.5 and s_in > 0.5:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "in_time": _by_bucket(t, "scale_in_time"),
            "n": t["bucket"].value_counts().to_dict(),
            "median_lag": _by_bucket(t, "scale_lag", "median", 1),
            "scale_at_peak_mean": _by_bucket(t, "scale_at_peak"),
            "scale_at_trough_mean": _by_bucket(t, "scale_at_trough"),
            "episodes": [
                {
                    "peak": str(r.peak.date()),
                    "bucket": r.bucket,
                    "sessions": r.sessions,
                    "scale_lag": _f(r.scale_lag, 0),
                    "scale_in_time": r.scale_in_time,
                    "scale_at_trough": _f(r.scale_at_trough, 2),
                }
                for r in t.itertuples()
            ],
        },
        "held weekly scale <= 0.5; lag in sessions from the peak; no return read. 'in most' = more than half",
    )


@eda_check(
    link="trace",
    implication="The scale moves before the trend gate in fast crashes",
    refuted_if="the gate is first, or the two tie, in most fast crashes",
)
def trace_scale_vs_gate(ctx):
    t = timing(ctx)
    big = 10**6
    t["scale_first"] = t["scale_lag"].fillna(big) < t["gate_lag"].fillna(big)
    fast = t[t["bucket"] == "fast"]
    share = float(fast["scale_first"].mean())
    return Outcome(
        "holds" if share > 0.5 else "refuted",
        {
            "fast_scale_first_share": _f(share, 3),
            "fast_n": int(len(fast)),
            "all_scale_first_share": _f(t["scale_first"].mean(), 3),
            "episodes": [
                {
                    "peak": str(r.peak.date()),
                    "bucket": r.bucket,
                    "scale_lag": _f(r.scale_lag, 0),
                    "gate_lag": _f(r.gate_lag, 0),
                    "gate_at_trough": _f(r.gate_at_trough, 2),
                    "scale_at_trough": _f(r.scale_at_trough, 2),
                    "combined_at_trough": _f(r.combined_at_trough, 2),
                }
                for r in t.itertuples()
            ],
        },
        "a side that never reaches its line inside the window counts as last",
    )


@eda_check(
    link="trace",
    implication="In normal times the cap binds often and the scale trades little",
    refuted_if="cap binds < 25% of weeks",
)
def trace_normal_cost(ctx):
    w = weekly(ctx)
    crisis = crisis_frame(ctx).index
    normal = w[~w.index.to_period("M").isin(crisis)]
    turn = (W["SPY"] * w).diff().abs()
    at_cap = float((normal >= 1).mean())
    return Outcome(
        "holds" if at_cap >= 0.5 else ("refuted" if at_cap < 0.25 else "undecided"),
        {
            "weeks": int(len(w)),
            "cap_share_normal": _f(at_cap, 3),
            "cap_share_all": _f((w >= 1).mean(), 3),
            "below_half_share_all": _f((w < 0.5).mean(), 3),
            "mean_scale_all": _f(w.mean(), 3),
            "mean_scale_normal": _f(normal.mean(), 3),
            "weekly_turnover_spy_weight_mean": _f(turn.mean(), 4),
            "annual_turnover_spy_weight": _f(turn.mean() * 52, 3),
        },
        "turnover = mean absolute weekly change of the SPY weight (0.6 x scale), one-way",
    )


# ----------------------------------------------------------------------------- failure rows
@eda_check(
    link="failure:vol_spike",
    implication="A crash that starts from calm finds the scale at 1 at the peak",
    refuted_if="- (reported)",
)
def fail_vol_spike(ctx):
    t = timing(ctx)
    fast = t[t["bucket"] == "fast"]
    me = ctx.reg.loc[:CUTOFF].resample("ME").last()
    share = float((fast["scale_at_peak"] >= 1).mean())
    return Outcome(
        "holds" if share > 0.5 else "undecided",
        {
            "fast_scale_at_peak_is_1_share": _f(share, 3),
            "all_scale_at_peak_is_1_share": _f((t["scale_at_peak"] >= 1).mean(), 3),
            "share_month_ends_vol_spike": _f((me["vol_spike"] == 1).mean(), 3),
        },
    )


@eda_check(
    link="failure:bear_rebound",
    implication="A sharp rebound while volatility is high keeps the rule out",
    refuted_if="- (reported)",
)
def fail_bear_rebound(ctx):
    t = timing(ctx)
    me = ctx.reg.loc[:CUTOFF].resample("ME").last()
    return Outcome(
        "holds" if (t["scale_back"].median() or 0) > 21 else "undecided",
        {
            "median_sessions_trough_to_scale_0_9": _f(t["scale_back"].median(), 1),
            "median_sessions_trough_to_gate_0_5": _f(t["gate_back"].median(), 1),
            "by_bucket_scale_back": _by_bucket(t, "scale_back", "median", 1),
            "share_month_ends_bear_rebound": _f((me["bear_rebound"] == 1).mean(), 3),
        },
    )


@eda_check(
    link="failure:low_vol",
    implication="In calm markets the cap binds and the rule only adds turnover",
    refuted_if="- (reported)",
)
def fail_low_vol(ctx):
    w = weekly(ctx)
    lv = ctx.reg["low_vol"].reindex(w.index, method="ffill") == 1
    turn = (W["SPY"] * w).diff().abs()
    return Outcome(
        "holds" if (w[lv] >= 1).mean() > 0.8 else "undecided",
        {
            "weeks_in_low_vol": int(lv.sum()),
            "cap_share_in_low_vol": _f((w[lv] >= 1).mean(), 3),
            "cap_share_outside": _f((w[~lv] >= 1).mean(), 3),
            "turnover_in_low_vol": _f(turn[lv].mean(), 4),
            "turnover_outside": _f(turn[~lv].mean(), 4),
        },
    )


@eda_check(
    link="failure:stock_bond_corr_positive",
    implication="Bond-led months are out of the rule's reach",
    refuted_if="- (reported)",
)
def fail_stock_bond_corr(ctx):
    df = crisis_frame(ctx)
    bd = df[df["bond_led"]]
    sb = ctx.reg["stock_bond_corr_positive"].resample("ME").last()
    sb.index = sb.index.to_period("M")
    inside = [sb.get(m - 1, np.nan) == 1 for m in bd.index]
    starts = [float(ctx.held.asof((m - 1).end_time)) for m in bd.index]
    return Outcome(
        "holds" if len(bd) and np.mean(inside) > 0.5 else "undecided",
        {
            "bond_led_months": [str(m) for m in bd.index],
            "inside_share": _f(np.mean(inside), 3) if inside else None,
            "scale_at_start": [_f(x, 2) for x in starts],
        },
        "the scale's level only; scaling the SPY leg does not touch the IEF leg's loss",
    )


@eda_check(
    link="failure:crowding",
    implication="Crowded vol-target selling (not measurable: no flow series in the lake)",
    refuted_if="- (reported)",
)
def fail_crowding(ctx):
    return Outcome(
        "undecided",
        {"measured": False},
        "no vol-target flow series in the lake; named as a gap",
    )


# ----------------------------------------------------------------------------- points to settle
@eda_check(
    link="failure:coverage",
    implication="The inputs cover the window",
    refuted_if="- (reported)",
)
def coverage(ctx):
    return Outcome(
        "holds",
        {
            "etf_first": {
                t: str(ctx.ret[t].first_valid_index().date()) for t in ctx.ret.columns
            },
            "dtb3_first": str(ctx.fred["DTB3"].first_valid_index().date()),
            "scale_first": str(ctx.s.first_valid_index().date()),
            "held_first": str(ctx.held.first_valid_index().date()),
            "gate_first": str(ctx.gate.first_valid_index().date()),
            "verified": [f"{v.dataset} {v.status}" for v in ctx.used]
            if isinstance(ctx.used, (list, tuple))
            else str(ctx.used),
        },
    )


@eda_check(
    link="failure:scale_audit",
    implication="The scale is the one the card fixes",
    refuted_if="- (reported)",
)
def scale_audit(ctx):
    s = ctx.s.loc[:CUTOFF].dropna()
    w = weekly(ctx)
    tg = ctx.target.dropna()
    return Outcome(
        "holds",
        {
            "daily_mean": _f(s.mean(), 3),
            "daily_at_cap": _f((s >= 1).mean(), 3),
            "daily_quantiles": {
                str(q): _f(s.quantile(q), 3) for q in (0.05, 0.25, 0.5)
            },
            "weekly_mean": _f(w.mean(), 3),
            "target_first": [str(tg.index[0].date()), _f(tg.iloc[0], 4)],
            "target_at_cutoff": _f(tg.loc[:CUTOFF].iloc[-1], 4),
            "rv_max": _f(ctx.rv.loc[:CUTOFF].max(), 3),
            "scale_min": _f(s.min(), 3),
        },
    )


@eda_check(
    link="failure:power_measured",
    implication="Pass probability at the unit of analysis (crisis months)",
    refuted_if="under 0.20",
)
def power_measured(ctx):
    df = crisis_frame(ctx)
    n, eps = len(df), episodes_of(df.index)

    def pw(k, d):
        tc = stats.t.isf(P_LINE / N_TRIALS, df=k - 1)
        return float(stats.nct.sf(tc, df=k - 1, nc=d * np.sqrt(k))), float(tc)

    p, tc = pw(n, PRIOR_D)
    return Outcome(
        "holds" if p >= POWER_LINE else "refuted",
        {
            "crisis_months": n,
            "episodes": eps,
            "t_crit": _f(tc, 3),
            "power_months": _f(p, 3),
            "power_episodes": _f(pw(eps, PRIOR_D)[0], 3),
            "power_combined_months": _f(pw(n, PRIOR_D_COMBINED)[0], 3),
            "power_six_fast_crashes": _f(pw(6, PRIOR_D)[0], 3),
            "prior_d": PRIOR_D,
            "n_trials": N_TRIALS,
        },
        "upper reading: months in one episode are not independent",
    )


# ----------------------------------------------------------------------------- P7-1, panels, figures
def p7_look(ctx):
    from knowledge.shared.eda.predictive import Look, run_look

    look = Look(
        card="IDEA-087",
        look_id="P7-1",
        family="defensive_vol",
        evidence_tier="novel",
        horizon=21,
        question="time-series slope and IC of SPY's held vol scale at month-ends with SPY's next 21-session excess return",
        scope="time_series",
    )
    ex = (
        (ctx.ret["SPY"] - ctx.cash.reindex(ctx.ret.index).fillna(0.0))
        .to_frame("SPY")
        .dropna()
    )
    h = ctx.held.dropna()
    me = h.groupby(h.index.to_period("M")).tail(1).index
    return run_look(look, h.loc[me].to_frame("SPY"), ex, plan_path=HERE / "eda_plan.md")


def panels(ctx) -> dict:
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.library.stress import rv_stress
    from alpha_research.signals.library.vol_memory import vol_blend_ratio
    from alpha_research.signals.spec import SignalInput

    b = load_bundle(
        [SignalInput(kind="etf_bars", ids=["SPY"])],
        research_clock=CUTOFF,
        start="1993-01-01",
    )
    rvs = rv_stress(b, {"symbol": "SPY", "window": 21, "q": 0.975, "min_periods": 252})[
        "RV_STRESS"
    ]
    vbr = vol_blend_ratio(
        b,
        {
            "window": 21,
            "span": 10,
            "slow_days": 120,
            "min_periods": 30,
            "panel": ["SPY"],
        },
    )["SPY"]
    w = weekly(ctx)
    frame = (
        pd.DataFrame(
            {
                "scale": ctx.s,
                "gate": ctx.gate,
                "rv_stress": rvs,
                "vol_blend_ratio": vbr,
                "vix": ctx.fred["VIXCLS"].reindex(ctx.s.index, method="ffill"),
            }
        )
        .loc[:CUTOFF]
        .dropna()
    )
    me = ctx.reg.loc[:CUTOFF].resample("ME").last()
    return {
        "P1": {
            "weekly_scale_mean": _f(w.mean(), 3),
            "weekly_at_cap": _f((w >= 1).mean(), 3),
            "weekly_below_half": _f((w < 0.5).mean(), 3),
            "scale_by_year_mean": {
                str(y): _f(v, 2) for y, v in w.groupby(w.index.year).mean().items()
            },
        },
        "P4": {
            k: {
                str(y): _f(v, 2) for y, v in me[k].groupby(me.index.year).mean().items()
            }
            for k in REGIMES
        },
        "P8": {
            f"scale_vs_{c}": _f(frame["scale"].corr(frame[c], method="spearman"), 3)
            for c in ("gate", "rv_stress", "vol_blend_ratio", "vix")
        },
    }


def figures(ctx, folder: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder.mkdir(exist_ok=True)
    col = {"fast": "#c0392b", "middle": "#e67e22", "slow": "#2c3e50"}
    t = timing(ctx)
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    tr = ctx.tr.loc[:CUTOFF]
    dd = tr / tr.cummax() - 1
    axes[0].fill_between(dd.index, dd.values, 0, color="#bbb", lw=0)
    for e in ctx.cat.itertuples():
        axes[0].axvspan(e.peak, e.trough, color=col[e.bucket], alpha=0.3, lw=0)
    axes[0].set_ylabel("SPY drawdown")
    axes[0].set_title(
        "SPY drawdowns (shaded by speed); held vol scale (blue) and trend gate (grey)"
    )
    axes[1].plot(ctx.held.loc[:CUTOFF], color="#1f77b4", lw=0.7, label="held vol scale")
    axes[1].plot(
        ctx.gate.loc[:CUTOFF], color="#888", lw=0.5, label="trend gate (IDEA-086)"
    )
    axes[1].set_ylim(-0.05, 1.05)
    axes[1].legend(frameon=False, loc="lower left")
    fig.tight_layout()
    fig.savefig(folder / "scale_and_gate.png", dpi=120)
    plt.close(fig)
    fig, axes = plt.subplots(1, len(t), figsize=(2.1 * len(t), 3.2), sharey=True)
    for ax, r in zip(np.atleast_1d(axes), t.itertuples()):
        lo, hi = r.peak - pd.Timedelta(days=20), r.trough + pd.Timedelta(days=40)
        ax.plot(ctx.held.loc[lo:hi], color="#1f77b4", lw=1)
        ax.plot(ctx.gate.loc[lo:hi], color="#888", lw=1)
        ax.axvline(r.peak, color="#2ca02c", lw=0.8)
        ax.axvline(r.trough, color=col[r.bucket], lw=0.8)
        ax.set_title(f"{r.peak:%Y-%m} {r.bucket}", fontsize=8)
        ax.tick_params(labelsize=6, labelrotation=60)
    np.atleast_1d(axes)[0].set_ylabel("scale (blue), gate (grey)")
    fig.suptitle("Each SPY crash: peak (green) to trough (red/orange/dark)", fontsize=9)
    fig.tight_layout()
    fig.savefig(folder / "crash_by_crash.png", dpi=120)
    plt.close(fig)


if __name__ == "__main__" and len(sys.argv) > 1:
    c = build_context()
    if sys.argv[1] == "panels":
        out = panels(c)
        (HERE / "data").mkdir(exist_ok=True)
        (HERE / "data" / "panels.json").write_text(
            json.dumps(out, indent=1, default=str)
        )
        figures(c, HERE / "figures")
        print(json.dumps(out, indent=1, default=str)[:3000])
    elif sys.argv[1] == "look":
        print(json.dumps(p7_look(c), indent=1, default=str))
