"""Holdings of a saved book (G309): small made-up books, every number worked out by hand."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from alpha_research.portfolio import held as hd

pytestmark = pytest.mark.unit

DAYS = pd.bdate_range("2020-01-06", periods=6)  # d0 .. d5


def _write(path: Path, frame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path)


def _screen(
    tmp_path: Path, long_net, band: float = 0.0, signal_net=None, **told
) -> Path:
    """A saved cross-sectional screen of three names, rebalanced every 2 days at 10 bp one way.

    Scores on the rebalance days: d0 A=3 B=2 C=1; d2 A=1 B=2 C=2 (a tie at the top); d4 A=1 B=1 C=4.
    The screen took 0.0007 a day off a book that ties up money; the bill rate is 0.001 (DTB3 25.2 / 100 / 252).
    """
    stages = tmp_path / "stages"
    scores = pd.DataFrame(
        {
            "A": [3, 9, 1, 9, 1, 9],
            "B": [2, 9, 2, 9, 1, 9],
            "C": [1, 9, 2, 9, 4, 9],
        },
        index=DAYS,
        dtype=float,
    )
    r_oo = pd.DataFrame(
        {
            "A": [0.005, 0.005, 0.01, 0.0, -0.02, 0.01],
            "B": [0.005, 0.005, 0.02, 0.01, 0.04, 0.0],
            "C": [0.005, 0.005, -0.01, 0.02, 0.0, -0.02],
        },
        index=DAYS,
    )
    _write(stages / "03_scores/scores.parquet", scores)
    _write(stages / "04_eval/open_to_open.parquet", r_oo)
    _write(
        stages / "04_eval/risk_free_daily.parquet",
        pd.DataFrame({"rf": 0.0007}, index=DAYS),
    )
    _write(stages / "01_data/fred.value.parquet", pd.DataFrame({"DTB3": 25.2}, DAYS))
    said = {
        "scope": "cross_sectional",
        "kind": "continuous",
        "rebalance_days": 2,
        "cost_bps_one_way": 10.0,
        **told,
    }
    if band:
        said["no_trade_band"] = {"fraction_of_equal_slot": band}
    (tmp_path / "signal_eval.json").write_text(json.dumps(said))
    for name, net in (("top_1", long_net), ("signal", signal_net)):
        if net is not None:
            _write(
                stages / f"05_portfolio/portfolio_{name}.parquet",
                pd.DataFrame({"net": net}, index=DAYS[2:]),
            )
    return stages / "05_portfolio"


# The long book holds the top name; a tie for the top holds nothing, as the screen booked it.
# Targets: d0 A, d2 nothing, d4 C. They earn two days later, so A earns on d2 and d3, nothing on d4 and d5.
# Saved (0.0007 off): d2 .01-.0007 = .0093; d3 0-.0007 = -.0007; d4 sold 1 at 10 bp = -.001; d5 0.
LONG_NET = [0.0093, -0.0007, -0.001, 0.0]


def test_long_book_holds_nothing_on_a_tie(tmp_path):
    h = hd.at_open(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet")
    assert h.proof and h.difference < 1e-12
    assert list(h.weights["A"]) == [1, 1, 0, 0]
    assert h.weights[["B", "C"]].abs().to_numpy().sum() == 0
    # handed out above the whole bill (0.001), not the 0.0007 the screen took off
    assert list(h.net) == pytest.approx([0.009, -0.001, -0.001, 0.0])
    assert list(h.costs) == pytest.approx([0, 0, 0.001, 0])


def test_the_runs_own_bill_can_be_replaced(tmp_path):
    bill = pd.Series(0.002, index=DAYS)
    h = hd.at_open(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet", bill=bill)
    assert list(h.net) == pytest.approx([0.008, -0.002, -0.001, 0.0])


# Signal book: scores less their mean, gross 1. d0 (.5, 0, -.5); d2 (-.5, .25, .25); d4 is never earned.
# It is self-financing: no bill. d2 .5*.01 + .5*.01 = .01; d3 -.5*.02 = -.01;
# d4 -.5*-.02 + .25*.04 = .02, less the 2.0 traded at 10 bp = .018; d5 -.5*.01 + .25*-.02 = -.01.
SIGNAL_NET = [0.01, -0.01, 0.018, -0.01]


def test_signal_book_with_short_legs(tmp_path):
    folder = _screen(tmp_path, LONG_NET, signal_net=SIGNAL_NET)
    h = hd.at_open(folder / "portfolio_signal.parquet")
    assert h.proof
    assert list(h.weights["A"]) == pytest.approx([0.5, 0.5, -0.5, -0.5])
    assert list(h.weights["C"]) == pytest.approx([-0.5, -0.5, 0.25, 0.25])
    assert list(h.net) == pytest.approx(SIGNAL_NET)
    assert list(h.costs) == pytest.approx([0, 0, 0.002, 0])


def test_a_stretch_of_the_long_book_adds_up(tmp_path):
    h = hd.at_open(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet")
    # d2..d4 above cash: .009, -.001, -.001. Size each morning: 1, 1.009, 1.009 * .999 = 1.007991.
    # A: .009 - .001 * 1.009 = .007991. Cost: -.001 * 1.007991. Total: 1.009 * .999 * .999 - 1.
    got = hd.earned_by_holding(h.stakes, h.returns, h.costs, DAYS[2:5])
    assert got["A"] == pytest.approx(0.007991)
    assert got["B"] == 0 and got["C"] == 0
    assert got[hd.COSTS] == pytest.approx(-0.001007991)
    assert got.sum() == pytest.approx(1.009 * 0.999 * 0.999 - 1)


def test_a_stretch_with_short_legs_adds_up_at_any_size(tmp_path):
    folder = _screen(tmp_path, LONG_NET, signal_net=SIGNAL_NET)
    h = hd.at_open(folder / "portfolio_signal.parquet")
    # d4, d5: net .018 then -.01, size 1 then 1.018.
    # A .01 - .005 * 1.018 = .00491; B .01; C -.005 * 1.018 = -.00509; cost -.002.
    got = hd.earned_by_holding(h.stakes, h.returns, h.costs, DAYS[4:])
    assert got.to_dict() == pytest.approx(
        {"A": 0.00491, "B": 0.01, "C": -0.00509, hd.COSTS: -0.002}
    )
    assert got.sum() == pytest.approx(1.018 * 0.99 - 1)
    # held twice as large: net .036 then -.02
    twice = hd.earned_by_holding(2 * h.stakes, h.returns, 2 * h.costs, DAYS[4:])
    assert twice.sum() == pytest.approx(1.036 * 0.98 - 1)


def test_a_stretch_is_never_cut(tmp_path):
    h = hd.at_open(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet")
    with pytest.raises(ValueError, match="no value on 2 sessions"):
        hd.earned_by_holding(h.stakes, h.returns, h.costs, DAYS[:4])  # d0, d1
    with pytest.raises(ValueError, match="empty"):
        hd.earned_by_holding(h.stakes, h.returns, h.costs, DAYS[:0])


# Rule set 3, band .6 of an equal slot of 3 names = .2. Target A=1: bought to .8. Target nothing (the tie):
# sold to .2. Target C=1: A is .2 from 0, not more, so it stays; C is bought to .8 (never earned here).
# Saved: d2 .8*(.01-.0007); d3 .8*-.0007; d4 .2*(-.0207) less .6 traded at 10 bp; d5 .2*(.0093).
def test_a_no_trade_band_is_what_was_held(tmp_path):
    net = [0.00744, -0.00056, -0.00474, 0.00186]
    h = hd.at_open(_screen(tmp_path, net, band=0.6) / "portfolio_top_1.parquet")
    assert h.proof
    assert list(h.weights["A"]) == pytest.approx([0.8, 0.8, 0.2, 0.2])


@pytest.mark.parametrize("off", [1e-6, 2e-9])
def test_a_series_that_is_not_given_back_gets_no_holdings(tmp_path, off):
    net = [LONG_NET[0] + off] + LONG_NET[1:]
    h = hd.at_open(_screen(tmp_path, net) / "portfolio_top_1.parquet")
    assert not h.proof
    assert h.difference == pytest.approx(off, rel=1e-3)
    assert h.weights is None and h.stakes is None and h.net is None
    assert h.reason


def test_a_series_off_by_less_than_the_bar_is_the_same_series(tmp_path):
    net = [LONG_NET[0] + 5e-10] + LONG_NET[1:]
    assert hd.at_open(_screen(tmp_path, net) / "portfolio_top_1.parquet").proof


def test_the_series_a_page_shows_must_come_back_too(tmp_path):
    file = _screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet"
    shown = pd.Series([0.009, -0.001, -0.001, 0.0], index=DAYS[2:])
    assert hd.at_open(file, shown=shown).proof
    assert hd.at_open(file, shown=shown.iloc[1:]).proof  # a page may start later
    corrected = shown + pd.Series([0, 0, 0.0005, 0], index=DAYS[2:])
    h = hd.at_open(file, shown=corrected)
    assert not h.proof and h.weights is None
    assert h.difference == pytest.approx(0.0005)
    longer = pd.concat([pd.Series([0.0], index=DAYS[1:2]), shown])
    assert not hd.at_open(file, shown=longer).proof


def test_a_run_without_scores_says_so(tmp_path):
    folder = _screen(tmp_path, LONG_NET)
    (tmp_path / "stages/03_scores/scores.parquet").unlink()
    h = hd.at_open(folder / "portfolio_top_1.parquet")
    assert not h.proof and "scores.parquet" in h.reason


def test_a_file_of_returns_alone_has_no_holdings(tmp_path):
    file = tmp_path / "daily.csv.gz"
    file.write_bytes(b"x")
    assert "no holdings" in hd.at_open(file).reason
    assert not hd.at_open(tmp_path / "gone.parquet").proof


def test_the_two_books_of_a_screen_are_found_from_its_cover(tmp_path):
    folder = _screen(tmp_path, LONG_NET, signal_net=SIGNAL_NET)
    cover = folder / "portfolio_signal.parquet"
    assert hd.book_file(cover, "IDEA-0.ls") == cover
    assert hd.book_file(cover, "IDEA-0.long") == folder / "portfolio_top_1.parquet"
    other = tmp_path / "equity_curve.parquet"
    assert hd.book_file(other, "M-000") == other


# ----------------------------------------------------------------------------- a condition test on a book
def test_a_gated_book_is_booked_again_by_the_review_engine(tmp_path):
    """Half X, half CASH, decided on d0 and filled at the open of d1, 10 bp one way, 22 days.

    X goes from 100 to 110 inside d2 and stays. Saved: d1 the entry cost -.001; d2 .5 * .1 = .05; then 0.
    Above a bill of .001: d1 -.002, d2 .049.
    """
    days = pd.bdate_range("2020-01-06", periods=22)
    stages = tmp_path / "stages"
    close = pd.DataFrame({"X": 100.0, "CASH": 100.0}, index=days)
    close.iloc[2:, 0] = 110.0
    open_ = close.copy()
    open_.iloc[2, 0] = 100.0
    for field, frame in (("tr_index", close), ("close", close), ("open", open_)):
        _write(stages / f"01_data/etf_bars.{field}.parquet", frame)
    _write(stages / "01_data/fred.value.parquet", pd.DataFrame({"DTB3": 25.2}, days))
    targets = pd.DataFrame(float("nan"), index=days, columns=["X", "CASH"])
    targets.iloc[0] = 0.5
    _write(stages / "03_scores/weights_gated.parquet", targets)
    saved = pd.DataFrame({"value": 0.0}, index=days[1:])
    saved.iloc[0, 0], saved.iloc[1, 0] = -0.001, 0.05
    _write(stages / "05_portfolio/returns_gated.parquet", saved)
    (tmp_path / "condition_eval.json").write_text(
        json.dumps({"cost_model": "proportional + 10 bps slippage"})
    )

    h = hd.held(stages / "05_portfolio/returns_gated.parquet")
    assert h.proof, h.reason
    assert list(h.weights.iloc[0]) == [0.5, 0.5]
    assert list(h.net.iloc[:3]) == pytest.approx([-0.002, 0.049, -0.001])
    # d1, d2: size 1 then .998. X -.0005 + .0495 * .998; CASH -.0005 - .0005 * .998; cost -.001
    got = hd.earned_by_holding(h.stakes, h.returns, h.costs, days[1:3])
    assert got["X"] == pytest.approx(-0.0005 + 0.0495 * 0.998)
    assert got["CASH"] == pytest.approx(-0.0005 - 0.0005 * 0.998)
    assert got[hd.INTEREST] == pytest.approx(0)
    assert got[hd.COSTS] == pytest.approx(-0.001)
    assert got.sum() == pytest.approx(0.998 * 1.049 - 1)


# ----------------------------------------------------------------------------- a review's replay in whole shares
def _replay(tmp_path: Path, last: float = 0.0, quiet: bool = False) -> Path:
    """1000 dollars, rate .001 a day, one share X closing 10, 11, 12, 9.

    d1: buys 50 at 10.1 (price 10, slippage 5), commission 1. Cash 494, worth 1044.
    d2: cash earns .494; sells 10 at 11.9 (price 12, slippage 1), commission 1. Cash 612.494, worth 1092.494.
    d3: cash earns .612494. Worth 613.106494 + 40 * 9 = 973.106494.
    """
    days = DAYS[:4]
    (tmp_path / "replay.json").write_text(json.dumps({"design_capital": 1000.0}))
    first = 0 if quiet else 1  # quiet: a first session on which nothing is traded yet
    _write(
        tmp_path / "replay_positions.parquet",
        pd.DataFrame({"date": days[first:], "X": [0.0, 50.0, 40.0, 40.0][first:]}),
    )
    fills = pd.DataFrame(
        {
            "date": days[1:3],
            "symbol": "X",
            "quantity": [50.0, -10.0],
            "price": [10.1, 11.9],
            "commission": [1.0, 1.0],
            "slippage": [5.0, 1.0],
        }
    )
    _write(tmp_path / "replay_trades.parquet", fills)
    _write(
        tmp_path / "stages/01_data/prices.parquet",
        pd.DataFrame({"X": [10.0, 11.0, 12.0, 9.0]}, index=days),
    )
    _write(
        tmp_path / "stages/01_data/rf_daily.parquet", pd.DataFrame({"rf": 0.001}, days)
    )
    returns = [0.044, 1092.494 / 1044 - 1, 973.106494 / 1092.494 - 1 + last]
    _write(
        tmp_path / "daily_returns.parquet",
        pd.DataFrame({"returns": [0.0, *returns][first:]}, index=days[first:]),
    )
    return tmp_path / "daily_returns.parquet"


def test_a_replay_is_proved_from_its_shares_and_fills(tmp_path):
    h = hd.held(_replay(tmp_path))
    assert h.proof, h.reason
    assert list(h.weights["X"]) == pytest.approx(
        [550 / 1044, 480 / 1092.494, 360 / 973.106494]
    )
    assert h.net.iloc[0] == pytest.approx(0.043)  # .044 less the bill
    # d1, d2: net .043 then 47.45 / 1044, size 1 then 1.043.
    # X: bought, 50 * (11 - 10) / 1000 = .05; carried, (50 - 550 * .001) / 1044; sold at the close, 0.
    got = hd.earned_by_holding(h.stakes, h.returns, h.costs, DAYS[1:3])
    assert got["X"] == pytest.approx(0.05 + 1.043 * 49.45 / 1044)
    assert got[hd.INTEREST] == pytest.approx(-0.001)
    assert got[hd.COSTS] == pytest.approx(-(0.006 + 1.043 * 2 / 1044))
    assert got.sum() == pytest.approx(1.043 * (1 + 47.45 / 1044) - 1)


def test_cash_earns_nothing_before_the_first_fill(tmp_path):
    h = hd.held(_replay(tmp_path, quiet=True))  # the engine pays no interest yet
    assert h.proof, h.reason
    assert list(h.net.iloc[:2]) == pytest.approx([-0.001, 0.043])


def test_the_equity_curve_of_a_review_leads_to_the_same_replay(tmp_path):
    _replay(tmp_path)
    file = tmp_path / "equity_curve.parquet"
    _write(file, pd.DataFrame({"portfolio_value": [1.0]}))
    assert hd.held(file).proof


def test_a_replay_that_does_not_add_up_gets_no_holdings(tmp_path):
    h = hd.held(_replay(tmp_path, last=1e-6))
    assert not h.proof and h.weights is None
    assert h.difference == pytest.approx(1e-6, rel=1e-3)


def test_a_review_without_fills_says_so(tmp_path):
    _replay(tmp_path)
    (tmp_path / "replay_trades.parquet").unlink()
    h = hd.held(tmp_path / "daily_returns.parquet")
    assert not h.proof and "fills" in h.reason


# ----------------------------------------------------------------------------- what a stretch may not hide
@pytest.mark.parametrize("what", ["stake", "cost", "holding"])
def test_a_stretch_with_a_gap_in_what_is_handed_in_is_refused(what):
    days = DAYS[:3]
    stakes = pd.DataFrame({"A": [1.0, 1.0, 1.0]}, index=days)
    returns = pd.DataFrame({"A": [0.1, 0.1, 0.1]}, index=days)
    costs = pd.Series(0.0, index=days)
    if what == "stake":
        stakes.iloc[1, 0] = float("nan")
    elif what == "cost":
        costs.iloc[2] = float("nan")
    else:
        returns = returns.rename(columns={"A": "B"})
    with pytest.raises(ValueError, match="no number"):
        hd.earned_by_holding(stakes, returns, costs, days)


def test_a_stake_with_no_return_that_day_is_named(tmp_path):
    # A has no return on d2 (it did not trade yet), and the screen held it: booked 0, so d2 is 0.
    folder = _screen(tmp_path, [0.0, -0.0007, -0.001, 0.0])
    label = tmp_path / "stages/04_eval/open_to_open.parquet"
    frame = pd.read_parquet(label)
    frame.loc[DAYS[2], "A"] = float("nan")
    frame.to_parquet(label)
    h = hd.at_open(folder / "portfolio_top_1.parquet")
    assert h.proof, h.reason  # the sum comes back, which says nothing about the holding
    assert h.without_a_price(DAYS[2:]) == {"A": 1}
    assert h.without_a_price(DAYS[3:]) == {}


def test_every_stake_had_a_price(tmp_path):
    h = hd.at_open(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet")
    assert h.without_a_price(DAYS[2:]) == {}


# ----------------------------------------------------------------------------- what was held before a stretch
def test_a_screens_holding_the_day_before_is_the_row_of_the_first_day(tmp_path):
    h = hd.at_open(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet")
    # A was sold at the open of d3 (row d4 is 0: held from the open of d3 to the open of d4).
    # Held at the close of d3, the day before a stretch that starts on d4: nothing. Row d3 says 1.
    around = h.around(DAYS[4:])
    assert around.before["A"] == 0 and around.average["A"] == 0
    # a stretch from d3: A is held at the close of d2, and gone during it
    around = h.around(DAYS[3:5])
    assert around.before["A"] == 1 and around.furthest["A"] == 0
    assert around.average["A"] == pytest.approx(0.5)
    assert around.largest == "A"


def test_a_reviews_holding_the_day_before_is_the_row_of_that_day(tmp_path):
    h = hd.held(_replay(tmp_path))
    around = h.around(DAYS[2:4])  # rows are positions at each day's close
    assert around.before["X"] == pytest.approx(550 / 1044)
    assert around.furthest["X"] == pytest.approx(360 / 973.106494)
    first = h.around(DAYS[1:3])  # nothing saved before the first day
    assert first.before is None and first.furthest is None and first.largest is None


def test_the_furthest_level_need_not_be_the_last_one():
    # before .5; during .4, -.2, .6: the furthest from .5 is -.2, in the middle. B moves less and is not named.
    weights = pd.DataFrame(
        {"A": [0.5, 0.4, -0.2, 0.6], "B": [0.1, 0.1, 0.3, 0.3]}, index=DAYS[:4]
    )
    around = hd.Held(True, weights=weights).around(DAYS[1:4])
    assert around.furthest.to_dict() == pytest.approx({"A": -0.2, "B": 0.3})
    assert around.largest == "A"


# ----------------------------------------------------------------------------- a time-series screen
def _ts_screen(tmp_path: Path, **told) -> Path:
    """Two names, traded every day, no cost. Scores A=3, B=-1 on every day; A earns .01 a day, B .02.

    The screen took .0007 a day; the bill is .001. A time-series signal ties up money: signal weights A .75, B -.25,
    saved .75 * .0093 - .25 * .0193 = .00215; above the whole bill .75 * .009 - .25 * .019 = .002. The long-flat book
    holds A alone: saved .0093, above the whole bill .009.
    """
    stages = tmp_path / "stages"
    _write(
        stages / "03_scores/scores.parquet", pd.DataFrame({"A": 3.0, "B": -1.0}, DAYS)
    )
    _write(
        stages / "04_eval/open_to_open.parquet",
        pd.DataFrame({"A": 0.01, "B": 0.02}, DAYS),
    )
    futures = told.get("asset_class") == "futures"
    took = 0.0 if futures else 0.0007
    _write(stages / "04_eval/risk_free_daily.parquet", pd.DataFrame({"rf": took}, DAYS))
    _write(stages / "01_data/fred.value.parquet", pd.DataFrame({"DTB3": 25.2}, DAYS))
    said = {
        "scope": "time_series",
        "kind": "continuous",
        "rebalance_days": 1,
        "cost_bps_one_way": 0.0,
        **told,
    }
    (tmp_path / "signal_eval.json").write_text(json.dumps(said))
    books = {
        "signal": 0.0025 if futures else 0.00215,
        "long_flat": 0.01 if futures else 0.0093,
    }
    for name, net in books.items():
        _write(
            stages / f"05_portfolio/portfolio_{name}.parquet",
            pd.DataFrame({"net": net}, index=DAYS[2:]),
        )
    return stages / "05_portfolio"


@pytest.mark.parametrize("name, net", [("signal", 0.002), ("long_flat", 0.009)])
def test_the_books_of_a_time_series_screen_give_up_the_whole_bill(tmp_path, name, net):
    h = hd.at_open(_ts_screen(tmp_path) / f"portfolio_{name}.parquet")
    assert h.proof, h.reason
    assert list(h.net) == pytest.approx([net] * 4)


@pytest.mark.parametrize("name, net", [("signal", 0.0025), ("long_flat", 0.01)])
def test_a_futures_screen_gives_up_no_bill(tmp_path, name, net):
    h = hd.at_open(
        _ts_screen(tmp_path, asset_class="futures") / f"portfolio_{name}.parquet"
    )
    assert h.proof, h.reason
    assert list(h.net) == pytest.approx([net] * 4)


def test_the_long_flat_book_is_the_long_one_of_a_time_series_screen(tmp_path):
    folder = _ts_screen(tmp_path)
    cover = folder / "portfolio_signal.parquet"
    assert hd.book_file(cover, "IDEA-0.long") == folder / "portfolio_long_flat.parquet"
    # a file that is not the screen's long-only book is refused
    wrong = folder / "portfolio_top_1.parquet"
    _write(wrong, pd.DataFrame({"net": 0.0093}, index=DAYS[2:]))
    h = hd.at_open(wrong)
    assert not h.proof and "long_flat" in h.reason


def test_a_screen_that_charged_each_fund_its_own_cost(tmp_path):
    # as LONG_NET, but selling A on d4 costs 20 bp
    net = [0.0093, -0.0007, -0.002, 0.0]
    folder = _screen(tmp_path, net, cost_bps_one_way={"A": 20.0, "B": 10.0, "C": 10.0})
    h = hd.at_open(folder / "portfolio_top_1.parquet")
    assert h.proof, h.reason
    assert list(h.costs) == pytest.approx([0, 0, 0.002, 0])


def test_a_saved_day_the_scores_do_not_reach_gets_no_holdings(tmp_path):
    folder = _screen(tmp_path, LONG_NET)
    more = DAYS[2:].append(pd.DatetimeIndex([DAYS[-1] + pd.offsets.BDay()]))
    _write(
        folder / "portfolio_top_1.parquet",
        pd.DataFrame({"net": LONG_NET + [0.0]}, index=more),
    )
    h = hd.at_open(folder / "portfolio_top_1.parquet")
    assert not h.proof and "lacks days" in h.reason


# ----------------------------------------------------------------------------- borrowed money and commissions
def test_a_replay_that_borrows_pays_the_spread_on_top(tmp_path):
    """As :func:`_replay` with 400 dollars: after d1's buy the cash is 400 - 505 - 1 = -106."""
    from alpha_research.factory.config import load_factory_config

    spread = load_factory_config().financing_spread() / 252
    assert spread > 0
    _replay(tmp_path)
    (tmp_path / "replay.json").write_text(json.dumps({"design_capital": 400.0}))
    owed = 106 * (0.001 + spread)
    one = -106 + 50 * 11  # 444
    two = (-106 - owed + 118) + 40 * 12  # sold 10 at 11.9, commission 1
    three = (-106 - owed + 118) * 1.001 + 40 * 9
    returns = [one / 400 - 1, two / one - 1, three / two - 1]
    _write(
        tmp_path / "daily_returns.parquet",
        pd.DataFrame({"returns": returns}, index=DAYS[1:4]),
    )
    h = hd.held(tmp_path / "daily_returns.parquet")
    assert h.proof, h.reason
    # above cash, borrowed money costs the spread
    assert h.returns[(hd.INTEREST, "cash")].iloc[1] == pytest.approx(spread)


def test_a_first_day_of_its_own_is_allowed_to_a_reviews_shown_series(tmp_path):
    file = _replay(tmp_path)
    net = hd.held(file).net
    other = net.copy()
    other.iloc[0] += 0.5  # a review's first day, as the page takes the bill off it
    assert hd.held(file, shown=other).proof
    other = net.copy()
    other.iloc[1] += 0.001
    assert not hd.held(file, shown=other).proof


def test_a_replay_in_whole_contracts_is_refused(tmp_path):
    file = _replay(tmp_path)
    (tmp_path / "replay.json").write_text(
        json.dumps({"design_capital": 1000.0, "unit": "contracts"})
    )
    h = hd.held(file)
    assert not h.proof and "contracts" in h.reason


def test_a_fill_on_a_day_with_no_saved_shares_is_refused(tmp_path):
    file = _replay(tmp_path)
    fills = pd.read_parquet(tmp_path / "replay_trades.parquet")
    stray = fills.iloc[[0]].assign(date=DAYS[5])
    _write(tmp_path / "replay_trades.parquet", pd.concat([fills, stray]))
    h = hd.held(file)
    assert not h.proof and "fills on days" in h.reason


def _gated(tmp_path: Path, weight: float, cost_model: str, gap: int = -1) -> Path:
    """One fund bought on d1 at ``weight`` of the capital, the saved series from the review engine itself."""
    from alpha_research.backtests.costs.ibkr import COST_MODELS, IBKRFixedCost
    from alpha_research.factory.config import load_factory_config
    from alpha_research.review.engine import run_weights_backtest

    days = pd.bdate_range("2020-01-06", periods=22)
    stages = tmp_path / "stages"
    close = pd.DataFrame({"X": 100.0}, index=days)
    close.iloc[2:, 0] = 110.0
    if gap >= 0:
        close.iloc[gap, 0] = float("nan")
    for field in ("tr_index", "close", "open"):
        _write(stages / f"01_data/etf_bars.{field}.parquet", close)
    _write(stages / "01_data/fred.value.parquet", pd.DataFrame({"DTB3": 25.2}, days))
    targets = pd.DataFrame(float("nan"), index=days, columns=["X"])
    targets.iloc[0] = weight
    _write(stages / "03_scores/weights_gated.parquet", targets)
    config = load_factory_config()
    name, slippage = cost_model.split(" + ")[0], 10.0
    cost_fn = None
    if COST_MODELS[name] is not None:
        cost_fn = IBKRFixedCost(
            nav=config.design_capital(), slippage_bps=slippage, **COST_MODELS[name]
        )
    res = run_weights_backtest(
        targets,
        close,
        shift_bars=1,
        open_prices=close,
        cash_rate=pd.Series(0.001, days),
        financing_spread=config.financing_spread(),
        cost_bps=slippage,
        cost_fn=cost_fn,
    )
    _write(
        stages / "05_portfolio/returns_gated.parquet",
        res.daily_returns.rename("value").to_frame(),
    )
    (tmp_path / "condition_eval.json").write_text(
        json.dumps({"cost_model": cost_model})
    )
    return stages / "05_portfolio/returns_gated.parquet"


def test_a_gated_book_that_borrows_and_pays_a_commission(tmp_path):
    from alpha_research.factory.config import load_factory_config

    config = load_factory_config()
    h = hd.held(_gated(tmp_path, 1.5, "ibkr_fixed + 10 bps slippage"))
    assert h.proof, h.reason
    nav = config.design_capital()
    # the entry: 10 bp of 1.5 traded, and half a cent a share with 1 dollar at least
    shares = 1.5 * nav / 100.0
    assert h.costs.iloc[0] == pytest.approx(
        1.5 * 0.001 + max(1.0, 0.005 * shares) / nav
    )
    assert h.returns[(hd.INTEREST, "cash")].iloc[2] == pytest.approx(
        config.financing_spread() / 252
    )


def test_a_gated_book_names_a_day_it_held_with_no_price(tmp_path):
    h = hd.held(_gated(tmp_path, 0.5, "proportional + 10 bps slippage", gap=6))
    assert h.proof, h.reason
    assert h.without_a_price(h.net.index) == {"X": 1}


# ----------------------------------------------------------------------------- the rules copied from elsewhere
def test_the_funded_rule_is_the_basket_desks():
    from alpha_research.research_pack.home import basket

    for asset in (None, "etf", "futures"):
        for scope in ("time_series", "cross_sectional"):
            for book in ("signal", "long_flat", "top_3"):
                told = {"scope": scope, "asset_class": asset}
                assert hd._funded(told, book) == basket._funded(told, book), (
                    asset,
                    scope,
                    book,
                )


@pytest.mark.parametrize("name", ["signal", "top_1"])
def test_above_cash_is_what_the_basket_desk_shows(tmp_path, name):
    from alpha_research.research_pack.home import basket, curves

    folder = _screen(tmp_path, LONG_NET, signal_net=SIGNAL_NET)
    file = folder / f"portfolio_{name}.parquet"
    gross = (
        [0.0093, -0.0007, 0.0, 0.0] if name == "top_1" else [0.01, -0.01, 0.02, -0.01]
    )
    saved = pd.read_parquet(file).assign(gross=gross)
    saved.to_parquet(file)
    reader = curves.Reader(tmp_path)
    shown = saved["net"] - basket._cash_left_in(reader, file)
    pd.testing.assert_series_equal(
        hd._bill_of_run(tmp_path / "stages", DAYS),
        reader._bill_rate(tmp_path, DAYS),
        check_names=False,
    )
    h = hd.at_open(file, shown=shown)
    assert h.proof, h.reason


def test_the_split_is_the_event_studys():
    from alpha_research.backtests.reporting.event_study import book as es

    prices = pd.DataFrame(
        {"A": [100.0, 110, 99, 99, 105], "B": [50.0, 49, 53, 50, 51]}, index=DAYS[:5]
    )
    weights = pd.DataFrame({"A": 0.6, "B": 0.4}, index=DAYS[:5])
    returns = prices.pct_change()
    net = (weights * returns).sum(axis=1)
    one = es.Book("made up", net, weights=weights, prices=prices)
    window = es.Window.of(one, str(DAYS[0].date()), str(DAYS[4].date()))
    theirs = es.profit_by_holding(one, window).iloc[-1] / 100
    ours = hd.earned_by_holding(weights, returns, 0 * net, DAYS[1:5])
    assert ours[["A", "B"]].to_dict() == pytest.approx(theirs[["A", "B"]].to_dict())


@pytest.mark.parametrize("short", ["stakes", "costs"])
def test_a_stretch_longer_than_the_stakes_or_the_costs_is_refused(short):
    days = DAYS[:3]
    stakes = pd.DataFrame({"A": [1.0, 1.0, 1.0]}, index=days)
    costs = pd.Series(0.0, index=days)
    if short == "stakes":
        stakes = stakes.iloc[:2]
    else:
        costs = costs.iloc[:2]
    with pytest.raises(ValueError, match="no value on 1 sessions"):
        hd.earned_by_holding(
            stakes, pd.DataFrame({"A": [0.1, 0.1, 0.1]}, index=days), costs, days
        )


def test_a_gated_book_that_does_not_say_its_costs_is_refused(tmp_path):
    file = _gated(tmp_path, 0.5, "proportional + 10 bps slippage")
    (tmp_path / "condition_eval.json").write_text("{}")
    h = hd.held(file)
    assert not h.proof and "what costs" in h.reason
