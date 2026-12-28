"""IDEA-117: each row reads the line of its table that eda_plan.md names, and no other.

Every table here holds 9 in all its lines except the ones the plan names. A row that read another
sample, period, week, trader class or tick size would show a 9.
"""

from __future__ import annotations

from importlib import import_module
from itertools import product
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from knowledge.shared.eda.checks import run_checks

checks = import_module(
    f"knowledge.studies.{Path(__file__).resolve().parent.name}.checks"
)
tables, price_tables = checks.tables, checks.price_tables
CLASSES = ("energy", "metals", "grains", "livestock")
SAMPLES, LEGS = tuple(tables.SAMPLES), "legs"
near = pytest.approx


def lines(labels, right):
    """A table with one line per combination of labels: 9 everywhere but in the lines ``right``."""
    rows = []
    for key in product(*labels.values()):
        value = right.get(key, 9.0)
        names = ("mean", "V", "a year", "without grains", *CLASSES)
        rows.append({**dict(zip(labels, key)), **dict.fromkeys(names, value)})
    assert set(right) <= {tuple(r[k] for k in labels) for r in rows}
    return pd.DataFrame(rows).assign(
        **{"left out": "", **{f"pairs {c}": 30 for c in CLASSES}}
    )


def answer(row, monkeypatch, module, maker, table):
    monkeypatch.setattr(module, maker, lambda ctx: table)
    ctx = SimpleNamespace(
        classes=dict.fromkeys(CLASSES, []), windows={"VIX above 25": range(44)}
    )
    got = run_checks(checks, ctx, only=[row])[0]
    assert not got.error, got.error
    return got, ctx


TAKERS = {
    "sample": SAMPLES,
    "window": (*tables.PERIODS, "from 2021"),
    "side": tuple(tables.SIDES),
    "taker": ("PM", "SD", "OR", "NR", "PM and SD", tables.OLD),
}
WAVES = {
    "sample": SAMPLES,
    "window": (*tables.PERIODS, "VIX above 25", "VIX at most 25"),
    "number": ("C1", "C2", "C3", "C4", tables.SAME_WAY),
}


def test_who_takes_the_other_side(monkeypatch):
    right = {
        (LEGS, "whole", "both", "PM"): 0.61,
        (LEGS, "before 2018", "both", "PM"): 0.62,
        (LEGS, "from 2018", "both", "PM"): 0.63,
        (LEGS, "whole", "funds buying", "PM"): 0.64,
        (LEGS, "whole", "funds selling", "PM"): 0.65,
        **{
            (LEGS, "whole", "both", k): v
            for k, v in (("SD", 0.2), ("OR", 0.1), ("NR", 0.09))
        },
    }
    table = lines(TAKERS, right)
    got, _ = answer("who_takes_the_other_side", monkeypatch, tables, "takers", table)
    numbers = dict(got.outcome.numbers)
    assert got.status == "holds" and numbers.pop("pairs") == 120
    assert list(numbers.values()) == near(
        [0.61, 0.62, 0.63, 0.64, 0.65, 0.61, 0.2, 0.1, 0.09]
    )
    # one cut below one half is enough to leave it open, and the class below one half is named
    right[(LEGS, "whole", "funds selling", "PM")] = 0.49
    table = lines(TAKERS, right)
    whole = (
        (table["sample"] == LEGS)
        & (table["window"] == "whole")
        & (table["side"] == "both")
    )
    table.loc[whole & (table["taker"] == "PM"), "energy"] = 0.31
    got, _ = answer("who_takes_the_other_side", monkeypatch, tables, "takers", table)
    assert (got.status, got.outcome.note) == (
        "undecided",
        "producers have less than half in energy",
    )


def test_takers_since_2021(monkeypatch):
    values = {"PM": 0.51, "SD": 0.3, "OR": 0.1, "NR": 0.09}
    right = {(LEGS, "from 2021", "both", k): v for k, v in values.items()}
    got, _ = answer(
        "takers_since_2021", monkeypatch, tables, "takers", lines(TAKERS, right)
    )
    assert got.status == "holds" and {
        k: got.outcome.numbers[k] for k in values
    } == near(values)


def test_hurry_is_over(monkeypatch):
    right = {
        (LEGS, "whole", "C2"): 0.21,
        (LEGS, "before 2018", "C2"): 0.22,
        (LEGS, "from 2018", "C2"): 0.23,
        **{(LEGS, "whole", k): v for k, v in (("C1", 0.5), ("C3", 0.04), ("C4", 0.03))},
    }
    got, _ = answer("hurry_is_over", monkeypatch, tables, "waves", lines(WAVES, right))
    numbers = dict(got.outcome.numbers)
    assert got.status == "holds" and numbers.pop("pairs") == 120
    assert list(numbers.values()) == near([0.21, 0.22, 0.23, 0.21, 0.5, 0.04, 0.03])


@pytest.mark.parametrize(
    "row, window, number, value",
    [
        ("funds_keep_adding", "whole", tables.SAME_WAY, 0.44),
        ("funds_do_not_undo_in_week_1", "whole", "C1", 0.33),
    ],
)
def test_rows_with_one_number_of_the_legs(monkeypatch, row, window, number, value):
    table = lines(WAVES, {(LEGS, window, number): value})
    got, _ = answer(row, monkeypatch, tables, "waves", table)
    assert got.status == "holds" and list(got.outcome.numbers.values()) == near(
        [value, value, 120]
    )


def test_hurry_in_violent_weeks(monkeypatch):
    right = {(LEGS, "VIX above 25", "C2"): 0.24, (LEGS, "VIX at most 25", "C2"): 0.11}
    got, _ = answer(
        "hurry_in_violent_weeks", monkeypatch, tables, "waves", lines(WAVES, right)
    )
    assert got.status == "holds"
    assert list(got.outcome.numbers.values()) == near([0.24, 0.11, 44, 120])


def test_violent_weeks_with_too_few_pairs_in_every_class_say_so(monkeypatch):
    right = {
        (LEGS, "VIX above 25", "C2"): float("nan"),
        (LEGS, "VIX at most 25", "C2"): 0.11,
    }
    table = lines(WAVES, right)
    row = "hurry_in_violent_weeks"
    table["left out"] = "energy metals grains"
    # three classes left out and still no mean: an error, no word
    with pytest.raises(AssertionError):
        answer(row, monkeypatch, tables, "waves", table)
    table["left out"] = "energy metals grains livestock"
    got, _ = answer(row, monkeypatch, tables, "waves", table)
    assert (
        got.status == "undecided" and got.outcome.note == "too few pairs in every class"
    )
    assert "C2 violent" not in got.outcome.numbers


def test_enough_pairs_beside_a_heavy_lean(monkeypatch):
    legs = (*tables.HEAVY.values(), tables.UNKNOWN)
    labels = {"lean of": ("producers", tables.OLD), "window": tables.PERIODS}
    labels["legs on the heavy side"] = legs
    right = {
        ("producers", "whole", k): v
        for k, v in (("both", 11.9), ("one", 20.0), ("none", 8.0))
    }
    right[(tables.OLD, "whole", "both")] = 14.0
    table = lines(labels, right)
    row = "enough_pairs_beside_a_heavy_lean"
    got, _ = answer(row, monkeypatch, tables, "heavy_side", table)
    # the producers' lean decides, not the old report's
    assert got.status == "refuted"
    assert list(got.outcome.numbers.values()) == near([11.9, 20.0, 8.0, 14.0])


def test_data_suffice(monkeypatch):
    years = [str(y) for y in range(2010, 2022)]
    share = pd.DataFrame(
        {"reports of": [*years, "2012 to 2021"], **dict.fromkeys(CLASSES, 0.97)}
    )
    share.loc[
        share["reports of"] < "2012", list(CLASSES)
    ] = 0.1  # 2010 and 2011 do not count
    share.loc[share["reports of"] == "2012 to 2021", list(CLASSES)] = 0.96
    share.loc[share["reports of"] == "2016", "livestock"] = 0.81
    got, _ = answer("data_suffice", monkeypatch, tables, "complete_share", share)
    assert (got.status, got.outcome.note) == ("holds", "")
    assert got.outcome.numbers == {}  # counted in the CME files: not for the repo
    share.loc[share["reports of"] == "2016", "livestock"] = 0.79
    got, _ = answer("data_suffice", monkeypatch, tables, "complete_share", share)
    assert got.status == "undecided" and got.outcome.note.endswith("livestock")


def test_the_price_row_reads_all_weeks_and_not_the_legs(monkeypatch):
    every = price_tables.EVERY_WEEK
    labels = {
        "sample": (
            every,
            f"{every}, without grains",
            price_tables.ON_LEGS,
            "energy alone",
        )
    }
    labels["window"] = price_tables.PERIODS
    right = {(every, w): v for w, v in zip(price_tables.PERIODS, (0.41, 0.42, 0.43))}
    row, table = "not_only_last_weeks_price", lines(labels, right)
    got, ctx = answer(row, monkeypatch, price_tables, "explained", table)
    assert got.status == "holds" and got.outcome.numbers == {}
    assert list(price_tables.ROWS[row](ctx).numbers.values()) == near(
        [0.41, 0.42, 0.43]
    )
    assert price_tables.PERIODS == ("to 2021", "before 2018", "2018 to 2021")


def test_the_row_on_price_and_funds_reads_the_whole_period(monkeypatch):
    table = lines({"window": price_tables.PERIODS}, {("to 2021",): 0.66})
    row = "price_moves_with_funds"
    got, ctx = answer(row, monkeypatch, price_tables, "with_funds", table)
    assert got.status == "holds" and got.outcome.numbers == {}
    assert price_tables.ROWS[row](ctx).numbers == {"share of pairs": 0.66}


def test_the_cost_row_reads_one_tick_with_rolls_in_2018_to_2021(monkeypatch):
    labels = {
        "window": price_tables.PERIODS,
        "ticks": (1.0, 0.5),
        "rolls": (True, False),
    }
    table = lines(labels, {("2018 to 2021", 1.0, True): 0.0014})
    got, ctx = answer("can_pay_cost", monkeypatch, price_tables, "cost", table)
    assert got.status == "holds" and got.outcome.numbers == {}
    assert set(price_tables.ROWS["can_pay_cost"](ctx).numbers.values()) == {0.0014}
