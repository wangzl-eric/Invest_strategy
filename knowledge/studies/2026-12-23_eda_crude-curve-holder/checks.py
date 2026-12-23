"""IDEA-060 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import oil  # noqa: E402

from knowledge.shared.eda.checks import Outcome, eda_check  # noqa: E402
from knowledge.shared.eda.data import load_regimes  # noqa: E402
from knowledge.shared.eda.panels import beta_hac  # noqa: E402


def r(x, k=3):
    return round(float(x), k)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    p = oil.nearby("CL")
    return SimpleNamespace(
        p=p,
        s=oil.slope(p),
        m=oil.monthly(),
        fred=oil.macro_monthly(),
        reg=load_regimes(["equity_bear", "dollar_rally"]),
    )


@eda_check(
    link="who",
    implication="Trading in USO does not dry up in contango months",
    refuted_if="median contango-month volume under half the backwardated one",
)
def holders_stay_in_contango(ctx):
    f = oil.funds()
    usd = oil.month((f["close"]["USO"] * f["volume"]["USO"]).dropna(), "mean") / 1e6
    d = pd.concat([usd.rename("v"), ctx.m["state"]], axis=1).dropna()
    med = d.groupby("state")["v"].median()
    ratio = med["contango"] / med["backwardation"]
    rel = d["v"] / d["v"].groupby(d.index.year).transform("median")
    within = rel.groupby(d["state"]).median()
    return Outcome(
        "refuted" if ratio < 0.5 else ("holds" if ratio >= 1 else "undecided"),
        {
            "contango_musd_day": r(med["contango"], 0),
            "backward_musd_day": r(med["backwardation"], 0),
            "ratio": r(ratio, 2),
            "same_year_contango": r(within["contango"], 2),
            "same_year_backward": r(within["backwardation"], 2),
            "months": len(d),
        },
        "Median dollar volume a day, month by month; the count of fund shares is not in the lake.",
    )


@eda_check(
    link="pressure",
    implication="The slope has its longer tail on the backwardated side; extreme contango sits in gluts",
    refuted_if="skew below 0 without 2008-12 to 2009-03 and 2020-03 to 2020-05",
)
def contango_is_capped(ctx):
    s = ctx.s
    glut = pd.Series(False, index=s.index)
    for a, b in (("2008-12", "2009-03"), ("2020-03", "2020-05")):
        glut |= (s.index >= pd.Timestamp(a)) & (
            s.index <= pd.Timestamp(b) + pd.offsets.MonthEnd(0)
        )
    calm = s[~glut]
    worst = s.nsmallest(int(len(s) * 0.01))
    return Outcome(
        "holds" if calm.skew() > 0 else "refuted",
        {
            "skew_all": r(s.skew(), 1),
            "skew_without_gluts": r(calm.skew(), 2),
            "p01_pct": r(100 * s.quantile(0.01), 1),
            "p99_pct": r(100 * s.quantile(0.99), 1),
            "p01_calm_pct": r(100 * calm.quantile(0.01), 1),
            "p99_calm_pct": r(100 * calm.quantile(0.99), 1),
            "deepest_1pct_in_gluts": r(glut[worst.index].mean(), 2),
            "days": len(s),
        },
        "The cap broke when tanks filled: outside two episodes the backwardated tail is the longer one.",
    )


@eda_check(
    link="pressure",
    implication="Bill interest is part of contango, so the slope plus interest is above zero more often",
    refuted_if="the correction changes the sign on under 5% of days",
)
def interest_is_part_of_contango(ctx):
    from knowledge.shared.eda.data import load_fred

    bill = load_fred(["DTB3"], on=ctx.s.index)["DTB3"]
    ann = 100 * 12 * ctx.s
    net = ann + bill
    flip = ((ann < 0) & (net >= 0)).mean()
    hi = bill >= 4
    return Outcome(
        "holds" if flip >= 0.05 else "refuted",
        {
            "share_sign_changed": r(flip, 3),
            "contango_share": r((ann < 0).mean(), 3),
            "contango_share_after_interest": r((net < 0).mean(), 3),
            "median_slope_ann_bill_ge4": r(ann[hi].median(), 1),
            "median_slope_ann_bill_lt1": r(ann[bill < 1].median(), 1),
            "contango_share_bill_ge4": r((ann[hi] < 0).mean(), 2),
            "contango_share_bill_lt1": r((ann[bill < 1] < 0).mean(), 2),
        },
        "High bills went with less contango, not more: scarcity moves the curve far more than interest.",
    )


@eda_check(
    link="trace",
    implication="The sign lasts for months",
    refuted_if="month-end sign unchanged under 65% of the time",
)
def sign_persists(ctx):
    st = (ctx.m["s_end"] < 0).map({True: "contango", False: "backwardation"})
    same = (st == st.shift()).iloc[1:].mean()
    sp = oil.spells(st)
    st4 = (ctx.m["s14_end"] < 0).map({True: "contango", False: "backwardation"})
    return Outcome(
        "holds" if same >= 0.8 else ("refuted" if same < 0.65 else "undecided"),
        {
            "unchanged": r(same, 2),
            "unchanged_c1c4": r((st4 == st4.shift()).iloc[1:].mean(), 2),
            "spells": len(sp),
            "median_spell_months": r(sp["n"].median(), 1),
            "longest_contango": int(sp.loc[sp.state == "contango", "n"].max()),
            "longest_backward": int(sp.loc[sp.state == "backwardation", "n"].max()),
            "acf1": r(ctx.m["s_avg"].autocorr(1), 2),
            "acf12": r(ctx.m["s_avg"].autocorr(12), 2),
            "months": len(st),
        },
        "Few long spells and many short flips around zero.",
    )


@eda_check(
    link="trace",
    implication="The month-end read agrees with the rest of the month and with other contract pairs",
    refuted_if="agreement under 75%",
)
def month_end_is_typical(ctx):
    m = ctx.m
    major = m["share_cont"] > 0.5
    end = m["s_end"] < 0
    out = {"month_end": r((end == major).mean(), 2)}
    g = ctx.s.groupby(ctx.s.index.to_period("M"))
    for k in (5, 10, 15):
        d = (g.nth(k - 1) < 0).rename("x")
        d.index = d.index.to_period("M")
        out[f"day_{k}"] = r((d.reindex(m.index) == major).mean(), 2)
    out["c1c4"] = r(((m["s14_end"] < 0) == end).mean(), 2)
    out["c2c4"] = r(((m["s24_end"] < 0) == end).mean(), 2)
    low = min(out.values())
    return Outcome(
        "holds" if low >= 0.85 else ("refuted" if low < 0.75 else "undecided"),
        out,
        "Agreement with the majority sign of the month; pairs are compared at month-end.",
    )


@eda_check(
    link="returns",
    implication="USO minus the front price change equals the roll plus bill interest minus fees, same month",
    refuted_if="slope outside 0.8 to 1.2 or R2 under 0.5",
)
def lag_is_the_roll(ctx):
    d = ctx.m[["USO", "d_front", "roll", "cash"]].dropna()
    lag, bill = d["USO"] - d["d_front"], d["roll"] + d["cash"]
    b = beta_hac(lag, bill, 3)
    x = d.index != pd.Period("2020-04", "M")
    b2 = beta_hac(lag[x], bill[x], 3)
    ok = 0.8 <= b["beta"] <= 1.2 and b["r2"] >= 0.5
    return Outcome(
        ("holds" if b["r2"] > 0.8 else "undecided") if ok else "refuted",
        {
            "beta": r(b["beta"], 2),
            "se": r(b["se"], 2),
            "r2": r(b["r2"], 2),
            "beta_without_2020_04": r(b2["beta"], 2),
            "r2_without_2020_04": r(b2["r2"], 2),
            "lag_pct_year": r(1200 * lag.mean(), 1),
            "roll_plus_bills_pct_year": r(1200 * bill.mean(), 1),
            "months": len(d),
        },
        "An accounting identity up to roll dates, fees and the clock of the close; not a finding.",
    )


@eda_check(
    link="returns",
    implication="Most monthly movement is front price; the roll adds up over years",
    refuted_if="roll above 40% of monthly variance",
)
def spot_is_the_noise(ctx):
    m = ctx.m
    v = m["rolled"].var()
    share = m["roll"].cov(m["rolled"]) / v
    y = m.groupby(m.index.year)[["d_front", "roll", "s_avg"]].agg(
        {"d_front": "sum", "roll": "sum", "s_avg": "mean"}
    )
    same = (np.sign(y["roll"]) == np.sign(y["s_avg"])).mean()
    return Outcome(
        "refuted" if share > 0.4 else ("holds" if share < 0.15 else "undecided"),
        {
            "roll_share_of_variance": r(share, 3),
            "sd_front_month_pct": r(100 * m["d_front"].std(), 1),
            "sd_roll_month_pct": r(100 * m["roll"].std(), 1),
            "years_roll_sign_is_slope_sign": r(same, 2),
            "corr_front_roll": r(m["d_front"].corr(m["roll"]), 2),
            "front_pct_year": r(1200 * m["d_front"].mean(), 1),
            "roll_pct_year": r(1200 * m["roll"].mean(), 1),
        },
        "Same-month split of the contract-2 holder's log return, 1993-02 to 2024-03.",
    )


@eda_check(
    link="returns",
    implication="Crude held after a backwardated month-end beats crude held after contango",
    refuted_if="not run: no predictive look is released",
    tier="predictive",
)
def holder_paid_after_the_sign(ctx):
    return Outcome(
        "undecided",
        {},
        "Declared, not released, not run. The recorded replication holds.",
    )


def _inside(ctx, name):
    st = ctx.reg[name].reindex(oil.funds()["ret"].index)
    share = st.groupby(st.index.to_period("M")).mean()
    return (share.reindex(ctx.m.index) > 0.5), st


@eda_check(
    link="failure:equity_bear",
    implication="The curve is still backwardated when a bear market starts; the front falls more than roll pays",
    refuted_if="front price up on average inside bear markets",
)
def equity_bear_hits_while_paid(ctx):
    inside, st = _inside(ctx, "equity_bear")
    m = ctx.m
    on = st.index[(st == 1) & (st.index <= m.index[-1].end_time)]
    # one episode = days in the state with less than half a year between them
    new = [i for i, d in enumerate(on) if i == 0 or (d - on[i - 1]).days > 182]
    first = [str(on[i].date()) for i in new]
    sg = ctx.s.reindex(st.index).ffill(limit=5)
    signs = [bool(sg[d] > 0) for d in pd.to_datetime(first)]
    a = m[inside]
    return Outcome(
        "refuted"
        if a["d_front"].mean() > 0
        else ("holds" if np.mean(signs) > 0.5 else "undecided"),
        {
            "months": int(inside.sum()),
            "front_pct_month": r(100 * a["d_front"].mean(), 2),
            "roll_pct_month": r(100 * a["roll"].mean(), 2),
            "front_median": r(100 * a["d_front"].median(), 2),
            "contango_share": r((a["state"] == "contango").mean(), 2),
            "entries": len(first),
            "entries_backwardated": int(sum(signs)),
            "first_entries": ", ".join(first),
        },
        "Same months only.",
    )


@eda_check(
    link="failure:dollar_rally",
    implication="The front price falls in dollar rallies whatever the curve says",
    refuted_if="front price up in dollar rallies",
)
def dollar_rally_hits_while_paid(ctx):
    inside, st = _inside(ctx, "dollar_rally")
    a = ctx.m[inside]
    g = 100 * a.groupby("state")["d_front"].mean()
    down = (g < 0).all()
    return Outcome(
        "refuted" if a["d_front"].mean() > 0 else ("holds" if down else "undecided"),
        {
            "months": int(inside.sum()),
            "front_pct_month": r(100 * a["d_front"].mean(), 2),
            "in_contango": r(g.get("contango", np.nan), 2),
            "in_backwardation": r(g.get("backwardation", np.nan), 2),
            "n_contango": int((a["state"] == "contango").sum()),
            "n_backwardation": int((a["state"] == "backwardation").sum()),
            "roll_pct_month": r(100 * a["roll"].mean(), 2),
        },
        "Dollar index from 2006 only.",
    )


@eda_check(
    link="failure:supply_shock",
    implication="Large price jumps also happen in contango months",
    refuted_if="no month with the front price up 10% or more in contango",
)
def supply_shock_in_contango(ctx):
    m = ctx.m
    up = m[np.expm1(m["d_front"]) >= 0.10]
    n = int((up["state"] == "contango").sum())
    return Outcome(
        "refuted" if n == 0 else "holds",
        {
            "jump_months": len(up),
            "in_contango": n,
            "share": r(n / len(up), 2),
            "base_share": r((m["state"] == "contango").mean(), 2),
        },
        "Counts jumps, not their cause: no supply series in the lake.",
    )


@eda_check(
    link="failure:contango_forecast",
    implication="Steep contango comes after large price falls, so the sign alone cannot tell cost from forecast",
    refuted_if="slope unrelated to the past 12-month price change",
)
def contango_as_a_forecast(ctx):
    m = ctx.m
    past = m["d_front"].rolling(12).sum()
    d = pd.concat([m["s_avg"], past], axis=1).dropna()
    rho = d.corr(method="spearman").iloc[0, 1]
    deep = d[d["s_avg"] <= d["s_avg"].quantile(0.1)].iloc[:, 1]
    return Outcome(
        "refuted" if abs(rho) < 0.1 else "holds",
        {
            "rank_corr_slope_past12m": r(rho, 2),
            "deepest_tenth_past12m_pct": r(100 * np.expm1(deep.median()), 0),
            "rest_past12m_pct": r(
                100
                * np.expm1(
                    d[d["s_avg"] > d["s_avg"].quantile(0.1)].iloc[:, 1].median()
                ),
                0,
            ),
            "front_same_month_contango": r(
                100 * m.loc[m.state == "contango", "d_front"].mean(), 2
            ),
            "front_same_month_backward": r(
                100 * m.loc[m.state == "backwardation", "d_front"].mean(), 2
            ),
        },
        "Describes; it does not decide between storage cost and forecast: no inventories in the lake.",
    )
