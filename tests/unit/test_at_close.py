"""Every strategy's day is marked at the close (G314, DX218): made-up books, known answers worked out by hand, no lake."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from alpha_research.portfolio import at_close
from alpha_research.portfolio import held as hd
from alpha_research.signals import evaluate as ev
from core.paths import shared_path
from knowledge.shared.guards import tied_books

pytestmark = pytest.mark.unit

S = pd.bdate_range("2020-01-06", periods=4)  # s0 .. s3; the book's rows are s1 .. s3
NAMES = ["A", "B"]


def frame(rows, index) -> pd.DataFrame:
    return pd.DataFrame(rows, index, NAMES)


def two_funds():
    """A book of two funds. s1: all in A (bought, costs 0.1%). s2: half each (a trade, 0.05%). s3: all in B."""
    w = frame([[1, 0], [0.5, 0.5], [0, 1]], S[1:])
    roo = frame([[0.03, 0.01], [0.0, -0.01], [0.05, 0.02]], S[1:])  # above cash
    intraday = frame([[0.02, 0.0], [0.01, -0.02], [-0.01, 0.03], [0.5, 0.5]], S)
    cost = pd.Series([0.001, 0.0005, 0.0], S[1:])
    net = (w * roo).sum(axis=1) - cost
    return w, net, cost, roo, intraday


def test_known_answers_of_two_funds_a_trade_and_a_cost():
    w, net, cost, roo, intraday = two_funds()
    assert net.round(12).tolist() == [0.029, -0.0055, 0.02]
    book = at_close.marked_at_close(w, net, cost, roo, intraday)
    # the daytime of each row's session before: 0.02 - 0.001, 0.5 x 0.01 - 0.5 x 0.02 - 0.0005, 1 x 0.03
    night_1, night_2, night_3 = 1.029 / 1.019 - 1, 0.9945 / 0.9945 - 1, 1.02 / 1.03 - 1
    want = [0.019, (1 + night_1) * 0.9945 - 1, (1 + night_2) * 1.03 - 1]
    assert book.net.index.tolist() == S[:3].tolist()  # one session earlier, both ends
    assert np.allclose(book.net, want, atol=1e-15)
    assert book.weights.to_numpy().tolist() == [[1, 0], [0.5, 0.5], [0, 1]]  # at close
    # growth over the whole span is the open-to-open book's, but for the last night
    assert np.isclose(
        (1 + book.net).prod() * (1 + night_3), (1 + net).prod(), rtol=1e-14
    )
    # by holding: every day adds up, and the middle day is worked out here
    by = (book.stakes * book.returns).sum(axis=1) - book.costs
    assert np.allclose(by, book.net, atol=1e-15)
    day = book.stakes.loc[S[1]] * book.returns.loc[S[1]]
    assert np.isclose(day[("A", "night")], 1.0 * (0.03 - 0.02) / 1.019)
    assert np.isclose(day[("B", "night")], 0.0)
    assert np.isclose(day[("A", "day")], (1 + night_1) * 0.5 * 0.01)
    assert np.isclose(day[("B", "day")], (1 + night_1) * 0.5 * -0.02)
    assert np.isclose(book.costs[S[1]], (1 + night_1) * 0.0005)
    assert not book.unpriced.to_numpy().any()


@pytest.mark.parametrize("what", ["open", "label", "gap"])
def test_a_missing_price_of_a_held_name_is_a_refusal_not_a_zero(what):
    w, net, cost, roo, intraday = two_funds()
    if what == "open":
        intraday.loc[S[1], "A"] = np.nan  # no open or close that day
    elif what == "label":
        roo.loc[S[2], "A"] = np.nan  # no open-to-open return
    else:  # a hole in B's history: it traded before, so it is not "not yet trading"
        intraday.loc[S[1], "B"], roo.loc[S[2], "B"] = np.nan, np.nan
    with pytest.raises(at_close.CannotMark) as refused:
        at_close.marked_at_close(w, net, cost, roo, intraday)
    assert refused.value.kind == "prices"


def test_a_name_that_did_not_trade_yet_stood_still_and_is_named():
    w, _, cost, roo, intraday = two_funds()
    roo.loc[S[1:3], "B"] = np.nan  # B first trades in session s2
    intraday.loc[S[:2], "B"] = np.nan
    net = (w * roo).sum(axis=1) - cost
    book = at_close.marked_at_close(w, net, cost, roo, intraday)
    assert np.allclose((book.stakes * book.returns).sum(axis=1) - book.costs, book.net)
    # s1's daytime and s2's night hold B before it had a price
    assert book.unpriced["B"].tolist() == [False, True, True]


def test_days_that_are_not_sessions_in_a_row_are_refused():
    w, net, cost, roo, intraday = two_funds()
    with pytest.raises(at_close.CannotMark) as refused:
        at_close.marked_at_close(
            w.iloc[[0, 2]],
            net.iloc[[0, 2]],
            cost.iloc[[0, 2]],
            roo.iloc[[0, 2]],
            intraday,
        )
    assert refused.value.kind == "days"


# ----------------------------------------------------------------------------- a saved screen
DAYS = pd.bdate_range("2019-01-02", periods=80)
FUNDS = [f"F{i}" for i in range(4)]


def put(frame_, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame_.to_parquet(path)


def saved_run(
    data: Path,
    signal_id="sig_a",
    scores=None,
    positions=None,
    bars=True,
    asset="etf",
):
    """A time-series screen of four funds that ties up money, booked by the screen's own functions: the bill rate is
    taken off at 1/360 a session, opens and closes are saved. Gives the folder of its books.
    """
    draw = np.random.default_rng(5)
    label = pd.DataFrame(draw.normal(3e-4, 0.01, (len(DAYS), 4)), DAYS, FUNDS)
    if scores is None:
        scores = pd.DataFrame(draw.normal(size=label.shape), DAYS, FUNDS)
    rate = pd.DataFrame({"DTB3": 3.6}, index=DAYS)
    run = data / "signal_runs" / signal_id / "h1"
    stages = run / "stages"
    put(rate, stages / "01_data/fred.value.parquet")
    put(scores, stages / "03_scores/scores.parquet")
    put(label, stages / "04_eval/open_to_open.parquet")
    taken = rate["DTB3"] / 100 / 360
    put(taken.to_frame("rf"), stages / "04_eval/risk_free_daily.parquet")
    told = {
        "scope": "time_series",
        "kind": "continuous",
        "rebalance_days": 5,
        "cost_bps_one_way": 5.0,
        "asset_class": asset,
    }
    (run / "signal_eval.json").write_text(json.dumps(told))
    held = (
        positions
        if positions is not None
        else {
            "signal": ev.positions(scores, "time_series", "continuous"),
            "equal_weight": ev.positions(
                scores.notna().astype(float).where(scores.notna()), "time_series"
            ),
        }
    )
    folder = stages / "05_portfolio"
    for name, weights in held.items():
        book = ev.portfolio_returns(
            weights,
            label,
            taken,
            rebalance_days=5,
            cost_bps=5.0,
            self_financing=False,
        )
        put(book, folder / f"portfolio_{name}.parquet")
    if bars:
        opens = pd.DataFrame(100.0, DAYS, FUNDS)
        closes = opens * (1 + draw.normal(0, 0.006, label.shape))
        put(opens, stages / "01_data/etf_bars.open.parquet")
        put(closes, stages / "01_data/etf_bars.close.parquet")
    return folder


@pytest.fixture(autouse=True)
def own_cache(tmp_path, monkeypatch):
    monkeypatch.setenv(at_close.CACHE_ENV, str(tmp_path / "cache"))
    at_close._MEMO.clear()
    yield tmp_path / "cache"
    at_close._MEMO.clear()


@pytest.mark.parametrize("name", ["signal", "equal_weight"])
def test_a_saved_screen_is_marked_and_its_growth_is_the_open_booked_one(tmp_path, name):
    file = saved_run(tmp_path) / f"portfolio_{name}.parquet"
    got = at_close.mark_file(file)
    assert got.reason == "" and got.prices == "run"
    opened = hd.at_open(file)
    assert opened.proof, opened.reason
    # the whole bill is off: the screen took 3.6 / 360 a session, the year's 252 sessions owe 3.6 / 252
    saved = pd.read_parquet(file)["net"].dropna()
    owed = opened.weights.sum(axis=1) * 0.036 * (1 / 252 - 1 / 360)
    assert np.allclose(saved - opened.net, owed.reindex(saved.index), atol=1e-12)

    h = hd.held(file)
    assert h.proof, h.reason
    pd.testing.assert_series_equal(h.net, got.daily, check_freq=False)
    by = hd.by_holding(h.stakes, h.returns).sum(axis=1) - h.costs
    assert np.allclose(by, h.net, atol=1e-14)
    assert h.net.index[1:].equals(opened.net.index[:-1])
    # growth over the span: the open-to-open book's, but for the last night
    a_last = (
        opened.weights.iloc[-1]
        * (
            pd.read_parquet(file.parents[1] / "01_data/etf_bars.close.parquet").loc[
                opened.net.index[-2]
            ]
            / 100
            - 1
        )
    ).sum() - opened.costs.iloc[-1]
    night = (1 + opened.net.iloc[-1]) / (1 + a_last) - 1
    assert np.isclose(
        (1 + got.daily).prod() * (1 + night), (1 + opened.net).prod(), rtol=1e-12
    )
    # a page may show it from a later day; a series it does not give back is refused
    assert at_close.mark_file(file, shown=opened.net.iloc[20:]).daily is not None
    other = at_close.mark_file(file, shown=opened.net + 1e-6)
    assert other.daily is None and other.reason.startswith(at_close.NOT_MARKED)


def test_a_run_without_opens_or_without_a_bill_rate_is_refused_with_a_reason(tmp_path):
    folder = saved_run(tmp_path / "data", bars=False)
    got = at_close.mark_file(folder / "portfolio_signal.parquet")
    assert got.daily is None and at_close.WHY["prices"] in got.reason
    assert not hd.held(folder / "portfolio_signal.parquet").proof
    folder = saved_run(tmp_path / "second")
    (folder.parent / "01_data/fred.value.parquet").unlink()
    got = at_close.mark_file(folder / "portfolio_signal.parquet")
    assert got.daily is None and at_close.WHY["bill"] in got.reason


def test_a_run_without_its_own_bars_takes_the_lakes_and_says_so(tmp_path):
    folder = saved_run(tmp_path / "data", bars=False)
    draw = np.random.default_rng(1)
    for n in FUNDS:
        bars = pd.DataFrame(
            {"session_date": DAYS, "open": 50.0, "close": 50 + draw.normal(size=80)}
        )
        put(bars, tmp_path / at_close.BARS.format(n))
    got = at_close.mark_file(folder / "portfolio_signal.parquet")
    assert got.reason == "" and got.prices == "lake"


def test_a_screen_of_futures_is_at_the_close_already(tmp_path):
    folder = saved_run(tmp_path, asset="futures", bars=False)
    file = folder / "portfolio_signal.parquet"
    got = at_close.mark_file(file)
    assert got.prices == "settlement"
    pd.testing.assert_series_equal(got.daily, pd.read_parquet(file)["net"].dropna())


def test_rule_set_4_books_are_rebuilt_with_their_full_exits(tmp_path):
    draw = np.random.default_rng(9)
    scores = pd.DataFrame(draw.normal(size=(len(DAYS), 4)), DAYS, FUNDS)
    folder = saved_run(tmp_path, scores=scores, positions={})
    stages = folder.parent
    record = stages.parent / "signal_eval.json"
    told = {**json.loads(record.read_text()), "zero_target": "full_exit"}
    told["no_trade_band"] = {"fraction_of_equal_slot": 0.25}
    record.write_text(json.dumps(told))
    label = pd.read_parquet(stages / "04_eval/open_to_open.parquet")
    taken = pd.read_parquet(stages / "04_eval/risk_free_daily.parquet").iloc[:, 0]
    name, weights = ev.long_only_book(scores, "time_series", 4, exact_zero=True)
    book = ev.portfolio_returns(
        weights,
        label,
        taken,
        rebalance_days=5,
        cost_bps=5.0,
        self_financing=False,
        band=ev.band_width(label, 0.25),
        full_exit=True,
    )
    put(book, folder / f"portfolio_{name}.parquet")
    got = at_close.mark_file(folder / f"portfolio_{name}.parquet")
    assert got.reason == "", got.detail


# ----------------------------------------------------------------------------- a book a study booked again
def corrected_run(data: Path, signal_id="credit_equity_wedge_idea017"):
    """A run whose best-1 book was saved with a tie broken by name, and the days a study booked again with the tied names
    sharing the place."""
    draw = np.random.default_rng(3)
    scores = pd.DataFrame(draw.integers(0, 2, (len(DAYS), 4)) * 1.0, DAYS, FUNDS)
    name, faulty = ev.long_only_book(scores, "cross_sectional", 4)
    folder = saved_run(data, signal_id, scores=scores, positions={name: faulty})
    stages = folder.parent
    record = stages.parent / "signal_eval.json"
    record.write_text(
        json.dumps({**json.loads(record.read_text()), "scope": "cross_sectional"})
    )
    label = pd.read_parquet(stages / "04_eval/open_to_open.parquet")
    taken = pd.read_parquet(stages / "04_eval/risk_free_daily.parquet").iloc[:, 0]
    right = tied_books.share_equally(scores, int(name.split("_")[1]))
    book = ev.portfolio_returns(
        right,
        label,
        taken,
        rebalance_days=5,
        cost_bps=5.0,
        self_financing=False,
    )
    exposure = ev.held(right, 5).shift(2).sum(axis=1)
    days = pd.DataFrame({"net": book["net"], "exposure": exposure.reindex(book.index)})
    return folder / f"portfolio_{name}.parquet", days


def test_a_corrected_book_is_marked_from_the_rule_the_study_used(tmp_path):
    file, days = corrected_run(tmp_path)
    got = at_close.mark_file(file, corrected=days)
    assert got.reason == "", got.detail
    h = hd.held(file, corrected=days)
    assert h.proof, h.reason
    # the open-booked series behind it is the study's days with the whole bill off the money held
    money = days["exposure"].reindex(h.at_open.index)
    owed = 0.036 * (1 / 252 - 1 / 360) * money
    assert np.allclose(h.at_open, days["net"].reindex(h.at_open.index) - owed)
    # days it does not give back, money it did not hold, a run with no rule: refused
    wrong = days.assign(net=days["net"] + 1e-6)
    assert at_close.mark_file(file, corrected=wrong).daily is None
    wrong = days.assign(exposure=days["exposure"] * 0.5)
    assert at_close.mark_file(file, corrected=wrong).daily is None
    other, days = corrected_run(tmp_path / "other", "another_screen_idea999")
    got = at_close.mark_file(other, corrected=days)
    assert got.daily is None and at_close.NOT_MARKED in got.reason


# ----------------------------------------------------------------------------- the cache
def test_the_cache_is_used_while_nothing_moves_and_never_trusted_otherwise(
    tmp_path, monkeypatch, own_cache
):
    file = saved_run(tmp_path) / "portfolio_signal.parquet"
    first = at_close.mark_file(file).daily
    (kept,) = own_cache.glob("*.json")
    made = []
    compute = at_close._compute

    def counted(*args):
        made.append(1)
        return compute(*args)

    monkeypatch.setattr(at_close, "_compute", counted)

    def again(new_process=True):
        if new_process:
            at_close._MEMO.clear()
        return at_close.mark_file(file).daily

    pd.testing.assert_series_equal(again(), first, check_freq=False)
    pd.testing.assert_series_equal(again(False), first, check_freq=False)
    assert not made
    # a broken file, a number changed in it, another code: computed again
    whole = kept.read_text()
    kept.write_text(whole[: len(whole) // 2])
    pd.testing.assert_series_equal(again(), first, check_freq=False)
    record = json.loads(kept.read_text())
    record["daily"]["values"][3] += 0.01
    kept.write_text(json.dumps(record))
    pd.testing.assert_series_equal(again(), first, check_freq=False)
    monkeypatch.setattr(at_close, "_CODE", "another version")
    again()
    assert len(made) == 3
    # an input that moved: computed again, and the new answer is the new file's
    closes = file.parents[1] / "01_data/etf_bars.close.parquet"
    put(pd.read_parquet(closes) * 1.001, closes)
    assert not np.allclose(again(False), first)
    assert len(made) == 4


def test_a_cache_that_cannot_be_written_costs_only_the_cache(tmp_path, monkeypatch):
    file = saved_run(tmp_path) / "portfolio_signal.parquet"
    (tmp_path / "a file").write_text("x")
    monkeypatch.setenv(at_close.CACHE_ENV, str(tmp_path / "a file" / "cache"))
    assert at_close.mark_file(file).daily is not None


def test_the_cache_stands_beside_the_runs_not_inside_the_records(monkeypatch, tmp_path):
    monkeypatch.delenv(at_close.CACHE_ENV)
    file = (
        tmp_path / "data/signal_runs/s/h/stages/05_portfolio/portfolio_signal.parquet"
    )
    assert at_close.cache_folder(file) == tmp_path / "data" / at_close.CACHE
    ignored = (Path(__file__).parents[2] / ".gitignore").read_text()
    assert f"data/{at_close.CACHE}/" in ignored


# ----------------------------------------------------------------------------- the real shelf (skipped without data)
RUNS = shared_path("data", "signal_runs")


@pytest.mark.slow
@pytest.mark.skipif(
    not (RUNS.is_dir() and shared_path("ibkr_analytics.db").is_file()),
    reason="no saved runs on this computer",
)
def test_every_book_of_the_real_shelf_is_at_the_close_or_refused_with_a_reason(
    tmp_path,
):
    from alpha_research.research_pack.home import basket, curves, state

    home = state.Home(
        Path(__file__).parents[2],
        shared_path("ibkr_analytics.db"),
        ref="HEAD",
        data=shared_path("data"),
        reports_dir=tmp_path / "reports",
    )
    cards = basket.Desk(home, shared_path("data")).cards(home.view())
    assert all(line.items or line.problem for line in cards)
    items = {i.key: i for line in cards for i in line.items}
    assert items

    proven_beside_a_replay, change = 0, []
    for item in items.values():
        if item.kind != "screen" or item.futures:
            continue
        got = at_close.mark_file(item.saved, corrected=item.again)
        assert got.daily is not None, (item.key, got.detail)
        # Sharpe ratio of the same days, booked at the open and marked at the close
        marked = got.daily.loc[curves.held(got.daily) :]
        booked = got.at_open.reindex(marked.index).dropna()
        marked = marked.loc[booked.index]
        change.append(
            abs(marked.mean() / marked.std() - booked.mean() / booked.std())
            * np.sqrt(252)
        )
        if item.replay is None:
            continue
        # the whole-share replay is valued at the close: the marked book moves with it, the open-booked one less
        days = got.daily.index.intersection(got.at_open.index).intersection(
            item.replay.index
        )
        replay = item.replay.loc[days]
        at_the_close = got.daily.loc[days].corr(replay)
        open_booked = got.at_open.loc[days].corr(replay)
        assert at_the_close > open_booked + 0.1, (item.key, at_the_close, open_booked)
        proven_beside_a_replay += 1
    assert proven_beside_a_replay
    # the pages say how far one book's Sharpe ratio moved: no book moved further
    said = float(re.search(r"夏普最多差 ([0-9.]+)", at_close.SAID).group(1))
    assert max(change) <= said + 5e-4, round(float(max(change)), 4)


# ----------------------------------------------------------------------------- home check counts them


def shelf_card(file, daily, key="IDEA-900.ls", problem=""):
    item = SimpleNamespace(
        key=key, kind="screen", futures=False, saved=file, daily=daily, again=None
    )
    return SimpleNamespace(
        card=key.partition(".")[0],
        short="x",
        note="",
        problem=problem,
        items=[] if problem else [item],
    )


def test_home_check_counts_the_books_at_the_close_and_fails_one_that_is_not(tmp_path):
    from alpha_research.research_pack.home import cli

    file = saved_run(tmp_path) / "portfolio_signal.parquet"
    got = at_close.mark_file(file)
    cover = SimpleNamespace(
        kind="screen",
        daily=got.daily,
        path=str(file.relative_to(tmp_path)),
        problem="",
    )
    assert cli._close_count(
        [shelf_card(file, got.daily)], {"IDEA-900": cover}, tmp_path
    ) == (1, [], [])

    # the same book as the run booked it, from one open to the next, beside others: refused by name
    marked, _, bad = cli._close_count(
        [shelf_card(file, got.at_open)],
        {"IDEA-900": SimpleNamespace(**{**vars(cover), "daily": got.at_open})},
        tmp_path,
    )
    assert marked == 0 and len(bad) == 2
    assert bad[0].startswith("IDEA-900.ls:") and bad[1].startswith("IDEA-900:")

    # a book that cannot be marked is shown nowhere: counted, and not a failure
    gone = shelf_card(file, None, key="IDEA-901", problem=f"{at_close.NOT_MARKED}：缺价格")
    assert cli._close_count([gone], {}, tmp_path) == (0, ["IDEA-901"], [])


def test_home_check_says_when_it_cannot_count(tmp_path, monkeypatch, capsys):
    from alpha_research.research_pack.home import cli

    monkeypatch.setattr("core.paths.shared_path", lambda *x: tmp_path.joinpath(*x))
    assert cli._close_problems(tmp_path) == []
    assert "not counted" in capsys.readouterr().out
