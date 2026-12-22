"""G262: the share-risk read of the currency carry run, on made-up returns and prices."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.screen import screen

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "share_risk_read",
    ROOT / "knowledge/studies/2026-12-22_exploration_currency-carry/share_risk_read.py",
)
read_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(read_mod)

SPEC = ROOT / "alpha_research/research/signals/currency_carry_xs_idea067/signal.yaml"
ROOTS = ["6A", "6B", "6C", "6E", "6J", "6M", "6N", "6S"]
MONTHS = pd.period_range("2011-07", "2025-09", freq="M")


def _made_up_months(b=0.3, alpha=0.002, seed=0):
    rng = np.random.default_rng(seed)
    spy = pd.Series(rng.normal(0.01, 0.04, len(MONTHS)), index=MONTHS)
    noise = pd.Series(rng.normal(0.0, 0.002, len(MONTHS)), index=MONTHS)
    return b * spy + alpha + noise, spy


def test_a_known_beta_and_a_known_leftover_are_found():
    book, spy = _made_up_months()
    b = read_mod.beta(book, spy)
    assert b == pytest.approx(0.3, abs=0.02)
    row = read_mod.read(book, spy, b, None, read_mod.END)
    assert row["left_year"] == pytest.approx(0.024, abs=0.004)
    assert row["book_year"] == pytest.approx(row["share_year"] + row["left_year"])
    assert read_mod.passes(row)


def test_shares_alone_do_not_pass():
    book, spy = _made_up_months(alpha=0.0)
    book = book - (book - 0.3 * spy).mean()  # exactly nothing left over
    row = read_mod.read(book, spy, 0.3, None, read_mod.END)
    assert row["book_year"] > 0 and not read_mod.passes(row)


def test_beta_reads_nothing_after_the_training_period():
    book, spy = _made_up_months()
    moved = book.copy()
    later = moved.index >= pd.Period("2022-01", "M")
    moved[later] = 5.0 * spy[later]
    assert read_mod.beta(moved, spy) == read_mod.beta(book, spy)


def test_the_worst_day_exposure_reads_only_the_worst_share_days():
    days = pd.bdate_range("2015-01-01", periods=2000)
    spy = pd.Series(
        np.random.default_rng(5).normal(0.0004, 0.01, len(days)), index=days
    )
    rf = pd.Series(0.0001, index=days)
    cut = spy.quantile(0.05)
    book = (spy - rf) * np.where(
        spy <= cut, 0.4, -2.0
    )  # any other day would move the answer
    assert read_mod.worst_day_exposure(book, spy, rf) == pytest.approx(0.4)


def test_the_table_has_each_period_and_the_worst_day_row():
    book, spy = _made_up_months()
    daily = pd.Series(
        book.values, index=MONTHS.to_timestamp()
    )  # one day stands for its month
    t = read_mod.table({"the rule": daily, "long leg": daily}, spy, worst_b=0.5)
    assert set(t.period) == {"all", "to 2021", "2022-2025"}
    assert set(t.book) == {"the rule", "the rule, worst-day exposure as b", "long leg"}
    assert (t[t.book == "the rule, worst-day exposure as b"].b == 0.5).all()


def test_the_reader_runs_on_the_stages_of_a_dry_run(tmp_path, test_db):
    """The whole path on made-up prices: the screen writes its stages, the reader rebuilds the same book from them."""
    rng = np.random.default_rng(3)
    days = pd.bdate_range("2010-06-07", "2025-09-30")
    ret = pd.DataFrame(
        rng.normal(0.0, 0.006, (len(days), 8)), index=days, columns=ROOTS
    )
    carry = pd.DataFrame(
        rng.normal(0.0, 0.002, (len(days), 8)), index=days, columns=ROOTS
    ).cumsum()
    bundle = SignalBundle(
        research_clock=days[-1],
        data={"futures_curve": {"carry": carry}, "futures_returns": {"ret": ret}},
    )
    ledger = SignalLedger(test_db)  # in memory: the real ledger is never opened
    screen(SPEC, record=False, bundle=bundle, root=tmp_path, ledger=ledger)
    run = next(p.parent for p in tmp_path.rglob("stages"))
    books = read_mod.currency_books(
        run
    )  # asserts the rebuilt rule equals the screen's saved book
    assert {
        "the rule",
        "the rule, costs 2x",
        "without the peso",
        "all eight long, equal risk",
    } <= set(books)
    pd.testing.assert_series_equal(
        books["long leg"] + books["short leg"],
        books["the rule"],
        check_names=False,
        check_freq=False,
    )
    assert books["the rule, costs 3x"].sum() < books["the rule"].sum()
    assert books["the rule"].index[0] > pd.Timestamp("2011-05-01")
