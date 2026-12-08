"""IDEA-080 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

2026-12-08: written by Claude (researcher afml-etf-meta for the event-flows theme, plan G78), with the
definitions fixed in eda_plan.md.
- The cycle table comes from straddles.py (data/cycles.csv); the daily vol paths from daily_vol.py
  (data/daily_vol.csv).
- The hedged P&L is the target: only the P7 rows, power_at_prior (its link to the score broken) and
  the P8 row after P7-1 read it. Its columns exist only for cycles ending by 2021-12-31.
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
from knowledge.shared.eda.data import cut, cutoff, load_fred, load_regimes, train_end
from knowledge.shared.eda.stats import mean_nw, ols_hac

HERE = Path(__file__).resolve().parent
CYCLES = HERE / "data" / "cycles.csv"
DAILY = HERE / "data" / "daily_vol.csv"
OI_FILE = HERE / "data" / "open_interest.csv"
LOOKS_FILE = HERE / "p7_looks.json"
DETAIL_FILE = HERE / "data" / "p7_detail.json"
REGIMES = [
    "rates_falling",
    "rates_rising",
    "hiking_cycle",
    "vol_spike",
    "stock_bond_corr_positive",
    "zero_rates",
]
PERIODS = {
    "2010-2016": ("2010-01-01", "2016-12-31"),
    "2017-2021": ("2017-01-01", "2021-12-31"),
    "2022-2025-09": ("2022-01-01", "2025-09-30"),
}
IS = ("2010-07-01", "2016-12-31")  # in-sample half of training (by cycle exit)
OOS = ("2017-01-01", "2021-12-31")  # out-of-sample half of training
SEED_CYCLES = 12
N_DRAWS = 500
SEED = 20261208 + 80
PRIOR_SHARE = 0.10  # always-on: mean of 10% of the entry premium a cycle, net of 1x
HIGH_SHARE = 0.20
PRIOR_RHO = 0.10
HIGH_RHO = 0.25
# crash legs inside training: the window a hold [E, X] must touch
CRASH = {
    "2011-08 US downgrade (2011-08-08)": ("2011-08-08", "2011-08-08"),
    "2013 taper tantrum (2013-05-22 to 06-30)": ("2013-05-22", "2013-06-30"),
    "2020 COVID (2020-02-19 to 03-23)": ("2020-02-19", "2020-03-23"),
}
SHOCKS = [
    "2011-08-08",
    "2020-03-09",
    "2023-03-10",
]  # flight-to-quality anchors (vol only)
ANNOUNCE_KINDS = ["FOMC", "CPI", "NFP"]


# ---------------------------------------------------------------- inputs


def _straddles_module():
    sp = importlib.util.spec_from_file_location("idea080_st", HERE / "straddles.py")
    st = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(st)
    return st


def zb_daily(clock=None) -> pd.DataFrame:
    """Rank-0 ZB: daily log settle change of the same contract (rolls never jump)."""
    f = _straddles_module().zb_futures("2009-12-01", clock or cutoff())
    piv = f.pivot_table(
        index="session_date", columns="raw_symbol", values="settle", aggfunc="last"
    )
    r0 = f[f["rank"] == 0].groupby("session_date")["raw_symbol"].first()
    ch = np.log(piv).diff()  # change since that contract's previous settle in the chain
    out = pd.DataFrame({"sym": r0})
    out["dlog"] = [ch.at[d, s] for d, s in r0.items()]
    out["settle"] = [piv.at[d, s] for d, s in r0.items()]
    return out


def load_calendar(clock=None) -> dict:
    """FOMC (scheduled), CPI and payroll dates from the lake macro calendar, cut at the clock."""
    from alpha_research.quant_data.paths import DataLakeConfig
    from alpha_research.quant_data.qconfig import QuantDataSettings

    settings = QuantDataSettings.from_env()
    root = (
        Path(DataLakeConfig(root=settings.data_lake_root).root)
        / "clean/official/events/us_macro/native"
    )
    when = pd.Timestamp(clock) if clock is not None else cutoff()
    out = {}
    for k in ANNOUNCE_KINDS:
        files = sorted((root / f"event={k}").rglob("*.parquet"))
        d = pd.concat([pd.read_parquet(x) for x in files], ignore_index=True)
        d["date"] = pd.to_datetime(d["date"]).dt.tz_localize(None).dt.normalize()
        d = d[d["date"] <= when]
        if k == "FOMC":
            d = d[d["scheduled"].astype(bool)]
        out[k] = pd.DatetimeIndex(sorted(d["date"].unique()))
    return out


def on_sessions(days: pd.DatetimeIndex, sessions: pd.DatetimeIndex) -> pd.Series:
    """1/0 per session: an event on a day without a session moves to the next session."""
    flag = pd.Series(0.0, index=sessions)
    pos = sessions.searchsorted(days.to_numpy())
    pos = pos[(pos < len(sessions)) & (days.to_numpy() >= sessions[0])]
    flag.iloc[np.unique(pos)] = 1.0
    return flag


def _asof(series, idx: pd.DatetimeIndex):
    return series.reindex(series.index.union(idx)).ffill().reindex(idx)


def _es_vrp() -> pd.Series:
    from alpha_research.quant_data.options.features import read_features

    f = read_features("iv_cm")
    f["reference_date"] = pd.to_datetime(f["reference_date"])
    f = f.sort_values(["reference_date", "date"]).drop_duplicates(
        "reference_date", keep="last"
    )
    return cut(f.set_index("reference_date")["vrp"] * 100, cutoff())


def expanding_median_flag(s: pd.Series, seed: int = SEED_CYCLES) -> pd.Series:
    """1 when s_m is above the median of s_1..s_{m-1}; NaN for the first `seed` cycles."""
    med = s.expanding().median().shift(1)
    flag = (s > med).astype(float)
    flag[s.isna()] = np.nan
    flag.iloc[:seed] = np.nan
    return flag


def build_context(clock=None):
    st = pd.read_csv(CYCLES)
    for c in ("S", "E", "X", "e_m"):
        st[c] = pd.to_datetime(st[c])
    st = st[st["X"] <= cutoff()].reset_index(drop=True)
    ok = st["status"] == "ok"
    st["timed"] = np.nan
    st.loc[ok, "timed"] = expanding_median_flag(st.loc[ok, "s"]).to_numpy()
    st["iv_S_pts"] = st["iv_S"] * 100
    st["rv_S_pts"] = st["rv_S"] * 100
    st["iv_entry_pts"] = st["iv_entry"] * 100
    fred = load_fred(
        ["VIXCLS", "DGS10", "DFF", "T10Y2Y", "T10YIE"], start="2008-01-01", clock=clock
    )
    regimes = load_regimes(REGIMES, start="2009-01-01", clock=clock)
    S_idx = pd.DatetimeIndex(st["S"])
    rS = _asof(regimes, S_idx)
    for c in REGIMES:
        st[f"reg_{c}"] = rS[c].to_numpy()
    fS = _asof(fred, S_idx)
    for c in fred.columns:
        st[c] = fS[c].to_numpy()
    es = _es_vrp()
    st["es_vrp_S"] = es.reindex(S_idx).to_numpy()
    daily = pd.read_csv(DAILY, parse_dates=["date"]).set_index("date")
    daily = cut(daily[daily["status"] == "ok"], cutoff())
    daily["iv_pts"] = daily["iv"] * 100
    daily["rv_pts"] = daily["rv21"] * 100
    daily_reg = _asof(regimes, daily.index)
    zb = cut(zb_daily(clock), cutoff())
    cal = load_calendar(clock)
    ann = pd.DataFrame({k: on_sessions(v, zb.index) for k, v in cal.items()})
    ann["any"] = (ann.sum(axis=1) > 0).astype(float)
    return SimpleNamespace(
        st=st,
        fred=fred,
        regimes=regimes,
        es_vrp=es,
        daily=daily,
        daily_reg=daily_reg,
        zb=zb,
        ann=ann,
        cal=cal,
    )


def ok_cycles(ctx, clock=None) -> pd.DataFrame:
    st = ctx.st[ctx.st["status"] == "ok"].copy()
    if clock is not None:
        st = st[st["X"] <= pd.Timestamp(clock)]
    return st.set_index("S")


def train(ctx) -> pd.DataFrame:
    return ok_cycles(ctx, train_end())


def _by_exit(x: pd.Series, tr: pd.DataFrame, lo, hi) -> pd.Series:
    m = (tr["X"] >= pd.Timestamp(lo)) & (tr["X"] <= pd.Timestamp(hi))
    return x[m.reindex(x.index).fillna(False).to_numpy()]


# ---------------------------------------------------------------- book measures (P7 output)


def book_stats(pi_bp: pd.Series) -> dict:
    """Cycle series in bp of notional: mean, sd, Sharpe, max drawdown, Calmar, skew, worst."""
    x = pi_bp.dropna()
    if len(x) < 6:
        return {"n": len(x)}
    cum = x.cumsum()
    dd = float((cum - cum.cummax()).min())
    ann = float(x.mean() * 12)
    nw = mean_nw(x, lags=1)
    idx = x.idxmin()
    return {
        "n": int(len(x)),
        "mean_bp": float(x.mean()),
        "sd_bp": float(x.std()),
        "t_nw": nw["t"],
        "sharpe_ann": float(x.mean() / x.std() * np.sqrt(12)) if x.std() > 0 else None,
        "ann_bp": ann,
        "max_dd_bp": dd,
        "calmar": float(ann / -dd) if dd < 0 else None,
        "skew": float(x.skew()),
        "worst_cycle_S": str(idx.date()) if hasattr(idx, "date") else str(idx),
        "worst_bp": float(x.min()),
        "hit_rate": float((x > 0).mean()),
    }


def crash_legs(tr: pd.DataFrame, values: pd.Series) -> dict:
    """Sum over the cycles whose hold [E, X] touches each crash window, and in cycles of carry."""
    out = {}
    avg = values.mean()
    for name, (a, b) in CRASH.items():
        m = (tr["E"] <= pd.Timestamp(b)) & (tr["X"] >= pd.Timestamp(a))
        r = values[m.reindex(values.index).fillna(False).to_numpy()]
        if len(r):
            v = float(r.sum())
            out[name] = {
                "cycles_entry": [str(d.date()) for d in tr.loc[r.index, "E"]],
                "bp": v,
                "cycles_of_average_carry": float(v / avg) if avg else None,
            }
    return out


def halves(series: pd.Series, tr: pd.DataFrame) -> dict:
    return {
        "in_sample_2010_07_2016_12": book_stats(_by_exit(series, tr, *IS)),
        "out_of_sample_2017_2021": book_stats(_by_exit(series, tr, *OOS)),
    }


# ---------------------------------------------------------------- look outcomes


def _look(look_id: str):
    if not LOOKS_FILE.exists():
        return None
    rows = [
        r for r in json.loads(LOOKS_FILE.read_text()) if r.get("look_id") == look_id
    ]
    return rows[-1] if rows else None


def _look_outcome(look_id: str, key: str) -> Outcome:
    r = _look(look_id)
    if r is None:
        return Outcome("undecided", {}, f"{look_id} not run (eda.md §7)")
    nums = {
        k: r.get(k)
        for k in (key, "t", "p_value", "ic_mean", "n", "bh_adjusted_p", "ledger_id")
    }
    v, p = r.get(key), r.get("p_value")
    if v is not None and p is not None and v > 0 and p <= 0.05:
        return Outcome("holds", nums, f"{key} > 0 with one-sided p ≤ 0.05")
    if v is not None and v <= 0:
        return Outcome("refuted", nums, f"{key} ≤ 0")
    return Outcome("undecided", nums, f"{key} > 0 but p > 0.05")


# ---------------------------------------------------------------- chain rows


def _local_day(ts: pd.Series) -> pd.Series:
    return (
        pd.to_datetime(ts, utc=True)
        .dt.tz_convert("America/Chicago")
        .dt.tz_localize(None)
        .dt.normalize()
    )


def open_interest(ctx) -> pd.DataFrame:
    """At each S_m: OZB open interest of the two nearest live expiries, the share within ±3% of F,
    and ZB futures open interest (ranks 0-1). OI publishes a day behind the settle, so it is read
    anchored on itself (a description, not a signal)."""
    if OI_FILE.exists():
        return pd.read_csv(OI_FILE, parse_dates=["S"]).set_index("S")
    from alpha_research.quant_data import lake

    st = ok_cycles(ctx, cutoff())
    fut = lake.get_futures_chain(
        ["ZB"],
        "2010-01-01",
        cutoff(),
        universe="cme_ext",
        columns=["raw_symbol", "rank", "open_interest"],
        pit_anchor="open_interest",
    )
    fut["d"] = pd.to_datetime(fut["reference_date"])
    fut["oi"] = pd.to_numeric(fut["open_interest"], errors="coerce")
    fut_oi = fut.groupby("d")["oi"].sum(min_count=1)
    rows = []
    for S, m in st.iterrows():
        c = lake.get_option_chain(
            "OZB",
            S,
            S,
            columns=["expiration", "strike", "open_interest"],
            pit_anchor="open_interest",
        )
        c = c[pd.to_datetime(c["reference_date"]) == S].copy()
        c["oi"] = pd.to_numeric(c["open_interest"], errors="coerce")
        c = c[c["oi"].notna()]
        if c.empty:
            continue
        c["exp_day"] = _local_day(c["expiration"])
        live = sorted(c.loc[c["exp_day"] > S, "exp_day"].unique())[:2]
        c = c[c["exp_day"].isin(live)]
        F = m["F_S"]
        tot = float(c["oi"].sum())
        near = float(c.loc[(c["strike"] / F - 1).abs() <= 0.03, "oi"].sum())
        rows.append(
            {
                "S": S,
                "opt_oi": tot,
                "near_share": near / tot if tot else np.nan,
                "fut_oi": float(fut_oi.get(S, np.nan)),
            }
        )
    oi = pd.DataFrame(rows).set_index("S")
    oi["opt_over_fut"] = oi["opt_oi"] / oi["fut_oi"]
    oi.to_csv(OI_FILE)
    return oi


@eda_check(
    link="who",
    implication="Duration hedgers keep a standing book of Treasury options",
    refuted_if="options OI near zero in most years (no standing buyer to pay a premium)",
)
def options_open_interest(ctx):
    oi = getattr(ctx, "oi", None)
    if oi is None:
        oi = ctx.oi = open_interest(ctx)
    if oi.empty:
        return Outcome("undecided", {}, "no open interest on the scoring sessions")
    by_year = oi.groupby(oi.index.year)[
        ["opt_oi", "opt_over_fut", "near_share"]
    ].median()
    share_above = float((by_year["opt_over_fut"] > 0.05).mean())
    share_zero = float((by_year["opt_over_fut"] < 0.01).mean())
    nums = {
        "cycles_with_oi": int(len(oi)),
        "median_opt_oi": float(oi["opt_oi"].median()),
        "median_opt_over_fut": float(oi["opt_over_fut"].median()),
        "median_near_share": float(oi["near_share"].median()),
        "share_years_above_5pct": share_above,
        "by_year": by_year.round(3).to_dict(),
    }
    if share_above > 0.5:
        return Outcome("holds", nums, "options OI above 5% of futures OI in most years")
    if share_zero > 0.5:
        return Outcome("refuted", nums, "options OI near zero in most years")
    return Outcome("undecided", nums, "between the lines")


@eda_check(
    link="pressure",
    implication="Buyers pay up for the side they fear: calls when bonds hedge equities, puts when the two fall together",
    refuted_if="— (descriptive)",
)
def skew_by_correlation_regime(ctx):
    st = ok_cycles(ctx, cutoff())
    rr = st["rr25_S"]
    inside = st["reg_stock_bond_corr_positive"] == 1
    d = ctx.daily
    reg = ctx.daily_reg["stock_bond_corr_positive"]
    rrd = d["rr25"] * 100
    nums = {
        "cycles_with_rr": int(rr.notna().sum()),
        "share_rr_above_0_outside": float((rr[~inside] > 0).mean()),
        "share_rr_above_0_inside": float((rr[inside] > 0).mean()),
        "mean_rr_outside_vol_pts": float(rr[~inside].mean()),
        "mean_rr_inside_vol_pts": float(rr[inside].mean()),
        "cycles_inside": int(inside.sum()),
        "daily_share_above_0_outside": float((rrd[reg == 0] > 0).mean()),
        "daily_share_above_0_inside": float((rrd[reg == 1] > 0).mean()),
        "daily_mean_outside": float(rrd[reg == 0].mean()),
        "daily_mean_inside": float(rrd[reg == 1].mean()),
        "rr_by_year_mean": rr.groupby(rr.index.year).mean().round(2).to_dict(),
    }
    if (
        nums["share_rr_above_0_outside"] > 0.5
        and nums["mean_rr_inside_vol_pts"] < nums["mean_rr_outside_vol_pts"]
    ):
        return Outcome(
            "holds",
            nums,
            "calls richer than puts on most cycles outside the regime, less so inside",
        )
    return Outcome("undecided", nums, "outside the expected pattern")


@eda_check(
    link="trace",
    implication="Implied vol stands above the vol the bond has just realised",
    refuted_if="share below 50%",
)
def implied_above_trailing(ctx):
    st = ok_cycles(ctx, cutoff())
    s = st["s"].dropna()
    reg = st.loc[s.index, [f"reg_{c}" for c in REGIMES]]
    share = float((s > 0).mean())
    d = ctx.daily["s"].dropna()
    nums = {
        "cycles": int(len(s)),
        "share_positive": share,
        "mean_vol_pts": float(s.mean()),
        "median_vol_pts": float(s.median()),
        "daily_share_positive": float((d > 0).mean()),
        "daily_mean_vol_pts": float(d.mean()),
        "daily_median_vol_pts": float(d.median()),
        "by_year_mean": s.groupby(s.index.year).mean().round(2).to_dict(),
        "by_year_share_positive": (s > 0)
        .groupby(s.index.year)
        .mean()
        .round(2)
        .to_dict(),
        "by_regime": {
            c: {
                "inside": float(s[reg[f"reg_{c}"] == 1].mean()),
                "outside": float(s[reg[f"reg_{c}"] == 0].mean()),
                "n_inside": int((reg[f"reg_{c}"] == 1).sum()),
            }
            for c in REGIMES
        },
    }
    if share > 0.65 and 0.5 <= nums["mean_vol_pts"] <= 2:
        return Outcome(
            "holds",
            nums,
            "positive on more than 65% of cycles, mean 0.5 to 2 vol points",
        )
    if share < 0.5:
        return Outcome("refuted", nums, "positive on fewer than half the cycles")
    return Outcome(
        "undecided",
        nums,
        "positive on 50% to 65% of cycles, or outside the expected size",
    )


def _ann_shares(zb: pd.DataFrame, ann: pd.DataFrame) -> dict:
    x = zb["dlog"].dropna()
    a = ann.reindex(x.index).fillna(0)
    v = x**2
    out = {}
    for k in ANNOUNCE_KINDS + ["any"]:
        on = a[k] == 1
        out[k] = {
            "share_sessions": float(on.mean()),
            "share_variance": float(v[on].sum() / v.sum()),
            "var_ratio_on_vs_off": float(v[on].mean() / v[~on].mean()),
        }
    return out


@eda_check(
    link="failure:announcement",
    implication="Scheduled announcement days carry a large share of the bond's variance, which implied vol prices",
    refuted_if="share no larger than their share of sessions",
)
def announcement_variance_share(ctx):
    zb, ann = ctx.zb.loc["2010-07-01":], ctx.ann
    allp = _ann_shares(zb, ann)
    by_year = {}
    for y, g in zb.groupby(zb.index.year):
        s = _ann_shares(g, ann)["any"]
        by_year[int(y)] = {k: round(v, 3) for k, v in s.items()}
    st = ok_cycles(ctx, cutoff())
    per_hold = []
    v = zb["dlog"] ** 2
    a = (ann["any"].reindex(v.index).fillna(0) == 1).to_numpy()
    for _, m in st.iterrows():
        w = (v.index > m["E"]) & (v.index <= m["X"])
        if v[w].sum() > 0:
            per_hold.append(float(v[w & a].sum() / v[w].sum()))
    nums = {
        "all": allp,
        "by_year_any": by_year,
        "per_hold_share_variance_median": float(np.median(per_hold)),
        "per_hold_share_variance_q25_q75": [
            float(np.quantile(per_hold, 0.25)),
            float(np.quantile(per_hold, 0.75)),
        ],
    }
    sv, ss = allp["any"]["share_variance"], allp["any"]["share_sessions"]
    if sv <= ss:
        return Outcome("refuted", nums, "no larger than their share of sessions")
    if 0.2 <= sv <= 0.4:
        return Outcome(
            "holds", nums, "announcement days carry 20% to 40% of the variance"
        )
    return Outcome(
        "undecided", nums, "above their session share but outside 20% to 40%"
    )


@eda_check(
    link="returns",
    implication="Selling the straddle every cycle earns after costs",
    refuted_if="mean ≤ 0",
    tier="predictive",
)
def p7_1_always_on(ctx):
    return _look_outcome("P7-1", "mean")


@eda_check(
    link="returns",
    implication="The richer implied vol is against realised vol at entry, the more the cycle earns",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_2_timing_slope(ctx):
    return _look_outcome("P7-2", "slope")


@eda_check(
    link="returns",
    implication="The timed book beats the always-on book at the same average exposure",
    refuted_if="difference ≤ 0",
    tier="predictive",
)
def p7_3_timed_vs_always(ctx):
    return _look_outcome("P7-3", "mean")


@eda_check(
    link="returns",
    implication="The score is usable and the costs are small next to the premium",
    refuted_if="costs at 1x above 10% of the premium",
)
def score_shape_and_costs(ctx):
    st = ok_cycles(ctx, cutoff())
    s = st["s"]
    c1 = st["cost1_pts"] / st["premium_pts"]
    nums = {
        "cycles": int(len(st)),
        "s_mean": float(s.mean()),
        "s_sd": float(s.std()),
        "s_quantiles": s.quantile([0.05, 0.25, 0.5, 0.75, 0.95]).round(2).to_dict(),
        "s_acf": {
            int(k): float(v)
            for k, v in P.acf(
                s.dropna().reset_index(drop=True), lags=range(1, 13)
            ).items()
        },
        "share_cycles_timed_sells": float(st["timed"].mean()),
        "premium_pts_by_year": st["premium_pts"]
        .groupby(st.index.year)
        .median()
        .round(2)
        .to_dict(),
        "premium_bp_by_year": st["premium_bp"]
        .groupby(st.index.year)
        .median()
        .round(0)
        .to_dict(),
        "premium_bp_median": float(st["premium_bp"].median()),
        "hedge_turnover_median": float(st["hedge_turnover"].median()),
        "cost1_share_of_premium_median": float(c1.median()),
        "cost2_share_of_premium_median": float((2 * c1).median()),
        "cost1_bp_median": float(st["cost1_bp"].median()),
        "option_ticks_share_of_cost1_median": float(
            (4 / 64 / st["cost1_pts"]).median()
        ),
    }
    if nums["cost1_share_of_premium_median"] < 0.04:
        return Outcome("holds", nums, "1x costs under 4% of the premium")
    if nums["cost1_share_of_premium_median"] > 0.10:
        return Outcome("refuted", nums, "1x costs above 10% of the premium")
    return Outcome("undecided", nums, "1x costs 4% to 10% of the premium")


def _t_mean(x: np.ndarray) -> float:
    return mean_nw(pd.Series(x), lags=1)["t"]


def _t_slope(y: np.ndarray, s: np.ndarray) -> float:
    fit = ols_hac(y, np.column_stack([np.ones(len(y)), s]), lags=1)
    return float(fit["beta"][1] / fit["se"][1]) if fit["se"][1] > 0 else float("nan")


def power(ctx, n_draws: int = N_DRAWS) -> dict:
    """Detection rates at planted effects (plan §2 power_at_prior). The real P&L enters demeaned
    (a) or shuffled across cycles (b, c), so its own mean and its link to the score stay unread.
    """
    tr = train(ctx)
    rng = np.random.default_rng(SEED)
    y = tr["pi_net1_bp"].to_numpy()
    prem = tr["premium_bp"].to_numpy()
    yd = y - y.mean()
    out = {
        "cycles": int(len(tr)),
        "a_always_on": {},
        "b_timing_slope": {},
        "c_timed_vs_always": {},
    }
    for share in (0.0, PRIOR_SHARE, HIGH_SHARE):
        hits = []
        for _ in range(n_draws):
            idx = rng.integers(0, len(yd), len(yd))
            x = yd[idx] + share * prem[idx]
            hits.append(_t_mean(x) >= 1.645)
        out["a_always_on"][f"{share:.2f}_of_premium"] = float(np.mean(hits))
    tr = tr[tr["s"].notna()]
    out["cycles_with_score"] = int(len(tr))
    y = tr["pi_net1_bp"].to_numpy()
    s = tr["s"].to_numpy()
    z = (s - s.mean()) / s.std()
    flag = tr["timed"].to_numpy()
    keep = ~np.isnan(flag)
    sd = y.std()
    for rho in (0.0, PRIOR_RHO, HIGH_RHO):
        beta = rho * sd / np.sqrt(1 - rho**2)
        hb, hc = [], []
        for _ in range(n_draws):
            ys = rng.permutation(y) + beta * z
            hb.append(_t_slope(ys, s) >= 1.645)
            f = flag[keep]
            d = f * ys[keep] - f.mean() * ys[keep]
            hc.append(_t_mean(d) >= 1.645)
        out["b_timing_slope"][f"rho_{rho:.2f}"] = float(np.mean(hb))
        out["c_timed_vs_always"][f"rho_{rho:.2f}"] = float(np.mean(hc))
    return out


@eda_check(
    link="returns",
    implication="The looks can detect the prior",
    refuted_if="(b) detection below 0.20 at 0.25 (the looks cannot see even the high end)",
)
def power_at_prior(ctx):
    pw = getattr(ctx, "pw", None)
    if pw is None:
        pw = ctx.pw = power(ctx)
    a = pw["a_always_on"][f"{PRIOR_SHARE:.2f}_of_premium"]
    b = pw["b_timing_slope"][f"rho_{PRIOR_RHO:.2f}"]
    nums = {**pw, "p7_1_at_prior": a, "p7_2_and_p7_3_at_prior": b}
    if pw["b_timing_slope"][f"rho_{HIGH_RHO:.2f}"] < 0.20:
        return Outcome("refuted", nums, "the timing looks cannot see even the high end")
    if a >= 0.20 and b >= 0.20:
        return Outcome(
            "holds", nums, "P7-1 and P7-2 detect the prior at least 0.20 of the time"
        )
    return Outcome("undecided", nums, "at least one look under 0.20 at the prior")


def _window(daily: pd.DataFrame, day: str, n: int = 30) -> pd.DataFrame:
    i = daily.index.searchsorted(pd.Timestamp(day))
    return daily.iloc[max(0, i - n) : i + n + 1]


@eda_check(
    link="failure:rates_falling",
    implication="A flight to quality makes realised bond vol jump above the implied sold",
    refuted_if="— (descriptive)",
)
def flight_to_quality_vol(ctx):
    st = ok_cycles(ctx, cutoff())
    d = ctx.daily
    nums = {"share_cycles_S_in_rates_falling": float(st["reg_rates_falling"].mean())}
    high_before = []
    for day in SHOCKS:
        w = _window(d, day)
        before = w.loc[: pd.Timestamp(day) - pd.Timedelta(days=1)]
        after = w.loc[pd.Timestamp(day) :]
        last_S = st[st.index < pd.Timestamp(day)]
        pct = None
        if len(last_S):
            s_last = last_S["s"].iloc[-1]
            hist = last_S["s"].iloc[:-1].dropna()
            pct = float((hist < s_last).mean()) if len(hist) else None
            high_before.append(bool(pct is not None and pct > 0.5))
        nums[day] = {
            "last_S": str(last_S.index[-1].date()) if len(last_S) else None,
            "last_S_score_percentile": pct,
            "s_before_mean": float(before["s"].mean()),
            "iv_before_mean": float(before["iv_pts"].mean()),
            "rv_before_mean": float(before["rv_pts"].mean()),
            "iv_after_max": float(after["iv_pts"].max()),
            "rv_after_max": float(after["rv_pts"].max()),
            "s_after_min": float(after["s"].min()),
        }
    if not any(high_before):
        return Outcome(
            "holds",
            nums,
            "the score was not high at the scoring session before any of the three",
        )
    return Outcome("undecided", nums, "the score was high before at least one of them")


@eda_check(
    link="failure:rates_rising",
    implication="In a sell-off or inflation shock realised vol stays above implied for months",
    refuted_if="— (descriptive)",
)
def selloff_vol(ctx):
    st = ok_cycles(ctx, cutoff())
    inside = st["reg_rates_rising"] == 1
    d = ctx.daily
    y22 = d.loc["2022-01-01":"2022-12-31"]
    by_month_22 = (
        y22.groupby(y22.index.month)[["iv_pts", "rv_pts", "s"]].mean().round(2)
    )
    by_period = {}
    for k, (a, b) in PERIODS.items():
        p = st.loc[a:b]
        by_period[k] = {
            "inside": float(p.loc[p["reg_rates_rising"] == 1, "s"].mean()),
            "outside": float(p.loc[p["reg_rates_rising"] == 0, "s"].mean()),
        }
    nums = {
        "share_cycles_S_inside": float(inside.mean()),
        "s_inside": float(st.loc[inside, "s"].mean()),
        "s_outside": float(st.loc[~inside, "s"].mean()),
        "by_period": by_period,
        "daily_2022_mean_s": float(y22["s"].mean()),
        "daily_2022_share_s_below_0": float((y22["s"] < 0).mean()),
        "daily_2022_by_month": by_month_22.to_dict(),
    }
    if nums["s_inside"] < nums["s_outside"] and nums["daily_2022_mean_s"] <= 0.5:
        return Outcome("holds", nums, "s smaller inside, near or below 0 through 2022")
    return Outcome("undecided", nums, "outside the expected pattern")


@eda_check(
    link="failure:hiking_cycle",
    implication="Policy uncertainty in a hiking cycle is priced and realised at each meeting",
    refuted_if="— (descriptive)",
)
def hiking_cycle_vol(ctx):
    st = ok_cycles(ctx, cutoff())
    inside = st["reg_hiking_cycle"] == 1
    zb = ctx.zb.loc["2010-07-01":]
    reg = _asof(ctx.regimes["hiking_cycle"], zb.index)
    fomc = {}
    for lab, m in (("inside", reg == 1), ("outside", reg == 0)):
        fomc[lab] = _ann_shares(zb[m.to_numpy()], ctx.ann)["FOMC"]
    nums = {
        "share_cycles_S_inside": float(inside.mean()),
        "s_inside": float(st.loc[inside, "s"].mean()),
        "s_outside": float(st.loc[~inside, "s"].mean()),
        "fomc_day_variance": fomc,
    }
    if nums["s_inside"] <= nums["s_outside"]:
        return Outcome("holds", nums, "s not larger inside a hiking cycle")
    return Outcome("undecided", nums, "s larger inside a hiking cycle")


@eda_check(
    link="failure:vol_spike",
    implication="In an equity crash both premia lose together, so the diversification fails",
    refuted_if="— (descriptive)",
)
def equity_stress_co_move(ctx):
    st = ok_cycles(ctx, cutoff())
    inside = st["reg_vol_spike"] == 1
    d = ctx.daily.join(ctx.es_vrp.rename("es_vrp"), how="inner")
    reg = ctx.daily_reg["vol_spike"].reindex(d.index)
    nums = {
        "share_cycles_S_inside": float(inside.mean()),
        "cycles_inside": int(inside.sum()),
        "corr_at_S_all": float(st["s"].corr(st["es_vrp_S"])),
        "corr_at_S_inside": float(st.loc[inside, "s"].corr(st.loc[inside, "es_vrp_S"]))
        if inside.sum() > 3
        else None,
        "daily_corr_all": float(d["s"].corr(d["es_vrp"])),
        "daily_corr_inside": float(
            d.loc[reg == 1, "s"].corr(d.loc[reg == 1, "es_vrp"])
        ),
        "daily_corr_outside": float(
            d.loc[reg == 0, "s"].corr(d.loc[reg == 0, "es_vrp"])
        ),
        "daily_sessions_inside": int((reg == 1).sum()),
    }
    if nums["daily_corr_inside"] > nums["daily_corr_outside"]:
        return Outcome(
            "holds", nums, "the two scores move together more inside vol_spike"
        )
    return Outcome("undecided", nums, "not more correlated inside vol_spike")


@eda_check(
    link="failure:stock_bond_corr_positive",
    implication="When bonds stop hedging equities, holders hedge more of their bond risk with options, and realised vol rises",
    refuted_if="— (descriptive)",
)
def correlation_regime_premium(ctx):
    st = ok_cycles(ctx, cutoff())
    inside = st["reg_stock_bond_corr_positive"] == 1
    d = ctx.daily
    reg = ctx.daily_reg["stock_bond_corr_positive"]
    nums = {
        "share_cycles_S_inside": float(inside.mean()),
        "iv_S_inside": float(st.loc[inside, "iv_S_pts"].mean()),
        "iv_S_outside": float(st.loc[~inside, "iv_S_pts"].mean()),
        "rv_S_inside": float(st.loc[inside, "rv_S_pts"].mean()),
        "rv_S_outside": float(st.loc[~inside, "rv_S_pts"].mean()),
        "s_inside": float(st.loc[inside, "s"].mean()),
        "s_outside": float(st.loc[~inside, "s"].mean()),
        "daily_iv_inside": float(d.loc[reg == 1, "iv_pts"].mean()),
        "daily_iv_outside": float(d.loc[reg == 0, "iv_pts"].mean()),
        "daily_s_inside": float(d.loc[reg == 1, "s"].mean()),
        "daily_s_outside": float(d.loc[reg == 0, "s"].mean()),
    }
    if nums["iv_S_inside"] > nums["iv_S_outside"]:
        return Outcome("holds", nums, "implied vol higher inside the regime")
    return Outcome("undecided", nums, "implied vol not higher inside")


@eda_check(
    link="failure:refinancing",
    implication="Refinancing waves make convexity hedgers trade duration in size and lift realised vol",
    refuted_if="— (descriptive)",
)
def refinancing_wave_vol(ctx):
    """A stand-in, not a measure: DGS10 more than 100 bp below its trailing 504-session high."""
    y = ctx.fred["DGS10"].dropna()
    refi = ((y.rolling(504, min_periods=400).max() - y) > 1.0).astype(float)
    d = ctx.daily
    rd = _asof(refi, d.index)
    st = ok_cycles(ctx, cutoff())
    rs = _asof(refi, pd.DatetimeIndex(st.index)).to_numpy()
    nums = {
        "stand_in": "DGS10 more than 100 bp below its trailing 504-session high",
        "share_cycles_S_inside": float((rs == 1).mean()),
        "rv_inside": float(d.loc[rd == 1, "rv_pts"].mean()),
        "rv_outside": float(d.loc[rd == 0, "rv_pts"].mean()),
        "s_inside": float(d.loc[rd == 1, "s"].mean()),
        "s_outside": float(d.loc[rd == 0, "s"].mean()),
        "cycles_s_inside": float(st.loc[rs == 1, "s"].mean()),
        "cycles_s_outside": float(st.loc[rs == 0, "s"].mean()),
        "daily_sessions_inside": int((rd == 1).sum()),
    }
    if nums["rv_inside"] > nums["rv_outside"] and nums["s_inside"] < nums["s_outside"]:
        return Outcome(
            "holds", nums, "realised vol higher and s smaller inside (stand-in)"
        )
    return Outcome("undecided", nums, "outside the expected pattern (stand-in)")


# ---------------------------------------------------------------- panels


def panel_p1(ctx) -> dict:
    st = ctx.st
    ok = st[st["status"] == "ok"]
    d = ctx.daily
    dist = (ok["K"] - ok["F_E"]).abs() / ok["F_E"] * 1e4
    return {
        "cycles": int(len(st)),
        "first_last_expiry": [
            str(st["e_m"].min().date()),
            str(st["e_m"].max().date()),
        ],
        "status": st["status"].value_counts().to_dict(),
        "cme_rule_mismatch": st.loc[
            ~st["cme_rule_match"].astype(bool), ["e_m", "cme_rule_expiry"]
        ]
        .astype(str)
        .to_dict(orient="records"),
        "cycles_with_missing_leg_days": int((ok["missing_leg_days"] > 0).sum()),
        "missing_leg_days_total": int(ok["missing_leg_days"].sum()),
        "below_intrinsic_total": int(ok["below_intrinsic"].sum()),
        "iv_fail_days_total": int(ok["iv_fail_days"].sum()),
        "cycles_with_iv_fail": int((ok["iv_fail_days"] > 0).sum()),
        "strike_distance_bp_median": float(dist.median()),
        "strike_distance_bp_max": float(dist.max()),
        "legs_ending_deep_itm_cycles": int(ok["deep_itm_at_X"].astype(bool).sum()),
        "rate_source_entry": ok["rate_src_E"].value_counts().to_dict(),
        "parity_sessions_share_mean": float(ok["parity_sessions_share"].mean()),
        "parity_minus_dtb3_bp": ((ok["rate_E"] - ok["dtb3_E"]) * 1e4)
        .describe()
        .round(1)
        .to_dict(),
        "near_money_theoretical_at_entry": int(ok["near_money_theoretical_at_E"].sum()),
        "theoretical_rows_in_reads": int(ok["theoretical_rows"].sum()),
        "T_entry_days": ok["T_entry_days"].describe().round(2).to_dict(),
        "sessions_held": ok["n_sessions"].describe().round(2).to_dict(),
        "score_missing_cycles": int(ok["s"].isna().sum()),
        "score_distribution": ok["s"].describe().round(2).to_dict(),
        "daily_sessions": int(len(d)),
        "daily_first_last": [str(d.index.min().date()), str(d.index.max().date())],
        "daily_rate_source": d["rate_source"].value_counts().to_dict(),
    }


def panel_p4(ctx) -> dict:
    from knowledge.shared.eda.events import load_events, verify_events

    st = ok_cycles(ctx, cutoff())
    ev = load_events()
    ev = ev[ev["date"] >= "2010-06-01"]
    ver = verify_events(ctx.zb["dlog"].dropna(), ev)
    rows = []
    for _, e in ev.iterrows():
        m = st[(st["E"] <= e["date"]) & (st["X"] >= e["date"])]
        rows.append(
            {
                "event": e["name"],
                "date": str(e["date"].date()),
                "cycle_entry": str(m["E"].iloc[0].date()) if len(m) else None,
            }
        )
    by_year = (
        st.groupby(st.index.year)[["s", "iv_S_pts", "rv_S_pts", "premium_bp"]]
        .mean()
        .round(2)
    )
    return {
        "events_verified_against_zb": ver.to_dict(orient="records"),
        "events_in_holds": rows,
        "by_year": by_year.to_dict(),
        "share_cycles_S_in_regime": {c: float(st[f"reg_{c}"].mean()) for c in REGIMES},
    }


def auction_weeks(sessions: pd.DatetimeIndex) -> pd.Series:
    """1 on sessions in a Monday-to-Sunday week holding a 10- or 30-year nominal coupon auction."""
    from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
    from alpha_research.quant_data.pipelines.ingest_treasury_auctions import AUCTIONS_ID
    from alpha_research.quant_data.qconfig import QuantDataSettings
    from alpha_research.quant_data.spec import DatasetLayer

    settings = QuantDataSettings.from_env()
    root = dataset_root(
        DataLakeConfig(root=settings.data_lake_root),
        layer=DatasetLayer.CLEAN,
        dataset_id=AUCTIONS_ID,
    )
    a = pd.concat(
        [pd.read_parquet(f) for f in sorted(root.rglob("*.parquet"))],
        ignore_index=True,
    )
    a = a[(~a["frn"]) & (~a["tips"]) & (a["tenor_years"] >= 9.5)]
    days = pd.to_datetime(a["date"]).dt.tz_localize(None).dt.normalize()
    weeks = set(days.dt.to_period("W-SUN"))
    return pd.Series(
        [1.0 if p in weeks else 0.0 for p in sessions.to_period("W-SUN")],
        index=sessions,
    )


def panel_p8(ctx) -> dict:
    st = ok_cycles(ctx, cutoff())
    s = st["s"]
    fred = ctx.fred
    idx = pd.DatetimeIndex(st.index)
    t10yie_63 = _asof(fred["T10YIE"].dropna().diff(63), idx)
    dgs10_63 = _asof(fred["DGS10"].dropna().diff(63), idx)
    others = {
        "es_vrp_idea079": st["es_vrp_S"],
        "vix_level": st["VIXCLS"],
        "t10y2y_idea045": st["T10Y2Y"],
        "t10yie_63d_change_idea063": pd.Series(t10yie_63.to_numpy(), index=idx),
        "dgs10_63d_change": pd.Series(dgs10_63.to_numpy(), index=idx),
    }
    red = P.redundancy_ts(s, others)
    sess = ctx.zb.index
    aw = auction_weeks(sess)
    shares = []
    for _, m in st.iterrows():
        d = sess[(sess >= m["E"]) & (sess <= m["X"])]
        shares.append(float(aw.reindex(d).mean()))
    return {
        "redundancy": red.round(3).to_dict(),
        "r2_all": red.attrs.get("r2_all"),
        "hold_share_in_10y_30y_auction_weeks_mean": float(np.nanmean(shares)),
        "hold_share_in_10y_30y_auction_weeks_quartiles": [
            float(np.nanquantile(shares, q)) for q in (0.25, 0.5, 0.75)
        ],
        "idea079_pnl_correlation": "read after P7-1 only (data/p7_detail.json)",
    }
