"""IDEA-091 EDA: the card's own analyses (design §3a), one @eda_check per row of eda_plan.md §2.

The calculations are in ``falls.py``, which the notebook and the page use too. ``power_measured`` is not here: no
pass chance is computed since DX165 (amendment point 1, eda_plan.md §9). The thresholds are the plan's, with the
second refutation condition of ``trace_better_forecast`` that the amendment added before any data.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import falls as F  # noqa: E402

from knowledge.shared.eda.checks import Outcome, eda_check  # noqa: E402

REPORTED = "只记录，事先没有写推翻条件。"


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff, nothing before 1993)."""
    ctx = F.load(clock)
    ctx.clock_key = clock
    return ctx


def _verdict(holds: bool, refuted: bool) -> str:
    return "refuted" if refuted else "holds" if holds else "undecided"


def _r(x, n=2):
    return None if x is None or pd.isna(x) else round(float(x), n)


@eda_check(
    link="who",
    implication="Holders rush to sell what the book holds",
    refuted_if="volume ratio under 1.1 for three or more of the six",
)
def who_trade_in_falls(ctx):
    t = F.who_trade(ctx)
    mean = t.groupby("asset")[["ratio", "other"]].mean().loc[F.SIX]
    med = t.groupby("asset")["ratio"].median().loc[F.SIX]
    high, low = int((mean["ratio"] >= 1.3).sum()), int((mean["ratio"] < 1.1).sum())
    numbers = {f"{a}_falls": _r(mean.loc[a, "ratio"]) for a in F.SIX}
    numbers.update({f"{a}_other": _r(mean.loc[a, "other"]) for a in F.SIX})
    numbers["fall_months"] = int(t["month"].nunique())
    return Outcome(
        _verdict(high >= 4, low >= 3),
        numbers,
        f"{high} of 6 at 1.3 or more, {low} under 1.1; medians "
        + ", ".join(f"{a} {med[a]:.2f}" for a in F.SIX),
    )


@eda_check(
    link="pressure",
    implication="A balanced book falls this much only when most of it falls together",
    refuted_if="under 4 of the six fell on average",
)
def pressure_falls_are_broad(ctx):
    t = F.who_trade(ctx).drop_duplicates("month")
    mean, other = float(t["n_fell"].mean()), float(t["other_fell"].mean())
    return Outcome(
        _verdict(mean >= 4.5, mean < 4),
        {
            "fallen_in_falls": _r(mean),
            "fallen_in_other_windows": _r(other),
            "fall_months": int(len(t)),
            "months_all_six": int((t["n_fell"] == 6).sum()),
        },
        f"{mean:.2f} of 6 in falls, {other:.2f} in windows of the same length elsewhere",
    )


@eda_check(
    link="trace",
    implication="The window cuts the book and keeps it small for a year",
    refuted_if="back to the old share within three rebalances in half the cases or more",
)
def trace_cut_lasts(ctx):
    t = F.cut_lasts(ctx)
    x = t[~t["discovery"]]
    lasts, back = float(x["lasts"].mean()), float(x["back_in_three"].mean())
    return Outcome(
        _verdict(lasts > 0.5, back >= 0.5),
        {
            "months": int(len(x)),
            "lower_for_eleven": _r(lasts),
            "back_within_three": _r(back),
            "lower_by_a_tenth_for_eleven": _r(x["lasts_tenth"].mean()),
            "median_share_after_over_before": _r(x["ratio"].median(), 3),
        },
        f"cut lasts in {lasts:.0%} of {len(x)} months, back within three in {back:.0%}; the median month's share is "
        f"{x['ratio'].median():.3f} times the one before",
    )


@eda_check(
    link="trace",
    implication="Once half is won back, leaving the month out forecasts risk better; before that, it forecasts worse",
    refuted_if="won-back months no better in half the cases or more, or no more often better than other falls",
)
def trace_better_forecast(ctx):
    f = F.forecasts(ctx.clock_key)
    x = f[~f["discovery"]]
    won, other = F.shares(x[x["group"] == "won"]), F.shares(x[x["group"] == "other"])
    w, o = won["share"], other["share"]
    numbers = {"won_share": _r(w, 3), "other_share": _r(o, 3)}
    for name, g in (("won", won), ("other", other)):
        for h in ("short", "long"):
            for k in ("share", "n", "years", "error_usual", "error_new"):
                numbers[f"{name}_{h}_{k}"] = _r(g[h][k], 3)
    return Outcome(
        _verdict(w >= 2 / 3 and w > o, w <= 0.5 or w <= o),
        numbers,
        f"leaving the month out forecasts better in {w:.0%} of won-back months and {o:.0%} of other falls",
    )


@eda_check(
    link="returns",
    implication="The extra size is worth having",
    refuted_if="under 5 bp of the book a year without the two known runs",
)
def returns_at_stake(ctx):
    a, b = F.at_stake(ctx, with_discovery=False), F.at_stake(ctx, with_discovery=True)
    return Outcome(
        _verdict(a["bp_a_year"] >= 5, a["bp_a_year"] < 5),
        {
            "bp_a_year": _r(a["bp_a_year"]),
            "mean_extra_share": _r(a["extra_share"], 4),
            "premium_per_unit": _r(a["premium_per_unit"], 4),
            "months_left_out": a["months_left_out"],
            "bp_a_year_with_the_runs": _r(b["bp_a_year"]),
            "mean_extra_share_with_the_runs": _r(b["extra_share"], 4),
        },
        f"{a['bp_a_year']:.1f} bp a year without the two runs, {b['bp_a_year']:.1f} bp with them",
    )


def _fail(ctx, state: str):
    t = F.state_errors(F.forecasts(ctx.clock_key), state)
    inside, outside = t.loc["状态内"], t.loc["状态外"]
    numbers = {}
    for label, row in (("inside", inside), ("outside", outside)):
        numbers[f"{label}_months"] = int(row["月份"])
        numbers[f"{label}_better_share"] = _r(row["去掉后更准的比例"])
        numbers[f"{label}_error_usual"] = _r(row["原窗口误差"], 3)
        numbers[f"{label}_error_without"] = _r(row["去掉后误差"], 3)
        numbers[f"{label}_quarter_above_usual"] = int(row["之后一季波动高于原窗口的月份"])
    a, b = inside["去掉后更准的比例"], outside["去掉后更准的比例"]
    worse = (
        "no comparison"
        if not (np.isfinite(a) and np.isfinite(b))
        else ("worse inside" if a < b else "not worse inside")
    )
    return Outcome("undecided", numbers, f"{REPORTED} {worse}")


@eda_check(
    link="failure:equity_bear",
    implication="In a bear market the rebound is a pause and the run starts again",
    refuted_if="none written; reported only",
)
def fail_pause(ctx):
    return _fail(ctx, "equity_bear")


@eda_check(
    link="failure:rates_rising",
    implication="A fall on rising yields goes on after a short rebound",
    refuted_if="none written; reported only",
)
def fail_rate_shock(ctx):
    return _fail(ctx, "rates_rising")


@eda_check(
    link="failure:high_vol",
    implication="Prices came back but the daily moves did not shrink (VIX above 25 at the rebalance)",
    refuted_if="none written; reported only",
)
def fail_vol_stays(ctx):
    return _fail(ctx, "high_vol")


@eda_check(
    link="failure:stock_bond_corr_positive",
    implication="Stocks and bonds fall together afterwards, so nothing in the core cushions the rest",
    refuted_if="none written; reported only",
)
def fail_no_hedge(ctx):
    return _fail(ctx, "stock_bond_corr_positive")


@eda_check(
    link="failure:coverage",
    implication="Do the inputs cover the window?",
    refuted_if="none written; reported only",
)
def coverage(ctx):
    first = {c: str(ctx.px[c].first_valid_index().date()) for c in F.CORE + F.CASH}
    numbers = {
        "first_rebalance": str(ctx.base.index[0].date()),
        "last_session": str(ctx.days[-1].date()),
        "latest_etf_start": max(first[c] for c in F.CORE),
        "months": int(len(ctx.months)),
    }
    for c in ("VIXCLS", "VXVCLS", "DTB3", "DGS10"):
        numbers[f"{c}_first"] = str(ctx.fred[c].first_valid_index().date())
    return Outcome("undecided", numbers, REPORTED)


@eda_check(
    link="failure:month_list",
    implication="Which months does the rule touch?",
    refuted_if="none written; reported only",
)
def month_list(ctx):
    m = ctx.months
    x = m[~m["discovery"]]
    return Outcome(
        "undecided",
        {
            "months": int(len(x)),
            "falls": int(x["falls"].sum()),
            "won_back": int(x["won"].sum()),
            "other_falls": int(x["other_fall"].sum()),
            "won_back_years": F.years(x[x["won"]].index),
            "discovery_won_back": int(m[m["discovery"]]["won"].sum()),
            "discovery_other_falls": int(m[m["discovery"]]["other_fall"].sum()),
        },
        REPORTED,
    )


@eda_check(
    link="failure:definition_sensitivity",
    implication="Does the count hang on the two round numbers?",
    refuted_if="none written; reported only",
)
def definition_sensitivity(ctx):
    t = F.sensitivity(ctx)
    numbers = {
        f"{i.split()[0]}N_{n}": int(t.loc[i, c])
        for i in t.index
        for n, c in (
            ("fall", "跌幅够的月份"),
            ("third", "涨回三分之一以上"),
            ("half", "涨回一半以上"),
            ("two_thirds", "涨回三分之二以上"),
        )
    }
    return Outcome("undecided", numbers, REPORTED)


@eda_check(
    link="failure:realised_above_target",
    implication="Does leaving months out make the book riskier than meant?",
    refuted_if="above 2.3% volatility means the rule buys its size by running more risk",
)
def realised_above_target(ctx):
    r = F.book_risk(ctx)
    w, o = r["vol"]["with"], r["vol"]["without"]
    return Outcome(
        _verdict(w <= 0.023, w > 0.023),
        {"vol_with": _r(w, 4), "vol_without": _r(o, 4), "target": F.TARGET},
        f"volatility {w:.2%} with the rule, {o:.2%} without, target {F.TARGET:.1%}",
    )


@eda_check(
    link="failure:limits_bind",
    implication="Do the risk limits stop the rule?",
    refuted_if="none written; reported only",
)
def limits_bind(ctx):
    b = F.book_risk(ctx)["binds"]
    return Outcome("undecided", {k: int(v) for k, v in b.items()}, REPORTED)
