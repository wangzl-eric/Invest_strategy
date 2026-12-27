"""The handbook of a saved basket (G307): the exposure and loan sums by hand, then the committed files.

The first part uses made-up numbers, none of them a market price. The second reads only the files in the handbook's
folder, so it runs without the price lake.
"""

import importlib.util
import json
import math
from pathlib import Path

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


def test_the_known_numbers(found):
    row = found["s1_summary"]["table"]["saved"]
    for what, value in bb.KNOWN.items():
        key = "beta_real" if what == "beta" else what
        assert row[key] == pytest.approx(value, abs=0.0005)
    assert found["s1_summary"]["whole_shares_sharpe"] == pytest.approx(
        bb.KNOWN_WHOLE, abs=0.0005
    )


@pytest.mark.parametrize("version", VERSIONS)
def test_parts_add_up_to_the_basket(files, found, version):
    curve = bb.curve_from_sizes(files, version)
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


def test_what_was_held_on_2018_02_05(files):
    row = files.exposure.loc["2018-02-05"]
    assert row["saved:gross"] == pytest.approx(4.45, abs=0.005)
    assert row["saved:gross"] - row["saved:cash"] == pytest.approx(4.42, abs=0.005)


def test_the_first_deepest_fall(found):
    fall = found["s6_falls"]["falls"]["saved"][0]
    assert (fall["first"], fall["bottom"]) == ("2018-01-29", "2018-02-09")
    assert fall["depth"] == pytest.approx(-0.2192, abs=0.0005)
    assert sum(fall["by_strategy"].values()) == pytest.approx(fall["depth"], abs=1e-9)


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
