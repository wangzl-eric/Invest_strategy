"""IDEA-117: the two cut dates of the plan, tried on a small lake made up in a temporary folder.

The made-up files hold rows after both dates, with absurd numbers. None may come through. The real
lake is never opened here; the release table is the public one of this folder.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tests.unit.futures_chain_fixtures import raw_chain, write_lake

HERE = Path(__file__).resolve().parent
ABSURD = 1e9
FOLDER = f"knowledge.studies.{HERE.name}"
readers = import_module(f"{FOLDER}.readers")
calc = import_module(f"{FOLDER}.calc")
D = pd.Timestamp


@pytest.fixture
def lake(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_LAKE_ROOT", str(tmp_path))
    return tmp_path


# ------------------------------------------------------------------- the plan's dates


def test_the_two_dates_are_the_plans_and_the_repos():
    from knowledge.shared.eda.data import cutoff, train_end

    plan = (HERE / "eda_plan.md").read_text()
    assert readers.POSITIONS_END == D("2025-09-30") == cutoff()
    # the reader of IDEA-061 cuts the start itself; it must be the same day
    assert "reaches back to 2006-06-13" in plan
    assert readers.POSITIONS_START == D("2006-06-13") == readers.earlier.POSITIONS_START
    assert readers.PRICE_END == D("2021-12-31") == train_end()
    assert "Positions are read to 2025-09-30" in plan and "stops at 2021-12-31" in plan
    assert "First report: 2010-06-08" in plan and readers.FIRST_REPORT == D(
        "2010-06-08"
    )
    assert "cut at 2018-01-01" in plan and readers.CUT == D("2018-01-01")
    assert "positions from 2021-01-01" in plan and readers.SINCE == D("2021-01-01")


def test_the_markets_and_classes_are_the_plans():
    plan = (HERE / "eda_plan.md").read_text()
    for name, markets in readers.CLASSES.items():
        assert f"{name.capitalize()}: {', '.join(markets)}." in plan, name
    assert (
        sum(len(m) for m in readers.CLASSES.values()) == 20 == len(set(readers.MARKETS))
    )


def test_contract_facts_are_those_of_the_worked_example():
    facts = readers.contract_facts()
    assert tuple(facts.loc["CL"]) == (1000.0, 10.0, 2.25)
    assert tuple(facts.loc["ZC"]) == (50.0, 12.5, 2.25)
    assert len(facts) == 20


# ----------------------------------------------------------------------- positions

LONG_SHORT = (
    {  # one market-week: 1,000 contracts, five classes, nets -300 +200 +200 -50 -50
        "prod_merc": (100, 400),
        "swap": (300, 100),
        "m_money": (500, 300),
        "other_rept": (50, 100),
        "nonrept": (50, 100),
    }
)


def _new_report(code, day, size=1.0):
    row = {
        "cftc_contract_market_code": code,
        "report_date": D(day),
        "open_interest_all": 1000 * size,
    }
    row["market_and_exchange_names"] = "MADE UP"
    for trader, (long, short) in LONG_SHORT.items():
        row[f"{trader}_positions_long_all"] = long * size
        row[f"{trader}_positions_short_all"] = short * size
        row[f"{trader}_positions_spread_all"] = 0.0
    return row


def _old_report(code, day, size=1.0):
    return {
        "cftc_contract_market_code": code,
        "report_date": D(day),
        "market_and_exchange_names": "MADE UP",
        "open_interest_all": 1000 * size,
        "commercial_positions_long_all": 400 * size,
        "commercial_positions_short_all": 500 * size,
    }


def _write_reports(lake, days, absurd_days):
    for table, make in (("disaggregated", _new_report), ("legacy", _old_report)):
        rows = [make(code, d) for d in days for code in ("067651", "023651")]
        rows += [make("067651", d, size=ABSURD) for d in absurd_days]
        rows += [make("999999", days[-1], size=ABSURD)]  # a market we do not read
        folder = (
            lake
            / "clean/official/positions/cftc_cot/native"
            / f"table={table}/year=2025"
        )
        folder.mkdir(parents=True)
        pd.DataFrame(rows).to_parquet(folder / "part-000.parquet", index=False)


def test_no_report_after_the_positions_date_comes_through(lake):
    days = ["2025-09-16", "2025-09-23", "2025-09-30"]
    _write_reports(lake, days, absurd_days=["2006-06-06", "2025-10-07", "2026-01-06"])
    got = readers.positions()
    assert list(got.days) == [D(d) for d in days]
    tables = [*got.net.values(), got.oi, got.long, got.short, got.old_net, got.old_long]
    for table in [*tables, got.old_short]:
        assert table.index.equals(got.days) and list(table.columns) == readers.MARKETS
        assert table.abs().max(axis=None) <= 1000
    last = {k: v["CL"].iloc[-1] for k, v in got.net.items()}
    assert last == {"PM": -300, "SD": 200, "MM": 200, "OR": -50, "NR": -50}
    assert sum(last.values()) == 0
    assert got.old_net["NG"].iloc[-1] == -100 and got.oi["CL"].iloc[-1] == 1000
    assert got.oi["GC"].isna().all()


def test_a_missing_week_in_all_markets_is_an_error_not_a_longer_past(lake):
    _write_reports(lake, ["2025-09-09", "2025-09-23", "2025-09-30"], absurd_days=[])
    with pytest.raises(ValueError, match="2025-09-23"):
        readers.positions()


# --------------------------------------------------------------------- release days


def test_the_release_table_with_its_thirteen_marked_weeks():
    got = readers.releases()
    assert got["published"][D("2019-03-12")] == D("2019-03-15")
    assert not got["second_source"][D("2019-03-12")]
    # only a second source gives the day: that Monday, and the week is marked
    assert got["published"][D("2015-11-10")] == D("2015-11-16")
    assert got["second_source"][D("2015-11-10")]
    assert got["second_source"].sum() == 13
    assert got["published"][got["second_source"]].dt.day_of_week.eq(0).all()
    # no day at all: only the week of 2010-02-09, before our first week
    assert list(got.index[got["published"].isna()]) == [D("2010-02-09")]
    assert got.index.max() == D("2025-09-30")


def test_the_worked_weeks_on_the_real_release_table():
    plan = calc.schedule(readers.releases()["published"], readers.sessions())
    by_hand = {
        "2019-03-12": (4, 4, 0),
        "2019-04-16": (3, 4, 0),
        "2019-11-26": (4, 4, 0),
        "2015-11-10": (5, 5, 1),
        "2013-10-01": (19, 19, 6),
        "2010-02-09": (np.nan, np.nan, 6),
    }
    for day, want in by_hand.items():
        assert tuple(plan.loc[D(day), ["u", "e", "lost"]]) == pytest.approx(
            want, nan_ok=True
        )
    weeks = plan["lost"][readers.FIRST_REPORT : readers.PRICE_END]
    # plan section 2: 2.8% of all holding days in the 604 reports from 2010-06-08 to 2021
    assert len(weeks) == 604 and round(calc.late_share(weeks), 3) == 0.028


# ------------------------------------------------------------------------- the VIX


def test_the_vix_of_the_positions_day_and_nothing_from_2022(lake):
    dates = pd.to_datetime(["2021-12-20", "2021-12-21", "2021-12-28", "2022-01-04"])
    frame = pd.DataFrame({"date": dates, "value": [30.0, 20.0, 17.5, ABSURD]})
    frame["value_available_at"] = (dates + pd.Timedelta(days=1)).tz_localize("UTC")
    folder = lake / "clean/fred/macro/global/native/series_id=VIXCLS"
    folder.mkdir(parents=True)
    frame.to_parquet(folder / "part-000.parquet", index=False)
    days = pd.DatetimeIndex(["2021-12-14", "2021-12-21", "2021-12-28", "2022-01-04"])
    got = readers.vix_on(days)
    assert list(got.index) == list(days[:3])
    assert np.isnan(got.iloc[0])  # no value that day: no neighbour's value either
    assert list(got.iloc[1:]) == [20.0, 17.5]


# ----------------------------------------------------------------------- the prices

CONTRACTS = {
    "CLF2": "2021-12-20 19:30",
    "CLG2": "2022-01-20 19:30",
    "CLH2": "2022-02-22 19:30",
    "CLJ2": "2022-03-22 18:30",
}
OPEN_INTEREST = {"CLF2": 400.0, "CLG2": 300.0, "CLH2": 200.0, "CLJ2": 100.0}


def _write_crude(lake, absurd_after):
    """January crude at 70, from Tuesday 2021-12-07 at 71.4 (+2%); the later months 1, 2, 3 USD
    below; absurd numbers in every row after ``absurd_after``."""
    days = readers.sessions()
    days = days[(days >= D("2021-11-01")) & (days <= D("2022-01-14"))]
    below = dict(zip(CONTRACTS, (0.0, 1.0, 2.0, 3.0)))

    def settle(symbol, k):
        if days[k] > D(absurd_after):
            return ABSURD * (1 + list(CONTRACTS).index(symbol) + k % 3)
        return (71.4 if days[k] >= D("2021-12-07") else 70.0) - below[symbol]

    def interest(symbol, k):
        return (
            ABSURD
            if days[k] > D(absurd_after) and symbol == "CLJ2"
            else OPEN_INTEREST[symbol]
        )

    write_lake(lake, "CL", raw_chain(CONTRACTS, days, settle, interest))


def _weeks():
    return pd.DatetimeIndex(
        pd.date_range("2021-11-02", "2022-01-11", freq="W-TUE")
    ).as_unit("ns")


def test_no_price_after_2021_comes_through_even_when_asked_for(lake):
    _write_crude(lake, absurd_after="2021-12-31")
    table = readers._daily("CL", D("2022-01-11"))
    assert table.index.max() == D("2021-12-31")
    assert table["settle"].max() < 100
    assert readers.last_price_day(_weeks()) == D("2021-12-28")
    assert readers._daily("CL", D("2021-12-28")).index.max() == D("2021-12-28")


def test_the_weekly_tables_end_on_the_last_positions_day_of_2021(lake, monkeypatch):
    monkeypatch.setattr(readers, "MARKETS", ["CL"])
    _write_crude(lake, absurd_after="2021-12-28")
    got = readers.weekly_prices(_weeks(), readers.sessions())
    assert got.R.index.max() == D("2021-12-28")
    r = got.R["CL"]
    # by hand: 71.4 / 70 - 1 = 2% in the week that ends on 12-07, nothing in the others; the
    # change to the February contract, 1 USD lower, is no return
    assert r[D("2021-12-07")] == pytest.approx(0.02)
    assert r[D("2021-11-16") : D("2021-11-30")].abs().max() == pytest.approx(
        0.0, abs=1e-12
    )
    assert r[D("2021-12-14") :].abs().max() == pytest.approx(0.0, abs=1e-12)
    # January crude leaves two sessions before its last trading day, Monday 12-20: on 12-16
    assert got.contract["CL"][D("2021-12-14")] == "CLF2022"
    assert got.contract["CL"][D("2021-12-21")] == "CLG2022"
    assert got.settle["CL"][D("2021-12-21")] == pytest.approx(70.4)
    assert got.holes["CL"] == [] and not got.hole["CL"].iloc[1:].any()


def test_absurd_prices_after_a_positions_day_change_no_number_of_that_week(
    lake, monkeypatch, tmp_path_factory
):
    monkeypatch.setattr(readers, "MARKETS", ["CL"])
    _write_crude(lake, absurd_after="2021-12-28")
    clean = readers.weekly_prices(_weeks(), readers.sessions())
    other = tmp_path_factory.mktemp("absurd")
    monkeypatch.setenv("DATA_LAKE_ROOT", str(other))
    _write_crude(other, absurd_after="2021-12-14")
    absurd = readers.weekly_prices(_weeks(), readers.sessions())
    day = D("2021-12-14")
    for name in ("R", "settle", "sigma", "rho", "carry", "momentum"):
        a, b = getattr(clean, name)[:day], getattr(absurd, name)[:day]
        pd.testing.assert_frame_equal(
            a.astype(float), b.astype(float), check_freq=False
        )
    assert list(clean.contract["CL"][:day]) == list(absurd.contract["CL"][:day])
    assert absurd.settle["CL"][D("2021-12-21")] > 1e8  # they were there the week after
