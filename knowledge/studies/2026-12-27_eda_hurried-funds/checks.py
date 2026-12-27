"""IDEA-117 EDA: the rows of eda_plan.md section 4, declared and not written yet.

Written 2026-12-27 (goal G304) with the plan. Nothing here reads data: ``build_context``
refuses, so ``eda run`` cannot produce a result before the plan is committed and pushed and
the known answers of plan section 5 are tests that pass. When it is written, it hands out
only weekly frames that end on each week's positions day, never a price panel.
"""

from __future__ import annotations

from knowledge.shared.eda.checks import Outcome, eda_check

# What each row may do to the end word (plan section 6).
ROLE = {
    "data_suffice": "condition",
    "who_takes_the_other_side": "decides",
    "hurry_is_over": "decides",
    "can_pay_cost": "decides",
    "not_only_last_weeks_price": "decides",
    "price_moves_with_funds": "named",
    "funds_keep_adding": "named",
    "hurry_in_violent_weeks": "named",
    "funds_do_not_undo_in_week_1": "named",
    "takers_since_2021": "named",
    "enough_pairs_beside_a_heavy_lean": "named",
}
# Rows made from exchange prices: no number and no digit of theirs is ever committed.
PRICE_ROWS = ("not_only_last_weeks_price", "price_moves_with_funds", "can_pay_cost")


def build_context(clock=None):
    raise RuntimeError(
        "IDEA-117: plan only. The checks are written after eda_plan.md is committed "
        "and pushed (goal G304, second workflow)."
    )


@eda_check(
    link="trace",
    implication=(
        "positions, scale, price move and release day are there together in nearly every "
        "week"
    ),
    refuted_if="below 0.80 over the ten years in two or more classes",
)
def data_suffice(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="who",
    implication="in clear weeks producers and merchants take most of what funds trade",
    refuted_if="PM share below 0.5 over the whole period",
)
def who_takes_the_other_side(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="trace",
    implication="the funds have mostly finished when we would hold",
    refuted_if="$C_2$ above 0.25 over the whole period",
)
def hurry_is_over(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="returns",
    implication="the published 0.30% is at least twice the cost of one round trip of the pair",
    refuted_if="cost above 0.30% in 2018 to 2021",
)
def can_pay_cost(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="failure:price_only",
    implication="the position change says something the last five weeks of price do not",
    refuted_if="$V$ above 0.8 over the whole period",
)
def not_only_last_weeks_price(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="pressure",
    implication=(
        "the price moved the funds' way in the same week, so there is something to give "
        "back"
    ),
    refuted_if="at most 50%",
)
def price_moves_with_funds(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="failure:news",
    implication="if the change carried news, funds would still be adding after our exit",
    refuted_if="at least 60%",
)
def funds_keep_adding(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="failure:high_vol",
    implication="the hurry is also over in violent weeks",
    refuted_if="$C_2$ above 0.25 in violent weeks",
)
def hurry_in_violent_weeks(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="failure:over_early",
    implication="funds are not already undoing the trade in the first week",
    refuted_if="$C_1$ below -0.25",
)
def funds_do_not_undo_in_week_1(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="failure:post_2021",
    implication="producers still take most of it from 2021 on",
    refuted_if="PM share below 0.5",
)
def takers_since_2021(ctx):
    return Outcome("undecided", {}, "not written yet")


@eda_check(
    link="failure:slow_lean",
    implication=(
        "the part of the trade for which a payment was published happens often enough to "
        "be a habit"
    ),
    refuted_if="fewer than 12 a year, four classes together",
)
def enough_pairs_beside_a_heavy_lean(ctx):
    return Outcome("undecided", {}, "not written yet")
