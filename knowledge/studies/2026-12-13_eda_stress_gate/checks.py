# 2026-12-13: written by researcher etf-pairs-rv (goal G118) on the plan committed in a2e5ed21 before any data run.
"""IDEA-089 EDA: the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2, plus the points the
card must settle and the power read of plan §6. Definitions are those of plan §5.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-13_eda_stress_gate
    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_stress_gate/checks.py panels   # P1/P3/P4/P8 → data/panels.json

Descriptive rows read the gate's state, volume, volatility, ranges and the book's saved weights; the only returns they
read are those before a gate-on row. Returns after a gate-on row are read in the three counted looks only
(`run_look`, training period, DX52), each run once and read back from p7_looks.json afterwards.

The saved stages of the recorded base-book run are read from the main checkout (git-ignored):
``<DATA_LAKE_ROOT>/../data/backtest_runs/d8cba4eb``.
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
from knowledge.shared.eda.data import (
    cut,
    load_etf_panel,
    load_fred,
    load_regimes,
    train_end,
)
from knowledge.shared.eda.predictive import (
    LOOKS_FILE,
    Look,
    declared_looks,
    forward_returns,
    run_look,
    statistic,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PLAN = HERE / "eda_plan.md"
CARD, FAMILY, TIER = "IDEA-089", "defensive_vol", "novel"
DATASETS = ("yfinance/bars/etf_us/1d", "fred/macro/global/native")
GATED = ["LQD", "HYG", "EMB", "TIP"]
SHOWN = GATED + ["TLT", "GLD"]
UNIVERSE = SHOWN + ["SPY", "IEF"]
CUTOFF = pd.Timestamp("2025-09-30")
TRAIN = train_end()
ENTRY, EXIT = 2, 5
DISCOVERY = pd.Timestamp(
    "2020-02-24"
)  # first inverted close of the discovery episode (plan §4)
GFC = (pd.Timestamp("2008-09-15"), pd.Timestamp("2008-10-31"))  # partly known (plan §7)
WHIPSAW = 10
BOOK_RUN = "d8cba4eb"
TREND_SPEC = (
    ROOT / "alpha_research/research/conditions/cond_trend_gate_equity_rp/condition.yaml"
)
REGIMES = ["rates_rising", "vol_spike", "qe_expanding"]
COST_BP = 2.0  # one way, per ETF: the floor of screen rule set 3 (measured costs are below it)
P_LINE, POWER_LINE, PRIOR_D, PRIOR_SD = 0.067, 0.20, 0.20, 0.12
CRISIS_Q = 0.10


# --------------------------------------------------------------------------------- the gate (plan §5)
def visible(
    fred: pd.DataFrame, calendar: pd.DatetimeIndex, ids: list[str]
) -> pd.DataFrame:
    """The last value published on or before each session.

    The union keeps a Friday close, whose availability date is a Saturday; reindexing to the calendar first would
    drop it and show Thursday's close on Monday."""
    f = fred[ids]
    return f.reindex(f.index.union(calendar)).ffill().reindex(calendar)


def gate_state(curve: pd.DataFrame, entry: int = ENTRY, exit_: int = EXIT) -> pd.Series:
    """True while the sleeves are in cash. ``curve`` holds the visible VIXCLS and VXVCLS closes."""
    up = (curve["VIXCLS"] > curve["VXVCLS"]).to_numpy()
    down = (curve["VIXCLS"] < curve["VXVCLS"]).to_numpy()
    out = np.zeros(len(curve), bool)
    state, n_up, n_down = False, 0, 0
    for i in range(len(curve)):
        n_up = n_up + 1 if up[i] else 0
        n_down = n_down + 1 if down[i] else 0
        if not state and n_up >= entry:
            state = True
        elif state and n_down >= exit_:
            state = False
        out[i] = state
    return pd.Series(out, index=curve.index)


def spells(out: pd.Series) -> pd.DataFrame:
    """One row per episode: gate-on row, re-entry row (NaT while open), sessions out."""
    pos = np.flatnonzero(out.to_numpy())
    rows = []
    if len(pos):
        for block in np.split(pos, np.flatnonzero(np.diff(pos) > 1) + 1):
            end = block[-1] + 1
            rows.append(
                {
                    "on": out.index[block[0]],
                    "off": out.index[end] if end < len(out) else pd.NaT,
                    "sessions": int(len(block)),
                }
            )
    return pd.DataFrame(rows, columns=["on", "off", "sessions"])


# --------------------------------------------------------------------------------- inputs
def runs_dir() -> Path:
    from alpha_research.quant_data.qconfig import QuantDataSettings

    return QuantDataSettings.from_env().data_lake_root.parent / "data" / "backtest_runs"


def load_book() -> SimpleNamespace:
    """The recorded base book's saved weights, prices and net returns (run d8cba4eb)."""
    st = runs_dir() / BOOK_RUN / "stages"
    w = pd.read_parquet(st / "05_portfolio" / "effective_weights.parquet")
    px = pd.read_parquet(st / "01_data" / "prices.parquet")
    op = pd.read_parquet(st / "01_data" / "opens.parquet")
    rf = pd.read_parquet(st / "01_data" / "rf_daily.parquet")["rf"]
    net = pd.read_parquet(st / "05_portfolio" / "vectorized_returns.parquet")["net"]
    night = (op / px.shift(1) - 1).reindex(w.index)
    day = (px / op - 1).reindex(w.index)
    held = w.shift(1)
    contrib = (
        held[GATED] * night[GATED]
        + w[GATED] * day[GATED]
        - held[GATED].mul(rf.reindex(w.index), axis=0)
    )
    return SimpleNamespace(
        weights=w, rf=rf, net=net, contrib=contrib.sum(axis=1, min_count=4)
    )


def trend_gate(clock: pd.Timestamp) -> pd.DataFrame:
    """The base book's trend gate on the four ETFs (the conditioner of cond_trend_gate_equity_rp, unchanged)."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.condition import gate_frame, load_condition_spec
    from alpha_research.signals.spec import SignalInput

    b = load_bundle(
        [SignalInput(kind="etf_bars", ids=GATED)],
        research_clock=clock,
        start="2002-01-01",
    )
    return gate_frame(load_condition_spec(TREND_SPEC).conditioner, b, GATED)


def rv_stress_state(clock: pd.Timestamp) -> pd.Series:
    """The recorded realised-volatility stress ratio on SPY (> 1 = stressed)."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.library.stress import rv_stress
    from alpha_research.signals.spec import SignalInput

    b = load_bundle(
        [SignalInput(kind="etf_bars", ids=["SPY"])],
        research_clock=clock,
        start="1993-01-01",
    )
    return rv_stress(
        b, {"symbol": "SPY", "window": 21, "q": 0.975, "min_periods": 252}
    )["RV_STRESS"]


def build_context(clock=None) -> SimpleNamespace:
    from alpha_research.quant_data import research

    used, _ = research.check_verified(list(DATASETS))
    panel = load_etf_panel(UNIVERSE, clock=str(CUTOFF.date()), start="2002-01-01")
    fred = load_fred(
        ["VIXCLS", "VXVCLS", "DTB3"], clock=str(CUTOFF.date()), start="2002-01-01"
    )
    reg = load_regimes(REGIMES, clock=str(CUTOFF.date()), start="2002-01-01")
    cal = panel["ret"]["SPY"].dropna().index
    panel = {k: v.reindex(cal) for k, v in panel.items()}
    macro = visible(fred, cal, ["VIXCLS", "VXVCLS", "DTB3"])
    start = max(
        panel["ret"]["EMB"].first_valid_index(),
        macro[["VIXCLS", "VXVCLS"]].dropna().index[0],
    )
    win = cal[cal >= start]
    cash = macro["DTB3"] / 100 / 252
    ex = panel["ret"].sub(cash, axis=0)
    out = gate_state(macro[["VIXCLS", "VXVCLS"]].loc[win])
    ctx = SimpleNamespace(
        used=used,
        panel=panel,
        fred=fred,
        reg=reg.reindex(cal),
        cal=cal,
        win=win,
        macro=macro,
        cash=cash,
        ex=ex,
        comp=ex[GATED].mean(axis=1, skipna=False).loc[win],
        out=out,
        sp=spells(out),
        book=load_book(),
        trend=trend_gate(CUTOFF),
        rvs=rv_stress_state(CUTOFF),
    )
    ctx.pos = {d: i for i, d in enumerate(win)}
    return ctx


# --------------------------------------------------------------------------------- helpers
def _f(x, n=4):
    if x is None or pd.isna(x) or not np.isfinite(float(x)):
        return None
    return round(float(x), n)


def vix_visible(ctx) -> pd.Series:
    return ctx.macro["VIXCLS"].loc[ctx.win]


def episode_frame(ctx) -> pd.DataFrame:
    """Signal-side facts of each episode (no return after the gate-on row).

    VIX and realised-volatility facts are read from the row that shows the first inverted close to the re-entry row.
    Lags are in sessions from the gate-on row; below zero = earlier than the gate."""
    v = vix_visible(ctx)
    rv = ctx.rvs.reindex(ctx.win)
    tg = ctx.trend.mean(axis=1).reindex(ctx.win)
    book_w = ctx.book.weights[GATED].sum(axis=1)
    lvl = (
        1 + ctx.panel["ret"][GATED].mean(axis=1, skipna=False).loc[ctx.win]
    ).cumprod()
    spy = (1 + ctx.panel["ret"]["SPY"].loc[ctx.win]).cumprod()
    rows = []
    for e in ctx.sp.itertuples():
        i = ctx.pos[e.on]
        j = ctx.pos[e.off] if pd.notna(e.off) else len(ctx.win) - 1
        lo, back = max(0, i - (ENTRY - 1)), max(0, i - 21)
        seg = v.iloc[lo : j + 1]
        peak = int(lo + np.argmax(seg.to_numpy()))

        def lag(flag: pd.Series) -> float:
            hit = np.flatnonzero(flag.iloc[lo : j + 1].fillna(False).to_numpy())
            return float(lo + hit[0] - i) if len(hit) else np.nan

        before = lvl.iloc[back:i]
        before_spy = spy.iloc[back:i]
        rows.append(
            {
                "on": e.on,
                "off": e.off,
                "sessions": e.sessions,
                "vix_max": float(seg.max()),
                "vix_peak_lag": peak - i,
                "peak_to_off": j - peak,
                "vix30_lag": lag(v > 30),
                "rv_lag": lag(rv > 1),
                "trend_level": float(tg.iloc[i]),
                "book_weight": float(book_w.get(e.on, np.nan)),
                "comp_before": float(lvl.iloc[i] / before.max() - 1)
                if len(before)
                else np.nan,
                "spy_before": float(spy.iloc[i] / before_spy.max() - 1)
                if len(before_spy)
                else np.nan,
            }
        )
    return pd.DataFrame(rows)


def volume_ratio(ctx) -> pd.Series:
    """Mean dollar volume of sessions t..t+9 over the median of the 63 before t, median over the four ETFs."""
    dv = (ctx.panel["close"] * ctx.panel["volume"])[GATED]
    ahead = dv[::-1].rolling(10, min_periods=10).mean()[::-1]
    base = dv.shift(1).rolling(63, min_periods=63).median()
    return (ahead / base).median(axis=1, skipna=False).loc[ctx.win]


def crisis_months(ctx) -> pd.Series:
    """The worst 10% of months of the 60/40, from the first full month of the gate's history."""
    r = ctx.panel["ret"][["SPY", "IEF"]]
    r = r.loc[(r.index >= "2008-01-01") & (r.index <= CUTOFF)]
    parts = []
    for _, g in r.groupby(r.index.to_period("M")):
        grow = (1 + g).cumprod()
        v = 0.6 * grow["SPY"] + 0.4 * grow["IEF"]
        parts.append(v / v.shift(1).fillna(1.0) - 1)
    d = pd.concat(parts)
    m = (1 + d).groupby(d.index.to_period("M")).prod() - 1
    return m[m <= m.quantile(CRISIS_Q)]


def month_episodes(months) -> int:
    o = sorted(m.year * 12 + m.month for m in months)
    return 0 if not o else 1 + sum(b - a > 2 for a, b in zip(o, o[1:]))


def pass_prob(n: int, d: float, k: int) -> float:
    tc = stats.t.isf(P_LINE / k, df=n - 1)
    return float(stats.nct.sf(tc, df=n - 1, nc=d * np.sqrt(n)))


def pass_prob_prior(n: int, k: int) -> float:
    g = np.linspace(PRIOR_D - 6 * PRIOR_SD, PRIOR_D + 6 * PRIOR_SD, 1201)
    w = stats.norm.pdf(g, PRIOR_D, PRIOR_SD)
    return float((w * np.array([pass_prob(n, x, k) for x in g])).sum() / w.sum())


# --------------------------------------------------------------------------------- who
@eda_check(
    link="who",
    implication="Holders trade for cash when the gate turns on",
    refuted_if="median ratio < 1.2",
)
def who_abnormal_volume(ctx):
    r = volume_ratio(ctx)
    on = r.reindex(ctx.sp["on"]).dropna()
    other = r.drop(index=ctx.sp["on"], errors="ignore").dropna()
    m = float(on.median())
    return Outcome(
        "holds" if m >= 1.5 else ("refuted" if m < 1.2 else "undecided"),
        {
            "median_ratio": _f(m, 2),
            "quartiles": f"{on.quantile(0.25):.2f} to {on.quantile(0.75):.2f}",
            "median_all_other_days": _f(other.median(), 2),
            "episodes": int(len(on)),
        },
        "a volume jump has a buyer for every seller: weak evidence of forced selling",
    )


@eda_check(
    link="who",
    implication="The base book still holds these sleeves when the gate turns on",
    refuted_if="median weight < 10% of NAV",
)
def who_weight_at_stake(ctx):
    w = ctx.book.weights[GATED].sum(axis=1)
    on = w.reindex(ctx.sp["on"]).dropna()
    allw = w.loc[w.index >= ctx.win[0]]
    m = float(on.median())
    return Outcome(
        "holds" if m >= 0.15 else ("refuted" if m < 0.10 else "undecided"),
        {
            "median_weight": _f(m, 3),
            "quartiles": f"{on.quantile(0.25):.3f} to {on.quantile(0.75):.3f}",
            "median_all_days": _f(allw.median(), 3),
            "share_under_5pct": _f((on < 0.05).mean(), 2),
            "episodes": int(len(on)),
        },
        "effective weights of the recorded run, after its own trend gate; the run ends 2025-03-25",
    )


# --------------------------------------------------------------------------------- pressure
@eda_check(
    link="pressure",
    implication="Volatility of the four ETFs rises after the gate turns on",
    refuted_if="median ratio < 1.2",
)
def pressure_vol_rises(ctx):
    c = cut(ctx.comp, TRAIN)
    ahead = c[::-1].rolling(10, min_periods=10).std()[::-1].shift(-1)
    base = c.rolling(63, min_periods=63).std()
    r = ahead / base
    on = r.reindex(ctx.sp["on"]).dropna()
    other = r.drop(index=ctx.sp["on"], errors="ignore").dropna()
    m = float(on.median())
    return Outcome(
        "holds" if m >= 1.5 else ("refuted" if m < 1.2 else "undecided"),
        {
            "median_ratio": _f(m, 2),
            "quartiles": f"{on.quantile(0.25):.2f} to {on.quantile(0.75):.2f}",
            "median_all_other_days": _f(other.median(), 2),
            "episodes": int(len(on)),
        },
        "volatility only, training period; no mean return is read here",
    )


# --------------------------------------------------------------------------------- trace
@eda_check(
    link="trace",
    implication="The inversion is the earliest of the signals a daily book could use",
    refuted_if="gate-on no later than VIX 30 in under half of the episodes that reached VIX 30",
)
def trace_signal_order(ctx):
    e = episode_frame(ctx)
    big = e[e["vix30_lag"].notna()]
    share = float((big["vix30_lag"] >= 0).mean())
    rv = e[e["rv_lag"].notna()]
    return Outcome(
        "holds" if share >= 2 / 3 else ("refuted" if share < 0.5 else "undecided"),
        {
            "share_first_or_tied_vs_vix30": _f(share, 2),
            "episodes_with_vix30": int(len(big)),
            "share_first_or_tied_vs_realised_vol": _f((rv["rv_lag"] >= 0).mean(), 2),
            "episodes_with_realised_vol_stress": int(len(rv)),
            "trend_gate_level_at_on_median": _f(e["trend_level"].median(), 2),
            "episodes_trend_gate_already_zero": int((e["trend_level"] <= 0).sum()),
            "episodes": int(len(e)),
        },
        "looked for from the first inverted close to the re-entry row",
    )


@eda_check(
    link="trace",
    implication="The gate trades only in stress",
    refuted_if="> 6 round trips a year, or out > 25% of sessions",
)
def trace_round_trips(ctx):
    years = (ctx.win[-1] - ctx.win[0]).days / 365.25
    n = len(ctx.sp)
    share = float(ctx.out.mean())
    gaps = [
        ctx.pos[b] - ctx.pos[a]
        for a, b in zip(ctx.sp["off"][:-1], ctx.sp["on"][1:])
        if pd.notna(a)
    ]
    rate = n / years
    ok = rate <= 3 and 0.10 <= share <= 0.20
    bad = rate > 6 or share > 0.25
    return Outcome(
        "refuted" if bad else ("holds" if ok else "undecided"),
        {
            "round_trips": n,
            "years": _f(years, 1),
            "a_year": _f(rate, 2),
            "share_of_sessions_out": _f(share, 3),
            "sessions_out_median": _f(ctx.sp["sessions"].median(), 0),
            "sessions_out_max": int(ctx.sp["sessions"].max()),
            "out_again_within_10_sessions": int(sum(g <= WHIPSAW for g in gaps)),
        },
    )


# --------------------------------------------------------------------------------- returns: the three counted looks
def _look(look_id: str, horizon: int) -> Look:
    return Look(
        CARD,
        look_id,
        FAMILY,
        TIER,
        horizon,
        declared_looks(PLAN)[look_id],
        "time_series",
    )


def _run_once(look: Look, score: pd.DataFrame, returns: pd.DataFrame) -> dict:
    """Run a declared look once; afterwards read the recorded result (a look is never repeated)."""
    f = HERE / LOOKS_FILE
    if f.exists():
        for rec in json.loads(f.read_text()):
            if rec.get("spec_hash") == look.spec_hash() and rec.get("recorded"):
                return rec
    return run_look(look, score, returns, plan_path=PLAN)


def blank(ctx, score: pd.Series, spans: list, horizon: int) -> pd.Series:
    """NaN on every row whose forward window t+1..t+h touches a span (plan §4)."""
    s = score.astype(float).copy()
    for a, b in spans:
        i = int(ctx.win.searchsorted(a))
        j = ctx.pos[b]
        s.iloc[max(0, i - horizon) : j] = np.nan
    return s


def known_spans(ctx) -> dict:
    """The discovery episode and the 2008 one, as (first inverted close, re-entry row)."""
    sp = ctx.sp.dropna(subset=["off"])
    disc = sp[(sp["on"] >= DISCOVERY) & (sp["on"] <= DISCOVERY + pd.Timedelta(days=7))]
    gfc = sp[(sp["on"] <= GFC[1]) & (sp["off"] >= GFC[0])]
    assert len(disc) == 1, disc
    return {
        "2020-03": [(DISCOVERY, disc["off"].iloc[0])],
        "2008-09": [
            (ctx.win[max(0, ctx.pos[a] - ENTRY)], b)
            for a, b in zip(gfc["on"], gfc["off"])
        ],
    }


def placebo(score: pd.Series, returns: pd.Series, horizon: int) -> dict:
    """Share of circular shifts of the score whose slope is at least the observed one."""
    d = pd.concat(
        [score, forward_returns(returns.to_frame("r"), horizon)["r"]], axis=1
    ).dropna()
    x, y = d.iloc[:, 0].to_numpy(), d.iloc[:, 1].to_numpy()
    x, y = x - x.mean(), y - y.mean()
    n = len(x)
    cross = np.fft.irfft(np.conj(np.fft.rfft(x)) * np.fft.rfft(y), n)
    slope = cross / (x @ x)
    return {
        "slope": float(slope[0]),
        "p": float((slope[1:] >= slope[0] - 1e-15).mean()),
        "shifts": n - 1,
    }


def out_paths(ctx, series: pd.Series) -> pd.DataFrame:
    """Per episode of the training period: minus the compounded return of ``series`` while out (t+1 of the gate-on
    row to the re-entry row). An episode still open at the train end stops there."""
    s = cut(series, TRAIN)
    rows = []
    for e in ctx.sp[ctx.sp["on"] <= TRAIN].itertuples():
        a = ctx.pos[e.on] + 1
        end = min(e.off, TRAIN) if pd.notna(e.off) else TRAIN
        r = s.loc[(s.index >= ctx.win[min(a, len(ctx.win) - 1)]) & (s.index <= end)]
        if len(r) and r.notna().all():
            rows.append(
                {
                    "on": e.on,
                    "off": e.off,
                    "payoff": -float((1 + r).prod() - 1),
                    "closed": bool(pd.notna(e.off) and e.off <= TRAIN),
                }
            )
    return pd.DataFrame(rows)


def episode_t(x: pd.Series) -> dict:
    n = len(x)
    t = float(x.mean() / (x.std(ddof=1) / np.sqrt(n)))
    return {"mean": float(x.mean()), "t": t, "p": float(stats.t.sf(t, n - 1)), "n": n}


def _spans_on(ctx, key: str) -> set:
    """Gate-on rows of the episodes that end where a known span ends."""
    ends = {b for _, b in known_spans(ctx)[key]}
    return set(ctx.sp.loc[ctx.sp["off"].isin(ends), "on"])


def look_bundle(
    ctx, look: Look, score: pd.Series, returns: pd.Series, per_episode: pd.Series
):
    """The recorded number (without the discovery episode), its two companions and the three readings."""
    spans = known_spans(ctx)
    h = look.horizon
    ex20 = blank(ctx, score, spans["2020-03"], h)
    ex20_08 = blank(ctx, score, spans["2020-03"] + spans["2008-09"], h)
    frame = returns.to_frame("r")
    rec = _run_once(look, ex20.to_frame("r"), frame)
    variants = {}
    for name, s in (
        ("recorded, without 2020-03", ex20),
        ("with 2020-03", score.astype(float)),
        ("without 2020-03 and 2008-09", ex20_08),
    ):
        variants[name] = statistic(look, cut(s, TRAIN).to_frame("r"), cut(frame, TRAIN))
    drop20, drop08 = _spans_on(ctx, "2020-03"), _spans_on(ctx, "2008-09")
    ep = per_episode[~per_episode.index.isin(drop20)]
    return {
        "recorded": rec,
        "variants": variants,
        "placebo": placebo(cut(ex20, TRAIN), cut(returns, TRAIN), h),
        "episodes": episode_t(ep),
        "episodes_with_2020_03": episode_t(per_episode),
        "episodes_without_both": episode_t(ep[~ep.index.isin(drop08)]),
    }


def look_outcome(b: dict, unit: str) -> Outcome:
    rec, pl, ep = b["recorded"], b["placebo"], b["episodes"]
    worst = max(rec["p_value"], pl["p"], ep["p"])
    slope = rec["slope"]
    status = "refuted" if slope <= 0 else ("holds" if worst <= 0.10 else "undecided")
    v = b["variants"]
    return Outcome(
        status,
        {
            "slope_bp": _f(1e4 * slope, 1),
            "t": _f(rec["t"], 2),
            "p_hac": _f(rec["p_value"], 3),
            "p_placebo": _f(pl["p"], 3),
            "p_episodes": _f(ep["p"], 3),
            "episodes": ep["n"],
            "rows": rec["n"],
            "slope_bp_with_2020_03": _f(1e4 * v["with 2020-03"]["slope"], 1),
            "t_with_2020_03": _f(v["with 2020-03"]["t"], 2),
            "slope_bp_without_2008_too": _f(
                1e4 * v["without 2020-03 and 2008-09"]["slope"], 1
            ),
            "ledger_id": rec.get("ledger_id"),
        },
        f"positive = the gate helps; {unit}; training period to {rec['research_clock']}",
    )


def look_inputs(ctx) -> dict:
    """The score and the return of each look, and one number per episode."""
    on = pd.Series(0.0, index=ctx.win)
    on.loc[ctx.sp["on"]] = -1.0
    hold = 1.0 - ctx.out.astype(float)
    book = ctx.book.contrib.reindex(ctx.win)
    # P7-1: the episode's number is the mean of the other rows (outside March 2020) minus its own ten-session return
    f10 = forward_returns(cut(ctx.comp, TRAIN).to_frame("r"), 10)["r"]
    ons = f10.reindex(ctx.sp["on"]).dropna()
    usable = blank(ctx, on, known_spans(ctx)["2020-03"], 10).reindex(f10.index).notna()
    base = f10[usable].drop(index=ctx.sp["on"], errors="ignore").dropna().mean()
    p2 = out_paths(ctx, ctx.comp).set_index("on")["payoff"]
    p3 = out_paths(ctx, book).set_index("on")["payoff"]
    return {
        "P7-1": (_look("P7-1", 10), on, ctx.comp, base - ons),
        "P7-2": (_look("P7-2", 1), hold, ctx.comp, p2),
        "P7-3": (_look("P7-3", 1), hold, book, p3),
    }


def run_bundle(ctx, look_id: str) -> dict:
    cache = getattr(ctx, "_bundles", None) or {}
    if look_id not in cache:
        cache[look_id] = look_bundle(ctx, *look_inputs(ctx)[look_id])
        ctx._bundles = cache
    return cache[look_id]


@eda_check(
    link="returns",
    implication="The four sleeves lose against cash in the 10 sessions after the gate turns on (P7-1)",
    refuted_if="slope <= 0",
    tier="predictive",
)
def p7_after_gate_on(ctx):
    return look_outcome(
        run_bundle(ctx, "P7-1"),
        "other days' 10-session excess return minus that after a gate-on row",
    )


@eda_check(
    link="returns",
    implication="The sleeves earn less on the days the gate is out than on the days it is in (P7-2)",
    refuted_if="slope <= 0",
    tier="predictive",
)
def p7_in_minus_out(ctx):
    return look_outcome(
        run_bundle(ctx, "P7-2"), "daily excess return while in minus while out"
    )


@eda_check(
    link="returns",
    implication="Something is left for the gate to add to the recorded base book, whose trend gate already cuts "
    "these sleeves (P7-3)",
    refuted_if="slope <= 0",
    tier="predictive",
)
def p7_book_contribution(ctx):
    return look_outcome(
        run_bundle(ctx, "P7-3"),
        "daily NAV contribution of the book's own four weights, in minus out",
    )


# --------------------------------------------------------------------------------- round trips (shown with P7-2)
def range_multiple(ctx) -> pd.DataFrame:
    """The day's high-low range over its median of the 252 sessions before, floored at 1."""
    rg = ctx.panel["high"][GATED] / ctx.panel["low"][GATED] - 1
    return (rg / rg.shift(1).rolling(252, min_periods=126).median()).clip(lower=1.0)


def round_trips(ctx) -> pd.DataFrame:
    """Every round trip that starts in the training period: gross payoff under three timings, cost, net, whipsaw.

    main: out from the close of the gate-on row to the close of the re-entry row (the looks' convention).
    a:    out from the open of the gate-on row to the open of the re-entry row (the rule as worded).
    b:    out from the next open after the gate-on row to the next open after the re-entry row (the review engine).
    """
    ret = ctx.panel["ret"][GATED]
    day = ctx.panel["close"][GATED] / ctx.panel["open"][GATED] - 1
    night = (1 + ret) / (1 + day) - 1
    cash = ctx.cash
    comp = ctx.ex[GATED].mean(axis=1, skipna=False)
    comp_day = day.mean(axis=1, skipna=False)
    comp_night = night.mean(axis=1, skipna=False) - cash
    mult = range_multiple(ctx)
    cal = list(ctx.win)
    e = episode_frame(ctx).set_index("on")
    rows = []
    for s in ctx.sp[ctx.sp["on"] <= TRAIN].itertuples():
        if pd.isna(s.off) or s.off > TRAIN:
            continue
        i, j = ctx.pos[s.on], ctx.pos[s.off]
        full = comp.loc[cal[i + 1] : cal[j]]
        main = float((1 + full).prod() - 1)
        path = (1 + full).cumprod() - 1
        low = path.idxmin() if path.min() < 0 else s.on

        def open_to_open(p: int, q: int) -> float:
            mid = comp.loc[cal[p + 1] : cal[q - 1]] if q - 1 >= p + 1 else comp.iloc[:0]
            return float(
                (1 + comp_day.loc[cal[p]])
                * (1 + mid).prod()
                * (1 + comp_night.loc[cal[q]])
                - 1
            )

        a = open_to_open(i, j)
        b = open_to_open(i + 1, j + 1) if cal[j + 1] <= TRAIN else np.nan
        one_way = COST_BP * (mult.loc[s.on].mean() + mult.loc[s.off].mean()) / 1e4
        rows.append(
            {
                "on": s.on,
                "off": s.off,
                "sessions": s.sessions,
                "vix_max": e.loc[s.on, "vix_max"],
                "gross": -main,
                "low": min(0.0, float(path.min())),
                "low_on": low,
                "low_to_off": j - ctx.pos[low],
                "gross_a": -a,
                "gross_b": -b,
                "cost_1x": 2 * COST_BP / 1e4,
                "cost_3x": 6 * COST_BP / 1e4,
                "cost_range": one_way,
            }
        )
    t = pd.DataFrame(rows)
    for c in ("1x", "3x", "range"):
        t[f"net_{c}"] = t["gross"] - t[f"cost_{c}"]
    t["whipsaw"] = (t["sessions"] <= WHIPSAW) & (t["gross"] < 0)
    t["discovery"] = t["on"].isin(_spans_on(ctx, "2020-03"))
    return t


def after_gate_on(ctx) -> dict:
    """Mean excess return of six ETFs 5, 10 and 21 sessions after a gate-on row, beside all other days (P7-1 display)."""
    ex = cut(ctx.ex[SHOWN].loc[ctx.win], TRAIN)
    frame = ex.assign(**{"Equal weight of the four": cut(ctx.comp, TRAIN)})
    drop = _spans_on(ctx, "2020-03")
    out = {}
    for h in (5, 10, 21):
        f = forward_returns(frame, h)
        spans = known_spans(ctx)["2020-03"]
        ok = blank(ctx, pd.Series(1.0, index=ctx.win), spans, h).reindex(f.index)
        ons = f.reindex([d for d in ctx.sp["on"] if d <= TRAIN])
        other = f[ok.notna()].drop(index=ctx.sp["on"], errors="ignore")
        for c in frame.columns:
            x = ons[c].dropna()
            x20 = x[~x.index.isin(drop)]
            out.setdefault(c, {})[str(h)] = {
                "after": _f(x20.mean(), 5),
                "other_days": _f(other[c].mean(), 5),
                "se_after": _f(x20.std(ddof=1) / np.sqrt(len(x20)), 5),
                "n": int(len(x20)),
                "share_negative": _f((x20 < 0).mean(), 2),
                "after_with_2020_03": _f(x.mean(), 5),
            }
    return out


# --------------------------------------------------------------------------------- failure rows
@eda_check(
    link="failure:rates_rising",
    implication="A slow rate shock does not invert the VIX curve, so the gate stays in",
    refuted_if="- (reported)",
)
def fail_rates_rising(ctx):
    o = ctx.out
    on = ctx.sp["on"]
    rr = ctx.reg["rates_rising"].reindex(ctx.win) == 1

    def part(a, b):
        m = (o.index >= a) & (o.index <= b)
        return int(((on >= a) & (on <= b)).sum()), int(o[m].sum()), int(m.sum())

    a13, b13 = part("2013-05-01", "2013-09-30"), part("2022-01-01", "2022-12-31")
    return Outcome(
        "holds" if a13[1] / a13[2] < 0.05 and b13[1] / b13[2] < 0.20 else "undecided",
        {
            "2013_may_sep_gate_on": a13[0],
            "2013_may_sep_out": f"{a13[1]} of {a13[2]} sessions",
            "2022_gate_on": b13[0],
            "2022_out": f"{b13[1]} of {b13[2]} sessions",
            "rates_rising_sessions_out_share": _f(o[rr].mean(), 3),
            "all_sessions_out_share": _f(o.mean(), 3),
        },
        "signal only",
    )


@eda_check(
    link="failure:V-shaped scare",
    implication="Many alarms are short scares that end before anyone is forced to sell",
    refuted_if="- (reported)",
)
def fail_v_shaped_scare(ctx):
    e = episode_frame(ctx)
    small = e["vix_max"] < 30
    return Outcome(
        "holds" if small.mean() >= 0.4 else "undecided",
        {
            "episodes_vix_never_30": int(small.sum()),
            "share": _f(small.mean(), 2),
            "episodes_vix_40_or_more": int((e["vix_max"] >= 40).sum()),
            "episodes": int(len(e)),
        },
        "known only afterwards, so it cannot be used at the gate-on row",
    )


@eda_check(
    link="failure:vol_spike",
    implication="In a jump the loss is already taken when the second inverted close prints",
    refuted_if="- (reported)",
)
def fail_no_warning(ctx):
    e = episode_frame(ctx)
    late = e["vix_peak_lag"] <= 0
    vs = ctx.reg["vol_spike"].reindex(e["on"]) == 1
    return Outcome(
        "holds" if late.mean() >= 0.5 else "undecided",
        {
            "share_vix_peak_already_seen": _f(late.mean(), 2),
            "composite_before_median": _f(e["comp_before"].median(), 4),
            "composite_before_worst": _f(e["comp_before"].min(), 4),
            "spy_before_median": _f(e["spy_before"].median(), 4),
            "share_of_gate_on_rows_in_vol_spike": _f(vs.mean(), 2),
            "episodes": int(len(e)),
        },
        "returns from the 21-session high to the close of the gate-on row, all before the trade",
    )


@eda_check(
    link="failure:qe_expanding",
    implication="A backstop ends the run while the gate is still out",
    refuted_if="- (reported)",
)
def fail_policy_backstop(ctx):
    e = episode_frame(ctx)
    qe = ctx.reg["qe_expanding"].reindex(ctx.win) == 1
    return Outcome(
        "holds" if e["peak_to_off"].median() >= 10 else "undecided",
        {
            "sessions_vix_peak_to_reentry_median": _f(e["peak_to_off"].median(), 0),
            "quartiles": f"{e['peak_to_off'].quantile(0.25):.0f} to {e['peak_to_off'].quantile(0.75):.0f}",
            "out_sessions_in_qe": _f(qe[ctx.out].mean(), 2),
            "all_sessions_in_qe": _f(qe.mean(), 2),
        },
        "signal only; the price missed is in the round trips of P7-2",
    )


# --------------------------------------------------------------------------------- points to settle
@eda_check(
    link="failure:coverage",
    implication="The inputs cover the window and row t shows the close of t-1",
    refuted_if="- (reported)",
)
def coverage(ctx):
    ids = ["VIXCLS", "VXVCLS"]
    obs = ctx.fred[ids].dropna(how="all")
    obs.index = obs.index - pd.Timedelta(days=1)  # back to the observation date
    missing = obs.reindex(ctx.win[:-1]).isna()
    curve = ctx.macro[ids].loc[ctx.win]

    def last_before(s: pd.Series) -> pd.DataFrame:
        return pd.merge_asof(
            pd.DataFrame({"row": ctx.win}),
            s.dropna().to_frame("value").reset_index(names="observed"),
            left_on="row",
            right_on="observed",
            allow_exact_matches=False,
        ).set_index("row")

    last = {c: last_before(obs[c]) for c in ids}
    ok = all(np.allclose(curve[c], last[c]["value"]) for c in ids)
    prev = pd.Series(ctx.win, index=ctx.win).shift(1)
    holiday = {
        c: int((last[c]["observed"].iloc[1:] > prev.iloc[1:]).sum()) for c in ids
    }
    sessions_only = obs.reindex(ctx.win).shift(1)
    sessions_only.iloc[0] = curve.iloc[0]
    moved = int((gate_state(sessions_only) != ctx.out).sum())
    both = obs[(obs.index >= ctx.win[0]) & obs.notna().all(axis=1)]
    px = ctx.panel["close"]
    first = {c: px[c].first_valid_index().date() for c in GATED}
    dtb3 = ctx.fred["DTB3"].dropna()
    return Outcome(
        "holds" if ok else "refuted",
        {
            "window": f"{ctx.win[0].date()} to {ctx.win[-1].date()}",
            "sessions": int(len(ctx.win)),
            "sessions_to_2021": int((ctx.win <= TRAIN).sum()),
            "first_price": ", ".join(f"{k} {v}" for k, v in first.items()),
            "last_price": str(px[GATED].dropna().index[-1].date()),
            "dtb3": f"{dtb3.index[0].date()} to {dtb3.index[-1].date()}",
            "vix_missing": int(missing["VIXCLS"].sum()),
            "vix3m_missing": int(missing["VXVCLS"].sum()),
            "ties": int((both["VIXCLS"] == both["VXVCLS"]).sum()),
            "inverted_closes": int((both["VIXCLS"] > both["VXVCLS"]).sum()),
            "row_t_shows_the_last_close_before_t": ok,
            "rows_showing_a_holiday_vix": holiday["VIXCLS"],
            "rows_showing_a_holiday_vix3m": holiday["VXVCLS"],
            "gate_sessions_that_move_without_holiday_values": moved,
            "datasets": "; ".join(f"{v.dataset} {v.status}" for v in ctx.used),
        },
        "FRED carries a VIX value, and no VIX3M, on some exchange holidays since 2022; the next session shows it",
    )


@eda_check(
    link="failure:filter_counts",
    implication="The count of trades against the fixed filter (the rule does not change)",
    refuted_if="- (reported)",
)
def filter_counts(ctx):
    curve = ctx.macro[["VIXCLS", "VXVCLS"]].loc[ctx.win]
    out = {}
    for k in (1, 2, 3):
        for m in (3, 5, 10):
            s = gate_state(curve, k, m)
            out[f"in{k}_out{m}"] = f"{len(spells(s))} trips, {s.mean():.1%} out"
    return Outcome("holds", out, "counts only")


@eda_check(
    link="failure:cost_per_round_trip",
    implication="What a round trip costs",
    refuted_if="- (reported)",
)
def cost_per_round_trip(ctx):
    from alpha_research.backtests.costs.screen_costs import etf_costs

    costs, info = etf_costs(GATED, capital=100_000, floor_bps=2.0, missing_bps=5.0)
    mult = range_multiple(ctx).loc[ctx.win].mean(axis=1)
    sp = ctx.sp.dropna(subset=["off"])
    m_on, m_off = mult.reindex(sp["on"]).to_numpy(), mult.reindex(sp["off"]).to_numpy()
    rt = COST_BP * (m_on + m_off)
    years = (ctx.win[-1] - ctx.win[0]).days / 365.25
    disc = sp["on"].isin(_spans_on(ctx, "2020-03")).to_numpy()
    return Outcome(
        "holds",
        {
            "one_way_bp": ", ".join(f"{k} {v:g}" for k, v in costs.items()),
            "cost_table": info["table"],
            "round_trip_bp_1x": 2 * COST_BP,
            "round_trip_bp_3x": 6 * COST_BP,
            "range_multiple_on_trade_days_median": _f(np.median(np.r_[m_on, m_off]), 2),
            "round_trip_bp_range_scaled_median": _f(np.median(rt), 1),
            "round_trip_bp_range_scaled_max": _f(rt.max(), 1),
            "round_trip_bp_range_scaled_2020_03": _f(rt[disc][0], 1),
            "yearly_bp_of_the_sleeves_3x": _f(6 * COST_BP * len(sp) / years, 1),
        },
        "per unit of the four sleeves; two one-way trades",
    )


@eda_check(
    link="failure:power_measured",
    implication="Pass probability at the unit of analysis (crisis months)",
    refuted_if="under 0.20",
)
def power_measured(ctx):
    cm = crisis_months(ctx)
    n = len(cm)
    gated = ctx.out.groupby(ctx.out.index.to_period("M")).sum()
    hit = int((gated.reindex(cm.index).fillna(0) > 0).sum())
    p4 = pass_prob(n, PRIOR_D, 4)
    return Outcome(
        "holds" if p4 >= POWER_LINE else "refuted",
        {
            "crisis_months": n,
            "episodes_of_months": month_episodes(cm.index),
            "months_with_the_gate_out": hit,
            "pass_at_prior_k4": _f(p4, 3),
            "pass_averaged_k4": _f(pass_prob_prior(n, 4), 3),
            "pass_at_prior_k5": _f(pass_prob(n, PRIOR_D, 5), 3),
            "pass_averaged_k5": _f(pass_prob_prior(n, 5), 3),
            "prior_d": PRIOR_D,
        },
        "fixed formula of plan §6; months inside one episode are not independent, so this is an upper reading",
    )


# --------------------------------------------------------------------------------- panels (plan §3)
#: My attribution of each episode (by gate-on row), from general knowledge and not from a source. The match against
#: events.yaml is computed beside it. kind: run = a funding or credit crisis; scare = a fall that stayed in equities or
#: one market; date = a scheduled event inside the next month (a vote, a deadline).
EVENTS: dict = {
    "2008-01-08": ("recession fear, subprime losses", "scare"),
    "2008-01-18": ("January 2008 equity sell-off, emergency Fed cut", "run"),
    "2008-03-04": ("Bear Stearns", "run"),
    "2008-07-07": ("Fannie Mae and Freddie Mac", "run"),
    "2008-09-15": ("Lehman", "run"),
    "2009-02-03": ("bank nationalisation fears, equity trough", "run"),
    "2009-11-03": ("unclear", "scare"),
    "2010-01-26": ("unclear (Volcker rule, first Greek worries)", "scare"),
    "2010-02-08": ("Greek debt worries", "scare"),
    "2010-05-10": ("flash crash, Greek rescue", "scare"),
    "2011-03-17": ("Fukushima", "scare"),
    "2011-07-29": ("US debt ceiling and downgrade, euro crisis", "run"),
    "2011-09-23": ("euro crisis", "run"),
    "2011-10-21": ("euro crisis", "scare"),
    "2013-10-09": ("US shutdown and debt ceiling", "date"),
    "2014-01-28": ("emerging-market currency sell-off", "scare"),
    "2014-08-04": ("unclear", "scare"),
    "2014-10-13": ("growth scare, Treasury flash rally", "scare"),
    "2015-01-16": ("Swiss franc floor removed", "scare"),
    "2015-07-10": ("Greek referendum, China equity fall", "date"),
    "2015-08-24": ("yuan devaluation, 24 August crash", "scare"),
    "2015-09-30": ("China and commodity growth fears", "scare"),
    "2016-01-11": ("China, oil fall", "scare"),
    "2016-06-28": ("Brexit vote", "date"),
    "2016-11-04": ("US election 2016", "date"),
    "2017-04-17": ("French election", "date"),
    "2018-02-06": ("collapse of the short-volatility funds", "scare"),
    "2018-03-26": ("US tariffs on China", "scare"),
    "2018-10-12": ("Q4 2018 sell-off", "scare"),
    "2018-12-10": ("Q4 2018 sell-off, December", "scare"),
    "2019-05-09": ("US tariffs on China", "scare"),
    "2019-08-07": ("US tariffs, yuan through 7", "scare"),
    "2020-02-26": ("COVID, dash for cash", "run"),
    "2020-10-28": ("second COVID wave, US election 2020", "date"),
    "2022-02-25": ("invasion of Ukraine", "scare"),
    "2022-09-28": ("UK pension funds (LDI)", "run"),
    "2022-10-13": ("US inflation print, UK gilts", "scare"),
    "2024-08-06": ("yen carry unwind", "scare"),
    "2024-11-06": ("US election 2024", "date"),
    "2025-03-05": ("US tariffs, growth fears", "scare"),
    "2025-04-04": ("US tariff announcement of 2 April", "scare"),
}


def event_anchors(ctx) -> dict:
    """events.yaml anchors that fall between 21 sessions before the gate-on row and the re-entry row."""
    import yaml

    ev = yaml.safe_load(
        (ROOT / "knowledge" / "shared" / "eda" / "events.yaml").read_text()
    )["events"]
    out = {}
    for e in ctx.sp.itertuples():
        a = ctx.win[max(0, ctx.pos[e.on] - 21)]
        b = e.off if pd.notna(e.off) else ctx.win[-1]
        out[str(e.on.date())] = [
            x["name"] for x in ev if a <= pd.Timestamp(x["date"]) <= b
        ]
    return out


def panels(ctx) -> dict:
    from knowledge.shared.eda.panels import exceedance_corr, redundancy_ts

    e = episode_frame(ctx)
    o = ctx.out
    by_year = o.groupby(o.index.year)
    on_year = ctx.sp["on"].dt.year.value_counts()
    v = vix_visible(ctx)
    ratio = ctx.macro["VIXCLS"].loc[ctx.win] / ctx.macro["VXVCLS"].loc[ctx.win]
    others = {
        "VIX/VIX3M > 1.10 (the recorded gate's threshold)": (ratio > 1.10).astype(
            float
        ),
        "realised-vol stress (recorded comparator)": (
            ctx.rvs.reindex(ctx.win) > 1
        ).astype(float),
        "VIX > 30": (v > 30).astype(float),
        "vol_spike": ctx.reg["vol_spike"].reindex(ctx.win),
        "trend gate on the four ETFs (level)": ctx.trend.mean(axis=1).reindex(ctx.win),
        "book weight of the four ETFs": ctx.book.weights[GATED]
        .sum(axis=1)
        .reindex(ctx.win),
    }
    x = o.astype(float)
    red = redundancy_ts(x, others)
    over = {}
    for k, s in list(others.items())[:4]:
        d = pd.concat([x, s], axis=1).dropna()
        a, b = d.iloc[:, 0] == 1, d.iloc[:, 1] == 1
        over[k] = {
            "corr": _f(red.loc[k, "corr_level"], 2),
            "share_of_out_sessions_also_flagged": _f(b[a].mean(), 2),
            "share_of_flagged_sessions_also_out": _f(a[b].mean(), 2),
        }
    for k in list(others)[4:]:
        over[k] = {"corr": _f(red.loc[k, "corr_level"], 2)}
    r = ctx.panel["ret"][GATED + ["SPY"]].loc[ctx.win].dropna()
    ex = {}
    for i, a in enumerate(r.columns):
        for b in r.columns[i + 1 :]:
            q = exceedance_corr(r[a], r[b], qs=(0.05,)).iloc[0]
            ex[f"{a}-{b}"] = {
                "all_days": _f(r[a].corr(r[b]), 2),
                "worst_5pct_both": _f(q["lower_corr"], 2),
                "n_both": int(q["n_lower"]),
            }
    pairs = [f"{a}-{b}" for i, a in enumerate(GATED) for b in GATED[i + 1 :]]
    mean_all = float(np.mean([ex[p]["all_days"] for p in pairs]))
    mean_tail = float(np.mean([ex[p]["worst_5pct_both"] for p in pairs]))
    table, anchors = [], event_anchors(ctx)
    for k in e.itertuples():
        name, kind = EVENTS.get(str(k.on.date()), (None, None))
        table.append(
            {
                "on": str(k.on.date()),
                "off": str(k.off.date()) if pd.notna(k.off) else None,
                "sessions": int(k.sessions),
                "vix_max": _f(k.vix_max, 1),
                "vix30_lag": _f(k.vix30_lag, 0),
                "rv_lag": _f(k.rv_lag, 0),
                "vix_peak_lag": int(k.vix_peak_lag),
                "peak_to_off": int(k.peak_to_off),
                "trend_level": _f(k.trend_level, 2),
                "book_weight": _f(k.book_weight, 3),
                "comp_before": _f(k.comp_before, 4),
                "spy_before": _f(k.spy_before, 4),
                "event": name,
                "kind": kind,
                "anchors": anchors[str(k.on.date())],
            }
        )
    return {
        "P1": {
            "share_of_sessions_out_by_year": {
                str(y): _f(g.mean(), 3) for y, g in by_year
            },
            "gate_on_by_year": {
                str(y): int(on_year.get(y, 0)) for y in sorted(set(o.index.year))
            },
        },
        "P3": {
            "pairs": ex,
            "mean_of_the_four_all_days": _f(mean_all, 2),
            "mean_of_the_four_worst_5pct": _f(mean_tail, 2),
            "separate_bets_all_days": _f(4 / (1 + 3 * mean_all), 2),
            "separate_bets_worst_5pct": _f(4 / (1 + 3 * mean_tail), 2),
        },
        "P4": table,
        "P8": {"overlap": over, "r2_on_all": _f(red.attrs.get("r2_all"), 2)},
    }


def day_means(ctx) -> dict:
    """The two means whose difference is the slope of each daily look, on the recorded sample (bp a day)."""
    score = blank(ctx, 1.0 - ctx.out.astype(float), known_spans(ctx)["2020-03"], 1)
    out = {}
    for name, r in (
        ("P7-2", ctx.comp),
        ("P7-3", ctx.book.contrib.reindex(ctx.win)),
    ):
        nxt = forward_returns(cut(r, TRAIN).to_frame("r"), 1)["r"]
        d = pd.concat([cut(score, TRAIN).rename("s"), nxt], axis=1).dropna()
        g = d.groupby("s")["r"]
        out[name] = {
            "in_bp": _f(1e4 * g.mean()[1.0], 2),
            "out_bp": _f(1e4 * g.mean()[0.0], 2),
            "days_in": int(g.size()[1.0]),
            "days_out": int(g.size()[0.0]),
        }
    return out


def book_lows(ctx) -> dict:
    """Per round trip: the most the four funds had cost the base book at any close while the gate was out (NAV)."""
    c = cut(ctx.book.contrib.reindex(ctx.win), TRAIN)
    out = {}
    for s in ctx.sp[ctx.sp["on"] <= TRAIN].itertuples():
        r = c.iloc[ctx.pos[s.on] + 1 : ctx.pos[s.off] + 1]
        out[s.on] = min(0.0, float(((1 + r).cumprod() - 1).min()))
    return out


def payoff_summary(d: pd.DataFrame) -> dict:
    """What a set of round trips paid, per unit of the four funds and on the base book."""
    win, loss = d[d["gross"] > 0], d[d["gross"] <= 0]
    keep = ["gross", "gross_a", "gross_b", "net_1x", "net_3x", "net_range"]
    return {
        "round_trips": int(len(d)),
        "whipsaws": int(d["whipsaw"].sum()),
        "wins": int(len(win)),
        "mean_win": _f(win["gross"].mean(), 5),
        "losses": int(len(loss)),
        "mean_loss": _f(loss["gross"].mean(), 5),
        **{f"mean_{c}": _f(d[c].mean(), 5) for c in keep},
        "median_gross": _f(d["gross"].median(), 5),
        "sum_gross": _f(d["gross"].sum(), 4),
        "break_even_one_way_bp": _f(1e4 * d["gross"].mean() / 2, 1),
        "best": _f(d["gross"].max(), 4),
        "worst": _f(d["gross"].min(), 4),
        "book_sum_gross": _f(d["book"].sum(), 5),
        "book_sum_cost_1x": _f(d["book_cost_1x"].sum(), 5),
        "book_sum_cost_3x": _f(3 * d["book_cost_1x"].sum(), 5),
    }


def looks_display(ctx) -> dict:
    """Everything shown with the looks (no claim attached, plan §4). Reads the recorded looks; runs none."""
    t = round_trips(ctx)
    p3 = out_paths(ctx, ctx.book.contrib.reindex(ctx.win)).set_index("on")["payoff"]
    w = ctx.book.weights[GATED].sum(axis=1)
    t["book"] = t["on"].map(p3)
    t["book_low"] = t["on"].map(book_lows(ctx))
    t["book_weight"] = t["on"].map(w)
    t["book_cost_1x"] = COST_BP / 1e4 * (t["on"].map(w) + t["off"].map(w))
    gfc = t["on"].isin(_spans_on(ctx, "2008-09"))
    samples = {
        "without 2020-03": t[~t["discovery"]],
        "with 2020-03": t,
        "without 2020-03 and 2008-09": t[~t["discovery"] & ~gfc],
    }
    return {
        "after_gate_on": after_gate_on(ctx),
        "day_means": day_means(ctx),
        "round_trip_summary": {k: payoff_summary(d) for k, d in samples.items()},
        "round_trips": json.loads(t.to_json(orient="records", date_format="iso")),
        "bundles": {k: run_bundle(ctx, k) for k in ("P7-1", "P7-2", "P7-3")},
    }


if __name__ == "__main__" and len(sys.argv) > 1:
    c = build_context()
    (HERE / "data").mkdir(exist_ok=True)
    what = sys.argv[1]
    if what == "panels":
        res, name = panels(c), "panels.json"
    elif what == "display":
        if not (HERE / LOOKS_FILE).exists():
            raise SystemExit(
                "run the three looks first (python -m knowledge.shared.eda run)"
            )
        res, name = looks_display(c), "looks_display.json"
    else:
        raise SystemExit(f"unknown command {what!r}: panels or display")
    (HERE / "data" / name).write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps(res, indent=1, default=str)[:6000])
