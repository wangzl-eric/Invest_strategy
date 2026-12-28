"""IDEA-117: the lines of eda_plan.md sections 4 and 5, the end word and the line for IDEA-061.

Written 2026-12-27 (goal G304) before any data run. The code prints the word; nobody chooses it.
A line stands here once. After the first data run no number in this file moves.
"""

from __future__ import annotations

import math
from typing import Dict, List, Mapping, NamedTuple, Sequence

import pandas as pd

HOLDS, REFUTED, UNDECIDED = "holds", "refuted", "undecided"

DECIDES = (
    "who_takes_the_other_side",
    "hurry_is_over",
    "not_only_last_weeks_price",
    "can_pay_cost",
)
CONDITION = ("data_suffice",)
NAMED = (
    "price_moves_with_funds",
    "funds_keep_adding",
    "hurry_in_violent_weeks",
    "funds_do_not_undo_in_week_1",
    "takers_since_2021",
    "enough_pairs_beside_a_heavy_lean",
)
NEEDS_BOTH = (
    "not_only_last_weeks_price",
    "can_pay_cost",
)  # undecided = joint question at most

STOP = "stop"
JOINT = "only as part of the joint question"
WORTH = "worth a return"

FIXED_ORDER = "still a fixed order"
SHORT_HISTORY = "it moves, but the longer history is missing"
JOINT_TEST = "question left for the joint test"
STANDS = "the word of 2026-12-22 not to run it stands"

DATA_HOLDS, DATA_LOW = 0.90, 0.80  # share of complete class-weeks
HALF = 0.5  # the producers' share of what the funds trade
QUARTER = 0.25  # of the wave, still arriving while we hold
PRICE_HOLDS, PRICE_REFUTED = 0.5, 0.8  # share of the change that price explains
COST_HOLDS, COST_REFUTED = 0.0015, 0.0030  # one round trip, part of the money traded
PAIR_REFUTED, PAIR_HOLDS = 0.50, 0.60  # pairs that moved the funds' way
ADD_HOLDS, ADD_REFUTED = 0.50, 0.60  # legs still going the same way in weeks 3 and 4
PAIRS_A_YEAR = 12  # both legs on the heavy side
SAME_PAIR, EPISODES_A_YEAR = 0.5, 12  # the line for IDEA-061


def _given(*numbers) -> None:
    """A row that lacks its data gives no answer: it stops with an error."""
    if not numbers or any(n is None or not math.isfinite(float(n)) for n in numbers):
        raise ValueError(f"a number this row needs is missing: {numbers}")


# ------------------------------------------------------------- one function per row


def data_suffice(ten_years: Mapping[str, float], by_year: pd.DataFrame) -> str:
    """``ten_years``: class -> share of complete class-weeks 2012 to 2021; ``by_year``: the same
    share, year x class."""
    _given(*ten_years.values(), *by_year[list(ten_years)].to_numpy().ravel())
    if sum(v < DATA_LOW for v in ten_years.values()) >= 2:
        return REFUTED
    every_year = (by_year[list(ten_years)] >= DATA_LOW).all(axis=None)
    if all(v >= DATA_HOLDS for v in ten_years.values()) and every_year:
        return HOLDS
    return UNDECIDED


def who_takes_the_other_side(whole: float, cuts: Sequence[float]) -> str:
    """``cuts``: before 2018, from 2018, funds buying, funds selling."""
    _given(whole, *cuts)
    if whole < HALF:
        return REFUTED
    return HOLDS if len(cuts) == 4 and all(c >= HALF for c in cuts) else UNDECIDED


def hurry_is_over(whole: float, before_2018: float, from_2018: float) -> str:
    _given(whole, before_2018, from_2018)
    if whole > QUARTER:
        return REFUTED
    return HOLDS if max(before_2018, from_2018) <= QUARTER else UNDECIDED


def not_only_last_weeks_price(
    whole: float, before_2018: float, from_2018: float
) -> str:
    _given(whole, before_2018, from_2018)
    if whole > PRICE_REFUTED:
        return REFUTED
    return HOLDS if max(whole, before_2018, from_2018) <= PRICE_HOLDS else UNDECIDED


def can_pay_cost(round_trip: float) -> str:
    _given(round_trip)
    if round_trip > COST_REFUTED:
        return REFUTED
    return HOLDS if round_trip <= COST_HOLDS else UNDECIDED


def price_moves_with_funds(share: float) -> str:
    _given(share)
    if share <= PAIR_REFUTED:
        return REFUTED
    return HOLDS if share >= PAIR_HOLDS else UNDECIDED


def funds_keep_adding(share: float) -> str:
    _given(share)
    if share >= ADD_REFUTED:
        return REFUTED
    return HOLDS if share <= ADD_HOLDS else UNDECIDED


def hurry_in_violent_weeks(c_2: float) -> str:
    _given(c_2)
    return REFUTED if c_2 > QUARTER else HOLDS


def funds_do_not_undo_in_week_1(c_1: float) -> str:
    _given(c_1)
    return REFUTED if c_1 < -QUARTER else HOLDS


def takers_since_2021(share: float) -> str:
    _given(share)
    return REFUTED if share < HALF else HOLDS


def enough_pairs_beside_a_heavy_lean(pairs_a_year: float) -> str:
    _given(pairs_a_year)
    return REFUTED if pairs_a_year < PAIRS_A_YEAR else HOLDS


# ------------------------------------------------------------------------- the end


class End(NamedTuple):
    word: str
    because: List[str]  # the rows that made the word
    beside: Dict[str, str]  # named beside the word; they never change it


def end_word(answers: Mapping[str, str]) -> End:
    """Plan section 6, read in its order. All eleven rows must have one of the three answers: a
    row in error or without its data gives no word."""
    rows = (*DECIDES, *CONDITION, *NAMED)
    bad = {
        r: answers.get(r)
        for r in rows
        if answers.get(r) not in (HOLDS, REFUTED, UNDECIDED)
    }
    if bad or set(answers) - set(rows):
        raise ValueError(f"no word: {bad or sorted(set(answers) - set(rows))}")
    refuted = [r for r in DECIDES if answers[r] == REFUTED]
    joint = [r for r in NEEDS_BOTH if answers[r] == UNDECIDED]
    joint += [r for r in CONDITION if answers[r] == REFUTED]
    if refuted:
        word, because = STOP, refuted
    elif joint:
        word, because = JOINT, joint
    else:
        word, because = WORTH, []
    open_rows = [r for r in (*DECIDES, *CONDITION) if answers[r] != HOLDS]
    beside = {r: answers[r] for r in open_rows if r not in because}
    beside.update({r: answers[r] for r in NAMED})
    return End(word, because, beside)


def line_for_061(same_pair: float, episodes_a_year: float) -> str:
    """From the slow table of 5.2, 2010-06 to 2021. No line reopens the card."""
    _given(same_pair, episodes_a_year)
    if same_pair > SAME_PAIR:
        line = FIXED_ORDER
    elif episodes_a_year < EPISODES_A_YEAR:
        line = SHORT_HISTORY
    else:
        line = JOINT_TEST
    return f"{line}; {STANDS}"
