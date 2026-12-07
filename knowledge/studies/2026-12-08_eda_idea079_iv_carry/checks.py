"""IDEA-079 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

2026-12-08: written by Claude (researcher event-flows, plan G76). Definitions as fixed in eda_plan.md.
The straddle table comes from straddles.py (data/straddles.csv). The hedged P&L is the target: only
the P7 rows and power_at_prior (link to the score broken) read it.
"""

from __future__ import annotations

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
STRADDLES = HERE / "data" / "straddles.csv"
LOOKS_FILE = HERE / "p7_looks.json"
DETAIL_FILE = HERE / "data" / "p7_detail.json"
REGIMES = ["vol_spike", "high_vol", "equity_bear", "post_2021"]
PERIODS = {
    "2010-2016": ("2010-01-01", "2016-12-31"),
    "2017-2021": ("2017-01-01", "2021-12-31"),
    "2022-2025-09": ("2022-01-01", "2025-09-30"),
}
IS = ("2010-07-01", "2016-12-31")  # in-sample half of training
OOS = ("2017-01-01", "2021-12-31")  # out-of-sample half of training
SEED_MONTHS = 12
N_DRAWS = 500
SEED = 20261208 + 79
PRIOR_SHARE = 0.15  # always-on: mean of 15% of the entry premium a month
HIGH_SHARE = 0.30
PRIOR_RHO = 0.10
HIGH_RHO = 0.25
CRASH = {"2018-02-05": "2018-02", "2020-03 (2020-03-09 to 2020-03-23)": "2020-03"}


# ---------------------------------------------------------------- context


def _feat() -> pd.DataFrame:
    from alpha_research.quant_data.options.features import read_features

    f = read_features("iv_cm")
    f["reference_date"] = pd.to_datetime(f["reference_date"])
    f = f.sort_values(["reference_date", "date"]).drop_duplicates(
        "reference_date", keep="last"
    )
    return cut(f.set_index("reference_date"), cutoff())


def expanding_median_flag(s: pd.Series, seed: int = SEED_MONTHS) -> pd.Series:
    """1 when s_m is above the median of s_1..s_{m-1}; NaN for the first `seed` months."""
    med = s.expanding().median().shift(1)
    flag = (s > med).astype(float)
    flag.iloc[:seed] = np.nan
    return flag


def build_context(clock=None):
    st = pd.read_csv(STRADDLES)
    for c in ("S", "E", "X"):
        st[c] = pd.to_datetime(st[c])
    st = st[st["E"] <= cutoff()].reset_index(drop=True)
    feat = _feat()
    st["s"] = feat["vrp"].reindex(st["S"]).to_numpy() * 100  # vol points
    st["iv30_S"] = feat["atm_iv_30"].reindex(st["S"]).to_numpy() * 100
    st["rv21_S"] = feat["rv_21"].reindex(st["S"]).to_numpy() * 100
    st["term_slope_S"] = feat["term_slope"].reindex(st["S"]).to_numpy() * 100
    st["rr25_S"] = feat["rr25_30"].reindex(st["S"]).to_numpy() * 100
    ok = st["status"] == "ok"
    st["timed"] = np.nan
    st.loc[ok, "timed"] = expanding_median_flag(st.loc[ok, "s"]).to_numpy()
    fred = load_fred(["VIXCLS", "VXVCLS", "T10Y2Y"], start="2008-01-01", clock=clock)
    asof = fred.reindex(fred.index.union(st["S"])).ffill().reindex(st["S"])
    for c in fred.columns:
        st[c] = asof[c].to_numpy()
    vix = fred["VIXCLS"].dropna()
    med = vix.rolling(252, min_periods=200).median()
    spike = np.log(vix / med)
    st["vix_spike_score"] = (
        spike.reindex(spike.index.union(st["S"])).ffill().reindex(st["S"]).to_numpy()
    )
    regimes = load_regimes(REGIMES, start="2009-01-01", clock=clock)
    rS = regimes.reindex(regimes.index.union(st["S"])).ffill().reindex(st["S"])
    for c in REGIMES:
        st[f"reg_{c}"] = rS[c].to_numpy()
    feat_reg = regimes.reindex(feat.index).ffill()
    return SimpleNamespace(
        st=st, feat=feat, fred=fred, regimes=regimes, feat_reg=feat_reg
    )


def ok_months(ctx, clock=None) -> pd.DataFrame:
    st = ctx.st[ctx.st["status"] == "ok"].copy()
    if clock is not None:
        st = st[st["X"] <= pd.Timestamp(clock)]
    return st.set_index("S")


def train(ctx) -> pd.DataFrame:
    return ok_months(ctx, train_end())


# ---------------------------------------------------------------- book measures (P7 output)


def book_stats(pi_bp: pd.Series) -> dict:
    """Monthly series in bp of notional: mean, sd, Sharpe, max drawdown, Calmar, skew, worst."""
    x = pi_bp.dropna()
    if len(x) < 6:
        return {"n": len(x)}
    cum = x.cumsum()
    dd = float((cum - cum.cummax()).min())
    ann = float(x.mean() * 12)
    nw = mean_nw(x, lags=1)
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
        "worst_month": str(x.idxmin().date())
        if hasattr(x.idxmin(), "date")
        else str(x.idxmin()),
        "worst_bp": float(x.min()),
        "hit_rate": float((x > 0).mean()),
    }


def crash_legs(tr: pd.DataFrame, col: str) -> dict:
    out = {}
    avg = tr[col].mean()
    for name, month in CRASH.items():
        r = tr[tr["month"] == month]
        if len(r):
            v = float(r[col].iloc[0])
            out[name] = {
                "bp": v,
                "months_of_average_carry": float(v / avg) if avg else None,
            }
    return out


def halves(series: pd.Series) -> dict:
    return {
        "in_sample_2010_07_2016_12": book_stats(series.loc[IS[0] : IS[1]]),
        "out_of_sample_2017_2021": book_stats(series.loc[OOS[0] : OOS[1]]),
    }


def timed_minus_scaled(tr: pd.DataFrame, col: str) -> pd.Series:
    t = tr[tr["timed"].notna()]
    pbar = float(t["timed"].mean())
    return (t["timed"] * t[col] - pbar * t[col]).rename("d")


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


def open_interest(ctx) -> pd.DataFrame:
    """Puts / calls open interest of the ES and EW parents on each S_m (where CME reports it)."""
    from alpha_research.quant_data import lake

    rows = []
    for _, m in ctx.st[ctx.st["status"] == "ok"].iterrows():
        S = m["S"]
        c = lake.get_option_chain(
            ["ES", "EW"], S, S, columns=["option_type", "strike", "open_interest"]
        )
        c = c[pd.to_datetime(c["reference_date"]) == S] if "reference_date" in c else c
        c = c[c["open_interest"].notna()]
        if c.empty:
            continue
        F = m["F_E"]
        oi = c.groupby("option_type")["open_interest"].sum()
        otm_p = c[(c["option_type"] == "P") & (c["strike"] < 0.95 * F)][
            "open_interest"
        ].sum()
        otm_c = c[(c["option_type"] == "C") & (c["strike"] > 1.05 * F)][
            "open_interest"
        ].sum()
        rows.append(
            {
                "S": S,
                "put_call": float(oi.get("P", 0) / oi.get("C", np.nan)),
                "otm_put_call": float(otm_p / otm_c) if otm_c else np.nan,
            }
        )
    return pd.DataFrame(rows).set_index("S") if rows else pd.DataFrame()


@eda_check(
    link="who",
    implication="Protection buyers hold more puts than calls",
    refuted_if="put/call open interest below 1.0 in most years",
)
def put_call_open_interest(ctx):
    oi = getattr(ctx, "oi", None)
    if oi is None:
        oi = ctx.oi = open_interest(ctx)
    if oi.empty:
        return Outcome(
            "undecided", {}, "no open interest reported on the scoring sessions"
        )
    by_year = oi.groupby(oi.index.year)[["put_call", "otm_put_call"]].median()
    share_hi = float((by_year["put_call"] > 1.2).mean())
    share_lo = float((by_year["put_call"] < 1.0).mean())
    nums = {
        "months_with_oi": int(len(oi)),
        "first": str(oi.index.min().date()),
        "median_put_call": float(oi["put_call"].median()),
        "median_otm_put_call": float(oi["otm_put_call"].median()),
        "share_years_above_1_2": share_hi,
        "by_year": by_year.round(3).to_dict(),
    }
    if share_hi > 0.5:
        return Outcome("holds", nums, "put/call above 1.2 in most years")
    if share_lo > 0.5:
        return Outcome("refuted", nums, "put/call below 1.0 in most years")
    return Outcome("undecided", nums, "between the lines")


@eda_check(
    link="pressure",
    implication="Downside protection costs more than upside: the 30-day 25-delta risk reversal is negative",
    refuted_if="rr25_30 below 0 on fewer than 70% of sessions",
)
def put_skew_bid(ctx):
    f = ctx.feat.loc["2010-06-01":]
    share = float((f["rr25_30"] < 0).mean())
    nums = {
        "sessions": int(f["rr25_30"].notna().sum()),
        "share_rr25_negative": share,
        "rr25_mean_vol_pts": float(f["rr25_30"].mean() * 100),
        "skew_30_mean": float(f["skew_30"].mean()),
        "rr25_by_year": (f["rr25_30"].groupby(f.index.year).mean() * 100)
        .round(2)
        .to_dict(),
    }
    if share > 0.95:
        return Outcome(
            "holds", nums, "risk reversal negative on more than 95% of sessions"
        )
    if share < 0.70:
        return Outcome(
            "refuted", nums, "risk reversal negative on fewer than 70% of sessions"
        )
    return Outcome("undecided", nums, "between 70% and 95%")


@eda_check(
    link="trace",
    implication="Implied vol stands above the vol the index has just realised",
    refuted_if="vrp above 0 on fewer than 50% of sessions",
)
def implied_above_trailing(ctx):
    f = ctx.feat.loc["2010-06-01":]
    v = f["vrp"] * 100
    reg = ctx.feat_reg.loc[v.index]
    share = float((v > 0).mean())
    nums = {
        "share_positive": share,
        "mean_vol_pts": float(v.mean()),
        "median_vol_pts": float(v.median()),
        "by_year_mean": v.groupby(v.index.year).mean().round(2).to_dict(),
        "by_regime": {
            c: {
                "inside": float(v[reg[c] == 1].mean()),
                "outside": float(v[reg[c] == 0].mean()),
            }
            for c in REGIMES
        },
    }
    if share > 0.70 and 2 <= nums["mean_vol_pts"] <= 5:
        return Outcome(
            "holds",
            nums,
            "positive on more than 70% of sessions, mean 2 to 5 vol points",
        )
    if share < 0.5:
        return Outcome("refuted", nums, "positive on fewer than half the sessions")
    return Outcome(
        "undecided", nums, "positive on most sessions but outside the expected size"
    )


@eda_check(
    link="trace",
    implication="The implied-vol curve slopes up in calm markets and inverts in stress",
    refuted_if="— (descriptive)",
)
def curve_shape(ctx):
    f = ctx.feat.loc["2010-06-01":]
    inv = f["term_slope"] < 0
    reg = ctx.feat_reg.loc[f.index]
    stress = (reg["vol_spike"] == 1) | (reg["high_vol"] == 1)
    share = float(inv.mean())
    in_stress = float(stress[inv].mean()) if inv.any() else float("nan")
    nums = {
        "share_inverted": share,
        "share_of_inverted_in_stress": in_stress,
        "share_inverted_inside_stress": float(inv[stress].mean()),
        "share_inverted_outside_stress": float(inv[~stress].mean()),
    }
    if 0.05 <= share <= 0.20 and in_stress > 0.5:
        return Outcome(
            "holds", nums, "inverted on 5% to 20% of sessions, mostly in stress"
        )
    return Outcome("undecided", nums, "outside the expected pattern")


@eda_check(
    link="returns",
    implication="Selling the straddle every month earns after costs",
    refuted_if="mean net of 1x costs ≤ 0",
    tier="predictive",
)
def p7_1_always_on(ctx):
    return _look_outcome("P7-1", "mean")


@eda_check(
    link="returns",
    implication="The richer implied vol is against realised vol at entry, the more the month earns",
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
    st = ok_months(ctx, cutoff())
    s = st["s"]
    c1 = st["cost1_pts"] / st["premium_pts"]
    nums = {
        "months": int(len(st)),
        "s_mean": float(s.mean()),
        "s_sd": float(s.std()),
        "s_quantiles": s.quantile([0.05, 0.25, 0.5, 0.75, 0.95]).round(2).to_dict(),
        "s_acf": {
            int(k): float(v)
            for k, v in P.acf(s.reset_index(drop=True), lags=range(1, 13)).items()
        },
        "share_months_timed_sells": float(st["timed"].mean()),
        "premium_pts_by_year": st["premium_pts"]
        .groupby(st.index.year)
        .median()
        .round(1)
        .to_dict(),
        "premium_bp_by_year": st["premium_bp"]
        .groupby(st.index.year)
        .median()
        .round(0)
        .to_dict(),
        "hedge_turnover_median": float(st["hedge_turnover"].median()),
        "cost1_share_of_premium_median": float(c1.median()),
        "cost2_share_of_premium_median": float((2 * c1).median()),
        "cost1_bp_median": float((st["cost1_pts"] / st["F_E"] * 1e4).median()),
    }
    if nums["cost1_share_of_premium_median"] < 0.03:
        return Outcome("holds", nums, "1x costs under 3% of the premium")
    if nums["cost1_share_of_premium_median"] > 0.10:
        return Outcome("refuted", nums, "1x costs above 10% of the premium")
    return Outcome("undecided", nums, "1x costs 3% to 10% of the premium")


def _t_mean(x: np.ndarray) -> float:
    return mean_nw(pd.Series(x), lags=1)["t"]


def _t_slope(y: np.ndarray, s: np.ndarray) -> float:
    fit = ols_hac(y, np.column_stack([np.ones(len(y)), s]), lags=1)
    return float(fit["beta"][1] / fit["se"][1]) if fit["se"][1] > 0 else float("nan")


def power(ctx, n_draws: int = N_DRAWS) -> dict:
    tr = train(ctx)
    rng = np.random.default_rng(SEED)
    y = tr["pi_net1_bp"].to_numpy()
    prem = tr["premium_bp"].to_numpy()
    yd = y - y.mean()
    out = {
        "months": int(len(tr)),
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
    out["months_with_score"] = int(len(tr))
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
    refuted_if="P7-2 detection below 0.20 at a correlation of 0.25 (the looks cannot see even the high end)",
)
def power_at_prior(ctx):
    pw = getattr(ctx, "pw", None)
    if pw is None:
        pw = ctx.pw = power(ctx)
    a = pw["a_always_on"][f"{PRIOR_SHARE:.2f}_of_premium"]
    b = pw["b_timing_slope"][f"rho_{PRIOR_RHO:.2f}"]
    nums = {**pw, "p7_1_at_prior": a, "p7_2_at_prior": b}
    if pw["b_timing_slope"][f"rho_{HIGH_RHO:.2f}"] < 0.20:
        return Outcome("refuted", nums, "the timing looks cannot see even the high end")
    if a >= 0.20 and b >= 0.20:
        return Outcome(
            "holds", nums, "P7-1 and P7-2 detect the prior at least 0.20 of the time"
        )
    return Outcome("undecided", nums, "at least one look under 0.20 at the prior")


@eda_check(
    link="failure:vol_spike",
    implication="A vol shock pushes realised far above the implied sold; a trailing-vol score cannot see it coming",
    refuted_if="— (descriptive)",
)
def vol_spike_and_crash_legs(ctx):
    st = ok_months(ctx, cutoff())
    reg = ctx.feat_reg
    nums = {
        "share_sessions_vol_spike": float(reg["vol_spike"].loc["2010-06-01":].mean())
    }
    high_before = []
    for name, month in CRASH.items():
        r = st[st["month"] == month]
        if not len(r):
            continue
        S = r.index[0]
        prior = st.loc[: S - pd.Timedelta(days=1), "s"]
        pct = float((prior < r["s"].iloc[0]).mean()) if len(prior) else None
        nums[name] = {
            "S": str(S.date()),
            "s": float(r["s"].iloc[0]),
            "iv30_S": float(r["iv30_S"].iloc[0]),
            "rv21_S": float(r["rv21_S"].iloc[0]),
            "s_percentile_vs_history": pct,
            "timed_book_sells": None
            if pd.isna(r["timed"].iloc[0])
            else bool(r["timed"].iloc[0]),
        }
        high_before.append(bool(r["timed"].iloc[0] == 1))
    if not any(high_before):
        return Outcome(
            "holds",
            nums,
            "the score was not high before either crash: the timed book stood aside by chance of a low score, not by foresight",
        )
    return Outcome(
        "undecided",
        nums,
        "the score was high before at least one crash: the timed book sold into it",
    )


@eda_check(
    link="failure:high_vol",
    implication="The premium does not widen with risk (Cheng 2019)",
    refuted_if="— (descriptive)",
)
def high_vol_premium(ctx):
    v = ctx.feat["vrp"].loc["2010-06-01":] * 100
    reg = ctx.feat_reg.loc[v.index, "high_vol"]
    st = ok_months(ctx, cutoff())
    nums = {
        "vrp_inside": float(v[reg == 1].mean()),
        "vrp_outside": float(v[reg == 0].mean()),
        "share_sessions_inside": float(reg.mean()),
        "share_months_S_inside": float(st["reg_high_vol"].mean()),
        "by_period": {
            k: {
                "inside": float(v.loc[a:b][reg.loc[a:b] == 1].mean()),
                "outside": float(v.loc[a:b][reg.loc[a:b] == 0].mean()),
            }
            for k, (a, b) in PERIODS.items()
        },
    }
    if nums["vrp_inside"] <= nums["vrp_outside"]:
        return Outcome("holds", nums, "the trailing premium is not larger in high vol")
    return Outcome("undecided", nums, "the trailing premium is larger in high vol")


@eda_check(
    link="failure:equity_bear",
    implication="In bear markets realised vol stays high",
    refuted_if="— (descriptive)",
)
def bear_share(ctx):
    v = ctx.feat["vrp"].loc["2010-06-01":] * 100
    reg = ctx.feat_reg.loc[v.index, "equity_bear"]
    st = ok_months(ctx, cutoff())
    share = float(st["reg_equity_bear"].mean())
    nums = {
        "share_months_S_inside": share,
        "vrp_inside": float(v[reg == 1].mean()),
        "vrp_outside": float(v[reg == 0].mean()),
    }
    if 0.05 <= share <= 0.20:
        return Outcome("holds", nums, "5% to 20% of months start in a bear market")
    return Outcome("undecided", nums, "outside 5% to 20%")


@eda_check(
    link="failure:post_2021",
    implication="Short-vol crowding compresses the premium",
    refuted_if="— (descriptive)",
)
def crowding_era(ctx):
    v = ctx.feat["vrp"].loc["2010-06-01":] * 100
    st = ok_months(ctx, cutoff())
    reg = ctx.feat_reg.loc[v.index, "post_2021"]
    by = {k: float(v.loc[a:b].mean()) for k, (a, b) in PERIODS.items()}
    iv = {
        k: float(st.loc[a:b, "iv_entry"].mean() * 100) for k, (a, b) in PERIODS.items()
    }
    nums = {
        "vrp_by_period": by,
        "entry_iv_by_period": iv,
        "vrp_post_2021_inside": float(v[reg == 1].mean()),
        "vrp_post_2021_outside": float(v[reg == 0].mean()),
    }
    if by["2017-2021"] < by["2010-2016"]:
        return Outcome("holds", nums, "the trailing premium is smaller after 2016")
    return Outcome("undecided", nums, "the trailing premium is not smaller after 2016")


@eda_check(
    link="failure:curve",
    implication="An inverted implied-vol curve marks stress priced at the front",
    refuted_if="— (descriptive)",
)
def iv_curve_inversion(ctx):
    st = ok_months(ctx, cutoff())
    inv = st[st["term_slope_S"] < 0]
    share = float(len(inv) / len(st))
    nums = {
        "months_inverted_at_S": int(len(inv)),
        "share": share,
        "months": [str(d.date()) for d in inv.index],
        "their_s": inv["s"].round(2).tolist(),
        "timed_sells_in_them": float(inv["timed"].mean()) if len(inv) else None,
    }
    if 0.05 <= share <= 0.15:
        return Outcome(
            "holds", nums, "5% to 15% of months start with the curve inverted"
        )
    return Outcome("undecided", nums, "outside 5% to 15%")


# ---------------------------------------------------------------- panels


def panel_p1(ctx) -> dict:
    st = ctx.st
    ok = st[st["status"] == "ok"]
    f = ctx.feat.loc["2010-06-01":]
    return {
        "months": int(len(st)),
        "status": st["status"].value_counts().to_dict(),
        "forward_source_at_entry": ok["fwd_source_E"].value_counts().to_dict(),
        "months_with_missing_leg_days": int((ok["missing_leg_days"] > 0).sum()),
        "missing_leg_days_total": int(ok["missing_leg_days"].sum()),
        "iv_fail_days_total": int(ok["iv_fail_days"].sum()),
        "strike_distance_bp_max": float(
            ((ok["K"] - ok["F_E"]).abs() / ok["F_E"] * 1e4).max()
        ),
        "strike_distance_bp_median": float(
            ((ok["K"] - ok["F_E"]).abs() / ok["F_E"] * 1e4).median()
        ),
        "T_entry_days": ok["T_entry_days"].describe().round(2).to_dict(),
        "sessions_held": ok["n_sessions"].describe().round(2).to_dict(),
        "features_sessions": int(len(f)),
        "features_first_last": [str(f.index.min().date()), str(f.index.max().date())],
        "features_null_vrp": int(f["vrp"].isna().sum()),
        "score_missing_months": int(ok["s"].isna().sum()),
    }


def es_returns() -> pd.Series:
    from alpha_research.quant_data.futures.continuous import continuous

    x = continuous("ES").series["ratio"]
    return cut(x.pct_change().dropna(), cutoff())


def panel_p4(ctx) -> dict:
    from knowledge.shared.eda.events import load_events, verify_events

    st = ok_months(ctx, cutoff())
    ev = load_events()
    ev = ev[ev["date"] >= "2010-06-01"]
    ver = verify_events(es_returns(), ev)
    rows = []
    for _, e in ev.iterrows():
        m = st[(st["E"] <= e["date"]) & (st["X"] >= e["date"])]
        rows.append(
            {
                "event": e["name"],
                "date": str(e["date"].date()),
                "month_held": m["month"].iloc[0] if len(m) else None,
            }
        )
    by_year = (
        st.groupby(st.index.year)[["s", "iv30_S", "rv21_S", "premium_bp"]]
        .mean()
        .round(2)
    )
    return {
        "events_verified": ver.to_dict(orient="records"),
        "events_in_holds": rows,
        "by_year": by_year.to_dict(),
        "share_months_S_in_regime": {c: float(st[f"reg_{c}"].mean()) for c in REGIMES},
    }


def _third_friday_weeks(days: pd.DatetimeIndex) -> pd.Series:
    out = pd.Series(False, index=days)
    for (y, m), g in pd.Series(days, index=days).groupby([days.year, days.month]):
        fr = pd.date_range(f"{y}-{m:02d}-01", periods=31, freq="D")
        fr = fr[(fr.month == m) & (fr.weekday == 4)]
        if len(fr) >= 3:
            tf = fr[2]
            out.loc[(days >= tf - pd.Timedelta(days=4)) & (days <= tf)] = True
    return out


def panel_p8(ctx) -> dict:
    st = ok_months(ctx, cutoff())
    s = st["s"]
    others = {
        "vix_level": st["VIXCLS"],
        "vix_over_vix3m_idea047": st["VIXCLS"] / st["VXVCLS"],
        "vix_spike_idea052": st["vix_spike_score"],
        "t10y2y_idea045": st["T10Y2Y"],
        "rr25_30": st["rr25_S"],
        "term_slope": st["term_slope_S"],
    }
    red = P.redundancy_ts(s, others)
    # overlap of each hold with IDEA-076's expiration weeks and IDEA-077's turn window
    sess = pd.DatetimeIndex(sorted(set(pd.bdate_range("2010-06-01", "2025-09-30"))))
    exp_week = _third_friday_weeks(sess)
    shares_076, shares_077 = [], []
    for _, m in st.iterrows():
        d = sess[(sess >= m["E"]) & (sess <= m["X"])]
        shares_076.append(float(exp_week.reindex(d).mean()))
        n = len(d)
        shares_077.append(float(min(3, n) + min(3, max(0, n - 3))) / n if n else np.nan)
    return {
        "redundancy": red.round(3).to_dict(),
        "r2_all": red.attrs.get("r2_all"),
        "hold_share_in_idea076_expiry_weeks": float(np.nanmean(shares_076)),
        "hold_share_in_idea077_turn_window": float(np.nanmean(shares_077)),
    }
