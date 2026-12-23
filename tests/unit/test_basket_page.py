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
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.portfolio import basket as bk
from alpha_research.research_pack.home import (
    basket,
    curves,
    page,
    pipeline,
    server,
    state,
)
from alpha_research.research_pack.home.gitsrc import SGT
from knowledge.shared import book_chart
from tests.unit import test_research_home as pages

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 23, 10, 0, tzinfo=SGT)
DAYS = pd.bdate_range("2013-01-01", "2019-12-31")
BILL = 0.0002  # a day: 5.04% a year
POOL, LONG, SHORT = "M-900", "IDEA-902.long", "IDEA-902.ls"


def made_up(seed: int, sharpe: float, vol: float, days=DAYS) -> pd.Series:
    """Random daily returns whose Sharpe ratio and volatility are exactly the ones asked for."""
    x = np.random.default_rng(seed).normal(size=len(days))
    x = (x - x.mean()) / x.std(ddof=1)
    return pd.Series((x + sharpe / np.sqrt(252)) * vol / np.sqrt(252), index=days)


MARKET = made_up(1, 0.5, 0.17)  # above cash
FIXED = made_up(2, 0.6, 0.06) + 0.1 * MARKET  # the pool's one member, above cash
FIXED.iloc[0] = -BILL  # a review's first value is its start: no return that day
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
    (folder / "signal_eval.json").write_text(json.dumps({"asset_class": asset_class}))
    return {
        "signal_id": signal_id,
        "spec_hash": "h1",
        "run": f"{signal_id}@h1",
        "at": NOW,
        "verdict": "PASS",
    }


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


def lake(root):
    write(pd.DataFrame({"date": DAYS, "value": BILL * 25200}), root / curves.LAKE_BILLS)
    spy = pd.DataFrame({"session_date": DAYS, "ret_total": (MARKET + BILL).to_numpy()})
    write(spy, root / basket.SPY)


def row(card, title, outcome):
    r = pipeline.Row(card, "slug", "", "")
    r.zh, r.outcome = title, outcome
    return r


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
        repo=SimpleNamespace(sha="abc123def4567890"),
        rows=[
            row("IDEA-901", "池子里的那一条", "fail"),
            row("IDEA-902", "通过的那一条", "pass"),
            row("IDEA-903", "没通过的那一条", "fail"),
            row("IDEA-904", "", ""),
            row("IDEA-905", "只在训练年份里的", ""),
        ],
        covers=covers,
        pool=[
            {"strategy_id": "book_v1", "state": "candidate", "run": "run1"},
            {"strategy_id": "gone_v1", "state": "retired", "run": "run9"},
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
    assert pills[0] == ("blocked", "策略池：候选")
    assert pills[1] == ("pass", pipeline.OUTCOME_ZH["pass"])
    assert pills[3] == ("fail", pipeline.OUTCOME_ZH["fail"])
    assert pills[4] == ("other", "还没定论")
    world.v.rows[1].outcome = "fail"  # the word is the row's, this page has none
    assert ("rest", "IDEA-902") in shelved(world)


def test_each_book_says_which_saved_book_it_is_and_whether_it_can_be_held(world):
    on = shelved(world)
    told = {
        i.key: (i.name, i.what, i.clock, i.held) for c in on.values() for i in c.items
    }
    assert told == {
        POOL: (f"{POOL} 示例旧账", "正式评审的账，只做多", "close", True),
        LONG: ("IDEA-902 只做多", "只做多，排在最前的 25 只", "open", True),
        SHORT: ("IDEA-902 多空", "多空", "open", False),
        "M-020": ("M-020 风险平价核心", "研究里存下来的账，只做多", "close", True),
        "IDEA-903": ("IDEA-903", "加了门控的账，只做多", "close", True),
        "IDEA-904.ls": ("IDEA-904 多空", "多空，期货", "open", True),
    }
    # the form that can be held stands first, and is the one ticked for a passed card
    assert [i.key for i in on["pass", "IDEA-902"].items] == [LONG, SHORT]


def test_a_book_that_sold_short_is_not_called_long_only(world):
    run = condition(world.data, "cond_906", made_up(9, 0.1, 0.1), short=True)
    reader = curves.Reader(world.data)
    (book,) = basket.saved_books(
        reader.signal_run(run, "IDEA-906"), reader, "k", "n", "rest"
    )
    assert book.what == "加了门控的账"


def test_every_series_is_the_return_above_cash(world):
    """A screen's book is saved above cash; a review and a condition test save total returns, the bill rate comes off."""
    got = {i.key: i.daily for c in world.desk.cards(world.v) for i in c.items}
    pd.testing.assert_series_equal(got[LONG], TOP, check_names=False, check_freq=False)
    for key, true in ((POOL, FIXED), ("M-020", BASE)):
        assert np.allclose(got[key].to_numpy(), true.to_numpy(), atol=1e-9), key
    assert np.allclose(
        basket.market(curves.Reader(world.data)).to_numpy(), MARKET.to_numpy()
    )


def test_a_run_whose_files_are_gone_says_so_and_cannot_be_ticked(world):
    world.v.covers["IDEA-902"] = curves.Reader(world.data).signal_run(
        {**screen(world.data, "sig_902", signal=BOTH), "spec_hash": "h7"}, "IDEA-902"
    )
    world.v.pool.append({"strategy_id": "lost_v1", "state": "paper", "run": "run7"})
    on = shelved(world)
    assert on["pass", "IDEA-902"].problem.startswith(curves.MISSING)
    assert not on["pass", "IDEA-902"].items
    assert on["pool", ""].problem == "账本里没有它的运行"
    text = seen(ask(world))
    assert curves.MISSING in text and "策略池：模拟盘" in text


def test_a_computer_without_the_lake_still_opens_the_page(world):
    """CI has no data: no bill rate, so nothing that needs one; no SPY, so its cells are empty."""
    shutil.rmtree(world.root / "data_lake")
    world.v.covers["IDEA-901"] = curves.Reader(world.data).review_run(
        {"run": "run1", "at": NOW, "verdict": "REVISE"}, "IDEA-901"
    )
    text = seen(ask(world))
    assert "没有国库券利率，算不出超过现金的收益" in text
    assert "这台电脑上没有标普 500 的数据" in text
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
def test_the_first_open_ticks_the_pool_and_what_passed(world):
    html = ask(world)
    assert ticked(html) == [POOL, LONG]
    text = seen(html)
    assert text.count("样本内") >= 4 and "2013-01-01 到 2019-12-31，共 84 个月" in text
    assert "等波动等权（默认）" in text
    # the switch starts off: what did not pass is in the page, and not shown
    assert 'id="rh-bkall" name="all" value="1">' in html
    assert ".rh-sbx:not(:checked) ~ .rh-bkt-rest { display: none; }" in html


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
        assert ticked(html) == [POOL] and f"没有算进来：{card}。" in seen(html)


def test_an_address_opens_the_basket_it_names(world):
    html = ask(world, f"go=1&w=least_vol&s={SHORT}&s={POOL}")
    assert sorted(ticked(html)) == sorted([POOL, SHORT])
    assert '<option value="least_vol"' in html
    assert re.search(r'value="least_vol"[^>]* selected', html)
    assert "按 DX163 不能照着持有，只作比较" in seen(html)
    assert "勾一条或几条策略，马上算出放在一起的结果" in seen(ask(world, "go=1"))


def test_what_did_not_pass_counts_only_with_the_switch_on(world):
    off = seen(ask(world, f"go=1&s={POOL}&s=IDEA-903"))
    assert "这几条现在不在货架上，没有算进来：IDEA-903。" in off
    on = ask(world, f"go=1&all=1&s={POOL}&s=IDEA-903")
    assert sorted(ticked(on)) == ["IDEA-903", POOL]
    assert "IDEA-903：检验没通过或还没定论，只供比较。" in seen(on)


def test_a_word_from_the_address_is_shown_as_text_never_run(world):
    html = ask(world, "go=1&w=%3Cb%3E&s=%3Cscript%3Ealert(1)%3C/script%3E")
    assert "<script>alert(1)" not in html and "&lt;script&gt;alert(1)" in html
    assert re.search(r'value="equal_vol"[^>]* selected', html)


def test_a_part_is_the_results_alone(world):
    html = ask(world, f"part=1&go=1&s={POOL}&s={LONG}")
    assert "<form" not in html and "<html" not in html and "备选单" in html
    assert html in ask(world, f"go=1&s={POOL}&s={LONG}")


def test_the_page_shows_the_calculations_own_numbers(world):
    """The basket worked out by hand in plain pandas from the saved files, against what the page prints."""
    text = seen(ask(world, f"go=1&s={POOL}&s={SHORT}"))
    ten = lambda x: x * 0.10 / (x.std() * np.sqrt(252))  # noqa: E731
    both = (ten(FIXED) + ten(BOTH)) / 2
    month = lambda x: (1 + x).groupby(x.index.to_period("M")).prod() - 1  # noqa: E731
    r = month(ten(FIXED)).corr(month(ten(BOTH)))
    # one book ends its day at the open, the other at the close: their volatility together comes from the months
    vol = 0.10 * np.sqrt((1 + r) / 2)
    sharpe = both.mean() * 252 / vol
    grown = (1 + both * 0.10 / vol).cumprod()
    deepest = (grown / grown.cummax().clip(lower=1.0) - 1).min()
    assert f"篮子的夏普 {sharpe:.2f}，最大回撤 {100 * deepest:.1f}%" in text
    assert f"合起来的波动，调到 10% 之前 {100 * vol:.1f}%" in text
    own, pool = BOTH.mean() / BOTH.std(), FIXED.mean() / FIXED.std()
    line = r * pool * np.sqrt(252)
    assert f"它自己的夏普 {own * np.sqrt(252):.2f}，门槛 {line:.2f}" in text


def test_the_pool_table_and_the_pair_table_give_one_correlation(world):
    """A month's compounding depends on the size of the position: both tables take every book at 10% volatility."""
    items = [i for c in world.desk.cards(world.v) for i in c.items]
    by = {i.key: i for i in items}
    mkt = basket.market(world.desk.reader)
    r = basket.work([by[POOL], by[LONG]], [by[POOL]], by["M-020"], mkt, "equal_vol")
    ((new, against),) = r.added
    assert new.key == LONG
    for kind in bk.KINDS:
        pair = r.corr[kind].of(by[POOL].name, by[LONG].name)
        assert pair.value == pytest.approx(against.corr[kind].value, abs=1e-12), kind
    assert [i.key for i, _ in r.beside] == [POOL, LONG]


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


def added(own, line, gap_t, before=0.5, after=0.52, little=0.51):
    books = [{"sharpe": x} for x in (own, before, little, after)]
    return SimpleNamespace(
        own=books[0],
        before=books[1],
        little=books[2],
        after=books[3],
        line=line,
        gap=own - line,
        t=gap_t,
        share=0.5,
        clears=own > line,
    )


def test_the_answer_in_words():
    def said(tier="pass", held=True, **numbers):
        item = basket.Item("X", "X", "", BOTH, "open", held, tier)
        return basket._verdict(item, added(**numbers), "池子")

    answer, why = said(own=0.1, line=0.2, gap_t=-0.4)
    assert answer == "不值得加" and "没到门槛" in why
    answer, why = said(own=0.3, line=0.2, gap_t=0.4, after=0.45)
    assert answer == "过了门槛，但高出的部分可能只是运气" and "反而是 0.45：放多了" in why
    answer, why = said(own=0.9, line=0.2, gap_t=2.6, after=0.7)
    assert answer == "过了门槛，值得加一点" and "不太像运气" in why and "到 0.70。" in why
    # the words go by the two decimals the page shows: 0.499 after 0.501 is no loss anyone can see
    why = said(own=0.3, line=0.2, gap_t=0.4, before=0.501, after=0.499)[1]
    assert "还是 0.50。" in why and "反而" not in why
    assert "夏普从 0.50 到 0.51；" in why
    why = said(own=0.3, line=0.2, gap_t=0.4, little=0.503)[1]
    assert "放一成进去，池子的夏普还是 0.50；" in why
    # however large the margin, what did not pass or cannot be held is never told to go in
    assert said("rest", own=0.9, line=0.2, gap_t=2.6)[0].endswith("检验没通过或还没定论，先不能加")
    assert said(held=False, own=0.9, line=0.2, gap_t=2.6)[0].endswith("不能照着持有，只作比较")
    # below the hurdle, any amount lowers the pool's Sharpe; where the pool itself lost money only a little of it surely does
    assert "放多少进去" in said(own=0.1, line=0.2, gap_t=-0.4)[1]
    why = said(own=-0.3, line=-0.1, gap_t=-0.4, before=-0.2)[1]
    assert "池子自己就没赚到钱，门槛只能当参考" in why
    assert "放一点点进去，池子的夏普就会变低" in why and "放多少进去" not in why
    # in the market's bad months: by the one decimal shown, and true whether the two lost or earned
    words = ("worse", "same", "better")
    assert basket._in_a_fall(-0.0044, -0.0041, words) == "same"
    assert basket._in_a_fall(-0.045, -0.004, words) == "worse"
    assert basket._in_a_fall(0.007, -0.004, words) == "better"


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


def test_the_chart_is_the_shared_one_with_registered_names(world, tmp_path):
    html = ask(world)
    saved = tmp_path / "2026-12-23_IDEA-902_假数据_策略回测.html"
    saved.write_text(html, encoding="utf-8")
    assert book_chart.check_page(saved) is None
    assert 'data-same-vol="open"' in html
    models = yaml.safe_load(
        (ROOT / "alpha_research/research/lineage/models.yaml").read_text("utf-8")
    )
    names = {m["id"]: m["name"] for m in models}
    for label, _, _ in basket.LINES.values():
        key, _, name = label.partition(" ")
        assert names[key] == name
    assert names[basket.BASE[0]].startswith(basket.BASE[1])
    assert (ROOT / basket.BASE[2].partition("#")[0]).exists()


# ---------------------------------------------------------------- the list, and the one write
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
    assert (keep["first"], keep["last"], keep["months"]) == (
        "2013-01-01",
        "2019-12-31",
        84,
    )
    assert keep["commit"] == "abc123def456" and keep["looked"] == 1
    text = seen(ask(world, f"go=1&s={POOL}&s={LONG}"))
    shown = f"篮子的夏普 {keep['basket']['sharpe']:.2f}，最大回撤 {100 * keep['basket']['max_dd']:.1f}%"
    assert shown in text and "已在备选单，拿掉" in text
    # it is on the list whatever is ticked, and its name leads back to it
    other = ask(world, "go=1")
    again = f"/basket?go=1&amp;w=equal_vol&amp;s={POOL}&amp;s={LONG}"
    assert f'href="{again}"' in other
    assert send(world, "drop", keys) == (200, {"ok": True, "new": True})
    assert send(world, "drop", keys) == (200, {"ok": True, "new": False})
    assert "还没有记过" in seen(ask(world))
    assert len(world.desk.file.read_text("utf-8").splitlines()) == 3  # only added to


def test_a_kept_basket_can_go_after_its_strategy_has_left_the_shelf(world):
    send(world, "keep", [POOL, LONG])
    world.v.covers.pop("IDEA-902")
    assert send(world, "keep", [LONG]) == (400, {"why": "有的策略不在货架上"})
    assert send(world, "drop", [POOL, LONG]) == (200, {"ok": True, "new": True})


def test_the_count_is_of_different_baskets(world):
    for keys, method in (
        ([POOL, LONG], "equal_vol"),
        ([LONG, POOL], "equal_vol"),  # the same basket
        ([POOL, LONG], "equal_risk"),  # another weighting is another basket
        ([POOL], "equal_vol"),  # one strategy is no basket
    ):
        send(world, "look", keys, method)
    assert len(world.desk.file.read_text("utf-8").splitlines()) == 2
    third = seen(ask(world, f"go=1&s={POOL}&s={SHORT}"))
    assert "到现在看过 3 个不同的篮子" in third
    alone = seen(ask(world, f"go=1&s={POOL}"))
    assert "只有一条策略，不算一个篮子，看了不计数" in alone and "这个数" not in alone


def test_a_line_that_cannot_be_read_is_counted_not_hidden(world):
    send(world, "keep", [POOL, LONG])
    with open(world.desk.file, "a", encoding="utf-8") as f:
        f.write('{half\n{"do": "keep", "s": "abc", "w": "equal_vol"}\n')
    text = seen(ask(world))
    assert "备选单文件里有 2 行读不出来" in text and "IDEA-902 只做多" in text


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
        assert len(world.desk.file.read_text("utf-8").splitlines()) == 1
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
    # one click from the page of a card that passed or is in the pool, and only from there
    for card, there in (("IDEA-208", True), ("IDEA-209", True), ("IDEA-205", False)):
        link = f'<a href="/basket?card={card}">放进篮子看</a>'
        assert (link in app.get(f"/topic/{card}")[2].decode()) is there, card
    body = json.dumps({"s": ticked(text), "w": "equal_vol"}).encode()
    assert app.post("/basket/keep", body)[0] == 200
    assert db.read_bytes() == before and not page.Links().reports
