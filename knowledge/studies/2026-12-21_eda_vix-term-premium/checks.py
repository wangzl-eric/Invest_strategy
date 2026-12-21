"""IDEA-108 EDA — the card's own analyses (eda_plan.md §3). One @eda_check per descriptive row of the plan.

2026-12-21: written by researcher session rf-team-g160-bond-state (G227), after the plan was committed (9f000e0c)
and before any look was recorded. Series: vxdata.py (§1). Descriptive rows read to the exploratory cutoff
2025-09-30; the counted looks are in run_looks.py. Cboe's terms: every number returned here is a summary statistic.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import check_clock, load_regimes, train_end

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
_spec = importlib.util.spec_from_file_location("idea108_vxdata", HERE / "vxdata.py")
vxdata = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vxdata)

LOOKS_FILE = HERE / "p7_looks.json"
DETAIL_FILE = HERE / "data" / "p7_detail.json"
PANELS_FILE = HERE / "data" / "panels.json"

CFTC_CODE = "1170E1"
PROXIES = ["vol_spike", "high_vol", "low_vol", "equity_drawdown", "post_2021"]
#: §4 episodes: (first session whose return counts, last session). E2 counts from the session after 2020-02-21.
EPISODES = {
    "E1": ("2018-02-01", "2018-02-09"),
    "E2": ("2020-02-24", "2020-04-30"),
    "E3": ("2015-08-18", "2015-08-31"),
    "E4": ("2024-08-01", "2024-08-09"),
}
E1_DAY = pd.Timestamp("2018-02-05")
HALVES = (("2013-07", "2016-12"), ("2017-01", "2021-12"))
CRASH_MONTHS = (
    "2018-02",
    "2020-02",
    "2020-03",
)  # E1's and E2's months, left out in the "without crashes" line


# --------------------------------------------------------------------------- context


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    when = check_clock(clock)
    d = vxdata.build(when)
    reg = load_regimes(PROXIES, clock=when).reindex(d.index, method="ffill")
    return SimpleNamespace(when=when, d=d, reg=reg, m=month_table(d))


def month_table(d: pd.DataFrame) -> pd.DataFrame:
    """Monthly sums on the months whose every session has a beta (first: 2013-07), indexed on the last session."""
    cols = [
        "short_ret",
        "short_net1",
        "short_net2",
        "alpha_gross",
        "alpha_net1",
        "alpha_net2",
        "es_ret",
        "svxy_ret",
        "svxy_alpha",
        "vx_cost",
        "es_cost",
    ]
    has_beta = d["beta2"].shift(1).notna()
    full = has_beta.groupby(d.index.to_period("M")).transform(
        "first"
    )  # the beta is known from the month's first session
    m = vxdata.monthly(d[full], cols)
    m["basis_me"] = vxdata.month_end_basis(d).reindex(m.index)
    m["period"] = m.index.to_period("M")
    return m


def train(m: pd.DataFrame) -> pd.DataFrame:
    return m[m.index <= train_end()]


def nw_mean(x: pd.Series, lags: int = 1) -> dict:
    from knowledge.shared.eda.stats import mean_nw

    r = mean_nw(x.dropna(), lags=lags)
    return {"mean": float(r["mean"]), "t": float(r["t"]), "n": int(r["n"])}


def book_path(r: pd.Series, w) -> pd.Series:
    """Value of a book holding weight w (scalar or series) of a daily-rebalanced position, starting at 1."""
    return (1 + (r.fillna(0.0) * w)).cumprod()


def episode_stats(ctx, w: float = vxdata.W_STAR) -> dict:
    d, m = ctx.d, train(ctx.m)
    carry = float(m["short_net1"].mean())  # training mean monthly short return, net 1x
    out = {"w_star": w, "carry_month_net1": carry}
    svxy_w = pd.Series(
        np.where(d.index <= pd.Timestamp("2018-02-27"), w, 2 * w), index=d.index
    )
    for k, (a, b) in EPISODES.items():
        x = d.loc[a:b]
        rows = {}
        for lab, r, ww in (
            ("unhedged", x["short_net1"], w),
            ("hedged", x["alpha_net1"], w),
            ("svxy", x["svxy_ret"], svxy_w.loc[a:b]),
        ):
            p = book_path(r, ww)
            rows[lab] = {
                "end_pct": float(100 * (p.iloc[-1] - 1)),
                "trough_pct": float(100 * (p.min() - 1)),
                "worst_session_pct": float(100 * (r * ww).min()),
                "worst_session": str((r * ww).idxmin().date()),
            }
        rows["unhedged"]["months_of_carry"] = float(
            -rows["unhedged"]["trough_pct"] / 100 / (w * carry)
        )
        rows["sessions"] = int(len(x))
        out[k] = rows
    e1 = d.loc[E1_DAY]
    nxt = d.index[d.index.get_loc(E1_DAY) + 1]
    out["E1_day"] = {
        "unhedged_pct": float(100 * w * e1["short_net1"]),
        "hedged_pct": float(100 * w * e1["alpha_net1"]),
        "hedged_two_session_pct": float(
            100 * w * d.loc[[E1_DAY, nxt], "alpha_net1"].sum()
        ),
        "cm30_rise_pct": float(100 * e1["long_ret"]),
    }
    out["max_one_session_cm30_rise_pct"] = float(100 * d["long_ret"].max())
    out["max_one_session_cm30_rise_day"] = str(d["long_ret"].idxmax().date())
    worst = max(
        -out["E1"]["unhedged"]["trough_pct"], -out["E2"]["unhedged"]["trough_pct"]
    )
    out["not_survivable"] = bool(worst > 10.0)
    if out["not_survivable"]:
        # post hoc: the weight at which the worse of E1/E2 costs exactly 10% (solved on the same path)
        lo, hi = 0.0, w
        for _ in range(60):
            mid = (lo + hi) / 2
            t1 = book_path(d.loc[slice(*EPISODES["E1"]), "short_net1"], mid).min() - 1
            t2 = book_path(d.loc[slice(*EPISODES["E2"]), "short_net1"], mid).min() - 1
            lo, hi = (mid, hi) if min(t1, t2) > -0.10 else (lo, mid)
        out["surviving_weight_post_hoc"] = lo
    ws = out.get("surviving_weight_post_hoc", w)
    a = float(m["alpha_net1"].mean())
    out["alpha_month_net1"] = a
    out["sleeve_return_pct_year"] = float(100 * 12 * a * ws)
    out["not_worth_a_sleeve"] = bool(12 * a * ws < 0.005)
    return out


# --------------------------------------------------------------------------- checks


@eda_check(
    link="who",
    implication="Hedgers hold the long side, speculators the short (CFTC TFF, VIX futures)",
    refuted_if="leveraged funds net long in more than half the weeks of 2012-2021",
)
def who_positions(ctx):
    from alpha_research.quant_data.pipelines.ingest_cftc_cot import load_cot

    c = load_cot("financial")
    c = c[c["cftc_contract_market_code"] == CFTC_CODE].copy()
    if c.empty:
        return Outcome(
            "undecided",
            {"rows": 0},
            f"could not run: {CFTC_CODE} is not in the lake's financial file",
        )
    c["report_date"] = pd.to_datetime(c["report_date"])
    c = c[
        (c["report_date"] >= "2012-01-01") & (c["report_date"] <= ctx.when)
    ].sort_values("report_date")
    f = lambda k: pd.to_numeric(c[k], errors="coerce")  # noqa: E731
    net = pd.DataFrame(
        {
            "dealer": f("dealer_positions_long_all") - f("dealer_positions_short_all"),
            "asset_mgr": f("asset_mgr_positions_long_all")
            - f("asset_mgr_positions_short_all"),
            "lev_money": f("lev_money_positions_long_all")
            - f("lev_money_positions_short_all"),
        }
    )
    net.index = c["report_date"].to_numpy()
    oi = f("open_interest_all").to_numpy()
    share = net.div(oi, axis=0)
    yr = net.index.year
    long_share = (net > 0).groupby(yr).mean()
    tr = net[net.index <= train_end()]
    lev_long = float((tr["lev_money"] > 0).mean())
    dealer_am_long = float(((tr["dealer"] + tr["asset_mgr"]) > 0).mean())
    years_ok = int(
        ((long_share["lev_money"] < 0.5) & (long_share["dealer"] > 0.5)).sum()
    )
    nums = {
        "weeks": int(len(net)),
        "weeks_train": int(len(tr)),
        "share_weeks_net_long_train": {k: float((tr[k] > 0).mean()) for k in tr},
        "share_weeks_dealer_plus_am_net_long_train": dealer_am_long,
        "mean_net_share_of_oi_train": {
            k: float(share.loc[tr.index, k].mean()) for k in share
        },
        "share_weeks_net_long_by_year": {
            k: {int(y): round(float(v), 3) for y, v in long_share[k].items()}
            for k in long_share
        },
        "years_dealer_long_and_lev_short": years_ok,
        "years": int(len(long_share)),
    }
    if lev_long > 0.5:
        return Outcome(
            "refuted",
            nums,
            f"leveraged funds net long in {lev_long:.0%} of training weeks",
        )
    status = (
        "holds"
        if (dealer_am_long > 0.5 and years_ok > len(long_share) / 2)
        else "undecided"
    )
    return Outcome(
        status,
        nums,
        f"leveraged funds net long in {lev_long:.0%} of training weeks; dealers+asset managers net long in "
        f"{dealer_am_long:.0%}; dealers long and leveraged funds short in {years_ok} of {len(long_share)} years",
    )


@eda_check(
    link="pressure",
    implication="Futures sit above the VIX most of the time",
    refuted_if="b_t > 0 in under 55% of training sessions",
)
def contango_share(ctx):
    d = ctx.d.dropna(subset=["basis"])
    tr = d[d.index <= train_end()]
    by_year = (d["basis"] > 0).groupby(d.index.year).mean()
    f2_above = (d["f2"] > d["f1"]).groupby(d.index.year).mean()
    s = float((tr["basis"] > 0).mean())
    nums = {
        "share_basis_positive_train": s,
        "share_f2_above_f1_train": float((tr["f2"] > tr["f1"]).mean()),
        "sessions_train": int(len(tr)),
        "share_basis_positive_by_year": {
            int(k): round(float(v), 3) for k, v in by_year.items()
        },
        "share_f2_above_f1_by_year": {
            int(k): round(float(v), 3) for k, v in f2_above.items()
        },
        "mean_basis_train": float(tr["basis"].mean()),
        "median_basis_train": float(tr["basis"].median()),
    }
    status = "holds" if s >= 0.70 else ("refuted" if s < 0.55 else "undecided")
    return Outcome(status, nums, f"CM30 above the VIX on {s:.0%} of training sessions")


@eda_check(
    link="trace",
    implication="The curve is steepest at the short end, where the premium is collected",
    refuted_if="flat or convex at the short end in contango",
)
def roll_down_by_tenor(ctx):
    vx = vxdata.load_vx_monthly(ctx.when)
    from alpha_research.quant_data.research import VX_RANKS_FROM

    vx = vx[
        (vx["trade_date"] >= VX_RANKS_FROM)
        & vx["settle"].notna()
        & (vx["expiry"] > vx["trade_date"])
    ]
    vx = vx.assign(T=(vx["expiry"] - vx["trade_date"]).dt.days)
    vx = vx.join(ctx.d[["vix", "basis"]], on="trade_date").dropna(
        subset=["vix", "basis"]
    )
    vx["prem"] = vx["settle"] / vx["vix"] - 1
    edges = [0, 15, 30, 60, 90, 10_000]
    labels = ["0-15", "15-30", "30-60", "60-90", "90+"]
    vx["bucket"] = pd.cut(vx["T"], edges, labels=labels, right=False)
    out = {}
    for lab, sel in (
        ("contango", vx["basis"] > 0),
        ("backwardation", vx["basis"] <= 0),
    ):
        g = vx[sel].groupby("bucket", observed=False)
        out[lab] = {
            "mean": {k: round(float(v), 4) for k, v in g["prem"].mean().items()},
            "mean_days": {k: round(float(v), 1) for k, v in g["T"].mean().items()},
            "n": {k: int(v) for k, v in g.size().items()},
        }
    mc = np.array([out["contango"]["mean"][k] for k in labels])
    mt = np.array([out["contango"]["mean_days"][k] for k in labels])
    # the shape in days to expiry: slope per day between neighbouring buckets, at their mean days
    slope = np.diff(mc) / np.diff(mt)
    rising = bool(np.all(slope > 0))
    concave = bool(
        np.all(np.diff(slope) < 0)
    )  # slope per day falls with days to expiry
    out["slope_per_day_contango"] = [round(float(s), 5) for s in slope]
    out["steps_contango"] = [round(float(s), 4) for s in np.diff(mc)]
    concave_short = bool(slope[0] > slope[1])
    note = "slope per day of F/VIX-1, contango: " + ", ".join(
        f"{100 * x:.2f}%" for x in slope
    )
    if rising and concave:
        return Outcome(
            "holds",
            out,
            "rising and concave in days to expiry, steepest at the short end; " + note,
        )
    if not concave_short or slope[0] < 1e-4:
        return Outcome("refuted", out, "flat or convex at the short end; " + note)
    return Outcome(
        "undecided",
        out,
        "steepest at the short end but not rising and concave throughout; " + note,
    )


@eda_check(
    link="returns",
    implication="The hedge removes the linear part; what is left is short convexity",
    refuted_if="descriptive, no refutation: it sizes the residual's crash leg",
)
def beta_and_convexity(ctx):
    d = ctx.d.dropna(subset=["short_ret", "es_ret", "beta2"])
    era = np.where(d.index < pd.Timestamp("2020-10-01"), "to_2020_09", "from_2020_10")
    by_year = d.groupby(d.index.year)[["beta1", "beta2"]].mean()
    q = d["es_ret"].quantile(0.05)
    worst = d[d["es_ret"] <= q]
    b = d["beta2"].shift(1).reindex(worst.index)
    nums = {
        "mean_beta_same_day": float(d["beta1"].mean()),
        "mean_beta_two_session": float(d["beta2"].mean()),
        "beta_by_era": d.groupby(era)[["beta1", "beta2"]].mean().round(3).to_dict(),
        "beta_by_year": by_year.round(3).to_dict(),
        "worst5pct_es_days": int(len(worst)),
        "worst5pct_mean_short_pct": float(100 * worst["short_ret"].mean()),
        "worst5pct_mean_beta_times_es_pct": float(100 * (b * worst["es_ret"]).mean()),
        "worst5pct_mean_alpha_pct": float(100 * worst["alpha_gross"].mean()),
        "tail_beta_worst5pct": float(
            np.polyfit(worst["es_ret"], worst["short_ret"], 1)[0]
        ),
    }
    status = "holds" if nums["worst5pct_mean_alpha_pct"] < 0 else "undecided"
    return Outcome(
        status,
        nums,
        f"on the worst 5% of ES days the short loses {nums['worst5pct_mean_short_pct']:.2f}% against "
        f"{nums['worst5pct_mean_beta_times_es_pct']:.2f}% from beta",
    )


@eda_check(
    link="failure:vol_spike",
    implication="The failure case, sized at the weight fixed in the plan (w* = 0.10)",
    refuted_if="E1's or E2's unhedged loss at w* is more than 10% of the book (not survivable)",
)
def crash_size(ctx):
    e = episode_stats(ctx)
    note = (
        f"at w*=0.10: E1 trough {e['E1']['unhedged']['trough_pct']:.1f}%, E2 trough "
        f"{e['E2']['unhedged']['trough_pct']:.1f}% of the book; sleeve {e['sleeve_return_pct_year']:.2f}% a year"
    )
    return Outcome("refuted" if e["not_survivable"] else "holds", e, note)


@eda_check(
    link="failure:high_vol",
    implication="The residual premium is smaller or negative in months starting with the VIX above 25",
    refuted_if="it is a failure condition: the check sizes it; it refutes nothing",
)
def premium_in_high_vol(ctx):
    m = ctx.m
    prev_end = ctx.reg["high_vol"].reindex(ctx.d.index).shift(1)
    first = ctx.d.groupby(ctx.d.index.to_period("M")).apply(
        lambda x: prev_end.loc[x.index[0]]
    )
    m = m.assign(hv=first.reindex(m["period"]).to_numpy())
    g = m.groupby("hv")["alpha_net1"].agg(["mean", "count"])
    nums = {
        "mean_alpha_month_net1_pct": {
            str(k): float(100 * v) for k, v in g["mean"].items()
        },
        "months": {str(k): int(v) for k, v in g["count"].items()},
    }
    hv, calm = g["mean"].get(1.0, np.nan), g["mean"].get(0.0, np.nan)
    status = "holds" if (np.isfinite(hv) and hv < calm) else "undecided"
    return Outcome(
        status,
        nums,
        f"mean monthly residual {100 * hv:.2f}% in high-vol months vs {100 * calm:.2f}% otherwise",
    )


@eda_check(
    link="failure:low_vol",
    implication="The large losses start from a calm, crowded state (VIX below 15 in the 21 sessions before)",
    refuted_if="fewer than half of the episodes start from low_vol",
)
def calm_before_shock(ctx):
    d, lv = ctx.d, ctx.reg["low_vol"]
    starts = {k: pd.Timestamp(a) for k, (a, _) in EPISODES.items()}
    big = d.index[d["short_ret"] < -0.15]
    # cluster loss sessions within 21 sessions of an episode start or of each other
    pos = {x: d.index.get_loc(x) for x in big}
    clusters, last = [], None
    for x in big:
        if any(
            abs(pos[x] - d.index.get_loc(d.index[d.index.searchsorted(s)])) <= 21
            for s in starts.values()
        ):
            continue
        if last is not None and pos[x] - pos[last] <= 21:
            last = x
            continue
        clusters.append(x)
        last = x
    events = {
        **{k: v for k, v in starts.items()},
        **{f"loss_{x.date()}": x for x in clusters},
    }
    calm = {}
    for k, s in events.items():
        i = d.index.searchsorted(s)
        calm[k] = bool(lv.iloc[max(0, i - 21) : i].max() == 1)
    share = float(np.mean(list(calm.values())))
    me = d.groupby(d.index.to_period("M")).tail(1).index
    fwd = d["alpha_net1"][::-1].rolling(21, min_periods=21).sum()[::-1].shift(-1)
    x = pd.DataFrame({"lv": lv.reindex(me), "fwd": fwd.reindex(me)}).dropna()
    nums = {
        "events": {k: str(v.date()) for k, v in events.items()},
        "calm_in_21_before": calm,
        "share_from_low_vol": share,
        "loss_sessions_beyond_15pct": [str(x.date()) for x in big],
        "fwd21_alpha_net1_pct_after_low_vol_month_end": float(
            100 * x.loc[x.lv == 1, "fwd"].mean()
        ),
        "fwd21_alpha_net1_pct_other_month_ends": float(
            100 * x.loc[x.lv == 0, "fwd"].mean()
        ),
        "month_ends": {
            "low_vol": int((x.lv == 1).sum()),
            "other": int((x.lv == 0).sum()),
        },
    }
    status = "refuted" if share < 0.5 else "holds"
    return Outcome(
        status,
        nums,
        f"{sum(calm.values())} of {len(calm)} shocks had the VIX below 15 in the 21 sessions before",
    )


@eda_check(
    link="failure:equity_drawdown",
    implication="In equity drawdowns the ES hedge covers the beta part of the loss; the residual still loses",
    refuted_if="sizes the residual; no refutation",
)
def hedge_in_drawdowns(ctx):
    d = ctx.d.dropna(subset=["alpha_net1"])
    st = ctx.reg["equity_drawdown"].reindex(d.index)
    x = d[st == 1]
    short, alpha = float(x["short_net1"].sum()), float(x["alpha_net1"].sum())
    hedge = alpha - short
    nums = {
        "sessions": int(len(x)),
        "sum_short_net1_pct": 100 * short,
        "sum_alpha_net1_pct": 100 * alpha,
        "hedge_pnl_pct": 100 * hedge,
        "share_of_loss_offset": float(hedge / -short) if short < 0 else None,
        "outside": {
            "sessions": int((st == 0).sum()),
            "sum_short_net1_pct": float(100 * d.loc[st == 0, "short_net1"].sum()),
            "sum_alpha_net1_pct": float(100 * d.loc[st == 0, "alpha_net1"].sum()),
        },
    }
    ok = short < 0 and hedge / -short > 0.5 and alpha < 0
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        f"in drawdown sessions: short {100 * short:.0f}%, residual {100 * alpha:.0f}% (summed)",
    )


@eda_check(
    link="failure:not measurable (the ETP roll's size against open interest)",
    implication="Open interest rises into the calm before a shock and falls after it",
    refuted_if="descriptive; it only shows what can be seen of the unmeasurable condition",
)
def open_interest_around_shocks(ctx):
    d = ctx.d
    out = {}
    for k in ("E1", "E2", "E3"):
        i = d.index.searchsorted(pd.Timestamp(EPISODES[k][0]))
        oi = d["oi_monthly"]
        a = oi.iloc[max(0, i - 126) : i - 63].mean()
        b = oi.iloc[i - 63 : i].mean()
        c = oi.iloc[i + 1 : i + 64].mean()
        out[k] = {
            "rise_into_pct": float(100 * (b / a - 1)),
            "change_after_pct": float(100 * (c / b - 1)),
        }
    rises = sum(v["rise_into_pct"] > 0 for v in out.values())
    falls = sum(v["change_after_pct"] < 0 for v in out.values())
    status = "holds" if rises >= 2 and falls >= 2 else "undecided"
    return Outcome(
        status,
        out,
        f"open interest rose into {rises} of 3 shocks and fell after {falls}",
    )


@eda_check(
    link="failure:post_2021",
    implication="The payers left after 2018 and 2021: open interest and contango lower",
    refuted_if="descriptive",
)
def payers_leave(ctx):
    from alpha_research.quant_data.pipelines.ingest_cftc_cot import load_cot

    c = load_cot("financial")
    c = c[c["cftc_contract_market_code"] == CFTC_CODE].copy()
    c["report_date"] = pd.to_datetime(c["report_date"])
    c = c[(c["report_date"] >= "2013-01-01") & (c["report_date"] <= ctx.when)]
    oi = (
        pd.to_numeric(c["open_interest_all"], errors="coerce")
        .groupby(c["report_date"].dt.year)
        .mean()
    )
    d = ctx.d[ctx.d.index >= "2013-01-01"].dropna(subset=["basis"])
    yr = d.index.year
    era = (
        lambda y: "2013-2017"
        if y <= 2017
        else ("2018-2021" if y <= 2021 else "2022-2025")
    )  # noqa: E731
    by_era = pd.DataFrame(
        {
            "contango": (d["basis"] > 0).groupby([era(y) for y in yr]).mean(),
            "mean_basis": d["basis"].groupby([era(y) for y in yr]).mean(),
        }
    )
    oi_era = oi.groupby([era(y) for y in oi.index]).mean()
    by_era["cftc_oi"] = oi_era
    nums = {
        "by_era": by_era.round(4).to_dict(),
        "cftc_oi_by_year": {int(k): float(v) for k, v in oi.items()},
        "contango_by_year": {
            int(k): round(float(v), 3)
            for k, v in (d["basis"] > 0).groupby(yr).mean().items()
        },
    }
    e = by_era
    ok = (
        e.loc["2018-2021", "cftc_oi"] < e.loc["2013-2017", "cftc_oi"]
        and e.loc["2022-2025", "cftc_oi"] < e.loc["2018-2021", "cftc_oi"]
        and e.loc["2018-2021", "contango"] < e.loc["2013-2017", "contango"]
    )
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        "open interest and contango by era (2013-17, 2018-21, 2022-25)",
    )
