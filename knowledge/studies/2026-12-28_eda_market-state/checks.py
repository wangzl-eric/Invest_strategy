"""IDEA-120 EDA: one row per implication of eda_plan.md section 2 (goal G317, 2026-12-28).

Read from ``table.json`` (part 3, no returns) and ``looks.json`` (looks 1 and 2, recorded 2026-12-28 on the released
commit). The two trace rows were known when the plan was written. Nothing here opens a price.
"""

from __future__ import annotations

import json
from pathlib import Path

from knowledge.shared.eda.checks import Outcome, eda_check

HERE = Path(__file__).resolve().parent
KNOWN = "known when the plan was written, not an open check"


def build_context(clock=None):
    ctx = json.loads((HERE / "table.json").read_text())
    ctx["looks"] = json.loads((HERE / "looks.json").read_text())["checks"]
    return ctx


@eda_check(
    link="who",
    implication="in a fall, a rule that holds 10% divided by volatility has to sell shares",
    refuted_if="SPY's volatility is higher at the low in fewer than 26 of 37 falls",
)
def volatility_rules_must_sell(ctx):
    higher = ctx["looks"]["volatility higher at the low"]
    return Outcome(
        "holds" if higher >= 26 else "refuted",
        {"falls": 37, "higher_at_the_low": higher},
        "exactly on the line; at least 30 was expected",
    )


@eda_check(
    link="pressure",
    implication="that rule sells in steps",
    refuted_if="median 5 sessions or less until half of its cut is made",
)
def selling_takes_weeks(ctx):
    median = ctx["looks"]["median sessions to half the cut"]
    return Outcome(
        "holds" if median > 5 else "refuted",
        {"falls": 37, "median_sessions": median},
        "a fall without a cut counts as 0, fixed in the plan",
    )


@eda_check(
    link="trace",
    implication="SPY, HYG and GSG fall together in falls of 60/40",
    refuted_if="all three together in half of the 37 falls or fewer",
)
def share_witnesses_lose_together(ctx):
    return Outcome("holds", {"falls": 37, "all_three_fell": 29}, KNOWN)


@eda_check(
    link="trace",
    implication="in falls of IEF gold falls and commodities rise",
    refuted_if="either in half of the 42 falls or fewer",
)
def treasury_witnesses_agree(ctx):
    return Outcome(
        "holds",
        {"falls": 42, "gold_fell": 25, "commodities_rose": 33},
        KNOWN + "; gold is little more than a coin",
    )


@eda_check(
    link="failure:sideways",
    implication="without a trend each switch turns bad about once a year",
    refuted_if="a switch turns bad more than twice a year",
)
def sideways(ctx):
    turns = [s["bad turns a year"] for s in ctx["switches"].values()]
    return Outcome(
        "holds" if max(turns) <= 2 else "refuted",
        {"fewest_a_year": min(turns), "most_a_year": max(turns)},
        "eight switches, 2006-08 to 2021-12; 0.5 to 1.5 was expected",
    )
