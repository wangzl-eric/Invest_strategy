"""IDEA-119 EDA: one row per implication of eda_plan.md section 2, read from the saved counts (goal G316).

The lead stopped the card on 2026-12-28 before the reserved window RES-003 was opened. No check opens a price: they read
``months.json`` (count_months.py) and ``seen_years.json`` (seen_years.py, written after the stop, on years already seen).
"""

from __future__ import annotations

import json
from pathlib import Path

from knowledge.shared.eda.checks import Outcome, eda_check

HERE = Path(__file__).resolve().parent
CARD = "63-day correlation above zero (the card)"
NOT_RUN = "not run: the lead stopped the card before the reserved years were opened"


def build_context(clock=None):
    months = json.loads((HERE / "months.json").read_text())
    seen = json.loads((HERE / "seen_years.json").read_text())
    return {
        "test": months["test stretch, 1993-02 to 2005-12"],
        "used": months["used up, 2006-02 to 2025-09 (dates only)"],
        "warnings": seen[
            "warnings: joint falls among months with the warning on and off"
        ],
        "falls": seen["joint falls one by one"],
        "dollar": seen["dollar index in the joint falls, by the state before"],
    }


@eda_check(
    link="trace",
    implication="there are enough joint falls to ask",
    refuted_if="fewer than 20",
)
def enough_months(ctx):
    n = ctx["test"]["joint falls"]
    return Outcome(
        "holds" if n >= 20 else "refuted",
        {"joint_falls": n},
        "20 if the coupon runs by days: 1998-07 is a fall by convention only",
    )


@eda_check(
    link="who",
    implication="in joint falls US rates rise more than abroad",
    refuted_if="in fewer than half of the joint falls",
)
def money_goes_where_rates_rise(ctx):
    return Outcome("undecided", {}, NOT_RUN)


@eda_check(
    link="pressure",
    implication="joint falls are more frequent when the state is on (1993-06 to 2005-12)",
    refuted_if="not more frequent",
)
def state_marks_the_months(ctx):
    t = ctx["test"]
    on = t["joint falls, state on"] / t["state on"]
    off = t["joint falls, state off"] / t["state off"]
    return Outcome(
        "holds" if on > off else "refuted",
        {"share_on": round(on, 3), "share_off": round(off, 3)},
        "in this stretch only; see state_warns_in_the_seen_years",
    )


@eda_check(
    link="pressure",
    implication="the state also marks them in the years the idea comes from, in both parts",
    refuted_if="on and off differ by less than 5 points in either part (line set after the count)",
    post_hoc=True,
)
def state_warns_in_the_seen_years(ctx):
    w = ctx["warnings"][CARD]
    gaps = [e["on, %"] - e["off, %"] for e in w.values()]
    return Outcome(
        "holds" if min(gaps) >= 5 else "refuted",
        {
            f"{side}_{era[:4]}": e[f"{side}, %"]
            for era, e in w.items()
            for side in ("on", "off")
        },
        "percent of months in which both fell",
    )


@eda_check(
    link="returns",
    implication="the long dollar future earns when both fall",
    refuted_if="section 5, lines A to C",
    tier="predictive",
)
def dollar_rises_in_joint_falls(ctx):
    return Outcome("undecided", {}, NOT_RUN)


@eda_check(
    link="returns",
    implication="dollars in place of Treasuries while the state is on beats 60/40",
    refuted_if="section 5, lines D to F",
    tier="predictive",
)
def switch_beats_60_40(ctx):
    return Outcome("undecided", {}, NOT_RUN)


@eda_check(
    link="returns",
    implication="the dollar, and not only leaving Treasuries, makes the difference",
    refuted_if="section 5, line D",
    tier="predictive",
)
def switch_beats_cash(ctx):
    return Outcome("undecided", {}, NOT_RUN)


@eda_check(
    link="returns",
    implication="the switch beats the same mix with dollars held all the time",
    refuted_if="section 5, lines D to F",
    tier="predictive",
)
def switch_beats_always_dollar(ctx):
    return Outcome("undecided", {}, NOT_RUN)


@eda_check(
    link="failure:stock_bond_corr_positive",
    implication="the 63-day window turns after the damage",
    refuted_if="shown, decides nothing",
)
def state_comes_late(ctx):
    u = ctx["used"]
    return Outcome(
        "holds",
        {"joint_falls": u["joint falls"], "state_off": u["joint falls, state off"]},
        "seen years, 2006-02 to 2025-09",
    )


@eda_check(
    link="failure:other_central_banks",
    implication="the dollar falls when others raise rates more than the US",
    refuted_if="shown, decides nothing",
)
def others_raise_faster(ctx):
    return Outcome("undecided", {}, NOT_RUN)


@eda_check(
    link="failure:high_inflation",
    implication="a central bank that lets inflation run weakens the dollar as well",
    refuted_if="cannot be read in these years",
)
def inflation_left_to_run(ctx):
    return Outcome("undecided", {}, "cannot be read in 1993 to 2005; " + NOT_RUN)


@eda_check(
    link="failure:equity_bear",
    implication="in a deep fall of shares Treasuries protect again and the switch has sold them",
    refuted_if="cannot be read in these years",
)
def share_crash(ctx):
    return Outcome(
        "undecided",
        {},
        "cannot be read: the state was almost always off from 2000-09 to 2002-10; "
        + NOT_RUN,
    )


@eda_check(
    link="failure:trust_in_the_us",
    implication="trust in the US itself is lost: all three fall",
    refuted_if="shown, decides nothing",
)
def all_three_fall(ctx):
    n = [k for k, v in ctx["falls"].items() if v["dollar index %"] < -1]
    return Outcome(
        "undecided",
        {"seen_years_dollar_lost_over_1pct": len(n), "months": ", ".join(n)},
        "seen years only; " + NOT_RUN,
    )
