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
from sklearn.covariance import ledoit_wolf

from alpha_research.backtests.strategies.manifest import StrategyManifest
from alpha_research.portfolio import at_close
from alpha_research.portfolio import basket as bk
from alpha_research.portfolio import held as hd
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

pytestmark = [pytest.mark.unit, pytest.mark.usefixtures("open_booked")]
MARK_FILE = at_close.mark_file  # the real one, before any test stands another in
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


def walked(x: pd.Series) -> pd.Series:
    """One strategy held by the rule, by itself: each month at 10% over its own last 36 months, then 10% over them all."""
    month_of = x.index.to_period("M")
    months = month_of.unique()
    held = []
    for i in range(36, len(months)):
        before = x[(month_of >= months[i - 36]) & (month_of < months[i])]
        held.append(x[month_of == months[i]] * 0.10 / (before.std() * np.sqrt(252)))
    held = pd.concat(held)
    return held * 0.10 / (held.std() * np.sqrt(252))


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
        models={},
    )
    home = FakeHome(v)
    app = server.App(home, data, tmp_path / "reports")
    return SimpleNamespace(
        v=v, home=home, app=app, desk=app.basket, data=data, root=tmp_path
    )


def seen(html: str) -> str:
    """What a reader sees: no tags, no scripts."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S).replace(
        "<wbr>", ""
    )  # a place to break, not seen
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def ticked(html: str):
    return re.findall(r'name="s" value="([^"]+)" data-name="[^"]*" checked', html)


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
    # a card that did not pass says so in the home page's own words
    assert pills[0] == ("pool", basket.LABEL["pool"])
    assert pills[1] == ("pick", basket.LABEL["pick"])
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
        "IDEA-904.ls": ("IDEA-904 多空", "多空，期货", "close", True),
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
    """By the ledger's verdict, among the details of the card's line. A member of the pool stays 已在策略池, and the line
    under it begins with how far it has come. No other place on the page says it a second time: the old book of the pool
    read 评审还没达标 on its line, beside its tick box, in the result and in a table."""
    world.v.pool[0]["verdict"] = world.v.covers["IDEA-901"].verdict = verdict
    line = shelved(world)["pool", "IDEA-901"]
    assert line.pill == ("pool", basket.LABEL["pool"])
    assert line.stage == "候选" + (f"，{said}" if said else "")
    # the card's own page says the same of it, in its own words, and why (G287)
    if said == basket.NOT_CLEARED:
        assert said in pipeline.pass_note([{"state": "candidate", "verdict": verdict}])
    assert line.items[0].what == "总评审的账，只做多"
    html = ask(world, f"go=1&s={POOL}&s={LONG}")
    text = seen(html)
    assert f"总评审的账，只做多，2013 到 2019 年。 {line.stage}。 IDEA-901" in text
    assert text.count(f"{line.stage}。") == 1
    assert len(re.findall("总评审(达|还|的结论)", text)) == bool(said)
    assert f'"desc":"池子里现在有：{POOL} 示例旧账"' in html  # under its curve
    # out of the pool, ticked, so that it stands in the result and in the tables too
    world.v.pool.clear()
    line = shelved(world)["rest", "IDEA-901"]
    assert (line.stage, line.items[0].what) == (said, "总评审的账，只做多")
    text = seen(ask(world, f"go=1&all=1&s=IDEA-901&s={LONG}"))
    assert " IDEA-901 总评审的账，只做多 " in text  # the table of each
    assert len(re.findall("总评审(达|还|的结论)", text)) == bool(said) and said in text


@pytest.mark.parametrize("weight, form", [(0.3, "只做多"), (-0.3, "多空")])
def test_a_reviewed_book_of_futures_takes_margin_and_may_be_short(world, weight, form):
    """A formal review saves which roots its book trades. It is a total return like every review, so all of the bill rate
    comes off; but more of it takes margin, no loan, and what ETFs cannot do, sell short, it can.
    """
    calm = made_up(
        21, 0.5, 0.02
    )  # about five times of it make 10%, which the page says
    calm.iloc[0] = -BILL
    cover = curves.Reader(world.data).review_run(
        review(world.data, "run1", calm), "IDEA-901"
    )
    cover.model, cover.model_name = POOL, world.v.covers["IDEA-901"].model_name
    world.v.covers["IDEA-901"] = cover
    run = world.data / "backtest_runs/run1"
    write(pd.DataFrame({"date": DAYS, "AAA": weight}), run / "weights.parquet")

    def told(**kind):
        manifest = StrategyManifest.model_validate(_payload(**kind))
        (run / "manifest_snapshot.yaml").write_text(manifest.to_yaml(), "utf-8")
        (book,) = shelved(world)["pool", "IDEA-901"].items
        assert np.allclose(book.daily.to_numpy(), calm.iloc[1:].to_numpy(), atol=1e-9)
        r = worked(world, POOL)
        assert r.held.times.sum() > 3  # it moves 2% a year
        assert "评审的账带着现金的利息，扣的本来就是十成" in seen(basket._how(r, 1, ""))
        return book, seen(basket._borrow(r))

    book, text = told(futures_roots=["ES", "CL"], research_only=True)
    assert (book.what, book.held) == (f"总评审的账，{form}，期货", True)
    assert "要靠保证金放大到" in text and "要借钱放大到" not in text and not book.funded
    book, text = told(universe=["SPY", "TLT"])  # the same numbers, held in ETFs
    assert (book.what, book.held) == (f"总评审的账，{form}", weight > 0)
    assert "要借钱放大到" in text and "保证金" not in text and book.funded


def test_a_book_that_sold_short_or_lost_its_weights_is_for_comparison_only(world):
    """ETFs are held long only (DX163), and nobody can hold what was not saved."""
    run = condition(world.data, "cond_906", made_up(9, 0.1, 0.1), short=True)
    reader = curves.Reader(world.data)

    def told():
        cover = reader.signal_run(run, "IDEA-906")
        (book,) = basket.saved_books(cover, reader, "k", "n", "pass")
        r = basket.work([book], [], None, None, "equal_vol")
        return book.what, book.held, seen(" ".join(basket._remarks(r)))

    what, held, text = told()
    assert (what, held) == ("加了门控的账，多空", False)
    assert "「n」只能拿来比较：它要卖空 ETF。" in text
    weights = "signal_runs/cond_906/h1/stages/03_scores/weights_gated.parquet"
    (world.data / weights).unlink()
    what, held, text = told()
    assert (what, held) == ("加了门控的账，持仓没存下来", False)
    assert "「n」只能拿来比较：持仓没存下来，看不出做没做空。" in text and "多空" not in text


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
    The page then reads 36 months of each before the first size.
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
    assert "所以从 2017 年 7 月开始算；到 2019 年 12 月，30 个月" in text
    assert "能比的只有 30 个月，上面的数都很不准。" in text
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
            assert np.allclose(i.daily, whole[form], atol=1e-15)
            assert i.funded == (form in owes)
            paid = saved[form].mean() - i.daily.mean() > 1e-7
            assert paid == (form in owes and a_year == 360), (form, a_year)


def test_a_study_s_days_stand_above_cash_as_the_other_books_do(world):
    """A study's days hold a return and the money held: what the screen left of the bill rate comes off that money."""
    run, saved, _ = screened(
        world.data, "sig_907"
    )  # the screen took DTB3 / 360 a session off
    files = world.data.glob(
        "signal_runs/sig_907/h1/stages/05_portfolio/portfolio_*.parquet"
    )
    names = [
        p.stem[len("portfolio_") :] for p in files if p.stem != "portfolio_equal_weight"
    ]
    days = {
        n: pd.DataFrame(
            {"net": saved["ls" if n == "signal" else "long"], "exposure": 0.5}
        )
        for n in names
    }
    reader = curves.Reader(world.data)
    books = basket.saved_books(
        reader.signal_run(run, "IDEA-907"), reader, "k", "n", "rest", corrected=days
    )
    assert [i.key for i in books] == ["k.long", "k.ls"]
    rest = pd.Series(np.linspace(1.0, 5.0, len(DAYS)), DAYS) / 100 * (1 / 252 - 1 / 360)
    for i in books:
        form = i.key[2:]
        owed = (
            0.5 * rest if form == "long" else 0.0 * rest
        )  # long as much as short borrows nothing
        assert np.allclose(
            i.daily, (saved[form] - owed).dropna().loc[i.daily.index], atol=1e-15
        )
        assert i.no_replay == "改正后的曲线没有回放"
    # a study that computed one book again: the other is not offered from its faulty days
    only = {k: v for k, v in days.items() if k != "signal"}
    books = basket.saved_books(
        reader.signal_run(run, "IDEA-907"), reader, "k", "n", "rest", corrected=only
    )
    assert [i.key for i in books] == ["k.long"]


def test_a_study_s_days_are_read_whole_or_not_at_all():
    files = {
        "a.csv": b"date,net,exposure\n2020-01-02,0.01,1.0\n2020-01-03,-0.02,0.5\n",
        "b.csv": b"date,net\n",
    }

    def blob(path):
        if path not in files:
            raise OSError("gone")
        return files[path]

    read = basket.corrected_days(blob, {"long_flat": "a.csv"})
    assert list(read) == ["long_flat"] and read["long_flat"]["exposure"].tolist() == [
        1.0,
        0.5,
    ]
    for missing in ("c.csv", "b.csv"):  # one file is not there, or lacks a column
        assert (
            basket.corrected_days(blob, {"long_flat": "a.csv", "signal": missing}) == {}
        )


@pytest.mark.parametrize("broken", ["gone", "other book"])
def test_a_screen_that_cannot_be_marked_is_not_offered_and_says_why(
    world, monkeypatch, tmp_path, broken
):
    """G314: a book shown beside the others is marked at the close. One that cannot be is left out, never shown open to
    open or with a part of the bill rate still in it."""
    monkeypatch.setattr(at_close, "mark_file", MARK_FILE)
    monkeypatch.setenv(at_close.CACHE_ENV, str(tmp_path / "at_close"))
    run, _, _ = screened(world.data, "sig_907")
    stages = world.data / "signal_runs/sig_907/h1/stages"
    (file,) = (stages / "05_portfolio").glob("portfolio_top_*.parquet")
    if broken == "gone":
        (stages / "03_scores/scores.parquet").unlink()
    else:  # what the saved scores give is not the book that was saved
        write(pd.read_parquet(file) * 1.01, file)
    reader = curves.Reader(world.data)
    world.v.covers["IDEA-902"] = reader.signal_run(run, "IDEA-902")
    line = shelved(world)["pass", "IDEA-902"]
    assert not any(i.key == LONG for i in line.items)
    assert at_close.NOT_MARKED in line.problem


def test_a_screen_of_rule_set_4_has_nothing_left_to_take_off(world):
    """From screen rule set 4 on a screen takes DTB3 / 252 itself and its record says so: nothing more comes off, whether
    or not the files to build its book again are there."""
    run, saved, _ = screened(world.data, "sig_907", a_year=252)
    folder = world.data / "signal_runs/sig_907/h1"
    record = folder / "signal_eval.json"
    told = {
        **json.loads(record.read_text()),
        "cash_accrual": "sessions_252",
        "zero_target": "full_exit",
    }
    record.write_text(json.dumps(told))
    (folder / "stages/03_scores/scores.parquet").unlink()
    reader = curves.Reader(world.data)
    world.v.covers["IDEA-902"] = reader.signal_run(run, "IDEA-902")
    book = shelved(world)["pass", "IDEA-902"].items[0]
    assert book.key == LONG and not book.banded
    assert np.allclose(book.daily, saved["long"].loc[book.daily.index], atol=1e-15)
    assert "只扣了七成的国库券利率" not in seen(ask(world, f"go=1&s={POOL}&s={LONG}"))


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
    # two members from one card would read alike: each then goes by its own name
    assert {pool[POOL].short, pool["second_v1"].short} == {pool[POOL].name, "second_v1"}
    html = ask(world)
    assert "<b>third_v1</b>" in html  # its own name heads the line
    text = seen(html)
    inside = html.split("池子里现在有：")[1].split('"')[0].split("、")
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
    assert "改和现在的底仓" not in seen(ask(world, asked))  # the pool is that book
    review(world.data, "run2", made_up(21, 0.9, 0.08))
    world.v.pool.append(member("second_v1", "paper", "run2"))
    assert "改和现在的底仓" in seen(ask(world, asked))  # one of two: it is a question again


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
    assert "池子里的 lost_v1（读不出它的曲线），没有算进池子。" in text


def test_a_computer_without_the_lake_still_opens_the_page(world):
    """CI has no data: no bill rate, so nothing that needs one; no SPY, so its cells are empty."""
    shutil.rmtree(world.root / "data_lake")
    world.v.covers["IDEA-901"] = curves.Reader(world.data).review_run(
        {"run": "run1", "at": NOW, "verdict": "REVISE"}, "IDEA-901"
    )
    text = seen(
        ask(world)
    )  # the first open ticks the pool alone, and the pool cannot be read either
    assert "现在读不到现有池子（没有国库券利率，算不出超过现金的收益），没法比。" in text
    text = seen(ask(world, f"go=1&s={LONG}"))
    assert "现在没有池子可以比，只能看这几条自己。" in text
    assert "读不到标普 500 的数据，和它有关的几格是空的" in text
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
    assert "读不出来：" in text and "这就是现有池子：" in text


def test_a_shelf_that_is_not_whole_says_why(world):
    assert "这里不全" not in seen(ask(world))
    world.v.covers_problem = "读不到保存的运行：<b>"
    assert "这里不全：读不到保存的运行：&lt;b&gt;。" in ask(world)
    world.v.covers_problem, world.v.ledger = "", []
    world.v.covers, world.v.pool = {}, []
    assert "这里不全：账本读不到，或者里面是空的。" in seen(ask(world))


def test_the_first_open_ticks_the_pool_alone(world):
    """The pool is ticked and no more: one click adds a card, and the answer is for that one."""
    html = ask(world)
    assert ticked(html) == [POOL]
    text = seen(html)
    assert "<h1>再放一条策略，值不值？</h1>" in html
    assert "这就是现有池子：「池子里的那一条」。 点一条策略，看它值不值得加进来。" in text
    assert "所以从 2016 年 1 月开始算；到 2019 年 12 月，48 个月，样本内。" in text
    assert 'type="radio" name="w"' not in html  # one strategy: nothing to divide
    # the switch starts off: what did not pass is in the page, and not shown
    assert 'class="rh-sbx" id="rh-bkall" name="all" value="1">' in html
    assert (
        ".rh .rh-bkpick .rh-sbx:not(:checked) ~ .rh-bkt-rest { display: none; }" in html
    )


def test_one_way_by_default_and_the_other_only_from_three_strategies(world):
    """风险平分 with any number; 算上相关性 is offered from three on. The two ways fitted to past returns are gone."""
    for query in (f"go=1&s={POOL}", f"go=1&s={POOL}&s={LONG}"):
        html = ask(world, query)
        assert 'type="radio" name="w"' not in html
        assert '<input type="hidden" name="w" value="equal_vol" form="rh-bk">' in html
    html = ask(world, f"go=1&s={POOL}&s={LONG}&s=M-020")
    offered = re.findall(r'<input type="radio" name="w" value="(\w+)"', html)
    assert offered == ["equal_vol", "equal_risk"]
    assert re.findall("<span>(风险平分|算上相关性)</span>", html) == ["风险平分", "算上相关性"]
    assert bk.WEIGHTINGS["equal_vol"].how + "。" in seen(html)
    assert "最分散" not in html and "等本金" not in html
    assert basket.TRIED in seen(html)
    assert bk.WEIGHTINGS[bk.DEFAULT].zh in basket.TRIED


def test_a_cards_own_page_opens_the_basket_with_that_card_and_the_pool(world):
    """``?card=`` is the link 放进篮子看 on a passed card's page: no other passed card comes along."""
    next(r for r in world.v.rows if r.id == "IDEA-904").outcome = "pass"
    other = shelved(world)["pass", "IDEA-904"].items[0].key
    assert ticked(ask(world)) == [POOL]  # nothing but the pool until a click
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
    assert (
        '<input type="hidden" name="w" value="equal_vol" form="rh-bk">' in html
    )  # an old way
    assert "只能比较，不能加：它要卖空 ETF；能放的是只买不卖空的那本。" in seen(html)
    assert "点一条策略，马上看它值不值得加进现有池子。" in seen(ask(world, "go=1"))


def test_a_long_short_book_is_told_once_what_it_is_for(world):
    """By the large sentence; no line under it says it again."""
    r = worked(world, POOL, SHORT)
    sentence, _ = basket._headline(r)
    assert "只能比较，不能加：它要卖空 ETF" in seen(sentence)
    both = seen(sentence + " ".join(basket._remarks(r)))
    assert both.count("要卖空 ETF") == 1
    two = worked(
        world, POOL, SHORT, LONG
    )  # with a second newcomer the headline gives no reason: the remark does
    sentence, _ = basket._headline(two)
    assert seen(sentence + " ".join(basket._remarks(two))).count("要卖空 ETF") == 1
    # nothing on the page is a number of our decisions or a name from the code
    html = seen(ask(world, f"go=1&all=1&s={POOL}&s={SHORT}&s={LONG}&s=IDEA-903"))
    assert not re.search(r"DX\d|n_trials|没通过或还没检验[，。]", html)


def test_an_address_that_names_a_closed_book_opens_whole(world):
    """A kept address stays whole: a book of the closed list opens that list, and nothing of the basket is left out."""
    keys = f"s={POOL}&s=IDEA-903&s=IDEA-904.ls"
    for asked in (f"go=1&{keys}", f"go=1&all=1&{keys}"):
        html = ask(world, asked)
        assert sorted(ticked(html)) == ["IDEA-903", "IDEA-904.ls", POOL]
        assert "没有算进来" not in seen(html)
        assert re.search(r'id="rh-bkall"[^>]* checked', html)
    assert not re.search(r'id="rh-bkall"[^>]* checked', ask(world, f"go=1&s={POOL}"))


def test_several_newcomers_get_one_answer_for_the_whole_basket(world):
    """The large sentence reads the basket against the pool as it reads a single newcomer: by the t of what is left, on
    the worse of paper and whole shares. Under it stands how many could not be held today.
    """
    r = worked(world, POOL, "IDEA-903", "IDEA-904.ls")
    extra, error, _ = bk.beyond_pool(r.lines["basket"], r.lines["pool"])
    assert r.whole[0] / r.whole[1] <= extra / error + 1e-12
    sentence, under = basket._headline(r)
    verdict = basket.ADDS[bk.seen(r.whole[0] / r.whole[1])]
    assert seen(sentence) == f"整个篮子合起来，{verdict}。"
    held = [i for i, _, _ in r.added if i.held]
    assert f"{len(held)} 条卡片还没通过" in seen(under)
    r.whole = (0.05, 0.01)
    assert "看得出有帮助" in basket._headline(r)[0]
    r.whole = (-0.05, 0.01)
    assert "看得出有害" in basket._headline(r)[0]
    r.whole = (0.0, 0.0)
    assert "什么也没有剩下" in basket._headline(r)[1]


@pytest.mark.parametrize(
    "key, how",
    [("IDEA-903", "卡片没通过"), ("IDEA-904.ls", "卡片还没检验")],
)
def test_how_a_card_stands_is_said_once_by_the_answer(world, key, how):
    """A card that did not pass can be looked at, not added: the large sentence says so."""
    r = worked(world, POOL, key)
    sentence, _ = basket._headline(r)
    assert f"先不能加：{how}。" in seen(sentence)
    text = seen(ask(world, f"go=1&all=1&s={POOL}&s={key}"))
    assert text.count(f"先不能加：{how}。") == 1
    # what cannot be held is told so in words of its own, whatever its card's standing
    ((new, a, _),) = r.added
    r.added = [(replace(new, held=False), a, None)]
    held_back = seen(basket._headline(r)[0])
    assert "只能比较，不能加：" in held_back and how not in held_back
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    alone = basket.work([by[key]], [], None, None, "equal_vol")  # no pool, no answer
    assert "现在没有池子可以比，只能看这几条自己。" in seen(basket._headline(alone)[0])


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
    assert '<input type="hidden" name="w" value="equal_vol" form="rh-bk">' in html


def test_a_part_is_the_results_alone(world):
    html = ask(world, f"part=1&go=1&s={POOL}&s={LONG}")
    assert "<form" not in html and "<html" not in html and "存下的篮子" in html
    assert html in ask(world, f"go=1&s={POOL}&s={LONG}")


def test_the_page_shows_the_calculations_own_numbers(world):
    """The basket worked out by hand, month by month, from the saved series, against what the page prints: each strategy
    sized by its own last 36 months, the correlation from all the months before (shrunk), 10% for the whole.
    """
    html = ask(world, f"go=1&s={POOL}&s={SHORT}")
    frame = pd.DataFrame({"old": HELD, "new": BOTH[FIRST:]})
    month_of = frame.index.to_period("M")
    months = month_of.unique()
    whole = (1 + frame).groupby(month_of).prod() - 1
    held = []
    for i in range(36, len(months)):
        before = frame[(month_of >= months[i - 36]) & (month_of < months[i])]
        size = before.std() * np.sqrt(252)
        x = whole.iloc[:i]
        cov, _ = ledoit_wolf((x / x.std()).to_numpy())
        rho = cov[0, 1] / np.sqrt(cov[0, 0] * cov[1, 1])
        times = 0.5 * 0.10 / size / np.sqrt((1 + rho) / 2)  # half the risk each
        held.append(frame[month_of == months[i]] * times)
    sleeves = pd.concat(held)
    daily = sleeves.sum(axis=1)
    # one book ends its day at the open, the other at the close: their volatility together comes from the months
    size = sleeves.std() * np.sqrt(252)
    monthly = (1 + sleeves).groupby(sleeves.index.to_period("M")).prod() - 1
    vol = float(np.sqrt(size @ monthly.corr() @ size))
    daily = daily * 0.10 / vol
    grown = (1 + daily).cumprod()
    deepest = (grown / grown.cummax().clip(lower=1.0) - 1).min()
    shown = {
        k: float(v) for k, v in re.findall(r'data-n="(\w+)" data-v="(-?[\d.]+)"', html)
    }
    assert shown["sharpe"] == pytest.approx(daily.mean() * 252 / 0.10, abs=1e-5)
    assert shown["max_dd"] == pytest.approx(deepest, abs=1e-5)
    assert f"实际波动 {vol:.1%}，目标 10%" in seen(html)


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


@pytest.mark.parametrize("method", ["equal_vol", "equal_risk"])
def test_everything_compared_stands_at_ten_percent_by_the_chosen_method(world, method):
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    pool, mkt = [by[POOL], by[LONG]], basket.market(world.desk.reader)
    r = basket.work([*pool, by[SHORT]], pool, None, mkt, method)
    assert r.method == method
    assert np.allclose(r.table["vol"], 0.10) and np.allclose(r.own["vol"], 0.10)
    clocks = {i.name: i.clock for i in pool}
    alone = bk.basket(r.frame[[i.name for i in pool]], method, clocks)
    assert np.allclose(r.lines["pool"], alone.daily)
    assert r.table.at["pool", "sharpe"] == pytest.approx(
        alone.daily.mean() / alone.daily.std() * np.sqrt(252) / alone.vol_times
    )
    assert f"实际波动 {r.held.vol_before:.1%}，目标 10%" in seen(basket._aside(r))
    html = basket._each(r, page.Links())
    for i in r.chosen:
        cells = seen(html.split(f"<b>{i.short or i.name}</b>")[1].split("</tr>")[0])
        times, risk = r.held.times[i.name], r.held.risk[i.name]
        money = times / r.held.times.sum()
        assert f" {money:.0%} {risk:.0%} {times:.2f} 倍 " in cells
        assert (
            f" {r.own.at[i.name, 'sharpe']:.2f} " in cells
        )  # held by the rule by itself


def test_the_fall_months_stand_beside_the_pools_and_the_trough_is_dated(world):
    r = worked(
        world, POOL, LONG
    )  # the long-only book of this world falls with the market
    bad = r.table["bad"].round(3)
    assert bad["basket"] < bad["pool"]
    ((new, a, real),) = r.added
    row = seen(basket._newcomer(new, a, real, "池子", r.span))
    low = basket._lower(a, real)
    cells = [
        basket._pct(b["bad"]) for b in (low.before, low.little, low.after, low.own)
    ]
    assert f"股市大跌时，平均每月 {' '.join(cells)}" in row
    dates = pd.to_datetime(["2020-01-31", "2020-02-28", "2020-03-31", "2020-04-30"])
    assert basket._trough(pd.Series([0.0, 0.5, -0.5, 0.1], index=dates)) == "2020-03"


def test_a_pair_that_loses_together_when_the_market_falls_is_counted(world):
    """Counted by hand over the months the basket is walked: the correlation in those months can be negative while both
    lose. Each of the two is held by the rule by itself: 10% over its own last 36 months, then 10% over all of them.
    """
    r = worked(world, POOL, LONG)

    month = lambda x: (1 + x).groupby(x.index.to_period("M")).prod() - 1  # noqa: E731
    one, two = (walked(r.frame[n]) for n in r.names)
    market = month(MARKET.reindex(one.index))
    worst = market <= market.quantile(0.10)
    both = (month(one) < 0) & (month(two) < 0)
    n, usual = both[worst].sum(), both[~worst].mean()
    assert 0 < n < worst.sum() == r.bad_months
    text = seen(basket._together(r))
    assert f"标普最差的 {r.bad_months} 个月里，{basket._call(*r.chosen)}一起亏了 {n} 个月" in text
    assert f"（{n / r.bad_months:.0%}）；别的月份是 {usual:.0%}。" in text
    ((new, a, real),) = worked(world, LONG).added  # the same count, against the pool
    assert a.both_lost == n
    three = worked(world, POOL, LONG, SHORT)
    lost = three.down[0]
    x, y = max(combinations(three.names, 2), key=lambda p: lost.at[p])
    who = {i.name: i for i in three.chosen}
    said = f"{basket._call(who[x], who[y])}一起亏了 {lost.at[x, y]:.0f} 个月"
    assert said in seen(basket._together(three))


def test_every_pair_stands_in_the_monthly_table_both_ways_round(world):
    r = worked(world, POOL, LONG, SHORT)
    month = r.corr["month"].values
    table = seen(basket._matrix(r.corr["month"], r.chosen))
    for a, b in combinations(r.names, 2):
        assert table.count(f" {month.at[a, b]:+.2f} ") == 2


def test_few_common_years_are_said(world):
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    late = basket.Item("late", "晚的", "假数据", TOP["2016-01-04":], "close")
    r = basket.work([by[POOL], late], [by[POOL]], None, None, "equal_vol")
    assert r.months == 12  # 48 common months, the first 36 only size the rest
    assert "能比的只有 12 个月，上面的数都很不准。" in seen(" ".join(basket._remarks(r)))
    later = basket.Item("later", "更晚的", "假数据", TOP["2017-01-02":], "close")
    with pytest.raises(bk.BasketError, match="共同的年份只有 36 个月"):
        basket.work([by[POOL], later], [by[POOL]], None, None, "equal_vol")
    long = pd.bdate_range("2010-01-01", "2019-12-31")  # 120 months: 84 are walked
    many = basket.Item("many", "多的", "假数据", made_up(1, 0.5, 0.1, long), "close")
    r = basket.work([many], [], None, None, "equal_vol")
    assert r.months >= bk.SHORT_MONTHS and "很不准" not in seen(
        " ".join(basket._remarks(r))
    )


def test_what_the_days_would_say_is_told_with_its_direction(world):
    """Books of different hours: taken by day, the Sharpe ratio comes out too high or too low. Of one hour: nothing to
    say."""
    r = worked(world, POOL, LONG)
    for times, word in ((1.1, "会算高"), (0.9, "会算低")):
        r.held = replace(r.held, vol_times=times)
        off = f"要是按天算，每份风险赚的{word} {0.1 * r.table.at['basket', 'sharpe']:.2f}。"
        assert off in seen(basket._how(r, 1, ""))
    r.held = replace(r.held, vol_times=1.0005)
    assert "要是按天算" not in seen(basket._how(r, 1, ""))  # nothing to tell
    r.held = replace(r.held, vol_times=1.002)
    assert "要是按天算，每份风险赚的几乎一样。" in seen(basket._how(r, 1, ""))
    assert "每天（会偏向 0：两本账收在不同的时刻）" in seen(basket._together(r))
    near = "改了起点以后是近似"
    assert near in seen(basket._how(r, 1, ""))
    one = worked(world, LONG, SHORT)  # both from open to open
    text = seen(basket._together(one))
    assert "每天" in text and "会偏向 0" not in text
    assert "要是按天算" not in seen(basket._how(one, 1, ""))
    one.times = dict.fromkeys(one.times, 1.0)
    assert near not in seen(basket._how(one, 1, ""))


def test_nothing_after_the_cutoff_reaches_the_page(world):
    late = pd.bdate_range("2018-01-01", "2026-06-30")

    def item(key, seed):
        return basket.Item(key, key, "假数据", made_up(seed, 0.5, 0.1, late), "close")

    r = basket.work(
        [item("a", 1), item("b", 2)], [item("c", 3)], None, None, "equal_vol"
    )
    assert r.span == ("2021-01-01", "2025-09-30")  # the first 36 months only size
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
    """The old book of the pool starts later than the pool's strategy. Its comparison is walked over its own months."""
    said = "两边都有的年份"
    assert said not in seen(ask(world))
    world.desk._base = (world.v.repo.sha, BASE["2015-01-01":])
    pool, base = seen(ask(world, f"go=1&s={POOL}&s={LONG}")).split("改和现在的底仓")
    assert said not in pool  # the pool has all the years
    assert f"这里用的是 2018-01-01 到 2019-12-31，{said}。" in base


def added(own=0.3, line=0.2, t=0.0, before=0.5, after=0.52, extra=0.02, error=0.02):
    """A newcomer beside its hurdle: only the numbers the words are made of are given."""
    books = [defaultdict(lambda: np.nan, sharpe=x) for x in (own, before, after)]
    return SimpleNamespace(
        own=books[0],
        before=books[1],
        after=books[2],
        line=line,
        gap=own - line,
        t=t,
        extra=extra,
        error=error,
    )


def made_item(tier="pass", held=True, state=""):
    return basket.Item("X", "X", "", BOTH, "open", held, tier, state=state)


def test_the_answer_in_words():
    """The answer is the test's and nothing but the test's: three words, and what else must be said with them."""

    def told(i=None, real=None, **numbers):
        return basket._verdict(i or made_item(), added(**numbers), real)

    small = "可是整份放进去，每冒一份风险反而赚得更少，只值得放一小份"
    assert told(t=1.7, after=0.6) == ("看得出有帮助", "")
    # seen to help, and yet a whole share of it would not: said with the answer, not instead of it
    assert told(t=1.7, after=0.4) == ("看得出有帮助", small)
    assert told(t=0.4, after=0.4) == ("看不出有帮助", "")
    assert told(t=0.4, after=0.6) == ("看不出有帮助", "")
    assert told(t=-1.7, after=0.4) == ("看得出有害", "")
    assert told(t=-1.7, after=0.6) == ("看得出有害", "")
    # by the two decimals the page shows: 0.499 after 0.501 is no loss anyone can see
    assert told(t=1.7, before=0.501, after=0.499) == ("看得出有帮助", "")
    # 1.65 errors is where it starts to be seen
    assert (
        told(t=1.64, after=0.6)[0] == "看不出有帮助"
        and told(t=1.66, after=0.6)[0] == "看得出有帮助"
    )
    # however good the numbers, what did not pass or cannot be held is never told to go in. It is said of the card: the
    # test of one that is 没通过 may well have cleared (DX186)
    for numbers in (dict(t=2.6, after=0.9), dict(t=0.4, after=0.4), {}):
        waiting = made_item("rest", state=word_list.RESULT["open"])
        assert told(waiting, **numbers) == ("先不能加", "卡片还没检验")
        failed = made_item("rest", state=pipeline.OUTCOME_ZH["fail"])
        assert told(failed, **numbers) == ("先不能加", "卡片没通过")
        for held_back in (made_item(held=False), made_item("rest", held=False)):
            assert told(held_back, **numbers) == ("只能比较，不能加", "它要卖空 ETF")


def test_level_with_the_hurdle_is_neither_above_nor_below_it():
    """A gap that shows as 0.00 is neither, whichever side of zero it falls on."""
    for own, line in ((0.2004, 0.2), (0.1996, 0.2), (0.204, 0.196), (0.2, 0.2)):
        assert basket._over_line(added(own=own, line=line)) == 0, (own, line)
    assert basket._over_line(added(own=0.21, line=0.2)) == 1
    assert basket._over_line(added(own=0.19, line=0.2)) == -1


def test_a_strategy_held_far_beyond_its_saved_size_is_named_with_how_it_gets_there(
    world,
):
    """Past three times its saved size a line says so: a loan for what is paid for in full, margin for what is not."""

    def item(key, daily, funded=True):
        return basket.Item(key, key, "假数据", daily, "close", funded=funded)

    calm = made_up(11, 0.5, 0.012)  # 10% of risk takes about six times of it
    loud = made_up(12, 0.5, 0.2)
    r = basket.work([item("a", calm), item("b", loud)], [], None, None, "equal_vol")
    now, most = r.held.times["a"], r.held.most["a"]
    assert now > 3 and r.held.most["b"] < 3
    text = seen(basket._borrow(r))
    assert f"为了把波动调到一年 10%，「a」要借钱放大到 {now:.1f} 倍（历史上最多 {most:.1f} 倍）。" in text
    assert "「b」" not in text and "保证金" not in text
    assert "借钱只按国库券利率算，实际会更贵" in seen(basket._how(r, 1, ""))
    r = basket.work([item("x", calm, funded=False)], [], None, None, "equal_vol")
    assert "「x」要靠保证金放大到" in seen(basket._borrow(r))
    # once far beyond and now near its size: both are said
    cut = DAYS < "2016-07-01"
    before, after = made_up(11, 0.5, 0.012, DAYS[cut]), made_up(
        13, 0.5, 0.2, DAYS[~cut]
    )
    r = basket.work(
        [item("c", pd.concat([before, after]))], [], None, None, "equal_vol"
    )
    now, most = r.held.times["c"], r.held.most["c"]
    assert now < 1 < 3 < most
    assert f"「c」现在只拿 {now:.1f} 倍（为了把波动调到一年 10%），历史上最多要借钱放大到 {most:.1f} 倍。" in seen(
        basket._borrow(r)
    )


def test_a_month_in_which_a_strategy_could_not_be_sized_is_told(world):
    """It held only cash for all of the 36 months before: nothing to size it by, so it is not held, and the page says for
    how many months."""
    flat = made_up(12, 0.5, 0.1)
    flat[(flat.index >= "2015-01-01") & (flat.index < "2018-03-01")] = 0.0
    other = made_up(11, 0.5, 0.1)
    items = [
        basket.Item(k, k, "假数据", d, "close") for k, d in (("a", other), ("b", flat))
    ]
    r = basket.work(items, [], None, None, "equal_vol")
    assert r.held.idle["b"] == 3 and r.held.idle["a"] == 0  # 2018-01, 02 and 03
    assert f"有 3 个月，「b」前 {bk.WINDOW} 个月一直空仓，没法定大小，那几个月不拿它。" in seen(basket._borrow(r))
    assert (r.held.path.loc["2018-01":"2018-03", "b"] == 0).all()


def test_the_wide_tables_keep_their_columns_open_on_every_screen():
    """With the widths only in the rules for a phone, a strategy's name broke after every few letters on a desktop."""
    everywhere = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", basket.CSS)
    assert "@media" in basket.CSS and "@media" not in everywhere
    for rule in (
        ".rh .rh-bkbody table { width: auto; min-width: min(100%, 560px); }",
        ".rh .rh-bkbody th { font-size: 13px; white-space: normal; word-break: keep-all; vertical-align: bottom; }",
        ".rh .rh-bkm th { min-width: 86px; }",
    ):
        assert rule in everywhere, rule


def test_every_wide_table_sits_in_a_box_that_slides(world):
    """So on a phone the table slides and the page does not."""
    r = worked(world, POOL, LONG, SHORT)
    html = page.scope(basket._numbers(r, "", page.Links()))
    tables = [m.start() for m in re.finditer("<table", html)]
    assert tables
    assert all(re.search(r'<div class="rh-scroll">$', html[:at]) for at in tables)
    assert ".rh .rh-scroll { overflow-x: auto; }" in page.CSS


def test_a_book_that_finances_itself_is_not_said_to_need_a_loan(world):
    """Shorts that pay for the longs, or futures: more of it takes more margin, no loan."""
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    futures = [i.funded for k, i in by.items() if k.startswith("IDEA-904")]
    assert by[LONG].funded and by[POOL].funded
    assert not by[SHORT].funded and futures == [False]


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
    """On paper the book clears its hurdle. Bought and sold in whole shares it does not, and the answer is the replay's."""
    traded = TOP - 0.12 / 252 + 0.2 * FIXED  # other correlations too
    replayed(world.data, "signal_runs/sig_902/h1", top_25=traded)
    r = worked(world, POOL, LONG)
    ((new, paper, real),) = r.added
    assert (basket._over_line(paper), basket._over_line(real)) == (1, -1)
    assert basket._lower(paper, real) is real
    # worked out by itself: an account is valued at the close, as the pool is, so the two are on one clock
    again = bk.against_pool(
        "new", {"pool": HELD, "new": traded}, basket.market(world.desk.reader)
    )
    assert (real.gap, real.t) == pytest.approx((again.gap, again.t), abs=1e-12)
    for mix in ("little", "after"):
        there, here = (getattr(a, mix)["sharpe"] for a in (real, again))
        assert there == pytest.approx(here, abs=1e-12), mix
    own = walked(traded[FIRST:])
    assert r.real.at[TRADED, "sharpe"] == pytest.approx(
        own.mean() / own.std() * np.sqrt(252), abs=1e-12
    )
    sentence, proofs = basket._headline(r)
    verdict, why = basket._verdict(new, paper, real)
    assert why == "" and seen(sentence) == f"「{new.short}」加进来，{verdict}。"
    assert seen(proofs).strip() == basket._earns(
        new, paper, real
    )  # one sentence, of the version that decides
    two = basket._two  # what the answer rests on stands in the closed block
    text = basket._basis(new, paper, real, False)
    assert f"它自己每份风险至少要赚 {two(real.line)} 才值得放" in text
    assert f"它赚 {two(real.own['sharpe'])}。按小账户实际买卖算。" in text
    assert text in seen(ask(world, f"go=1&s={POOL}&s={LONG}"))
    table = seen(basket._newcomer(new, paper, real, "池子", r.span).replace("<wbr>", ""))
    # both versions stand in the first table; the second one is of the version that decides
    for zh, x in (("纸面", paper), (basket.WHOLE, real)):
        assert f" {zh} {two(x.own['sharpe'])} {two(x.line)} " in table
    cells = " ".join(
        two(x["sharpe"]) for x in (real.before, real.little, real.after, real.own)
    )
    assert f" {basket.WHOLE} 池子 放一小份 放进去以后 它自己 " in table
    assert f" 每份风险赚多少（夏普） {cells} " in table
    assert f"和池子一起动吗（{basket.WHOLE}）" in table
    assert f" 每日 {real.corr['day'].value:+.2f} " in table
    assert f"{paper.corr['day'].value:+.2f}" != f"{real.corr['day'].value:+.2f}"


def test_the_answer_stands_first_and_the_numbers_under_it(world):
    html = ask(world, f"go=1&s={POOL}&s={LONG}")
    order = [
        "rh-bksay",
        "rh-bkproof",
        "rh-bknums",
        "rh-bcw",
        "rh-bksplit",
        "rh-bkacts",
        "rh-bkall",  # the closed blocks; the small print of the numbers is in the second
        "rh-bkaside",
    ]
    at = [html.index(f'class="{name}') for name in order]
    assert at == sorted(at)
    r = worked(world, POOL, LONG)
    sentence, _ = basket._headline(r)
    assert seen(sentence) in seen(html)
    score = seen(basket._score(r))
    for key, show in (
        ("sharpe", basket._two),
        ("max_dd", basket._pct),
        ("bad", basket._pct),
    ):
        assert f" {show(r.table.at['basket', key])} " in score, key
        assert f"现有池子 {show(r.table.at['pool', key])}" in score, key
    # nothing to answer: the pool's own numbers, once
    r = worked(world, POOL)
    sentence, under = basket._headline(r)
    assert seen(sentence).strip() == f"这就是现有池子：{basket._call(*r.pool)}。"
    assert seen(under).strip() == "点一条策略，看它值不值得加进来。"
    assert "这个篮子" not in seen(basket._score(r))
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    alone = basket.work([by[LONG]], [], None, None, "equal_vol")
    assert basket._headline(alone) == ("现在没有池子可以比，只能看这几条自己。", "")
    assert "现有池子" not in seen(basket._score(alone))


def test_the_worse_number_of_the_basket_speaks_first(world):
    """The basket is worked out again with every replay in place of its book. Where that is lower, it is the number that
    stands large, and the paper's stands small beside it."""
    two = basket._two
    r = worked(world, POOL, LONG)
    assert np.isnan(r.sold) and "纸面" not in seen(basket._score(r))
    run, traded = "signal_runs/sig_902/h1", TOP - 0.10 / 252
    replayed(world.data, run, top_25=traded)
    r = worked(world, POOL, LONG)
    again = bk.basket(
        pd.DataFrame({"a": HELD, "b": traded[FIRST:]}), "equal_vol"
    )  # both valued at the close
    sold = again.daily.mean() / again.daily.std() * np.sqrt(252)
    assert r.sold == pytest.approx(sold, abs=1e-12)
    # one newcomer beside the whole pool: the same mix its card works out
    assert r.sold == pytest.approx(r.added[0][2].after["sharpe"], abs=1e-9)
    paper = r.table.at["basket", "sharpe"]
    assert basket._speaks(r) == (r.sold, paper) and round(r.sold, 2) < round(paper, 2)
    assert f" {two(r.sold)} " in seen(
        basket._score(r)
    )  # on top; the paper one is told in the closed block
    # the pool's book has no replay, so its paper returns stand in the whole-share number: said beside it, both times
    assert "夏普，按整股买卖（1 条按纸面）" in seen(basket._score(r))
    assert "每份风险赚多少，按整股买卖（1 条按纸面）" in seen(basket._side_by_side(r))
    note = f"上面那个夏普是按小账户实际买卖算的（两个里取低的），纸面 {two(paper)}。"
    assert note in seen(basket._how(r, 1, ""))
    # it moved by less than the page shows, and a book is better on paper: the replay still speaks
    assert basket._speaks(replace(r, sold=paper + 0.001)) == (paper + 0.001, paper)
    # a replay that is better than the paper does not speak: the worse of the two does
    better = replace(r, sold=paper + 0.2)
    assert basket._speaks(better) == (paper, None)
    assert "上面那个夏普是按小账户实际买卖算的" not in seen(basket._how(better, 1, ""))
    # by itself it is read the same way
    alone = worked(world, LONG)
    assert alone.sold == pytest.approx(alone.real.at[TRADED, "sharpe"], abs=1e-9)
    assert basket._speaks(alone)[0] == alone.sold
    assert "条按纸面" not in seen(basket._score(alone))  # its only book has a replay
    # the sizes are worked out from the replays too, not taken over from the saved books
    replayed(world.data, run, top_25=2 * traded)
    assert worked(world, POOL, LONG).sold == pytest.approx(sold, abs=1e-3)
    # two replays that are their books, valued at one hour, come out better than on paper: nothing to say
    replayed(world.data, run, top_25=TOP)
    replay_file(world.data, "run1")
    r = worked(world, POOL, LONG)
    assert r.sold > r.table.at["basket", "sharpe"]
    assert "纸面" not in seen(basket._score(r))
    # the pool by itself is what its review saved, and that is one number
    r = worked(world, POOL)
    assert r.sold == pytest.approx(r.table.at["basket", "sharpe"], abs=1e-9)


def test_the_pool_of_one_strategy_says_why_its_figure_is_not_that_of_its_record(world):
    """Here the pool is sized again every month; its record held at one size has another Sharpe ratio. Both stand in one
    sentence under the three scales, the second worked out from the saved series over the same months.
    """
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    mkt = basket.market(world.desk.reader)
    x = by[POOL].daily.copy()  # made up: calm and doing well, then four times as loud
    x.loc[:"2017-12-31"] += 0.0004
    x.loc["2018-01-01":] *= 4
    pool = replace(by[POOL], daily=x)

    def one_size(y):
        return f"{y.mean() / y.std(ddof=1) * np.sqrt(252):.2f}"

    r = basket.work([by[LONG]], [pool], None, mkt, "equal_vol")
    here = one_size(walked(x).reindex(r.lines.index))
    kept = one_size(x.reindex(r.lines.index))
    assert here != kept  # or there would be nothing to explain
    said = f"每个月按过去三年的起伏重新定大小，所以夏普是 {here}；一直按同一个大小拿着是 {kept}。"
    assert said in seen(basket._mind(r))
    alone = basket.work([pool], [pool], None, mkt, "equal_vol")  # the pool by itself
    assert "每个月按过去三年的起伏重新定大小" in seen(basket._mind(alone))
    two = basket.work([by[LONG]], [pool, by[SHORT]], None, mkt, "equal_vol")
    none = basket.work([by[LONG]], [], None, mkt, "equal_vol")
    for other in (two, none):  # several strategies, or no pool: no sentence
        assert "重新定大小" not in seen(basket._mind(other))


def test_a_second_beta_is_read_against_the_sp500_at_the_same_volatility(world):
    """The owner's second number, beside the beta to the S&P as it is: the same against the S&P held at 10%, month by month.
    The S&P's own is exactly 1, and the line beside its first says why that one is not.
    """
    r = worked(world, POOL, LONG)
    table = seen(basket._side_by_side(r))
    market = MARKET.reindex(r.lines.index)  # above cash, as the lake's gives it

    def month(x):
        return (1 + x).groupby(x.index.to_period("M")).prod() - 1

    m = month(market)
    first = month(r.lines["market"]).cov(m) / m.var()
    held = month(r.lines["market"])  # the S&P at 10%, month by month
    second = [month(r.lines[k]).cov(held) / held.var() for k in ("basket", "pool")]
    line = r"贝塔，对同样调到 10% 波动的标普 (\S+) (\S+) (\S+)"
    assert re.search(line, table).groups() == (*(f"{v:.2f}" for v in second), "1.00")
    odd = r.table.copy()
    odd[
        "beta"
    ] = 7.0  # the second number is read from the series, not worked out of the first ones
    other = seen(basket._side_by_side(replace(r, table=odd)))
    assert re.search(line, other).groups() == re.search(line, table).groups()
    money = 0.10 / (market.std(ddof=1) * np.sqrt(252))  # one multiple the whole period
    assert f"{first:.2f} 10% 波动下只投约 {money:.0%} 的钱" in table
    assert 0.5 < money < 0.7  # a market of 17% a year, held at 10%
    assert table.index("对真实的标普") < table.index("对同样调到") < table.index("实际波动")
    assert "第二个贝塔同样按月算，只是对着调到 10% 波动的标普" in seen(basket._how(r, 1, ""))
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    blind = basket.work([by[POOL], by[LONG]], [by[POOL]], None, None, "equal_vol")
    without = seen(basket._side_by_side(blind))  # no market data: no second number
    assert "贝塔，对同样调到 10% 波动的标普 — —" in without and "投约" not in without


RUN_THE_BETAS = """
const d = JSON.parse(process.argv[1]), C = BookChartCore;
const of = (k, y) => C.betas(d.dates, {y: y, sharpe: 'excess', vt: d.times[k]}, null, d.market, 0, 0.1, true)[1];
console.log(JSON.stringify(Object.fromEntries(Object.entries(d.lines).map(([k, y]) => [k, of(k, y)]))));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_second_beta_is_the_one_the_shared_chart_under_it_prints(world):
    """One page, one number: the table of the shared chart (G312) stands right under ours, and its own JavaScript, on the
    same series, gives the same second beta.
    """
    from knowledge.shared import book_chart

    r = worked(world, POOL, LONG)
    days = [r.lines.index[0] - pd.Timedelta(days=1), *r.lines.index]

    def grown(x):
        return [1.0, *(1 + x).cumprod()]

    data = {
        "dates": [f"{d:%Y-%m-%d}" for d in days],
        "market": grown(MARKET.reindex(r.lines.index)),  # as it is; the chart scales it
        "lines": {k: grown(r.lines[k]) for k in ("basket", "pool", "market")},
        "times": {
            k: r.times.get(k, 1.0) for k in ("basket", "pool", "market")
        },  # as the page hands them to the chart
    }
    got = subprocess.run(
        ["node", "-e", book_chart._CORE_JS + RUN_THE_BETAS, json.dumps(data)],
        capture_output=True,
        text=True,
        check=True,
    )
    chart = json.loads(got.stdout)
    table = seen(basket._side_by_side(r))
    said = re.search(r"贝塔，对同样调到 10% 波动的标普 (\S+) (\S+) (\S+)", table)
    assert said.groups() == tuple(
        f"{chart[k]:.2f}" for k in ("basket", "pool", "market")
    )


def test_the_closed_block_explains_what_is_shown(world):
    r = worked(world, POOL, LONG)
    text = seen(basket._how(r, 1, ""))
    assert f"全部是样本内的数，只看 {r.span[0]} 到 {r.span[1]}" in text
    assert "再往前的 36 个月只用来定大小，不算进成绩。" in text
    assert "所以同一个数两边会不一样，可能高也可能低。" in text
    beta = f"{r.table.at['basket', 'beta']:.2f}"
    assert f"贝塔：标普涨跌 1%，它平均跟着涨跌百分之几，{beta} 就是 {beta}%" in text
    assert "t 高过 1.65 看得出有帮助，低过 −1.65 看得出有害，中间看不出来。" in text
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    blind = basket.work(
        [by[POOL], by[LONG]], [by[POOL]], None, None, "equal_vol"
    )  # no market data
    assert "它平均跟着涨跌百分之几。标普自己" in seen(basket._how(blind, 1, ""))


def test_why_the_study_of_the_weightings_shows_another_sharpe_ratio(world):
    """It counts by months, this page by days: the pool's ratio both ways, the way to that page, and what it calls a
    tenth of the risk."""
    r = worked(world, POOL, LONG)
    month, here = bk.sharpe_by_months(r.lines["pool"]), r.table.at["pool", "sharpe"]
    assert f"{month:.2f}" != f"{here:.2f}"
    told = basket._how(r, 1, "")
    both = f"同一个池子、同样的年份，按月是 {month:.2f}，这里是 {here:.2f}。"
    assert f"那页的夏普按每月的收益算，这里按每天的：{both}" in seen(told)
    assert "那页的“底仓”是旧底仓（M-010），“一成风险”就是这里的“放一小份”。" in seen(told)
    # the link opens that page, and the page is there under that name
    said = 'href="{}/repo/([^"]+)"[^>]*>“组合和优化器”</a>'
    (path,) = re.findall(said.format(""), told)
    title = (ROOT / unquote(path)).read_text(encoding="utf-8").split("</title>")[0]
    assert title.endswith("<title>组合和优化器 · 参考资料")
    asked = f"go=1&s={POOL}&s={LONG}"
    assert ask(world, asked).count(f'href="/repo/{path}"') == 1
    copy = world.desk.page(world.v, page.Links("http://home"), asked)
    assert re.findall(said.format("http://home"), copy) == [path]
    # no pool: the basket is what is compared
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    r = basket.work([by[LONG]], [], None, None, "equal_vol")
    both = f"按月是 {bk.sharpe_by_months(r.lines['basket']):.2f}，这里是 {r.table.at['basket', 'sharpe']:.2f}。"
    assert f"同一个篮子、同样的年份，{both}" in seen(basket._how(r, 1, ""))


def test_a_curve_better_than_its_replay_is_said_to_be(world):
    """In the table of each strategy, the two numbers side by side; in words for one that is not being judged, whose
    answer would say nothing of it."""
    run = "signal_runs/sig_902/h1"
    replayed(world.data, run, top_25=TOP - 0.10 / 252, signal=BOTH - 0.05 / 252)
    r = worked(world, POOL, LONG, SHORT)
    table = basket._each(r, page.Links())
    rows = [
        seen(table.split(f"<b>{i.short or i.name}</b>")[1].split("</tr>")[0])
        for i in r.chosen
    ]
    assert "没有回放" in rows[0]  # the pool's member has none here
    for i, row in zip(r.chosen[1:], rows[1:]):
        paper, real = (basket._two(x.at[i.name, "sharpe"]) for x in (r.own, r.real))
        assert f" {paper} {real} 5 万美元" in row
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    alone = basket.work([by[LONG]], [], None, None, "equal_vol")
    paper, real = (basket._two(x.at[TRADED, "sharpe"]) for x in (alone.own, alone.real))
    said = f"「{by[LONG].short}」纸面上每份风险赚 {paper}，按整股买卖只有 {real}，按后者看。"
    assert said in seen(" ".join(basket._remarks(alone)))
    replayed(
        world.data, run, top_25=TOP - 0.005 / 252
    )  # a replay close to its book changes no word
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    alone = basket.work([by[LONG]], [], None, None, "equal_vol")
    assert "按后者看" not in seen(" ".join(basket._remarks(alone)))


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
            assert f" {why} " in seen(basket._each(r, page.Links())), why
            assert "没有能用的回放，只有纸面的数：小账户真去买卖会差多少，看不出来。" in seen(basket._how(r, 1, ""))
            assert basket._basis(*r.added[0], False).endswith("只有纸面的数。")
    # an account takes a few days to open: those count as nothing earned
    make(TOP["2013-01-08":])()
    ((_, _, real),) = worked(world, LONG).added
    late = walked(TOP[FIRST:].where(DAYS[1:] >= "2013-01-08", 0.0))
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
    row = (
        basket._each(r, page.Links())
        .split(f"<b>{by[POOL].short}</b>")[1]
        .split("</tr>")[0]
    )
    assert f" {own} {own} 10 万美元，存下来的就是它 " in seen(row)
    ((_, paper, real), _) = r.beside
    assert (
        basket._decides(by[POOL], paper, real) is real
    )  # the pool's member: its saved curve is the replay
    one = seen(
        basket._newcomer(by[POOL], paper, real, "底仓", r.span).replace("<wbr>", "")
    )
    assert "纸面" not in one and f" {basket.WHOLE} 底仓 放一小份 " in one
    assert f"和底仓一起动吗（{basket.WHOLE}）" in one
    basis = basket._basis(
        by[POOL], paper, real, True
    )  # what the answer rests on, in the closed block
    assert basis.startswith("「") and "按小账户实际买卖算。" in basis and "按纸面算" not in basis
    assert "改和现在的底仓" in basket._numbers(r, "", page.Links())
    notes = seen(basket._how(r, 1, ""))
    assert f"第二天开盘成交，付 IBKR 每单的手续费和滑点，研究里叫逐股回放。{basket.BY_CONTRACT * futures}" in notes


def test_a_no_trade_band_is_told_of_the_books_that_have_one(world):
    """By name, and only beside a replay, whose number it helps to explain."""
    run = "signal_runs/sig_902/h1"
    file = world.data / run / "signal_eval.json"
    notes = lambda *keys: seen(basket._how(worked(world, *keys), 1, ""))  # noqa: E731
    replayed(world.data, run, top_25=TOP - 0.10 / 252)
    assert "不交易区间" not in notes(POOL, LONG)
    band = {"no_trade_band": {"fraction_of_equal_slot": 0.25}}
    file.write_text(json.dumps({**json.loads(file.read_text()), **band}))
    said = "「通过的那一条」的纸面账只调到不交易区间的边上："
    assert said in notes(POOL, LONG, SHORT)  # the other book has no replay here
    assert "不交易区间" not in notes(POOL)
    # screen rule set 4 keeps the band but sells a target of zero in full: nothing is left over to tell of
    file.write_text(
        json.dumps({**json.loads(file.read_text()), "zero_target": "full_exit"})
    )
    assert "不交易区间" not in notes(POOL, LONG, SHORT)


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
    row = basket._each(worked(world, POOL), page.Links()).split(f"<b>{book.short}</b>")[
        1
    ]
    assert f" {why} " in seen(row.split("</tr>")[0])


def test_the_worse_of_paper_and_replay_decides():
    """The one that says less for adding it: first what the data can tell apart, then whether all of it raises the pool."""
    helps, unsure = added(t=2.6, after=0.6), added(t=0.4, after=0.6)
    harms, lowers = added(t=-2.6, after=0.4), added(t=2.6, after=0.4)
    smaller = added(t=1.7, after=0.6)
    for paper, real, worse in (
        (helps, unsure, unsure),
        (unsure, helps, unsure),
        (unsure, harms, harms),
        (
            helps,
            lowers,
            lowers,
        ),  # both clear the errors; all of it lowers the pool in one of them
        (helps, smaller, smaller),  # the same words: the smaller t
        (smaller, helps, smaller),
    ):
        assert basket._lower(paper, real) is worse
    assert basket._lower(helps, None) is helps
    # a review's saved curve is its replay, so that is what it is read from, whatever the two say
    traded = replace(made_item(), replay=BOTH)
    assert traded.traded and basket._decides(traded, unsure, helps) is helps
    assert basket._decides(traded, helps, None) is helps
    assert basket._decides(made_item(), unsure, helps) is unsure
    assert basket._verdict(traded, unsure, helps) == ("看得出有帮助", "")


def test_two_books_of_one_card_are_said_to_be_one_idea(world):
    said = "「通过的那一条」「通过的那一条（多空）」是同一个想法的两本账，一起勾等于给它双份的分量。"
    keep = "留下能持有的「通过的那一条」就行。"
    assert said + keep in seen(ask(world, f"go=1&s={POOL}&s={LONG}&s={SHORT}"))
    # where both can be held, as with futures, which one stays is for the reader to say
    two = [
        basket.Item(f"IDEA-9.{k}", k, "假数据", made_up(n, 0.5, 0.1), "close")
        for n, k in enumerate(("long", "ls"))
    ]
    text = " ".join(basket._remarks(basket.work(two, [], None, None, "equal_vol")))
    assert "一起勾等于给它双份的分量。" in text and "就行" not in text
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


def test_every_number_shows_a_true_minus_sign(world):
    """In the page as it comes and as a part of it comes: no hyphen stands where a minus belongs."""
    keys = f"go=1&all=1&s={POOL}&s={LONG}&s={SHORT}"
    for text in (seen(ask(world, keys)), seen(ask(world, f"part=1&{keys}"))):
        assert "−" in text and not basket._SIGN.search(text)


def test_the_chart_is_the_shared_one_with_registered_names(world, tmp_path):
    html = ask(world, f"go=1&s={POOL}&s={LONG}")
    saved = tmp_path / "2026-12-23_IDEA-902_假数据_策略回测.html"
    saved.write_text(html, encoding="utf-8")
    assert book_chart.check_page(saved) is None
    assert 'data-same-vol="open"' in html
    # the curves come in at 10%: there is no saved return to go back to, and nothing about futures' own cash
    text = seen(html)
    assert "原样" not in text and "所有账：已经减掉现金" in text
    # in the compact form of a card's page: what the sentence under the figure says is said there only
    assert '"compact":true' in html.replace(" ", "")
    assert text.count("每条线都放大或缩小到一年 10% 波动，冒的险一样，越陡越好。") == 1
    assert "波动都是" not in text and "并调到一年 10%" not in text
    assert book_chart.EXCESS_WORDS not in text
    r = worked(world, POOL, LONG)
    start_note = f"前三年用来量波动，所以从 2016 年 1 月开始算；到 2019 年 12 月，{r.months} 个月，样本内。"
    assert start_note in text and r.months == 48
    alone = basket.Item("a", "a", "假数据", TOP, "close")
    said = seen(basket._chart(basket.work([alone], [], None, None, "equal_vol"))[0])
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
    assert '<a class="rh-bkkeptlink"' not in ask(world, asked)  # nothing is saved yet
    send(world, "keep", [POOL, LONG])
    assert Buttons(ask(world, asked)).got == [("drop", this)] * 2  # and on the list
    saved = '<a class="rh-bkkeptlink" href="#rh-bkkept">已存 1 个</a>'  # beside the button, into the fold below
    assert saved in ask(world, asked)


def test_reading_never_writes(world):
    for query in ("", f"go=1&s={POOL}&s={LONG}", "part=1&go=1", "go=1&all=1&s=x"):
        ask(world, query)
    for path in ("/basket/keep", "/basket/look", "/basket/drop"):
        assert world.app.get(path)[0] == 404
    assert not world.desk.file.exists() and not world.desk.file.parent.exists()


def test_a_basket_is_kept_with_what_the_page_showed_and_can_be_taken_off(world):
    limited(
        world
    )  # with the pool's limit, as committed, the shelf's lines show their ticks
    keys = [POOL, LONG]
    assert send(world, "look", keys) == (200, {"ok": True, "new": True})
    assert send(world, "keep", keys) == (200, {"ok": True, "new": True})
    assert send(world, "keep", keys[::-1]) == (200, {"ok": True, "new": False})
    look, keep = map(json.loads, world.desk.file.read_text("utf-8").splitlines())
    assert set(look) == {"at", "do", "s", "w"}
    assert (keep["do"], keep["s"], keep["w"], keep["rule"]) == (
        "keep",
        keys,
        "equal_vol",
        "walk36",
    )
    assert keep["names"] == [f"{POOL} 示例旧账", "IDEA-902 只做多"]
    r = worked(world, POOL, LONG)
    assert keep["weights"] == {n: round(float(w), 4) for n, w in r.held.weights.items()}
    assert sum(keep["weights"].values()) == pytest.approx(1, abs=1e-3)
    assert (keep["first"], keep["last"], keep["months"]) == (
        "2016-01-01",
        "2019-12-31",
        48,
    )
    assert keep["commit"] == "abc123def456"
    # this one, and the three others whose ticks stand on the page (903, 904 多空 and the old base book)
    assert keep["looked"] == 4
    for line in ("basket", "pool"):
        assert keep[line]["sharpe"] == pytest.approx(
            r.table.at[line, "sharpe"], abs=1e-4
        )
    assert keep["sold"] is None  # no book of it has a replay
    text = seen(ask(world, f"go=1&s={POOL}&s={LONG}"))
    assert (
        f" {keep['basket']['sharpe']:.2f} " in seen(basket._score(r))
        and "已存下，拿掉" in text
    )
    # it is on the list whatever is ticked, and its name leads back to it
    other = ask(world, "go=1")
    assert "通过的那一条" in seen(other).split("存下的篮子")[-1]
    assert f"{keep['at'][:10]} 存，风险平分，2016–2019" in seen(other)
    again = f"/basket?go=1&amp;w=equal_vol&amp;s={POOL}&amp;s={LONG}"
    assert f'href="{again}"' in other
    assert '<div class="rh-bkkept" id="rh-bkkept">' in other  # with widths of its own
    assert send(world, "drop", keys) == (200, {"ok": True, "new": True})
    assert send(world, "drop", keys) == (200, {"ok": True, "new": False})
    assert "还没有存过" in seen(ask(world))
    assert len(world.desk.file.read_text("utf-8").splitlines()) == 3  # only added to


def test_a_kept_basket_keeps_the_replays_number_too(world):
    """By whole shares where that is lower, with the paper's small beside it; a line kept before the number was added has
    the paper's alone. The old weightings cannot be saved any more."""
    assert send(world, "keep", [POOL, LONG], "equal_money") == (
        400,
        {"why": "内容不是一个篮子"},
    )
    three = [POOL, LONG, SHORT]
    assert send(world, "keep", three, "equal_risk")[0] == 200
    replayed(world.data, "signal_runs/sig_902/h1", top_25=TOP - 0.10 / 252)
    assert send(world, "keep", [POOL, LONG])[0] == 200
    kept = [json.loads(x) for x in world.desk.file.read_text("utf-8").splitlines()]
    before, after = (x for x in kept if x["do"] == "keep")
    r = worked(world, POOL, LONG)
    assert after["sold"] == pytest.approx(r.sold, abs=1e-4)
    assert (
        round(after["sold"], 2) < round(after["basket"]["sharpe"], 2)
        and before["sold"] is None
    )
    before.pop("sold")  # as every line was written until the number was added
    lines = "".join(json.dumps(x) + "\n" for x in (before, after))
    world.desk.file.write_text(lines, "utf-8")
    text = seen(ask(world).replace("<wbr>", "")).split("存下的篮子")[-1]
    assert "每份风险赚多少 当时的池子 最多跌多少" in text
    for x, shown in (
        (after, f"{r.sold:.2f} 纸面 {after['basket']['sharpe']:.2f}"),
        (before, f"{before['basket']['sharpe']:.2f}"),
    ):
        pool, fell = x["pool"]["sharpe"], f"{100 * x['basket']['max_dd']:.1f}%".replace(
            "-", "−"
        )
        assert (
            f" 存，{bk.WEIGHTINGS[x['w']].zh}，2016–2019 {shown} {pool:.2f} {fell} "
            in text
        ), x["w"]


def test_a_weighting_under_its_old_name_is_still_found(world):
    """最分散 and 等本金 left the menu (G293). An address with such a word reads by 风险平分; a line of the file with one says
    it was sized the old way, and the file stays as it was written."""
    old = "most_diversified"
    line = {"at": "2026-12-23T10:00:00+0800", "s": [LONG, POOL], "w": old}
    file = world.desk.file
    file.parent.mkdir(parents=True)
    kept = [{**line, "do": "look"}, {**line, "do": "keep", "names": ["甲", "乙"]}]
    file.write_text("".join(json.dumps(x) + "\n" for x in kept), "utf-8")
    html = ask(world, f"go=1&w={old}&s={POOL}&s={LONG}")
    assert '<input type="hidden" name="w" value="equal_vol" form="rh-bk">' in html
    listed = seen(html).split("存下的篮子")[-1]
    assert "通过的那一条、池子里的那一条 2026-12-23 存，旧办法：最分散，–" in listed
    assert (
        "已存下，拿掉" in seen(html)
        and f"/basket?go=1&amp;w=equal_vol&amp;s={LONG}&amp;s={POOL}" in html
    )
    assert send(world, "look", [POOL, LONG], old) == (400, {"why": "内容不是一个篮子"})
    assert send(world, "drop", [POOL, LONG], old)[0] == 400
    assert (
        send(world, "keep", [POOL, LONG])[1]["new"] is False
    )  # the same strategies: it is on the list
    assert send(world, "drop", [POOL, LONG])[1]["new"] is True
    assert "还没有存过" in seen(ask(world))
    assert [json.loads(x)["w"] for x in file.read_text("utf-8").splitlines()] == [
        old,
        old,
        "equal_vol",
    ]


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
    """A basket is its strategies and its way. With two, each takes half the risk either way, so they are one. The ticks
    under the strategies are shown too, so each of those baskets counts as looked at.
    """
    limited(world)
    three = [POOL, LONG, SHORT]

    def told(*keys):
        html = ask(world, "go=1&" + "&".join(f"s={k}" for k in keys))
        found = re.search(r"到现在看过 (\d+) 个不同的篮子（清单里每条下面的那一行各算看过一个；", seen(html))
        return int(found[1]), "个不同的篮子：看得越多，最好的那个越可能只是运气。" in html

    # before anything is recorded: this page's own, and three others whose ticks stand on the page
    assert told(POOL, LONG) == (4, False)
    for keys, method, new in (
        ([POOL, LONG], "equal_vol", True),
        ([LONG, POOL], "equal_vol", False),  # the same basket
        ([POOL, LONG], "equal_risk", False),  # and half each again
        ([LONG], "equal_risk", False),  # by itself it is the pool with it
        (three, "equal_vol", True),
        (three, "equal_risk", True),  # of three they are not the same any more
    ):
        assert send(world, "look", keys, method)[1]["new"] is new, (keys, method)
    assert len(looks(world)) == 3

    # two baskets of three strategies were recorded: from the sixth on the count stands beside the answer too
    assert told(POOL, LONG) == (6, True)
    assert send(world, "look", [POOL, SHORT])[1]["new"] is True
    assert told(LONG, SHORT) == (8, True)
    assert list(bk.WEIGHTINGS) == ["equal_vol", "equal_risk"]
    r = worked(world, POOL, LONG)
    halves = [bk.basket(r.frame, k).weights.to_numpy() for k in bk.WEIGHTINGS]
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
    limited(world)
    alone, both = f"go=1&s={LONG}", f"go=1&s={POOL}&s={LONG}"
    assert reported(ask(world, alone)) == reported(ask(world, both))
    assert reported(ask(world, alone)) == {"s": [LONG, POOL], "w": "equal_vol"}
    # it, and three others whose ticks stand on the page
    assert "到现在看过 4 个不同的篮子" in seen(ask(world, alone))
    # what the script sends, and the one key by itself, are the same line in the file
    for keys in ([LONG, POOL], [LONG]):
        assert send(world, "look", keys)[0] == 200
    assert [x["s"] for x in looks(world)] == [[LONG, POOL]]
    assert "到现在看过 4 个不同的篮子" in seen(ask(world, both))
    # only the pool itself is not counted
    html = ask(world, f"go=1&s={POOL}")
    assert reported(html) is None and send(world, "look", [POOL])[1]["new"] is False
    assert len(looks(world)) == 1
    # with no pool there is nothing it was read against
    world.v.pool = []
    assert reported(ask(world, alone)) is None
    assert send(world, "look", [LONG])[1]["new"] is False


def test_keeping_a_basket_nobody_reported_counts_it_too(world):
    """The page's report of a look can get lost; the kept basket was looked at all the same."""
    limited(world)
    send(world, "keep", [LONG])
    look, keep = map(json.loads, world.desk.file.read_text("utf-8").splitlines())
    assert (look["do"], look["s"]) == ("look", [LONG, POOL])
    assert (keep["do"], keep["s"], keep["looked"]) == (
        "keep",
        [LONG],
        4,
    )  # with the ticked lines
    send(world, "keep", [POOL])  # the pool itself: kept, and still no look
    assert len(looks(world)) == 1
    assert (
        json.loads(world.desk.file.read_text("utf-8").splitlines()[-1])["looked"] == 4
    )


# ---------------------------------------------------------------- numbers that may not leave this computer
def test_a_run_with_a_withheld_mark_says_so_wherever_its_numbers_stand(world):
    """The mark is WITHHELD.md in the run's spec folder, as the home page's own reader found it: no list of cards here."""
    query = f"go=1&all=1&s={POOL}&s=IDEA-903"
    assert basket.PRIVATE not in ask(world, query)
    spec = pipeline.Spec("cond_903", "signals/cond_903", "clear", "", True)
    world.v.rows[2].specs = [spec, pipeline.Spec("other", "signals/other", "", "")]
    on = shelved(world)
    assert [i.key for c in on.values() for i in c.items if i.private] == ["IDEA-903"]
    shelf_line = on["rest", "IDEA-903"]
    drawn = basket._line_html(shelf_line, set(), page.Links(), {})
    assert drawn.count(basket.PRIVATE) == 1
    html = ask(world, query)
    said = seen(html)
    line = f"IDEA-903：{basket.PRIVATE}。"
    # above the large numbers, and again where the full tables begin
    assert said.count(line) == 2 and said.index(line) < said.index(
        "每冒一份风险赚多少"
    ) < said.rindex(line)
    # and on each heading there and under the chart, for a picture of one part
    assert f'class="rh-bkres rh-bkpriv" style="--private: \'{basket.PRIVATE}\'"' in html
    # its line in the list keeps the mark whatever is ticked; nothing of the results has it
    without = ask(world, f"go=1&all=1&s={POOL}&s={LONG}")
    assert "rh-bkres rh-bkpriv" not in without and line not in seen(without)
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
    listed = text.split("存下的篮子")[-1]
    assert "池子里的那一条、通过的那一条" in listed
    # a way nobody knows now, on a line with no mark of this rule: sized the old way, whatever it was called
    assert " a、b " in listed and listed.count("旧办法：整段年份定大小") == 1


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


def test_every_line_of_the_chart_can_be_hidden(world):
    """G301, the owner's use: a click on a name hides that line. The names stand at every width of screen."""
    html = ask(world, f"go=1&s={POOL}&s={LONG}")
    named = re.findall(r'data-line="b:(\w+)" aria-pressed="true"', html)
    # where the price lake is there, the site's benchmark lines follow the page's own (G312)
    assert [n for n in named if not n.startswith("ref_")] == [
        "basket",
        "pool",
        "market",
    ]
    # the page before kept the names off a wide screen, where the labels at the lines' ends stood for them
    assert not re.search(r"\.bc-key[^{}]*\{[^{}]*display: none", html)


RUN_THE_DRESSING = """
const html=require('fs').readFileSync(0,'utf8');
const short_=html.match(/data-short="([^"]*)"/)[1].replace(/&quot;/g,'"');
const el={style:{},addEventListener(){},querySelectorAll:()=>[],getBoundingClientRect:()=>({top:0}),
  querySelector:q=>q==='.rh-bkpic'?{getAttribute:()=>short_}:null};
const line=(meta,yaxis,y,color)=>({meta,yaxis,x:['2016-01-01','2016-02-01','2016-03-01'],y,line:{color}});
const made=()=>[line('b:basket','y',[1,1.1,1.2],'#1f5fbf'),line('b:basket','y2',[0,-0.02,0],'#1f5fbf'),
  line('b:pool','y',[1,1.3,1.4],'#d97706'),line('b:market','y',[1,0.8,0.9],'#8c8c8c')];
const own=()=>({annotations:[{text:'1 元长成多少'},{text:'从高点跌了多少'}],yaxis:{domain:[0.35,1]}});
let drawn;
const gd={data:made(),layout:own(),_fullLayout:{_size:{h:300}},clientWidth:900,on:(n,f)=>{drawn=f;}};
const set=lay=>{gd.layout.annotations=lay.annotations; gd.layout.yaxis.range=lay['yaxis.range'];};
global.Plotly={update(g,tr,lay,at){at.forEach(n=>Object.assign(g.data[n],tr)); set(lay); drawn();},
  relayout(g,lay){set(lay); drawn();}};
global.window={fetch:1,innerHeight:900,addEventListener(){},Plotly:global.Plotly};
global.document={getElementById:id=>id==='bkchart_fig'?gd:el,querySelector:()=>null};
global.fetch=()=>new Promise(()=>{});
(0,eval)(process.argv[1]);
const state=()=>({labels:gd.layout.annotations.map(a=>a.text.replace(/<[^>]+>/g,'').replace('\u25cf ','')),
  filled:gd.data.filter(t=>t.fill).map(t=>t.meta+'/'+t.yaxis),
  range:(gd.layout.yaxis.range||[]).map(v=>Math.round(v*1000)/1000)});
// a name clicked: the shared chart draws a new list of lines on its own layout
const redraw=hidden=>{gd.data=made().map(t=>hidden.includes(t.meta)?{...t,visible:'legendonly'}:t);
  gd.layout=own(); drawn(); return state();};
const out={all:state(),noBasket:redraw(['b:basket']),marketOnly:redraw(['b:basket','b:pool'])};
drawn(); out.again=state();
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_labels_and_the_fill_follow_the_lines_that_are_shown(world):
    told = subprocess.run(
        ["node", "-e", RUN_THE_DRESSING, basket.SCRIPT],
        input=ask(world, f"go=1&s={POOL}&s={LONG}"),
        capture_output=True,
        text=True,
        check=True,
    )
    out = json.loads(told.stdout)
    this, pool, market = (basket.SHORT[k] for k in ("basket", "pool", "market"))
    fall = "从高点跌了多少"  # the lower panel keeps its label; the upper one's stands in the caption
    assert out["all"] == {
        "labels": [fall, market, this, pool],  # from the lowest end to the highest
        "filled": ["b:basket/y"],
        "range": [0.758, 1.442],
    }
    assert out["noBasket"] == {
        "labels": [fall, market, pool],
        "filled": ["b:pool/y"],
        "range": [0.758, 1.442],
    }
    # the market's line alone: named at its end, on its own range, and not filled
    assert out["marketOnly"] == {
        "labels": [fall, market],
        "filled": [],
        "range": [0.786, 1.014],
    }
    assert out["again"] == out["marketOnly"]


RUN_THE_SCRIPT = """
const html=require('fs').readFileSync(0,'utf8');
const look=html.match(/data-look="([^"]*)"/)[1].replace(/&quot;/g,'"');
const none={addEventListener(){},querySelector:()=>null,querySelectorAll:()=>[]};
const el={...none,style:{},getBoundingClientRect:()=>({top:0}),querySelector:q=>q==='[data-look]'?{getAttribute:()=>look}:null};
global.window={fetch:1,innerHeight:900,addEventListener(){}};
global.document={getElementById:id=>id==='bkchart_fig'?null:el,querySelector:()=>null};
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
    assert ticked(app.get("/basket")[2].decode()) == ["book_v1.long"]  # the pool alone
    both = ["book_v1.long", "IDEA-209.long"]
    text = app.get("/basket?go=1&s=book_v1.long&s=IDEA-209.long")[2].decode()
    assert ticked(text) == both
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
    body = json.dumps({"s": both, "w": "equal_vol"}).encode()
    assert app.post("/basket/keep", body)[0] == 200
    assert db.read_bytes() == before and not page.Links().reports
    # the friends' edition (G283) shows the card that passed and nothing of the basket: that is the owner's own tool
    chosen, bad = friends.export(home, tmp_path / "friends", pages.NOW)
    assert {"IDEA-208", "IDEA-209"} <= set(chosen.cards) and bad == []
    out = [p for p in (tmp_path / "friends").rglob("*") if p.is_file()]
    assert "IDEA-209.html" in {p.name for p in out}
    for word in ("篮子", "/basket", "rh-bk"):
        assert [p.name for p in out if word in p.read_text("utf-8")] == [], word


# ---------------------------------------------------------------- the group that helps the pool (G293 section F)
def limited(world, limit="0.4", faults=None):
    """The pool's limit on correlation, as a committed config would give it; ``faults``: the committed fault table."""
    committed = world.desk.blob
    said = {
        basket.CONFIG: f"gates:\n  candidate_to_paper:\n    max_abs_correlation: {limit}\n"
    }
    if faults is not None:
        said[basket.FAULTS] = faults
    world.desk.blob = (
        lambda repo, path: said[path].encode()
        if path in said
        else committed(repo, path)
    )


def another(world, card, daily, outcome="fail"):
    """One more card on the shelf: a screen with a long-only book ``daily`` and a long-short one. Its book's key."""
    told = screen(
        world.data, "sig_" + card[-3:], signal=made_up(90, 0.1, 0.1), top_25=daily
    )
    world.v.covers[card] = world.desk.reader.signal_run(told, card)
    world.v.rows.append(row(card, f"第 {card[-3:]} 张卡", outcome))
    return f"{card}.long"


def line_of(html, key):
    """The shelf line of the strategy that has the book ``key``."""
    for part in html.split('<li class="rh-bkl">')[1:]:
        line = part.split("</details></li>")[0]
        if f'value="{key}"' in line:
            return line
    raise AssertionError(f"no line has {key}")


def why_of(html, key):
    found = re.search(r'<span class="rh-bkwhy">([^<]*)</span>', line_of(html, key))
    return found[1] if found else ""


def group_of(html):
    """The books of the group, in the order they stand."""
    found = re.search(
        r'<ul class="rh-bkt rh-bkt-fit".*?<p class="rh-bkfitsay">', html, re.S
    )
    lines = found[0].split('<li class="rh-bkl">')[1:] if found else []
    return [
        k
        for x in lines
        for k in re.findall(r'name="s" value="([^"]+)"', x.split("<details")[0])
    ]


def judged(world):
    """What the page's own rule makes of each book against the pool, at the limit of 0.4."""
    cards = world.desk.cards(world.v)
    pool = [i for c in cards for i in c.items if i.tier == "pool"]
    return basket.fits_of(cards, pool, basket.market(world.desk.reader), 0.4, {})


def test_the_group_is_the_books_that_did_not_pass_and_have_all_three_ticks(world):
    good = another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    twin = another(
        world, "IDEA-907", FIXED + made_up(12, 0.0, 0.01)
    )  # moves as the pool's one member does
    limited(world)
    html = ask(world)
    futures = "IDEA-904.ls"  # the test world's futures book has all three too: futures may be sold short
    assert set(group_of(html)) == {good, futures} and twin not in group_of(html)
    assert why_of(html, twin) == "跟着池子一起动"
    said = seen(line_of(html, good))
    assert re.search(r"最深回撤 \d+% → \d+%，一起动 -?0\.\d\d", said)
    assert "✓ 动得不一样" in said and "✓ 回撤不加深" in said and "✓ 收益不拖累" in said
    assert "大小低于 0.4 才算" in said
    assert good not in ticked(html)  # one click adds it: it is not there by itself
    places = [
        html.index(x) for x in ('rh-bkt-pass"', '<h2 class="rh-bkfit">', 'rh-bkt-base"')
    ]
    assert places == sorted(places)  # right under the pool and the ones that passed


def test_the_line_under_the_group_counts_the_books_and_says_failed_only_when_all_did(
    world,
):
    good = another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    limited(world)
    said = seen(
        ask(world)
    )  # three books of cards that did not pass or are open, 903's, 904's and 906's
    assert "从 3 份账里按同一段历史挑出来的，有运气成分；卡片还没有通过，放进策略池前要单独检验一次。" in said
    del world.v.covers[
        "IDEA-904"
    ]  # the open one: what is left in the group did not pass
    html = ask(world)
    assert group_of(html) == [good]
    assert "从 2 份账里按同一段历史挑出来的，有运气成分；卡片还是没通过，放进策略池前要单独检验一次。" in seen(html)


def test_the_book_that_takes_the_most_off_the_deepest_fall_stands_first(world):
    a = another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    b = another(world, "IDEA-907", made_up(13, 4.0, 0.08))
    limited(world)
    fits = judged(world)
    # read from the falls themselves, not from the page's "gain": falls are below zero, the nearer zero the shallower
    after = {k: float(fits[k].a.after["max_dd"]) for k in (a, b)}
    assert abs(after[a] - after[b]) > 1e-3
    assert [k for k in group_of(ask(world)) if k in after] == sorted(
        after, key=after.get, reverse=True
    )


def test_a_book_that_sells_short_is_for_comparison_only_and_never_in_the_group(world):
    told = screen(
        world.data, "sig_906", signal=made_up(11, 2.5, 0.08)
    )  # long-short, of ETFs
    world.v.covers["IDEA-906"] = world.desk.reader.signal_run(told, "IDEA-906")
    world.v.rows.append(row("IDEA-906", "只有多空", "fail"))
    limited(world)
    html = ask(world)
    assert "IDEA-906.ls" not in group_of(html) and why_of(html, "IDEA-906.ls") == "只作比较"


def test_without_the_pools_limit_no_group_is_named(world):
    another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    html = ask(world)  # the test world holds no committed config
    assert group_of(html) == []
    assert "读不到策略池的相关性上限，这一组这次不列。" in seen(html)


def test_the_limit_is_the_one_the_config_says(world):
    good = another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    limited(world, "0.0001")
    html = ask(world)
    assert group_of(html) == [] and why_of(html, good) == "跟着池子一起动"
    assert "大小低于 0.0001 才算" in seen(line_of(html, good))
    assert "份账里，现在没有一份三条都过。" in seen(html)


def test_a_run_with_a_known_fault_is_in_no_group_until_it_is_run_again(world):
    good = another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    limited(
        world,
        faults="- run: sig_906@h1\n  zh: 测试里的旧错\n  fixed: '2020-01-01T00:00:00'\n",
    )  # no offset
    html = ask(world)
    assert (
        good not in group_of(html) and f'value="{good}"' not in html
    )  # it cannot be ticked
    assert "第 906 张卡" in seen(html) and "测试里的旧错" in seen(html)
    named = seen(ask(world, f"go=1&s={POOL}&s={good}"))
    assert (
        "没有算进来：IDEA-906 只做多（测试里的旧错）" in named
    )  # the fault is the reason, not the switch
    folder = world.data / "signal_runs" / "sig_906" / "h1"
    shutil.copytree(folder / "stages", folder / "stages_v2")
    for written, back in (
        ("2019-12-31T23:00:00+00:00", False),
        ("2020-01-02T00:00:00+00:00", True),
    ):
        (folder / "stages_v2" / "manifest.json").write_text(
            json.dumps({"written_at": written})
        )
        assert (
            good in group_of(ask(world))
        ) is back  # run again before the fix it stays out; after it, it is back


CORRECTED = "- run: sig_906@h1\n  zh: 测试里的旧错\n  corrected: {top_25: a/long.csv}\n  note: 曲线改正过\n  told: 旧的看早了几天\n"


def test_a_run_with_a_known_fault_comes_back_with_the_curve_a_study_computed_again(
    world,
):
    key = another(
        world, "IDEA-906", made_up(11, 2.5, 0.08)
    )  # the saved curve, the faulty one
    right = made_up(29, 1.5, 0.08)  # what the study got: another curve altogether
    limited(world, faults=CORRECTED)
    committed = world.desk.blob
    csv = pd.DataFrame({"net": right, "exposure": 1.0}).to_csv().encode()
    world.desk.blob = (
        lambda repo, path: csv if path == "a/long.csv" else committed(repo, path)
    )
    by = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    assert key in by and "IDEA-906.ls" not in by  # only what the study computed again
    assert np.allclose(by[key].daily, right.loc[by[key].daily.index])
    html = ask(world)
    line = seen(line_of(html, key))
    assert "曲线改正过" in line and "旧的看早了几天" in line and "测试里的旧错" not in line


def test_a_corrected_curve_that_cannot_be_read_leaves_the_card_out(world):
    key = another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    limited(world, faults=CORRECTED)  # a/long.csv is in no commit
    html = ask(world)
    assert key not in group_of(html) and f'value="{key}"' not in html
    assert "第 906 张卡" in seen(html) and "测试里的旧错" in seen(html)


def test_the_committed_fault_table_is_whole():
    rows = yaml.safe_load(
        Path(basket.__file__)
        .with_name("basket_faults.yaml")
        .read_text(encoding="utf-8")
    )
    assert rows
    for x in rows:
        assert (
            set(x) <= {"run", "zh", "fixed", "corrected", "note", "told"}
            and x["run"]
            and x["zh"]
        ), x
        assert not x.get("fixed") or datetime.fromisoformat(x["fixed"]).tzinfo, x
        # corrected curves name their books, stand under this repo's studies, and the line and details say so
        for book, file in (x.get("corrected") or {}).items():
            assert book in ("signal", "long_flat") or re.fullmatch(r"top_\d+", book), x
            assert (
                (Path(__file__).parents[2] / file).is_file()
                and x.get("note")
                and x.get("told")
            ), x


def test_a_fault_table_that_cannot_be_read_is_not_read_as_empty(
    world, tmp_path, monkeypatch
):
    another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    assert "dollar_trend_idea051@7c5b5f792e13" in basket.known_faults(
        b"- zh: no run\n"
    )  # the file beside the code
    limited(world, faults="- run: [\n")
    (tmp_path / "basket_faults.yaml").write_text("- zh: no run\n")
    monkeypatch.setattr(basket, "__file__", str(tmp_path / "basket.py"))
    assert basket.known_faults(b"- run: [\n") is None
    html = ask(world)
    assert group_of(html) == []
    assert "这里不全：读不到已知旧错的名单。" in seen(html) and "读不到已知旧错的名单，这一组这次不列。" in seen(html)


def test_the_books_the_group_was_picked_from_count_as_looked_at(world):
    another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    another(world, "IDEA-907", made_up(13, -1.0, 0.08))
    limited(world)
    ticks = {k for k, f in judged(world).items() if isinstance(f, basket.Fit)}
    assert (
        len(ticks) > 3
    )  # every book outside the pool that can be held, the group's and the others
    found = re.search(r"到现在看过 (\d+) 个不同的篮子（", seen(ask(world)))
    assert int(found[1]) == len(ticks)


def test_a_book_that_moves_against_the_pool_is_not_said_to_move_with_it(world):
    mirror = another(world, "IDEA-906", made_up(12, 0.3, 0.01) - FIXED)
    limited(world)
    html = ask(world)
    assert why_of(html, mirror) == "和池子反着动得太紧"
    assert re.search(r"一起动 −0\.9\d，不论正负，大小低于 0\.4 才算", seen(line_of(html, mirror)))


def test_two_numbers_that_print_the_same_under_a_cross_get_the_decimals_that_tell_them_apart():
    a = SimpleNamespace(
        moves=0.4012,
        halves=((-0.2, -0.2), (-0.2712, -0.2740)),
        before={"max_dd": -0.2712, "sharpe": 0.5012},
        after={"max_dd": -0.2740, "sharpe": 0.4988},
        idle=0,
        first="2016-01-31",
        last="2019-12-31",
    )
    said = seen(basket._ticks_html(basket.Fit((False, False, False), a, False), 0.4))
    assert (
        "一起动 0.401，" in said
        and "最深回撤 27.1% → 27.4%" in said
        and "每份风险赚 0.501 → 0.499" in said
    )
    said = seen(
        basket._ticks_html(basket.Fit((True, True, True), a, False), 0.4)
    )  # no cross: as usual
    assert (
        "一起动 0.40，" in said and "最深回撤 27% → 27%" in said and "每份风险赚 0.50 → 0.50" in said
    )


def test_a_pool_member_with_a_known_fault_is_left_out_and_the_page_says_why(world):
    limited(world, faults="- run: run1\n  zh: 测试里的旧错\n")
    html = ask(world, "go=1&s=IDEA-902.long")
    assert "池子里的 IDEA-901（测试里的旧错），没有算进池子" in seen(html)
    assert "点一条策略，马上回答。" in seen(html) and "现有池子已经勾上" not in seen(html)
    assert "现在读不到现有池子（测试里的旧错），没法比。" in seen(ask(world, "go=1"))


def test_nothing_ticked_says_what_a_click_does(world):
    html = ask(world, "go=1")
    text = seen(
        html
    )  # nothing is ticked: what a click does is said once, and the pool is one click away
    assert "点一条策略，马上看它值不值得加进现有池子。" in text and "马上回答" not in text
    assert "恢复成现有池子" in text


def test_a_line_does_not_say_its_own_name_twice():
    assert basket._after_name("买强卖弱", "买强卖弱：过去涨得多的接着买") == "过去涨得多的接着买"
    assert basket._after_name("买强卖弱", "买强卖弱") == ""
    assert basket._after_name("买强", "买强卖弱：过去涨得多的接着买") == "买强卖弱：过去涨得多的接着买"


def test_an_answer_that_looks_to_contradict_itself_is_explained():
    span = ("2016-01-01", "2019-12-31")

    def odd(**numbers):
        a = added(**numbers)
        a.first, a.last = span
        return "".join(basket._odd(made_item(), a, "现有池子", span))

    assert (
        odd(own=0.1, line=0.2, before=0.5, after=0.52) == "放进去反而更高，那是因为现有池子里原来几条的比例也变了。"
    )
    assert "现有池子在亏钱，放进一大份没亏那么多的" in odd(own=0.1, line=0.2, before=-0.2, after=-0.1)
    assert odd(own=0.3, line=0.2, before=0.5, after=0.45) == "放一点点有用，放进去这么多就反而拉低。"
    assert odd(own=0.3, line=0.2, before=0.5, after=0.52) == ""


def test_the_answer_beside_hindsight_and_the_words_about_what_was_run(world):
    html = seen(ask(world, f"go=1&s={POOL}&s=IDEA-902.long"))
    hind = worked(world, POOL, "IDEA-902.long").hind.at["basket", "sharpe"]
    assert f"事后定大小（整段年份都知道时），纸面每冒一份风险赚 {basket._two(hind)}" in html
    assert "事后定大小：同样的办法，可是整段年份一次看全再定大小。只拿来对照，不当答案。" in html
    assert "本页自己不重跑，也不接长" in html
    assert "三个勾和“没通过，但能帮池子分散”那一组，有回放的就用回放，不管高低。" in html


def test_the_three_ticks_are_read_from_the_whole_share_replay_where_there_is_one(world):
    good = another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    limited(world)
    assert "按整股买卖" not in seen(
        line_of(ask(world), good)
    )  # no replay saved: the paper book
    replayed(
        world.data, "signal_runs/sig_906/h1", top_25=made_up(11, -2.5, 0.08)
    )  # in whole shares it lost
    html = ask(world)
    assert good not in group_of(html) and why_of(html, good) in ("回撤会更深", "收益会被拖低")
    assert "（都调到 10% 波动，按整股买卖，从 2016 年 1 月比到" in seen(line_of(html, good))
    replayed(world.data, "signal_runs/sig_906/h1", top_25=made_up(11, 2.0, 0.08))
    html = ask(world)
    assert good in group_of(html) and "，按整股买卖" in seen(line_of(html, good))


def switched(world, card, gated, ungated):
    """A condition test on the shelf whose book without the gate is ``ungated``, above cash. Its run's folder."""
    signal_id = "cond_" + card[-3:]
    told = condition(world.data, signal_id, gated)
    folder = world.data / "signal_runs" / signal_id / "h1"
    write(
        (ungated + BILL).to_frame("value"),
        folder / "stages/05_portfolio/returns_ungated.parquet",
    )
    world.v.covers[card] = world.desk.reader.signal_run(told, card)
    world.v.rows.append(row(card, f"第 {card[-3:]} 张卡", "fail"))
    return f"signal_runs/{signal_id}/h1"


def test_a_gated_book_of_the_group_is_read_beside_the_method_without_its_gate(world):
    good = made_up(11, 2.5, 0.08)  # all three, as the group's own test has it
    twin = FIXED + made_up(12, 0.0, 0.01)  # moves as the pool's one member does
    switched(world, "IDEA-908", good, twin)
    other = another(world, "IDEA-906", good)  # a screen's book: there is no gate
    limited(world)
    html = ask(world)
    assert {"IDEA-908", other} <= set(group_of(html))
    said = seen(line_of(html, "IDEA-908"))
    assert "不加门控时：✗ 动得不一样" in said
    assert "回撤不加深" in said and "收益不拖累" in said.split("不加门控时：")[1]
    assert "不加门控时" not in seen(line_of(html, other))
    book = {i.key: i for c in world.desk.cards(world.v) for i in c.items}["IDEA-908"]
    plain = book.plain  # the same run's book, the same days, above the same bill rate
    assert plain.daily.index.equals(book.daily.index)
    assert np.allclose(plain.daily, twin.loc[plain.daily.index])
    assert plain.replay is None and plain.plain is None


def test_the_method_without_its_gate_is_read_from_its_own_replay(world):
    good = made_up(11, 2.5, 0.08)
    run = switched(world, "IDEA-908", good, good)  # on paper the gate changes nothing
    limited(world)

    def line():
        return seen(line_of(ask(world), "IDEA-908")).split("不加门控时：")[1]

    assert line().startswith("✓ 动得不一样 ✓ 回撤不加深 ✓ 收益不拖累")
    lost = made_up(11, -2.5, 0.08)  # in whole shares the method alone loses
    replayed(world.data, run, gated=good + BILL, ungated=lost + BILL)
    assert "✗ 收益不拖累" in line() and "（纸面）" not in line().split("最深回撤")[0]
    # the gated book has a replay and the other has none: the two are not read the same way, and the line says so
    (world.data / run / "stages/05b_native/native_returns_ungated.parquet").unlink()
    assert line().startswith("✓ 动得不一样 ✓ 回撤不加深 ✓ 收益不拖累（纸面）")


def test_a_strategy_by_itself_reads_the_same_in_both_tables(world):
    r = worked(world, POOL, "IDEA-902.long")
    ((newcomer, paper, _),) = r.added
    for number in ("sharpe", "max_dd"):
        assert r.own.at[newcomer.name, number] == pytest.approx(paper.own[number])


# ------------------------------------------------- the owner's three small additions (G293, 25 December)
OLD_LINE = {
    "at": "2026-12-20T10:00:00+0800",
    "do": "keep",
    "w": "equal_vol",
    "names": ["甲", "乙"],
    "first": "2006-04-06",
    "last": "2025-03-25",
    "basket": {"sharpe": 0.5, "max_dd": -0.2},
}


def kept_part(world):
    return seen(ask(world)).split("存下的篮子")[-1]


def computed_again(world):
    """A study computes the book of the faulty run again, on another curve, and a commit brings it."""
    limited(world, faults=CORRECTED)
    committed = world.desk.blob
    csv = pd.DataFrame({"net": made_up(29, 1.5, 0.08), "exposure": 1.0}).to_csv()
    world.desk.blob = (
        lambda repo, path: csv.encode()
        if path == "a/long.csv"
        else committed(repo, path)
    )
    world.desk._days = ("", {})


def test_the_button_says_whether_this_basket_is_kept_and_how_many_are(world):
    here = f"part=1&go=1&s={POOL}&s={LONG}"
    before = seen(ask(world, here))
    assert "还没存" in before and "可以存很多个，互不顶掉" in before and "已存 " not in before
    send(world, "keep", [POOL, LONG])
    after = seen(ask(world, here))
    assert "还没存" not in after and "已存下，拿掉" in after and "已存 1 个" in after
    other = seen(ask(world, f"part=1&go=1&s={POOL}&s={SHORT}"))
    assert "还没存" in other and "已存 1 个" in other  # another basket, not on the list
    send(world, "keep", [POOL, SHORT])
    assert "已存 2 个" in seen(ask(world, here))  # none pushed the other out


def test_a_kept_basket_says_when_a_strategy_of_it_has_another_curve_since(world):
    key = another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    send(world, "keep", [POOL, key])
    assert "旧曲线" not in kept_part(world)
    computed_again(world)
    assert "存的时候用的是旧曲线" in kept_part(world)
    send(world, "drop", [POOL, key])
    send(world, "keep", [POOL, key])
    assert "旧曲线" not in kept_part(world)  # kept again, on the curve of today


def test_a_line_the_page_before_kept_says_it_of_a_corrected_curve_only(world):
    key = another(world, "IDEA-906", made_up(11, 2.5, 0.08))
    world.desk.file.parent.mkdir(parents=True, exist_ok=True)
    old = {**OLD_LINE, "s": [POOL, key]}  # no marks of its curves
    world.desk.file.write_text(json.dumps(old) + "\n", encoding="utf-8")
    assert "旧曲线" not in kept_part(world)
    computed_again(world)
    assert "存的时候用的是旧曲线" in kept_part(world)


def test_the_mark_of_a_curve_changes_with_the_curve_and_not_with_later_days():
    daily = made_up(3, 0.5, 0.1)
    last = f"{daily.index[-300]:%Y-%m-%d}"
    mark = basket._curve_id(daily, last)
    assert mark == basket._curve_id(daily.loc[:last], last)
    later, changed = daily.copy(), daily.copy()
    later.iloc[-1] += 0.001
    changed.iloc[-400] += 0.001
    assert basket._curve_id(later, last) == mark
    assert basket._curve_id(changed, last) != mark


def test_a_line_whose_curve_marks_are_no_words_is_not_read():
    line = {**OLD_LINE, "s": [POOL]}
    assert basket._readable({**line, "curves": {POOL: "abc"}})
    assert not basket._readable({**line, "curves": ["abc"]})
    assert not basket._readable({**line, "curves": {POOL: 1}})


def test_a_record_says_the_line_about_the_new_base_book_under_the_base_tier(world):
    html = ask(world)
    assert "新底仓：还没有一版通过" in seen(html)
    assert '<a href="/topic/IDEA-095">IDEA-095</a>' in html
    committed = world.desk.blob

    def said(text):
        world.desk.blob = (
            lambda repo, path: text.encode()
            if path == basket.NOTES
            else committed(repo, path)
        )
        return ask(world)

    other = said("base: {zh: 换了一句, card: IDEA-901}")
    assert "换了一句" in seen(other) and 'href="/topic/IDEA-901"' in other
    assert "新底仓" not in seen(other)
    assert "新底仓" in seen(said("[half a line"))  # the file beside the module then


# ---------------------------------------------------------------- a closer look (G293 follow-up)
BLOCKS = ["去掉它以后", "每一年", "最深的三次下跌", "股票和国债一起跌的月份"]
IEF = basket.SPY.replace("symbol=SPY", "symbol=IEF")


def deep(world, *keys):
    return ask(
        world, "&".join(["go=1", *(f"s={k}" for k in keys), "w=equal_vol", "part=deep"])
    )


def block(html: str, title: str):
    """The table of one block of the closer look: its rows as a reader sees them."""
    part = html.split(f"<h3>{title}</h3>")[1].split("<h3>")[0]
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", part, re.S)
    return [
        [
            unescape(seen(c)).strip()
            for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S)
        ]
        for r in rows
    ]


def taken_away(rows) -> dict:
    """The rows of 去掉它以后 by the strategy taken away."""
    return {
        re.sub(r"( (夏普掉得最多|夏普反而更高|这条只能比较))+$", "", row_[0]).removeprefix("去掉"): row_
        for row_ in rows[2:]
    }


def number(cell: str) -> float:
    return float(re.search(r"[−-]?\d+(\.\d+)?", cell).group().replace("−", "-"))


def bonds(world) -> pd.Series:
    """Made-up bond fund beside the made-up share fund of the fixture."""
    total = made_up(9, 0.1, 0.07) + BILL
    write(
        pd.DataFrame({"session_date": DAYS, "ret_total": total.to_numpy()}),
        world.root / IEF,
    )
    return total


def test_the_closer_look_is_closed_and_empty_until_it_is_opened(world):
    html = ask(world, f"go=1&s={POOL}&s={LONG}")
    assert (
        '<details class="rh-bkall" data-k="bk-deep"><summary>拆开看这个篮子</summary>' in html
    )
    assert "打开这一栏时才算。" in html and "去掉它以后" not in seen(html)
    assert "打开这一栏时才算。" not in ask(
        world, "go=1"
    )  # nothing ticked: nothing to take apart


def test_the_closer_look_has_four_blocks_and_each_falls_parts_add_up_to_it(world):
    bonds(world)
    html = deep(world, POOL, LONG, SHORT)
    assert re.findall(r"<h3>([^<]+)</h3>", html) == BLOCKS
    rows = block(html, "最深的三次下跌")
    labels = [r[0] for r in rows]
    total, parts = rows[labels.index("篮子一共跌了")], rows[labels.index("篮子一共跌了") + 1 :]
    assert (
        len(parts) == 3 and len(total) == 4
    )  # no 旧底仓 in this made-up world; three falls
    for column in (1, 2, 3):
        assert sum(number(p[column]) for p in parts) == pytest.approx(
            number(total[column]), abs=1e-9
        )
    years = [r[0][:4] for r in block(html, "每一年")[1:]]
    assert years == [
        str(y) for y in range(int(FIRST[:4]) + 3, 2020)
    ]  # the first 36 months only size


def test_the_first_row_is_the_basket_on_top_and_each_other_row_one_strategy_less(world):
    r = worked(world, POOL, LONG, SHORT)
    rows = block(deep(world, POOL, LONG, SHORT), "去掉它以后")
    assert rows[0] == [
        "拿掉哪一条",
        "夏普",
        "最多跌多少",
    ]  # nothing has a replay: one Sharpe column
    # the books here are booked at different hours, and the basket's own row says how its volatility was read
    assert abs(r.held.vol_times - 1) > 0.001
    assert rows[1][:2] == [
        "都留着（现在的篮子） 波动用每月的相关算",
        basket._two(r.table.at["basket", "sharpe"]),
    ]
    names = [i.name for i in r.chosen]
    clocks = {i.name: i.clock for i in [*r.chosen, *r.pool]}
    without = taken_away(rows)
    assert set(without) == {i.short or i.name for i in r.chosen}
    for i in r.chosen:
        rest = bk.basket(
            r.frame[[n for n in names if n != i.name]], "equal_vol", clocks
        )
        # the books are valued at different times of day, which the volatility is corrected for
        sharpe = bk.numbers(rest.daily.to_frame("it"), None, {"it": rest.vol_times}).at[
            "it", "sharpe"
        ]
        assert without[i.short or i.name][1].startswith(basket._two(sharpe)), i.name


def test_with_a_replay_the_table_also_counts_in_whole_shares(world):
    replayed(world.data, "signal_runs/sig_902/h1", top_25=TOP - 0.10 / 252)
    r = worked(world, POOL, LONG)
    rows = block(deep(world, POOL, LONG), "去掉它以后")
    assert rows[0] == ["拿掉哪一条", "夏普", f"夏普，{basket.WHOLE}", "最多跌多少"]
    assert rows[1][2] == f"{basket._two(r.sold)} 1 条按纸面"  # the old book has no replay
    alone = basket.work(
        [i for i in r.chosen if i.key == LONG], [], None, None, "equal_vol"
    )
    old = next(i for i in r.chosen if i.key == POOL)
    # without it nothing left counts on paper
    assert taken_away(rows)[old.short or old.name][2] == basket._two(alone.sold)


def test_one_strategy_alone_and_none_at_all(world):
    html = deep(world, POOL)
    assert "只勾了一条，没有可以拿掉的。" in seen(html)
    assert "还没有勾策略。" in seen(deep(world)) and "还没有勾策略。" in seen(deep(world, "NOPE"))


def test_the_old_book_stands_beside_when_the_basket_holds_more_than_it(
    world, monkeypatch
):
    monkeypatch.setattr(basket, "OLD", POOL)
    bonds(world)
    r = worked(world, POOL, LONG)
    html = deep(world, POOL, LONG)
    assert block(html, "每一年")[0] == ["年份", "这个篮子", "旧底仓"]
    assert block(html, "最深的三次下跌")[-1][0] == "只拿旧底仓"
    assert block(html, "股票和国债一起跌的月份")[0] == ["", "这个篮子", "旧底仓"]
    old = bk.basket(HELD.to_frame("it"), bk.DEFAULT).daily
    assert r.held.daily.index.equals(old.index)  # the same days
    year = bk.yearly(old.to_frame("it")).at[2019, "it"]
    assert block(html, "每一年")[-1][2] == f"{year:+.1%}".replace("-", "−")
    assert "旧底仓" not in seen(
        deep(world, POOL)
    )  # it is the basket: nothing to set it beside


def test_the_months_in_which_shares_and_bonds_both_fell(world):
    html = deep(world, POOL, LONG)
    assert "读不到盖住这些年份的 SPY 或 IEF 数据" in seen(html)  # no bond fund in the lake yet
    total = bonds(world)
    r = worked(world, POOL, LONG)
    days = r.held.daily.index
    month = days.to_period("M")
    down = [
        (1 + x.reindex(days)).groupby(month).prod() < 1 for x in (MARKET + BILL, total)
    ]
    calendar = DAYS.to_period("M")
    whole = [
        m
        for m in month.unique()
        if days[0] <= DAYS[calendar == m][0] and DAYS[calendar == m][-1] <= days[-1]
    ]
    both = (down[0] & down[1]).loc[whole]
    lost = (1 + r.held.daily).groupby(month).prod().loc[whole][both] < 1
    html = deep(world, POOL, LONG)
    assert f"这 {len(whole)} 个月里有 {int(both.sum())} 个" in seen(html)
    rows = block(html, "股票和国债一起跌的月份")
    assert [x[0] for x in rows[1:]] == ["这些月份里，平均每月", "其中亏钱的", "最差的一个月", "其余月份里，平均每月"]
    assert rows[2][1] == f"{int(lost.sum())} / {int(both.sum())} 个月"


def test_the_closer_look_answers_for_the_basket_asked_not_the_one_shown_before(world):
    alone = deep(world, POOL, SHORT)
    ask(world, f"go=1&s={POOL}&s={LONG}&part=1")  # another basket on the screen
    assert deep(world, POOL, SHORT) == alone
    ask(world, f"go=1&s={POOL}&s={SHORT}&part=1")
    assert (
        deep(world, POOL, SHORT) == alone
    )  # and the same taken from what was just shown


def test_a_book_that_may_not_leave_this_computer_is_said_so_in_the_closer_look(
    world, monkeypatch
):
    monkeypatch.setattr(
        basket, "_withheld", lambda row_, run: bool(row_) and row_.id == "IDEA-902"
    )
    html = deep(world, POOL, LONG)
    assert html.startswith('<p class="rh-bkonly">') and basket.PRIVATE in html


#: the page's script with a fold that is opened: what it asks for and what it then puts into the fold
# ---- the closer look's numbers, each worked out by hand on a few made-up days (DX204: a script before any reader)
FOUR = pd.bdate_range("2021-01-04", periods=4)


def four(*values):
    return pd.Series(values, index=FOUR, dtype=float)


def held_of(daily: pd.Series):
    """A basket whose days are already at 10% volatility, as far as the block that reads it can tell."""
    return SimpleNamespace(daily=daily, vol_times=1.0)


FLAT = four(
    0.01, -0.01, 0.01, -0.01
)  # the basket's own days where only the errors are looked at


def stand_in(names, only_compare="", **held):
    """What the blocks read of a result: the chosen books, their days and the basket's own numbers."""
    chosen = [
        SimpleNamespace(
            name=n,
            short=n,
            key=n,
            clock="close",
            replay=None,
            held=n != only_compare,
            traded=False,
        )
        for n in names
    ]
    frame = pd.DataFrame({n: four(0, 0, 0, 0) for n in names})
    held.setdefault("held", held_of(FLAT))
    return SimpleNamespace(
        chosen=chosen,
        pool=[],
        frame=frame,
        method="equal_vol",
        sold=float("nan"),
        sold_times=1.0,
        **held,
    )


def shown(html: str, title: str):
    return block(basket._true_minus(html), title)


def numbers_row(sharpe: float, deepest: float):
    return pd.DataFrame({"sharpe": [sharpe], "max_dd": [deepest]}, index=["basket"])


def test_by_hand_the_sharpe_and_deepest_fall_without_each_strategy(monkeypatch):
    # mean/std x sqrt 252, percent a day with std over n - 1: a 0.5/1.732, b 0.25/0.957, c -0.5/3.0, d 1.0/2.309
    rest = {
        "a": held_of(four(0.02, -0.01, 0.02, -0.01)),  # 4.58, falls 1.0%
        "b": held_of(four(0.01, -0.01, 0.01, 0.0)),  # 4.15, falls 1.0%
        "c": held_of(four(-0.05, 0.01, 0.01, 0.01)),  # -2.65, falls 5.0%
        "d": held_of(
            four(-0.01, -0.01, 0.03, 0.03)
        ),  # 6.87, falls 2.0% (1 - 0.99 x 0.99)
    }
    monkeypatch.setattr(basket.bk, "without", lambda *a, **k: rest)
    monkeypatch.setattr(
        basket.bk, "sharpe_gap_error", lambda *a: 0.11
    )  # worked out by hand in test_basket.py
    r = stand_in("abcd", only_compare="d", table=numbers_row(4.60, -0.03))
    rows = shown(basket._without(r), "去掉它以后")
    assert rows[1] == ["都留着（现在的篮子）", "4.60", "−3.0%"]
    # within 0.05 of 4.60: the gap is said, nothing is marked; ± is two errors
    assert rows[2] == ["去掉a", "4.58 比现在 低 0.02 ±0.22", "−1.0% 浅 2.0 个 点"]
    # 0.45 lower, but c takes away far more: only the largest drop is marked
    assert rows[3] == ["去掉b", "4.15 比现在 低 0.45 ±0.22", "−1.0% 浅 2.0 个 点"]
    assert rows[4] == ["去掉c 夏普掉得最多", "−2.65 比现在 低 7.25 ±0.22", "−5.0% 深 2.0 个 点"]
    # a book that may only be compared says so under its name
    assert rows[5] == ["去掉d 夏普反而更高 这条只能比较", "6.87 比现在 高 2.27 ±0.22", "−2.0% 浅 1.0 个 点"]


def test_by_hand_every_row_says_it_keeps_the_baskets_days_and_how_volatility_was_read(
    monkeypatch,
):
    rest = {n: held_of(four(0.02, -0.01, 0.02, -0.01)) for n in "ab"}
    monkeypatch.setattr(basket.bk, "without", lambda *a, **k: rest)
    monkeypatch.setattr(basket.bk, "sharpe_gap_error", lambda *a: 0.11)
    r = stand_in("ab", table=numbers_row(4.58, -0.01))
    html = basket._without(r)
    # the basket's first day here is Monday 4 January 2021
    assert "每一行都和现在的篮子用同样的日子（2021-01-04 起）" in html
    assert "波动用每月的相关算" not in html  # one clock: the days show the volatility
    r.held.vol_times = 1.056  # books that end their day at different hours
    rows = shown(basket._without(r), "去掉它以后")
    assert rows[1][0] == "都留着（现在的篮子） 波动用每月的相关算"


@pytest.mark.parametrize(
    "paper,whole,said",
    [
        (1.0, 1.0, ""),
        (1.056, 1.056, " 波动用每月的相关算"),
        # the books were booked at different hours, their accounts are all valued at the close
        (1.056, 1.0, " 纸面的数：波动用每月的相关算"),
        # the books were booked at the same hour, but a replayed one is an account valued at the close
        (1.0, 1.056, " 整股那列：波动用每月的相关算"),
    ],
)
def test_by_hand_the_note_says_which_column_was_counted_with_monthly_correlations(
    monkeypatch, paper, whole, said
):
    rest = {n: held_of(four(0.02, -0.01, 0.02, -0.01)) for n in "ab"}
    monkeypatch.setattr(basket.bk, "without", lambda *a, **k: rest)
    monkeypatch.setattr(basket.bk, "sharpe_gap_error", lambda *a: 0.11)
    monkeypatch.setattr(basket, "_sold", lambda *a: (None, 0.33))
    r = stand_in("ab", table=numbers_row(4.58, -0.01))
    r.held.vol_times, r.sold, r.sold_times = paper, 0.44, whole
    r.chosen[0].replay = four(0.02, -0.01, 0.02, -0.01)
    rows = shown(basket._without(r), "去掉它以后")
    assert rows[1][0] == "都留着（现在的篮子）" + said


def test_a_basket_of_books_booked_at_the_open_with_a_replay_says_so_for_that_column(
    world,
):
    # both booked at the open; LONG's replay is an account valued at the close
    replayed(world.data, "signal_runs/sig_902/h1", top_25=TOP - 0.10 / 252)
    r = worked(world, LONG, SHORT)
    assert r.held.vol_times == 1.0 and abs(r.sold_times - 1) > 0.001
    rows = block(deep(world, LONG, SHORT), "去掉它以后")
    assert rows[1][0] == "都留着（现在的篮子） 整股那列：波动用每月的相关算"


def test_by_hand_a_row_that_changes_nothing_says_so(monkeypatch):
    # the same four days with and without: 4.58 against 4.58, and a 1.0% fall against 1.0%
    rest = {n: held_of(four(0.02, -0.01, 0.02, -0.01)) for n in "ab"}
    monkeypatch.setattr(basket.bk, "without", lambda *a, **k: rest)
    monkeypatch.setattr(basket.bk, "sharpe_gap_error", lambda *a: 0.11)
    r = stand_in("ab", table=numbers_row(4.58, -0.01))
    rows = shown(basket._without(r), "去掉它以后")
    assert rows[2] == ["去掉a", "4.58 和现在 一样 ±0.22", "−1.0% 一样深"]


def test_by_hand_the_whole_share_column_and_how_many_count_on_paper(monkeypatch):
    rest = {n: held_of(four(0.02, -0.01, 0.02, -0.01)) for n in "ab"}
    monkeypatch.setattr(basket.bk, "without", lambda *a, **k: rest)
    asked = []

    def sold(frame, replays, method, hours):
        asked.append((list(frame.columns), sorted(replays)))
        return None, 0.33

    monkeypatch.setattr(basket, "_sold", sold)
    r = stand_in("ab", table=numbers_row(4.58, -0.01))
    r.sold = 0.44
    r.chosen[0].replay = four(0.02, -0.01, 0.02, -0.01)  # only a has whole shares
    rows = shown(basket._without(r), "去掉它以后")
    assert rows[1] == ["都留着（现在的篮子）", "4.58", "0.44 1 条按纸面", "−1.0%"]
    # without a, only b is left and it is on paper: its whole-share figure is the paper one; without b, a alone has
    # none on paper
    assert rows[2][2] == "4.58 都按纸面" and rows[3][2] == "0.33"
    assert asked == [(["a"], ["a"])]


@pytest.mark.parametrize(
    "sharpes,whole,marks",
    [
        # the saved books say b is carrying, and whole shares say the same
        ((0.40, 0.20), (0.40, 0.20), {"b": "夏普掉得最多"}),
        # whole shares say a is the larger drop: nothing is marked
        ((0.40, 0.20), (0.20, 0.40), {}),
        # on the saved books b stands higher without, in whole shares it does not: no mark
        ((0.40, 0.90), (0.40, 0.44), {"a": "夏普掉得最多"}),
        # both ways say higher
        ((0.40, 0.90), (0.40, 0.70), {"a": "夏普掉得最多", "b": "夏普反而更高"}),
        # whole shares cannot be counted for these rows: nothing is marked
        ((0.40, 0.20), (float("nan"), float("nan")), {}),
    ],
)
def test_by_hand_a_mark_needs_both_ways_of_counting_to_say_so(
    monkeypatch, sharpes, whole, marks
):
    # the basket's Sharpe is 0.60 on the saved books and 0.50 in whole shares; without a, then without b
    rest = {n: held_of(four(0.02, -0.01, 0.02, -0.01)) for n in "ab"}
    monkeypatch.setattr(basket.bk, "without", lambda *a, **k: rest)
    values = iter(sharpes)
    monkeypatch.setattr(
        basket.bk,
        "numbers",
        lambda *a: numbers_row(next(values), -0.01).set_axis(["it"]),
    )
    monkeypatch.setattr(basket.bk, "sharpe_gap_error", lambda *a: 0.11)
    took = dict(zip("ba", whole))  # without a the books left are [b]
    monkeypatch.setattr(
        basket, "_sold", lambda frame, *a: (None, took[frame.columns[0]])
    )
    r = stand_in("ab", table=numbers_row(0.60, -0.01))
    r.sold = 0.50
    for i in r.chosen:
        i.replay = four(0.02, -0.01, 0.02, -0.01)
    html = basket._without(r)
    assert "（纸面上差到 0.05、整股算法也这么说才标出来）" in html
    rows = shown(html, "去掉它以后")[2:]
    assert {
        row[0].split()[0].removeprefix("去掉"): row[0].split()[1]
        for row in rows
        if len(row[0].split()) > 1
    } == marks


def test_by_hand_without_whole_shares_the_saved_books_mark_alone(monkeypatch):
    rest = {n: held_of(four(0.02, -0.01, 0.02, -0.01)) for n in "ab"}
    monkeypatch.setattr(basket.bk, "without", lambda *a, **k: rest)
    values = iter((0.40, 0.90))
    monkeypatch.setattr(
        basket.bk,
        "numbers",
        lambda *a: numbers_row(next(values), -0.01).set_axis(["it"]),
    )
    monkeypatch.setattr(basket.bk, "sharpe_gap_error", lambda *a: 0.11)
    r = stand_in(
        "ab", table=numbers_row(0.60, -0.01)
    )  # nothing has a replay: there is no whole-share column
    html = basket._without(r)
    rows = shown(html, "去掉它以后")
    assert rows[0] == ["拿掉哪一条", "夏普", "最多跌多少"]
    assert [row[0] for row in rows[2:]] == ["去掉a 夏普掉得最多", "去掉b 夏普反而更高"]
    assert "看哪一行的夏普掉得最多、哪一行反而更高（差到 0.05 才标出来）" in html


def test_by_hand_a_row_whose_books_left_have_no_replay_is_marked_by_both_ways_too(
    monkeypatch,
):
    # only a has whole shares. Without a, b is left and counted on paper: its whole-share figure is its paper one, 0.40,
    # against 0.35 for the basket in whole shares. Saved books say 0.20 lower without a; whole shares say 0.05 higher.
    rest = {n: held_of(four(0.02, -0.01, 0.02, -0.01)) for n in "ab"}
    monkeypatch.setattr(basket.bk, "without", lambda *a, **k: rest)
    values = iter((0.40, 0.55))
    monkeypatch.setattr(
        basket.bk,
        "numbers",
        lambda *a: numbers_row(next(values), -0.01).set_axis(["it"]),
    )
    monkeypatch.setattr(basket.bk, "sharpe_gap_error", lambda *a: 0.11)
    monkeypatch.setattr(basket, "_sold", lambda *a: (None, 0.30))
    r = stand_in("ab", table=numbers_row(0.60, -0.01))
    r.sold = 0.35
    r.chosen[0].replay = four(0.02, -0.01, 0.02, -0.01)
    rows = shown(basket._without(r), "去掉它以后")
    assert (
        rows[2][0] == "去掉a" and rows[2][2] == "0.40 都按纸面"
    )  # no mark: whole shares say higher, not lower


def test_by_hand_each_years_return_and_how_many_lost():
    days = pd.DatetimeIndex(["2020-12-30", "2020-12-31", "2021-01-04", "2021-01-05"])
    r = SimpleNamespace(
        held=SimpleNamespace(daily=pd.Series([0.10, -0.10, 0.02, 0.03], index=days))
    )
    html = basket._by_year(r, pd.Series([0.0, 0.0, -0.01, 0.0], index=days))
    assert shown(html, "每一年")[1:] == [
        [
            "2020 12 月起",
            "−1.0%",
            "0.0%",
        ],  # 1.1 x 0.9 = 0.99; nothing happened to the old book
        ["2021 到 1 月", "+5.1%", "−1.0%"],  # 1.02 x 1.03 = 1.0506
    ]
    assert "亏钱的年份：篮子 1 年，旧底仓 1 年。" in seen(html)


def test_by_hand_the_points_are_rounded_so_that_they_add_up():
    third = -10 / 3
    assert basket._points([third, third, third], -10.0) == [-3.3, -3.3, -3.4]
    assert basket._points([2.05, -12.05], -10.0) == [2.1, -12.1]


def test_by_hand_the_three_deepest_falls_and_each_strategys_points():
    days = pd.bdate_range("2021-01-04", periods=7)
    # the money goes 0.90, 0.81, 1.053, 1.053, 1.00035, 1.0103535, 1.0103535: falls of 19% and of 5%
    x, y = [-0.10, 0, 0.30, 0, -0.05, 0.01, 0], [0, -0.10, 0, 0, 0, 0, 0]
    sleeves = pd.DataFrame({"x": x, "y": y}, index=days, dtype=float)
    r = stand_in(
        "xy", held=SimpleNamespace(sleeves=sleeves, vol_before=basket.bk.TARGET)
    )  # already at 10%
    old = pd.Series([0.01, -0.02, 0, 0, 0.03, 0, 0], index=days)
    assert shown(basket._falls(r, old), "最深的三次下跌") == [
        ["", "最深", "第二深"],
        ["从高点开始跌", "20 21-01-04 已经在跌", "20 21-01-07"],
        ["跌到最低", "20 21-01-05", "20 21-01-08"],
        ["回到原高点", "20 21-01-06", "还没回到"],
        ["篮子一共跌了", "−19.0%", "−5.0%"],
        ["x", "−10.0 点", "−5.0 点"],
        ["y", "−9.0 点", "0.0 点"],
        [
            "只拿旧底仓",
            "−1.0%",
            "+3.0%",
        ],  # 1.01 x 0.98 = 0.9898 over the first fall; the fifth day 3%
    ]


def monthly_days(returns):
    """Daily returns over January to April 2021 that compound to ``returns`` month by month."""
    days = pd.bdate_range("2021-01-01", "2021-04-30")
    out = pd.Series(0.0, index=days)
    for month, x in enumerate(returns, 1):
        out[days[days.month == month][0]] = x
    return out


def test_by_hand_the_months_in_which_shares_and_bonds_both_fell():
    r = SimpleNamespace(
        held=SimpleNamespace(daily=monthly_days([0.01, -0.02, 0.006, 0.03]))
    )
    old = monthly_days([0.0, -0.01, -0.03, 0.01])
    stocks = monthly_days([-0.01, -0.01, -0.01, 0.01])
    bonds = monthly_days([0.01, -0.01, -0.01, -0.01])  # both fall in February and March
    html = basket._joint(r, old, stocks, bonds)
    assert shown(html, "股票和国债一起跌的月份")[1:] == [
        ["这些月份里，平均每月", "−0.7%", "−2.0%"],  # (-2.0 + 0.6) / 2 and (-1.0 - 3.0) / 2
        ["其中亏钱的", "1 / 2 个月", "2 / 2 个月"],
        ["最差的一个月", "−2.0% 2021-02", "−3.0% 2021-03"],
        ["其余月份里，平均每月", "+2.0%", "+0.5%"],  # (1 + 3) / 2 and (0 + 1) / 2
    ]
    assert "这 4 个月里有 2 个。" in seen(html)


def test_by_hand_months_before_the_bond_fund_traded_are_not_counted():
    days = pd.bdate_range("2011-01-03", periods=2600)
    r = SimpleNamespace(held=SimpleNamespace(daily=pd.Series(0.001, index=days)))
    stocks = pd.Series(-0.001, index=days)
    bonds = pd.Series(
        -0.001, index=days[60:]
    )  # starts in the third month, 2.3% of the days short
    assert "读不到" in seen(
        basket._joint(r, None, stocks, bonds)
    )  # more than 2% short: not worked out at all
    bonds = pd.Series(
        -0.001, index=days[50:]
    )  # 1.9% short: worked out over the months both funds traded
    # not whole: the month the bond fund starts in, and December 2020, where both series stop on the 18th
    months = len(days[50:].to_period("M").unique()) - 2
    assert f"这 {months} 个月里有 {months} 个。" in seen(basket._joint(r, None, stocks, bonds))


def test_by_hand_years_in_which_shares_and_bonds_never_fell_together():
    r = SimpleNamespace(
        held=SimpleNamespace(daily=monthly_days([0.01, -0.02, 0.006, 0.03]))
    )
    stocks = monthly_days([-0.01, 0.01, -0.01, 0.01])
    bonds = monthly_days(
        [0.01, -0.01, 0.01, -0.01]
    )  # one of the two rises in every month
    assert "这些年份的 4 个月里，没有股票和国债同时下跌的月份。" in seen(basket._joint(r, None, stocks, bonds))


def test_by_hand_a_month_the_basket_holds_only_in_part_is_left_out():
    days = pd.bdate_range(
        "2021-01-01", "2021-04-15"
    )  # the funds go on to the end of April
    r = SimpleNamespace(held=SimpleNamespace(daily=pd.Series(0.0, index=days)))
    stocks = monthly_days([-0.01, 0.01, -0.01, -0.01])
    bonds = monthly_days(
        [-0.01, -0.01, -0.01, -0.01]
    )  # over the half of April both fell; April is not whole
    assert "这 3 个月里有 2 个。" in seen(basket._joint(r, None, stocks, bonds))


@pytest.mark.parametrize(
    "traded,replayed,pool_is_old,line,says,unsaid",
    [
        # the old book's saved account is the review's own whole-share one; it is the pool
        (
            ["o"],
            ["o"],
            True,
            True,
            ["「o」的账本来就按整股买卖，其余按纸面", "它就是上面的现有池子", "「x」「y」没有回放"],
            [],
        ),
        # nothing is traded: everything is paper; another pool
        ([], [], False, True, ["用的是存下来的账，和上面的图一样（纸面）", "换一个篮子"], ["现有池子"]),
        # everything counted is traded: no "the rest is paper"
        (["o", "x"], ["o", "x"], True, True, ["账本来就按整股买卖"], ["其余按纸面", "没有回放"]),
        # nothing to set the basket beside: no word on the old book's own numbers
        ([], [], True, False, ["（纸面）"], ["旧底仓"]),
    ],
)
def test_by_hand_the_small_print_says_what_the_closer_look_counts_on(
    traded, replayed, pool_is_old, line, says, unsaid
):
    days = pd.bdate_range("2021-01-04", periods=4)

    def book(key):
        replay = four(0.02, -0.01, 0.02, -0.01) if key in replayed else None
        return SimpleNamespace(
            key=key, name=key, short=key, traded=key in traded, replay=replay
        )

    old, x = book("o"), book("x")
    r = SimpleNamespace(
        span=("2021-01-04", "2021-01-07"),
        chosen=[x]
        if len(traded) < 2
        else [book("o"), x],  # its own copy of the old book, as on the page
        pool=[old if pool_is_old else book("p")],
        sold=0.5,
        frame=pd.DataFrame(index=days),
    )
    if len(r.chosen) == 1:
        r.chosen = [x, book("y")]  # whole shares are given only for two or more
    said = seen(basket._basis_of_closer(r, old, four(0, 0, 0, 0) if line else None))
    assert said.count("「o」") <= 1
    for words in says:
        assert words in said
    for words in unsaid:
        assert words not in said


RUN_THE_FOLD = """
const toggles = [], asked = [], body = {attrs:{}, style:{}, textContent:'', innerHTML:'',
  getAttribute(k){ return k in this.attrs ? this.attrs[k] : null; }, setAttribute(k,v){ this.attrs[k]=v; },
  removeAttribute(k){ delete this.attrs[k]; }};
const fold = {open: false, querySelector: q => q === '.rh-bkbody' ? body : null};
const none = {addEventListener(){}, querySelector: () => null, querySelectorAll: () => [], style: {},
  getBoundingClientRect: () => ({top: 0})};
const out = {...none, querySelector: q => q === 'details[data-k="bk-deep"]' ? fold : null,
  addEventListener(kind, f){ if (kind === 'toggle') toggles.push(f); }};
global.window = {fetch: 1, innerHeight: 900, addEventListener(){}};
global.document = {getElementById: id => id === 'rh-bk' ? none : id === 'rh-bkout' ? out : null,
  querySelector: () => null};
global.FormData = function(){ return [['go', '1'], ['s', 'M-900']]; };
let fail = true;
global.fetch = url => { asked.push(url); return fail ? Promise.reject(new Error('no'))
  : Promise.resolve({ok: true, text: () => Promise.resolve('<h3>ok</h3>')}); };
(0, eval)(process.argv[1]);
const open = async () => { toggles.forEach(f => f()); await new Promise(r => setTimeout(r, 5)); };
(async () => {
  const seen = [];
  await open(); seen.push(asked.length);                        // closed: nothing is asked
  fold.open = true;
  body.style.minHeight = '900px';                               // held while the closer look of the last basket stood
  await open(); seen.push(asked.length, body.textContent);      // the request fails: it says so
  seen.push(body.style.minHeight);                              // and the room it held is given back
  fail = false;
  await open(); seen.push(asked.length, body.innerHTML);        // opened again, it tries again
  await open(); seen.push(asked.length);                        // once it has it, it asks no more
  console.log(JSON.stringify([seen, asked[0]]));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_closer_look_is_asked_for_when_its_fold_is_opened():
    told = subprocess.run(
        ["node", "-e", RUN_THE_FOLD, basket.SCRIPT],
        capture_output=True,
        text=True,
        check=True,
    )
    seen_, url = json.loads(told.stdout)
    assert seen_ == [0, 1, "没算出来：收起这一栏再打开，试一次。", "", 2, "<h3>ok</h3>", 2]
    assert url == "/basket?part=deep&go=1&s=M-900"


# ---------------------------------------------------------------- 危机时期 (G293, the owner's question of 2026-12-27)
# The stretches and the holdings are G309's (bad_times, held) and have their own tests. Here: what the page makes of
# them, each kind of number with the answer worked out by hand on a few made-up days (DX204).
def toy_days(n, start="2020-01-06"):
    return pd.bdate_range(start, periods=n)


def toy_book(name, daily, clock="close", what="账", futures=False):
    """What the block reads of a book: its names, its days and the hour they end at."""
    return SimpleNamespace(
        key=name,
        name=name,
        short=name,
        what=what,
        clock=clock,
        daily=daily,
        traded=False,
        saved=None,
        kind="",
        futures=futures,
    )


def toy_result(parts_: dict, chosen):
    """A basket of which each strategy's part of the daily return is ``parts_``: they add up to the basket's days."""
    frame = pd.DataFrame(parts_)
    held = SimpleNamespace(
        daily=frame.sum(axis=1),
        sleeves=frame,
        vol_before=bk.TARGET,  # so that a strategy's part is its sleeve
    )
    return SimpleNamespace(chosen=chosen, held=held)


def toy_market(spy: pd.Series, ief: pd.Series = None) -> "basket._Days":
    ief = pd.Series(0.0, index=spy.index) if ief is None else ief
    return basket._Days(spy.index, spy, ief, (1.0 + spy.fillna(0.0)).cumprod())


def toy_held(rows: pd.DataFrame, over_the_day: bool = True) -> "hd.Held":
    unpriced = pd.DataFrame(False, index=rows.index, columns=rows.columns)
    return hd.Held(
        True,
        0.0,
        "",
        weights=rows,
        unpriced=unpriced,
        over_the_day=over_the_day,
    )


def put(series: pd.Series, at, values) -> pd.Series:
    series.iloc[list(at)] = values
    return series


def zeros(index) -> pd.Series:
    return pd.Series(0.0, index=index)


def cells(part: str):
    return [
        [
            unescape(seen(c)).strip()
            for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S)
        ]
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", part, re.S)
    ]


def one_fall(html: str, high) -> list:
    """The rows of one fall opened."""
    part = html.split(f'data-k="bk-fall-{high:%Y%m%d}"')[1].split("</details>")[0]
    return cells(part)


def falls_world():
    """Twelve days of a share fund with two falls, the first back at a new high, the second not: (the days, the fund's
    days, the Treasuries', the books, the basket, the lines beside it)."""
    d = toy_days(12)
    level = [100, 102, 100, 95, 91.8, 93, 96, 103, 100, 96, 91, 93]
    spy = pd.Series(level, index=d, dtype=float).pct_change()
    ief = put(zeros(d), [2, 3, 4], [0.005] * 3)
    a = put(zeros(d), [2, 3, 4, 9], [0.02, -0.01, -0.005, -0.03])
    b = put(zeros(d), [2, 3, 4], [-0.01, -0.01, -0.005])
    books = [toy_book("甲", a), toy_book("乙", b)]
    r = toy_result({"甲": a, "乙": b}, books)
    lines = {
        "篮子": r.held.daily,
        "旧底仓": put(zeros(d), [2, 3, 4], [0.01] * 3),
        basket.MARKET_SHOWN: put(
            zeros(d), [2, 3, 4, 8, 9, 10], [-0.02] * 3 + [-0.01] * 3
        ),
    }
    return d, spy, ief, books, r, lines


def test_by_hand_each_share_fall_in_a_row_with_its_headline():
    d, spy, ief, books, r, lines = falls_world()
    headline, html = basket._share_falls(
        r, None, lambda item: None, toy_market(spy, ief), lines
    )
    # the basket's days of the first fall: +1%, -2%, -1% -> 1.01 * 0.98 * 0.99 - 1 = -2.0098%; of the second: -3%
    rows = cells(html.split("<details")[0])
    assert rows == [
        ["从", "天数", "标普本身", "篮子", "旧底仓", "标普（10%波动）", "美债（IEF）"],
        [
            "2020-01-07 到 2020-01-10",
            "3",
            "-10.0%",  # 91.8 / 102 - 1
            "-2.0%",
            "+3.0%",  # 1.01 ** 3 - 1
            "-5.9%",  # 0.98 ** 3 - 1
            "+1.5%",  # 1.005 ** 3 - 1
        ],
        [
            "2020-01-15 到 2020-01-20 还没走完",
            "3",
            "-11.7%",  # 91 / 103 - 1
            "-3.0%",
            "0.0%",
            "-3.0%",  # 0.99 ** 3 - 1
            "0.0%",
        ],
    ]
    # the basket beat the S&P at its volatility in the first only (-2.0 > -5.9; -3.0 is not above -3.0)
    assert headline == "2 次股灾里有 1 次比同样波动的标普好；最差是 2020 年 1 月起的那次，3 个交易日亏 3.0%。"


def test_by_hand_one_fall_opened_the_points_and_what_was_held():
    d, spy, ief, _, _, lines = falls_world()
    # bigger days in the first fall, so that what each strategy made of it is not the plain sum of its days
    a = put(zeros(d), [2, 3, 4, 9], [0.20, -0.10, -0.05, -0.03])
    b = put(zeros(d), [2, 3, 4], [-0.10, -0.10, -0.05])
    r = toy_result({"甲": a, "乙": b}, [toy_book("甲", a), toy_book("乙", b)])
    lines["篮子"] = r.held.daily
    rows_a = pd.DataFrame(0.0, index=d, columns=["SPY", "TLT", "GLD"])
    rows_a.iloc[2] = [0.5, 0.25, 0.0]  # what 甲 held at the close of 01-07
    rows_a.iloc[8] = [0.0, 0.0, 1.2]  # and at the close of 01-15
    held = {"甲": toy_held(rows_a)}
    old = toy_book("旧", zeros(d))
    _, html = basket._share_falls(
        r, old, lambda item: held.get(item.key), toy_market(spy, ief), lines
    )
    first = one_fall(html, d[1])
    # the basket's days: +10%, -20%, -10%, together 1.1 x 0.8 x 0.9 - 1 = -20.8%. 甲's money: 20% - 1.1 x 10% - 1.1 x 0.8
    # x 5% = +4.6 points; 乙's: -10% - 11% - 4.4% = -25.4. A plain sum of the days would say +5.0 and -25.0.
    assert first == [
        ["策略", "开始时持仓", "占几点"],
        ["甲", "股票 50%、中长期美债 25%、现金 25%", "+4.6 点"],
        ["乙", basket.NOT_SAVED, "-25.4 点"],
        ["旧底仓（对照，不在篮子里）", basket.NOT_SAVED, "—"],
    ]
    second = one_fall(html, d[7])
    assert second[1:3] == [
        ["甲", "商品 120%、借钱 20%", "-3.0 点"],
        ["乙", basket.NOT_SAVED, "0.0 点"],
    ]


def test_by_hand_a_review_holds_at_the_close_of_the_day_before():
    d = toy_days(4)
    rows = pd.DataFrame({"SPY": [1.0, 0.0, 0.0, 0.0]}, index=d)
    item = toy_book("甲", zeros(d))
    review_ = toy_held(rows, over_the_day=False)
    # a stretch of days 2 to 4: a review's row is the position at that day's close, so day 1's row is what went in
    assert basket._holding(lambda i: review_, item, d[1:], before=True) == "股票 100%"
    screen_ = toy_held(rows, over_the_day=True)
    assert basket._holding(lambda i: screen_, item, d[1:], before=True) == "现金 100%"
    # a record that begins after the stretch does has nothing from the day before it
    late = toy_held(rows.iloc[2:], over_the_day=False)
    assert basket._holding(lambda i: late, item, d[1:], before=True) == "那时还没有记录"


def test_by_hand_the_days_a_holding_had_no_price_are_said():
    d = toy_days(4)
    rows = pd.DataFrame({"HYG": [1.0] * 4}, index=d)
    unpriced = pd.DataFrame({"HYG": [True, False, True, False]}, index=d)
    h = hd.Held(True, 0.0, "", weights=rows, unpriced=unpriced, over_the_day=True)
    said = basket._holding(lambda i: h, toy_book("甲", zeros(d)), d)
    assert said == "信用债 100%<small>HYG 有 2 天没有价格，按 0 记</small>"


def test_by_hand_a_futures_book_is_not_split_into_these_classes():
    d = toy_days(2)
    rows = pd.DataFrame({"ES": [1.0, 1.0]}, index=d)
    item = toy_book("甲", zeros(d), what="多空，期货", futures=True)
    assert basket._holding(lambda i: toy_held(rows), item, d) == basket.FUTURES_HELD
    assert basket._holding(lambda i: None, item, d) == basket.NOT_SAVED


def test_falls_the_basket_does_not_cover_whole_are_named_not_cut():
    d, spy, ief, books, r, lines = falls_world()

    def shown(days):
        cut = SimpleNamespace(
            chosen=r.chosen,
            held=SimpleNamespace(
                daily=r.held.daily.loc[days],
                sleeves=r.held.sleeves.loc[days],
                vol_before=r.held.vol_before,
            ),
        )
        kept = {k: v.loc[days] for k, v in lines.items()}
        return basket._share_falls(
            cut, None, lambda i: None, toy_market(spy, ief), kept
        )

    # the basket ends before the second fall's low (01-20): it is missing, not cut
    headline, html = shown(d[:10])
    assert headline.startswith("1 次股灾里有 1 次比同样波动的标普好")
    assert len(cells(html.split("<details")[0])) == 2  # the head and one fall
    assert "2020-01-15 起的那次没有算：低点在 2020-01-20，篮子记录到 2020-01-17 为止。" in html
    # it begins inside the first fall
    headline, html = shown(d[3:])
    assert "2020-01-07 起的那次没有算：篮子记录从 2020-01-09 才开始。" in html
    assert headline.startswith("1 次股灾里有 0 次")  # only the second, level with the S&P
    # and nothing at all
    headline, html = shown(d[3:8])
    assert headline == "篮子记录没有从头到尾盖住任何一次股灾。" and "<table" not in html


def test_the_headline_with_no_loss_and_with_no_market_beside_it():
    d = toy_days(3)
    x = d
    day = toy_market(pd.Series([np.nan, 0.0, 0.0], index=d))
    assert (
        basket._falls_headline(1, None, day, x, 0.012)
        == "1 次股灾；每一次都没亏（赚得最少的是 2020 年 1 月起的那次，+1.2%）。"
    )
    assert basket._falls_headline(3, 0, day, x, -0.25).startswith("3 次股灾里有 0 次")


def test_by_hand_the_holdings_put_in_words():
    said = basket._held_words
    assert said({"股票": (0.5, 0.0), "中长期美债": (0.25, 0.0)}) == "股票 50%、中长期美债 25%、现金 25%"
    assert said({"股票": (1.2, 0.0)}) == "股票 120%、借钱 20%"
    assert said({"股票": (0.0, -0.2), "商品": (0.3, 0.0)}) == "多：商品 30%；空：股票 20%"
    assert said({}) == "现金 100%"
    assert (
        said({"股票": (1.0, 0.0), "短债": (0.004, 0.0)}) == "股票 100%"
    )  # 0.4% of cash short: not worth a word


def months_world():
    """Five months with one day each that matters: all three fall in January and March, shares and Treasuries alone in
    April, the dollar with the shares' rise in February."""
    d = pd.bdate_range("2019-12-02", "2020-04-30")
    on = lambda day: [d.get_loc(pd.Timestamp(day))]  # noqa: E731
    spy, ief, a = zeros(d), zeros(d), zeros(d)
    for day, s, b, mine in (
        ("2020-01-15", -0.02, -0.01, -0.03),
        ("2020-02-14", 0.01, -0.01, 0.0),
        ("2020-03-16", -0.04, -0.01, 0.01),
        ("2020-04-15", -0.01, -0.01, -0.05),
    ):
        for series, x in ((spy, s), (ief, b), (a, mine)):
            put(series, on(day), [x])
    month = d.to_period("M")
    dollar = pd.Series(100.0, index=d)
    dollar[month == "2020-01"] = 99.0  # down on December
    dollar[month == "2020-02"] = 100.0
    dollar[month == "2020-03"] = 99.0  # down again
    dollar[month == "2020-04"] = 100.0
    return d, spy, ief, a, dollar


def test_by_hand_the_months_in_which_shares_bonds_and_the_dollar_fell():
    d, spy, ief, a, dollar = months_world()
    book = toy_book("甲", a)
    r = toy_result({"甲": a}, [book])
    market = put(
        zeros(d),
        [d.get_loc(pd.Timestamp(x)) for x in ("2020-01-15", "2020-03-16")],
        [-0.02, -0.01],
    )
    lines = {"篮子": r.held.daily, basket.MARKET_SHOWN: market}
    both = d.strftime("%Y-%m").isin(["2020-01", "2020-03"])  # January and March
    rows_a = pd.DataFrame({"SPY": np.where(both, 1.0, 0.0)}, index=d)
    rows_a["TLT"] = 1.0 - rows_a["SPY"]
    html = basket._three_down(
        r, None, lambda i: toy_held(rows_a), toy_market(spy, ief), lines, dollar
    )
    said = seen(html)
    assert "这 5 个整月里，股、债、美元一起跌的有 2 个" in said  # January and March
    assert "里股票和国债一起跌的月份是 3 个" in said  # April too, with the dollar up
    assert block(html, "股、债、美元一起跌的月份")[:3] == [
        ["", "篮子", "标普（10%波动）"],
        ["这些月份里亏钱的", "1 / 2 个月", "2 / 2 个月"],  # the basket made 1% in March
        ["平均每月", "-1.0%", "-1.5%"],  # (-3% + 1%) / 2 and (-2% - 1%) / 2
    ]
    assert ["甲", "股票 100%", "中长期美债 100%"] in block(html, "股、债、美元一起跌的月份")


def test_a_half_month_at_the_end_of_the_basket_is_no_month():
    d, spy, ief, a, dollar = months_world()
    r = toy_result({"甲": a.loc[:"2020-03-13"]}, [toy_book("甲", a)])
    market = toy_market(spy, ief)
    html = basket._three_down(
        r, None, lambda i: None, market, {"篮子": r.held.daily}, dollar
    )
    said = seen(html)
    assert "这 3 个整月里，股、债、美元一起跌的有 1 个" in said  # March is not whole: January alone


def test_the_dollar_index_is_dated_by_the_day_its_value_was_published(tmp_path):
    days = pd.bdate_range("2020-01-27", "2020-02-05")
    write(
        pd.DataFrame({"date": days, "value": range(100, 100 + len(days))}),
        tmp_path / basket.FRED.format("DTWEXBGS"),
    )
    reader = curves.Reader(tmp_path / "data")
    by_reference = basket.fred(reader, "DTWEXBGS")
    assert by_reference.index[0] == pd.Timestamp("2020-01-27")
    out = basket.fred(reader, "DTWEXBGS", by_release=True)
    # the H.10 release of Monday 3 February is usable from the close of Tuesday the 4th: January's last value
    # could not be read in January
    assert out.index.min() == pd.Timestamp("2020-02-04")
    assert out.loc["2020-02-04"] == 104.0  # the week to Friday 31 January
    assert basket.fred(reader, "VIXCLS") is None


def storm_world():
    """Sixty days with one stormy one (the 31st), and a basket whose days have a known average and spread."""
    d = toy_days(60)
    vix = pd.Series(15.0, index=d)
    vix.iloc[30] = 30.0  # the storm is days 21 to 41 (positions 20 to 40)
    a = zeros(d)
    put(a, range(20, 30), [0.011] * 10)
    put(a, [30], [0.001])
    put(a, range(31, 41), [-0.009] * 10)
    put(a, range(0, 19), [0.0045] * 19)
    put(a, [19], [-0.0005])
    put(a, range(41, 60), [-0.0055] * 19)
    return d, vix, a


def test_by_hand_the_stormy_days_and_the_others():
    d, vix, a = storm_world()
    r = toy_result({"甲": a}, [toy_book("甲", a)])
    inside = d[20:41]
    market = pd.Series(0.001, index=d)
    market.loc[inside] = -0.001
    lines = {"篮子": r.held.daily, basket.MARKET_SHOWN: market}
    rows_a = pd.DataFrame({"GLD": 0.0, "SHY": 1.0}, index=d)
    rows_a.loc[inside, ["GLD", "SHY"]] = [0.5, 0.0]
    html = basket._fearful(
        r,
        None,
        lambda i: toy_held(rows_a),
        toy_market(pd.Series(0.0, index=d)),
        lines,
        vix,
        None,
    )
    assert "这些段占篮子记录天数的约四成" in seen(html)  # 21 of 60
    rows = block(html, "恐慌指数高过 25 的日子，前后各 10 个交易日")
    assert rows[:6] == [
        ["一年的速度", "这些日子", "其余日子"],
        ["篮子", "+25.2%", "-12.6%"],  # 252 * 0.001 and 252 * -0.0005
        ["标普（10%波动）", "-25.2%", "+25.2%"],
        ["波动", "这些日子", "其余日子"],
        ["篮子", "15.9%", "7.9%"],  # 0.01 * sqrt(252) and 0.005 * sqrt(252)
        ["标普（10%波动）", "0.0%", "0.0%"],
    ]
    assert ["甲", "商品 50%、现金 50%", "短债 100%"] in rows
    # no date of a stormy day and no level of the index
    assert f"{d[30]:%Y-%m-%d}" not in html and "30.0" not in html


def test_by_hand_the_storm_share_is_only_said_in_tenths():
    # of 40 days: 2.5%, 5%, 30%, 47.5%, 92.5% and 95%
    said = [basket._about_share(k, 40) for k in (1, 2, 12, 19, 37, 38)]
    assert said == ["不到半成", "约一成", "约三成", "约五成", "约九成", "几乎全部"]


def test_the_days_without_a_price_are_not_counted_among_the_stormy_ones():
    d, vix, a = storm_world()
    r = toy_result({"甲": a}, [toy_book("甲", a)])
    inside = d[20:41]
    rows = pd.DataFrame({"GLD": 1.0}, index=d)
    unpriced = pd.DataFrame(False, index=d, columns=["GLD"])
    unpriced.loc[inside[:2], "GLD"] = True
    h = hd.Held(True, 0.0, "", weights=rows, unpriced=unpriced, over_the_day=True)
    market = toy_market(pd.Series(0.0, index=d))
    html = basket._fearful(
        r, None, lambda i: h, market, {"篮子": r.held.daily}, vix, None
    )
    said = seen(html)
    assert "GLD 有的日子没有价格，按 0 记" in said and "天没有价格" not in said
    # elsewhere the same days are counted
    assert "GLD 有 2 天没有价格" in basket._holding(lambda i: h, r.chosen[0], inside)


@pytest.mark.parametrize("asset_class", ["futures", "etf"])
def test_every_saved_book_of_a_futures_screen_is_marked_as_one(world, asset_class):
    reader = curves.Reader(world.data)
    run = screen(
        world.data, "sig_911", asset_class=asset_class, top_25=TOP, signal=BOTH
    )
    cover = reader.signal_run(run, "IDEA-911")
    books = basket.saved_books(cover, reader, "k", "n", "rest")
    futures = asset_class == "futures"
    assert [(i.key, i.futures) for i in books] == [
        ("k.long", futures),
        ("k.ls", futures),
    ]
    # a screen of futures settles at the close; any other screen books from one open to the next
    assert [basket._by_open(i) for i in books] == [not futures] * 2


def test_a_storm_the_basket_holds_in_part_is_left_out_of_both_sides():
    d, vix, a = storm_world()
    vix.iloc[55] = 40.0  # a second storm: days 46 to 60, all of it in the basket
    a = a.iloc[25:]
    r = toy_result({"甲": a}, [toy_book("甲", a)])
    html = basket._fearful(
        r,
        None,
        lambda i: None,
        toy_market(pd.Series(0.0, index=d)),
        {"篮子": r.held.daily},
        vix,
        None,
    )
    said = seen(html)
    assert "篮子记录只盖住一部分的段，两边都不算。" in said
    assert "这些段占篮子记录天数的约四成" in said  # 15 of the 35 days


def test_by_hand_the_old_book_before_and_after_september_2009():
    d = pd.bdate_range("2009-08-03", periods=40)  # 21 days of August, 19 of September
    storms = [d[2:7], d[25:29]]
    a = (
        0.10 / np.sqrt(252) * np.sqrt(39 / 40)
    )  # so that the record's spread a year is exactly 10%
    record = pd.Series(np.nan, index=d)
    before = np.arange(40) < 21
    hot = d.isin(storms[0].union(storms[1]))
    record[before & hot] = a
    record[before & ~hot] = -a  # 16 days
    record[~before & hot] = -a  # 4 days
    record[~before & ~hot] = a  # 15 days: twenty of each in all
    assert record.sum() == pytest.approx(0)
    mkt = -2 * record  # sized to 10% it is the record upside down
    html = basket._old_split(
        toy_book("旧底仓", record), toy_market(pd.Series(0.0, index=d)), storms, mkt
    )
    # a year's pace of a day a is 252 a = sqrt(252) * 0.10 * sqrt(39 / 40) = 156.7%
    assert cells(html) == [
        ["", "这些日子", "其余日子"],
        ["旧底仓 2009-08 到 2009-08", "+156.7%", "-156.7%"],
        ["标普（10%波动） 2009-08 到 2009-08", "-156.7%", "+156.7%"],
        ["旧底仓 2009-09 到 2009-09", "-156.7%", "+156.7%"],
        ["标普（10%波动） 2009-09 到 2009-09", "+156.7%", "-156.7%"],
    ]
    # a record that begins after the split has no two halves to set side by side
    late = toy_book("旧底仓", record[~before])
    assert (
        basket._old_split(late, toy_market(pd.Series(0.0, index=d)), storms, mkt) == ""
    )
    assert (
        basket._old_split(None, toy_market(pd.Series(0.0, index=d)), storms, mkt) == ""
    )


def recession_world():
    d = pd.bdate_range("2020-01-01", "2020-06-30")
    months = pd.date_range("2019-12-01", "2020-06-01", freq="MS")
    flag = pd.Series(0.0, index=months)
    flag["2020-03-01":"2020-04-01"] = 1.0
    spy = pd.Series(-0.002, index=d)
    ief = pd.Series(0.0005, index=d)
    return d, flag, spy, ief


def no_market_lake(monkeypatch):
    """The recessions read SPY for the strategies' own records; these cases need none."""
    for name in ("market", "_open_market"):
        monkeypatch.setattr(basket, name, lambda reader: None)


def test_by_hand_a_recession_the_basket_covers(monkeypatch):
    no_market_lake(monkeypatch)
    d, flag, spy, ief = recession_world()
    a = pd.Series(0.001, index=d)
    r = toy_result({"甲": a}, [toy_book("甲", a)])
    lines = {"篮子": r.held.daily, basket.MARKET_SHOWN: pd.Series(-0.001, index=d)}
    rows_a = pd.DataFrame({"SPY": 0.0, "TLT": 0.4}, index=d)
    rows_a.loc["2020-03":"2020-04", ["SPY", "TLT"]] = [0.6, 0.0]
    html = basket._recessions(
        r, None, None, lambda i: toy_held(rows_a), toy_market(spy, ief), lines, flag
    )
    assert "<b>2020-03 到 2020-04</b>" in html
    # 44 days: 1.001 ** 44 - 1, 0.999 ** 44 - 1, 0.998 ** 44 - 1, 1.0005 ** 44 - 1
    assert block(html, "经济衰退")[:6] == [
        ["", "这一段一共"],
        ["篮子", "+4.5%"],
        ["标普（10%波动）", "-4.3%"],
        ["标普本身", "-8.4%"],
        ["美债（IEF）", "+2.2%"],
        ["策略", "这些日子", "其余日子"],
    ]
    assert ["甲", "股票 60%、现金 40%", "中长期美债 40%、现金 60%"] in block(html, "经济衰退")


def test_by_hand_a_recession_the_basket_cannot_see(monkeypatch):
    d, flag, spy, ief = recession_world()
    n = len(d)
    assert n == 130
    turn = np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    a = pd.Series(0.002 + 0.010 * turn, index=d)  # +1.2% and -0.8% in turn
    b = pd.Series(-0.002 + 0.008 * turn, index=d)
    books = [toy_book("甲", a), toy_book("乙", b, clock="open")]
    frame = {"甲": a.loc["2020-05":], "乙": b.loc["2020-05":]}
    r = toy_result(frame, books)
    by_close = pd.Series(0.01 + 0.02 * turn, index=d)  # +3% and -1%
    by_open = pd.Series(-0.01 + 0.02 * turn, index=d)  # +1% and -3%
    monkeypatch.setattr(basket, "market", lambda reader: by_close)
    monkeypatch.setattr(basket, "_open_market", lambda reader: by_open)
    html = basket._recessions(
        r, None, None, lambda i: None, toy_market(spy, ief), {"篮子": r.held.daily}, flag
    )
    said = seen(html)
    assert "篮子的记录从 2020-05 到 2020-06，盖不住这一段" in said
    assert "标普用和它一样的记账时间" in said

    def sized(mean, swing, spread):
        """The recession's 44 days (22 of each kind) of a series scaled once to 10% over all 130."""
        k = 0.10 / (spread * np.sqrt(130 / 129) * np.sqrt(252))
        return ((1 + k * (mean + swing)) * (1 + k * (mean - swing))) ** 22 - 1

    def said_of(x):
        return basket._gain(x)

    assert block(html, "经济衰退") == [
        ["", "这一段一共", "同期标普（10%波动）"],
        ["甲", said_of(sized(0.002, 0.010, 0.010)), said_of(sized(0.01, 0.02, 0.02))],
        ["乙", said_of(sized(-0.002, 0.008, 0.008)), said_of(sized(-0.01, 0.02, 0.02))],
    ]
    assert "同一段里，标普本身 -8.4%，美债（IEF）+2.2%。" in said
    # the two clocks give different markets here, so a swap would show
    assert said_of(sized(0.01, 0.02, 0.02)) != said_of(sized(-0.01, 0.02, 0.02))


def test_a_recession_that_no_record_reaches_is_said_so(monkeypatch):
    no_market_lake(monkeypatch)
    d, flag, spy, ief = recession_world()
    late = d[d >= "2020-05-01"]
    a = pd.Series(0.001, index=late)
    r = toy_result({"甲": a}, [toy_book("甲", a)])
    html = basket._recessions(
        r, None, None, lambda i: None, toy_market(spy, ief), {"篮子": a}, flag
    )
    # the whole record begins after it, so there is nothing to say of that stretch
    assert "经济衰退" in html and "这些年份里没有碰到衰退。" in html


def test_a_recession_no_book_holds_whole_is_said_so(monkeypatch):
    no_market_lake(monkeypatch)
    d, flag, spy, ief = recession_world()
    a = pd.Series(0.001, index=d[d >= "2020-04-01"])  # the records begin inside it
    r = toy_result({"甲": a}, [toy_book("甲", a)])
    html = basket._recessions(
        r, None, None, lambda i: None, toy_market(spy, ief), {"篮子": a}, flag
    )
    assert "里面的策略和旧底仓也没有一条有完整记录。" in seen(html) and "<table" not in html


def test_days_that_are_never_fearful_have_no_two_halves():
    d, vix, a = storm_world()
    vix[:] = 15.0
    r = toy_result({"甲": a}, [toy_book("甲", a)])
    market = toy_market(pd.Series(0.0, index=d))
    html = basket._fearful(
        r, None, lambda i: None, market, {"篮子": r.held.daily}, vix, None
    )
    assert "这些年份里的日子分不成两半。" in html


def test_a_review_with_no_position_before_its_first_day_says_so():
    d = toy_days(4)
    review_ = toy_held(pd.DataFrame({"SPY": [1.0] * 4}, index=d), over_the_day=False)
    item = toy_book("甲", zeros(d))
    said = basket._holding(lambda i: review_, item, d[:3], before=True)
    assert said == "那时还没有持仓"


def test_the_s_and_p_beside_a_basket_of_screens_is_on_their_clock(monkeypatch):
    d = toy_days(40)
    swing = np.where(np.arange(40) % 2 == 0, 1.0, -1.0)
    open_days = pd.Series(0.001 + 0.01 * swing, index=d)
    monkeypatch.setattr(basket, "_open_market", lambda reader: open_days)
    close = pd.Series(-0.5, index=d)
    r = SimpleNamespace(
        chosen=[
            toy_book("甲", zeros(d), clock="open"),
            toy_book("乙", zeros(d), clock="open"),
        ],
        held=SimpleNamespace(daily=zeros(d)),
        lines=pd.DataFrame({"market": close}),
    )
    beside, said = basket._sp_beside(r, None)
    assert said == "这些策略都按开盘到开盘记账，旁边的标普也按开盘算。"
    k = 0.10 / (
        0.01 * np.sqrt(40 / 39) * np.sqrt(252)
    )  # one number over the basket's days
    pd.testing.assert_series_equal(beside, open_days * k, check_names=False)
    # one strategy of another clock, or one of futures, and it is the page's own line again
    for other in (
        toy_book("丙", zeros(d), clock="close"),
        toy_book("丙", zeros(d), clock="open", what="只做多", futures=True),
    ):
        r.chosen = [r.chosen[0], other]
        beside, said = basket._sp_beside(r, None)
        assert said == ""
        pd.testing.assert_series_equal(beside, r.lines["market"])


def test_a_screens_holdings_are_proven_from_its_run_and_kept(world):
    run, saved, whole = screened(world.data, "sig_910")
    told = world.data / "signal_runs/sig_910/h1/signal_eval.json"
    said = json.loads(told.read_text())
    told.write_text(json.dumps({**said, "cost_bps_one_way": 5.0}))
    reader = curves.Reader(world.data)
    cover = reader.signal_run(run, "IDEA-910")
    items = basket.saved_books(cover, reader, "IDEA-910", "IDEA-910", "pass")
    assert [i.key for i in items] == ["IDEA-910.long", "IDEA-910.ls"]
    assert all(i.saved.is_file() and i.kind == "screen" for i in items)
    for item in items:
        h = basket.proven(reader, item)
        assert h.proof, h.reason
    long_book, short_book = items
    days = long_book.daily.index
    desk = world.desk
    first = desk._stood(long_book)
    assert first.proof and desk._stood(long_book) is first  # worked out once
    said_long = basket._holding(desk._stood, long_book, days)
    assert said_long.startswith("其他 ")  # the made-up funds are in no class
    assert basket._holding(desk._stood, short_book, days).startswith("多：其他")
    # days that the holdings do not give back get none: here the saved ones are moved by a millionth
    moved = replace(long_book, daily=long_book.daily + 1e-6)
    assert not basket.proven(reader, moved).proof
    assert basket._holding(desk._stood, moved, days) == basket.NOT_SAVED


def test_a_book_without_a_file_or_with_a_broken_one_has_no_holdings(world):
    reader = curves.Reader(world.data)
    item = basket.Item("x", "x", "账", HELD, "close")
    assert basket.proven(reader, item) is None and world.desk._stood(item) is None
    gone = replace(item, saved=world.data / "nowhere.parquet", kind="review")
    assert basket.proven(reader, gone) is None and world.desk._stood(gone) is None


def fred(world, series: str, values: pd.Series):
    write(
        pd.DataFrame({"date": values.index, "value": values.to_numpy()}),
        world.root / basket.FRED.format(series),
    )


def crisis(world, *keys):
    return ask(
        world,
        "&".join(["go=1", *(f"s={k}" for k in keys), "w=equal_vol", "part=crisis"]),
    )


def made_up_lake(world):
    """A share fund with two falls, a bond fund that falls with it, a VIX with one stormy day, a dollar and NBER's
    months, all made up: what the block reads from the lake."""
    total = pd.Series(BILL, index=DAYS)
    total.iloc[900:910] = -0.015
    total.iloc[910:960] = 0.004
    total.iloc[1700:1710] = -0.012
    bars = pd.DataFrame(
        {
            "session_date": DAYS,
            "ret_total": total.to_numpy(),
            "close": 100 * (1 + total).cumprod().to_numpy(),
            "open": 100 * (1 + total).cumprod().shift(1).fillna(100).to_numpy(),
            "tr_index": 100 * (1 + total).cumprod().to_numpy(),
        }
    )
    write(bars, world.root / basket.SPY)
    bond = pd.Series(BILL, index=DAYS)
    bond.iloc[900:910] = -0.003
    bond.iloc[1700:1710] = -0.003
    write(
        pd.DataFrame({"session_date": DAYS, "ret_total": bond.to_numpy()}),
        world.root / IEF,
    )
    vix = pd.Series(15.0, index=DAYS)
    vix.iloc[900] = 31.7
    fred(world, "VIXCLS", vix)
    step = pd.Series(0.01, index=DAYS)
    step[DAYS.to_period("M") == "2016-06"] = -0.05
    fred(world, "DTWEXBGS", 100 + step.cumsum())
    months = pd.date_range("2012-01-01", "2019-12-01", freq="MS")
    flag = pd.Series(0.0, index=months)
    flag["2017-03-01":"2017-05-01"] = 1.0
    fred(world, "USREC", flag)


def test_the_crisis_block_is_closed_and_empty_until_it_is_opened(world):
    html = ask(world, f"go=1&s={POOL}&s={LONG}")
    assert (
        '<details class="rh-bkall" data-k="bk-crisis"><summary>危机时期</summary>' in html
    )
    assert "股灾" not in seen(html) and "打开这一栏时才算。" in html
    assert "还没有勾策略。" in seen(crisis(world))


def test_the_whole_block_is_drawn_from_the_lake(world):
    made_up_lake(world)
    html = crisis(world, POOL, LONG)
    for title in (
        "股灾",
        "股、债、美元一起跌的月份",
        "恐慌指数高过 25 的日子，前后各 10 个交易日",
        "经济衰退",
    ):
        assert f"<h3>{title}</h3>" in html
    assert "次股灾里有" in seen(html)
    assert basket.NOT_SAVED in html  # the fixture's review saved no replay
    part = seen(html.split("<h3>恐慌指数")[1])
    assert "31.7" not in html and f"{DAYS[900]:%Y-%m-%d}" not in part
    assert "过线" not in seen(html) and "没过线" not in seen(html)


def test_a_missing_series_costs_only_its_own_part(world):
    made_up_lake(world)
    said = seen(crisis(world, POOL, LONG))
    for series in ("VIXCLS", "DTWEXBGS", "USREC"):
        (world.root / basket.FRED.format(series)).unlink()
    cut = seen(crisis(world, POOL, LONG))
    for sentence in (
        "读不到美元指数（DTWEXBGS）",
        "读不到盖住这些年份的 VIX",
        "读不到 NBER 的衰退月份",
    ):
        assert sentence in cut and sentence not in said
    (world.root / IEF).unlink()
    assert "读不到盖住这些年份的 SPY 或 IEF 数据，这一栏算不了" in seen(crisis(world, POOL, LONG))


def test_the_crisis_block_is_asked_for_the_same_way():
    told = subprocess.run(
        ["node", "-e", RUN_THE_FOLD.replace("bk-deep", "bk-crisis"), basket.SCRIPT],
        capture_output=True,
        text=True,
        check=True,
    )
    seen_, url = json.loads(told.stdout)
    assert seen_ == [0, 1, "没算出来：收起这一栏再打开，试一次。", "", 2, "<h3>ok</h3>", 2]
    assert url == "/basket?part=crisis&go=1&s=M-900"
