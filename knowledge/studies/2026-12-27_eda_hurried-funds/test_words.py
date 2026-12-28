"""The lines of eda_plan.md sections 4 and 5 at their edges, and one test per path of section 6."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(
        f"idea117_{name}", HERE / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


words = _load("words")
HOLDS, REFUTED, UNDECIDED = words.HOLDS, words.REFUTED, words.UNDECIDED
ROWS = (*words.DECIDES, *words.CONDITION, *words.NAMED)
CLASSES = ("energy", "metals", "grains", "livestock")


def answers(**changed):
    return {**{r: HOLDS for r in ROWS}, **changed}


# ------------------------------------------------------------- section 6, path by path


def test_all_rows_hold():
    end = words.end_word(answers())
    assert end.word == "worth a return"
    assert set(end.beside) == set(words.NAMED)


@pytest.mark.parametrize("row", words.DECIDES)
def test_each_of_the_four_deciding_rows_stops_the_look(row):
    end = words.end_word(answers(**{row: REFUTED}))
    assert (end.word, end.because) == ("stop", [row])


@pytest.mark.parametrize("row", ["can_pay_cost", "not_only_last_weeks_price"])
def test_price_or_cost_undecided_is_the_joint_question(row):
    end = words.end_word(answers(**{row: UNDECIDED}))
    assert (end.word, end.because) == ("only as part of the joint question", [row])


def test_data_that_do_not_suffice_are_the_joint_question():
    end = words.end_word(answers(data_suffice=REFUTED))
    assert (end.word, end.because) == (
        "only as part of the joint question",
        ["data_suffice"],
    )


def test_takers_and_hurry_undecided_are_named_and_change_nothing():
    undecided = {"who_takes_the_other_side": UNDECIDED, "hurry_is_over": UNDECIDED}
    end = words.end_word(answers(**undecided))
    assert end.word == "worth a return"
    assert undecided.items() <= end.beside.items()


def test_data_undecided_is_named_and_changes_nothing():
    end = words.end_word(answers(data_suffice=UNDECIDED))
    assert (end.word, end.beside["data_suffice"]) == ("worth a return", UNDECIDED)


@pytest.mark.parametrize("row", words.NAMED)
def test_a_named_row_never_changes_the_word(row):
    end = words.end_word(answers(**{row: REFUTED}))
    assert (end.word, end.beside[row]) == ("worth a return", REFUTED)
    every = {r: REFUTED for r in words.NAMED}
    assert words.end_word(answers(**every)).word == "worth a return"


def test_stop_comes_before_the_joint_question():
    end = words.end_word(answers(data_suffice=REFUTED, can_pay_cost=REFUTED))
    assert (end.word, end.because) == ("stop", ["can_pay_cost"])
    assert end.beside["data_suffice"] == REFUTED
    end = words.end_word(answers(hurry_is_over=REFUTED, can_pay_cost=UNDECIDED))
    assert (end.word, end.beside["can_pay_cost"]) == ("stop", UNDECIDED)


@pytest.mark.parametrize("answer", ["error", None, "", "yes"])
def test_a_row_without_an_answer_gives_no_word(answer):
    with pytest.raises(ValueError):
        words.end_word(answers(funds_keep_adding=answer))


def test_a_row_that_is_not_there_gives_no_word():
    some = answers()
    del some["hurry_is_over"]
    with pytest.raises(ValueError):
        words.end_word(some)
    with pytest.raises(ValueError):
        words.end_word(answers(another_row=HOLDS))


# -------------------------------------------------------------- the line for IDEA-061


@pytest.mark.parametrize(
    "same_pair, episodes, line",
    [
        (0.6, 30, "still a fixed order"),
        (0.6, 8, "still a fixed order"),  # read first
        (0.3, 8, "it moves, but the longer history is missing"),
        (0.3, 20, "question left for the joint test"),
        (0.5, 12, "question left for the joint test"),  # above one half, below twelve
    ],
)
def test_the_line_for_061(same_pair, episodes, line):
    got = words.line_for_061(same_pair, episodes)
    assert got == f"{line}; the word of 2026-12-22 not to run it stands"


def test_no_line_for_061_without_its_numbers():
    with pytest.raises(ValueError):
        words.line_for_061(float("nan"), 30)


# --------------------------------------------------------------- the lines at their edges


def shares(low_year=0.95, **ten):
    whole = {**{c: 0.95 for c in CLASSES}, **ten}
    years = pd.DataFrame({c: [0.95] * 10 for c in CLASSES}, index=range(2012, 2022))
    years.loc[2014, "livestock"] = low_year
    return whole, years


def test_data_suffice():
    assert words.data_suffice(*shares()) == HOLDS
    assert words.data_suffice(*shares(energy=0.90)) == HOLDS
    assert words.data_suffice(*shares(energy=0.89)) == UNDECIDED
    assert words.data_suffice(*shares(low_year=0.80)) == HOLDS
    assert words.data_suffice(*shares(low_year=0.79)) == UNDECIDED  # one bad year
    assert words.data_suffice(*shares(energy=0.79)) == UNDECIDED  # one class only
    assert words.data_suffice(*shares(energy=0.79, metals=0.79)) == REFUTED
    assert words.data_suffice(*shares(energy=0.80, metals=0.80)) == UNDECIDED


def test_who_takes_the_other_side():
    row = words.who_takes_the_other_side
    assert row(0.5, [0.5] * 4) == HOLDS
    assert row(0.6, [0.6, 0.6, 0.49, 0.6]) == UNDECIDED
    assert row(0.49, [0.6] * 4) == REFUTED


def test_hurry_is_over():
    row = words.hurry_is_over
    assert row(0.25, 0.25, 0.25) == HOLDS
    assert row(0.2, 0.1, 0.26) == UNDECIDED
    assert row(0.26, 0.1, 0.1) == REFUTED


def test_not_only_last_weeks_price():
    row = words.not_only_last_weeks_price
    assert row(0.5, 0.5, 0.5) == HOLDS
    assert row(0.5, 0.45, 0.51) == UNDECIDED
    assert row(0.8, 0.9, 0.9) == UNDECIDED
    assert row(0.81, 0.4, 0.4) == REFUTED


def test_can_pay_cost():
    bp = 1e-4
    assert words.can_pay_cost(15 * bp) == HOLDS
    assert words.can_pay_cost(18.25 * bp) == UNDECIDED  # the worked pair of 5.7
    assert words.can_pay_cost(30 * bp) == UNDECIDED
    assert words.can_pay_cost(30.1 * bp) == REFUTED
    assert words.can_pay_cost(13.125 * bp) == HOLDS  # the mean of its two classes


def test_rows_that_are_only_named():
    assert [words.price_moves_with_funds(s) for s in (0.5, 0.55, 0.6)] == [
        REFUTED,
        UNDECIDED,
        HOLDS,
    ]
    assert [words.funds_keep_adding(s) for s in (0.5, 0.55, 0.6)] == [
        HOLDS,
        UNDECIDED,
        REFUTED,
    ]
    assert [words.hurry_in_violent_weeks(c) for c in (0.25, 0.26)] == [HOLDS, REFUTED]
    assert [words.funds_do_not_undo_in_week_1(c) for c in (-0.25, -0.26)] == [
        HOLDS,
        REFUTED,
    ]
    assert [words.takers_since_2021(a) for a in (0.5, 0.49)] == [HOLDS, REFUTED]
    assert [words.enough_pairs_beside_a_heavy_lean(n) for n in (12, 11.9)] == [
        HOLDS,
        REFUTED,
    ]


@pytest.mark.parametrize(
    "row, numbers",
    [
        ("hurry_is_over", (0.1, float("nan"), 0.1)),
        ("not_only_last_weeks_price", (None, 0.1, 0.1)),
        ("can_pay_cost", (float("nan"),)),
        ("price_moves_with_funds", (float("nan"),)),
        ("takers_since_2021", (float("nan"),)),
        ("enough_pairs_beside_a_heavy_lean", (None,)),
    ],
)
def test_a_row_without_its_number_is_an_error_and_not_an_answer(row, numbers):
    with pytest.raises(ValueError):
        getattr(words, row)(*numbers)


def test_the_roles_are_those_of_the_plan():
    checks = _load("checks")
    named = {r for r, role in checks.ROLE.items() if role == "named"}
    decides = {r for r, role in checks.ROLE.items() if role == "decides"}
    condition = {r for r, role in checks.ROLE.items() if role == "condition"}
    assert (set(words.NAMED), set(words.DECIDES)) == (named, decides)
    assert set(words.CONDITION) == condition
