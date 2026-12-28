"""The handbook of a saved basket (G307): the exposure and loan sums by hand, then the committed files.

The first part uses made-up numbers, none of them a market price. The second reads only the files in the handbook's
folder, so it runs without the price lake.
"""

import ast
import copy
import importlib.util
import json
import math
import re
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "alpha_research/research/strategies/saved_basket_v1/handbook"
spec = importlib.util.spec_from_file_location(
    "build_basket_handbook", FOLDER / "build_basket_handbook.py"
)
bb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bb)

VERSIONS = ["saved", "buy_only"]


# --- by hand ----------------------------------------------------------------------------------------------------------


def two_books():
    days = pd.DatetimeIndex(["2001-01-30", "2001-01-31", "2001-02-01"])
    weights = {
        "a": pd.DataFrame(
            {"SPY": [1.0, 0.5, 0.0], "BIL": [0.0, 0.5, 1.0], "SHY": [0.0, 0.0, 0.0]},
            index=days,
        ),
        "b": pd.DataFrame(
            {"SPY": [-0.5, -0.5, 0.0], "SHY": [0.5, 0.0, 1.0], "HYG": [0.0, 0.5, 0.0]},
            index=days,
        ),
    }
    sizes = pd.DataFrame(
        {"a": [2.0, 1.0], "b": [1.0, 3.0]},
        index=pd.PeriodIndex(["2001-01", "2001-02"], freq="M"),
    )
    return weights, sizes, days


def test_exposure_of_two_strategies_over_three_days():
    out = bb.exposure(*two_books())
    # day 1: a = 2 x {SPY 1}; b = 1 x {SPY -0.5, SHY 0.5}
    # day 2: a = 2 x {SPY 0.5, BIL 0.5}; b = 1 x {SPY -0.5, HYG 0.5}
    # day 3 (February's sizes): a = 1 x {BIL 1}; b = 3 x {SHY 1}
    assert out["shares"].tolist() == [1.5, 0.5, 0.0]
    assert out["shy"].tolist() == [0.5, 0.0, 3.0]
    assert out["cash"].tolist() == [0.0, 1.0, 1.0]
    assert out["credit"].tolist() == [0.0, 0.5, 0.0]
    assert out["treasuries"].tolist() == [0.0, 0.0, 0.0]
    # not netted across strategies: a long 2 of SPY and b short 0.5 of it make gross 2.5 and shares 1.5
    assert out["gross"].tolist() == [3.0, 3.0, 4.0]
    assert out["money_with_shy"].tolist() == [2.5, 1.5, 3.0]
    assert out["money_without_shy"].tolist() == [2.0, 1.5, 0.0]
    assert out["shorts"].tolist() == [0.5, 0.5, 0.0]


def test_the_limits_count_nets_one_fund_and_leaves_cash_out():
    out = bb.exposure(*two_books())
    both = pd.concat({v: out for v in VERSIONS}, axis=1)
    both.columns = [f"{v}:{c}" for v, c in both.columns]
    got = bb.with_the_limits_count(both)
    # day 1: SPY 2 - 0.5 and SHY 0.5; day 2: SPY 1 - 0.5 and HYG 0.5, a's BIL left out; day 3: b's SHY 3, BIL left out
    assert got["saved:held"].tolist() == [2.0, 1.0, 3.0]
    assert got["buy_only:money_netted"].tolist() == [2.0, 1.0, 3.0]
    assert got["saved:shorts_netted"].tolist() == [0.0, 0.0, 0.0]
    # a fund short after netting is held (the limit counts it) but no money is spent on it: SPY -1, IEF 1
    short = both.iloc[:1] * 0.0
    for v in VERSIONS:
        short[[f"{v}:shares", f"{v}:treasuries", f"{v}:gross_netted"]] = -1.0, 1.0, 2.0
    got = bb.with_the_limits_count(short)
    assert (got["saved:held"].iloc[0], got["saved:money_netted"].iloc[0]) == (2.0, 1.0)
    assert got["saved:shorts_netted"].iloc[0] == 1.0


def test_a_fund_in_no_list_stops_the_build():
    weights, sizes, days = two_books()
    weights["a"]["ZZZZ"] = 0.0
    with pytest.raises(bb.Stop, match="ZZZZ"):
        bb.exposure(weights, sizes, days)


def test_every_fund_has_one_group():
    funds = [f for group in bb.GROUPS.values() for f in group]
    assert len(funds) == len(set(funds))


def test_the_loan_by_hand():
    # borrowed above the capital: 0, 0.5, 1.0, mean 0.5; at 1.5% a year 0.0075 off a mean of 0.08
    out = bb.loan(pd.Series([0.5, 1.5, 2.0]), 0.08)
    assert out["borrowed_mean"] == pytest.approx(0.5)
    assert out["cost_a_year"] == pytest.approx(0.0075)
    assert out["sharpe_before"] == pytest.approx(0.8)
    assert out["sharpe_after"] == pytest.approx(0.725)
    assert out["share_above"] == pytest.approx(1 / 3)  # above the limit of 1.5


def test_a_strategy_that_trades_at_the_open_shares_the_hours_of_the_day_before():
    """One asset held twice, once booked from open to open and once from close to close: together it swings twice as much
    as alone. Nights are flat here, so the open-dated row of a day is the session of the day before.
    """
    s = 0.01 * pd.Series([1, 1, -1, -1, 1, 1, -1, -1, 1.0])
    both = pd.DataFrame({"o": s.shift(1).fillna(0.0), "c": s})
    hours = {"o": "open", "c": "close"}
    keep = [False] + [True] * 8  # the first day has no day before it
    alone = math.sqrt(8 * 0.0001 / 7) * math.sqrt(252)
    # variances 1 + 1, the same date 0 (the products add up to nothing), the day before 1, twice: 4, so twice the swing
    assert bb.true_volatility(both, hours, keep) == pytest.approx(2 * alone)
    # adding the two rows of each date up says only the square root of 2
    plain = both.sum(axis=1)[keep].std() * math.sqrt(252)
    assert plain == pytest.approx(math.sqrt(2) * alone)
    mean = both.sum(axis=1)[keep].mean() * 252
    assert bb.sharpe_of(both + 0.001, hours, keep) == pytest.approx(
        (mean + 0.002 * 252) / (2 * alone)
    )


def test_on_one_clock_the_ruler_is_the_plain_volatility_of_the_days():
    parts = pd.DataFrame({"a": [0.01, -0.02, 0.0, 0.01], "b": [0.0, 0.01, 0.01, -0.03]})
    plain = parts.sum(axis=1).std() * math.sqrt(252)
    for hour in ("open", "close"):
        assert bb.true_volatility(parts, dict.fromkeys(parts, hour)) == pytest.approx(
            plain
        )


def test_the_sharpe_by_stretches_of_two_days_by_hand():
    x = pd.Series([0.01, 0.01, 0.02, -0.01, 0.01])
    # from the first day: 1.01 x 1.01 and 1.02 x 0.99; from the second: 1.01 x 1.02 and 0.99 x 1.01
    first, second = (0.0201, 0.0098), (0.0302, -0.0001)
    want = [
        (a + b) / 2 / (abs(a - b) / math.sqrt(2)) * math.sqrt(126)
        for a, b in (first, second)
    ]
    assert bb.sharpe_by_stretches(x, 2) == pytest.approx(sum(want) / 2)


def test_a_month_fell_when_its_end_is_below_the_end_of_the_month_before():
    level = pd.Series(
        [100.0, 101.0, 99.0, 101.0, 100.0, 90.0],
        index=pd.DatetimeIndex(
            [
                "2001-01-10",
                "2001-01-31",
                "2001-02-15",
                "2001-02-28",
                "2001-03-30",
                "2001-05-31",
            ]
        ),
    )
    out = bb.fell_in_month(level)
    # January has no month before it, May none next to it (April is missing); February ended where January did
    assert {str(m): int(v) for m, v in out.items()} == {"2001-02": 0, "2001-03": 1}


def test_a_missed_known_number_stops_the_build():
    table = pd.DataFrame([bb.KNOWN], index=["saved"])
    bb.check_known(table)
    table.at["saved", "sharpe"] += 0.0006
    with pytest.raises(bb.Stop, match="sharpe"):
        bb.check_known(table)


# --- the committed files ----------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def files():
    return bb.read_files(FOLDER)


@pytest.fixture(scope="module")
def ruled(files):
    """The same files with the sizes and holdings the page shows: both baskets at 10% on the ruler of 60/40."""
    return bb.on_one_ruler(files)


@pytest.fixture(scope="module")
def saved_text():
    return (FOLDER / bb.NUMBERS).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def found(saved_text):
    return json.loads(saved_text)


@pytest.mark.parametrize("version", VERSIONS)
def test_size_times_return_gives_the_drawn_curve(files, version):
    curve = bb.curve_from_sizes(files, version)
    held = bb.bk.basket(
        files.daily[bb.VERSIONS[version]], bb.METHOD, files.sources["clocks"]
    )
    pd.testing.assert_series_equal(curve, held.daily, check_names=False, atol=1e-9)
    times = files.sources["vol_times"][version]
    assert curve.std() * math.sqrt(252) * times == pytest.approx(0.10, abs=1e-9)
    want = {"saved": 0.9386, "buy_only": 0.8026}[version]
    assert curve.mean() * 252 / 0.10 == pytest.approx(want, abs=0.0005)


#: the second person's numbers, from a program of their own (2026-12-28): Sharpe and deepest fall on the one ruler
ONE_RULER = {"saved": (0.8787, -0.2064), "buy_only": (0.8102, -0.2295)}


@pytest.mark.parametrize("version", VERSIONS)
def test_the_drawn_curve_is_at_ten_percent_on_the_ruler_of_sixty_forty(
    files, ruled, found, version
):
    curve = bb.curve_from_sizes(ruled.files, version)
    pd.testing.assert_series_equal(
        curve, ruled.held[version].daily, check_names=False, atol=1e-9
    )
    sizes = bb.sizes_of(ruled.files.sizes, version)
    parts = pd.DataFrame(
        {
            k: files.daily.loc[curve.index, k]
            * bb.monthly_to_days(sizes[k], curve.index)
            for k in bb.VERSIONS[version]
        }
    )
    # written out here a second time: the five that trade at the open against 086 on its date and on the date before
    late = parts["IDEA-086"]
    early = parts.drop(columns="IDEA-086").sum(axis=1)
    pair = early.cov(late) + early.cov(late.shift(1))
    swing = math.sqrt(252 * (early.var() + late.var() + 2 * pair))
    assert swing == pytest.approx(0.10, abs=1e-9)
    sharpe, depth = ONE_RULER[version]
    assert curve.mean() * 252 / swing == pytest.approx(sharpe, abs=0.0001)
    level = (1 + curve).cumprod()
    assert (level / level.cummax() - 1).min() == pytest.approx(depth, abs=0.0001)
    row = found["s1_summary"]["table"][version]
    assert (row["sharpe"], row["max_dd"]) == pytest.approx((sharpe, depth), abs=0.0001)


def test_the_known_numbers_of_the_basket_page(found):
    said = found["s1_summary"]["basket_page"]
    for what, value in bb.KNOWN.items():
        assert said["table"]["saved"][what] == pytest.approx(value, abs=0.0005)
    assert said["whole_shares_sharpe"] == pytest.approx(bb.KNOWN_WHOLE, abs=0.0005)
    # 60/40 and the S&P 500 are the same on both pages: they were always measured by their days
    mine = found["s1_summary"]["table"]
    for k in ("sixty", "spy"):
        assert said["table"][k]["sharpe"] == pytest.approx(mine[k]["sharpe"], abs=1e-9)
    assert said["swings"]["saved"] == pytest.approx(0.1068, abs=0.0001)


@pytest.mark.parametrize("version", VERSIONS)
def test_parts_add_up_to_the_basket(ruled, found, version):
    curve = bb.curve_from_sizes(ruled.files, version)
    by_year = found["s5_each_year"][version]["by_year"]
    for year, row in by_year.items():
        assert set(row) == set(bb.VERSIONS[version])
        assert sum(row.values()) == pytest.approx(
            curve[curve.index.year == int(year)].sum(), abs=1e-9
        )
    parts = found["s5_each_year"][version]["strategies"]
    assert sum(p["part_a_year"] for p in parts.values()) == pytest.approx(
        curve.mean() * 252, abs=1e-9
    )


@pytest.mark.parametrize("version", VERSIONS)
def test_gross_is_size_times_each_book(files, version):
    sizes = bb.sizes_of(files.sizes, version)
    days = bb.curve_from_sizes(files, version).index
    total = sum(
        files.exposure[f"book:{k}"].loc[days] * bb.monthly_to_days(sizes[k], days)
        for k in bb.VERSIONS[version]
    )
    pd.testing.assert_series_equal(
        total,
        files.exposure[f"{version}:gross"].loc[days],
        check_names=False,
        atol=1e-9,
    )


def test_what_was_held_on_2018_02_05(files, ruled):
    for f, gross, without_cash in (
        (files, 4.45, 4.42),
        (ruled.files, 4.168, 4.139),
    ):
        row = f.exposure.loc["2018-02-05"]
        assert row["saved:gross"] == pytest.approx(gross, abs=0.005)
        assert row["saved:gross"] - row["saved:cash"] == pytest.approx(
            without_cash, abs=0.005
        )


def test_the_first_deepest_fall(found):
    fall = found["s6_falls"]["falls"]["saved"][0]
    assert (fall["first"], fall["bottom"]) == ("2018-01-29", "2018-02-09")
    assert fall["depth"] == pytest.approx(-0.2064, abs=0.0001)
    assert sum(fall["by_strategy"].values()) == pytest.approx(fall["depth"], abs=1e-9)


def test_the_bad_months_counted_again(files, found):
    """Whole months in which the S&P 500 and the Treasury fund both ended lower, by the levels at the month ends; the
    dollar by the dates of its own values. March 2025 is not whole: the window ends on the 25th.
    """
    d = files.daily
    ief = (d["r_m001"] - 0.6 * d["spy_tr"]) / 0.4
    ends = [
        (1 + r).cumprod().groupby(d.index.to_period("M")).last()
        for r in (d["spy_tr"], ief)
    ]
    dollar = d["dollar_fell"].groupby(d.index.to_period("M")).last()
    months = [
        m
        for m in ends[0].index
        if "2009-09" <= str(m) <= "2025-02" and all(e[m] < e[m - 1] for e in ends)
    ]
    told = found["s7_bad_times"]
    assert told["shares_and_treasuries_fell"]["months"] == len(months) == 29
    all_three = [str(m) for m in months if dollar[m] == 1]
    assert (
        all_three
        == list(told["shares_treasuries_and_dollar_fell"]["list"])
        == ["2009-10", "2011-06", "2015-06", "2020-10", "2022-02", "2022-12"]
    )


def test_no_day_after_the_window(files, found):
    assert files.daily.index[-1] == pd.Timestamp("2025-03-25")
    assert files.exposure.index[-1] == pd.Timestamp("2025-03-25")
    assert files.sizes["month"].max() == "2025-03"
    assert found["window"]["last"] == "2025-03-25"


def _same(a, b, where=""):
    if isinstance(a, dict):
        assert list(a) == list(b), where
        for k in a:
            _same(a[k], b[k], f"{where}/{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), where
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, f"{where}/{i}")
    elif isinstance(a, float):
        assert a == pytest.approx(b, rel=1e-9, abs=1e-9), where
    else:
        assert a == b, where


def test_the_numbers_come_from_the_files_and_the_same_twice(files, found):
    once = bb.numbers_text(bb.compute(files, found["made_on"]))
    twice = bb.numbers_text(bb.compute(bb.read_files(FOLDER), found["made_on"]))
    assert once == twice
    # to 1e-9, not to the byte: another machine may round the last place otherwise
    _same(json.loads(once), found)


def test_the_gzip_files_carry_no_time():
    for name in ("daily.csv.gz", "exposure.csv.gz"):
        assert (FOLDER / name).read_bytes()[4:8] == b"\0\0\0\0"


# --- with 60/40 (plan, section 9) --------------------------------------------------------------------------------------

#: the second person's table, from a program of their own: Sharpe, after the loan without and with SHY, deepest fall,
#: 2022
WITH_SIXTY = {
    ("saved", "half"): (1.0009, 0.9366, 0.9219, -0.2036, -0.1807),
    ("saved", "seventh"): (0.9454, 0.8656, 0.8421, -0.2019, -0.1397),
    ("buy_only", "half"): (0.9148, 0.8739, 0.8677, -0.2323, -0.1910),
    ("buy_only", "seventh"): (0.8536, 0.7990, 0.7887, -0.2281, -0.1752),
    ("saved", "half_with_spy"): (0.9848, 0.9471, 0.9333, -0.1856, -0.1470),
    ("buy_only", "half_with_spy"): (0.8999, 0.8811, 0.8761, -0.2013, -0.1603),
}


def test_half_and_half_by_hand():
    days = pd.date_range("2001-01-01", periods=4)
    a = pd.DataFrame({"a": [0.01, -0.01, 0.01, -0.01]}, index=days)
    b = pd.Series([0.01, -0.01, -0.01, 0.01], index=days)
    # half of each: +1%, -1%, 0, 0; its volatility a day is sqrt(0.0002 / 3), one clock, so read from the days
    parts, factor = bb.half_and_half(a, b, {"a": "close"})
    want = 0.10 / (math.sqrt(0.0002 / 3) * math.sqrt(252))
    assert factor == pytest.approx(want)
    assert parts["a"].tolist() == pytest.approx((0.5 * want * a["a"]).tolist())
    x = parts.sum(axis=1)
    assert x.tolist() == pytest.approx([0.01 * want, -0.01 * want, 0.0, 0.0])


def test_the_money_and_the_loan_of_the_seventh_way_by_hand():
    days = pd.DatetimeIndex(["2001-01-30", "2001-01-31", "2001-02-01"])
    held = SimpleNamespace(
        path=pd.DataFrame(
            {"a": [4.0, 1.0], "sixty": [1.0, 3.0]},
            index=pd.PeriodIndex(["2001-01", "2001-02"], freq="M"),
        ),
        vol_before=0.20,  # so every size is halved
    )
    per_unit = pd.DataFrame({"a": [0.6, 0.4, 0.5]}, index=days)
    money = bb.seventh_money(held, per_unit, days)
    # January: a 2, 60/40 0.5; February: a 0.5, 60/40 1.5; a unit of 60/40 is all money
    assert money.tolist() == pytest.approx([1.7, 1.3, 1.75])
    out = bb.loan(money, 0.08)
    assert out["borrowed_mean"] == pytest.approx((0.7 + 0.3 + 0.75) / 3)
    assert out["sharpe_after"] == pytest.approx(
        0.8 - 0.015 * out["borrowed_mean"] / 0.1
    )
    assert out["share_above"] == pytest.approx(2 / 3)


@pytest.mark.parametrize("version", VERSIONS)
def test_the_parts_of_the_seventh_way_add_up_to_its_curve(files, version):
    daily = files.daily
    h = bb.seventh(
        daily[bb.VERSIONS[version]],
        daily["r_m001"] - daily["cash"],
        files.sources["clocks"],
    )
    parts = bb.bk.parts(h)
    assert list(parts) == bb.VERSIONS[version] + ["sixty"]
    pd.testing.assert_series_equal(
        parts.sum(axis=1), h.daily, check_names=False, atol=1e-12
    )


@pytest.mark.parametrize("version", VERSIONS)
def test_money_by_strategy_adds_up_to_the_money_of_the_basket(files, version):
    sizes = bb.sizes_of(files.sizes, version)
    days = bb.curve_from_sizes(files, version).index
    for parts, column in (
        (("money",), "money_without_shy"),
        (("money", "shy"), "money_with_shy"),
    ):
        total = sum(
            files.exposure[f"{part}:{k}"].loc[days] * bb.monthly_to_days(sizes[k], days)
            for part in parts
            for k in bb.VERSIONS[version]
        )
        pd.testing.assert_series_equal(
            total,
            files.exposure[f"{version}:{column}"].loc[days],
            check_names=False,
            atol=1e-9,
        )


@pytest.mark.parametrize("version,way", WITH_SIXTY)
def test_the_numbers_with_sixty_forty(found, version, way):
    row = found["s9_with_sixty"]["versions"][version][way]
    sharpe, without_shy, with_shy, depth, year_2022 = WITH_SIXTY[version, way]
    got = (
        row["sharpe"],
        row["sharpe_after_loan"]["without_shy"],
        row["sharpe_after_loan"]["with_shy"],
        row["max_dd"],
        row["year_2022"],
    )
    want = (sharpe, without_shy, with_shy, depth, year_2022)
    assert got == pytest.approx(want, abs=0.0001)


def test_sixty_forty_alone_and_the_old_book_with_it(found):
    block = found["s9_with_sixty"]
    assert block["sixty"]["sharpe"] == pytest.approx(0.8643, abs=0.0005)
    assert block["sixty"]["sharpe_after_loan"]["with_shy"] == pytest.approx(
        0.8614, abs=0.0005
    )
    assert block["sixty"]["max_dd"] == pytest.approx(-0.2230, abs=0.0005)
    assert block["sixty"]["year_2022"] == pytest.approx(-0.1838, abs=0.0005)
    assert block["old_base_book"]["sharpe"] == pytest.approx(0.82, abs=0.005)
    assert block["old_base_book"]["sharpe_after_loan"] == pytest.approx(0.73, abs=0.005)
    assert (block["mixes_after"], found["s8_how_sure"]["mixes_looked_at"]) == (6, 94)


def test_the_most_crowded_days_by_hand():
    days = pd.date_range("2001-01-01", periods=5)
    x = pd.Series([1.0, 4.5, 3.0, 5.0, 4.0], index=days)
    out = bb.days_above(x, 4.0)  # 4.0 itself is not above
    assert (out["days"], out["first"], out["last"]) == (2, days[1], days[3])
    assert not out["in_a_row"]  # the 3.0 between them is below
    assert bb.days_above(x.iloc[3:], 3.5)["in_a_row"]
    none = bb.days_above(x, 6.0)
    assert (none["days"], none["first"], none["in_a_row"]) == (0, None, False)


def test_the_sizes_are_the_limits_own_count(ruled, found):
    """Counted again here: bought and sold, one fund netted, cash funds left out; the day of most is in the deepest fall."""
    files = ruled.files
    told = found["s3_holdings"]["exposure"]
    held = {}
    for v, mean, above, most in (
        ("saved", 1.8671, 0.7722, 4.1385),
        ("buy_only", 1.3773, 0.3438, 3.3364),
    ):
        x = files.exposure[f"{v}:gross_netted"] - files.exposure[f"{v}:cash"]
        held[v] = x = x.dropna()
        assert told[v]["columns"]["held"]["mean"] == pytest.approx(x.mean())
        assert x.mean() == pytest.approx(mean, abs=1e-4)
        assert told[v]["above_1.5"] == pytest.approx((x > 1.5).mean())
        assert (x > 1.5).mean() == pytest.approx(above, abs=1e-4)
        assert (str(x.idxmax())[:10], round(x.max(), 4)) == ("2018-02-01", most)
        assert told[v]["day_of_most"] == "2018-02-01"
    above = held["saved"][held["saved"] > 4.0]
    row = told["saved"]["crowded"]
    ends = (str(above.index[0])[:10], str(above.index[-1])[:10])
    assert (row["days"], row["first"], row["last"]) == (len(above), *ends)
    assert (len(above), *ends) == (20, "2018-01-11", "2018-02-08")
    assert row["in_a_row"] and (held["saved"].loc[ends[0] : ends[1]] > 4.0).all()
    fall = found["s6_falls"]["falls"]["saved"][0]
    assert fall["first"] <= told["saved"]["day_of_most"] <= fall["bottom"]


def test_the_loan_when_a_short_is_first_set_against_a_long(found):
    saved, buy = found["s11_loan"]["saved"], found["s11_loan"]["buy_only"]
    assert saved["netted"]["mean"] == pytest.approx(1.5985, abs=1e-4)
    assert saved["with_shy"]["mean"] == pytest.approx(1.6383, abs=1e-4)
    assert saved["netted"]["sharpe_after"] == pytest.approx(0.7840, abs=1e-4)
    assert buy["netted"]["sharpe_after"] == pytest.approx(
        buy["with_shy"]["sharpe_after"]
    )
    # what stays sold short then, the count of section 10: held less bought, one fund netted over the strategies
    short = found["s10_what_is_missing"]["shorts"]
    held = found["s3_holdings"]["exposure"]["saved"]["columns"]["held"]["mean"]
    assert short["saved"]["mean"] == pytest.approx(held - saved["netted"]["mean"])
    assert short["saved"]["mean"] == pytest.approx(0.2686, abs=1e-4)
    assert short["saved"]["most"] == pytest.approx(1.4980, abs=1e-4)
    assert short["buy_only"] == {"mean": 0.0, "most": 0.0}


def test_what_016_added_on_the_day_and_what_070_keeps_when_off(ruled, found):
    files = ruled.files
    days = files.exposure["saved:held"].dropna().index
    size = files.sizes.query("version == 'saved' and strategy == 'IDEA-016.long'")
    size = size.set_index("month")["size"]
    book = files.exposure.loc[days, "book:IDEA-016.long"]
    mine = book * size.reindex(book.index.strftime("%Y-%m")).to_numpy()
    row = found["s3_holdings"]["strategies"]["saved"]["IDEA-016.long"]
    assert row["gross_mean"] == pytest.approx(mine.mean())
    assert row["gross_on_2018-02-05"] == pytest.approx(mine.loc["2018-02-05"])
    off = files.exposure.loc[days, "book:IDEA-070.long"]
    off = off[off < 0.5]  # its card: the switch leaves a little over two tenths
    assert 0.2 < off.min() and off.max() < 0.3 and 0.23 < off.mean() < 0.26


def test_the_baskets_own_worst_month(found):
    own = found["s7_bad_times"]["own_worst_month"]
    row = found["s1_summary"]["table"]["saved"]
    assert (own["month"], own["saved"]) == (row["worst_month_is"], row["worst_month"])
    assert own["month"] == "2018-02" and own["month"] not in str(
        found["s7_bad_times"]["spy_ten_worst"]
    )


def test_without_016(found):
    row = found["s8_how_sure"]["without_each"]["saved"]["IDEA-016.long"]
    assert row["max_dd"] == pytest.approx(-0.2307, abs=0.0005)
    assert (row["max_dd_first"], row["max_dd_bottom"]) == ("2020-03-10", "2020-03-19")
    assert row["over_the_days_of_the_first_fall"] == pytest.approx(-0.1479, abs=0.0005)
    # the other five in March 2020, added up: with 016 beside them, and without it
    assert row["the_others_with_it"] == pytest.approx(2.6325, abs=0.0005)
    assert row["the_others_without_it"] == pytest.approx(2.9396, abs=0.0005)


# --- the page ---------------------------------------------------------------------------------------------------------

#: figures a sentence of the page may type: the definitions (10% volatility, a 95% range, 1% of the S&P 500, 60/40)
TYPED = {"10%", "95%", "1%", "60%", "40%"}
LEAD_NOTE = re.compile(r'<section[^>]*id="lead-note"[^>]*>.*?</section>\n?', re.S)


def _library(page: str) -> str:
    return re.search(r"plotly\.js v([\d.]+)", page).group(1)


def _words(page: str) -> list[str]:
    """What a reader sees: every word, table cell and number outside the scripts and the style sheet."""
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S)
    return re.sub(r"<[^>]+>", " ", page).split()


def test_the_saved_page_is_the_one_the_builder_makes(files, found):
    """Python 3.10 has an older plotly: another library in the page, and the charts' data written another way.
    There the words are compared, with the page's own plotly the whole page (red on main 2026-12-28).
    """
    saved = LEAD_NOTE.sub("", bb.page_file(found).read_text(encoding="utf-8"))
    made = bb.build_page(found, files)
    assert len(_words(saved)) > 1_500 and _words(made) == _words(saved)
    if _library(made) == _library(saved):
        assert made == saved


def test_the_page_says_the_basket_pages_numbers_beside_its_own(found):
    page = bb.page_file(found).read_text(encoding="utf-8")
    for words, cells in (
        ("夏普", ("0.88", "0.81", "0.86", "0.78")),
        ("存篮子那页写的夏普", ("0.94", "0.80", "0.86", "0.78")),
        ("最深的跌", ("−20.6%", "−23.0%", "−22.3%", "−20.9%")),
        ("存篮子那页写的最深的跌", ("−21.9%", "−22.8%", "−22.3%", "−20.9%")),
    ):
        assert "".join(f"<td>{c}</td>" for c in (words, *cells)) in page, words


def test_the_rivals_volatility_is_a_year_not_a_month_taken_for_a_day(found):
    """2026-12-28: read from months but annualised as days, the sentence said 39.9% and 41.4%."""
    page = bb.page_file(found).read_text(encoding="utf-8")
    a, b = re.search(r"同样的波动：一年 ([\d.]+)% 和 ([\d.]+)%", page).groups()
    assert 8 < float(a) < 10 and 8 < float(b) < 10


def test_the_best_of_each_year_is_the_best_of_all_four(found):
    page = bb.page_file(found).read_text(encoding="utf-8")
    words = {"saved": "照存", "buy_only": "只买不卖", "sixty": "60/40", "spy": "标普 500"}
    for year, row in found["s2_by_year"]["years"].items():
        cells = re.search(rf"<td>{year}[^<]*</td>((?:<td>[^<]*</td>){{5}})", page)
        best = re.findall(r"<td>([^<]*)</td>", cells.group(1))[-1]
        assert best == words[max(words, key=lambda k: row[k])], year


def test_a_direction_that_turns_stops_the_page(files, found):
    turned = copy.deepcopy(found)
    turned["s1_summary"]["table"]["saved"]["sharpe"] = 0.5
    with pytest.raises(bb.hb.FalseSentence):
        bb.build_page(turned, files)


def test_no_sentence_types_a_measured_figure():
    source = (FOLDER / "basket_handbook_page.py").read_text(encoding="utf-8")
    typed = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if re.search("[\u4e00-\u9fff]", node.value):
                typed |= set(re.findall(r"\d+(?:\.\d+)?%|\d+\.\d+", node.value))
    assert typed <= TYPED, sorted(typed - TYPED)


def test_the_page_never_says_a_version_can_be_held_as_it_is(found):
    """2026-12-28: "really holdable" was wrong: without shorts it is still above the limit of 1.5 on a third of the days."""
    page = bb.page_file(found).read_text(encoding="utf-8")
    assert "真能" not in page and "就能做" not in page
    for v in VERSIONS:
        assert found["s3_holdings"]["exposure"][v]["above_1.5"] > 0.25
    assert "两版放到 10% 波动，都常常超过我们整本账 1.5 倍的上限" in page


def test_the_page_says_the_words_have_one_reader_until_the_record_is_there(found):
    page = bb.page_file(found).read_text(encoding="utf-8")
    record = (FOLDER / "second_reader.yaml").is_file()
    assert ("这一页的话还没有第二个人读过" in page) is not record

    module = bb._load("basket_handbook_page", FOLDER / "basket_handbook_page.py")
    assert "还没有第二个人读过" in module.second_reader_line(None)
    read = "readings:\n- 'on': '2026-12-28'\n- 'on': '2026-12-29'\n"
    assert module.second_reader_line(read).endswith("第二个人在 2026-12-29 从头读过一遍。")
