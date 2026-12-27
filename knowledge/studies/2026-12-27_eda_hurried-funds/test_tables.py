"""IDEA-117: the tables and rows on small weeks typed by hand, the answer worked beside each line.

No market data. The cost examples are the invented round prices of plan section 5.7.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

FOLDER = f"knowledge.studies.{Path(__file__).resolve().parent.name}"
calc = import_module(f"{FOLDER}.calc")
measure = import_module(f"{FOLDER}.measure")
context = import_module(f"{FOLDER}.context")
tables = import_module(f"{FOLDER}.position_tables")
price_tables = import_module(f"{FOLDER}.price_tables")
readers = import_module(f"{FOLDER}.readers")
D = pd.Timestamp
near = pytest.approx
BP = 1e-4


def weeks(n, start="2019-01-08"):
    return pd.DatetimeIndex(pd.date_range(start, periods=n, freq="7D")).as_unit("ns")


def wide(index, **columns):
    return pd.DataFrame(
        {k: np.resize(np.asarray(v, float), len(index)) for k, v in columns.items()},
        index,
    )


# ------------------------------------------------------------------- lines of a table


def test_a_class_with_19_pairs_is_named_and_left_out():
    names = ["energy", "metals", "grains", "livestock"]
    line = tables.by_class(
        pd.Series([0.4, 0.6, 0.9, 0.1], names),
        pd.Series([30, 20, 50, 19], names),
        names,
        window="w",
    )
    assert line["mean"] == near((0.4 + 0.6 + 0.9) / 3)
    assert line["without grains"] == near(0.5)
    assert (line["left out"], line["pairs livestock"], line["livestock"]) == (
        "livestock",
        19,
        0.1,
    )


def test_a_line_must_be_the_only_one():
    table = pd.DataFrame({"a": [1, 1], "b": [1, 2]})
    assert tables.pick(table, a=1, b=2)["b"] == 2
    with pytest.raises(KeyError):
        tables.pick(table, a=1)
    with pytest.raises(KeyError):
        tables.pick(table, a=3)


# ------------------------------------------------------------------------ the periods


def test_a_week_belongs_to_the_period_of_its_positions_day():
    days = pd.DatetimeIndex(
        [
            "2010-06-01",
            "2010-06-08",
            "2017-12-26",
            "2018-01-02",
            "2020-12-29",
            "2021-01-05",
        ]
        + ["2021-12-21", "2021-12-28", "2022-01-04", "2025-09-30"]
    )
    vix = pd.Series([40.0, 25.0, 25.1, np.nan], index=days[[1, 2, 3, 4]])
    got = {
        k: [str(d.date()) for d in v]
        for k, v in context.windows(days, vix, readers).items()
    }
    assert got["whole"] == [str(d.date()) for d in days[1:]]
    assert got["before 2018"] == ["2010-06-08", "2017-12-26"]
    assert got["from 2018"][0] == "2018-01-02" and got["from 2018"][-1] == "2025-09-30"
    assert got["from 2021"] == [
        "2021-01-05",
        "2021-12-21",
        "2021-12-28",
        "2022-01-04",
        "2025-09-30",
    ]
    assert got["to 2021"][-1] == got["2018 to 2021"][-1] == "2021-12-28"
    assert got["2018 to 2021"][0] == "2018-01-02"
    # exactly 25 is not above 25; a week without a VIX close is in neither list
    assert got["VIX above 25"] == ["2010-06-08", "2018-01-02"]
    assert got["VIX at most 25"] == ["2017-12-26"]


def test_a_contract_change_counts_only_for_a_week_that_can_be_entered():
    days = pd.DatetimeIndex(["2019-04-09", "2019-04-16", "2013-10-01"])
    published = pd.Series(
        [D("2019-04-12"), D("2019-04-19"), D("2013-10-25")], index=days
    )
    plan = calc.schedule(published, readers.sessions())
    contracts = pd.DataFrame(
        {"CL": ["CLK2019", "CLK2019", "CLX2013"], "ZC": [None] * 3}, index=days
    )
    got = context.leg_changes(contracts, plan, readers.weekly.must_change)
    # 04-09: May crude has to be left on 04-17, inside day 4 (04-15) to day 10 (04-24): yes.
    # 04-16: entry 04-23, so June crude is bought, deadline in May: no. The shutdown: no entry.
    assert list(got["CL"][:2]) == [1.0, 0.0] and np.isnan(got["CL"].iloc[2])
    assert got["ZC"].isna().all()


# -------------------------------------------------------------- 5.1: complete and late


def test_a_class_week_needs_three_markets_and_a_publication_day():
    days = weeks(4)
    full = wide(days, A=[1, 1, 1, 1], B=[1, 1, 1, 1], C=[1, 1, 1, 1], E=[1, 1, 1, 1])
    x, z, has_price = full.copy(), full.copy(), full.notna()
    x.loc[days[1], "A"] = np.nan  # three are left: complete
    z.loc[days[2], "A"] = np.nan
    has_price.loc[days[2], "B"] = False  # two are left: not complete
    published = pd.Series([D("2019-01-11")] * 3 + [pd.NaT], index=days)
    ctx = SimpleNamespace(
        x=x,
        z=z,
        has_price=has_price,
        classes={"one": list("ABCE")},
        windows={"to 2021": days},
    )
    ctx.plan = pd.DataFrame({"published": published})
    assert list(tables.complete(ctx)["one"]) == [True, True, False, False]
    assert list(tables.complete_share(ctx)["one"]) == [
        0.5,
        0.5,
    ]  # 2019 and the ten years


def test_the_five_worked_weeks_lose_seven_of_thirty_days():
    out = {
        "2013-10-01": ("2013-10-25", "shutdown 2013"),
        "2015-11-10": ("2015-11-16", "holiday"),
        "2019-03-12": ("2019-03-15", "normal"),
        "2019-04-16": ("2019-04-19", "normal"),
        "2019-11-26": ("2019-12-02", "holiday"),
    }
    days = pd.DatetimeIndex(list(out)).as_unit("ns")
    releases = pd.DataFrame(
        list(out.values()), index=days, columns=["published", "cause"]
    )
    releases["published"] = pd.to_datetime(releases["published"])
    releases["second_source"] = [False, True, False, False, False]
    plan = releases.join(calc.schedule(releases["published"], readers.sessions()))
    ctx = SimpleNamespace(
        z=wide(days, A=[1.2], B=[-0.3], C=[-1.1]),  # speaks every week
        classes={"one": ["A", "B", "C"]},
        plan=plan,
        windows=dict.fromkeys(("whole", "before 2018", "from 2018", "to 2021"), days),
    )
    line = tables.late_days(ctx).iloc[0]
    # 0 + 0 + 0 + 1 + 6 = 7 days of 6 x 5
    assert (line["speaking class-weeks"], line["days lost"]) == (5, 7)
    assert line["share lost"] == near(7 / 30) and line["all reports"] == near(7 / 30)
    late = tables.late_reports(ctx).set_index("positions day")
    assert list(late["lost"]) == [6, 1] and list(late["enterable"]) == [False, True]
    by = tables.late_by_year(ctx).set_index(["year", "cause"])
    assert tuple(by.loc[(2013, "shutdown 2013")]) == (1, 0, 1)
    assert tuple(by.loc[(2015, "holiday")]) == (1, 1, 0)
    assert tuple(by.loc[(2019, "normal")]) == (2, 0, 0)


# -------------------------------------------------------------- 5.2: how often it speaks


def _speech_ctx():
    """One class of three; speaking weeks: yes, yes, no, yes, then the last report late."""
    days = weeks(5)
    z = pd.DataFrame(
        {
            "A": [1.2, 1.6, 0.2, 1.1, 1.1],
            "B": [-0.3, 0.0, 0.0, -2.2, 0.0],
            "C": [-1.1, -1.5, 0.1, -1.0, -1.3],
        },
        index=days,
    )
    plan = pd.DataFrame({"enterable": [True, True, True, True, False]}, index=days)
    return SimpleNamespace(
        z=z, plan=plan, windows={"whole": days}, years={"none": days[:0]}
    )


def test_speaking_weeks_episodes_and_pairs_by_hand():
    ctx = _speech_ctx()
    got = tables.speech(ctx, ctx.z, {"one": ["A", "B", "C"]}, "lowest", 1.0)
    assert len(got) == 1  # a window without weeks gives no line, one class needs no sum
    line = got[0]
    # clear markets: 2, 2, 0, 3, 2 = 9 in five weeks
    assert line["clear markets a week"] == near(9 / 5)
    assert (line["speaking weeks"], line["episodes"], line["pairs entered"]) == (
        4,
        2,
        3,
    )
    # a year is 52 reports: 2 episodes in 5 weeks are 20.8 a year, 3 pairs 31.2
    assert line["episodes a year"] == near(20.8) and line["pairs a year"] == near(31.2)
    assert line["median weeks"] == 2.0  # two episodes of two weeks
    # buy C, sell A in weeks 1, 2 and 5; buy B, sell A in week 4: three of four
    assert line["same pair"] == near(3 / 4)
    assert line["speaking weeks a year"] == near(41.6)  # 4 in 5 weeks
    # what noise gives a class of three: 52 x 0.12707 speaking weeks, 52 x 0.12707 x 0.87293 episodes
    assert line["speaking weeks a year, noise"] == near(6.6075, abs=0.001)
    assert line["episodes a year, noise"] == near(5.768, abs=0.001)
    assert line["clear markets a week, noise"] == near(3 * 0.31731, abs=1e-4)
    at_1_5 = tables.speech(ctx, ctx.z, {"one": ["A", "B", "C"]}, "lowest", 1.5)[0]
    assert (at_1_5["speaking weeks"], at_1_5["episodes"]) == (
        1,
        1,
    )  # week 2 only: 1.6 and -1.5
    # two classes: four speaking weeks each are fewer than twenty, so both are named, no mean
    two = {"one": ["A", "B", "C"], "other": ["C", "B", "A"]}
    both = tables.speech(ctx, ctx.z, two, "lowest", 1.0)[-1]
    assert (both["class"], both["speaking weeks"], both["episodes"]) == ("all", 8, 4)
    assert both["left out of same pair"] == "one other" and np.isnan(both["same pair"])


def test_the_closing_line_of_061_comes_from_the_slow_form_to_2021():
    labels = {"form": tables.SLOW, "clear at": 1.0, "window": "to 2021", "class": "all"}
    right = {
        **labels,
        "same pair": 0.3,
        "episodes a year": 20.0,
        "left out of same pair": "metals",
    }
    others = [
        {**right, "form": tables.FAST, "same pair": 0.9},
        {**right, "clear at": 1.5, "same pair": 0.9},
        {**right, "window": "whole", "same pair": 0.9},
        {**right, "class": "metals", "same pair": 0.9},
    ]
    got = tables.slow_answer(pd.DataFrame([*others, right]))
    assert got == {"same_pair": 0.3, "episodes_a_year": 20.0, "left_out": "metals"}


def test_the_slow_form_gets_the_same_table_as_the_fast_one():
    ctx = SimpleNamespace(z="z", q="q", turned="t", classes="four", markets=["CL"])
    together = {"all 20": ["CL"]}
    assert tables.forms(ctx) == {
        "funds": ("z", "four", "lowest"),
        "funds, all 20 together": ("z", together, "lowest"),
        "producers turned round": ("t", "four", "lowest"),
        tables.SLOW: ("q", "four", "highest"),
        f"{tables.SLOW}, all 20 together": ("q", together, "highest"),
    }


def test_likeness_by_year_and_for_the_whole_period():
    days = pd.DatetimeIndex(["2019-01-08", "2020-01-07"]).as_unit("ns")
    z = wide(days, A=[1], B=[2], C=[3])
    lean = pd.DataFrame({"A": [1.0, 1.0], "B": [3.0, 2.0], "C": [2.0, 3.0]}, days)
    ctx = SimpleNamespace(z=z, q=z, turned=z, ratio_z=z, lean=lean, level=lean)
    ctx.classes, ctx.markets = {"one": ["A", "B", "C"]}, ["A", "B", "C"]
    ctx.windows = dict.fromkeys(tables.PERIODS, days)
    ctx.years = {"2019": days[:1], "2020": days[1:]}
    got = tables.likeness(ctx).set_index(["order", "beside", "window"])
    # products of the ranks less 2: 1 of 2 in the first week, 2 of 2 in the second; (1 + 2) / 4
    for window, by_hand in (("2019", 0.5), ("2020", 1.0), ("whole", 0.75)):
        line = got.loc[(tables.FAST, "slow lean", window)]
        assert [line[k] for k in ("within classes", "one", "all 20 together")] == [
            near(by_hand)
        ] * 3
    # the first week has no week before it
    assert np.isnan(got.loc[(tables.FAST, "the week before", "2019"), "within classes"])


# ------------------------------------------------------------------ 5.6: the heavy side


def test_pairs_by_legs_on_the_heavy_side():
    days = weeks(3)
    lean = wide(
        days, A=[0.6], B=[0.5], C=[0.2], E=[0.1]
    )  # median 0.35: A and B are heavy
    pairs = pd.DataFrame(
        {"week": days, "cls": "one", "buy": list("AAC"), "sell": list("BCE")}
    )
    ctx = SimpleNamespace(
        pairs=pairs, lean=lean, old_lean=lean * np.nan, classes={"one": list("ABCE")}
    )
    ctx.windows = dict.fromkeys(tables.PERIODS, days)
    got = tables.heavy_side(ctx).set_index(
        ["lean of", "window", "legs on the heavy side"]
    )
    for many in ("both", "one", "none"):
        assert got.loc[("producers", "whole", many), "pairs"] == 1
        assert got.loc[("producers", "whole", many), "a year"] == near(52 / 3)
    assert got.loc[(tables.OLD, "whole", "no lean known"), "pairs"] == 3


# ------------------------------------------------------------------------ 5.7: the cost


def _cost_ctx(sigma_corn=0.02, crude_changes=0.0):
    """Twenty weeks of one pair in each of two classes. Crude at 70, corn at 400 cents; the other
    class has two markets like crude at 61.25, so one trade there costs 2 bp."""
    days = weeks(20)
    pairs = pd.concat(
        [
            pd.DataFrame({"week": days, "cls": "first", "buy": "CL", "sell": "ZC"}),
            pd.DataFrame({"week": days, "cls": "second", "buy": "X", "sell": "Y"}),
        ],
        ignore_index=True,
    )
    facts = pd.DataFrame(
        {
            "multiplier": [1000, 50, 1000, 1000],
            "tick_usd": [10, 12.5, 10, 10],
            "fee": 2.25,
        },
        index=["CL", "ZC", "X", "Y"],
        dtype=float,
    )
    price = SimpleNamespace(
        settle=wide(days, CL=[70], ZC=[400], X=[61.25], Y=[61.25]),
        sigma=wide(days, CL=[0.02], ZC=[sigma_corn], X=[0.03], Y=[0.03]),
        change=wide(days, CL=[crude_changes], ZC=[0], X=[0], Y=[0]),
    )
    span = dict.fromkeys(price_tables.PERIODS, days)
    classes = {"first": ["CL", "ZC"], "second": ["X", "Y"]}
    return SimpleNamespace(
        pairs=pairs, facts=facts, price=price, windows=span, classes=classes
    )


def _k(ctx, ticks=1.0, rolls=True):
    labels = {"window": "2018 to 2021", "ticks": ticks, "rolls": rolls}
    return tables.pick(price_tables.cost(ctx), **labels)


def test_the_worked_round_trips():
    # crude 12.25/70000 = 1.75 bp, corn 14.75/20000 = 7.375 bp: K = 2 x (1.75 + 7.375)
    assert _k(_cost_ctx())["first"] == near(18.25 * BP)
    assert _k(_cost_ctx(crude_changes=1.0))["first"] == near(21.75 * BP)
    assert _k(_cost_ctx(crude_changes=1.0), rolls=False)["first"] == near(18.25 * BP)
    # sigma 2% and 1%: weights 2/3 and 4/3, K = 2 x (1.75 x 2/3 + 7.375 x 4/3) = 22.0
    assert _k(_cost_ctx(sigma_corn=0.01))["first"] == near(22.0 * BP)
    # half a tick: 7.25/70000 and 8.5/20000: 2 x (1.0357 + 4.25) = 10.571
    assert _k(_cost_ctx(), ticks=0.5)["first"] == near(2 * (7.25 / 70000 + 8.5 / 20000))
    # the second class: 12.25/61250 = 2 bp, K = 8; the mean of the two 13.125
    assert _k(_cost_ctx())["second"] == near(8 * BP) and _k(_cost_ctx())[
        "mean"
    ] == near(13.125 * BP)


def test_a_cheap_mean_still_names_the_dear_class():
    answer = price_tables._cost_row(_cost_ctx())
    assert answer.status == "holds"
    assert "first undecided, second holds" in answer.sentence
    assert "above the line for holding: first;" in answer.sentence
    assert not any(c.isdigit() for c in answer.sentence)


def test_a_leg_without_a_price_above_zero_has_no_cost():
    ctx = _cost_ctx()
    ctx.price.settle.iloc[0, 0] = -37.63
    ctx.price.settle.iloc[1, 1] = np.nan
    line = _k(ctx)
    assert line["pairs first"] == 18 and line["left out"] == "first"


# ----------------------------------------------------- 5.5: beside the price of the week


def test_the_pair_that_price_alone_would_pick():
    days = weeks(3, "2015-01-06")
    pairs = pd.DataFrame({"week": days, "cls": "one", "buy": "A", "sell": "C"})
    rho = pd.DataFrame(
        {"A": [-1.0, 0.5, -1.0], "B": [0.0, -0.5, 0.0], "C": [2.0, 1.0, np.nan]},
        index=days,
    )
    span = dict.fromkeys(price_tables.PERIODS, days)
    ctx = SimpleNamespace(pairs=pairs, windows=span, classes={"one": list("ABC")})
    ctx.price = SimpleNamespace(rho=rho)
    line = price_tables.price_alone(ctx).iloc[0]
    # week 1: lowest A, highest C, the same pair; week 2: B is lowest; week 3: C has no move
    assert (line["one"], line["pairs one"]) == (0.5, 2)
    moved = price_tables.with_funds(ctx).iloc[0]
    assert (moved["one"], moved["pairs one"]) == (1.0, 2)  # C rose more than A in both


def test_the_explained_share_uses_this_week_and_the_four_before():
    days = weeks(40, "2015-01-06")
    base = {
        "A": [1, 0, -1, 2, 0, 1, -2],
        "B": [0, 1, 1, -1, 2, -2, 0],
        "C": [-1, 2, 0, 1, -1, 0, 1],
    }
    rho = wide(days, **base)
    span = dict.fromkeys(price_tables.PERIODS, days)
    ctx = SimpleNamespace(classes={"one": list("ABC")}, windows=span)
    ctx.legs = pd.DataFrame({"week": days, "cls": "one", "market": "A"})
    ctx.price = SimpleNamespace(rho=rho)
    # built from the move of four weeks ago: five weeks explain all of it
    ctx.z = 0.7 * rho.shift(4)
    every = price_tables.explained(ctx)
    line = tables.pick(every, sample=price_tables.EVERY_WEEK, window="to 2021")
    assert (
        line["V"] == near(1.0)
        and line["b4"] == near(0.7)
        and line["b0"] == near(0.0, abs=1e-9)
    )
    assert line["market-weeks"] == 36 * 3  # the first four weeks lack a move
