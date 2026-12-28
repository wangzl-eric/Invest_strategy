"""The worked examples of eda_plan.md sections 3 and 5, each worked again by hand (DX204).

The answer worked by hand stands beside every line. Tables are typed here; no data is read.
Run: python -m pytest knowledge/studies/2026-12-27_eda_hurried-funds --no-cov -q
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.futures.spec import CME_HOLIDAYS

HERE = Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(
        f"idea117_{name}", HERE / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


calc, measure = _load("calc"), _load("measure")
T = pd.Timestamp
near = pytest.approx


def weeks(n, start="2015-01-06"):
    return pd.date_range(start, periods=n, freq="7D")


def one_week(**values):
    """A wide table of one report."""
    return pd.DataFrame(values, index=weeks(1), dtype=float)


# ------------------------------------------------------------------ 3 and 5.2: the signal


def test_weekly_change_and_the_version_that_only_stands_beside_it():
    i = weeks(2)
    net, oi = pd.DataFrame({"A": [100, 160]}, i), pd.DataFrame({"A": [1000, 1200]}, i)
    # 60 contracts over last week's 1,000 = 0.06, not over this week's 1,200 (0.05)
    assert calc.weekly_change(net, oi)["A"].iloc[1] == near(0.06)
    # 160/1200 - 100/1000 = 0.13333 - 0.1
    assert calc.ratio_change(net, oi)["A"].iloc[1] == near(0.0333333, abs=1e-6)


def test_scaled_change_is_two_usual_weeks():
    x = pd.DataFrame({"A": [0.03, -0.03] * 26 + [0.06]}, weeks(53))
    size = calc.usual_size(x)
    # every past square is 0.0009, its mean 0.0009, the root 0.03; 0.06 / 0.03 = 2
    assert size["A"].iloc[-1] == near(0.03)
    assert calc.scaled(x, size)["A"].iloc[-1] == near(2.0)


def test_a_class_speaks_and_its_pair():
    three = {"c": ["one", "two", "three"]}
    talk = one_week(one=[1.2], two=[-0.3], three=[-1.1])
    p = calc.pairs(talk, three)
    # one market at 1 or more, one at -1 or less: buy the lowest, sell the highest
    assert p[["buy", "sell"]].values.tolist() == [["three", "one"]]
    silent = one_week(one=[1.2], two=[0.1], three=[0.9])  # nobody at -1 or less
    assert calc.pairs(silent, three).empty


def test_two_episodes_in_yes_yes_no_yes():
    talk = pd.DataFrame({"c": [True, True, False, True]}, weeks(4))
    assert calc.episode_starts(talk)["c"].tolist() == [True, False, False, True]
    assert calc.episode_lengths(talk["c"]) == [2, 1]


def test_slow_lean_and_its_own_past():
    # producers 1 long and 3 short: (3 - 1) / (3 + 1) = 0.5 in every report, so the mean is 0.5
    ones = pd.DataFrame({"A": [1.0] * 52}, weeks(52))
    assert calc.slow_lean(ones, 3 * ones)["A"].iloc[-1] == near(0.5)
    # 156 past values 0.40 +- d, half up and half down: mean 0.40, sum of squares 156 d^2;
    # over 155 that is 0.05^2 when d = 0.05 sqrt(155/156); (0.50 - 0.40) / 0.05 = 2
    d = 0.05 * math.sqrt(155 / 156)
    lean = pd.DataFrame({"A": [0.40 + d, 0.40 - d] * 78 + [0.50]}, weeks(157))
    assert calc.against_own_past(lean)["A"].iloc[-1] == near(2.0)


def test_most_frequent_pair_holds_two_of_four_weeks():
    p = pd.DataFrame(
        {"cls": ["c"] * 4, "buy": list("AAAB"), "sell": list("BBCA"), "week": weeks(4)}
    )
    # (A, B) twice, (A, C) once, (B, A) is another pair: 2 / 4
    assert calc.most_frequent_pair_share(p)["c"] == near(0.5)


def test_likeness_of_two_orders():
    three = {"c": ["one", "two", "three"]}
    a, b = one_week(one=[1], two=[2], three=[3]), one_week(one=[1], two=[3], three=[2])
    # ranks less their mean: (-1, 0, 1) and (-1, 1, 0); products add to 1, squares to 2 and 2
    assert measure.likeness(a, b, three) == near(0.5)
    assert measure.likeness(a, 10 * a, three) == near(1.0)
    assert math.isnan(
        measure.likeness(a, a * np.nan, three)
    )  # nothing to compare, no number


def test_what_pure_noise_would_give():
    # bell curve, four classes of 5, 5, 7 and 3 markets, 52 weeks, no data: section 2
    at = {t: calc.noise(t) for t in calc.CLEAR_SHOWN}
    assert [round(v["episodes a year"]) for v in at.values()] == [41, 14, 2]
    # the chance of one market beyond 1 on either side is 0.3173; of 20 markets, 6.3 a week. Three
    # markets speak with chance 1 - 2 x 0.8413^3 + 0.6827^3 = 0.127, five 0.305, seven 0.472:
    # 52 x (0.305 + 0.305 + 0.472 + 0.127) = 63 class-weeks a year
    assert at[1.0]["clear markets a week"] == near(6.346, abs=0.001)
    assert round(at[1.0]["speaking weeks a year"]) == 63


# ------------------------------------------------------------------ 5.1: when it is known

SESSIONS = pd.bdate_range("2013-09-01", "2019-12-31").difference(
    CME_HOLIDAYS.holidays("2013-09-01", "2019-12-31")
)


@pytest.mark.parametrize(
    "day, published, u, u_date, e, entry, exit_day, lost",
    [
        # Wed 1, Thu 2, Fri 3, Mon 4: published Friday, first usable Monday
        ("2019-03-12", "2019-03-15", 4, "2019-03-18", 4, "2019-03-18", "2019-03-26", 0),
        # Good Friday shut: Wed 1, Thu 2, Mon 3, Tue 4: usable day 3, entry waits for day 4
        ("2019-04-16", "2019-04-19", 3, "2019-04-22", 4, "2019-04-23", "2019-05-01", 0),
        # Thanksgiving shut: Wed 1, Fri 2, Mon 3, Tue 4; published on Monday, so Tuesday
        ("2019-11-26", "2019-12-02", 4, "2019-12-03", 4, "2019-12-03", "2019-12-11", 0),
        # Wed 1, Thu 2, Fri 3, Mon 4, Tue 5; published on Monday, so one day is lost
        ("2015-11-10", "2015-11-16", 5, "2015-11-17", 5, "2015-11-17", "2015-11-24", 1),
        # 2 to 4 Oct are 1 to 3, then 4-8, 9-13, 14-18, and Monday 28 Oct is day 19
        (
            "2013-10-01",
            "2013-10-25",
            19,
            "2013-10-28",
            19,
            "2013-10-28",
            "2013-10-15",
            6,
        ),
    ],
)
def test_first_usable_session_and_entry(
    day, published, u, u_date, e, entry, exit_day, lost
):
    row = calc.schedule(pd.Series({T(day): T(published)}), SESSIONS).iloc[0]
    assert (row["u"], row["e"], row["lost"]) == (u, e, lost)
    assert (row["u_date"], row["entry_date"]) == (T(u_date), T(entry))
    assert row["exit_date"] == T(exit_day)
    assert row["enterable"] == (lost < 6)


def test_share_of_days_lost():
    # (0 + 0 + 0 + 1 + 6) / (6 x 5) = 7 / 30
    assert calc.late_share(pd.Series([0, 0, 0, 1, 6])) == near(7 / 30)


# ---------------------------------------------- 5.3 and 5.4: who takes it, is it over


def two_legs():
    """One class, two legs: funds +0.06 with a usual week of 0.03, and -0.04 with 0.02. The
    other two markets of the class only fill it up."""
    x = {
        "MM": [0.06, -0.04],
        "PM": [-0.04, 0.01],
        "SD": [-0.01, 0.03],
        "OR": [-0.01, 0.0],
        "NR": [0.0, 0.0],
    }
    size = one_week(up=[0.03], down=[0.02])
    x = {k: one_week(up=[v[0]], down=[v[1]]) for k, v in x.items()}
    z = calc.scaled(x["MM"], size).assign(third=0.0)
    table = measure.legs(calc.pairs(z, {"c": ["up", "down", "third"]}))
    return table, {k: calc.scaled(v, size) for k, v in x.items() if k != "MM"}


def test_shares_of_the_other_side():
    table, xhat = two_legs()
    assert sorted(table["z"]) == [near(-2.0), near(2.0)]
    a = measure.taker_shares(table, xhat).loc["c"]
    # (0.04/0.03 + 0.01/0.02) / 4; (0.01/0.03 + 0.03/0.02) / 4; (0.01/0.03) / 4; 0
    assert a["PM"] == near(0.458333, abs=1e-6)
    assert a["SD"] == near(0.458333, abs=1e-6)
    assert a["OR"] == near(0.083333, abs=1e-6)
    assert a["NR"] == near(0.0)
    assert a.sum() == near(1.0)  # positions add to zero, so the shares add to one


def test_mean_of_two_classes():
    # (0.458333 + 0.70) / 2 = 0.579167
    mean, out = measure.class_mean(
        pd.Series({"c": 0.458333, "d": 0.70}), pd.Series({"c": 20, "d": 20})
    )
    assert (mean, out) == (near(0.579167, abs=1e-6), [])


def test_does_the_buying_go_on():
    i = weeks(3)
    x = pd.DataFrame({"up": [0.06, 0.03, 0.01], "down": [-0.04, -0.02, 0.02]}, i)
    size = pd.DataFrame({"up": [0.03] * 3, "down": [0.02] * 3}, i)
    z = calc.scaled(x, size).iloc[:1].assign(third=0.0)
    table = measure.legs(calc.pairs(z, {"c": ["up", "down", "third"]}))
    # (0.03/0.03 + 0.02/0.02) / 4 = 0.5; (0.01/0.03 - 0.02/0.02) / 4 = -0.1667
    assert measure.continuation(table, x, size, 1)[0]["c"] == near(0.5)
    assert measure.continuation(table, x, size, 2)[0]["c"] == near(-0.166667, abs=1e-6)


# ------------------------------------------------------------------ 5.5: only the price


def frames(first, second, times=1):
    """Two classes of three markets; the second class has its week ``times`` times."""
    i = weeks(times)
    a = pd.DataFrame(np.nan, index=i, columns=["a1", "a2", "a3"])
    a.iloc[0] = first
    b = pd.DataFrame([second] * times, index=i, columns=["b1", "b2", "b3"], dtype=float)
    return pd.concat([a, b], axis=1)


A, B = ["a1", "a2", "a3"], ["b1", "b2", "b3"]


def test_explained_share_of_one_class():
    z, rho = frames([1, 0, -1], [0, 0, 0]), frames([1, 1, -2], [0, 0, 0])
    fit = measure.explained_share(z, [rho], {"a": A})
    # b = (1 + 0 + 2) / (1 + 1 + 4) = 0.5; left (0.5, -0.5, 0); V = 1 - 0.5 / 2
    assert fit["b"] == [near(0.5)]
    assert fit["rows"]["eps"].tolist() == [near(0.5), near(-0.5), near(0.0)]
    assert fit["V"] == near(0.75)
    # the raw order buys the third market, the cleaned one the second
    assert z[A].iloc[0].idxmin() == "a3"
    assert fit["rows"].set_index("market")["eps"].idxmin() == "a2"


@pytest.mark.parametrize("times", [1, 2])
def test_explained_share_gives_each_class_the_same_weight(times):
    z = frames([1, 0, -1], [1, 0, -1], times)
    rho = frames([1, 1, -2], [0, 1, -1], times)
    fit = measure.explained_share(z, [rho], {"a": A, "b": B})
    # b = (3 + 1) / (6 + 2) = 0.5, squares left 0.5 and 1.5, V = 1 - 2/4. With the second week
    # twice, counting every week alike would give 1 - 3.5/6 = 0.4167; equal classes still 0.5
    assert fit["b"] == [near(0.5)]
    assert fit["V"] == near(0.5)


def test_clear_weeks_alone_push_the_explained_share_up_by_themselves():
    # plan 5.5: price explains 40% of all changes, the same formula on clear weeks alone shows 54%.
    # No random number: every pair of 101 points of the bell curve once, price part and the rest
    curve = [NormalDist().inv_cdf((k + 0.5) / 101) for k in range(101)]
    price, rest = np.repeat(curve, 101), np.tile(curve, 101)

    def three(up):  # one class of three a week, its mean is zero
        return pd.DataFrame({"up": up, "none": 0 * up, "down": -up}, weeks(101 * 101))

    z, rho = three(0.4**0.5 * price + 0.6**0.5 * rest), three(price)
    k = {"k": ["up", "none", "down"]}
    every = measure.explained_share(z, [rho], k)
    assert every["V"] == near(0.4) and every["b"] == [near(0.4**0.5)]
    # by hand: beyond 1 the mean of z^2 is 1 + 0.24197 / 0.15866 = 2.5251; left of it are
    # 0.6^2 x 2.5251 + 0.4 x 0.6 = 1.1490; 1 - 1.1490 / 2.5251 = 0.545
    clear = measure.clear_market_weeks(z, k)
    assert measure.explained_share(z, [rho], k, only=clear)["V"] == near(
        0.545, abs=0.01
    )


def test_if_price_explains_two_fifths_88_of_100_pairs_agree():
    # plan 5.5, arithmetic only. Two legs lie at least 2 apart in z; then their price moves lie
    # 0.6325 x 2 = 1.2649 apart, give or take sqrt(2 x 0.6) = 1.0954: 1.1547 times as much
    assert NormalDist().cdf(0.4**0.5 * 2 / (2 * 0.6) ** 0.5) == near(0.8759, abs=1e-4)


# ------------------------------------------------------------------ 5.6 and 5.7


def test_heavy_side_and_the_legs_on_it():
    lean = one_week(first=[0.6], second=[0.5], third=[0.2], fourth=[0.1])
    heavy = measure.heavy_side(lean)  # median (0.5 + 0.2) / 2 = 0.35
    assert heavy.iloc[0].tolist() == [1, 1, 0, 0]
    p = pd.DataFrame(
        {
            "week": list(weeks(1)) * 3,
            "buy": ["first", "first", "third"],
            "sell": ["second", "third", "fourth"],
        }
    )
    assert measure.legs_on_heavy_side(p, heavy).tolist() == [2, 1, 0]


def test_cost_of_a_round_trip():
    bp = 1e-4
    crude = measure.one_way_cost(tick_usd=10, fee=2.25, price=70, multiplier=1000)
    corn = measure.one_way_cost(tick_usd=12.5, fee=2.25, price=400, multiplier=50)
    assert crude == near(1.75 * bp)  # 12.25 / 70,000
    assert corn == near(7.375 * bp)  # 14.75 / 20,000
    assert measure.round_trip(crude, corn) == near(18.25 * bp)  # 2 (1.75 + 7.375)
    assert measure.round_trip(crude, corn, roll_1=1) == near(21.75 * bp)  # + 2 x 1.75
    w = measure.equal_risk(0.02, 0.01)  # 50 and 100, scaled to add up to 2
    assert w == (near(2 / 3), near(4 / 3))
    assert measure.round_trip(crude, corn, *w) == near(22.0 * bp)  # 2 (1.1667 + 9.8333)
    mean, _ = measure.class_mean(
        pd.Series({"c": 18.25 * bp, "d": 8 * bp}), pd.Series({"c": 20, "d": 20})
    )
    assert mean == near(13.125 * bp)
