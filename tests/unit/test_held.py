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
    h = hd.held(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet")
    assert h.proof and h.difference < 1e-12
    assert list(h.weights["A"]) == [1, 1, 0, 0]
    assert h.weights[["B", "C"]].abs().to_numpy().sum() == 0
    # handed out above the whole bill (0.001), not the 0.0007 the screen took off
    assert list(h.net) == pytest.approx([0.009, -0.001, -0.001, 0.0])
    assert list(h.costs) == pytest.approx([0, 0, 0.001, 0])


def test_the_runs_own_bill_can_be_replaced(tmp_path):
    bill = pd.Series(0.002, index=DAYS)
    h = hd.held(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet", bill=bill)
    assert list(h.net) == pytest.approx([0.008, -0.002, -0.001, 0.0])


# Signal book: scores less their mean, gross 1. d0 (.5, 0, -.5); d2 (-.5, .25, .25); d4 is never earned.
# It is self-financing: no bill. d2 .5*.01 + .5*.01 = .01; d3 -.5*.02 = -.01;
# d4 -.5*-.02 + .25*.04 = .02, less the 2.0 traded at 10 bp = .018; d5 -.5*.01 + .25*-.02 = -.01.
SIGNAL_NET = [0.01, -0.01, 0.018, -0.01]


def test_signal_book_with_short_legs(tmp_path):
    folder = _screen(tmp_path, LONG_NET, signal_net=SIGNAL_NET)
    h = hd.held(folder / "portfolio_signal.parquet")
    assert h.proof
    assert list(h.weights["A"]) == pytest.approx([0.5, 0.5, -0.5, -0.5])
    assert list(h.weights["C"]) == pytest.approx([-0.5, -0.5, 0.25, 0.25])
    assert list(h.net) == pytest.approx(SIGNAL_NET)
    assert list(h.costs) == pytest.approx([0, 0, 0.002, 0])


def test_a_stretch_of_the_long_book_adds_up(tmp_path):
    h = hd.held(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet")
    # d2..d4 above cash: .009, -.001, -.001. Size each morning: 1, 1.009, 1.009 * .999 = 1.007991.
    # A: .009 - .001 * 1.009 = .007991. Cost: -.001 * 1.007991. Total: 1.009 * .999 * .999 - 1.
    got = hd.earned_by_holding(h.stakes, h.returns, h.costs, DAYS[2:5])
    assert got["A"] == pytest.approx(0.007991)
    assert got["B"] == 0 and got["C"] == 0
    assert got[hd.COSTS] == pytest.approx(-0.001007991)
    assert got.sum() == pytest.approx(1.009 * 0.999 * 0.999 - 1)


def test_a_stretch_with_short_legs_adds_up_at_any_size(tmp_path):
    folder = _screen(tmp_path, LONG_NET, signal_net=SIGNAL_NET)
    h = hd.held(folder / "portfolio_signal.parquet")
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
    h = hd.held(_screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet")
    with pytest.raises(ValueError, match="no value on 2 sessions"):
        hd.earned_by_holding(h.stakes, h.returns, h.costs, DAYS[:4])  # d0, d1
    with pytest.raises(ValueError, match="empty"):
        hd.earned_by_holding(h.stakes, h.returns, h.costs, DAYS[:0])


# Rule set 3, band .6 of an equal slot of 3 names = .2. Target A=1: bought to .8. Target nothing (the tie):
# sold to .2. Target C=1: A is .2 from 0, not more, so it stays; C is bought to .8 (never earned here).
# Saved: d2 .8*(.01-.0007); d3 .8*-.0007; d4 .2*(-.0207) less .6 traded at 10 bp; d5 .2*(.0093).
def test_a_no_trade_band_is_what_was_held(tmp_path):
    net = [0.00744, -0.00056, -0.00474, 0.00186]
    h = hd.held(_screen(tmp_path, net, band=0.6) / "portfolio_top_1.parquet")
    assert h.proof
    assert list(h.weights["A"]) == pytest.approx([0.8, 0.8, 0.2, 0.2])


@pytest.mark.parametrize("off", [1e-6, 2e-9])
def test_a_series_that_is_not_given_back_gets_no_holdings(tmp_path, off):
    net = [LONG_NET[0] + off] + LONG_NET[1:]
    h = hd.held(_screen(tmp_path, net) / "portfolio_top_1.parquet")
    assert not h.proof
    assert h.difference == pytest.approx(off, rel=1e-3)
    assert h.weights is None and h.stakes is None and h.net is None
    assert h.reason


def test_the_series_a_page_shows_must_come_back_too(tmp_path):
    file = _screen(tmp_path, LONG_NET) / "portfolio_top_1.parquet"
    shown = pd.Series([0.009, -0.001, -0.001, 0.0], index=DAYS[2:])
    assert hd.held(file, shown=shown).proof
    assert hd.held(file, shown=shown.iloc[1:]).proof  # a page may start later
    corrected = shown + pd.Series([0, 0, 0.0005, 0], index=DAYS[2:])
    h = hd.held(file, shown=corrected)
    assert not h.proof and h.weights is None
    assert h.difference == pytest.approx(0.0005)
    longer = pd.concat([pd.Series([0.0], index=DAYS[1:2]), shown])
    assert not hd.held(file, shown=longer).proof


def test_a_run_without_scores_says_so(tmp_path):
    folder = _screen(tmp_path, LONG_NET)
    (tmp_path / "stages/03_scores/scores.parquet").unlink()
    h = hd.held(folder / "portfolio_top_1.parquet")
    assert not h.proof and "scores.parquet" in h.reason


def test_a_file_of_returns_alone_has_no_holdings(tmp_path):
    file = tmp_path / "daily.csv.gz"
    file.write_bytes(b"x")
    assert "no holdings" in hd.held(file).reason
    assert not hd.held(tmp_path / "gone.parquet").proof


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
