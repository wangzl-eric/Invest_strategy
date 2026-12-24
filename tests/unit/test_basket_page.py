"""The 策略篮子 tab (G278): what stands on the shelf, what the page says, and the one write the home server takes.

Every series here is made up: random numbers with a chosen Sharpe ratio, no market data and no saved run.
"""

import gzip
import json
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import replace
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.backtests.strategies.manifest import StrategyManifest
from alpha_research.portfolio import basket as bk
from alpha_research.research_pack.home import (
    basket,
    curves,
    friends,
    page,
    pipeline,
    server,
    state,
)
from alpha_research.research_pack.home import words as word_list
from alpha_research.research_pack.home.gitsrc import SGT
from knowledge.shared import book_chart
from tests.unit import test_research_home as pages
from tests.unit.test_futures_research_only import _payload

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 23, 10, 0, tzinfo=SGT)
DAYS = pd.bdate_range("2013-01-01", "2019-12-31")
BILL = 0.0002  # a day: 5.04% a year
POOL, LONG, SHORT = "M-900", "IDEA-902.long", "IDEA-902.ls"
TRADED = "IDEA-902 只做多"  # the name of LONG


def made_up(seed: int, sharpe: float, vol: float, days=DAYS) -> pd.Series:
    """Random daily returns whose Sharpe ratio and volatility are exactly the ones asked for."""
    x = np.random.default_rng(seed).normal(size=len(days))
    x = (x - x.mean()) / x.std(ddof=1)
    return pd.Series((x + sharpe / np.sqrt(252)) * vol / np.sqrt(252), index=days)


MARKET = made_up(1, 0.5, 0.17)  # above cash
FIXED = made_up(2, 0.6, 0.06) + 0.1 * MARKET  # the pool's one member, above cash
FIXED.iloc[0] = -BILL  # a review's first value is its start: no return that day
HELD = FIXED.iloc[1:]  # so its series begins the day after
FIRST = f"{HELD.index[0]:%Y-%m-%d}"  # and with it every comparison
TOP = made_up(3, 0.4, 0.15) + 0.5 * MARKET
BOTH = made_up(4, 0.3, 0.08)
BASE = made_up(5, 0.4, 0.09) + 0.3 * MARKET


def write(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path)


def screen(data, signal_id, asset_class="etf", **books):
    """A screen's saved files: every book's ``net`` is already above cash."""
    folder = data / "signal_runs" / signal_id / "h1"
    for name, net in {**books, "equal_weight": MARKET}.items():
        frame = pd.DataFrame({"gross": net, "net": net, "turnover": 0.0})
        write(frame, folder / f"stages/05_portfolio/portfolio_{name}.parquet")
    none = pd.DataFrame({"rf": 0.0}, index=DAYS)  # its labels came above cash
    write(none, folder / "stages/04_eval/risk_free_daily.parquet")
    told = {"asset_class": asset_class, "scope": "cross_sectional"}
    (folder / "signal_eval.json").write_text(json.dumps(told))
    return {
        "signal_id": signal_id,
        "spec_hash": "h1",
        "run": f"{signal_id}@h1",
        "at": NOW,
        "verdict": "PASS",
    }


def screened(data, signal_id, scope="cross_sectional", a_year=360):
    """A screen's saved files as the screen's own functions make them from made-up prices and scores, the bill rate taken
    off at 1 / ``a_year`` a session. Gives the run, its books as saved, and the same books with all of the rate off.
    """
    from alpha_research.signals import evaluate as ev

    draw = np.random.default_rng(11)
    names = [f"E{i}" for i in range(6)]
    label = pd.DataFrame(draw.normal(4e-4, 0.01, (len(DAYS), 6)), DAYS, names)
    scores = pd.DataFrame(draw.normal(size=label.shape), DAYS, names)
    rate = pd.DataFrame({"DTB3": np.linspace(1.0, 5.0, len(DAYS))}, index=DAYS)
    run = screen(data, signal_id)
    folder = data / "signal_runs" / signal_id / "h1"
    stages = folder / "stages"
    write(rate, stages / "01_data/fred.value.parquet")
    write(scores, stages / "03_scores/scores.parquet")
    write(label, stages / "04_eval/open_to_open.parquet")
    taken = rate["DTB3"] / 100 / a_year
    write(taken.to_frame("rf"), stages / "04_eval/risk_free_daily.parquet")
    told = {
        "scope": scope,
        "kind": "continuous",
        "rebalance_days": 5,
        "no_trade_band": {"fraction_of_equal_slot": 0.25},
    }
    (folder / "signal_eval.json").write_text(json.dumps(told))
    saved, whole = {}, {}
    for form, (name, held), free in (
        ("long", ev.long_only_book(scores, scope, 6), False),
        ("ls", ("signal", ev.positions(scores, scope)), scope == "cross_sectional"),
    ):
        book, full = (
            ev.portfolio_returns(
                held,
                label,
                rf,
                rebalance_days=5,
                cost_bps=5.0,
                self_financing=free,
                band=ev.band_width(label, 0.25),
            )
            for rf in (taken, rate["DTB3"] / 100 / 252)
        )
        write(book, stages / f"05_portfolio/portfolio_{name}.parquet")
        saved[form], whole[form] = book["net"], full["net"]
    return run, saved, whole


def condition(data, signal_id, gated, short=False):
    """A condition test's saved files: total returns, its own bill rate, and the weights behind them."""
    folder = data / "signal_runs" / signal_id / "h1"
    for name, daily in (("gated", gated), ("ungated", gated)):
        frame = (daily + BILL).to_frame("value")
        write(frame, folder / f"stages/05_portfolio/returns_{name}.parquet")
    bills = pd.DataFrame({"DTB3": BILL * 25200}, index=DAYS)
    write(bills, folder / "stages/01_data/fred.value.parquet")
    weights = pd.DataFrame({"AAA": -0.2 if short else 0.2, "BBB": 0.5}, index=DAYS)
    write(weights, folder / "stages/03_scores/weights_gated.parquet")
    (folder / "condition_eval.json").write_text("{}")
    return {
        "signal_id": signal_id,
        "spec_hash": "h1",
        "run": f"{signal_id}@h1",
        "at": NOW,
        "verdict": "FAIL",
    }


def review(data, run, daily):
    """A review's saved files: the account's value, so a total return."""
    folder = data / "backtest_runs" / run
    value = 100_000 * (1 + daily + BILL).cumprod()
    write(
        pd.DataFrame({"date": DAYS, "portfolio_value": value.to_numpy()}),
        folder / "equity_curve.parquet",
    )
    write(pd.DataFrame({"date": DAYS, "AAA": 0.3}), folder / "weights.parquet")
    (folder / "metrics.json").write_text(json.dumps({"sharpe_ratio": 0.6}))
    return {"run": run, "at": NOW, "verdict": "REVISE"}


def replayed(data, run, capital=50_000.0, **books):
    """A run's saved replay, as ``research_pack/native.py`` writes it: what a small account earned a day, the interest on its
    idle money included."""
    folder = data / run / "stages/05b_native"
    for book, net in books.items():
        write(net.to_frame("net"), folder / f"native_returns_{book}.parquet")
    told = {book: {"capital": capital} for book in books}
    (folder / "native.json").write_text(json.dumps(told))


def replay_file(data, run, **more):
    """What a formal review of today saves beside its book, as ``review/replay.py`` writes it: the book is the replay."""
    told = json.dumps({"design_capital": 100_000.0, **more})
    (data / "backtest_runs" / run / "replay.json").write_text(told)


def lake(root):
    write(pd.DataFrame({"date": DAYS, "value": BILL * 25200}), root / curves.LAKE_BILLS)
    spy = pd.DataFrame({"session_date": DAYS, "ret_total": (MARKET + BILL).to_numpy()})
    write(spy, root / basket.SPY)


def row(card, title, outcome):
    r = pipeline.Row(card, "slug", "", "")
    r.zh, r.outcome = title, outcome
    return r


def member(strategy_id, state, run):
    """An entry of the strategy pool, as ``records.read`` gives it."""
    return {
        "strategy_id": strategy_id,
        "state": state,
        "run": run,
        "verdict": "REVISE",
        "at": NOW,
    }


class FakeHome:
    """What the desk needs of a home: the view, and a committed file of main."""

    def __init__(self, v):
        self.v = v

    def view(self):
        return self.v

    def _blob(self, repo, path):
        if path != basket.BASE[2].split("#")[0]:
            return b""
        frame = pd.DataFrame({"none": BASE + BILL, "cash": BILL}, index=DAYS)
        return gzip.compress(frame.to_csv().encode())


@pytest.fixture
def world(tmp_path, monkeypatch):
    """One of everything: a pool member, a passed card, one that failed, one still open, a sandbox curve, a retired one."""
    monkeypatch.delenv("RESEARCH_BASKETS_FILE", raising=False)
    data = tmp_path / "data"
    lake(tmp_path)
    reader = curves.Reader(data)
    covers = {
        "IDEA-901": reader.review_run(review(data, "run1", FIXED), "IDEA-901"),
        "IDEA-902": reader.signal_run(
            screen(data, "sig_902", signal=BOTH, top_25=TOP), "IDEA-902"
        ),
        "IDEA-903": reader.signal_run(
            condition(data, "cond_903", made_up(6, 0.2, 0.1)), "IDEA-903"
        ),
        "IDEA-904": reader.signal_run(
            screen(data, "sig_904", "futures", signal=made_up(7, 0.1, 0.1)), "IDEA-904"
        ),
        "IDEA-905": reader.signal_run(
            screen(data, "sig_905", signal=made_up(8, 3.0, 0.1)), "IDEA-905"
        ),
    }
    covers["IDEA-901"].model = POOL
    covers["IDEA-901"].model_name = "示例旧账：假数据（测试用）"
    covers["IDEA-905"].sandbox = True
    v = SimpleNamespace(
        now=NOW,
        repo=SimpleNamespace(sha="abc123def4567890", files={}),
        rows=[
            row("IDEA-901", "池子里的那一条", "fail"),
            row("IDEA-902", "通过的那一条", "pass"),
            row("IDEA-903", "没通过的那一条", "fail"),
            row("IDEA-904", "", ""),
            row("IDEA-905", "只在训练年份里的", ""),
        ],
        covers=covers,
        covers_problem="",
        ledger=[{"at": NOW}],
        pool=[
            member("book_v1", "candidate", "run1"),
            member("gone_v1", "retired", "run9"),
        ],
        picks={},
    )
    home = FakeHome(v)
    app = server.App(home, data, tmp_path / "reports")
    return SimpleNamespace(
        v=v, home=home, app=app, desk=app.basket, data=data, root=tmp_path
    )


def seen(html: str) -> str:
    """What a reader sees: no tags, no scripts."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def ticked(html: str):
    return re.findall(r'name="s" value="([^"]+)" checked', html)


def ask(world, query="") -> str:
    status, kind, body = world.app.get("/basket" + (f"?{query}" if query else ""))
    assert status == 200 and kind.startswith("text/html")
    return body.decode()


def send(world, what, keys, method="equal_vol"):
    body = json.dumps({"s": keys, "w": method}).encode()
    status, kind, told = world.app.post(f"/basket/{what}", body)
    assert kind.startswith("application/json")
    return status, json.loads(told)


def shelved(world):
    return {(c.tier, c.card): c for c in world.desk.cards(world.v)}


def worked(world, *keys):
    """The result for these strategies beside the pool, as the page works it out."""
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    mkt = basket.market(world.desk.reader)
    return basket.work([by[k] for k in keys], [by[POOL]], None, mkt, "equal_vol")


FOR_COMPARISON = "多空的版本只作比较；真要放进去的是只做多的那一版"


# ---------------------------------------------------------------- the shelf
def test_the_shelf_stands_in_four_tiers_and_takes_the_outcome_from_the_home_page(world):
    cards = world.desk.cards(world.v)
    assert [(c.tier, c.card) for c in cards] == [
        ("pool", "IDEA-901"),  # in the pool, whatever its last test said
        ("pass", "IDEA-902"),
        ("base", ""),
        ("rest", "IDEA-903"),
        ("rest", "IDEA-904"),  # tested, still open; its curve is no sandbox curve
    ]
    pills = [c.pill for c in cards]
    # the home page's own words, so one card never reads two ways
    assert pills[0] == ("pool", page.STATE_ZH["pool"])
    assert pills[1] == ("pick", page.STATE_ZH["pick"])
    assert pills[3] == ("fail", pipeline.OUTCOME_ZH["fail"])
    assert pills[4] == ("open", word_list.RESULT["open"])
    world.v.rows[1].outcome = "fail"  # the word is the row's, this page has none
    assert ("rest", "IDEA-902") in shelved(world)


def test_the_shelf_says_that_a_card_stands_there_by_one_run(world):
    text = seen(ask(world))
    assert "每张卡片只摆它封面上那次运行存下来的账。标了“只在本机看”的不能外传；没标的，也不等于可以外传。" in text


def test_each_book_says_which_saved_book_it_is_and_whether_it_can_be_held(world):
    on = shelved(world)
    told = {
        i.key: (i.name, i.what, i.clock, i.held) for c in on.values() for i in c.items
    }
    assert told == {
        POOL: (f"{POOL} 示例旧账", "总评审的账，只做多", "close", True),
        LONG: ("IDEA-902 只做多", "只做多，排在最前的 25 只", "open", True),
        SHORT: ("IDEA-902 多空", "多空", "open", False),
        "M-020": ("M-020 风险平价核心", "研究里存下来的账，只做多", "close", True),
        "IDEA-903": ("IDEA-903", "加了门控的账，只做多", "close", True),
        "IDEA-904.ls": ("IDEA-904 多空", "多空，期货", "open", True),
    }
    # the form that can be held stands first, and is the one ticked for a passed card
    assert [i.key for i in on["pass", "IDEA-902"].items] == [LONG, SHORT]


@pytest.mark.parametrize(
    "verdict, said",
    [
        ("PASS", ""),
        ("RESEARCH_ONLY", "总评审达标，但只供研究，还不能上模拟盘"),
        ("KILL", "总评审的结论是放弃"),
        ("NON_TRADABLE", "总评审的结论是不能交易"),
        *((x, "总评审还没达标") for x in ("PROVISIONAL", "FORCED", "REVISE", "")),
    ],
)
def test_what_a_formal_review_came_to_is_said_once_a_page(world, verdict, said):
    """By the ledger's verdict, on the card's line of the shelf. A member of the pool stays 在策略池, and its line begins with
    how far it has come. No other place on the page says it a second time: the old book of the pool read 评审还没达标 on its
    line, beside its tick box, in the result and in a table."""
    world.v.pool[0]["verdict"] = world.v.covers["IDEA-901"].verdict = verdict
    line = shelved(world)["pool", "IDEA-901"]
    assert line.pill == ("pool", page.STATE_ZH["pool"])
    assert line.stage == "候选" + (f"，{said}" if said else "")
    # the card's own page says the same of it, and why (G287)
    if said == basket.NOT_CLEARED:
        assert said in pipeline.pass_note([{"state": "candidate", "verdict": verdict}])
    assert line.items[0].what == "总评审的账，只做多"
    text = seen(ask(world, f"go=1&s={POOL}&s={LONG}"))
    assert f" 已在策略池 池子里的那一条 {line.stage} " in text
    assert text.count(f" {line.stage} ") == 1
    assert len(re.findall("总评审(达|还|的结论)", text)) == bool(said)
    assert f"池子里现在有：{POOL} 示例旧账 门槛 = " in text
    # out of the pool, ticked, so that it stands in the result and in the tables too
    world.v.pool.clear()
    line = shelved(world)["rest", "IDEA-901"]
    assert (line.stage, line.items[0].what) == (said, "总评审的账，只做多")
    text = seen(ask(world, f"go=1&all=1&s=IDEA-901&s={LONG}"))
    assert " IDEA-901 总评审的账，只做多 " in text  # table 3
    assert len(re.findall("总评审(达|还|的结论)", text)) == bool(said) and said in text


@pytest.mark.parametrize("weight, form", [(0.3, "只做多"), (-0.3, "多空")])
def test_a_reviewed_book_of_futures_takes_margin_and_may_be_short(world, weight, form):
    """A formal review saves which roots its book trades. It is a total return like every review, so all of the bill rate
    comes off; but more of it takes margin, no loan, and what ETFs cannot do, sell short, it can.
    """
    run = world.data / "backtest_runs/run1"
    write(pd.DataFrame({"date": DAYS, "AAA": weight}), run / "weights.parquet")

    def told(**kind):
        manifest = StrategyManifest.model_validate(_payload(**kind))
        (run / "manifest_snapshot.yaml").write_text(manifest.to_yaml(), "utf-8")
        (book,) = shelved(world)["pool", "IDEA-901"].items
        assert np.allclose(book.daily.to_numpy(), HELD.to_numpy(), atol=1e-9)
        r = worked(world, POOL)
        assert r.held.times.sum() > 1  # it moves less than 10% a year
        assert "带着账户里现金的利息，期货的也一样" in seen(basket._method_notes(r))
        return book, seen(basket._weights(r))

    book, text = told(futures_roots=["ES", "CL"], research_only=True)
    assert (book.what, book.held) == (f"总评审的账，{form}，期货", True)
    assert f"{POOL} 示例旧账 不占本金：放大要的是更多的保证金，不是借钱" in text
    assert "要借钱；" not in text and not book.funded
    book, text = told(universe=["SPY", "TLT"])  # the same numbers, held in ETFs
    assert (book.what, book.held) == (f"总评审的账，{form}", weight > 0)
    assert "超过 1 倍，要借钱；" in text and "保证金" not in text and book.funded


def test_a_book_that_sold_short_or_lost_its_weights_is_for_comparison_only(world):
    """ETFs are held long only (DX163), and nobody can hold what was not saved."""
    run = condition(world.data, "cond_906", made_up(9, 0.1, 0.1), short=True)
    reader = curves.Reader(world.data)

    def told():
        cover = reader.signal_run(run, "IDEA-906")
        (book,) = basket.saved_books(cover, reader, "k", "n", "pass")
        r = basket.work([book], [], None, None, "equal_vol")
        return book.what, book.held, seen(basket._summary(r, 1, ""))

    what, held, text = told()
    assert (what, held) == ("加了门控的账，多空", False)
    assert " n：多空的版本只作比较，因为 ETF 只能做多。" in text
    weights = "signal_runs/cond_906/h1/stages/03_scores/weights_gated.parquet"
    (world.data / weights).unlink()
    what, held, text = told()
    assert (what, held) == ("加了门控的账，持仓没存下来", False)
    assert " n：持仓没存下来，看不出做没做空，只作比较。" in text and "多空" not in text


def test_a_run_recorded_late_says_that_only_its_returns_are_there(world):
    """The registry names a file of daily returns for it, no positions: its line claims neither long only nor short."""
    reader = curves.Reader(world.data)
    c = curves.Cover("IDEA-909", "late:T1", "late", "t", "2026-12-15", "TESTED")
    assert basket.saved_books(c, reader, "k", "n", "rest") == []  # no curve
    c.daily = TOP
    assert basket.saved_books(c, reader, "k", "n", "rest") == []  # no bill rate
    c.cash = pd.Series(BILL, index=TOP.index)
    (book,) = basket.saved_books(c, reader, "k", "n", "rest")
    assert (book.what, book.held) == ("研究里存下来的账，只有每日收益", True)
    assert np.allclose(book.daily, TOP - BILL, rtol=0, atol=1e-15)
    c.cash, c.above_cash = None, True  # marked :excess in the registry
    (book,) = basket.saved_books(c, reader, "k", "n", "rest")
    assert book.daily.equals(TOP)


def test_every_series_is_the_return_above_cash(world):
    """A screen's book is saved above cash; a review and a condition test save total returns, the bill rate comes off."""
    got = {i.key: i.daily for c in world.desk.cards(world.v) for i in c.items}
    pd.testing.assert_series_equal(got[LONG], TOP, check_names=False, check_freq=False)
    for key, true in ((POOL, HELD), ("M-020", BASE)):
        assert np.allclose(got[key].to_numpy(), true.to_numpy(), atol=1e-9), key
    assert np.allclose(
        basket.market(curves.Reader(world.data)).to_numpy(), MARKET.to_numpy()
    )


def test_a_book_starts_on_the_first_day_it_holds_something(world):
    """A screen saves the months in which its scores are not there yet. They are no part of the strategy: left in, they
    make it look calmer than it is and set it beside years of the pool it never lived through. Its cover starts there too.
    """
    late = TOP.copy()
    late[:"2014-06-30"] = 0.0
    calm = BOTH.copy()
    calm[
        "2016-01-01":"2016-03-31"
    ] = 0.0  # out of the market later on: that is the strategy
    reader = curves.Reader(world.data)
    run = screen(world.data, "sig_908", top_25=late, signal=calm)
    cover = reader.signal_run(run, "IDEA-902")
    long, short = basket.saved_books(cover, reader, "IDEA-902", "IDEA-902", "pass")
    pd.testing.assert_series_equal(
        long.daily, TOP["2014-07-01":], check_names=False, check_freq=False
    )
    assert len(short.daily) == len(DAYS)
    world.v.covers["IDEA-902"] = cover
    text = seen(ask(world, f"go=1&s={POOL}&s={LONG}"))
    assert "2014-07-01 到 2019-12-31，共 66 个月" in text
    assert "每本账从第一次有持仓的那天算起，前面空着的日子不算。" in text


@pytest.mark.parametrize("scope", ["cross_sectional", "time_series"])
def test_a_screen_gives_up_the_whole_bill_rate(world, scope):
    """A screen takes 1/360 of the year's rate off a session, 70% over a year; beside a review it owes the rest. A book
    that is long as much as it is short borrows nothing, so it owes nothing."""
    reader = curves.Reader(world.data)
    owes = {"long"} if scope == "cross_sectional" else {"long", "ls"}
    for a_year in (360, 252):  # a screen that took all of it off owes nothing more
        run, saved, whole = screened(world.data, f"sig_{a_year}", scope, a_year)
        cover = reader.signal_run(run, "IDEA-907")
        books = basket.saved_books(cover, reader, "k", "n", "rest")
        assert [i.key for i in books] == ["k.long", "k.ls"]
        for i in books:
            form = i.key[2:]
            assert np.allclose(i.daily, whole[form], atol=1e-15) and not i.unpaid
            assert i.funded == (form in owes)
            paid = saved[form].mean() - i.daily.mean() > 1e-7
            assert paid == (form in owes and a_year == 360), (form, a_year)


@pytest.mark.parametrize("broken", ["gone", "other book"])
def test_a_screen_whose_missing_bills_cannot_be_told_says_so(world, broken):
    run, saved, _ = screened(world.data, "sig_907")
    stages = world.data / "signal_runs/sig_907/h1/stages"
    (file,) = (stages / "05_portfolio").glob("portfolio_top_*.parquet")
    if broken == "gone":
        (stages / "03_scores/scores.parquet").unlink()
    else:  # what the saved scores give is not the book that was saved
        write(pd.read_parquet(file) * 1.01, file)
    reader = curves.Reader(world.data)
    world.v.covers["IDEA-902"] = reader.signal_run(run, "IDEA-902")
    book = shelved(world)["pass", "IDEA-902"].items[0]
    assert book.key == LONG and book.unpaid
    assert np.allclose(book.daily, saved["long"] * (1 if broken == "gone" else 1.01))
    said = "IDEA-902 只做多：检验时只扣了七成的国库券利率，剩下的三成补不上"
    assert said in seen(ask(world))
    assert said not in seen(ask(world, f"go=1&s={POOL}&s=M-020"))


def test_a_member_of_the_pool_is_read_by_its_own_run(world):
    """A card's cover is one run. Two members of the pool can name one card, and one review can name two cards."""
    reader = curves.Reader(world.data)
    run = review(world.data, "run2", made_up(21, 0.9, 0.08))
    review(world.data, "run3", made_up(22, 0.4, 0.08))
    world.v.pool.append(member("second_v1", "paper", "run2"))
    world.v.pool.append(member("third_v1", "candidate", "run3"))  # it names no card
    world.v.pool[-1]["verdict"] = "PASS"
    for card in ("IDEA-901", "IDEA-903"):
        world.v.covers[card] = reader.review_run(run, card)
    registry = [{"id": POOL, "name": "示例旧账：假数据（测试用）", "run": "run1"}]
    world.v.repo.files = {
        basket.threads.MODELS: yaml.safe_dump(registry),
        "alpha_research/research/pool/book_v1/manifest.yaml": "idea_ids: [IDEA-901]",
    }
    cards = world.desk.cards(world.v)
    pool = {i.key: i for c in cards for i in c.items if i.tier == "pool"}
    assert set(pool) == {POOL, "second_v1", "third_v1"}
    assert (pool[POOL].name, pool[POOL].title) == (f"{POOL} 示例旧账", "池子里的那一条")
    assert np.allclose(pool[POOL].daily.to_numpy(), HELD.to_numpy(), atol=1e-9)
    # the review of the second member is also the cover of IDEA-903: it stands on the shelf once
    assert "IDEA-903" not in {c.card for c in cards}
    html = ask(world)
    assert '<span class="rh-id">third_v1</span>' in html  # its own name heads the line
    text = seen(html)
    inside = text.split("池子里现在有：")[1].split(" 门槛 = ")[0].split("、")
    assert sorted(inside) == [f"{POOL} 示例旧账", "second_v1", "third_v1"]
    stages = {i.key: c.stage for c in cards for i in c.items if i.tier == "pool"}
    assert stages == {  # each by its own run and its own verdict
        POOL: "候选，总评审还没达标",
        "second_v1": "模拟盘，总评审还没达标",
        "third_v1": "候选",
    }
    assert "账本里没有它的运行" not in text


def test_the_base_book_in_the_pool_stands_once(world):
    cover = world.v.covers["IDEA-901"]
    cover.model, cover.model_name = basket.BASE[:2]
    asked = f"go=1&s={basket.BASE[0]}&s={LONG}"
    on = [
        c.tier for c in world.desk.cards(world.v) for i in c.items if i.key == "M-020"
    ]
    assert on == ["pool"]
    assert "改和现有底仓" not in seen(ask(world, asked))  # the pool is that book
    review(world.data, "run2", made_up(21, 0.9, 0.08))
    world.v.pool.append(member("second_v1", "paper", "run2"))
    assert "改和现有底仓" in seen(ask(world, asked))  # one of two: it is a question again


def test_a_run_whose_files_are_gone_says_so_and_cannot_be_ticked(world):
    world.v.covers["IDEA-902"] = curves.Reader(world.data).signal_run(
        {**screen(world.data, "sig_902", signal=BOTH), "spec_hash": "h7"}, "IDEA-902"
    )
    world.v.pool.append(member("lost_v1", "paper", "run7"))
    on = shelved(world)
    assert on["pass", "IDEA-902"].problem.startswith(curves.MISSING)
    assert not on["pass", "IDEA-902"].items
    assert on["pool", ""].problem.startswith(curves.MISSING)
    world.v.pool[-1]["run"] = ""  # an entry that names no run at all
    assert shelved(world)["pool", ""].problem == "账本里没有它的运行"
    text = seen(ask(world))
    assert curves.MISSING in text and "账本里没有它的运行" in text
    assert "池子里还有 lost_v1，读不出它的曲线，没有算进池子。" in text


def test_a_computer_without_the_lake_still_opens_the_page(world):
    """CI has no data: no bill rate, so nothing that needs one; no SPY, so its cells are empty."""
    shutil.rmtree(world.root / "data_lake")
    world.v.covers["IDEA-901"] = curves.Reader(world.data).review_run(
        {"run": "run1", "at": NOW, "verdict": "REVISE"}, "IDEA-901"
    )
    text = seen(ask(world))
    assert "没有国库券利率，算不出超过现金的收益" in text
    assert "读不到标普 500 的数据" in text
    assert "没有现有池子可以比：池子是空的" in text
    shutil.rmtree(world.data)
    world.v.covers, world.v.pool, world.v.repo.sha = {}, [], "other"
    world.home._blob = None
    empty = server.App(
        SimpleNamespace(view=world.home.view, _blob=lambda r, p: b""),
        world.data,
        world.root / "reports",
    )
    status, _, body = empty.get("/basket")
    assert status == 200 and "存下来的每日收益读不到" in seen(body.decode())


# ---------------------------------------------------------------- the page
def test_a_damaged_file_costs_only_what_was_in_it(world):
    (world.root / basket.SPY).write_bytes(b"half a file")
    book = "signal_runs/sig_902/h1/stages/05_portfolio/portfolio_top_25.parquet"
    (world.data / book).write_bytes(b"half a file")
    text = seen(ask(world))
    assert "读不到标普 500 的数据，和它有关的几格是空的" in text
    assert "读不出来：" in text and "篮子就是现有池子" in text


def test_a_shelf_that_is_not_whole_says_why(world):
    assert "这里不全" not in seen(ask(world))
    world.v.covers_problem = "读不到保存的运行：<b>"
    assert "这里不全：读不到保存的运行：&lt;b&gt;。" in ask(world)
    world.v.covers_problem, world.v.ledger = "", []
    world.v.covers, world.v.pool = {}, []
    assert "这里不全：账本读不到，或者里面是空的。" in seen(ask(world))


def test_the_first_open_ticks_the_pool_and_what_passed(world):
    html = ask(world)
    assert ticked(html) == [POOL, LONG]
    text = seen(html)
    assert text.count("样本内") >= 4 and f"{FIRST} 到 2019-12-31，共 84 个月" in text
    assert "同样波动（默认）" in text
    assert f"样本内 · {FIRST} 到 2019-12-31 · 每条都和整个池子比" in text
    assert "纸面 池子 放一小份 按所选办法放 它自己" in seen(html.replace("<wbr>", ""))
    # what the hurdle is stands once, before the first card
    what = "门槛 = 它和池子的相关 × 池子的夏普。"
    assert text.count(what) == 1 and text.index(what) < text.index("按纸面：")
    # the switch starts off: what did not pass is in the page, and not shown
    assert 'id="rh-bkall" name="all" value="1">' in html
    assert ".rh-sbx:not(:checked) ~ .rh-bkt-rest { display: none; }" in html


def test_the_menu_says_what_each_way_does_and_that_none_beat_the_default(world):
    html = ask(world)
    found = re.findall(r'<option value="(\w+)" data-how="([^"]+)"[^>]*>([^<]+)<', html)
    assert [zh for _, _, zh in found] == [
        "同样波动（默认）",
        "每个策略贡献一样多的风险",
        "最分散",
        "等本金",
    ]
    hows = {key: how for key, how, _ in found}
    assert hows["most_diversified"] == "哪几个最不同步，就多放哪几个；不看谁赚得多。"
    assert f'id="rh-bkhow">{hows["equal_vol"]}</p>' in html
    assert "试过的办法里，没有一个在样本外稳定地好过同样波动。" in seen(html)
    assert bk.WEIGHTINGS[bk.DEFAULT].zh in basket.TRIED


def test_a_cards_own_page_opens_the_basket_with_that_card_and_the_pool(world):
    """``?card=`` is the link 放进篮子看 on a passed card's page: no other passed card comes along."""
    next(r for r in world.v.rows if r.id == "IDEA-904").outcome = "pass"
    other = shelved(world)["pass", "IDEA-904"].items[0].key
    assert ticked(ask(world)) == [POOL, LONG, other]
    assert ticked(ask(world, "card=IDEA-902")) == [POOL, LONG]
    assert ticked(ask(world, "card=IDEA-904")) == [POOL, other]
    assert ticked(ask(world, "card=IDEA-901")) == [POOL]
    for card in (
        "IDEA-903",
        "IDEA-999",
    ):  # not on offer, not there: named, never silent
        html = ask(world, f"card={card}")
        assert ticked(html) == [POOL] and f"没有算进来：{card}（" in seen(html)


def test_an_address_opens_the_basket_it_names(world):
    html = ask(world, f"go=1&w=most_diversified&s={SHORT}&s={POOL}")
    assert sorted(ticked(html)) == sorted([POOL, SHORT])
    assert re.search(r'value="most_diversified"[^>]* selected', html)
    assert f"IDEA-902 多空，{FOR_COMPARISON}。" in seen(html)
    assert "勾一条或几条策略，马上算出放在一起的结果" in seen(ask(world, "go=1"))


def test_a_long_short_book_is_told_once_what_it_is_for(world):
    """By the bold line when that says it; under it when the bold line says something else. Never both."""
    r = worked(world, POOL, SHORT)
    assert basket._answer(*r.added[0]) == FOR_COMPARISON
    assert seen(basket._summary(r, 1, "")).count("多空的版本只作比较") == 1
    ((new, a, _),) = r.added
    r.added = [(new, replace(a, gap=-0.2), None)]
    text = seen(basket._summary(r, 1, ""))
    assert "值不值得加进池子：IDEA-902 多空，不值得加。" in text
    assert f" IDEA-902 多空：{FOR_COMPARISON}。" in text
    # nothing on the page is a number of our decisions or a name from the code
    html = seen(ask(world, f"go=1&all=1&s={POOL}&s={SHORT}&s={LONG}&s=IDEA-903"))
    assert not re.search(r"DX\d|n_trials|没通过或还没检验[，。]", html)


def test_what_did_not_pass_counts_only_with_the_switch_on(world):
    """Said by the word of the card's own pill: one failed, the other is still open."""
    keys = f"s={POOL}&s=IDEA-903&s=IDEA-904.ls"
    off = seen(ask(world, f"go=1&{keys}"))
    switch = "要先打开挑策略下面的开关"
    assert f"没有算进来：IDEA-903（卡片没通过，{switch}）；IDEA-904 多空（卡片还没检验，{switch}）。" in off
    on = ask(world, f"go=1&all=1&{keys}")
    assert sorted(ticked(on)) == ["IDEA-903", "IDEA-904.ls", POOL]
    text = seen(on)
    assert "卡片没通过" in text and "卡片还没检验" in text


@pytest.mark.parametrize(
    "key, name, how",
    [("IDEA-903", "IDEA-903", "卡片没通过"), ("IDEA-904.ls", "IDEA-904 多空", "卡片还没检验")],
)
def test_how_a_card_stands_is_said_once_above_the_table(world, key, name, how):
    """By the first line, or by a line of its own where the first line says something else, or nothing."""
    r = worked(world, POOL, key)
    ((new, a, _),) = r.added
    for gap, first, beside in (
        (0.2, f"{name}，{how}，先不能加（过了门槛也不算）。", 0),
        (-0.2, f"{name}，不值得加。", 1),
    ):
        r.added = [(new, replace(a, gap=gap), None)]
        text = seen(basket._summary(r, 1, ""))
        assert f"值不值得加进池子：{first}" in text
        assert text.count(how) == 1
        assert text.count(f" {name}：{how}，只供比较。 ") == beside
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    alone = basket.work([by[key]], [], None, None, "equal_vol")  # no pool, no answer
    assert f" {name}：{how}，只供比较。 " in seen(basket._summary(alone, 1, ""))
    # what cannot be held is told so in words of its own: that it is for comparison only stands there once
    short = replace(new, held=False)
    for gap in (0.2, -0.2):
        r = replace(
            r, chosen=[by[POOL], short], added=[(short, replace(a, gap=gap), None)]
        )
        text = seen(basket._summary(r, 1, ""))
        assert f" {name}：{how}。 " in text and text.count(how) == 1
        assert text.count("只作比较") == 1 and "只供比较" not in text


def test_a_card_that_became_a_candidate_says_where_its_book_is_now(world):
    """Its review's book has another key, so a basket kept before finds nothing under the old one: the page says why, and
    where to tick it, and nothing about the switch."""
    world.v.covers["IDEA-902"] = curves.Reader(world.data).review_run(
        review(world.data, "run2", TOP), "IDEA-902"
    )
    world.v.pool.append({"strategy_id": "new_v1", "state": "candidate", "run": "run2"})
    text = seen(ask(world, f"go=1&s={POOL}&s={LONG}&s=gone_v1"))
    assert "没有算进来：IDEA-902 只做多（现在用的是另一本账，请在“池子里的”里重新勾）；gone_v1（不在货架上）。" in text


def test_a_word_from_the_address_is_shown_as_text_never_run(world):
    html = ask(world, "go=1&w=%3Cb%3E&s=%3Cscript%3Ealert(1)%3C/script%3E")
    assert "<script>alert(1)" not in html and "&lt;script&gt;alert(1)" in html
    assert re.search(r'value="equal_vol"[^>]* selected', html)


def test_a_part_is_the_results_alone(world):
    html = ask(world, f"part=1&go=1&s={POOL}&s={LONG}")
    assert "<form" not in html and "<html" not in html and "存下的篮子" in html
    assert html in ask(world, f"go=1&s={POOL}&s={LONG}")


def test_the_page_shows_the_calculations_own_numbers(world):
    """The basket worked out by hand in plain pandas from the saved files, against what the page prints."""
    text = seen(ask(world, f"go=1&s={POOL}&s={SHORT}"))
    ten = lambda x: x * 0.10 / (x.std() * np.sqrt(252))  # noqa: E731
    fixed, free = HELD, BOTH[FIRST:]
    both = (ten(fixed) + ten(free)) / 2
    month = lambda x: (1 + x).groupby(x.index.to_period("M")).prod() - 1  # noqa: E731
    r = month(ten(fixed)).corr(month(ten(free)))
    # one book ends its day at the open, the other at the close: their volatility together comes from the months
    vol = 0.10 * np.sqrt((1 + r) / 2)
    sharpe = both.mean() * 252 / vol
    grown = (1 + both * 0.10 / vol).cumprod()
    deepest = (grown / grown.cummax().clip(lower=1.0) - 1).min()
    assert f"篮子的夏普 {sharpe:.2f}，最大回撤 {100 * deepest:.1f}%" in text
    assert f"每条先调到 10%，合起来剩下的波动 {100 * vol:.1f}%" in text
    own, pool = free.mean() / free.std(), fixed.mean() / fixed.std()
    line = r * pool * np.sqrt(252)
    assert f"它自己的夏普 {own * np.sqrt(252):.2f}，门槛 {line:.2f}" in text


def test_the_pool_table_and_the_pair_table_give_one_correlation(world):
    """A month's compounding depends on the size of the position: both tables take every book at 10% volatility."""
    items = [i for c in world.desk.cards(world.v) for i in c.items]
    by = {i.key: i for i in items}
    mkt = basket.market(world.desk.reader)
    r = basket.work([by[POOL], by[LONG]], [by[POOL]], by["M-020"], mkt, "equal_vol")
    ((new, against, _),) = r.added
    assert new.key == LONG
    for kind in bk.KINDS:
        pair = r.corr[kind].of(by[POOL].name, by[LONG].name)
        assert pair.value == pytest.approx(against.corr[kind].value, abs=1e-12), kind
    assert [i.key for i, _, _ in r.beside] == [POOL, LONG]


@pytest.mark.parametrize("method", ["equal_vol", "equal_money"])
def test_everything_compared_stands_at_ten_percent_by_the_chosen_method(world, method):
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    pool, mkt = [by[POOL], by[LONG]], basket.market(world.desk.reader)
    r = basket.work([*pool, by[SHORT]], pool, None, mkt, method)
    assert np.allclose(r.table["vol"], 0.10) and np.allclose(r.own["vol"], 0.10)
    clocks = {i.name: i.clock for i in pool}
    alone = bk.basket(r.frame[[i.name for i in pool]], method, clocks)
    assert np.allclose(r.lines["pool"], alone.daily)
    assert r.table.at["pool", "sharpe"] == pytest.approx(
        alone.daily.mean() / alone.daily.std() * np.sqrt(252) / alone.vol_times
    )
    label = "每条先调到 10%，合起来剩下的波动"
    if method == "equal_money":  # there each comes in at the size it was saved in
        label = "合起来的波动，调到 10% 之前"
    line = basket._summary(r, 0, "").split(label)[1]
    shown = re.findall(r"[\d.]+%", line)[:2]
    assert shown == [f"{100 * b.vol_before:.1f}%" for b in (r.held, alone)]
    html = basket._weights(r)
    for i in r.chosen:
        cells = seen(html.split(f">{i.name}<")[1].split("</tr>")[0])
        risk, times = r.held.risk[i.name], r.held.times[i.name]
        money = times / r.held.times.sum()  # as the cards of the panel above count it
        assert f" {money:.0%} {risk:.0%} {times:.2f} 倍 " in cells
    over = "、".join(i.name for i, a, _ in r.added if basket._stands(a) > 0)
    assert over and f"过门槛的：{over}。" in seen(basket._worth(r))


def test_the_words_about_a_fall_and_the_trough_go_the_right_way(world):
    r = worked(
        world, POOL, LONG
    )  # the long-only book of this world falls with the market
    bad = r.table["bad"].round(3)
    assert bad["basket"] < bad["pool"]
    assert "大跌的时候篮子不如池子扛跌" in seen(basket._summary(r, 1, ""))
    ((_, a, _),) = r.added
    own, now, little = (f"{100 * x['bad']:.1f}%" for x in (a.own, a.before, a.little))
    fell = f"标普大跌的月份，它平均每月 {own}；只放一小份进去，池子从 {now} 到 {little}，更不扛跌。"
    assert now != little and fell in seen(basket._worth(r))

    def told(now, little):
        bad = [{"bad": x} for x in (-0.02, now, little)]
        months = {"worst": SimpleNamespace(n=9)}
        a = SimpleNamespace(corr=months, both_lost=4.0)
        a.own, a.before, a.little = bad
        return basket._in_the_falls(a, "池子")

    assert "池子从 -0.4% 到 0.1%，更扛跌。" in told(-0.004, 0.001)
    # by the decimal that shows: nobody can see a change here
    assert "只放一小份进去，池子还是 -0.4%。" in told(-0.0041, -0.0044)
    assert told(-0.004, 0.001).endswith("这 9 个月里，它和池子一起亏了 4 个月。")
    r = worked(world, LONG)
    r.lines["basket"], r.lines["pool"] = r.lines["pool"], r.lines["basket"].copy()
    r.table = r.table.rename({"basket": "pool", "pool": "basket"})
    assert "大跌的时候篮子更扛跌" in seen(basket._summary(r, 1, ""))
    dates = pd.to_datetime(["2020-01-31", "2020-02-28", "2020-03-31", "2020-04-30"])
    assert basket._trough(pd.Series([0.0, 0.5, -0.5, 0.1], index=dates)) == "2020-03"


def test_a_pair_that_loses_together_when_the_market_falls_is_counted(world):
    """Counted by hand: the correlation in those months can be negative while both lose."""
    month = lambda x: (1 + x).groupby(x.index.to_period("M")).prod() - 1  # noqa: E731
    down = lambda x: month(x * 0.10 / (x.std() * np.sqrt(252))) < 0  # noqa: E731
    bad = month(MARKET) <= month(MARKET).quantile(0.10)
    both = down(FIXED) & down(TOP)
    n, usual = both[bad].sum(), both[~bad].mean()
    text = seen(basket._together(worked(world, POOL, LONG)))
    assert 0 < n < bad.sum() == 9
    assert f"标普最差的 9 个月里，两条一起亏了 {n} 个月（{n / 9:.0%}）；别的月份是 {usual:.0%}。" in text
    assert text.count(f"一起亏 {n} 个月") == 2  # both ways round, in that one table
    # and with one strategy ticked, where that panel has nothing to pair
    assert f"这 9 个月里，它和池子一起亏了 {n} 个月。" in seen(basket._worth(worked(world, LONG)))
    three = worked(world, POOL, LONG, SHORT)
    lost = three.down[0]
    a, b = max(combinations(three.names, 2), key=lambda p: lost.at[p])
    assert f"最常一起亏的是 {a} 和 {b}，一起亏了 {lost.at[a, b]:.0f} 个月" in seen(
        basket._together(three)
    )


def test_the_most_and_the_least_alike_pair_are_named(world):
    r = worked(world, POOL, LONG, SHORT)
    month = r.corr["month"].values
    pairs = sorted(combinations(r.names, 2), key=lambda p: month.at[p])
    text = seen(basket._together(r))
    for word, (a, b) in (("最不像", pairs[0]), ("最像", pairs[-1])):
        assert f"{word}的是 {a} 和 {b}（{month.at[a, b]:+.2f}，" in text


def test_few_common_years_are_said(world):
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    late = basket.Item("late", "晚的", "假数据", TOP["2017-01-02":], "close")
    r = basket.work([by[POOL], late], [by[POOL]], None, None, "equal_vol")
    assert r.months == 36
    assert "共同的年份只有 36 个月，下面的数都很不准。" in seen(basket._summary(r, 1, ""))
    assert "下面的数都很不准" not in seen(basket._summary(worked(world, POOL), 0, ""))


def test_what_the_days_would_say_is_told_with_its_direction(world):
    """Books of different hours: read by day the Sharpe ratio comes out too high or too low. Of one hour: nothing to say."""
    r = worked(world, POOL, LONG)
    for times, word in ((1.1, "会算高"), (0.9, "会算低")):
        r.held = replace(r.held, vol_times=times)
        off = f"夏普{word} {0.1 * r.table.at['basket', 'sharpe']:.2f}。"
        assert off in seen(basket._method_notes(r))
    r.held = replace(r.held, vol_times=1.002)
    assert "要是按天算，夏普几乎一样。" in seen(basket._method_notes(r))
    assert "按每天算（会偏向 0：有的账按开盘记，有的按收盘记" in seen(basket._together(r))
    near = "改了起点以后是近似，夏普可能差 0.05"  # the chart keeps the whole period's ratio
    assert near in seen(basket._chart(r))
    one = worked(world, LONG, SHORT)  # both from open to open
    text = seen(basket._together(one))
    assert "按每天算" in text and "会偏向 0" not in text
    assert "要是按天算" not in seen(basket._method_notes(one))
    one.times = dict.fromkeys(one.times, 1.0)
    assert near not in seen(basket._chart(one))


def test_nothing_after_the_cutoff_reaches_the_page(world):
    late = pd.bdate_range("2018-01-01", "2026-06-30")

    def item(key, seed):
        return basket.Item(key, key, "假数据", made_up(seed, 0.5, 0.1, late), "close")

    r = basket.work(
        [item("a", 1), item("b", 2)], [item("c", 3)], None, None, "equal_vol"
    )
    assert r.span == ("2018-01-01", "2025-09-30")
    assert r.lines.index[-1] == pd.Timestamp("2025-09-30") == bk.END


def test_a_pool_from_other_years_is_left_out_and_said(world):
    early, late = pd.bdate_range("2005-01-03", "2009-12-31"), DAYS

    def item(key, days):
        return basket.Item(key, key, "假数据", made_up(1, 0.5, 0.1, days), "close")

    new, old = item("新的", late), item("旧的", early)
    r = basket.work([new], [old], None, None, "equal_vol")
    assert r.pool == [] and r.added == [] and "没有和现有池子比" in r.notes[0]
    with pytest.raises(bk.BasketError, match="共同的年份"):
        basket.work([new, old], [old], None, None, "equal_vol")
    with pytest.raises(bk.BasketError, match="最多放 12 条"):
        basket.work([new] * 13, [], None, None, "equal_vol")


def test_a_comparison_over_other_years_says_which(world):
    said = "这里只用两边都有的年份"
    assert said not in seen(ask(world))
    world.desk._base = (world.v.repo.sha, BASE["2015-01-01":])
    pool, base = seen(ask(world)).split("改和现有底仓")
    assert said not in pool  # the pool has all the years
    assert f"{said}：2015-01-01 到 2019-12-31。" in base


def added(own, line, gap_t=0.0, before=0.5, after=0.52, little=0.51):
    """A newcomer beside its hurdle: only its Sharpe ratios are given, every other number shows as a dash."""
    books = [
        defaultdict(lambda: np.nan, sharpe=x) for x in (own, before, little, after)
    ]
    return SimpleNamespace(
        own=books[0],
        before=books[1],
        little=books[2],
        after=books[3],
        line=line,
        gap=own - line,
        t=gap_t,
        money=0.5,
        risk=0.93,
        little_money=0.017,
        little_risk=0.044,
        corr={},
        first="2013-01-01",
        last="2019-12-31",
    )


def said(tier="pass", held=True, method="equal_vol", state="", **numbers):
    """The answer and the reasons, for a strategy whose replay says what its saved book says."""
    item = basket.Item("X", "X", "", BOTH, "open", held, tier, state=state)
    a = added(**numbers)
    return basket._answer(item, a, a), basket._why(item, a, "池子", method)


SMALL = "只放一小份（一成它、九成池子，占 1.7% 的钱、4.4% 的风险）"


def test_the_answer_in_words():
    share = "放进去（占 50% 的钱，93% 的风险）"
    low = {"own": 0.1, "line": 0.2, "gap_t": -0.4}
    answer, why = said(after=0.45, little=0.49, method="equal_money", **low)
    assert answer == "不值得加" and "没到门槛：往现在的池子里放多少，夏普都会变低。" in why
    assert why.endswith(f"都会变低。{SMALL}是 0.49；按“等本金”{share}是 0.45。")
    why = said(after=0.499, little=0.498, **low)[1]
    assert f"都会变低。{SMALL}还是 0.50，差不到 0.01；" in why
    assert why.endswith(f"按“同样波动”{share}是 0.50，两位小数上看不出来。")
    lucky = "过了门槛，但高出的部分可能只是运气，还不能说值得加"
    answer, why = said(own=0.3, line=0.2, gap_t=0.4, after=0.45)
    assert answer == lucky and "反而是 0.45：放多了" in why
    assert said(own=0.9, line=0.2, gap_t=1.9)[0] == lucky  # two is where it ends
    assert said(own=0.9, line=0.2, gap_t=2.1)[0] == "过了门槛，值得加一点"
    answer, why = said(own=0.9, line=0.2, gap_t=2.6, after=0.7)
    assert answer == "过了门槛，值得加一点" and "不太像运气" in why and "到 0.70。" in why
    # the words go by the two decimals the page shows: 0.499 after 0.501 is no loss anyone can see
    why = said(own=0.3, line=0.2, gap_t=0.4, before=0.501, after=0.499)[1]
    assert "还是 0.50。" in why and "反而" not in why
    assert "夏普从 0.50 到 0.51；" in why
    why = said(own=0.3, line=0.2, gap_t=0.4, little=0.503)[1]
    assert f"{SMALL}，池子的夏普还是 0.50；" in why
    # half the money can be nearly all the risk: the sentence gives both, under the weighting that was chosen
    assert f"；按“同样波动”{share}" in why
    why = said(own=0.3, line=0.2, gap_t=0.4, method="equal_money")[1]
    assert f"；按“等本金”{share}" in why
    # however large the margin, what did not pass or cannot be held is never told to go in. It is said of the card: the
    # test of one that is 没通过 may well have cleared (DX186)
    answer, why = said(
        "rest", state=word_list.RESULT["open"], own=0.9, line=0.2, gap_t=2.6
    )
    assert "达标" not in answer
    not_yet = "卡片还没检验，先不能加"
    assert answer == f"{not_yet}（过了门槛也不算）"
    failed = said("rest", state=pipeline.OUTCOME_ZH["fail"], own=0.9, line=0.2)[0]
    assert failed == "卡片没通过，先不能加（过了门槛也不算）"
    assert "（t 2.6，可它是从许多条没通过的里挑出来的，光靠运气也可能有这么高）" in why
    # and it is told so in the same words when luck, or no margin at all, would be the milder thing to say
    small, none = {"own": 0.3, "line": 0.2, "gap_t": 0.4}, {"own": 0.2, "line": 0.2}
    assert (
        said("rest", state=word_list.RESULT["open"], **small)[0]
        == f"{not_yet}（过了门槛也不算）"
    )
    assert said("rest", state=word_list.RESULT["open"], **none)[0] == not_yet
    for numbers in ({"own": 0.9, "line": 0.2, "gap_t": 2.6}, small, none):
        assert said(held=False, **numbers)[0] == "多空的版本只作比较，因为 ETF 只能做多"
        assert said("rest", False, **numbers)[0] == "多空的版本只作比较，因为 ETF 只能做多"
    assert said("rest", False, own=0.1, line=0.2)[0] == "不值得加"
    # below the hurdle, any amount lowers the pool's Sharpe; where the pool itself lost money only a little of it surely does
    why = said(own=-0.3, line=-0.1, gap_t=-0.4, before=-0.2)[1]
    assert "池子自己就没赚到钱，门槛只能当参考" in why
    assert "往现在的池子里放一点点，夏普就会变低" in why and "放多少" not in why
    # one that lost money itself can clear the hurdle by falling less than the pool, or by moving against it
    no = "过了门槛，可是它自己没赚到钱，先不加"
    answer, why = said(own=-0.1, line=-0.9, gap_t=4.9, before=-1.0, after=-0.56)
    assert answer == no and why.endswith("它自己没赚到钱。")
    answer, why = said(own=-0.05, line=-0.2, gap_t=0.6)
    assert answer == no and why.endswith("过门槛只因为它和池子的相关是负的，像花钱买保险。")
    # a method that also moves the pool's own shares can still end higher: that is not the newcomer's doing
    moved = f"按“最分散”{share}是 {{}}，更高，那是池子里原来几条的比例也变了。"
    low = {"own": 0.1, "line": 0.2, "gap_t": -0.4, "method": "most_diversified"}
    assert moved.format("0.49") in said(before=0.47, after=0.49, **low)[1]
    assert said(before=0.47, after=0.44, **low)[1].endswith(f"{share}是 0.44。")
    # a pool that lost money can be lifted by a large part of what lost less; one that lost more never does that
    low = {"line": -0.1, "gap_t": -0.4, "method": "most_diversified", "before": -0.5}
    why = said(own=-0.3, after=-0.35, **low)[1]
    assert "是 -0.35，更高，那是因为池子在亏钱：放进一大份没亏那么多的，平均下来就高一些。" in why
    assert "比例也变了" not in why
    assert moved.format("-0.45") in said(own=-0.9, after=-0.45, **low)[1]
    # in the market's bad months: by the one decimal shown, and true whether the two lost or earned
    words = ("worse", "same", "better")
    assert basket._in_a_fall(-0.0044, -0.0041, words) == "same"
    assert basket._in_a_fall(-0.045, -0.004, words) == "worse"
    assert basket._in_a_fall(0.007, -0.004, words) == "better"


def test_the_small_step_says_what_it_really_takes():
    """One part of it to nine of the pool is far less than a tenth of the risk, and can even take some off."""
    a = added(own=0.3, line=0.2)
    for risk, words in (
        (0.071, "占 1.7% 的钱、7.1% 的风险"),
        (0.0004, "占 1.7% 的钱、0.0% 的风险"),
        (-0.0004, "占 1.7% 的钱、0.0% 的风险"),
        (-0.012, "占 1.7% 的钱，还抵掉一点风险"),
    ):
        a.little_risk = risk
        assert basket._small(a, "底仓") == f"只放一小份（一成它、九成底仓，{words}）"


def test_level_with_the_hurdle_is_neither_worth_it_nor_a_loss(world):
    """A gap that shows as 0.00 is no answer either way, whichever side of zero it falls on."""
    for own, line in ((0.2004, 0.2), (0.1996, 0.2), (0.204, 0.196), (0.2, 0.2)):
        answer, why = said(own=own, line=line, gap_t=0.1, after=0.45)
        assert answer == "和门槛一样高，加不加差不多", (own, line)
        assert "它自己的夏普 0.20，门槛 0.20，相差不到 0.01：放一点点进去" in why
        assert "没到门槛" not in why and "高出" not in why and "都会变低" not in why
        assert "反而是 0.45：放多了" in why  # a lot of it still costs
    assert said(own=0.21, line=0.2)[0].startswith("过了门槛")
    assert said(own=0.19, line=0.2)[0] == "不值得加"
    # and the panel's own line leaves it out of those that clear
    items = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    mkt = basket.market(world.desk.reader)
    r = basket.work([items[LONG]], [items[POOL]], None, mkt, "equal_vol")
    ((new, a, _),) = r.added
    r.added = [(new, replace(a, line=a.own["sharpe"] - 0.004, gap=0.004), None)]
    text = seen(basket._worth(r))
    assert "没有一条过门槛。和门槛一样高的：IDEA-902 只做多。" in text
    level = "IDEA-902 只做多，和门槛一样高，加不加差不多（只有纸面的数）"
    assert basket._answers(r) == f"值不值得加进池子：{level}"


def test_borrowing_is_read_off_the_sum_of_the_multiples(world):
    """Two books at 0.93 and 0.93 of their saved size are 1.86 times the money, though neither is above 1."""

    def item(key, seed, vol, funded=True):
        daily = made_up(seed, 0.5, vol)
        return basket.Item(key, key, "假数据", daily, "close", funded=funded)

    def told(items, method="equal_vol"):
        r = basket.work(items, [], None, None, method)
        text = seen(basket._weights(r))
        sums = f"{sum(round(x, 4) for x in r.held.times):.2f} 倍的仓位"
        return r.held.times.max(), sums in text, text

    most, right, text = told([item("a", 11, 0.075), item("b", 12, 0.075)])
    assert most < 1 and right and "几条加起来是 1.8" in text
    loan = "超过 1 倍，要借钱；不过账里本来就放着国库券或现金的{}，真正要借的没有这么多。借钱只按国库券利率算，实际会更贵。"
    assert loan.format("") in text
    # the old book of the pool is the example where it is one of those that are ticked
    text = told([item("M-010", 11, 0.075), item("b", 12, 0.075)])[2]
    assert loan.format("（比如 M-010，平均约一半）") in text
    assert "不用另外借钱" not in text and "没有加杠杆" not in text
    most, right, text = told([item("a", 11, 0.3), item("b", 12, 0.3)])
    assert right and "，不用另外借钱。" in text and "要借钱；" not in text
    assert "它自己里面用的杠杆没算进来" in text
    most, right, text = told([item("a", 11, 0.05)])  # one by itself, twice its size
    assert right and "这一条是 2.00 倍的仓位" in text and "要借钱；" in text
    assert "占多少钱：放大以后，它的仓位占全部的几成。" in text


def test_the_wide_tables_keep_their_columns_open_on_every_screen():
    """Nine columns stand beside the shelf. With the widths only in the rules for a phone, a strategy's name broke after every
    few letters on a desktop, and a row was 350 pixels high."""
    everywhere = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", basket.CSS)
    assert "@media" in basket.CSS and "@media" not in everywhere
    for cell in (
        "bksize td:first-child",
        "bksize td:nth-child(2)",
        "bkkept td:nth-child(3)",
    ):
        rule = re.escape(f".rh-{cell}") + r" \{[^}]*min-width"
        assert re.search(rule, everywhere), cell
    # and between the pairs, "IDEA-070 只做多" breaks at its space, not as 只做 / 多
    names = ".rh .rh-bkm th, .rh .rh-bkm td:first-child { word-break: keep-all; }"
    assert names in everywhere


def test_a_phone_is_told_to_slide_the_wide_table_and_a_desktop_is_not(world):
    html = page.scope(basket._weights(worked(world, POOL, LONG)))
    hint = '<p class="rh-mute rh-small rh-bkslide">往左滑，看放大几倍和两个夏普。</p>'
    assert f'{hint}<div class="rh-bksize">' in html
    wide, phone = basket.CSS.split("@media (max-width: 760px)")
    assert ".rh .rh-bkslide { display: none; }" in wide
    assert ".rh .rh-bkslide { display: block; }" in phone
    assert "display: none" not in phone.split("rh-bkslide")[1].split("}")[0]


def test_a_book_that_finances_itself_is_not_said_to_need_a_loan(world):
    """Shorts that pay for the longs, or futures: more of it takes more margin. Only the rest is added up for the loan."""
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    futures = [i.funded for k, i in by.items() if k.startswith("IDEA-904")]
    assert by[LONG].funded and by[POOL].funded
    assert not by[SHORT].funded and futures == [False]

    def told(*sizes):
        items = [
            basket.Item(
                k, k, "假数据", made_up(11 + n, 0.5, vol), "close", funded=k[0] != "x"
            )
            for n, (k, vol) in enumerate(sizes)
        ]
        r = basket.work(items, [], None, None, "equal_vol")
        text = seen(basket._weights(r))
        return r.held.times.round(4), text[text.index("说明什么") :]

    margin = "不占本金：放大要的是更多的保证金，不是借钱"
    times, text = told(("x1", 0.05))  # twice its size, and no loan
    assert times["x1"] == 2 and f"。x1 {margin}。" in text and "占本金的共" not in text
    times, text = told(("a", 0.075), ("x1", 0.05), ("x2", 0.04))
    assert f"。x1、x2 {margin}；占本金的共 {times['a']:.2f} 倍，" in text
    assert times["a"] < 1 < times.sum() and text.count("借钱") == 2
    assert text.rstrip(" 。").endswith("不用另外借钱")
    times, text = told(("a", 0.04), ("b", 0.04), ("x1", 0.05))
    tied = round(times["a"] + times["b"], 2)
    assert tied > 1 and f"占本金的共 {tied:.2f} 倍，超过 1 倍，要借钱；不过" in text


def test_below_the_hurdle_any_amount_lowers_the_sharpe_ratio():
    """What the page says of a strategy that does not clear, checked on every weight from a little to all of it."""
    part = np.linspace(0.001, 1, 400)
    for corr in (-0.9, -0.4, 0.0, 0.3, 0.8):
        for pool in (0.1, 0.5, 1.2):
            for own in (corr * pool, corr * pool - 0.01, corr * pool - 2.0):
                risk = np.sqrt(
                    (1 - part) ** 2 + part**2 + 2 * corr * part * (1 - part)
                )
                assert (((1 - part) * pool + part * own) / risk < pool + 1e-12).all()
    # and why the words change when the pool lost money: 0.02 is under a hurdle of 0.03, yet all of it beats a pool at -0.1
    assert 0.02 < -0.3 * -0.1 and 0.02 > -0.1


# ---------------------------------------------------------------- the same book, share by share
def test_a_replay_stands_above_the_same_cash_as_its_book(world):
    """The account's idle money got the bill rate its own run used, so that rate comes off and no more: the lake's whole
    rate off a screen's replay would charge it for interest it was never paid."""
    run, saved, whole = screened(world.data, "sig_907")
    folder = world.data / "signal_runs/sig_907/h1"
    (top,) = (folder / "stages/05_portfolio").glob("portfolio_top_*.parquet")
    paid = pd.Series(np.linspace(0.01, 0.05, len(DAYS)), DAYS) / 360
    books = {top.stem[len("portfolio_") :]: saved["long"], "signal": saved["ls"]}
    nets = {name: daily + paid for name, daily in books.items()}
    replayed(world.data, "signal_runs/sig_907/h1", **nets)
    condition(world.data, "cond_907", FIXED)
    replayed(world.data, "signal_runs/cond_907/h1", gated=TOP + BILL)
    review(world.data, "run7", FIXED)
    replay_file(world.data, "run7")
    reader = world.desk.reader
    gated = {**run, "signal_id": "cond_907", "run": "cond_907@h1"}
    got = {
        i.key: (i.replay, i.capital)
        for key, cover in (
            ("screen", reader.signal_run(run, "screen")),
            ("gate", reader.signal_run(gated, "gate")),
            ("review", reader.review_run({**run, "run": "run7"}, "review")),
        )
        for i in basket.saved_books(cover, reader, key, key, "pass")
    }
    want = {
        "screen.long": (whole["long"], 50_000),
        "screen.ls": (whole["ls"], 50_000),
        "gate": (TOP, 50_000),
        "review": (HELD, 100_000),
    }
    assert set(got) == set(want)
    for key, (daily, capital) in want.items():
        assert got[key][1] == capital, key
        assert np.allclose(got[key][0], daily, atol=1e-9), key


def test_the_question_is_asked_of_the_replay_too(world):
    """On paper the book clears its hurdle. Bought and sold in whole shares it does not, and that is the answer."""
    traded = TOP - 0.12 / 252 + 0.2 * FIXED  # other correlations too
    replayed(world.data, "signal_runs/sig_902/h1", top_25=traded)
    r = worked(world, POOL, LONG)
    ((new, paper, real),) = r.added
    assert (basket._stands(paper), basket._stands(real)) == (1, -1)
    # worked out by itself: an account is valued at the close, as the pool is, so the two are on one clock
    both = {"pool": HELD, "new": traded}
    again = bk.against_pool("new", both, basket.market(world.desk.reader))
    assert (real.gap, real.t) == pytest.approx((again.gap, again.t), abs=1e-12)
    # on the screen's own clock a mix with the pool would get another volatility
    for mix in ("little", "after"):
        there, here = (getattr(a, mix)["sharpe"] for a in (real, again))
        assert there == pytest.approx(here, abs=1e-12), mix
    same = traded[FIRST:]
    own = same.mean() / same.std() * np.sqrt(252)
    assert r.real.at[TRADED, "sharpe"] == pytest.approx(own, abs=1e-12)
    no = "卡片通过了，纸面也过了门槛，但逐股回放不达标，先不加"
    assert basket._answers(r) == f"值不值得加进池子：{TRADED}，{no}"
    html = basket._worth(r)
    text = seen(html.replace("<wbr>", ""))
    # the replay speaks, in the words and in both small tables; the saved book gets one line
    two = basket._two
    line = f"它自己的夏普 {two(own)}，门槛 {two(real.line)}，没到门槛：往现在的池子里放多少"
    assert f"{no}。 按逐股回放：{line}" in text
    line = f"它自己的夏普 {two(paper.own['sharpe'])}，门槛 {two(paper.line)}，高出 {two(paper.gap)}"
    assert f" 纸面：{line}（t {paper.t:.1f}，到 2 左右才不像运气）。" in text
    books = (real.before, real.little, real.after, real.own)
    cells = " ".join(two(x["sharpe"]) for x in books)
    assert f" 它按逐股回放 池子 放一小份 按所选办法放 它自己 夏普 {cells} " in text
    assert " 逐股回放和池子的相关 相关 95% 范围 " in text
    assert f" 每日 {real.corr['day'].value:+.2f} " in text
    assert f"{paper.corr['day'].value:+.2f}" != f"{real.corr['day'].value:+.2f}"
    assert f"没有一条过门槛。只有纸面过了、逐股回放不达标的：{TRADED}。" in text


def first_lines(r):
    """What stands in the result panel before the list of what is in the basket: the bold line, then the plain ones."""
    top = basket._summary(r, 1, "").split("篮子里：")[0]
    bold = re.search(r'<p class="bksay">(.*?)</p>', top)
    assert bold and top.count("bksay") == 1
    rest = re.findall(r"<p[^>]*>(.*?)</p>", top[bold.end() :])
    return bold[1], rest


def test_the_answer_stands_first_and_the_numbers_under_it(world):
    r = worked(world, POOL, LONG)
    bold, (numbers,) = first_lines(r)
    assert bold == f"{basket._answers(r)}。" and bold.startswith("值不值得加进池子：")
    two, pct = basket._two, lambda x: f"{100 * x:.1f}%"  # noqa: E731
    mine, pool = r.table.loc["basket"], r.table.loc["pool"]
    gap = round(mine["sharpe"], 2) - round(pool["sharpe"], 2)
    assert gap > 0 and numbers == (
        f"篮子的夏普 {two(mine['sharpe'])}，最大回撤 {pct(mine['max_dd'])}；现有池子 {two(pool['sharpe'])}，"
        f"{pct(pool['max_dd'])}。篮子的夏普比池子高 {gap:.2f}。"
    )
    # nothing to answer: the numbers are what is read first
    bold, rest = first_lines(worked(world, POOL))
    own = f"夏普 {two(pool['sharpe'])}，最大回撤 {pct(pool['max_dd'])}"
    assert (bold, rest) == (f"篮子就是现有池子：{own}。", [])
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    alone = basket.work([by[LONG]], [], None, None, "equal_vol")
    bold, rest = first_lines(alone)
    assert bold.startswith("篮子的夏普 ") and "池子" not in bold and rest == []


def test_the_worse_number_of_the_basket_speaks_first(world):
    """The basket is worked out again with every replay in place of its book. Where that is lower, it is the number that is
    said, and the paper's stands behind it."""
    r = worked(world, POOL, LONG)
    assert np.isnan(r.sold) and "逐股回放" not in "".join(first_lines(r)[1])
    run, traded = "signal_runs/sig_902/h1", TOP - 0.10 / 252
    replayed(world.data, run, top_25=traded)
    r = worked(world, POOL, LONG)
    both = [x / x.std() for x in (HELD, traded[FIRST:])]
    sold = (both[0] + both[1]).mean() / (both[0] + both[1]).std() * np.sqrt(252)
    assert r.sold == pytest.approx(sold, abs=1e-12)
    # one newcomer beside the whole pool: the same mix its card works out
    assert r.sold == pytest.approx(r.added[0][2].after["sharpe"], abs=1e-12)
    paper, pool = (round(r.table.at[k, "sharpe"], 2) for k in ("basket", "pool"))
    falls = [f"{100 * r.table.at[k, 'max_dd']:.1f}%" for k in ("basket", "pool")]
    fell = "纸面的最大回撤 {}，池子 {}。".format(*falls)
    less = pool - round(sold, 2)
    bold, (numbers, left) = first_lines(r)
    assert bold == f"{basket._answers(r)}。" and less > 0
    assert numbers == (
        f"放在一起，篮子的夏普按逐股回放是 {sold:.2f}，比池子（{pool:.2f}）低 {less:.2f}；纸面是 {paper:.2f}。{fell}"
    )
    only = f"{POOL} 示例旧账 没有能用的回放，仍用纸面。"
    assert left == f"曲线、表 1、表 2 和两两相关没有换成回放。{only}"
    # it moved by less than the page shows, and a book is better on paper: one number, never 是 0.46；纸面是 0.46
    numbers = first_lines(replace(r, sold=paper + 0.001))[1][0]
    more = f"按逐股回放是 {paper:.2f}，比池子（{pool:.2f}）高 {paper - pool:.2f}；纸面也是 {paper:.2f}。"
    assert f"放在一起，篮子的夏普{more}" in numbers
    numbers = first_lines(replace(r, sold=pool + 0.001))[1][0]
    assert f"按逐股回放是 {pool:.2f}，和池子（{pool:.2f}）一样；纸面是 {paper:.2f}。" in numbers
    # a replay that is better than the paper does not speak: the worse of the two does
    numbers = first_lines(replace(r, sold=paper + 0.2))[1]
    assert len(numbers) == 1 and numbers[0].startswith(f"篮子的夏普 {paper:.2f}，")
    # by itself it is still read against the pool, and there is no table of pairs to name
    alone = worked(world, LONG)
    own, less = alone.real.at[TRADED, "sharpe"], pool - round(alone.sold, 2)
    assert alone.sold == pytest.approx(own, abs=1e-12)
    numbers, left = first_lines(alone)[1]
    assert numbers.startswith(
        f"篮子的夏普按逐股回放是 {basket._two(own)}，比池子（{pool:.2f}）低 {less:.2f}；纸面是 "
    )
    assert left == "曲线和表 1、表 2 没有换成回放。"
    # the money each gets is worked out from the replays too, not taken over from the saved books
    replayed(world.data, run, top_25=2 * traded)
    assert worked(world, POOL, LONG).sold == pytest.approx(sold, abs=1e-12)
    # two replays that are their books, valued at one hour, so a little better than on paper: nothing to say
    replayed(world.data, run, top_25=TOP)
    replay_file(world.data, "run1")
    r = worked(world, POOL, LONG)
    assert 0 < r.sold - r.table.at["basket", "sharpe"] < 0.06
    assert "逐股回放" not in "".join(first_lines(r)[1])
    # the pool by itself is what its review saved, and that is one number
    r = worked(world, POOL)
    assert r.sold == pytest.approx(r.table.at["basket", "sharpe"], abs=1e-9)
    assert first_lines(r)[0].startswith(f"篮子就是现有池子：夏普 {pool:.2f}，最大回撤 ")


def test_the_words_under_the_first_lines_explain_what_is_shown(world):
    text = seen(basket._summary(worked(world, POOL, LONG), 1, ""))
    why = "下面的数只算共同的年份，也把现金利率扣足了，所以和卡片页上的可能不一样。"
    assert f"篮子里：{POOL} 示例旧账、IDEA-902 只做多。{why}" in text
    r = worked(world, POOL, LONG)
    beta = f"{r.table.at['basket', 'beta']:.2f}"
    assert f"贝塔：标普涨跌 1%，它平均跟着涨跌百分之几，{beta} 就是 {beta}%（" in text
    assert "t 到 2 左右才不像。" in seen(basket._worth(r))
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    blind = basket.work([by[POOL], by[LONG]], [by[POOL]], None, None, "equal_vol")
    assert "它平均跟着涨跌百分之几（标普" in seen(basket._summary(blind, 1, ""))


def test_why_the_study_of_the_weightings_shows_another_sharpe_ratio(world):
    """It counts by months, this page by days: one line with the pool's ratio both ways, and the way to that page."""

    def line(r):
        return basket._summary(r, 1, "").split("不一样。")[1]

    r = worked(world, POOL, LONG)
    month = bk.sharpe_by_months(r.lines["pool"])
    here = r.table.at["pool", "sharpe"]
    why = "“组合和优化器” 那页比较用的夏普按月算，这里按天算："
    both = f"同一个池子、同样的年份，按月是 {month:.2f}，这里是 {here:.2f}。 "
    assert f"{month:.2f}" != f"{here:.2f}"
    assert seen(line(r)).startswith(f" {why}{both}")
    # the link opens that page, and the page is there under that name
    said = 'href="{}/repo/([^"]+)"[^>]*>“组合和优化器”</a>'
    (path,) = re.findall(said.format(""), line(r))
    title = (ROOT / unquote(path)).read_text(encoding="utf-8").split("</title>")[0]
    assert title.endswith("<title>组合和优化器 · 参考资料")
    asked = f"go=1&s={POOL}&s={LONG}"
    assert ask(world, asked).count(f'href="/repo/{path}"') == 1
    copy = world.desk.page(world.v, page.Links("http://home"), asked)
    assert re.findall(said.format("http://home"), copy) == [path]
    # one number for both, and no pool to speak of
    r.table.at["pool", "sharpe"] = month
    assert seen(line(r)).startswith(f" {why}这个池子两种算法都是 {month:.2f}。 ")
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    r = basket.work([by[LONG]], [], None, None, "equal_vol")
    both = (bk.sharpe_by_months(r.lines["basket"]), r.table.at["basket", "sharpe"])
    text = "同一个篮子、同样的年份，按月是 {:.2f}，这里是 {:.2f}。 ".format(*both)
    assert seen(line(r)).startswith(f" {why}{text}")


def test_what_that_study_calls_a_tenth_of_the_risk_is_named(world):
    """Where the page shows such a small part, and nowhere else."""
    why = "“组合和优化器”那页比较用的，按每月的收益算（× √12）："
    why += "涨跌隔几天就互相抵消的，按月看更稳，夏普高一些；一连几天同方向的，正好相反。"
    tenth = "那页的“底仓”是 M-010，它说的“一成风险”就是这里的“放一小份”。"
    for keys, shown in (((POOL, LONG), True), ((POOL,), False)):
        r = worked(world, *keys)
        assert ("放一小份" in seen(basket._worth(r))) is shown
        notes = seen(basket._method_notes(r))
        assert why in notes and (tenth in notes) is shown


def test_a_curve_better_than_its_replay_is_said_to_be(world):
    """Beside the strategy, and at the top: with the two numbers, how the replay was made, and what else is too high."""
    replayed(
        world.data,
        "signal_runs/sig_902/h1",
        top_25=TOP - 0.10 / 252,
        signal=BOTH - 0.05 / 252,
    )
    r = worked(world, POOL, LONG, SHORT)
    table, top = basket._weights(r), seen(basket._summary(r, 1, ""))
    for name, version in ((TRADED, "真正能持有"), ("IDEA-902 多空", "逐股买卖")):
        line = f"纸面曲线比{version}的版本好，按后者看。"  # a long-short book of ETFs is never one that can be held
        paper, real = (basket._two(x.at[name, "sharpe"]) for x in (r.own, r.real))
        row = seen(table.split(f">{name}<")[1].split("</tr>")[0])
        assert line in row and f" {paper} {real} 5 万美元 " in row
        assert f"{name}：纸面的夏普 {paper}，逐股回放（从 5 万美元起，" in top
        assert f"只有 {real}。{line}" in top
    # the pool's member has none here, and a replay close to its book changes no word
    assert " 没有回放 " in seen(table.split(f">{POOL} 示例旧账<")[1].split("</tr>")[0])
    replayed(world.data, "signal_runs/sig_902/h1", top_25=TOP - 0.005 / 252)
    r = worked(world, POOL, LONG)
    text = seen(basket._summary(r, 1, "") + basket._weights(r) + basket._worth(r))
    assert "纸面曲线比" not in text and "只有纸面过了" not in text
    assert f"过门槛的：{TRADED}。" in text


@pytest.mark.parametrize(
    "paper, real, told",
    [(0.334, 0.226, False), (0.334, 0.224, True), (0.1, 0.9, False)],
)
def test_more_than_a_tenth_apart_goes_by_the_decimals_shown(paper, real, told):
    item = basket.Item("X", "X", "", BOTH, "open")
    own, again = (pd.DataFrame({"sharpe": [x]}, index=["X"]) for x in (paper, real))
    r = SimpleNamespace(own=own, real=again)
    assert bool(basket._better_on_paper(r, item)) is told


def test_a_run_without_a_usable_replay_says_so(world):
    """None saved, one that is not there for all of the page's years, one that hardly trades, one that cannot be read: the
    saved book counts all the same."""
    run = "signal_runs/sig_902/h1"
    folder = world.data / run / "stages/05b_native"
    file = folder / "native_returns_top_25.parquet"
    before = worked(world, LONG).added[0][1].gap
    make = lambda net: lambda: replayed(world.data, run, top_25=net)  # noqa: E731
    no, few, broken = "没有回放", "回放盖不住这些年份，或者几乎没有买卖", "回放读不出来"
    hole = TOP.drop(TOP["2016-03-01":"2016-03-21"].index)
    for step, why in (
        (lambda: None, no),
        (make(TOP[:"2019-11-29"]), few),  # it stops too soon,
        (make(TOP["2013-02-15":]), few),  # it starts too late,
        (make(hole), few),  # three weeks are missing,
        (make(0 * TOP), few),
        (make(BILL + TOP / 1e4), few),  # it earns its interest and little else,
        (lambda: file.write_bytes(b"half a file"), broken),
        (make(TOP), None),
        ((folder / "native.json").unlink, broken),  # and nobody knows from how much
    ):
        step()
        r = worked(world, LONG)
        ((_, paper, real),) = r.added
        assert paper.gap == before and (real is None) is bool(why), why
        if why:
            assert f" {why} " in seen(basket._weights(r)), why
            text = seen(basket._worth(r))
            assert f"{why}，只有纸面的数：小账户真去买卖会差多少，看不出来。" in text
            assert " 按纸面：" in text and "（只有纸面的数）。" in text
    # an account takes a few days to open: those count as nothing earned
    make(TOP["2013-01-08":])()
    ((_, _, real),) = worked(world, LONG).added
    late = TOP[FIRST:].where(DAYS[1:] >= "2013-01-08", 0.0)
    assert real.own["sharpe"] == pytest.approx(
        late.mean() / late.std() * np.sqrt(252), abs=1e-12
    )


@pytest.mark.parametrize("futures", [False, True])
def test_a_review_that_saved_its_replay_has_one_version(world, futures):
    """A review's saved curve is the replay itself: its card does not tell the same numbers twice, or call them paper. That
    of futures trades whole contracts, and says so where the page speaks of whole shares.
    """
    replay_file(world.data, "run1", **({"unit": "contracts"} if futures else {}))
    replayed(world.data, "signal_runs/sig_902/h1", top_25=TOP - 0.10 / 252)
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    mkt = basket.market(world.desk.reader)
    r = basket.work([by[POOL], by[LONG]], [by[POOL]], by["M-020"], mkt, "equal_vol")
    assert [(i.key, bool(real)) for i, _, real in r.beside] == [
        (POOL, True),
        (LONG, True),
    ]
    assert [i.traded for i in (by[POOL], by[LONG], by["M-020"])] == [True, False, False]
    own = f"{r.own.at[by[POOL].name, 'sharpe']:.2f}"
    row = basket._weights(r).split(f">{by[POOL].name}<")[1].split("</tr>")[0]
    assert f" {own} {own} 10 万美元， 存下来的就是它 " in seen(row)
    beside = basket._worth(r).split("改和现有底仓")[1]
    one = seen(beside.split(f"<h3>{by[POOL].name}</h3>")[1].split("<h3>")[0])
    how = "，按整张合约" * futures
    assert f"。 存下来的就是逐股回放（从 10 万美元起{how}）：它自己的夏普 {own}，" in one
    assert "纸面" not in one and " 它按 逐股回放 底仓 " in one
    assert f"按整股{'（期货按整张合约）' * futures}再买卖一遍，" in seen(basket._weights(r))
    notes = seen(basket._method_notes(r))
    rests = "对检验来说它只是核对，不改结论；现在的评审本来就按它下结论，存下来的也就是它。"
    assert rests in notes  # the gates of a review are asked of its replay
    assert (rests + basket.BY_CONTRACT in notes) is futures


def test_a_no_trade_band_is_told_of_the_books_that_have_one(world):
    """By name, and only beside a replay, whose number it helps to explain."""
    run = "signal_runs/sig_902/h1"
    file = world.data / run / "signal_eval.json"
    notes = lambda *keys: seen(basket._method_notes(worked(world, *keys)))  # noqa: E731
    replayed(world.data, run, top_25=TOP - 0.10 / 252)
    assert "不交易区间" not in notes(POOL, LONG)
    band = {"no_trade_band": {"fraction_of_equal_slot": 0.25}}
    file.write_text(json.dumps({**json.loads(file.read_text()), **band}))
    said = "。IDEA-902 只做多的纸面账有不交易区间，只调到区间边上："
    assert said in notes(POOL, LONG, SHORT)  # the other book has no replay here
    assert "不交易区间" not in notes(POOL)


@pytest.mark.parametrize(
    "file, why",
    [
        (None, "没有回放"),  # a review older than that file
        ("{", "回放读不出来"),
        ('{"capitals": {}}', "回放读不出来"),  # nobody knows from how much
    ],
)
def test_a_review_without_its_replay_file_is_a_book_on_paper(world, file, why):
    if file:
        (world.data / "backtest_runs/run1/replay.json").write_text(file)
    (book,) = shelved(world)["pool", "IDEA-901"].items
    assert (book.replay, book.no_replay, book.traded) == (None, why, False)
    row = basket._weights(worked(world, POOL)).split(f">{book.name}<")[1]
    assert f" {why} " in seen(row.split("</tr>")[0])


def test_the_worse_of_paper_and_replay_decides():
    item = basket.Item("X", "X", "", BOTH, "open", True, "pass")
    over = added(own=0.9, line=0.2, gap_t=2.6)
    level, under = added(own=0.2, line=0.2), added(own=0.1, line=0.2, gap_t=-0.4)
    lucky = added(own=0.3, line=0.2, gap_t=0.4)
    lost = added(own=-0.05, line=-0.2, gap_t=2.6)
    luck, only = "过了门槛，但高出的部分可能只是运气，还不能说值得加", "（只有纸面的数）"
    paid_nothing = "过了门槛，可是它自己没赚到钱，先不加"
    for paper, real, answer in (
        (over, over, "过了门槛，值得加一点"),
        (over, None, f"过了门槛，值得加一点{only}"),
        (over, under, "卡片通过了，纸面也过了门槛，但逐股回放不达标，先不加"),
        (lucky, under, "卡片通过了，纸面也过了门槛，但逐股回放不达标，先不加"),
        (over, level, "纸面过了门槛，逐股回放只和门槛一样高，加不加差不多"),
        (level, under, "不值得加"),
        (level, None, f"和门槛一样高，加不加差不多{only}"),
        (level, over, "和门槛一样高，加不加差不多"),
        (under, None, "不值得加"),
        (under, over, "不值得加"),
        (over, lucky, luck),
        (lucky, over, luck),
        (lucky, None, luck + only),
        (over, lost, paid_nothing),
        (lost, lucky, paid_nothing),
    ):
        assert basket._answer(item, paper, real) == answer
    # what no test let in, or what cannot be held, is told so first, whatever the two say
    open_ = replace(item, tier="rest", state=word_list.RESULT["open"])
    short = replace(item, held=False)
    short = replace(short, long_too=True)  # its card saved the long-only book too
    for real in (under, level):
        assert basket._answer(open_, over, real) == "卡片还没检验，先不能加"
        assert basket._answer(short, over, real) == FOR_COMPARISON
    base = replace(item, tier="base")  # no test of its own to name
    assert basket._answer(base, over, under) == "纸面过了门槛，但逐股回放不达标，先不加"

    # the card: the one that decides speaks first and fills the tables, the other gets a line
    item = replace(item, capital=50_000.0, replay=0.5 * BOTH)
    card = lambda *two: seen(  # noqa: E731
        basket._newcomer(item, *two, "池子", "equal_vol", ("2013-01-01", "2019-12-31"))
    )
    better = "比纸面好，可是两个数里按差的那个看。"
    t = "t 2.6，到 2 左右才不像运气"
    text = card(under, over)
    assert "。 按纸面：它自己的夏普 0.10，门槛 0.20，没到门槛" in text
    assert f" 逐股回放：它自己的夏普 0.90，门槛 0.20，高出 0.70（{t}）。{better} 它按 纸面 池子 " in text
    text = card(over, level)
    assert "。 按逐股回放：它自己的夏普 0.20，门槛 0.20，相差不到 0.01" in text
    assert f" 纸面：它自己的夏普 0.90，门槛 0.20，高出 0.70（{t}）。 它按 逐股回放 池子 " in text
    assert better not in text and better not in card(lucky, over)
    assert " 纸面：它自己的夏普 0.20，门槛 0.20，和门槛一样高。 " in card(level, under)


def test_the_panel_reads_too_much_off_the_version_that_decides(world):
    """Clearing the hurdle by a little, yet a large part of it lowers the pool: true of the replay alone, it is still said."""
    replayed(world.data, "signal_runs/sig_902/h1", top_25=TOP - 0.005 / 252)
    r = worked(world, POOL, LONG)
    ((new, paper, real),) = r.added
    assert basket._stands(paper) == basket._stands(real) == 1 and real.t < paper.t
    down = f"{TRADED} 按“同样波动”放进去反而拉低夏普"
    now = paper.before["sharpe"]
    for on_paper, by_replay in ((0.1, -0.1), (-0.1, 0.1)):
        two = (
            replace(a, after=pd.Series({**a.after, "sharpe": now + d}))
            for a, d in ((paper, on_paper), (real, by_replay))
        )
        r.added = [(new, *two)]
        text = seen(basket._worth(r))
        assert (down in text) is (by_replay < 0)
        assert ("放多了。" in text) is (by_replay < 0)


def test_two_books_of_one_card_are_said_to_be_one_idea(world):
    said = f"{TRADED}、IDEA-902 多空是同一个想法的两本账，一起勾会给这个想法差不多双份的分量。"
    keep = f"只留能持有的那本（{TRADED}）就行。"
    assert said + keep in seen(ask(world, f"go=1&s={POOL}&s={LONG}&s={SHORT}"))
    # where both can be held, as with futures, which one stays is for the reader to say
    two = [
        basket.Item(f"IDEA-9.{k}", k, "假数据", made_up(n, 0.5, 0.1), "close")
        for n, k in enumerate(("long", "ls"))
    ]
    text = seen(basket._summary(basket.work(two, [], None, None, "equal_vol"), 1, ""))
    assert "差不多双份的分量。" in text and "只留能持有的那本" not in text
    for one in (LONG, SHORT):
        assert "同一个想法" not in seen(ask(world, f"go=1&s={POOL}&s={one}"))


def test_a_number_that_shows_as_zero_has_no_sign():
    for show, tiny in (
        (basket._two, 4e-3),
        (basket._signed, 4e-3),
        (basket._pct, 4e-4),
    ):
        assert show(-tiny) == show(tiny) == show(0.0), show
        assert show(tiny)[0] == "0" and show(-10 * tiny)[0] == "-"
    assert basket._signed(0.04) == "+0.04" and basket._pct(-0.1) == "-10.0%"
    assert basket._two(np.nan) == basket._signed(None) == "—"


def test_the_chart_is_the_shared_one_with_registered_names(world, tmp_path):
    html = ask(world)
    saved = tmp_path / "2026-12-23_IDEA-902_假数据_策略回测.html"
    saved.write_text(html, encoding="utf-8")
    assert book_chart.check_page(saved) is None
    assert 'data-same-vol="open"' in html
    # the curves come in at 10%: there is no saved return to go back to, and nothing about futures' own cash
    text = seen(html)
    assert "蓝线是篮子，橙线是现有池子，灰虚线是标普 500，都已经减掉现金。" in text
    assert "原样" not in text and "所有账：已经减掉现金" in text
    # in the compact form of a card's page: what the sentence under the figure says is said there only
    assert '"compact":true' in html.replace(" ", "")
    assert text.count("每条线都放大或缩小到一年 10% 波动，冒的险一样，越陡越好。") == 1
    assert "波动都是" not in text and "并调到一年 10%" not in text
    assert book_chart.EXCESS_WORDS not in text
    alone = basket.Item("a", "a", "假数据", TOP, "close")
    said = seen(basket._chart(basket.work([alone], [], None, None, "equal_vol")))
    assert "蓝线是篮子，已经减掉现金。" in said
    # one line by itself: not each of them, and no other whose risk it shares
    assert said.count(" 这条线放大或缩小到一年 10% 波动，越陡越好。") == 1
    assert "每条线" not in said and "一样" not in said
    models = yaml.safe_load(
        (ROOT / "alpha_research/research/lineage/models.yaml").read_text("utf-8")
    )
    names = {m["id"]: m["name"] for m in models}
    for label, _, _ in basket.LINES.values():
        key, _, name = label.partition(" ")
        assert names[key] == name
    assert names[basket.BASE[0]].startswith(basket.BASE[1])
    # it aims at equal risk and does not reach it: the shelf gives the registry's own shares, not the aim alone
    (made,) = [m["change"] for m in models if m["id"] == basket.BASE[0]]
    shares = re.findall(r"\d+%", basket.BASE[3])
    assert shares == ["30%", "9%"] and all(x in made for x in shares)
    # and names the switches the old base book had, of the four in its study
    old = ROOT / "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
    had = yaml.safe_load(old.read_text("utf-8"))["params"]
    assert had["gate"] and had["apply_drawdown_tiers"] and had["vol_target"] == 0.10
    assert basket.BASE[3].startswith("旧底仓去掉趋势门控和回撤档位。")
    assert basket.BASE[3] in text
    assert (ROOT / basket.BASE[2].partition("#")[0]).exists()


RUN_THE_CHART = """
const html=require('fs').readFileSync(0,'utf8'),EL={};
const mk=id=>EL[id]=EL[id]||{innerHTML:'',textContent:'',value:'',data:[],addEventListener(){},
  getAttribute:()=>''};
global.window={innerWidth:1200,addEventListener(){}};
global.document={getElementById:mk,querySelectorAll:()=>[]};
global.Plotly={react(id,tr){mk(id).data=tr;}};
for(const m of html.matchAll(/<script>(.*?)<\\/script>/gs)) (0,eval)(m[1]);
const id=Object.keys(EL).find(k=>k.endsWith('_tab'));
console.log(EL[id].innerHTML.replace(/<\\/tr>/g,'\\n').replace(/<\\/t[dh]>/g,'|').replace(/<[^>]+>/g,''));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_browsers_table_says_what_the_page_says(world):
    """The chart's own table is worked out in the browser: two books of different hours, so the ratio matters."""
    r = worked(world, POOL, LONG)
    assert abs(r.held.vol_times - 1) > 0.01
    told = subprocess.run(
        ["node", "-e", RUN_THE_CHART],
        input=ask(world, f"part=1&go=1&s={POOL}&s={LONG}"),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    for line, key in zip(told[1:], r.table.index):
        cells, want = line.split("|"), r.table.loc[key]
        assert cells[0].strip().startswith(basket.LINES[key][0]), line
        assert "10.0%" in cells and f"{want['sharpe']:.2f}" in cells, line
        assert f"{100 * want['max_dd']:.1f}%" in cells, line


# ---------------------------------------------------------------- the list, and the one write
class Buttons(HTMLParser):
    """The baskets the page's buttons would send, as a browser reads them."""

    def __init__(self, html):
        super().__init__()
        self.got = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "button" and "data-basket" in a:
            self.got.append((a["data-do"], json.loads(a["data-basket"])))


def test_a_button_carries_the_basket_it_stands_for(world):
    this = {"s": [POOL, LONG], "w": "equal_vol"}
    asked = f"part=1&go=1&s={POOL}&s={LONG}"
    assert Buttons(ask(world, asked)).got == [("keep", this)]
    send(world, "keep", [POOL, LONG])
    assert Buttons(ask(world, asked)).got == [("drop", this)] * 2  # and on the list


def test_reading_never_writes(world):
    for query in ("", f"go=1&s={POOL}&s={LONG}", "part=1&go=1", "go=1&all=1&s=x"):
        ask(world, query)
    for path in ("/basket/keep", "/basket/look", "/basket/drop"):
        assert world.app.get(path)[0] == 404
    assert not world.desk.file.exists() and not world.desk.file.parent.exists()


def test_a_basket_is_kept_with_what_the_page_showed_and_can_be_taken_off(world):
    keys = [POOL, LONG]
    assert send(world, "look", keys) == (200, {"ok": True, "new": True})
    assert send(world, "keep", keys) == (200, {"ok": True, "new": True})
    assert send(world, "keep", keys[::-1]) == (200, {"ok": True, "new": False})
    look, keep = map(json.loads, world.desk.file.read_text("utf-8").splitlines())
    assert set(look) == {"at", "do", "s", "w"}
    assert (keep["do"], keep["s"], keep["w"]) == ("keep", keys, "equal_vol")
    assert keep["names"] == [f"{POOL} 示例旧账", "IDEA-902 只做多"]
    assert keep["weights"] == dict.fromkeys(keep["names"], 0.5)
    assert (keep["first"], keep["last"]) == (FIRST, "2019-12-31")
    assert keep["months"] == 84
    assert keep["commit"] == "abc123def456" and keep["looked"] == 1
    t = worked(world, POOL, LONG).table
    for line in ("basket", "pool"):
        assert keep[line]["sharpe"] == pytest.approx(t.at[line, "sharpe"], abs=1e-4)
    assert keep["sold"] is None  # no book of it has a replay
    text = seen(ask(world, f"go=1&s={POOL}&s={LONG}"))
    shown = f"篮子的夏普 {keep['basket']['sharpe']:.2f}，最大回撤 {100 * keep['basket']['max_dd']:.1f}%"
    assert shown in text and "已存下，拿掉" in text and "同样波动 2013–2019" in text
    # it is on the list whatever is ticked, and its name leads back to it
    other = ask(world, "go=1")
    # never broken over two lines
    for whole in (keep["at"][:10], "2013–2019", *keep["names"]):
        assert f'<span class="rh-nw">{whole}</span>' in other
    again = f"/basket?go=1&amp;w=equal_vol&amp;s={POOL}&amp;s={LONG}"
    assert f'href="{again}"' in other
    assert '<div class="rh-bkkept">' in other  # with widths of its own
    assert send(world, "drop", keys) == (200, {"ok": True, "new": True})
    assert send(world, "drop", keys) == (200, {"ok": True, "new": False})
    assert "还没有存过" in seen(ask(world))
    assert len(world.desk.file.read_text("utf-8").splitlines()) == 3  # only added to


def test_a_kept_basket_keeps_the_replays_number_too(world):
    """The list gives the paper's number and the one by whole shares side by side; a line kept before has a dash there."""
    send(world, "keep", [POOL, LONG], "equal_money")
    replayed(world.data, "signal_runs/sig_902/h1", top_25=TOP - 0.10 / 252)
    send(world, "keep", [POOL, LONG])
    kept = [json.loads(x) for x in world.desk.file.read_text("utf-8").splitlines()]
    before, after = (x for x in kept if x["do"] == "keep")
    r = worked(world, POOL, LONG)
    assert after["sold"] == pytest.approx(r.sold, abs=1e-4)
    assert after["sold"] < after["basket"]["sharpe"] and before["sold"] is None
    before.pop("sold")  # as every line was written until the number was added
    lines = "".join(json.dumps(x) + "\n" for x in (before, after))
    world.desk.file.write_text(lines, "utf-8")
    text = seen(ask(world).replace("<wbr>", "")).split("存下的篮子")[-1]
    assert "年份 夏普（纸面） 按逐股回放 当时的池子 最大回撤 " in text
    for x, sold in ((after, f"{r.sold:.2f}"), (before, "—")):
        paper, pool = x["basket"]["sharpe"], x["pool"]["sharpe"]
        way = bk.WEIGHTINGS[x["w"]].zh
        assert f" {way} 2013–2019 {paper:.2f} {sold} {pool:.2f} -" in text


def test_a_weighting_under_its_old_name_is_still_found(world):
    """最分散 was called least_vol first. An address or a line of the file with that word is the same basket; the file stays
    as it was written."""
    old, new = "least_vol", "most_diversified"
    line = {"at": "2026-12-23T10:00:00+0800", "s": [LONG, POOL], "w": old}
    file = world.desk.file
    file.parent.mkdir(parents=True)
    kept = [{**line, "do": "look"}, {**line, "do": "keep", "names": ["甲", "乙"]}]
    file.write_text("".join(json.dumps(x) + "\n" for x in kept), "utf-8")
    html = ask(world, f"go=1&w={old}&s={POOL}&s={LONG}")
    assert re.search(rf'value="{new}"[^>]* selected', html)
    text = seen(html)
    assert "已存下，拿掉" in text and "到现在看过 1 个不同的篮子" in text
    assert "甲 、 乙 最分散 " in text and f"/basket?go=1&amp;w={new}&amp;s={LONG}" in html
    assert send(world, "look", [POOL, LONG], new)[1]["new"] is False
    assert send(world, "drop", [POOL, LONG], new)[1]["new"] is True
    assert "还没有存过" in seen(ask(world))
    words = [json.loads(x)["w"] for x in file.read_text("utf-8").splitlines()]
    assert words == [old, old, new]


def test_a_kept_basket_can_go_after_its_strategy_has_left_the_shelf(world):
    send(world, "keep", [POOL, LONG])
    world.v.covers.pop("IDEA-902")
    assert send(world, "keep", [LONG]) == (400, {"why": "有的策略不在货架上"})
    assert send(world, "drop", [POOL, LONG]) == (200, {"ok": True, "new": True})


def looks(world):
    lines = world.desk.file.read_text("utf-8").splitlines()
    return [x for x in map(json.loads, lines) if x["do"] == "look"]


def reported(html):
    """The basket the page's own script reports as looked at: the attribute it reads, or nothing."""
    found = re.search(r'data-look="([^"]+)"', html)
    return found and json.loads(unescape(found[1]))


def test_the_count_is_of_different_baskets(world):
    three = [POOL, LONG, SHORT]
    for keys, method, new in (
        ([POOL, LONG], "equal_vol", True),
        ([LONG, POOL], "equal_vol", False),  # the same basket
        ([POOL, LONG], "equal_risk", False),  # of two, each at one volatility: half
        ([POOL, LONG], "most_diversified", False),  # and half again
        ([POOL, LONG], "equal_money", True),  # another weighting is another basket
        ([LONG], "equal_risk", False),  # by itself it is the pool with it
        (three, "equal_vol", True),
        (three, "equal_risk", True),  # of three they are not the same any more
        (three, "most_diversified", True),
    ):
        assert send(world, "look", keys, method)[1]["new"] is new, (keys, method)
    assert len(looks(world)) == 5
    again = seen(ask(world, f"go=1&w=most_diversified&s={POOL}&s={LONG}"))
    assert "到现在看过 5 个不同的篮子" in again
    sixth = seen(ask(world, f"go=1&w=equal_risk&s={POOL}&s={SHORT}"))
    assert (
        "到现在看过 6 个不同的篮子（同样几条换一种分配，也算另一个；只有两条时，前三种办法结果一样，只算一个）。看得越多，最好的那个"
        "越可能只是运气；哪个篮子要写成卡片，这个数要算进它的试验次数。"
    ) in sixth
    # why: the money the first three give two strategies is the same, however alike they are
    keys = ["equal_vol", "equal_risk", "most_diversified", "equal_money"]
    assert list(bk.WEIGHTINGS) == keys
    f = worked(world, POOL, LONG).frame
    halves = [bk.basket(f, k).weights.to_numpy() for k in keys[:3]]
    assert np.allclose(halves, 0.5, atol=1e-6)


def test_a_basket_kept_under_one_of_two_like_weightings_is_found_under_its_own_name(
    world,
):
    """The count joins the two; the list of what was kept does not."""
    assert send(world, "keep", [POOL, LONG], "equal_risk")[1]["new"] is True
    assert "已存下，拿掉" in seen(ask(world, f"go=1&w=equal_risk&s={POOL}&s={LONG}"))
    assert "已存下，拿掉" not in seen(ask(world, f"go=1&s={POOL}&s={LONG}"))
    assert send(world, "keep", [POOL, LONG])[1]["new"] is True
    assert len(looks(world)) == 1


def test_one_strategy_outside_the_pool_counts_as_the_pool_with_it(world):
    """Its page shows what the pool becomes with it: that is a look, and the same one as ticking both."""
    alone, both = f"go=1&s={LONG}", f"go=1&s={POOL}&s={LONG}"
    assert reported(ask(world, alone)) == reported(ask(world, both))
    assert reported(ask(world, alone)) == {"s": [LONG, POOL], "w": "equal_vol"}
    text = seen(ask(world, alone))
    assert "只勾一条，也等于看了它和池子放在一起的结果，算看过一个篮子。到现在看过 1 个不同的篮子" in text
    # what the script sends, and the one key by itself, are the same line in the file
    for keys in ([LONG, POOL], [LONG]):
        assert send(world, "look", keys)[0] == 200
    assert [x["s"] for x in looks(world)] == [[LONG, POOL]]
    assert "到现在看过 1 个不同的篮子" in seen(ask(world, both))
    # only the pool itself is not counted
    html = ask(world, f"go=1&s={POOL}")
    assert reported(html) is None and send(world, "look", [POOL])[1]["new"] is False
    assert "勾的都在现有池子里，不算新的篮子，看了不计数。" in seen(html)
    assert "这个数" not in seen(html) and len(looks(world)) == 1
    # with no pool there is nothing it was read against
    world.v.pool = []
    html = ask(world, alone)
    assert reported(html) is None and "也没有池子可以比，看了不计数" in seen(html)
    assert send(world, "look", [LONG])[1]["new"] is False


def test_keeping_a_basket_nobody_reported_counts_it_too(world):
    """The page's report of a look can get lost; the kept basket was looked at all the same."""
    send(world, "keep", [LONG])
    look, keep = map(json.loads, world.desk.file.read_text("utf-8").splitlines())
    assert (look["do"], look["s"]) == ("look", [LONG, POOL])
    assert (keep["do"], keep["s"], keep["looked"]) == ("keep", [LONG], 1)
    send(world, "keep", [POOL])  # the pool itself: kept, and still no look
    assert len(looks(world)) == 1
    assert (
        json.loads(world.desk.file.read_text("utf-8").splitlines()[-1])["looked"] == 1
    )


# ---------------------------------------------------------------- numbers that may not leave this computer
def test_a_run_with_a_withheld_mark_says_so_wherever_its_numbers_stand(world):
    """The mark is WITHHELD.md in the run's spec folder, as the home page's own reader found it: no list of cards here."""
    query = f"go=1&all=1&s={POOL}&s=IDEA-903"
    assert basket.PRIVATE not in ask(world, query)
    fold = f"怎么算的 · {basket.PRIVATE}"  # it gives numbers too, and stands outside the panels
    spec = pipeline.Spec("cond_903", "signals/cond_903", "clear", "", True)
    world.v.rows[2].specs = [spec, pipeline.Spec("other", "signals/other", "", "")]
    on = shelved(world)
    assert [i.key for c in on.values() for i in c.items if i.private] == ["IDEA-903"]
    shelf_line = on["rest", "IDEA-903"]
    drawn = basket._line_html(shelf_line, set(), page.Links())
    assert drawn.count(basket.PRIVATE) == 1
    html = ask(world, query)
    assert f"IDEA-903：{basket.PRIVATE}。" in seen(html) and fold in seen(html)
    assert (
        f"--private: '{basket.PRIVATE}'" in html
    )  # and on every panel's head, for a picture of one
    without = ask(world, f"go=1&all=1&s={POOL}&s={LONG}")
    assert "--private:" not in without and fold not in seen(without)
    # the kept list goes by the mark of the day, and keeps it when the strategy has left the shelf
    send(world, "keep", [POOL, "IDEA-903"])
    send(world, "keep", [POOL, LONG])
    kept = lambda: seen(ask(world)).split("存下的篮子")[-1]  # noqa: E731
    assert kept().count(basket.PRIVATE) == 1
    world.v.covers.pop("IDEA-903")
    assert kept().count(basket.PRIVATE) == 1


def test_a_mark_is_taken_from_the_runs_own_spec_or_from_any_of_the_cards():
    held, free = (pipeline.Spec(k, k, "", "", k == "held") for k in ("held", "free"))
    row_ = row("IDEA-909", "", "")
    row_.specs = [held, free]
    assert basket._withheld(row_, "held@h1") and not basket._withheld(row_, "free@h1")
    assert basket._withheld(
        row_, "review_20190101"
    )  # names no spec: the careful answer
    assert not basket._withheld(None, "held@h1")


def test_a_withheld_member_of_the_pool_marks_every_result(world):
    """The pool's column stands in every result, ticked or not."""
    world.v.rows[0].specs = [pipeline.Spec("x", "x", "", "", True)]
    html = ask(world, f"go=1&s={LONG}")
    assert f"{POOL} 示例旧账：{basket.PRIVATE}。" in seen(html)


def test_a_line_that_cannot_be_read_is_counted_not_hidden(world):
    send(world, "keep", [POOL, LONG])
    good = {"do": "keep", "s": ["a", "b"], "w": "equal_vol"}
    bad = [
        {"s": "abc"},
        {"s": []},
        {"s": [1]},
        {"w": 5},
        {"do": ["keep"]},
        {"names": 5},
        {"names": [None]},
        {"basket": "abc"},
        {"pool": {"sharpe": "x"}},
        {"sold": "x"},
        {"sold": [0.4]},
        {"sold": ""},
        {"sold": []},
        {"sold": True},
        {"basket": {"sharpe": ""}},
    ]
    with open(world.desk.file, "a", encoding="utf-8") as f:
        f.write("{half\n5\n" + "".join(json.dumps({**good, **b}) + "\n" for b in bad))
        f.write(json.dumps({**good, "w": "a method of old times"}) + "\n")
    text = seen(ask(world))
    assert f"存篮子的文件里有 {len(bad) + 2} 行读不出来" in text
    assert "IDEA-902 只做多" in text and "a method of old times" in text


def test_a_line_cut_short_costs_only_itself(world):
    """A full disk or a power cut can end the file anywhere, inside a Chinese letter too, and a hand edit without a line
    end: the lines before it stay, and the next one starts afresh."""
    send(world, "keep", [POOL, LONG])
    whole = world.desk.file.read_bytes()
    line = whole.splitlines()[-1]
    more = {"do": "look", "s": ["x"], "w": "equal_vol"}
    for cut in range(1, len(line)):
        world.desk.file.write_bytes(whole + line[:cut])
        world.desk._append(more)
        got, lost = world.desk.lines()
        assert (len(got), lost) == (3, 1), cut
    world.desk.file.write_bytes(whole[:-1])
    world.desk._append(more)
    assert (len(world.desk.lines()[0]), world.desk.lines()[1]) == (3, 0)


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"not json",
        b"\xff\xfe",
        b"[]",
        b'{"s": ["M-900"]}',
        b'{"s": ["M-900"], "w": "equal_vol", "note": "x"}',
        b'{"s": ["M-900"], "w": "magic"}',
        b'{"s": ["M-900"], "w": ["equal_vol"]}',
        b'{"s": [], "w": "equal_vol"}',
        b'{"s": "M-900", "w": "equal_vol"}',
        b'{"s": ["M-900", "M-900"], "w": "equal_vol"}',
        b'{"s": [1], "w": "equal_vol"}',
        b'{"s": [["M-900"]], "w": "equal_vol"}',
        json.dumps({"s": [f"k{i}" for i in range(13)], "w": "equal_vol"}).encode(),
        b'{"s": ["../../etc/passwd"], "w": "equal_vol"}',
    ],
)
def test_a_body_that_is_not_a_basket_is_refused(world, body):
    for what in ("look", "keep"):
        assert world.app.post(f"/basket/{what}", body)[0] == 400
    assert not world.desk.file.exists()


def test_years_that_do_not_meet_are_refused_with_the_reason(world):
    old = pd.bdate_range("2001-01-01", "2006-12-29")
    run = screen(world.data, "sig_907", signal=made_up(1, 0.2, 0.1, old))
    world.v.rows.append(row("IDEA-907", "很早的", "fail"))
    world.v.covers["IDEA-907"] = curves.Reader(world.data).signal_run(run, "IDEA-907")
    status, told = send(world, "keep", [POOL, "IDEA-907.ls"])
    assert status == 400 and "共同的年份" in told["why"]
    assert "算不了" in seen(ask(world, f"go=1&all=1&s={POOL}&s=IDEA-907.ls"))


RUN_THE_SCRIPT = """
const html=require('fs').readFileSync(0,'utf8');
const look=html.match(/data-look="([^"]*)"/)[1].replace(/&quot;/g,'"');
const el={addEventListener(){},querySelector:q=>q==='[data-look]'?{getAttribute:()=>look}:null};
global.window={fetch:1};global.document={getElementById:()=>el};
global.fetch=(url,o)=>{console.log(JSON.stringify([url,o]));return new Promise(()=>{});};
(0,eval)(process.argv[1]);
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_script_sends_what_the_server_takes(world):
    """Opening the page: the request its script makes, sent over the wire as a browser would."""
    told = subprocess.run(
        ["node", "-e", RUN_THE_SCRIPT, basket.SCRIPT],
        input=ask(world, f"go=1&s={POOL}&s={LONG}"),
        capture_output=True,
        text=True,
        check=True,
    )
    url, sent = json.loads(told.stdout)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
    port = httpd.server_address[1]
    httpd.RequestHandlerClass = server._handler(world.app, port)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    here = f"http://127.0.0.1:{port}"
    req = urllib.request.Request(
        here + url,
        sent["body"].encode(),
        {**sent["headers"], "Origin": here},
        method=sent["method"],
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            assert json.loads(r.read()) == {"ok": True, "new": True}
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert set(looks(world)[0]["s"]) == {POOL, LONG}


def test_only_a_page_of_this_server_can_write(world):
    """Over the wire: the host, the page's own origin, the header another site cannot set, the type and the size."""
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
    port = httpd.server_address[1]
    httpd.RequestHandlerClass = server._handler(world.app, port)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    good = {
        "Host": f"localhost:{port}",
        "Origin": f"http://localhost:{port}",
        "Content-Type": "application/json",
        "X-Research-Home": "basket",
    }
    body = json.dumps({"s": [POOL, LONG], "w": "equal_vol"}).encode()

    def told(path="/basket/keep", data=body, **headers):
        sent = {k: v for k, v in {**good, **headers}.items() if v}
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}{path}", data, sent, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as exc:
            exc.read()
            return exc.code

    try:
        assert told(Origin="https://evil.example") == 403
        assert told(Origin="null") == 403
        assert told(Origin="") == 403
        assert told(Host=f"evil.example:{port}") == 403
        # its own origin under a name this server does not answer to
        away = f"evil.example:{port}"
        assert told(Host=away, Origin=f"http://{away}") == 403
        assert told(**{"X-Research-Home": ""}) == 403
        assert told(**{"Content-Type": "text/plain"}) == 403
        assert told(data=b" " * (server.MOST_BYTES + 1)) == 413
        assert told(data=b"") == 413
        assert told(data=b"{}") == 400
        for path in (
            "/",
            "/basket",
            "/basket/promote",
            "/home/state",
            "/basket/keep/x",
        ):
            assert told(path) == 404, path
        assert not world.desk.file.exists()
        assert told() == 200
        assert [json.loads(x)["do"] for x in world.desk.file.open()] == ["look", "keep"]
        # the page's own script records a look, so another site may not load the page in a frame
        for path in ("/basket", "/%62asket", "/basket/"):  # one page, however written
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}{path}?part=1", timeout=60
            ) as r:
                assert r.status == 200
                assert r.headers["Content-Security-Policy"] == server.FRAMES, path
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_the_list_file_is_not_served_and_can_be_put_elsewhere(world, monkeypatch):
    send(world, "keep", [POOL, LONG])
    assert world.desk.file == world.data / "strategy_baskets/baskets.jsonl"
    for path in (
        "/strategy_baskets/baskets.jsonl",
        "/data/strategy_baskets/baskets.jsonl",
        "/research_browser/../strategy_baskets/baskets.jsonl",
    ):
        assert world.app.get(path)[0] == 404
    assert "data/strategy_baskets/" in (ROOT / ".gitignore").read_text("utf-8")
    elsewhere = world.root / "mine.jsonl"
    monkeypatch.setenv("RESEARCH_BASKETS_FILE", str(elsewhere))
    assert basket.Desk(world.home, world.data).file == elsewhere


def test_git_never_sees_the_list_even_where_nothing_ignores_it(world, monkeypatch):
    """The repository is public and the list can hold licensed numbers; the checkout the data live in can be an old one."""
    pages.git(world.root, "init", "-q")
    send(world, "keep", [POOL, LONG])
    status = ["git", "status", "--porcelain", "--untracked-files=all"]
    told = subprocess.run(
        status, cwd=world.root, capture_output=True, text=True, check=True
    ).stdout
    assert world.desk.file.exists() and "strategy_baskets" not in told
    assert "signal_runs" in told  # git does look into data/
    # and the guard comes back when it is lost, or was left empty by a full disk
    guard = world.desk.file.parent / ".gitignore"
    for spoil in (guard.unlink, lambda: guard.write_text("")):
        spoil()
        world.desk._append({"do": "look"})
        assert guard.read_text() == "*\n"
    # a folder that was there before is somebody's: no .gitignore is put into it
    there = world.root / "notes"
    there.mkdir()
    monkeypatch.setenv("RESEARCH_BASKETS_FILE", str(there / "mine.jsonl"))
    basket.Desk(world.home, world.data)._append({"do": "look"})
    assert [f.name for f in there.iterdir()] == ["mine.jsonl"]


# ---------------------------------------------------------------- with the real home page behind it
def test_a_card_and_the_pool_reach_the_shelf_from_the_records(tmp_path, monkeypatch):
    """A made-up repository and ledger, read as the page reads the real ones; keeping a basket changes neither."""
    monkeypatch.setenv("RESEARCH_LEAD_DIR", str(tmp_path / "lead"))
    monkeypatch.delenv("RESEARCH_BASKETS_FILE", raising=False)
    repo, db, data = tmp_path / "repo", tmp_path / "l.db", tmp_path / "data"
    repo.mkdir()
    pages.git(repo, "init", "-q", "-b", "main")
    files = dict(pages.FILES)
    pick = "*pool pick:* 2026-12-19 · the owner counts it as passed; alone it is weak."
    files = pages.with_card_line(files, "209", pick)
    head = "card-209 — title\n**status: "
    files[pipeline.IDEAS] = files[pipeline.IDEAS].replace(
        head + "unvalidated", head + "screened-pass"
    )
    files[
        "alpha_research/research/pool/book_v1/manifest.yaml"
    ] = "strategy_id: book_v1\nidea_ids: [IDEA-208]\n"
    spec = "alpha_research/research/signals/sig_209"
    files[f"{spec}/signal.yaml"] = "signal_id: sig_209\nidea_ids: [IDEA-209]\n"
    files[f"{spec}/WITHHELD.md"] = "Made up.\n"
    pages.commit(repo, files, "cards (#1)")
    pool = [
        (1, "book_v1", "candidate", "sig_208@h1", "", "[]", "2026-12-01", "2026-12-01")
    ]
    pages.make_db(db, pages.LEDGER, pool)
    lake(tmp_path)
    for signal_id, spec, daily in (("sig_208", "h1", BOTH), ("sig_209", "h3", TOP)):
        screen(data, signal_id, signal=daily, long_flat=daily)
        folder = data / "signal_runs" / signal_id
        if spec != "h1":
            (folder / "h1").rename(folder / spec)
    home = state.Home(repo, db, ref="main", data=data)
    app = server.App(home, data, tmp_path / "reports")
    before = db.read_bytes()
    on = {(c.tier, c.card) for c in app.basket.cards(home.view(pages.NOW))}
    assert on == {("pool", "IDEA-208"), ("pass", "IDEA-209"), ("base", "")}
    text = app.get("/basket")[2].decode()
    assert ticked(text) == ["book_v1.long", "IDEA-209.long"]
    # the committed mark in its spec folder reaches the line and the result, and only that card's
    assert f"IDEA-209 只做多：{basket.PRIVATE}。" in seen(text)
    items = [i for c in app.basket.cards(home.view(pages.NOW)) for i in c.items]
    assert {i.key for i in items if i.private} == {"IDEA-209.long", "IDEA-209.ls"}
    # one click from the page of a card that passed, straight to the result. Not from one that failed, and not from one
    # in the pool: the pool beside itself answers nothing
    for card, there in (("IDEA-209", True), ("IDEA-208", False), ("IDEA-205", False)):
        link = f'<a href="/basket?card={card}#rh-bkout">放进篮子看</a>'
        html = app.get(f"/topic/{card}")[2].decode()
        assert (link in html) is ("放进篮子看" in html) is there, card
    assert 'id="rh-bkout"' in app.get("/basket?card=IDEA-209")[2].decode()
    body = json.dumps({"s": ticked(text), "w": "equal_vol"}).encode()
    assert app.post("/basket/keep", body)[0] == 200
    assert db.read_bytes() == before and not page.Links().reports
    # the friends' edition (G283) shows the card that passed and nothing of the basket: that is the owner's own tool
    chosen, bad = friends.export(home, tmp_path / "friends", pages.NOW)
    assert {"IDEA-208", "IDEA-209"} <= set(chosen.cards) and bad == []
    out = [p for p in (tmp_path / "friends").rglob("*") if p.is_file()]
    assert "IDEA-209.html" in {p.name for p in out}
    for word in ("篮子", "/basket", "rh-bk"):
        assert [p.name for p in out if word in p.read_text("utf-8")] == [], word
