# 2026-12-11: written by researcher ml-lit-basis (goal G95) on the plan committed in 23ac3ae (goal G94) before any
# data run.
"""IDEA-086 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2, plus the points
the card must settle and the power read of plan §6.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-11_eda_trend_gate_6040
    PYTHONPATH=. python knowledge/studies/2026-12-11_eda_trend_gate_6040/checks.py panels   # P1/P4/P8 + figures
    PYTHONPATH=. python knowledge/studies/2026-12-11_eda_trend_gate_6040/checks.py look     # P7-1, only at power >= 0.20

Descriptive data stop at 2025-09-30 (DX42). The descriptive rows read gate levels and the sessions a gate turns,
never a return grouped by the gate; P7-1 is the only predictive row and runs through `run_look` (train only).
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
TRAIN_END = pd.Timestamp("2021-12-31")
WINDOW_START = pd.Timestamp("2003-08-01")
DATASETS = ("yfinance/bars/etf_us/1d", "fred/macro/global/native")
REGIMES = ("vol_spike", "bear_rebound", "rates_falling", "rates_rising")
COND = (
    ROOT / "alpha_research/research/conditions/cond_trend_gate_equity_rp/condition.yaml"
)
W = {"SPY": 0.60, "IEF": 0.40}
DEPTH = {"SPY": -0.10, "IEF": -0.05}
FAST, SLOW = 63, 126
CRISIS_Q = 0.10
BOND_LED_SHARE = 1 / 3
PRIOR_D, N_TRIALS, P_LINE, POWER_LINE = 0.35, 3, 0.067, 0.20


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


def catalogue(tr: pd.Series, depth: float) -> pd.DataFrame:
    """Episodes from a running all-time high to the first close at or above it; kept at depth <= `depth`."""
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


def build_gate() -> pd.DataFrame:
    """The conditioner of cond_trend_gate_equity_rp, unchanged, on SPY and IEF (plan §5)."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.condition import gate_frame, load_condition_spec
    from alpha_research.signals.spec import SignalInput

    spec = load_condition_spec(COND)
    b = load_bundle(
        [SignalInput(kind="etf_bars", ids=["SPY", "IEF"])],
        research_clock=CUTOFF,
        start="1993-01-01",
    )
    return gate_frame(spec.conditioner, b, ["SPY", "IEF"]).loc[:CUTOFF]


def build_context(clock=None):
    from alpha_research.quant_data import research

    used, _ = research.check_verified(list(DATASETS))
    panel = load_etf_panel(["SPY", "IEF", "SGOV", "BIL"], clock=str(CUTOFF.date()))
    ret = panel["ret"]
    fred = load_fred(["DTB3"], clock=str(CUTOFF.date()))
    reg = load_regimes(list(REGIMES), clock=str(CUTOFF.date()))
    cash = (fred["DTB3"].reindex(ret.index, method="ffill") / 100 / 252).fillna(0.0)
    book = book_daily(ret)
    cats = {
        t: catalogue((1 + ret[t].dropna()).cumprod(), DEPTH[t]) for t in ("SPY", "IEF")
    }
    gate = build_gate()
    return SimpleNamespace(
        used=used,
        ret=ret,
        fred=fred,
        reg=reg,
        cash=cash,
        book=book,
        cats=cats,
        gate=gate,
    )


# ----------------------------------------------------------------------------- helpers
def crisis_frame(ctx, start=WINDOW_START, end=CUTOFF) -> pd.DataFrame:
    mb = monthly(ctx.book.loc[start:end])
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


def in_episode(month: pd.Period, cat: pd.DataFrame) -> bool:
    return bool(
        ((cat["peak"] <= month.end_time) & (cat["trough"] >= month.start_time)).any()
    )


def latency(ctx, leg: str) -> pd.DataFrame:
    g = ctx.gate[leg].dropna()
    idx = g.index
    pos = {d: i for i, d in enumerate(idx)}
    rows = []
    for e in ctx.cats[leg].itertuples():
        if e.peak < idx[0]:
            continue
        after = g.loc[g.index > e.peak]
        off = after[after <= 0]
        flip = off.index[0] if len(off) else pd.NaT
        back = g.loc[g.index > e.trough]
        back = back[back > 0.5]
        rows.append(
            {
                "peak": e.peak,
                "trough": e.trough,
                "bucket": e.bucket,
                "sessions": e.sessions,
                "depth": e.depth,
                "lag": pos[flip] - pos[e.peak] if pd.notna(flip) else np.nan,
                "in_time": bool(pd.notna(flip) and flip < e.trough),
                "back": pos[back.index[0]] - pos[e.trough] if len(back) else np.nan,
                "gate_at_peak": float(g.asof(e.peak)),
                "gate_at_trough": float(g.asof(e.trough)),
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
    implication="The 60/40's crisis months are equity-led or bond-led",
    refuted_if="no bond-led month at all",
)
def who_crisis_cause(ctx):
    df = crisis_frame(ctx)
    early = df[df.index <= pd.Period("2021-12", "M")]
    late = df[df.index > pd.Period("2021-12", "M")]
    return Outcome(
        "refuted" if df["bond_led"].sum() == 0 else "holds",
        {
            "crisis_months": int(len(df)),
            "bond_led": int(df["bond_led"].sum()),
            "bond_led_to_2021": int(early["bond_led"].sum()),
            "months_to_2021": int(len(early)),
            "bond_led_from_2022": int(late["bond_led"].sum()),
            "months_from_2022": int(len(late)),
            "bond_led_months": [str(m) for m in df.index[df["bond_led"]]],
            "mean_book_equity_led": _f(df.loc[~df["bond_led"], "book"].mean()),
            "mean_book_bond_led": _f(df.loc[df["bond_led"], "book"].mean()),
        },
        "bond-led = the IEF leg lost and carried at least a third of the book's month",
    )


@eda_check(
    link="pressure",
    implication="Each leg's declines last longer than the gate's latency (most depth in episodes over 63 sessions)",
    refuted_if="under half of the depth in episodes over 63 sessions in both legs",
)
def pressure_leg_drawdowns(ctx):
    out, shares = {}, {}
    for leg, cat in ctx.cats.items():
        d = cat["depth"].abs()
        shares[leg] = float(d[cat["sessions"] > FAST].sum() / d.sum())
        out[leg] = {
            "episodes": int(len(cat)),
            "by_bucket": cat["bucket"].value_counts().to_dict(),
            "depth_share_over_63": _f(shares[leg], 3),
            "episodes_list": [
                {
                    "peak": str(e.peak.date()),
                    "trough": str(e.trough.date()),
                    "depth": _f(e.depth, 3),
                    "sessions": int(e.sessions),
                    "bucket": e.bucket,
                }
                for e in cat.itertuples()
            ],
        }
    if all(v < 0.5 for v in shares.values()):
        status = "refuted"
    elif all(v >= 0.5 for v in shares.values()):
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status, out, "SPY episodes <= -10% from 1993; IEF episodes <= -5% from 2002-07"
    )


@eda_check(
    link="trace",
    implication="Each crisis month sits inside a drawdown episode of the leg that lost",
    refuted_if="under 50% for either kind",
)
def trace_crisis_in_episodes(ctx):
    df = crisis_frame(ctx)
    eq = df[~df["bond_led"]]
    bd = df[df["bond_led"]]
    s_eq = (
        np.mean([in_episode(m, ctx.cats["SPY"]) for m in eq.index])
        if len(eq)
        else np.nan
    )
    s_bd = (
        np.mean([in_episode(m, ctx.cats["IEF"]) for m in bd.index])
        if len(bd)
        else np.nan
    )
    vals = [v for v in (s_eq, s_bd) if np.isfinite(v)]
    if any(v < 0.5 for v in vals):
        status = "refuted"
    elif all(v >= 0.7 for v in vals) and len(vals) == 2:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "equity_led_in_spy_episode": _f(s_eq, 3),
            "bond_led_in_ief_episode": _f(s_bd, 3),
            "equity_led": int(len(eq)),
            "bond_led": int(len(bd)),
            "equity_led_outside": [
                str(m) for m in eq.index if not in_episode(m, ctx.cats["SPY"])
            ],
        },
    )


@eda_check(
    link="trace",
    implication="Each gate is off before the trough in slow drawdowns and late in fast ones",
    refuted_if="before the trough in most of both buckets, or in few of either",
)
def trace_gate_latency(ctx):
    out, ok = {}, []
    for leg in ("SPY", "IEF"):
        lat = latency(ctx, leg)
        for b in ("fast", "middle", "slow"):
            s = lat[lat["bucket"] == b]
            out[f"{leg}_{b}_n"] = int(len(s))
            out[f"{leg}_{b}_in_time"] = _f(s["in_time"].mean(), 3) if len(s) else None
            out[f"{leg}_{b}_median_lag"] = _f(s["lag"].median(), 1) if len(s) else None
        sl, fa = out[f"{leg}_slow_in_time"], out[f"{leg}_fast_in_time"]
        if sl is None or fa is None:
            ok.append("undecided")
        elif sl > 0.5 and fa < 0.5:
            ok.append("holds")
        elif (sl > 0.5 and fa > 0.5) or (sl < 0.5 and fa < 0.5):
            ok.append("refuted")
        else:
            ok.append("undecided")
    out["by_leg"] = dict(zip(("SPY", "IEF"), ok))
    status = (
        "holds"
        if ok == ["holds", "holds"]
        else ("refuted" if "refuted" in ok else "undecided")
    )
    return Outcome(
        status, out, "off = gate 0; lag in sessions from the peak; no return read"
    )


@eda_check(
    link="trace",
    implication="The two gates are not off together most of the time",
    refuted_if="both at 0 over half of sessions",
)
def trace_gates_overlap(ctx):
    g = ctx.gate.dropna()
    both = ((g["SPY"] <= 0) & (g["IEF"] <= 0)).mean()
    one = ((g["SPY"] <= 0) ^ (g["IEF"] <= 0)).mean()
    status = "refuted" if both > 0.5 else ("holds" if both < 0.25 else "undecided")
    return Outcome(
        status,
        {
            "both_off": _f(both, 3),
            "one_off": _f(one, 3),
            "spy_off": _f((g["SPY"] <= 0).mean(), 3),
            "ief_off": _f((g["IEF"] <= 0).mean(), 3),
            "mean_gate_spy": _f(g["SPY"].mean(), 3),
            "mean_gate_ief": _f(g["IEF"].mean(), 3),
            "book_mean_exposure": _f(
                (W["SPY"] * g["SPY"] + W["IEF"] * g["IEF"]).mean(), 3
            ),
            "first_session": str(g.index[0].date()),
        },
    )


# ----------------------------------------------------------------------------- failure rows
@eda_check(
    link="failure:vol_spike",
    implication="A crash shorter than the lookbacks finds the equity gate still on",
    refuted_if="- (reported)",
)
def fail_vol_spike(ctx):
    lat = latency(ctx, "SPY")
    vs = ctx.reg["vol_spike"]
    lat["spike_at_trough"] = [float(vs.asof(t)) == 1 for t in lat["trough"]]
    f = lat[lat["bucket"] == "fast"]
    return Outcome(
        "holds" if len(f) and (f["gate_at_trough"] > 0).mean() > 0.5 else "undecided",
        {
            "fast_gate_at_trough_on_share": _f((f["gate_at_trough"] > 0).mean(), 3)
            if len(f)
            else None,
            "fast_gate_at_peak_mean": _f(f["gate_at_peak"].mean(), 3)
            if len(f)
            else None,
            "fast_gate_at_trough_mean": _f(f["gate_at_trough"].mean(), 3)
            if len(f)
            else None,
            "spike_at_trough_share": _f(lat["spike_at_trough"].mean(), 3),
        },
    )


@eda_check(
    link="failure:bear_rebound",
    implication="After a bear market the gate turns back in late",
    refuted_if="- (reported)",
)
def fail_bear_rebound(ctx):
    me = ctx.reg.loc[:CUTOFF].resample("ME").last()
    out = {"share_month_ends_bear_rebound": _f((me["bear_rebound"] == 1).mean(), 3)}
    for leg in ("SPY", "IEF"):
        lat = latency(ctx, leg)
        out[f"{leg}_median_sessions_trough_to_back"] = _f(lat["back"].median(), 1)
    return Outcome(
        "holds"
        if (out["SPY_median_sessions_trough_to_back"] or 0) > 21
        else "undecided",
        out,
    )


@eda_check(
    link="failure:rates_falling",
    implication="The bond gate has cut IEF at SPY peaks where IEF then rallied (the cushion is gone)",
    refuted_if="- (reported)",
)
def fail_rates_falling(ctx):
    g = ctx.gate["IEF"]
    rows = []
    for e in ctx.cats["SPY"].itertuples():
        if e.peak < g.dropna().index[0]:
            continue
        w = ctx.ret["IEF"].loc[e.peak + pd.Timedelta(days=1) : e.trough]
        rows.append(
            {
                "spy_peak": str(e.peak.date()),
                "bucket": e.bucket,
                "ief_gate_at_peak": _f(float(g.asof(e.peak)), 3),
                "ief_return_peak_to_trough": _f((1 + w).prod() - 1, 3),
            }
        )
    df = pd.DataFrame(rows)
    me = ctx.reg.loc[:CUTOFF].resample("ME").last()
    off = (df["ief_gate_at_peak"] <= 0).sum()
    return Outcome(
        "holds" if off > 0 else "refuted",
        {
            "spy_episodes": rows,
            "ief_gate_off_at_spy_peak": int(off),
            "share_month_ends_rates_falling": _f((me["rates_falling"] == 1).mean(), 3),
        },
        "gate state and IEF's return shown side by side per episode, not aggregated by gate state",
    )


@eda_check(
    link="failure:rates_rising",
    implication="Stocks and bonds fall together faster than either gate turns",
    refuted_if="- (reported)",
)
def fail_rates_rising(ctx):
    df = crisis_frame(ctx)
    rr = ctx.reg["rates_rising"].resample("ME").last()
    rr.index = rr.index.to_period("M")
    bd = df[df["bond_led"]]
    inside = [rr.get(m - 1, np.nan) == 1 for m in bd.index]
    lat = latency(ctx, "IEF")
    lat["rising"] = [
        float(ctx.reg["rates_rising"].asof(p)) == 1 if p >= ctx.reg.index[0] else False
        for p in lat["peak"]
    ]
    return Outcome(
        "undecided",
        {
            "bond_led_months": int(len(bd)),
            "bond_led_in_rates_rising_share": _f(np.mean(inside), 3)
            if len(inside)
            else None,
            "ief_episodes": [
                {
                    "peak": str(r.peak.date()),
                    "sessions": int(r.sessions),
                    "lag": _f(r.lag, 0),
                    "in_time": bool(r.in_time),
                }
                for r in lat.itertuples()
            ],
        },
    )


@eda_check(
    link="failure:choppy",
    implication="Choppy markets whipsaw the gate (not measurable directly; switch frequency)",
    refuted_if="- (reported)",
)
def fail_choppy(ctx):
    out = {}
    for leg in ("SPY", "IEF"):
        g = ctx.gate[leg].dropna()
        off = (g <= 0).astype(int)
        sw = off.diff().abs().fillna(0)
        per_year = sw.groupby(sw.index.year).sum()
        out[f"{leg}_switches_per_year_median"] = _f(per_year.median(), 1)
        out[f"{leg}_switches_per_year_max"] = _f(per_year.max(), 0)
    return Outcome("undecided", out, "a switch = the gate crossing into or out of 0")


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
            "gate_first": {
                c: str(ctx.gate[c].first_valid_index().date()) for c in ctx.gate.columns
            },
            "verified": [f"{v.dataset} {v.status}" for v in ctx.used]
            if isinstance(ctx.used, (list, tuple))
            else str(ctx.used),
        },
    )


@eda_check(
    link="failure:gate_audit",
    implication="The gate is the recorded one",
    refuted_if="- (reported, not matched)",
)
def gate_audit(ctx):
    g = ctx.gate.loc["2004-05-01":"2025-04-24"]
    dist = {}
    for c in g.columns:
        s = g[c].dropna()
        dist[c] = {
            "at_0": _f((s <= 0).mean(), 3),
            "at_1": _f((s >= 1).mean(), 3),
            "mean": _f(s.mean(), 3),
        }
    return Outcome("holds", {"recorded_mean_gate_equity_rp": 0.39, "this_card": dist})


@eda_check(
    link="failure:power_measured",
    implication="Pass probability at the measured count of crisis months",
    refuted_if="under 0.20",
)
def power_measured(ctx):
    df = crisis_frame(ctx)
    n, eps = len(df), episodes_of(df.index)

    def pw(k):
        tc = stats.t.isf(P_LINE / N_TRIALS, df=k - 1)
        return float(stats.nct.sf(tc, df=k - 1, nc=PRIOR_D * np.sqrt(k))), float(tc)

    p, tc = pw(n)
    pe, _ = pw(eps)
    return Outcome(
        "holds" if p >= POWER_LINE else "refuted",
        {
            "crisis_months": n,
            "episodes": eps,
            "t_crit": _f(tc, 3),
            "power_months": _f(p, 3),
            "power_if_episodes_were_the_sample": _f(pe, 3),
            "prior_d": PRIOR_D,
            "n_trials": N_TRIALS,
        },
        "upper reading: months in one episode are not independent",
    )


# ----------------------------------------------------------------------------- P7-1, panels, figures
def p7_look(ctx):
    from knowledge.shared.eda.predictive import Look, run_look

    look = Look(
        card="IDEA-086",
        look_id="P7-1",
        family="ts_momentum",
        evidence_tier="novel",
        horizon=21,
        question="time-series IC of IEF's trend gate with IEF's next 21-session excess return",
        scope="time_series",
    )
    ex = (
        (ctx.ret["IEF"] - ctx.cash.reindex(ctx.ret.index).fillna(0.0))
        .to_frame("IEF")
        .dropna()
    )
    g = ctx.gate[["IEF"]].dropna()
    month_ends = g.groupby(g.index.to_period("M")).tail(1).index
    return run_look(look, g.loc[month_ends], ex, plan_path=HERE / "eda_plan.md")


def panels(ctx) -> dict:
    g = ctx.gate.loc[:CUTOFF]
    me = ctx.reg.loc[:CUTOFF].resample("ME").last()
    sbc = load_regimes(["stock_bond_corr_positive"], clock=str(CUTOFF.date()))[
        "stock_bond_corr_positive"
    ]
    r = ctx.ret["SPY"].dropna()
    c = ctx.cash.reindex(r.index).fillna(0.0)
    t126 = (1 + r).rolling(126).apply(np.prod, raw=True) - (1 + c).rolling(126).apply(
        np.prod, raw=True
    )
    frame = pd.DataFrame(
        {"spy_gate": g["SPY"], "ief_gate": g["IEF"], "spy_t126": t126, "sbc": sbc}
    ).dropna()
    return {
        "P1": {
            c: {
                "share_0": _f((g[c].dropna() <= 0).mean(), 3),
                "share_1": _f((g[c].dropna() >= 1).mean(), 3),
                "first": str(g[c].first_valid_index().date()),
            }
            for c in g.columns
        },
        "P4": {
            k: {
                str(y): _f(v, 2) for y, v in me[k].groupby(me.index.year).mean().items()
            }
            for k in REGIMES
        },
        "P8": {
            "spy_gate_vs_ief_gate": _f(frame["spy_gate"].corr(frame["ief_gate"]), 3),
            "spy_gate_vs_spy_trend126": _f(
                frame["spy_gate"].corr(frame["spy_t126"]), 3
            ),
            "ief_gate_vs_stock_bond_corr_positive": _f(
                frame["ief_gate"].corr(frame["sbc"]), 3
            ),
        },
    }


def figures(ctx, folder: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder.mkdir(exist_ok=True)
    col = {"fast": "#c0392b", "middle": "#e67e22", "slow": "#2c3e50"}
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    for ax, leg in zip(axes, ("SPY", "IEF")):
        tr = (1 + ctx.ret[leg].dropna()).cumprod().loc[:CUTOFF]
        dd = tr / tr.cummax() - 1
        ax.fill_between(dd.index, dd.values, 0, color="#bbb", lw=0)
        for e in ctx.cats[leg].itertuples():
            ax.axvspan(e.peak, e.trough, color=col[e.bucket], alpha=0.3, lw=0)
        ax2 = ax.twinx()
        ax2.plot(ctx.gate[leg].loc[:CUTOFF], color="#1f77b4", lw=0.6)
        ax2.set_ylim(-0.05, 1.05)
        ax2.set_ylabel("gate")
        ax.set_ylabel(f"{leg} drawdown")
    axes[0].set_title(
        "Each leg's drawdown episodes (shaded by speed) and its own trend gate (blue)"
    )
    fig.tight_layout()
    fig.savefig(folder / "legs_and_gates.png", dpi=120)
    plt.close(fig)
    df = crisis_frame(ctx)
    fig, ax = plt.subplots(figsize=(10, 3.6))
    x = np.arange(len(df))
    ax.bar(x, df["spy_leg"] * 100, color="#2c3e50", label="SPY leg")
    ax.bar(
        x,
        df["ief_leg"] * 100,
        bottom=np.where(df["ief_leg"] < 0, df["spy_leg"].clip(upper=0) * 100, 0),
        color="#e67e22",
        label="IEF leg",
    )
    ax.set_xticks(x)
    ax.set_xticklabels([str(m) for m in df.index], rotation=90, fontsize=7)
    ax.set_ylabel("% of the book")
    ax.set_title("The 60/40's worst 10% of months, 2003-08 to 2025-09: which leg lost")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(folder / "crisis_months_by_leg.png", dpi=120)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, leg in zip(axes, ("SPY", "IEF")):
        lat = latency(ctx, leg)
        for b, c in col.items():
            s = lat[lat["bucket"] == b]
            ax.scatter(s["sessions"], s["lag"], color=c, label=b, s=40)
        m = max(
            lat["sessions"].max(),
            np.nanmax(lat["lag"]) if lat["lag"].notna().any() else 1,
        )
        ax.plot([1, m], [1, m], color="#888", lw=1, ls="--")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("sessions from peak to trough")
        ax.set_ylabel("sessions until the gate is 0")
        ax.set_title(f"{leg}: in time below the line")
        ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(folder / "gate_latency.png", dpi=120)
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
        print(json.dumps(out, indent=1, default=str)[:2500])
    elif sys.argv[1] == "look":
        print(json.dumps(p7_look(c), indent=1, default=str))
