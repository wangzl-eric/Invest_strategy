"""IDEA-077 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

2026-12-07: written by Claude (researcher event-flows, plan G73) after the plan was committed and
pushed and before any ETF return, volume, rate, yield, VIX value or event date was read.

The definitions (month turn, turn window T, pre-turn window P, turn score, the two return labels,
vol scaling, equity set, prior, costs) are fixed in eda_plan.md; this file only codes them. The
return, vol-scaling, open-to-open and cost helpers are IDEA-076's (same researcher, same day), loaded
by path so both cards use one definition. Descriptive rows read volume, DFF, DGS10, VIX and second
moments, never the mean ETF return in T or P. The P7 rows read the records that ``run_looks.py``
wrote through ``predictive.run_look``. ``power_at_prior`` pairs the score with real returns whose
dates are shuffled (the link broken) plus a planted effect, never with the real ordering.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda import panels as P
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import (
    cut,
    cutoff,
    load_etf_panel,
    load_fred,
    load_regimes,
    train_end,
)
from knowledge.shared.eda.predictive import pooled_within
from knowledge.shared.eda.stats import mean_nw

HERE = Path(__file__).resolve().parent


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, HERE.parent / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


C076 = _load("c076_helpers", "2026-12-07_eda_idea076_option_expiry_week/checks.py")

VOL_TARGET = C076.VOL_TARGET  # 0.08 / sqrt(252), daily
PRIOR_DELTA = 0.03  # T minus P, daily sd units (card prior)
HIGH_DELTA = 0.08
SET3_FLOOR_BP = 2.0  # rule set 3's cost floor (DX95), added post hoc
FLAT_COST_BP = 5.0
REGIMES = ["high_vol", "equity_bear", "zero_rates", "post_2021"]
N_DRAWS = 200
SEED = 20261207 + 77
LOOKS_FILE = HERE / "p7_looks.json"
START = pd.Timestamp("1999-01-01")
SCORE_START = pd.Timestamp("2000-01-03")
FIXED_FROM = pd.Timestamp("2006-01-03")  # power_at_prior: one fixed set of ETFs
TREASURY = C076.TREASURY  # IDEA-074's ETFs (P8)
PERIODS = C076.PERIODS
SETTLEMENT = {
    "T+3": ("2000-01-01", "2017-09-04"),
    "T+2": ("2017-09-05", "2024-05-27"),
    "T+1": ("2024-05-28", "2025-09-30"),
}
UNIVERSE, CLASS_OF, EQUITY, CLASSES = (
    C076.UNIVERSE,
    C076.CLASS_OF,
    C076.EQUITY,
    C076.CLASSES,
)
T_K = (-3, 3)  # turn window, k from the month's last session
P_K = (-7, -4)  # pre-turn window


# ---------------------------------------------------------------- calendar


def turn_state(sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Per session: state (+1 in T, −1 in P, 0 else), k (position from the turn's last session),
    and the turn (the month whose end it is) for T and P sessions."""
    month = sessions.to_period("M")
    s = pd.Series(np.arange(len(sessions)), index=sessions)
    pos = s.groupby(month).cumcount().to_numpy()
    n_m = s.groupby(month).transform("size").to_numpy()
    k_end = pos - (n_m - 1)  # 0 on the month's last session
    state = np.zeros(len(sessions))
    k = np.full(len(sessions), np.nan)
    turn = np.array([None] * len(sessions), dtype=object)
    months = month.astype(str).to_numpy()
    prev = month - 1
    for i in range(len(sessions)):
        if T_K[0] <= k_end[i] <= 0:
            state[i], k[i], turn[i] = 1, k_end[i], months[i]
        elif P_K[0] <= k_end[i] <= P_K[1]:
            state[i], k[i], turn[i] = -1, k_end[i], months[i]
        elif (
            pos[i] < T_K[1]
        ):  # first three sessions of the month: k = +1, +2, +3 of last month's turn
            state[i], k[i], turn[i] = 1, pos[i] + 1, str(prev[i])
    out = pd.DataFrame({"state": state, "k": k, "turn": turn}, index=sessions)
    # the first month in the data has no turn before it: its first sessions are not a turn's
    first = months[0]
    out.loc[(out["turn"] < first) & out["turn"].notna(), ["state", "k", "turn"]] = [
        0.0,
        np.nan,
        None,
    ]
    return out


# ---------------------------------------------------------------- context


def fred_on_sessions(fred: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """PIT FRED (keyed by availability: the observation date plus a one-calendar-day lag for DFF,
    DGS10 and VIXCLS, `quant_data/pit.py`) moved back to the day observed. These rows describe the
    day, they are not trading inputs. IDEA-076's helper steps back a business day, which maps a
    calendar-daily series (DFF) onto Friday three times."""
    y = fred.copy()
    y.index = y.index - pd.Timedelta(days=1)
    return y.reindex(sessions)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(UNIVERSE, start=START, clock=clock)
    ret = panel["ret"][UNIVERSE].dropna(how="all")
    sessions = ret.index
    panel = {k: v.reindex(sessions) for k, v in panel.items()}
    ts = turn_state(sessions)
    live_next = ret.shift(-1).notna()

    def _score(state: pd.Series) -> pd.DataFrame:
        nxt = state.shift(-1)
        sc = pd.DataFrame(
            np.repeat(nxt.to_numpy()[:, None], len(UNIVERSE), axis=1),
            index=sessions,
            columns=UNIVERSE,
        ).where(live_next)
        sc.loc[sc.index < SCORE_START - pd.Timedelta(days=7)] = np.nan
        return sc

    score = _score(ts["state"])
    score_t_only = _score((ts["state"] == 1).astype(float))
    rv_cc = C076.vol_scaled(ret, lag=1)
    x_oo = C076.open_to_open(panel, UNIVERSE)
    rv_oo = C076.vol_scaled(x_oo, lag=2)
    vol = panel["volume"][UNIVERSE].where(panel["volume"][UNIVERSE] > 0)
    relvol = vol / vol.rolling(63, min_periods=40).median().shift(1)
    fred_pit = load_fred(["DFF", "DGS10", "VIXCLS"], start=START, clock=clock)
    fred = fred_on_sessions(fred_pit, sessions)
    regimes = load_regimes(REGIMES, start=START, clock=clock).reindex(sessions)
    return SimpleNamespace(
        panel=panel,
        ret=ret,
        ts=ts,
        score=score,
        score_t_only=score_t_only,
        rv_cc=rv_cc,
        x_oo=x_oo,
        rv_oo=rv_oo,
        relvol=relvol,
        dff=fred["DFF"],
        dgs10=fred["DGS10"],
        vix=fred["VIXCLS"],
        regimes=regimes,
    )


def p7_inputs(ctx, look_id: str):
    """(score, returns) for run_look, which pairs score_t with returns_{t+1}. P7-2: the score at t
    with session t+1's close-to-close return. P7-1 / P7-3: the score known at t−1 with the open t →
    open t+1 return, i.e. the screen's fill (score at the close of t−1, open t to open t+1).
    """
    if look_id == "P7-2":
        return ctx.score[EQUITY], ctx.rv_cc[EQUITY]
    sc = ctx.score_t_only if look_id == "P7-3" else ctx.score
    return sc[EQUITY].shift(1), ctx.rv_oo[EQUITY]


# ---------------------------------------------------------------- helpers


def _desc(x):
    return cut(x, cutoff()).loc[SCORE_START:]


def _train(x):
    return cut(x, train_end()).loc[SCORE_START:]


def _cols(c: str) -> list:
    return [t for t in UNIVERSE if CLASS_OF[t] == c]


def _look(look_id: str):
    if not LOOKS_FILE.exists():
        return None
    rows = [
        r for r in json.loads(LOOKS_FILE.read_text()) if r.get("look_id") == look_id
    ]
    return rows[-1] if rows else None


def _look_outcome(look_id: str) -> Outcome:
    r = _look(look_id)
    if r is None:
        return Outcome("undecided", {}, f"{look_id} not run (eda.md §7)")
    nums = {
        k: r.get(k)
        for k in (
            "slope",
            "t",
            "p_value",
            "ic_mean",
            "n",
            "n_dates",
            "n_etfs",
            "bh_adjusted_p",
            "ledger_id",
        )
    }
    slope, p = r.get("slope"), r.get("p_value")
    if slope is not None and p is not None and slope > 0 and p <= 0.05:
        return Outcome("holds", nums, "slope > 0 with one-sided p ≤ 0.05")
    if slope is not None and slope <= 0:
        return Outcome("refuted", nums, "slope ≤ 0")
    return Outcome("undecided", nums, "slope > 0 but p > 0.05")


def _turn_volume_ratio(ctx, cols, lo=None, hi=None, state=1) -> pd.Series:
    rv = _desc(ctx.relvol[cols])
    st = ctx.ts["state"].reindex(rv.index)
    if lo is not None:
        rv, st = rv.loc[lo:hi], st.loc[lo:hi]
    return (rv[st == state].mean() / rv[st == 0].mean()).dropna()


def _window_changes(ctx, x: pd.Series, log: bool) -> pd.DataFrame:
    """Per turn m: change per session of x over P_m (close before P_m to its last session) and over
    T_m (last P_m session to last T_m session); dP − dT."""
    y = np.log(x) if log else x
    ts = ctx.ts
    sess = ts.index
    rows = []
    for m, g in ts[ts["turn"].notna()].groupby("turn"):
        p = g.index[g["state"] == -1]
        t = g.index[g["state"] == 1]
        if len(p) != 4 or len(t) != 7:
            continue
        k0 = sess.get_loc(p[0]) - 1
        if k0 < 0:
            continue
        a, b, c = y.iloc[k0], y.loc[p[-1]], y.loc[t[-1]]
        rows.append({"L": t[3], "dP": (b - a) / 4, "dT": (c - b) / 7})
    d = pd.DataFrame(rows).set_index("L").dropna()
    d["diff"] = d["dP"] - d["dT"]
    return _desc(d)


def _nw(x: pd.Series) -> dict:
    r = mean_nw(x.dropna(), lags=1)
    return {"mean": r["mean"], "t": r["t"], "n": int(x.notna().sum())}


def _funding_diff(ctx) -> pd.Series:
    """Per turn: mean DFF on k ∈ [−3, 0] minus mean on the same month's other sessions, bp."""
    ts = _desc(ctx.ts)
    dff = ctx.dff.reindex(ts.index)
    month = ts.index.to_period("M")
    rows = {}
    for m in month.unique():
        sel = month == m
        g, v = ts[sel], dff[sel]
        end = v[(g["state"] == 1) & (g["k"] <= 0)]
        oth = v[g["state"] == 0]
        if len(end) == 4 and len(oth) >= 3:
            rows[g.index[-1]] = (end.mean() - oth.mean()) * 100
    return pd.Series(rows).dropna()


def _zero(ctx, idx) -> pd.Series:
    return ctx.regimes["zero_rates"].reindex(idx).fillna(0).astype(bool)


# ---------------------------------------------------------------- checks (plan §2, in order)


@eda_check(
    link="who",
    implication="Cash demand at month-end lifts the overnight funding rate on the month's last sessions",
    refuted_if="below 0 with t ≤ −2 outside zero_rates",
)
def funding_rate_at_month_end(ctx):
    d = _funding_diff(ctx)
    z = _zero(ctx, d.index)
    out = _nw(d[~z])
    nums = {
        "outside_zero_bp": round(out["mean"], 2),
        "outside_zero_t": round(out["t"], 2),
        "n_outside": out["n"],
        "inside_zero_bp": round(_nw(d[z])["mean"], 2),
        "n_inside": int(z.sum()),
        "by_period_outside_zero": {
            k: {
                "bp": round(_nw(d[~z].loc[lo:hi])["mean"], 2),
                "t": round(_nw(d[~z].loc[lo:hi])["t"], 2),
                "n": _nw(d[~z].loc[lo:hi])["n"],
            }
            for k, (lo, hi) in PERIODS.items()
        },
    }
    if out["mean"] < 0 and out["t"] <= -2:
        return Outcome("refuted", nums, "the funding rate is lower at month-end")
    ok = out["mean"] > 0 and out["t"] >= 2
    return Outcome("holds" if ok else "undecided", nums, "above 0 with t ≥ 2?")


@eda_check(
    link="pressure",
    implication="The selling and the investing are traded around the turn, so volume is higher in the turn window",
    refuted_if="T / other below 0.97",
)
def turn_volume(ctx):
    rt = _turn_volume_ratio(ctx, EQUITY)
    rp = _turn_volume_ratio(ctx, EQUITY, state=-1)
    nums = {
        "n_etfs": len(rt),
        "median_T_over_other": round(float(rt.median()), 3),
        "median_P_over_other": round(float(rp.median()), 3),
        "share_etfs_T_above_1": round(float((rt > 1).mean()), 3),
        "T_by_period": {
            k: round(float(_turn_volume_ratio(ctx, EQUITY, lo, hi).median()), 3)
            for k, (lo, hi) in PERIODS.items()
        },
    }
    if rt.median() < 0.97:
        return Outcome("refuted", nums, "the turn window trades less")
    return Outcome(
        "holds" if rt.median() >= 1.02 else "undecided", nums, "median ratio ≥ 1.02?"
    )


@eda_check(
    link="trace",
    implication="Selling to raise cash lifts Treasury yields before the turn; they fall back in the turn window",
    refuted_if="difference below 0 with t ≤ −1",
)
def yields_rise_before_turn(ctx):
    d = _window_changes(ctx, ctx.dgs10, log=False) * 100  # bp a session
    full = _nw(d["diff"])
    nums = {
        "n_turns": full["n"],
        "mean_dP_bp_per_session": round(float(d["dP"].mean()), 3),
        "mean_dT_bp_per_session": round(float(d["dT"].mean()), 3),
        "diff_mean_bp": round(full["mean"], 3),
        "diff_t": round(full["t"], 2),
        "by_period": {
            k: {
                "mean": round(_nw(d["diff"].loc[lo:hi])["mean"], 3),
                "t": round(_nw(d["diff"].loc[lo:hi])["t"], 2),
                "n": _nw(d["diff"].loc[lo:hi])["n"],
            }
            for k, (lo, hi) in PERIODS.items()
        },
    }
    if full["mean"] < 0 and full["t"] <= -1:
        return Outcome("refuted", nums, "yields fall before the turn relative to after")
    ok = full["mean"] > 0 and full["t"] >= 2
    return Outcome("holds" if ok else "undecided", nums, "difference > 0 with t ≥ 2?")


@eda_check(
    link="trace",
    implication="Implied volatility rises under the selling and falls when the inflows arrive",
    refuted_if="difference above 0 with t ≥ 1",
)
def vix_falls_at_turn(ctx):
    d = _window_changes(ctx, ctx.vix, log=True)
    # the check's difference is T minus P (the plan's sign), i.e. −(dP − dT)
    x = -d["diff"]
    full = _nw(x)
    nums = {
        "n_turns": full["n"],
        "mean_dP_logpts_per_session": round(float(d["dP"].mean()), 5),
        "mean_dT_logpts_per_session": round(float(d["dT"].mean()), 5),
        "diff_T_minus_P": round(full["mean"], 5),
        "diff_t": round(full["t"], 2),
        "by_period": {
            k: {
                "mean": round(_nw(x.loc[lo:hi])["mean"], 5),
                "t": round(_nw(x.loc[lo:hi])["t"], 2),
                "n": _nw(x.loc[lo:hi])["n"],
            }
            for k, (lo, hi) in PERIODS.items()
        },
    }
    if full["mean"] > 0 and full["t"] >= 1:
        return Outcome("refuted", nums, "VIX rises in T relative to P")
    ok = full["mean"] < 0 and full["t"] <= -2
    return Outcome("holds" if ok else "undecided", nums, "difference < 0 with t ≤ −2?")


@eda_check(
    link="returns",
    implication="The turn score predicts the equity ETFs' next holding return at the screen's fill",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_1_turn_open_to_open(ctx):
    return _look_outcome("P7-1")


@eda_check(
    link="returns",
    implication="The same at close-to-close; the gap to P7-1 is what the next-open fill loses",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_2_turn_close_to_close(ctx):
    return _look_outcome("P7-2")


@eda_check(
    link="returns",
    implication="The inflow side alone: the turn window against every other session, at the screen's fill",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_3_turn_window_alone(ctx):
    return _look_outcome("P7-3")


def _prior_gap_bp(delta: float, p_t: float, p_p: float) -> float:
    """Gap a year (bp, at the 8% target) of a book long in T over a baseline at exposure p_t every
    session, when T sessions carry +δ/2 and P sessions −δ/2 (daily sd units)."""
    book = p_t * delta / 2
    base = p_t * (p_t - p_p) * delta / 2
    return (book - base) * 252 * VOL_TARGET * 1e4


@eda_check(
    link="returns",
    implication="The score is tradable at both cost rules",
    refuted_if="cost above the prior gap at both rules",
)
def score_shape_and_costs(ctx):
    s = _desc(ctx.score[EQUITY])
    shares = {
        k: round(float((s == v).sum().sum() / s.notna().sum().sum()), 3)
        for k, v in (("plus", 1), ("zero", 0), ("minus", -1))
    }
    pos = (s == 1).astype(float).where(s.notna())
    changes = pos.diff().abs().groupby(pos.index.year).sum().median(axis=1)
    per_year = float(changes.loc[2001:2024].median())
    meas = C076.measured_cost_frame(s.index, EQUITY)
    meas_med = float(meas.loc["2006":].median().median())
    sd = _desc(ctx.ret[EQUITY]).std()
    notional = float((VOL_TARGET / sd).median())
    gap = _prior_gap_bp(PRIOR_DELTA, shares["plus"], shares["minus"])
    cost5 = per_year * FLAT_COST_BP * notional
    costm = per_year * meas_med * notional
    # rule set 3's cost (owner decision DX95, 2026-12-07, after the first data run; the lead asked
    # for it in G73's power read): each ETF's measured one-way cost with a 2 bp floor
    meas_fl_med = float(meas.clip(lower=SET3_FLOOR_BP).loc["2006":].median().median())
    costf = per_year * meas_fl_med * notional
    nums = {
        **{f"share_{k}": v for k, v in shares.items()},
        "position_changes_a_year": per_year,
        "notional_per_unit_at_8pct": round(notional, 3),
        "measured_cost_median_equity_bp": round(meas_med, 2),
        "prior_gap_bp_a_year": round(gap, 1),
        "high_end_gap_bp_a_year": round(
            _prior_gap_bp(HIGH_DELTA, shares["plus"], shares["minus"]), 1
        ),
        "cost_bp_a_year_flat_5bp": round(cost5, 1),
        "cost_bp_a_year_measured": round(costm, 1),
        "measured_floor2_cost_median_equity_bp": round(meas_fl_med, 2),
        "cost_bp_a_year_measured_floor2": round(costf, 1),
    }
    if cost5 > gap and costm > gap:
        return Outcome(
            "refuted", nums, "at the prior gap, the trading costs more at both rules"
        )
    ok = 0.30 <= shares["plus"] <= 0.36 and 0.16 <= shares["minus"] <= 0.22
    return Outcome(
        "holds" if ok and costm < gap else "undecided",
        nums,
        "shares in range and measured cost under the prior gap?",
    )


def _power_draw(score, rv, k_cost, rng, delta, base_exposure):
    """One synthetic draw: shuffled whole dates + planted ±delta/2 on the holding the score points
    at. Returns P7-1's t, P7-3's t and, per cost rule, the cost-aware book's net gap (bp a year) and t.
    """
    idx = rv.index
    r = pd.DataFrame(
        rv.to_numpy()[rng.permutation(len(idx))], index=idx, columns=rv.columns
    )
    if delta:
        r = r + score.shift(1).fillna(0.0) * (delta / 2) * VOL_TARGET
    t1 = pooled_within(score, r.shift(-1), 1)["t"]
    t3 = pooled_within((score == 1).astype(float).where(score.notna()), r.shift(-1), 1)[
        "t"
    ]
    hold = (score.shift(1) == 1).astype(
        float
    )  # holding over r_t when the score at t−1 is +1
    n = r.notna().sum(axis=1)
    book = (hold * r).sum(axis=1) / n
    base = base_exposure * r.mean(axis=1)
    dpos = hold.diff().abs().fillna(0.0)
    out = {"t_p7_1": t1, "t_p7_3": t3}
    for tag, cbp in k_cost.items():
        cost = (dpos * cbp).sum(axis=1) / n / 1e4
        g = mean_nw(book - cost - base, lags=5)
        out[tag] = (g["mean"] * 252 * 1e4, g["t"])
    return out


@eda_check(
    link="returns",
    implication="The P7 reads and a cost-aware book can detect the prior effect",
    refuted_if="detection below 0.2 at the high end (δ = 0.08) for P7-1",
)
def power_at_prior(ctx):
    rv_all = cut(ctx.rv_oo[EQUITY], train_end()).loc[FIXED_FROM:]
    cols = [c for c in EQUITY if rv_all[c].notna().mean() > 0.99]
    rv = rv_all[cols].dropna()
    score = (
        ctx.score[cols].shift(1).reindex(rv.index)
    )  # P7-1's alignment (see p7_inputs)
    sd = cut(ctx.ret[cols], train_end()).loc[FIXED_FROM:].std()
    notional = VOL_TARGET / sd
    meas = C076.measured_cost_frame(rv.index, cols)
    k_cost = {
        "flat_5bp": pd.DataFrame(
            np.tile((FLAT_COST_BP * notional).to_numpy(), (len(rv), 1)),
            index=rv.index,
            columns=cols,
        ),
        "measured": meas * notional,
        # rule set 3's cost (DX95; added after the first data run at the lead's request): the
        # measured one-way cost with a 2 bp floor; set 3's no-trade band is not modelled here
        "measured_floor2": meas.clip(lower=SET3_FLOOR_BP) * notional,
    }
    expo = float((score.shift(1) == 1).mean().mean())
    rng = np.random.default_rng(SEED)
    res = {}
    z = 1.6449
    for delta in (0.0, PRIOR_DELTA, HIGH_DELTA):
        draws = [
            _power_draw(score, rv, k_cost, rng, delta, expo) for _ in range(N_DRAWS)
        ]
        t1 = np.array([d["t_p7_1"] for d in draws])
        t3 = np.array([d["t_p7_3"] for d in draws])
        cell = {
            "p7_1_detection": round(float((t1 > z).mean()), 3),
            "p7_1_median_t": round(float(np.median(t1)), 2),
            "p7_3_detection": round(float((t3 > z).mean()), 3),
        }
        for tag in k_cost:
            g = np.array([d[tag] for d in draws])
            cell[f"book_{tag}_detection"] = round(float((g[:, 1] > z).mean()), 3)
            cell[f"book_{tag}_median_net_gap_bp_a_year"] = round(
                float(np.median(g[:, 0])), 1
            )
        res[f"delta_{delta:g}"] = cell
    nums = {
        "sample": f"{rv.index[0].date()} to {rv.index[-1].date()}",
        "n_dates": len(rv),
        "n_etfs": len(cols),
        "draws": N_DRAWS,
        "book_exposure": round(expo, 3),
        "median_cost_bp_measured": round(float(meas.median().median()), 2),
        "median_cost_bp_measured_floor2": round(
            float(meas.clip(lower=SET3_FLOOR_BP).median().median()), 2
        ),
        "median_notional": round(float(notional.median()), 3),
        **res,
    }
    hi = res[f"delta_{HIGH_DELTA:g}"]["p7_1_detection"]
    if hi < 0.2:
        return Outcome("refuted", nums, "P7-1 cannot see even the high end")
    pr = res[f"delta_{PRIOR_DELTA:g}"]
    ok = (
        res["delta_0"]["p7_1_detection"] <= 0.05 + 0.03
        and pr["book_flat_5bp_detection"] <= pr["book_measured_detection"]
    )
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        "null rate near 0.05 and the flat 5 bp below the measured-cost rate?",
    )


@eda_check(
    link="failure:high_vol",
    implication="Daily noise swamps the gap in high volatility",
    refuted_if="— (descriptive)",
)
def noise_to_gap(ctx):
    r = _desc(ctx.ret[EQUITY])
    hv = ctx.regimes["high_vol"].reindex(r.index).fillna(0).astype(bool)
    sd_in, sd_out = r[hv].std(), r[~hv].std()
    ratio = float((sd_in / sd_out).median())
    gap_bp_day = 4.0  # the card's 4 bp a day, unscaled
    nums = {
        "median_sd_ratio_in_out": round(ratio, 2),
        "median_sd_in_bp": round(float(sd_in.median() * 1e4), 1),
        "median_sd_out_bp": round(float(sd_out.median() * 1e4), 1),
        "prior_gap_share_of_sd_in": round(gap_bp_day / float(sd_in.median() * 1e4), 3),
        "prior_gap_share_of_sd_out": round(
            gap_bp_day / float(sd_out.median() * 1e4), 3
        ),
        "high_vol_share_of_sessions": round(float(hv.mean()), 3),
    }
    return Outcome(
        "holds" if 1.5 <= ratio <= 2.5 else "undecided", nums, "ratio 1.5 to 2.5?"
    )


@eda_check(
    link="failure:equity_bear",
    implication="In bear markets redemptions and deleveraging swamp the inflows",
    refuted_if="— (descriptive)",
)
def bear_share_of_turns(ctx):
    st = _train(ctx.ts["state"])
    bear = ctx.regimes["equity_bear"].reindex(st.index).fillna(0).astype(bool)
    share = float(bear[st == 1].mean())
    d = _window_changes(ctx, ctx.vix, log=True)
    x = -d["diff"]
    db = ctx.regimes["equity_bear"].reindex(x.index).fillna(0).astype(bool)
    nums = {
        "share_T_sessions_in_bear": round(share, 3),
        "base_share_in_bear": round(float(bear.mean()), 3),
        "vix_diff_in_bear": round(float(x[db].mean()), 5),
        "vix_diff_out_bear": round(float(x[~db].mean()), 5),
        "n_turns_in_bear": int(db.sum()),
    }
    ok = 0.05 <= share <= 0.20 and nums["vix_diff_in_bear"] > nums["vix_diff_out_bear"]
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        "share 5%-20%, VIX difference less negative inside?",
    )


@eda_check(
    link="failure:zero_rates",
    implication="At zero rates cash is cheap to borrow, so payers borrow instead of selling",
    refuted_if="— (descriptive)",
)
def zero_rates_funding(ctx):
    f = _funding_diff(ctx)
    zf = _zero(ctx, f.index)
    y = _window_changes(ctx, ctx.dgs10, log=False)["diff"] * 100
    zy = _zero(ctx, y.index)
    tr = _train(ctx.ts)
    turns_last = tr[(tr["state"] == 1) & (tr["k"] == 0)].index
    nums = {
        "share_turns_in_zero_rates_train": round(
            float(_zero(ctx, turns_last).mean()), 3
        ),
        "funding_diff_bp_inside": round(float(f[zf].mean()), 2),
        "funding_diff_bp_outside": round(float(f[~zf].mean()), 2),
        "yield_diff_bp_inside": round(float(y[zy].mean()), 3),
        "yield_diff_t_inside": round(_nw(y[zy])["t"], 2),
        "yield_diff_bp_outside": round(float(y[~zy].mean()), 3),
        "yield_diff_t_outside": round(_nw(y[~zy])["t"], 2),
    }
    ok = (
        nums["funding_diff_bp_inside"] < nums["funding_diff_bp_outside"]
        and nums["yield_diff_bp_inside"] < nums["yield_diff_bp_outside"]
    )
    return Outcome("holds" if ok else "undecided", nums, "both smaller inside?")


@eda_check(
    link="failure:post_2021",
    implication="Cheaper trading and publication let arbitrage take the pattern, and the settlement cycle moved",
    refuted_if="— (descriptive)",
)
def settlement_and_era(ctx):
    y = _window_changes(ctx, ctx.dgs10, log=False)["diff"] * 100
    v = -_window_changes(ctx, ctx.vix, log=True)["diff"]
    out = {}
    for name, eras in (("settlement", SETTLEMENT), ("period", PERIODS)):
        out[name] = {
            k: {
                "n_turns": int(y.loc[lo:hi].notna().sum()),
                "volume_T_over_other": round(
                    float(_turn_volume_ratio(ctx, EQUITY, lo, hi).median()), 3
                ),
                "yield_diff_bp": round(float(y.loc[lo:hi].mean()), 3),
                "yield_t": round(_nw(y.loc[lo:hi])["t"], 2),
                "vix_diff": round(float(v.loc[lo:hi].mean()), 5),
                "vix_t": round(_nw(v.loc[lo:hi])["t"], 2),
            }
            for k, (lo, hi) in eras.items()
        }
    p = out["period"]
    ok = abs(p["2012-2021"]["yield_diff_bp"]) < abs(
        p["2000-2011"]["yield_diff_bp"]
    ) and abs(p["2012-2021"]["vix_diff"]) < abs(p["2000-2011"]["vix_diff"])
    return Outcome(
        "holds" if ok else "undecided",
        out,
        "yield and VIX differences smaller after 2012?",
    )


@eda_check(
    link="failure:pay_timing",
    implication="Biweekly pay and automatic investing spread inflows across the month",
    refuted_if="— (descriptive; not measurable)",
)
def contribution_timing_unobserved(ctx):
    a = _turn_volume_ratio(ctx, EQUITY, "2000-01-01", "2011-12-31").median()
    b = _turn_volume_ratio(ctx, EQUITY, "2012-01-01", "2025-09-30").median()
    return Outcome(
        "undecided",
        {
            "volume_T_over_other_2000_2011": round(float(a), 3),
            "volume_T_over_other_2012_2025": round(float(b), 3),
        },
        "not measurable: no history of plan contribution dates; a bound only",
    )


@eda_check(
    link="failure:non_equity",
    implication="The cash cycle should also show in bond ETFs, less in commodities",
    refuted_if="— (descriptive)",
)
def non_equity_classes(ctx):
    out = {}
    for c in CLASSES:
        r = _turn_volume_ratio(ctx, _cols(c))
        rp = _turn_volume_ratio(ctx, _cols(c), state=-1)
        out[c] = {
            "n_etfs": len(r),
            "volume_T_over_other": round(float(r.median()), 3),
            "volume_P_over_other": round(float(rp.median()), 3),
        }
    ok = (
        out["rates"]["volume_T_over_other"] > 1
        and out["credit"]["volume_T_over_other"] > 1
    )
    return Outcome("holds" if ok else "undecided", out, "rates and credit above 1?")


# ---------------------------------------------------------------- standard panels (P1, P4, P8)


def panel_p1(ctx) -> dict:
    ts = _desc(ctx.ts)
    turns = ts[(ts["state"] == 1) & (ts["k"] == 0)].index
    lens = ts[ts["turn"].notna()].groupby(["turn", "state"]).size().unstack()
    month = ts.index.to_period("M")
    n_m = pd.Series(1, index=ts.index).groupby(month).size()
    cal = {
        "n_turns": len(turns),
        "per_year_min_max": [
            int(pd.Series(turns.year).value_counts().min()),
            int(pd.Series(turns.year).value_counts().max()),
        ],
        "sessions_per_month_min_max": [int(n_m.min()), int(n_m.max())],
        "T_length_counts": lens[1.0].value_counts().to_dict() if 1.0 in lens else {},
        "P_length_counts": lens[-1.0].value_counts().to_dict() if -1.0 in lens else {},
        "last_session_day_of_month_min_max": [
            int(turns.day.min()),
            int(turns.day.max()),
        ],
    }
    s = _desc(ctx.score[EQUITY])
    aud = P.audit(
        {
            "ret": _desc(ctx.ret),
            "fred": _desc(
                pd.DataFrame({"DFF": ctx.dff, "DGS10": ctx.dgs10, "VIX": ctx.vix})
            ),
        },
        score=s,
    )
    st = ts["state"]
    dom = st.groupby(pd.cut(st.index.day, [0, 3, 7, 14, 21, 24, 31])).value_counts(
        normalize=True
    )
    return {
        "calendar": cal,
        "audit": aud,
        "state_by_day_of_month": {str(k): round(float(v), 3) for k, v in dom.items()},
    }


def panel_p4(ctx) -> dict:
    from knowledge.shared.eda import events as E

    st = _desc(ctx.ts["state"])
    reg = ctx.regimes.reindex(st.index)
    by_regime = {
        r: {
            "plus": round(float(reg.loc[st == 1, r].mean()), 3),
            "minus": round(float(reg.loc[st == -1, r].mean()), 3),
            "base": round(float(reg[r].mean()), 3),
        }
        for r in REGIMES
    }
    ev = E.load_events()
    ev = ev[pd.to_datetime(ev["date"]) >= SCORE_START]
    ts = _desc(ctx.ts)
    turns = ts[(ts["state"] == 1) & (ts["k"] == 0)].index
    in_event = {}
    for _, row in ev.iterrows():
        d0 = pd.Timestamp(row["date"])
        in_event[row["name"]] = int(
            (
                (turns >= d0 - pd.Timedelta(days=14))
                & (turns <= d0 + pd.Timedelta(days=14))
            ).sum()
        )
    by_year = {}
    for y in range(2000, 2026):
        r = _turn_volume_ratio(ctx, EQUITY, f"{y}-01-01", f"{y}-12-31")
        if len(r):
            by_year[y] = round(float(r.median()), 3)
    return {
        "state_share_by_regime": by_regime,
        "turns_within_14d_of_event": in_event,
        "turn_volume_ratio_by_year": by_year,
    }


def panel_p8(ctx) -> dict:
    sess = _desc(ctx.ts).index
    st_next = ctx.ts["state"].shift(-1).reindex(sess)  # the equity score's common value
    month = sess.to_period("M")
    pos = pd.Series(1, index=sess).groupby(month).cumcount()
    n_m = pd.Series(1, index=sess).groupby(month).transform("size")
    me = ((pos >= n_m - 3) | (pos <= 1)).astype(
        float
    )  # IDEA-006: last 3 + first 2 sessions
    month_end_next = me.shift(-1)
    c075 = _load("c075", "2026-12-07_eda_idea075_macro_announcement_days/checks.py")
    cal = c075.load_calendar()
    days = pd.DataFrame(
        {k: c075.on_sessions(cal[k]["date"], ctx.ts.index) for k in c075.KINDS}
    )
    ann_next = days.shift(-1).reindex(sess)
    c074 = _load("c074", "2026-12-07_eda_idea074_treasury_auction_cycle/checks.py")
    auctions = c074.load_auctions()
    tr_ret = ctx.ret[TREASURY].loc["2002-07-01":]
    s074 = c074.cycle_score(auctions, tr_ret)  # about r_{t+1}, like this score
    win = (s074 != 0).where(s074.notna())
    exp = C076.expirations(ctx.ts.index)
    ws = C076.week_state(ctx.ts.index, exp)["state"]
    others = {
        "month_end_next_006": month_end_next,
        "announcement_next_075": ann_next.max(axis=1),
        "FOMC_next": ann_next["FOMC"],
        "CPI_next": ann_next["CPI"],
        "NFP_next": ann_next["NFP"],
        "auction_window_any_074": win.max(axis=1).astype(float).reindex(sess),
        **{
            f"auction_window_{c}_074": win[c].astype(float).reindex(sess)
            for c in win.columns
        },
        "expiry_week_next_076": (ws.shift(-1) == 1).astype(float).reindex(sess),
        "week_after_next_076": (ws.shift(-1) == -1).astype(float).reindex(sess),
    }
    red = P.redundancy_ts(st_next, others)
    share = {}
    for name, o in others.items():
        share[name] = {
            "in_plus": round(float(o[st_next == 1].mean()), 3),
            "in_minus": round(float(o[st_next == -1].mean()), 3),
            "in_zero": round(float(o[st_next == 0].mean()), 3),
        }
    return {
        "corr_level": red["corr_level"].round(3).to_dict(),
        "r2_all": round(float(red.attrs.get("r2_all", float("nan"))), 3),
        "share_of_states_on_other_events": share,
    }


def hold_counts() -> dict:
    """DX38: counts only (never names); the same core list as IDEA-076."""
    return C076.hold_counts()
