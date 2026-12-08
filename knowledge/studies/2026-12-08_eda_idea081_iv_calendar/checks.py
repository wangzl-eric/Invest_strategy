"""IDEA-081 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

2026-12-08: written by Claude (researcher event-flows, plan G79). Definitions as fixed in eda_plan.md.
The calendar table comes from calendars.py (data/calendars.csv). The hedged P&L is the target: only
the P7 row and power_at_prior (its fitted intercept removed, never printed or stored) read it.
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
CALENDARS = HERE / "data" / "calendars.csv"
STRADDLES_079 = (
    HERE.parent / "2026-12-08_eda_idea079_iv_carry" / "data" / "straddles.csv"
)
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
N_DRAWS = 500
SEED = 20261208 + 81
PRIOR_ALPHA = (
    -3.0
)  # bp a month, alpha after the ES return net of 1x (the card's written prior)
HIGH_ALPHA = 2.0
REF_ALPHA = 8.0
POWER_LINE = 0.20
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


def build_context(clock=None):
    st = pd.read_csv(CALENDARS)
    for c in ("S", "E", "X"):
        st[c] = pd.to_datetime(st[c])
    st = st[st["E"] <= cutoff()].reset_index(drop=True)
    feat = _feat()
    st["rv21_S"] = feat["rv_21"].reindex(st["S"]).to_numpy() * 100
    st["iv30_S"] = feat["atm_iv_30"].reindex(st["S"]).to_numpy() * 100
    st["term_slope_S"] = feat["term_slope"].reindex(st["S"]).to_numpy() * 100
    for c in ("iv_front", "iv_back", "iv_fwd"):
        st[c + "_pts"] = st[c] * 100
    st["front_gap"] = st["iv_front_pts"] - st["rv21_S"]
    st["slope_back_front"] = st["iv_back_pts"] - st["iv_front_pts"]
    st["slope_fwd_front"] = st["iv_fwd_pts"] - st["iv_front_pts"]
    fred = load_fred(["VIXCLS", "VXVCLS", "T10Y2Y"], start="2008-01-01", clock=clock)
    asof = fred.reindex(fred.index.union(st["S"])).ffill().reindex(st["S"])
    for c in fred.columns:
        st[c] = asof[c].to_numpy()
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


def alpha_fit(y: pd.Series, r: pd.Series) -> dict:
    d = pd.concat([y, r], axis=1).dropna()
    fit = ols_hac(
        d.iloc[:, 0].to_numpy(),
        np.column_stack([np.ones(len(d)), d.iloc[:, 1].to_numpy()]),
        lags=1,
    )
    a, b = fit["beta"]
    sa, sb = fit["se"]
    return {
        "alpha_bp": float(a),
        "t_alpha": float(a / sa),
        "beta": float(b),
        "t_beta": float(b / sb),
        "n": int(len(d)),
    }


def book_stats(pi_bp: pd.Series) -> dict:
    x = pi_bp.dropna()
    if len(x) < 6:
        return {"n": len(x)}
    cum = x.cumsum()
    dd = float((cum - cum.cummax()).min())
    ann = float(x.mean() * 12)
    return {
        "n": int(len(x)),
        "mean_bp": float(x.mean()),
        "sd_bp": float(x.std()),
        "t_nw": mean_nw(x, lags=1)["t"],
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
    out, avg = {}, tr[col].mean()
    for name, month in CRASH.items():
        r = tr[tr["month"] == month]
        if len(r):
            v = float(r[col].iloc[0])
            out[name] = {
                "bp": v,
                "months_of_average_carry": float(v / avg) if avg else None,
            }
    return out


def halves(series: pd.Series, r: pd.Series | None = None) -> dict:
    out = {}
    for lab, (a, b) in (
        ("in_sample_2010_07_2016_12", IS),
        ("out_of_sample_2017_2021", OOS),
    ):
        out[lab] = book_stats(series.loc[a:b])
        if r is not None:
            out[lab]["alpha"] = alpha_fit(series.loc[a:b], r.loc[a:b])
    return out


# ---------------------------------------------------------------- look outcome


def _look(look_id: str):
    if not LOOKS_FILE.exists():
        return None
    rows = [
        r for r in json.loads(LOOKS_FILE.read_text()) if r.get("look_id") == look_id
    ]
    return rows[-1] if rows else None


# ---------------------------------------------------------------- chain rows


def open_interest_by_expiry(ctx) -> pd.DataFrame:
    """Put open interest of the ES and EW parents on each S_m: expiries <= 35 days against 36-70 days."""
    from alpha_research.quant_data import lake

    rows = []
    for _, m in ctx.st[ctx.st["status"] == "ok"].iterrows():
        S = m["S"]
        c = lake.get_option_chain(
            ["ES", "EW"], S, S, columns=["option_type", "expiration", "open_interest"]
        )
        if "reference_date" in c:
            c = c[pd.to_datetime(c["reference_date"]) == S]
        c = c[(c["open_interest"].notna()) & (c["option_type"] == "P")]
        if c.empty:
            continue
        days = (
            pd.to_datetime(c["expiration"], utc=True).dt.tz_localize(None) - S
        ).dt.days
        front = c.loc[(days > 0) & (days <= 35), "open_interest"].sum()
        nxt = c.loc[(days > 35) & (days <= 70), "open_interest"].sum()
        rows.append({"S": S, "front": float(front), "next": float(nxt)})
    return pd.DataFrame(rows).set_index("S") if rows else pd.DataFrame()


@eda_check(
    link="who",
    implication="Protection buyers hold their puts mostly at the front",
    refuted_if="put open interest up to 35 days out smaller than 36 to 70 days out in most years",
)
def front_put_open_interest(ctx):
    oi = getattr(ctx, "oi", None)
    if oi is None:
        oi = ctx.oi = open_interest_by_expiry(ctx)
    if oi.empty:
        return Outcome(
            "undecided", {}, "no open interest reported on the scoring sessions"
        )
    oi = oi[(oi["front"] > 0) & (oi["next"] > 0)]
    ratio = oi["front"] / oi["next"]
    by_year = ratio.groupby(ratio.index.year).median()
    nums = {
        "months_with_oi": int(len(oi)),
        "median_front_over_next": float(ratio.median()),
        "share_years_front_larger": float((by_year > 1).mean()),
        "by_year": by_year.round(3).to_dict(),
    }
    if nums["share_years_front_larger"] > 0.5:
        return Outcome(
            "holds", nums, "front puts hold more open interest in most years"
        )
    return Outcome("refuted", nums, "front puts hold less open interest in most years")


@eda_check(
    link="pressure",
    implication="The front implied vol stands above the vol just realised",
    refuted_if="front implied above trailing realised in fewer than 50% of months",
)
def front_gap(ctx):
    st = ok_months(ctx, cutoff())
    g = st["front_gap"].dropna()
    share = float((g > 0).mean())
    nums = {
        "months": int(len(g)),
        "share_above_0": share,
        "mean_pts": float(g.mean()),
        "median_pts": float(g.median()),
        "by_year": g.groupby(g.index.year).mean().round(2).to_dict(),
        "by_regime": {
            c: {
                "inside": float(g[st.loc[g.index, f"reg_{c}"] == 1].mean()),
                "outside": float(g[st.loc[g.index, f"reg_{c}"] == 0].mean()),
            }
            for c in REGIMES
        },
    }
    if share > 0.70 and 2 <= nums["mean_pts"] <= 5:
        return Outcome(
            "holds", nums, "above 0 in more than 70% of months, mean 2 to 5 vol points"
        )
    if share < 0.50:
        return Outcome("refuted", nums, "above 0 in fewer than half the months")
    return Outcome("undecided", nums, "between the lines")


@eda_check(
    link="trace",
    implication="The implied curve slopes up in calm markets and inverts in stress",
    refuted_if="— (descriptive)",
)
def curve_up_in_calm(ctx):
    st = ok_months(ctx, cutoff())
    s = st["slope_back_front"]
    stress = (st["reg_vol_spike"] == 1) | (st["reg_high_vol"] == 1)
    inv = s < 0
    nums = {
        "share_back_above_front": float((s > 0).mean()),
        "share_fwd_above_front": float((st["slope_fwd_front"] > 0).mean()),
        "mean_back_minus_front_pts": float(s.mean()),
        "mean_fwd_minus_front_pts": float(st["slope_fwd_front"].mean()),
        "share_inverted_in_stress": float(inv[stress].mean()) if stress.any() else None,
        "share_inverted_in_calm": float(inv[~stress].mean()),
        "share_of_inversions_in_stress": float(stress[inv].mean())
        if inv.any()
        else None,
    }
    if (
        0.75 <= nums["share_back_above_front"] <= 0.95
        and (nums["share_of_inversions_in_stress"] or 0) > 0.5
    ):
        return Outcome(
            "holds", nums, "up in 75% to 95% of months, inversions mostly in stress"
        )
    return Outcome("undecided", nums, "outside the expected shape")


@eda_check(
    link="trace",
    implication="The calendar is a stable monthly trade with costs small next to the premium",
    refuted_if="1x costs above 15 bp a month",
)
def vega_ratio_and_costs(ctx):
    st = ok_months(ctx, cutoff())
    c = st["cost1_bp"]
    nums = {
        "k": st["k"].describe().round(3).to_dict(),
        "entry_cost_bp": st["entry_cost_bp"].describe().round(2).to_dict(),
        "cost1_bp_mean": float(c.mean()),
        "cost2_bp_mean": float(2 * c.mean()),
        "cost1_bp_by_year": c.groupby(c.index.year).mean().round(2).to_dict(),
        "cost1_over_front_premium": float((c / st["prem_front_bp"]).mean()),
        "hedge_turnover_mean": float(st["hedge_turnover"].mean()),
        "months_two_futures": int(st["two_futures"].sum()),
    }
    if nums["cost1_bp_mean"] > 15:
        return Outcome("refuted", nums, "1x costs above 15 bp a month")
    if 0.6 <= st["k"].median() <= 0.8 and 6 <= nums["cost1_bp_mean"] <= 10:
        return Outcome("holds", nums, "k 0.6 to 0.8 and 1x costs 6 to 10 bp a month")
    return Outcome(
        "undecided", nums, "costs between 10 and 15 bp, or k outside 0.6 to 0.8"
    )


@eda_check(
    link="returns",
    implication="The calendar earns after the ES return and after costs",
    refuted_if="alpha net of 1x costs ≤ 0",
)
def p7_1_calendar_alpha(ctx):
    r = _look("P7-1")
    if r is None:
        return Outcome("undecided", {}, "P7-1 not run (eda.md §7)")
    nums = {
        k: r.get(k) for k in ("mean", "t", "p_value", "n", "bh_adjusted_p", "ledger_id")
    }
    v, p = r.get("mean"), r.get("p_value")
    if v is not None and p is not None and v > 0 and p <= 0.05:
        return Outcome("holds", nums, "alpha > 0 with one-sided p ≤ 0.05")
    if v is not None and v <= 0:
        return Outcome("refuted", nums, "alpha ≤ 0")
    return Outcome("undecided", nums, "alpha > 0 but p > 0.05")


def _t_alpha(y: np.ndarray, r: np.ndarray) -> float:
    fit = ols_hac(y, np.column_stack([np.ones(len(y)), r]), lags=1)
    return float(fit["beta"][0] / fit["se"][0]) if fit["se"][0] > 0 else float("nan")


def power(ctx, n_draws: int = N_DRAWS) -> dict:
    """Planted alpha on the real training pairs; the fitted intercept is removed, never reported."""
    tr = train(ctx)
    rng = np.random.default_rng(SEED)
    y = tr["pi_net1_bp"].to_numpy()
    r = tr["es_ret_bp"].to_numpy()
    fit = ols_hac(y, np.column_stack([np.ones(len(y)), r]), lags=1)
    y0 = y - fit["beta"][0]
    out = {"months": int(len(tr)), "detection": {}}
    for a in (0.0, PRIOR_ALPHA, HIGH_ALPHA, REF_ALPHA):
        hits = []
        for _ in range(n_draws):
            idx = rng.integers(0, len(y0), len(y0))
            hits.append(_t_alpha(y0[idx] + a, r[idx]) >= 1.645)
        out["detection"][f"alpha_{a:+.0f}bp"] = float(np.mean(hits))
    return out


@eda_check(
    link="returns",
    implication="The look can detect the prior",
    refuted_if="— (the plan's 0.20 rule reads it)",
)
def power_at_prior(ctx):
    pw = getattr(ctx, "pw", None)
    if pw is None:
        pw = ctx.pw = power(ctx)
    at = pw["detection"][f"alpha_{PRIOR_ALPHA:+.0f}bp"]
    nums = {**pw, "p7_1_at_prior": at}
    if at >= POWER_LINE:
        return Outcome(
            "holds", nums, "P7-1 detects the prior at least 0.20 of the time"
        )
    return Outcome(
        "refuted",
        nums,
        "P7-1 detects the prior less than 0.20 of the time: the look stays unspent",
    )


@eda_check(
    link="failure:vol_spike",
    implication="A vol shock pushes this month's realised vol far above the front implied; the calendar cannot see it coming",
    refuted_if="— (descriptive)",
)
def vol_spike_and_crash_legs(ctx):
    st = ok_months(ctx, cutoff())
    nums = {
        "share_sessions_vol_spike": float(
            ctx.feat_reg["vol_spike"].loc["2010-06-01":].mean()
        )
    }
    up = []
    for name, month in CRASH.items():
        r = st[st["month"] == month]
        if not len(r):
            continue
        x = r.iloc[0]
        nums[name] = {
            "E": str(x["E"].date()),
            "iv_front_pts": float(x["iv_front_pts"]),
            "iv_back_pts": float(x["iv_back_pts"]),
            "rv21_S": float(x["rv21_S"]),
            "k": float(x["k"]),
        }
        up.append(bool(x["slope_back_front"] > 0))
    nums["curve_up_at_both_entries"] = all(up)
    if all(up):
        return Outcome(
            "holds",
            nums,
            "the curve sloped up at both crash entries: nothing at entry warned",
        )
    return Outcome("undecided", nums, "the curve was inverted at one crash entry")


@eda_check(
    link="failure:high_vol",
    implication="In high vol the front rises above the back",
    refuted_if="— (descriptive)",
)
def high_vol_curve(ctx):
    st = ok_months(ctx, cutoff())
    s, reg = st["slope_back_front"], st["reg_high_vol"]
    nums = {
        "slope_inside_pts": float(s[reg == 1].mean()),
        "slope_outside_pts": float(s[reg == 0].mean()),
        "share_entries_inside": float(reg.mean()),
    }
    if nums["slope_inside_pts"] < nums["slope_outside_pts"]:
        return Outcome("holds", nums, "the curve is flatter or inverted in high vol")
    return Outcome("undecided", nums, "the curve is not flatter in high vol")


@eda_check(
    link="failure:equity_bear",
    implication="In bear markets realised vol stays high",
    refuted_if="— (descriptive)",
)
def bear_share(ctx):
    st = ok_months(ctx, cutoff())
    g, reg = st["front_gap"], st["reg_equity_bear"]
    share = float(reg.mean())
    nums = {
        "share_entries_inside": share,
        "front_gap_inside_pts": float(g[reg == 1].mean()),
        "front_gap_outside_pts": float(g[reg == 0].mean()),
    }
    if 0.05 <= share <= 0.20:
        return Outcome("holds", nums, "5% to 20% of entries in a bear market")
    return Outcome("undecided", nums, "outside 5% to 20%")


@eda_check(
    link="failure:post_2021",
    implication="Short-dated option selling compresses the front premium against the back",
    refuted_if="— (descriptive)",
)
def crowding_front(ctx):
    st = ok_months(ctx, cutoff())
    by = {
        k: {
            "front_gap_pts": float(st.loc[a:b, "front_gap"].mean()),
            "back_minus_front_pts": float(st.loc[a:b, "slope_back_front"].mean()),
            "iv_front_pts": float(st.loc[a:b, "iv_front_pts"].mean()),
        }
        for k, (a, b) in PERIODS.items()
    }
    nums = {"by_period": by}
    if by["2022-2025-09"]["front_gap_pts"] < by["2017-2021"]["front_gap_pts"]:
        return Outcome("holds", nums, "the front gap is smaller after 2021")
    return Outcome("undecided", nums, "the front gap is not smaller after 2021")


@eda_check(
    link="failure:curve",
    implication="An inverted curve at entry marks stress priced at the front",
    refuted_if="— (descriptive)",
)
def entry_curve_inversion(ctx):
    st = ok_months(ctx, cutoff())
    inv = st[st["slope_back_front"] < 0]
    share = float(len(inv) / len(st))
    nums = {
        "entries_inverted": int(len(inv)),
        "share": share,
        "months": inv["month"].tolist(),
        "in_regime": {c: float(inv[f"reg_{c}"].mean()) for c in REGIMES}
        if len(inv)
        else {},
    }
    if 0.05 <= share <= 0.15:
        return Outcome("holds", nums, "5% to 15% of entries inverted")
    return Outcome("undecided", nums, "outside 5% to 15%")


# ---------------------------------------------------------------- panels


def panel_p1(ctx) -> dict:
    st = ctx.st
    ok = st[st["status"] == "ok"]
    return {
        "months": int(len(st)),
        "status": st["status"].value_counts().to_dict(),
        "forward_source_front": ok["fwd_source_front"].value_counts().to_dict(),
        "forward_source_back": ok["fwd_source_back"].value_counts().to_dict(),
        "months_two_futures": int(ok["two_futures"].sum()),
        "months_with_missing_leg_days": int((ok["missing_leg_days"] > 0).sum()),
        "missing_leg_days_total": int(ok["missing_leg_days"].sum()),
        "iv_fail_days_total": int(ok["iv_fail_days"].sum()),
        "strike_distance_bp_abs": ok["strike_dist_bp"]
        .abs()
        .describe()
        .round(2)
        .to_dict(),
        "k": ok["k"].describe().round(3).to_dict(),
        "T1_days": ok["T1_days"].describe().round(2).to_dict(),
        "T2_days": ok["T2_days"].describe().round(2).to_dict(),
        "sessions_held": ok["n_sessions"].describe().round(2).to_dict(),
        "iv_fwd_missing": int(ok["iv_fwd"].isna().sum()),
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
        st.groupby(st.index.year)[
            ["iv_front_pts", "iv_back_pts", "rv21_S", "entry_cost_bp"]
        ]
        .mean()
        .round(2)
    )
    return {
        "events_verified": ver.to_dict(orient="records"),
        "events_in_holds": rows,
        "by_year": by_year.to_dict(),
        "share_entries_in_regime": {c: float(st[f"reg_{c}"].mean()) for c in REGIMES},
    }


def panel_p8(ctx) -> dict:
    st = ok_months(ctx, cutoff())
    others = {
        "term_slope_wp12": st["term_slope_S"],
        "vix_over_vix3m_idea047": st["VIXCLS"] / st["VXVCLS"],
        "vix_level": st["VIXCLS"],
        "t10y2y": st["T10Y2Y"],
    }
    red = P.redundancy_ts(st["slope_back_front"], others)
    return {
        "redundancy": red.round(3).to_dict(),
        "r2_all": red.attrs.get("r2_all"),
        "hold_overlap": "the holds are IDEA-079's months: 24% in IDEA-076's expiration weeks, 29% in IDEA-077's turn window (IDEA-079 eda.md P8)",
    }
