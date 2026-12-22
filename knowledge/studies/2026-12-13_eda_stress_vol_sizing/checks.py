"""IDEA-090 EDA — the card's own analyses (design §3a): one @eda_check per row of eda_plan.md §2.

The calculations are in ``stress_vol.py``, which the notebook and the page use too. ``power_measured`` is not here:
no pass chance is computed since DX165 (deviation 2 of eda.md). The thresholds are the plan's, unchanged.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import stress_vol as S  # noqa: E402

from knowledge.shared.eda.checks import Outcome, eda_check  # noqa: E402

REPORTED = "只记录，事先没有写推翻条件。"


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff, nothing before 1993)."""
    return S.load(clock)


def _verdict(holds: bool, refuted: bool) -> str:
    return "refuted" if refuted else "holds" if holds else "undecided"


def _r(x, n=2):
    return None if x is None or pd.isna(x) else round(float(x), n)


@eda_check(
    link="who",
    implication="Holders rush to trade the four when the jump comes",
    refuted_if="volume ratio of the jump months under 1.2 in two or more funds",
)
def who_trade_in_stress(ctx):
    t = S.who_trade(ctx)
    high, low = int((t["top_mean"] >= 1.5).sum()), int((t["top_mean"] < 1.2).sum())
    numbers = {f"{f}_jump_months": _r(t.loc[f, "top_mean"]) for f in S.FOUR}
    numbers.update({f"{f}_other_months": _r(t.loc[f, "other_mean"]) for f in S.FOUR})
    return Outcome(
        _verdict(high >= 3, low >= 2),
        numbers,
        f"{high} of 4 funds at 1.5 or more, {low} under 1.2; medians "
        + ", ".join(f"{f} {t.loc[f, 'top_median']:.2f}" for f in S.FOUR),
    )


@eda_check(
    link="pressure",
    implication="The volatility of the four jumps by more than that of liquid assets",
    refuted_if="median of the four at or below the median of SPY, IEF and GLD",
)
def pressure_jump_is_theirs(ctx):
    t = S.jump_size(ctx)
    four, liquid = t.loc[S.FOUR, "p95"].median(), t.loc[S.LIQUID, "p95"].median()
    ratio = four / liquid
    with_spring = (
        t.loc[S.FOUR, "p95_with_spring"].median()
        / t.loc[S.LIQUID, "p95_with_spring"].median()
    )
    numbers = {f"p95_J_{f}": _r(t.loc[f, "p95"]) for f in S.SEVEN}
    numbers.update(
        {
            "four_median": _r(four),
            "liquid_median": _r(liquid),
            "ratio": _r(ratio),
            "ratio_with_spring": _r(with_spring),
        }
    )
    return Outcome(
        _verdict(ratio >= 1.25, ratio <= 1.0),
        numbers,
        f"four / liquid {ratio:.2f} (expected 1.25 or more); with spring 2020 {with_spring:.2f}",
    )


@eda_check(
    link="trace",
    implication="The calmer the last quarter, the larger the surprise, and more so for the four",
    refuted_if="not more negative than the liquid three in two or more of the four",
)
def trace_calm_hides_it(ctx):
    t = S.calm_hides(ctx)
    liquid = t.loc[S.LIQUID, "corr"].median()
    negative = int((t.loc[S.FOUR, "corr"] < 0).sum())
    more = int((t.loc[S.FOUR, "corr"] < liquid).sum())
    numbers = {f"rank_corr_{f}": _r(t.loc[f, "corr"]) for f in S.SEVEN}
    numbers["liquid_median"] = _r(liquid)
    return Outcome(
        _verdict(negative == 4 and more >= 3, 4 - more >= 2),
        numbers,
        f"{negative} of 4 negative, {more} of 4 more negative than the liquid median {liquid:.2f}",
    )


@eda_check(
    link="trace",
    implication="The worst stretch so far covers most later months",
    refuted_if="share of month-ends covered under 95%",
)
def trace_peak_covers(ctx):
    r = S.peak_covers(ctx)
    per = r["per_fund"]
    pooled = r["pooled_stress"]
    numbers = {f"covered_{f}": _r(per.loc[f, "share_stress"], 3) for f in S.FOUR}
    numbers.update(
        {"pooled_S": _r(pooled, 3), "pooled_sigma": _r(r["pooled_recent"], 3)}
    )
    early = per.loc[per["n_early"] > 0, ["share_stress_early", "n_early"]]
    return Outcome(
        _verdict(pooled >= 0.98, pooled < 0.95),
        numbers,
        f"S covers {pooled:.1%}, sigma {r['pooled_recent']:.1%}; nearly true by construction. Before autumn 2008: "
        + ", ".join(
            f"{f} {early.loc[f, 'share_stress_early']:.0%} of {int(early.loc[f, 'n_early'])}"
            for f in early.index
        ),
    )


@eda_check(
    link="trace",
    implication="Autumn 2008 was not beyond memory for credit; only the funds were too young to remember",
    refuted_if="ratio under 0.5 on the Baa record",
)
def trace_longer_memory(ctx):
    r = S.longer_memory(ctx)
    baa, lqd = r["baa"]["ratio"], r["lqd"]["ratio"]
    return Outcome(
        _verdict(baa >= 0.5 and lqd < 0.5, baa < 0.5),
        {
            "ratio_baa_from_1993": _r(baa),
            "ratio_lqd_own_record": _r(lqd),
            "baa_first_day": str(r["baa"]["first"].date()),
            "baa_peak_day": str(r["baa"]["peak_day"].date()),
            "lqd_peak_day": str(r["lqd"]["peak_day"].date()),
        },
        f"Baa from 1993 {baa:.2f}, LQD's own {lqd:.2f}",
    )


@eda_check(
    link="trace",
    implication="The rule is a standing cut, not a timing rule",
    refuted_if="mean g at or above 0.8",
)
def trace_standing_cut(ctx):
    t = S.standing_cut(ctx)
    mean = t["mean"].mean()
    numbers = {f"mean_g_{f}": _r(t.loc[f, "mean"]) for f in S.FOUR}
    numbers.update({f"below_half_{f}": _r(t.loc[f, "below_half"]) for f in S.FOUR})
    numbers.update(
        {"mean_g": _r(mean), "constant_share": _r(t["constant_share"].mean())}
    )
    return Outcome(
        _verdict(mean <= 0.5, mean >= 0.8),
        numbers,
        f"mean g {mean:.2f}; a constant accounts for {t['constant_share'].mean():.0%} of its sum of squares",
    )


@eda_check(
    link="returns",
    implication="For the stress they carry the four pay no more than stocks or Treasuries",
    refuted_if="median of the four above SPY by a quarter or more",
)
def returns_paid_for_stress(ctx):
    t = S.stress_paid(ctx)
    four, spy = t.loc[S.FOUR, "ratio"].median(), t.loc["SPY", "ratio"]
    numbers = {f"return_over_S_{f}": _r(t.loc[f, "ratio"], 3) for f in S.SEVEN}
    numbers.update({f"sharpe_{f}": _r(t.loc[f, "sharpe"]) for f in S.SEVEN})
    four_b, spy_b = (
        t.loc[S.FOUR, "ratio_without_spring"].median(),
        t.loc["SPY", "ratio_without_spring"],
    )
    return Outcome(
        _verdict(four < spy, four >= 1.25 * spy),
        numbers,
        f"four median {four:.3f}, SPY {spy:.3f}; with spring 2020 also out of S: {four_b:.3f} against {spy_b:.3f}",
    )


@eda_check(
    link="failure:vol_spike",
    implication="A fund's first run finds nothing in its memory",
    refuted_if="no refutation condition in the plan (reported)",
)
def fail_first_run(ctx):
    t = S.first_run(ctx)
    numbers = {f"S_over_came_{f}": _r(t.loc[f, "S_over_came"]) for f in S.FOUR}
    numbers.update({f"age_years_{f}": _r(t.loc[f, "age_years"], 1) for f in S.FOUR})
    worst, best = (
        t["S_over_came"].astype(float).min(),
        t["S_over_came"].astype(float).max(),
    )
    return Outcome(
        "undecided",
        numbers,
        REPORTED + f"S known on 2008-08-29 was {worst:.0%} to {best:.0%} of what came",
    )


@eda_check(
    link="failure:rates_rising",
    implication="In a rate shock volatility does not jump, so a stress volatility measures the wrong thing",
    refuted_if="no refutation condition in the plan (reported)",
)
def fail_rate_shock(ctx):
    t = S.rate_shock(ctx)
    numbers = {f"median_J_inside_{f}": _r(t.loc[f, "inside"]) for f in S.FOUR}
    numbers.update({f"median_J_outside_{f}": _r(t.loc[f, "outside"]) for f in S.FOUR})
    return Outcome(
        "undecided",
        numbers,
        REPORTED
        + f"median J {t['inside'].mean():.2f} inside against {t['outside'].mean():.2f} outside "
        f"(average of the four; {int(t['n_inside'].max())} month-ends inside)",
    )


@eda_check(
    link="failure:low_vol",
    implication="In long calm markets the rule holds the least and gives up the carry for years",
    refuted_if="no refutation condition in the plan (reported)",
)
def fail_long_calm(ctx):
    r = S.long_calm(ctx)
    t = r["table"]
    numbers = {f"mean_g_inside_{f}": _r(t.loc[f, "inside"]) for f in S.FOUR}
    numbers.update({f"mean_g_outside_{f}": _r(t.loc[f, "outside"]) for f in S.FOUR})
    numbers["longest_run_months_all_below_half"] = r["longest_months"]
    return Outcome(
        "undecided",
        numbers,
        REPORTED
        + f"mean g {t['inside'].mean():.2f} inside low_vol against {t['outside'].mean():.2f} outside; "
        f"longest run with all four under 0.5: {r['longest_months']} months",
    )


@eda_check(
    link="failure:qe_expanding",
    implication="When the central bank buys, a run ends sooner and the old peak overstates the risk",
    refuted_if="no refutation condition in the plan (reported)",
)
def fail_backstop(ctx):
    t = S.backstop(ctx)
    kept = t[~t["spring"]]
    inside, outside = (
        kept[kept["qe"] == 1]["sessions"],
        kept[kept["qe"] == 0]["sessions"],
    )
    spring = t[t["spring"]]["sessions"]
    return Outcome(
        "undecided",
        {
            "runs_inside_qe": int(len(inside)),
            "median_sessions_inside": _r(inside.median(), 1),
            "runs_outside_qe": int(len(outside)),
            "median_sessions_outside": _r(outside.median(), 1),
            "runs_in_spring_2020": int(len(spring)),
            "median_sessions_spring_2020": _r(spring.median(), 1),
        },
        REPORTED + f"{len(inside)} runs inside qe_expanding, {len(outside)} outside",
    )


@eda_check(
    link="failure:coverage",
    implication="The inputs cover the window",
    refuted_if="no refutation condition in the plan (reported)",
)
def coverage(ctx):
    t = S.coverage_table(ctx)
    return Outcome(
        "undecided",
        {
            f"first_S_{f}": str(pd.Timestamp(t.loc[f, "first_S_month_end"]).date())
            for f in S.FOUR
        },
        REPORTED
        + f"{len(ctx.months)} month-ends, {ctx.months[0].date()} to {ctx.months[-1].date()}; "
        f"{len(ctx.keep_j)} used for J, {len(ctx.keep_level)} for levels",
    )


@eda_check(
    link="failure:rest_of_book",
    implication="What fills the space the four leave",
    refuted_if="no refutation condition in the plan (reported)",
)
def rest_of_book(ctx):
    r = S.rest_of_book()
    risk, vol, w = r["risk"], r["vol"], r["weights"]

    def med(frame, book, col):
        rows = frame[(frame["book"] == book) & ~S.in_spring(frame["date"])]
        return float(rows[col].median())

    numbers = {
        "stock_risk_share_before": _r(med(risk, "before", "股票")),
        "stock_risk_share_after": _r(med(risk, "after", "股票")),
        "cash_after": _r(med(w, "after", "现金")),
        "cash_before": _r(med(w, "before", "现金")),
        "forecast_vol_before": _r(med(vol, "before", "vol"), 3),
        "forecast_vol_after": _r(med(vol, "after", "vol"), 3),
    }
    return Outcome(
        "undecided",
        numbers,
        REPORTED
        + f"median over {r['start'].date()} on: stock sleeve from {numbers['stock_risk_share_before']:.0%} "
        f"to {numbers['stock_risk_share_after']:.0%} of forecast risk",
    )


@eda_check(
    link="failure:overlap_with_gate",
    implication="Is anything left for the VIX-curve gate on the same four funds (goal G118)",
    refuted_if="no refutation condition in the plan (reported)",
)
def overlap_with_gate(ctx):
    t = S.four_after()
    t = t[~S.in_spring(t.index)]
    before, after = t["before"].sum(axis=1).median(), t["after"].sum(axis=1).median()
    return Outcome(
        "undecided",
        {"four_weight_before": _r(before), "four_weight_after": _r(after)},
        REPORTED
        + f"median weight of the four {before:.0%} before the rule, {after:.0%} after",
    )
