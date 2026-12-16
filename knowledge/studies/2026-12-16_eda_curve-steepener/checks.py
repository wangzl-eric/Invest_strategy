"""IDEA-097 EDA: the card's own analyses (design §3a), one @eda_check per row of eda_plan.md §2.

Written 2026-12-16 with the plan (G147), before any data run. The checks are not written yet; each returns
"undecided" until the run, which waits for the lead. Nothing after 2021-12-31 is read (DX136).
"""

from __future__ import annotations

from types import SimpleNamespace

from knowledge.shared.eda.checks import Outcome, eda_check

TRAIN_END = "2021-12-31"


def build_context(clock=TRAIN_END):
    """Everything the checks read, loaded once (lake only, cut at the training end). Filled at the run."""
    return SimpleNamespace(clock=clock)


def _todo(name):
    return Outcome("undecided", {}, f"{name}: not run yet (plan only, G147)")


@eda_check(
    link="who",
    implication="the 2-year moves with the policy rate, the 10-year much less",
    refuted_if="10y beta >= 2y beta",
)
def front_end_follows_policy(ctx):
    return _todo("front_end_follows_policy")


@eda_check(
    link="pressure",
    implication="at each first cut the 2-year priced less easing than came",
    refuted_if="larger in 3 or fewer of 7",
)
def easing_underpriced(ctx):
    return _todo("easing_underpriced")


@eda_check(
    link="trace",
    implication="slope changes trend over months (VR6 > 1)",
    refuted_if="VR6 <= 1",
)
def slope_trend_persistence(ctx):
    return _todo("slope_trend_persistence")


@eda_check(
    link="trace",
    implication="the curve steepens in the 12 months after the first cut",
    refuted_if="positive in 3 or fewer of 7",
)
def steepening_in_easing(ctx):
    return _todo("steepening_in_easing")


@eda_check(
    link="failure:curve_inverted",
    implication="the steepener pays carry while inverted",
    refuted_if="carry not negative when inverted",
)
def carry_when_inverted(ctx):
    return _todo("carry_when_inverted")


@eda_check(
    link="failure:hiking_cycle",
    implication="the slope flattens in hiking cycles",
    refuted_if="slope not falling in hiking months",
)
def hiking_flattens(ctx):
    return _todo("hiking_flattens")


@eda_check(
    link="failure:policy_reversal",
    implication="the slope trend breaks at policy turns",
    refuted_if="none (a count)",
)
def policy_turns(ctx):
    return _todo("policy_turns")


@eda_check(
    link="failure:high_inflation",
    implication="bear steepening when inflation is high",
    refuted_if="corr not higher in high inflation",
)
def bear_steepening(ctx):
    return _todo("bear_steepening")


@eda_check(
    link="failure:zero_rates",
    implication="at the zero bound the slope moves with the 10-year only",
    refuted_if="2y share not lower at ZLB",
)
def zlb_pins_front(ctx):
    return _todo("zlb_pins_front")


@eda_check(
    link="trace",
    implication="the FRED-built steepener tracks the futures steepener",
    refuted_if="daily corr below 0.80",
)
def fred_vs_futures(ctx):
    return _todo("fred_vs_futures")


@eda_check(
    link="returns",
    implication="the scaled steepener carries little level or equity risk",
    refuted_if="a beta beyond +-0.5",
)
def level_neutral(ctx):
    return _todo("level_neutral")
