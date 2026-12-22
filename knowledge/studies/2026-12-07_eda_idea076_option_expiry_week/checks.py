"""IDEA-076 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

2026-12-22 (G242): `expirations` fixed — the third Friday was the fourth in months that start on a Friday.

2026-12-07: written by Claude (researcher event-flows, plan G72) after the plan was committed and
pushed (8679591) and before any ETF return, volume, VIX value or event date was read.

The definitions (expiration day, expiration week W, week after A, cycle score, the two return
labels, vol scaling, equity set, prior, costs) are fixed in eda_plan.md; this file only codes them.
Descriptive rows read volume, VIX and second moments (standard deviations), never the mean ETF
return in W or A. The P7 rows read the records that ``run_looks.py`` wrote through
``predictive.run_look``. ``power_at_prior`` pairs the score with real returns whose dates are
shuffled (the link broken) plus a planted effect, never with the real ordering.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import yaml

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
ROOT = HERE.parents[2]
VOL_TARGET = 0.08 / np.sqrt(252)  # daily
VOL_LOOKBACK = 63
PRIOR_DELTA = 0.017  # W minus A, daily sd units (card prior)
HIGH_DELTA = 0.05
SOURCE_GAP_BP = 2.0  # the card's source gap, bp a day, unscaled
FLAT_COST_BP = 5.0
REGIMES = ["high_vol", "equity_bear", "zero_rates", "post_2021"]
N_DRAWS = 200
N_BOOT = 500
SEED = 20261207
LOOKS_FILE = HERE / "p7_looks.json"
START = pd.Timestamp("1999-01-01")  # a year of history before the first expiration
SCORE_START = pd.Timestamp("2000-01-03")
FIXED_FROM = pd.Timestamp("2006-01-03")  # power_at_prior: one fixed set of ETFs
ERA_START = pd.Timestamp("2012-01-03")  # P7-3
TREASURY = ["SHY", "IEI", "IEF", "TLT", "TIP"]  # IDEA-074's ETFs (P8)
PERIODS = {
    "2000-2011": ("2000-01-01", "2011-12-31"),
    "2012-2021": ("2012-01-01", "2021-12-31"),
    "2022-2025-09": ("2022-01-01", "2025-09-30"),
}

CLASS = {
    **dict.fromkeys(
        "ust_short ust_belly ust_intermediate ust_long ust_strips tips mbs munis us_aggregate".split(),
        "rates",
    ),
    **dict.fromkeys(
        "ig_credit hy_credit em_debt_usd em_local_debt floating_rate bank_loans convertibles preferreds".split(),
        "credit",
    ),
    **dict.fromkeys(
        "gold silver crude_oil copper agriculture broad_commodity natural_gas wheat platinum palladium".split(),
        "commodity",
    ),
}
CLASSES = ["equity", "rates", "credit", "commodity"]


def _core() -> list:
    u = yaml.safe_load((ROOT / "config" / "universe" / "core_etfs.yaml").read_text())
    return [e for e in u["etfs"] if e["role"] == "core"]


UNIVERSE = [e["ticker"] for e in _core()]
CLASS_OF = {e["ticker"]: CLASS.get(e["bucket"], "equity") for e in _core()}
EQUITY = [t for t in UNIVERSE if CLASS_OF[t] == "equity"]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, HERE.parent / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- calendar


def expirations(sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """One row per month: the expiration session E (third Friday, or the last session before it),
    whether it moved off a Friday, and whether the month is quarterly."""
    rows = []
    for m in pd.period_range(sessions[0], sessions[-1], freq="M"):
        start = pd.Timestamp(m.start_time)
        # 2026-12-22 correction (G242): `Week(weekday=4)` skips a week when the month starts on a Friday, which made
        # the fourth Friday of 45 of 309 months the "third"; the first Friday is the first date on or after day 1.
        first_friday = start + pd.Timedelta(days=(4 - start.weekday()) % 7)
        third = first_friday + pd.Timedelta(days=14)
        pos = sessions.searchsorted(third, side="right") - 1
        if pos < 0 or sessions[pos] < third - pd.Timedelta(days=4):
            continue  # no session in the expiration week (data gap): skip
        e = sessions[pos]
        rows.append(
            {
                "month": str(m),
                "E": e,
                "pos": int(pos),
                "moved": bool(e != third),
                "quarterly": m.month in (3, 6, 9, 12),
            }
        )
    out = pd.DataFrame(rows)
    return out[out["E"] >= SCORE_START].reset_index(drop=True)


def week_state(sessions: pd.DatetimeIndex, exp: pd.DataFrame) -> pd.DataFrame:
    """Per session: state (+1 in W, −1 in A, 0 else), the expiration month it belongs to, and
    whether that month is quarterly."""
    state = np.zeros(len(sessions))
    month = np.array([None] * len(sessions), dtype=object)
    quarterly = np.zeros(len(sessions), dtype=bool)
    weekstart = sessions.to_period("W-SUN")  # Monday-to-Sunday calendar weeks
    for _, r in exp.iterrows():
        p = r["pos"]
        w = [k for k in range(max(0, p - 6), p + 1) if weekstart[k] == weekstart[p]]
        a = list(range(p + 1, min(p + 6, len(sessions))))
        state[w] = 1
        state[a] = -1
        month[w + a] = r["month"]
        quarterly[w + a] = r["quarterly"]
    return pd.DataFrame(
        {"state": state, "month": month, "quarterly": quarterly}, index=sessions
    )


# ---------------------------------------------------------------- returns


def vol_scaled(ret: pd.DataFrame, lag: int = 1) -> pd.DataFrame:
    """r_t × target / sd of the previous 63 returns known ``lag`` sessions before t's start."""
    sd = ret.rolling(VOL_LOOKBACK, min_periods=VOL_LOOKBACK).std()
    return ret * (VOL_TARGET / sd.shift(lag))


def open_to_open(panel: dict, cols: list) -> pd.DataFrame:
    """x_t = adjusted open t / adjusted open t−1 − 1, adjusted open = open × TR / close, with TR
    the cumulated total return (the scale cancels)."""
    ret = panel["ret"][cols]
    tr = (1 + ret.fillna(0.0)).cumprod().where(ret.notna())
    adj = panel["open"][cols] * tr / panel["close"][cols]
    return adj / adj.shift(1) - 1.0


def fred_on_sessions(fred: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """PIT FRED (keyed by availability, lag 1 business day) moved back to the day observed: these
    rows describe the day, they are not trading inputs."""
    y = fred.copy()
    y.index = y.index - pd.offsets.BDay(1)
    return y.reindex(sessions)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(UNIVERSE, start=START, clock=clock)
    ret = panel["ret"][UNIVERSE].dropna(how="all")
    sessions = ret.index
    panel = {k: v.reindex(sessions) for k, v in panel.items()}
    exp = expirations(sessions)
    ws = week_state(sessions, exp)
    state_next = ws["state"].shift(-1)
    live_next = ret.shift(-1).notna()
    # s_{i,t}: the state of session t+1, for each ETF with a bar at t+1
    score = pd.DataFrame(
        np.repeat(state_next.to_numpy()[:, None], len(UNIVERSE), axis=1),
        index=sessions,
        columns=UNIVERSE,
    ).where(live_next)
    score.loc[score.index < SCORE_START - pd.Timedelta(days=7)] = np.nan
    rv_cc = vol_scaled(ret, lag=1)  # session t's return, sized at t−1
    x_oo = open_to_open(panel, UNIVERSE)  # open t−1 → open t
    rv_oo = vol_scaled(
        x_oo, lag=2
    )  # sized with returns known at t−2 (the score's date)
    vol = panel["volume"][UNIVERSE].where(panel["volume"][UNIVERSE] > 0)
    relvol = vol / vol.rolling(63, min_periods=40).median().shift(1)
    fred_pit = load_fred(["VIXCLS"], start=START, clock=clock)
    regimes = load_regimes(REGIMES, start=START, clock=clock).reindex(sessions)
    return SimpleNamespace(
        panel=panel,
        ret=ret,
        exp=exp,
        ws=ws,
        score=score,
        rv_cc=rv_cc,
        x_oo=x_oo,
        rv_oo=rv_oo,
        relvol=relvol,
        vix=fred_on_sessions(fred_pit, sessions)["VIXCLS"],
        regimes=regimes,
    )


def p7_inputs(ctx, look_id: str):
    """(score, returns) for run_look, which pairs score_t with returns_{t+1}. P7-2: the score at t
    with session t+1's close-to-close return. P7-1 / P7-3: the score known at t−1 with the open t →
    open t+1 return, i.e. the screen's fill (score at the close of t−1, open t to open t+1).
    """
    if look_id == "P7-2":
        return ctx.score[EQUITY], ctx.rv_cc[EQUITY]
    s, r = ctx.score[EQUITY].shift(1), ctx.rv_oo[EQUITY]
    if look_id == "P7-3":
        s, r = s.loc[ERA_START:], r.loc[ERA_START:]
    return s, r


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


def _look_outcome(look_id: str, can_refute: bool = True) -> Outcome:
    r = _look(look_id)
    if r is None:
        return Outcome("undecided", {}, f"{look_id} not run yet (run_looks.py)")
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
    if can_refute and slope is not None and slope <= 0:
        return Outcome("refuted", nums, "slope ≤ 0")
    return Outcome(
        "undecided",
        nums,
        "slope > 0 but p > 0.05"
        if (slope or 0) > 0
        else "slope ≤ 0 (failure-condition read)",
    )


def _expiry_day_ratios(ctx, cols, lo=None, hi=None) -> pd.DataFrame:
    """Per ETF: median relative volume on expiration days over other Fridays, monthly (all) and
    quarterly apart."""
    rv = _desc(ctx.relvol[cols])
    if lo is not None:
        rv = rv.loc[lo:hi]
    E = set(ctx.exp["E"])
    Q = set(ctx.exp.loc[ctx.exp["quarterly"], "E"])
    is_e = rv.index.isin(list(E))
    is_q = rv.index.isin(list(Q))
    fri = (rv.index.dayofweek == 4) & ~is_e
    out = pd.DataFrame(
        {
            "all": rv[is_e].median() / rv[fri].median(),
            "monthly_only": rv[is_e & ~is_q].median() / rv[fri].median(),
            "quarterly": rv[is_q].median() / rv[fri].median(),
            "n_e": rv[is_e].notna().sum(),
        }
    )
    return out[out["n_e"] >= 12]


def _week_volume_ratio(ctx, cols, lo=None, hi=None) -> pd.Series:
    rv = _desc(ctx.relvol[cols])
    st = ctx.ws["state"].reindex(rv.index)
    if lo is not None:
        rv, st = rv.loc[lo:hi], st.loc[lo:hi]
    return (rv[st == 1].mean() / rv[st == -1].mean()).dropna()


def _vix_week_changes(ctx) -> pd.DataFrame:
    """Per expiration month: log VIX change over W (close before W to E) and over A (E to the last
    A session)."""
    v = np.log(ctx.vix)
    ws = ctx.ws
    rows = []
    sess = ws.index
    for _, r in ctx.exp.iterrows():
        m = r["month"]
        w = sess[(ws["month"] == m) & (ws["state"] == 1)]
        a = sess[(ws["month"] == m) & (ws["state"] == -1)]
        if not len(w) or not len(a):
            continue
        k0 = sess.get_loc(w[0]) - 1
        if k0 < 0:
            continue
        rows.append(
            {
                "E": r["E"],
                "dW": v.iloc[sess.get_loc(w[-1])] - v.iloc[k0],
                "dA": v.loc[a[-1]] - v.loc[w[-1]],
            }
        )
    d = pd.DataFrame(rows).set_index("E").dropna()
    d["diff"] = d["dW"] - d["dA"]
    return _desc(d)


def _sd_ratio(rv: pd.DataFrame, st: pd.Series) -> float:
    a = rv[st == 1].stack()
    b = rv[st == -1].stack()
    return float(a.std() / b.std())


# ---------------------------------------------------------------- checks (plan §2, in order)


@eda_check(
    link="who",
    implication="Market makers and index funds trade on the expiration day, so volume concentrates there",
    refuted_if="median ratio below 1.0",
)
def expiry_day_volume(ctx):
    r = _expiry_day_ratios(ctx, EQUITY)
    by_year = {}
    for y in range(2000, 2026):
        ry = _expiry_day_ratios(ctx, EQUITY, f"{y}-01-01", f"{y}-12-31")
        if len(ry):
            by_year[y] = round(float(ry["all"].median()), 3)
    med = r.median()
    nums = {
        "n_etfs": len(r),
        "median_ratio_all": round(float(med["all"]), 3),
        "median_ratio_monthly_only": round(float(med["monthly_only"]), 3),
        "median_ratio_quarterly": round(float(med["quarterly"]), 3),
        "share_etfs_above_1": round(float((r["all"] > 1).mean()), 3),
        "median_by_year": by_year,
    }
    if med["all"] < 1.0:
        return Outcome("refuted", nums, "expiration days trade less than other Fridays")
    ok = med["all"] >= 1.1 and med["quarterly"] > med["monthly_only"]
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        "median ratio ≥ 1.1 and quarterly above monthly?",
    )


@eda_check(
    link="pressure",
    implication="The hedges are traded over the expiration week, so its volume is above the week after's",
    refuted_if="ratio below 0.97",
)
def expiry_week_volume(ctx):
    r = _week_volume_ratio(ctx, EQUITY)
    by_period = {
        k: round(float(_week_volume_ratio(ctx, EQUITY, lo, hi).median()), 3)
        for k, (lo, hi) in PERIODS.items()
    }
    nums = {
        "n_etfs": len(r),
        "median_ratio": round(float(r.median()), 3),
        "share_etfs_above_1": round(float((r > 1).mean()), 3),
        "median_by_period": by_period,
    }
    if r.median() < 0.97:
        return Outcome("refuted", nums, "the expiration week trades less")
    return Outcome(
        "holds" if r.median() >= 1.02 else "undecided", nums, "median ratio ≥ 1.02?"
    )


@eda_check(
    link="trace",
    implication="Implied volatility falls over the expiration week (the expiring risk is released)",
    refuted_if="difference above 0 with t ≥ 1",
)
def vix_falls_in_expiry_week(ctx):
    d = _vix_week_changes(ctx)
    full = mean_nw(d["diff"], lags=1)
    nums = {
        "n_months": len(d),
        "mean_dW_logpts": round(float(d["dW"].mean()), 4),
        "mean_dA_logpts": round(float(d["dA"].mean()), 4),
        "diff_mean": round(full["mean"], 4),
        "diff_t": round(full["t"], 2),
        "by_period": {
            k: {
                "mean": round(mean_nw(d["diff"].loc[lo:hi], lags=1)["mean"], 4),
                "t": round(mean_nw(d["diff"].loc[lo:hi], lags=1)["t"], 2),
                "n": int(d["diff"].loc[lo:hi].notna().sum()),
            }
            for k, (lo, hi) in PERIODS.items()
        },
    }
    if full["mean"] > 0 and full["t"] >= 1:
        return Outcome("refuted", nums, "VIX rises in W relative to A")
    ok = full["mean"] < 0 and full["t"] <= -2
    return Outcome("holds" if ok else "undecided", nums, "difference < 0 with t ≤ −2?")


@eda_check(
    link="trace",
    implication="Realised volatility is lower in the expiration week (market makers long gamma pin prices)",
    refuted_if="ratio above 1.05",
)
def vol_damped_in_expiry_week(ctx):
    rv = _desc(ctx.rv_cc[EQUITY])
    st = ctx.ws["state"].reindex(rv.index)
    pooled = _sd_ratio(rv, st)
    per_etf = (rv[st == 1].std() / rv[st == -1].std()).dropna()
    months = ctx.ws["month"].reindex(rv.index)
    groups = {m: rv.index[months == m] for m in months.dropna().unique()}
    keys = list(groups)
    rng = np.random.default_rng(SEED)
    boot = []
    for _ in range(N_BOOT):
        pick = rng.choice(len(keys), len(keys), replace=True)
        idx = np.concatenate([groups[keys[k]].to_numpy() for k in pick])
        sub = rv.loc[idx]
        boot.append(_sd_ratio(sub, st.loc[idx]))
    lo, hi = np.percentile(boot, [5, 95])
    nums = {
        "pooled_ratio": round(pooled, 3),
        "band_90": [round(float(lo), 3), round(float(hi), 3)],
        "median_etf_ratio": round(float(per_etf.median()), 3),
        "share_etfs_below_1": round(float((per_etf < 1).mean()), 3),
        "by_period": {
            k: round(
                _sd_ratio(rv.loc[a:b], st.loc[a:b]),
                3,
            )
            for k, (a, b) in PERIODS.items()
        },
    }
    if pooled > 1.05:
        return Outcome("refuted", nums, "W is more volatile than A")
    ok = 0.85 <= pooled <= 0.98
    return Outcome("holds" if ok else "undecided", nums, "pooled ratio 0.85 to 0.98?")


@eda_check(
    link="returns",
    implication="The cycle score predicts the equity ETFs' next holding return at the screen's fill",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_1_cycle_open_to_open(ctx):
    return _look_outcome("P7-1")


@eda_check(
    link="returns",
    implication="The same at close-to-close; the gap to P7-1 is what the next-open fill loses",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_2_cycle_close_to_close(ctx):
    return _look_outcome("P7-2")


@eda_check(
    link="failure:post_2021",
    implication="P7-1 in 2012-2021, when weekly options spread expiries over every week",
    refuted_if="— (a smaller or zero slope is the failure condition)",
    tier="predictive",
)
def p7_3_weekly_options_era(ctx):
    return _look_outcome("P7-3", can_refute=False)


def measured_cost_frame(index: pd.DatetimeIndex, cols: list) -> pd.DataFrame:
    """G70's one-way cost (bp) per ETF and session's year; years before an ETF's first G70 year
    take that year's value, years after its last take the last."""
    c = pd.read_csv(HERE / "data" / "g70_costs_core.csv")
    tab = c.pivot(index="year", columns="ticker", values="cost_bp")
    years = range(min(index.year.min(), tab.index.min()), index.year.max() + 1)
    tab = tab.reindex(years).bfill().ffill()
    return pd.DataFrame(
        tab.reindex(columns=cols).loc[index.year].to_numpy(), index=index, columns=cols
    )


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
    meas = measured_cost_frame(s.index, EQUITY)
    meas_med = float(meas.loc["2006":].median().median())
    # the position at the 8% target is VOL_TARGET / sd of the ETF: notional per unit of book
    sd = _desc(ctx.ret[EQUITY]).std()
    notional = float((VOL_TARGET / sd).median())
    gap = PRIOR_DELTA / 2 * 5 * 12 * VOL_TARGET * 1e4  # bp a year at the vol target
    cost5 = per_year * FLAT_COST_BP * notional
    costm = per_year * meas_med * notional
    nums = {
        **{f"share_{k}": v for k, v in shares.items()},
        "position_changes_a_year": per_year,
        "notional_per_unit_at_8pct": round(notional, 3),
        "measured_cost_median_equity_bp": round(meas_med, 2),
        "prior_gap_bp_a_year": round(gap, 1),
        "cost_bp_a_year_flat_5bp": round(cost5, 1),
        "cost_bp_a_year_measured": round(costm, 1),
    }
    if cost5 > gap and costm > gap:
        return Outcome(
            "refuted", nums, "at the prior gap, the trading costs more at both rules"
        )
    ok = 0.20 <= shares["plus"] <= 0.26 and 0.20 <= shares["minus"] <= 0.26
    return Outcome(
        "holds" if ok and costm < gap else "undecided",
        nums,
        "shares 20%-26% and measured cost under the prior gap?",
    )


def _power_draw(score, rv, k_cost, rng, delta, base_exposure):
    """One synthetic draw: shuffled whole dates + planted ±delta/2 on the holding the score points
    at. Returns P7-1's t and, per cost rule, the cost-aware book's net gap mean (bp a year) and t.
    """
    idx = rv.index
    r = pd.DataFrame(
        rv.to_numpy()[rng.permutation(len(idx))], index=idx, columns=rv.columns
    )
    if delta:
        r = r + score.shift(1).fillna(0.0) * (delta / 2) * VOL_TARGET
    t1 = pooled_within(score, r.shift(-1), 1)["t"]
    hold = (score.shift(1) == 1).astype(
        float
    )  # holding over r_t when the score at t−1 is +1
    n = r.notna().sum(axis=1)
    book = (hold * r).sum(axis=1) / n
    base = base_exposure * r.mean(axis=1)
    dpos = hold.diff().abs().fillna(0.0)
    out = {"t_p7_1": t1}
    for tag, cbp in k_cost.items():
        cost = (dpos * cbp).sum(axis=1) / n / 1e4
        g = mean_nw(book - cost - base, lags=5)
        out[tag] = (g["mean"] * 252 * 1e4, g["t"])
    return out


@eda_check(
    link="returns",
    implication="The P7 reads and a cost-aware book can detect the prior effect",
    refuted_if="detection below 0.2 at the high end (δ = 0.05) for P7-1",
)
def power_at_prior(ctx):
    rv_all = cut(ctx.rv_oo[EQUITY], train_end()).loc[FIXED_FROM:]
    cols = [c for c in EQUITY if rv_all[c].notna().mean() > 0.99]
    rv = rv_all[cols].dropna()
    score = (
        ctx.score[cols].shift(1).reindex(rv.index)
    )  # P7-1's alignment (see p7_inputs)
    sd = cut(ctx.ret[cols], train_end()).loc[FIXED_FROM:].std()
    notional = VOL_TARGET / sd  # traded notional per unit of vol-targeted position
    meas = measured_cost_frame(rv.index, cols)
    k_cost = {
        "flat_5bp": pd.DataFrame(
            np.tile((FLAT_COST_BP * notional).to_numpy(), (len(rv), 1)),
            index=rv.index,
            columns=cols,
        ),
        "measured": meas * notional,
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
        cell = {"p7_1_detection": round(float((t1 > z).mean()), 3)}
        cell["p7_1_median_t"] = round(float(np.median(t1)), 2)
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
    nums = {
        "median_sd_ratio_in_out": round(ratio, 2),
        "median_sd_in_bp": round(float(sd_in.median() * 1e4), 1),
        "median_sd_out_bp": round(float(sd_out.median() * 1e4), 1),
        "source_gap_share_of_sd_in": round(
            SOURCE_GAP_BP / float(sd_in.median() * 1e4), 3
        ),
        "source_gap_share_of_sd_out": round(
            SOURCE_GAP_BP / float(sd_out.median() * 1e4), 3
        ),
        "high_vol_share_of_sessions": round(float(hv.mean()), 3),
    }
    return Outcome(
        "holds" if 1.5 <= ratio <= 2.5 else "undecided", nums, "ratio 1.5 to 2.5?"
    )


@eda_check(
    link="failure:equity_bear",
    implication="Puts expire in the money in bear markets, so the hedges are not bought back",
    refuted_if="— (descriptive)",
)
def bear_share_of_weeks(ctx):
    st = _train(ctx.ws["state"])
    bear = ctx.regimes["equity_bear"].reindex(st.index).fillna(0).astype(bool)
    share = float(bear[st == 1].mean())
    d = _vix_week_changes(ctx)
    db = ctx.regimes["equity_bear"].reindex(d.index).fillna(0).astype(bool)
    nums = {
        "share_W_sessions_in_bear": round(share, 3),
        "base_share_in_bear": round(float(bear.mean()), 3),
        "vix_diff_in_bear": round(float(d.loc[db, "diff"].mean()), 4),
        "vix_diff_out_bear": round(float(d.loc[~db, "diff"].mean()), 4),
        "n_months_in_bear": int(db.sum()),
    }
    ok = 0.10 <= share <= 0.30 and nums["vix_diff_in_bear"] > nums["vix_diff_out_bear"]
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        "share 10%-30%, VIX difference smaller (less negative) inside?",
    )


@eda_check(
    link="failure:post_2021",
    implication="Daily-expiry options (from 2022) dilute the monthly expiration",
    refuted_if="— (descriptive)",
)
def post_2021_share(ctx):
    late = ctx.exp[(ctx.exp["E"] > "2021-12-31") & (ctx.exp["E"] <= cutoff())]
    a = _expiry_day_ratios(ctx, EQUITY, "2012-01-01", "2021-12-31")["all"].median()
    b = _expiry_day_ratios(ctx, EQUITY, "2022-01-01", "2025-09-30")["all"].median()
    wa = _week_volume_ratio(ctx, EQUITY, "2012-01-01", "2021-12-31").median()
    wb = _week_volume_ratio(ctx, EQUITY, "2022-01-01", "2025-09-30").median()
    nums = {
        "expirations_2022_to_cutoff": len(late),
        "expiry_day_ratio_2012_2021": round(float(a), 3),
        "expiry_day_ratio_2022_2025": round(float(b), 3),
        "week_ratio_2012_2021": round(float(wa), 3),
        "week_ratio_2022_2025": round(float(wb), 3),
    }
    return Outcome(
        "holds" if b < a else "undecided", nums, "expiry-day ratio lower after 2021?"
    )


@eda_check(
    link="failure:dealer_sign",
    implication="The dealers' net position can change sign",
    refuted_if="— (descriptive; not measurable from free data)",
)
def dealer_sign_unobserved(ctx):
    r = _expiry_day_ratios(ctx, EQUITY)
    dv = (
        _desc(ctx.panel["close"][EQUITY]) * _desc(ctx.panel["volume"][EQUITY])
    ).median()
    terc = pd.qcut(dv.reindex(r.index), 3, labels=["low", "mid", "high"])
    by = r["all"].groupby(terc, observed=True).median().round(3).to_dict()
    return Outcome(
        "undecided",
        {
            "expiry_day_ratio_by_dollar_volume_tercile": {
                str(k): v for k, v in by.items()
            }
        },
        "not measurable: no option open interest by holder type; a bound only",
    )


@eda_check(
    link="failure:non_equity",
    implication="Option hedging is small outside equities",
    refuted_if="— (descriptive)",
)
def non_equity_classes(ctx):
    out = {}
    for c in CLASSES:
        cols = _cols(c)
        r = _expiry_day_ratios(ctx, cols)
        rv = _desc(ctx.rv_cc[cols])
        st = ctx.ws["state"].reindex(rv.index)
        out[c] = {
            "n_etfs": len(cols),
            "expiry_day_ratio": round(float(r["all"].median()), 3),
            "sd_ratio_W_A": round(_sd_ratio(rv, st), 3),
        }
    eq = out["equity"]["expiry_day_ratio"]
    nearer = all(
        abs(out[c]["expiry_day_ratio"] - 1) < abs(eq - 1)
        for c in ("rates", "credit", "commodity")
    )
    return Outcome(
        "holds" if nearer else "undecided",
        out,
        "every other class's expiry-day ratio nearer 1 than equity's?",
    )


# ---------------------------------------------------------------- standard panels (P1, P4, P8)


def panel_p1(ctx) -> dict:
    exp = _desc(ctx.exp.set_index("E")).reset_index()
    ws = _desc(ctx.ws)
    lens = ws.groupby(["month", "state"]).size().unstack()
    cal = {
        "n_expirations": len(exp),
        "per_year_min_max": [
            int(exp.groupby(exp["E"].dt.year).size().min()),
            int(exp.groupby(exp["E"].dt.year).size().max()),
        ],
        "weekday_counts": exp["E"].dt.dayofweek.value_counts().to_dict(),
        "moved_off_friday": exp.loc[exp["moved"], "E"].dt.date.astype(str).tolist(),
        "W_length_counts": lens[1.0].value_counts().to_dict() if 1.0 in lens else {},
        "A_length_counts": lens[-1.0].value_counts().to_dict() if -1.0 in lens else {},
        "day_of_month_E_min_max": [
            int(exp["E"].dt.day.min()),
            int(exp["E"].dt.day.max()),
        ],
    }
    s = _desc(ctx.score[EQUITY])
    aud = P.audit(
        {"ret": _desc(ctx.ret), "vix": _desc(ctx.vix.to_frame())},
        score=s,
    )
    st = _desc(ctx.ws["state"])
    dom = st.groupby(pd.cut(st.index.day, [0, 7, 14, 21, 28, 31])).value_counts(
        normalize=True
    )
    return {
        "calendar": cal,
        "audit": aud,
        "state_by_day_of_month": {str(k): round(float(v), 3) for k, v in dom.items()},
    }


def panel_p4(ctx) -> dict:
    from knowledge.shared.eda import events as E

    st = _desc(ctx.ws["state"])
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
    in_event = {}
    for _, row in ev.iterrows():
        d0 = pd.Timestamp(row["date"])
        w = ctx.exp[
            (ctx.exp["E"] >= d0 - pd.Timedelta(days=14))
            & (ctx.exp["E"] <= d0 + pd.Timedelta(days=14))
        ]
        in_event[row["name"]] = len(w)
    by_year = {}
    for y in range(2000, 2026):
        ry = _expiry_day_ratios(ctx, EQUITY, f"{y}-01-01", f"{y}-12-31")
        if len(ry):
            by_year[y] = {
                "all": round(float(ry["all"].median()), 3),
                "quarterly": round(float(ry["quarterly"].median()), 3),
            }
    return {
        "state_share_by_regime": by_regime,
        "expirations_within_14d_of_event": in_event,
        "expiry_day_volume_ratio_by_year": by_year,
    }


def panel_p8(ctx) -> dict:
    sess = _desc(ctx.ws).index
    st_next = ctx.ws["state"].shift(-1).reindex(sess)  # the equity score's common value
    month = sess.to_period("M")
    pos = pd.Series(1, index=sess).groupby(month).cumcount()
    n_m = pd.Series(1, index=sess).groupby(month).transform("size")
    month_end_next = ((pos >= n_m - 4) | (pos <= 0)).astype(float)  # next session in it
    c075 = _load("c075", "2026-12-07_eda_idea075_macro_announcement_days/checks.py")
    cal = c075.load_calendar()
    days = pd.DataFrame(
        {k: c075.on_sessions(cal[k]["date"], ctx.ws.index) for k in c075.KINDS}
    )
    ann_next = days.shift(-1).reindex(sess)
    c074 = _load("c074", "2026-12-07_eda_idea074_treasury_auction_cycle/checks.py")
    auctions = c074.load_auctions()
    tr_ret = ctx.ret[TREASURY].loc["2002-07-01":]
    s074 = c074.cycle_score(auctions, tr_ret)  # about r_{t+1}, like this score
    auction_any = (s074.fillna(0) != 0).any(axis=1).astype(float).reindex(sess)
    others = {
        "month_end_next": month_end_next,
        "announcement_next_075": ann_next.max(axis=1),
        "FOMC_next": ann_next["FOMC"],
        "CPI_next": ann_next["CPI"],
        "NFP_next": ann_next["NFP"],
        "auction_window_any_074": auction_any,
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
        "auction_any_from": str(auction_any.dropna().index[0].date()),
    }


def hold_counts() -> dict:
    """DX38: how many of the core ETFs carry the 30-day hold, by class, counts only (never names)."""
    try:
        from core.universe import TradableRegistry

        reg = TradableRegistry.load()
        if not reg.available:
            return {"available": False}
        holds = reg.hold_map(UNIVERSE)
        return {
            "available": True,
            **{
                c: {
                    "free": sum(1 for t in _cols(c) if t not in holds),
                    "with_hold": sum(1 for t in _cols(c) if t in holds),
                }
                for c in CLASSES
            },
        }
    except Exception as exc:  # noqa: BLE001 — reported, not raised
        return {"available": False, "error": type(exc).__name__}


# ---------------------------------------------------------------- post hoc (after the first data run)


@eda_check(
    link="returns",
    implication="A narrower design, the quarterly expirations alone (index rebalance + quad witching), "
    "is better powered than the monthly cycle",
    refuted_if="P7-1-style detection at δ = 0.05 below 0.20 (no powered read in reach: the stop rule's "
    "second attempt)",
    post_hoc=True,
)
def power_quarterly_post_hoc(ctx):
    """Post hoc (written after the first data run, marked so in eda.md): the power of the same
    P7-1 statistic when the score is non-zero only around the 88 quarterly expirations of the
    training period. Shuffled whole dates plus a planted effect, as power_at_prior; no real
    ordering of returns is read."""
    rv_all = cut(ctx.rv_oo[EQUITY], train_end()).loc[FIXED_FROM:]
    cols = [c for c in EQUITY if rv_all[c].notna().mean() > 0.99]
    rv = rv_all[cols].dropna()
    q_next = ctx.ws["quarterly"].shift(-1).fillna(False).astype(bool)
    sq = ctx.score[cols].where(q_next, 0.0).where(ctx.score[cols].notna())
    score = sq.shift(1).reindex(rv.index)
    rng = np.random.default_rng(SEED + 1)
    out = {"n_dates": len(rv), "n_etfs": len(cols), "draws": N_DRAWS}
    z = 1.6449
    for delta in (0.0, PRIOR_DELTA, HIGH_DELTA, 0.10):
        t = []
        for _ in range(N_DRAWS):
            r = pd.DataFrame(
                rv.to_numpy()[rng.permutation(len(rv))], index=rv.index, columns=cols
            )
            if delta:
                r = r + score.shift(1).fillna(0.0) * (delta / 2) * VOL_TARGET
            t.append(pooled_within(score, r.shift(-1), 1)["t"])
        out[f"delta_{delta:g}_detection"] = round(float((np.array(t) > z).mean()), 3)
    hi = out[f"delta_{HIGH_DELTA:g}_detection"]
    return Outcome(
        "refuted" if hi < 0.2 else "holds",
        out,
        "quarterly-only detection at δ = 0.05 below 0.20" if hi < 0.2 else "powered",
    )
