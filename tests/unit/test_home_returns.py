"""The home page's 收益分布 (G306): ``/returns`` and the folded block on a card's page.

Every series here is made up (the strategy basket's test shelf): no market data and no saved run.
"""

import gzip
import json
import math
import re
from html import unescape
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from alpha_research.portfolio import at_close
from alpha_research.portfolio import return_shape as rs
from alpha_research.research_pack.home import basket, curves, friends, page, shapes
from tests.unit.test_basket_page import (
    BASE,
    BILL,
    DAYS,
    MARKET,
    made_up,
    screened,
    seen,
    world,
    write,
)
from tests.unit.test_home_friends import NOW as FRIENDS_NOW
from tests.unit.test_home_friends import site
from tests.unit.test_research_home import app, home

pytestmark = [pytest.mark.unit, pytest.mark.usefixtures("open_booked")]
MARK_FILE = at_close.mark_file  # the real one, before any test stands another in
FIXTURES = (app, home, site, world)  # imported for pytest to find them by name


def spy_file():
    """SPY as the lake keeps it: its total return is the shelf's S&P 500; a made-up gap over each night, so that a day
    from open to open is another number than the day from close to close."""
    total = MARKET + BILL
    close = 100 * (1 + total).cumprod()
    gap = made_up(21, 0.0, 0.08)
    opened = close.shift(1).fillna(100.0) * (1 + gap)
    return pd.DataFrame(
        {
            "session_date": DAYS,
            "ret_total": total.to_numpy(),
            "open": opened.to_numpy(),
            "close": close.to_numpy(),
        }
    )


@pytest.fixture
def shelf(world):
    """The basket's test shelf, with the pool's member as the old base book, the two yardsticks' file, and SPY with its
    opens and closes."""
    world.v.covers["IDEA-901"].model = shapes.OLD_BASE
    write(spy_file(), world.root / basket.SPY)
    frame = pd.DataFrame(
        {
            "none": BASE + BILL,
            "cash": BILL,
            "SPY": MARKET + BILL,
            "60/40": 0.6 * MARKET + BILL,
        },
        index=DAYS,
    )
    packed = gzip.compress(frame.to_csv().encode())
    path = basket.BASE[2].split("#")[0]
    world.desk.blob = lambda repo, asked: packed if asked == path else b""
    return world


def get(world, path):
    status, kind, body = world.app.get(path)
    assert status == 200 and kind.startswith("text/html")
    return body.decode()


def books(world):
    return {b.key: b for b in world.app.returns.books(world.v)}


def figures(text):
    return [
        json.loads(unescape(x)) for x in re.findall(r'data-shp-fig="([^"]*)"', text)
    ]


def test_the_page_lists_the_yardsticks_and_every_saved_book(shelf):
    on = books(shelf)
    cards = shelf.app.basket.cards(shelf.v)
    assert set(on) == {"SPX", "MIX6040"} | {i.key for c in cards for i in c.items}
    assert on["SPX"].group == "yard" and on["SPX"].shape.market is None
    assert on["IDEA-902.long"].group == "pass" and on["IDEA-903"].group == "fail"
    assert on["M-020"].group == "none" and on["IDEA-904.ls"].group == "open"
    assert on["IDEA-902.long"].name.endswith("（只买）")
    assert on["IDEA-902.ls"].name.endswith("（有买有卖）")
    assert on["IDEA-902.long"].shape.market is not None  # S&P 500 taken out
    text = unescape(seen(get(shelf, "/returns")))
    for said in ("收益分布", "参照", "S&P 500", "60/40", "通过", "没通过", "还没检验"):
        assert said in text
    assert rs.NOT_A_PASS in text and rs.SIZE_NOTE in text


def test_the_line_of_luck_counts_the_strategies_and_not_the_yardsticks(shelf):
    mine = [b for b in books(shelf).values() if not b.yard and b.shape]
    right = sum(b.shape.average.side > 0 for b in mine)
    text = seen(get(shelf, "/returns"))
    assert rs.luck_sentence(len(mine), right) in text
    assert len(mine) == len(books(shelf)) - 2


def test_the_first_picture_stands_in_the_order_of_t(shelf):
    text = get(shelf, "/returns")
    rows = re.findall(r'class="(?:rh-)?shp-row[^"]*" data-shp-open="([^"]+)"', text)
    on = books(shelf)
    ts = [on[unescape(k)].shape.average.t for k in rows]
    assert ts == sorted(ts, reverse=True)
    assert set(rows) == {k for k, b in on.items() if b.shape}


def test_sharpe_and_correlation_are_the_modules_own_on_the_days_both_have(shelf):
    on = books(shelf)
    one, base = on["IDEA-902.long"], on[shapes.OLD_BASE]
    want = rs.beside(one.daily, base.daily)
    assert one.beside == want
    assert one.spx == pytest.approx(
        rs.month_correlation(one.daily.loc[want.first : want.last], on["SPX"].daily)[0]
    )
    assert base.beside.corr == pytest.approx(1.0)
    table = get(shelf, "/returns")
    head = [unescape(h) for h in re.findall(r'data-shp-col="\d+">([^<]+)<', table)]
    assert head[:5] == list(shapes.HEADS[:5]) and head[1] == "夏普"
    assert f'data-h="夏普" data-v="{round(want.sharpe, 6)}"' in table


def test_all_dots_of_the_second_picture_stand_on_one_stretch_of_days(shelf):
    on = books(shelf)
    s = shapes.scatter(list(on.values()))
    base = on[shapes.OLD_BASE]
    assert s.window == (base.span[0], base.span[1])
    assert {d[0].key for d in s.dots} == set(on) and not s.out
    assert shapes.OLD_BASE not in {d[0].key for d in s.strategies}
    text = seen(get(shelf, "/returns"))
    assert f"{s.window[0]:%Y-%m-%d} 到 {s.window[1]:%Y-%m-%d}" in text
    short = shapes.Book("x", "", "很晚才开始", "open", made_up(9, 0.2, 0.1, DAYS[-200:]))
    s = shapes.scatter(shapes.assemble([short], list(on.values()), base.daily, None))
    assert [b.key for b in s.out] == ["x"] and "很晚才开始" in shapes.left_out(s)


def test_without_the_old_base_book_the_page_stands_and_says_so(world):
    text = seen(get(world, "/returns"))  # no M-010 and no yardsticks on this shelf
    assert "读不到旧底仓，这张图画不了" in text
    assert shapes.scatter(world.app.returns.books(world.v)) is None


def test_a_card_has_its_pictures_on_demand(shelf):
    fragment = get(shelf, "/returns?part=card&card=IDEA-902")
    assert "<html" not in fragment and fragment.count("<article") == 2
    drawn = figures(fragment)
    assert len(drawn) == 8  # days, big losses, the average, months: twice
    on = books(shelf)
    shape = on["IDEA-902.long"].shape
    assert sum(drawn[0]["data"][0]["y"]) == shape.daily.n == shape.days - shape.aside
    assert drawn[1]["data"][0]["y"] == [b.count for b in rs.tail_bars(shape.daily)]
    reds = [s["x0"] for s in drawn[2]["layout"]["shapes"][:-1]]
    assert reds == pytest.approx([100 * r for r in rs.red_lines(shape.average)])
    text = seen(fragment)
    assert rs.t_sentence(shape.average) in unescape(text)
    assert "怎么看" in text and "说明什么" in text and 'href="/returns"' in fragment


def test_one_book_by_its_key(shelf):
    fragment = get(shelf, f"/returns?part=book&key={shapes.OLD_BASE}")
    assert fragment.count("<article") == 1 and len(figures(fragment)) == 4
    for asked in (
        "part=book&key=nothing",
        "part=card&card=",
        "part=card&card=IDEA-905",
    ):
        assert "没有这条策略的每日收益" in get(shelf, f"/returns?{asked}")


def test_a_negative_average_has_its_red_line_on_the_left_too(shelf):
    a = rs.average_of(made_up(10, -0.8, 0.1))
    lines = shapes.average_fig(a)["layout"]["shapes"]
    assert [s["x0"] < 0 for s in lines[:-1]] == [False, True]
    assert lines[-1]["x0"] == pytest.approx(100 * a.yearly, abs=1e-5)


def test_only_a_card_with_a_saved_series_has_the_folded_block(shelf):
    links = shelf.app.links("", shelf.v)
    block = shelf.app.returns.card_block(shelf.v, "IDEA-902", links)
    assert 'data-shp-card="IDEA-902"' in block and "<details>" in block
    assert "<details open" not in block and 'data-shp-fig="{' not in block
    assert shelf.app.returns.card_block(shelf.v, "IDEA-905", links) == ""
    assert shelf.app.returns.card_block(shelf.v, "IDEA-999", links) == ""


def test_the_cards_page_carries_the_block_the_server_hands_in(app, monkeypatch):
    assert "data-shp-card" not in app.get("/topic/IDEA-205")[2].decode()
    marker = '<section id="shp-marker"></section>'
    monkeypatch.setattr(app.returns, "card_block", lambda v, card, links: marker)
    text = app.get("/topic/IDEA-205")[2].decode()
    assert marker in text and text.index(marker) < text.index('class="rh-tcols"')


def test_a_fault_in_the_block_leaves_the_cards_page_standing(app, monkeypatch):
    def broken(v, card, links):
        raise KeyError("made up")

    monkeypatch.setattr(app.returns, "card_block", broken)
    status, _, body = app.get("/topic/IDEA-205")
    assert status == 200 and "收益分布显示不出来" in body.decode()


def test_reading_the_page_writes_nothing(shelf):
    before = {p: p.stat().st_mtime_ns for p in shelf.root.rglob("*") if p.is_file()}
    get(shelf, "/returns")
    get(shelf, "/returns?part=card&card=IDEA-902")
    after = {p: p.stat().st_mtime_ns for p in shelf.root.rglob("*") if p.is_file()}
    assert after == before


def test_a_new_record_changes_the_group_while_main_stays(shelf):
    assert books(shelf)["IDEA-903"].group == "fail"
    next(r for r in shelf.v.rows if r.id == "IDEA-903").outcome = "pass"
    assert books(shelf)["IDEA-903"].group == "pass"


def test_a_private_and_a_too_short_book_say_so(shelf):
    on = books(shelf)
    base = on[shapes.OLD_BASE]
    private = shapes.Book("p", "IDEA-967", "授权数据的那条", "fail", base.daily, private=True)
    short = shapes.Book("s", "IDEA-968", "只有几天的那条", "open", base.daily.iloc[:3])
    mine = shapes.assemble([private, short], [on["SPX"]], base.daily, None)
    rows = shapes.ranking_html(mine)
    assert "只在本机看" in rows and "授权数据的那条" in rows and "只有几天的那条" not in rows
    table = shapes.table_html(mine)
    assert basket.PRIVATE in table and "只有几天的那条" in table
    assert short.problem and shapes.esc(short.problem) in table


def test_each_wording_of_the_tables_sentence(shelf):
    on = books(shelf)
    assert "还没有可以和旧底仓比" in shapes.table_says([])
    mine = [b for b in on.values() if not b.yard and b.key != shapes.OLD_BASE]
    said = shapes.table_says(list(on.values()))
    higher = sum(b.beside.sharpe > b.beside.base_sharpe for b in mine)
    least = min(mine, key=lambda b: b.beside.corr)
    assert f"{len(mine)} 条里有 {higher} 条" in said and least.name in said


def test_each_wording_of_the_small_pictures_sentence():
    calm = made_up(11, 0.3, 0.1)
    jumps = calm * 0.3
    jumps.iloc[::60] = -0.05  # a big loss every quarter
    one = shapes.assemble([shapes.Book("c", "", "平稳", "open", calm)], [], None, None)
    two = shapes.assemble([shapes.Book("j", "", "常跳", "open", jumps)], [], None, None)
    assert rs.many_big_losses(two[0].shape.daily)
    assert "1 条里有 1 条" in shapes.small_says(two) and "是常态" in shapes.small_says(two)
    assert not rs.many_big_losses(one[0].shape.daily)
    assert "1 条里有 0 条" in shapes.small_says(one)
    assert "并没有比钟形曲线多出很多" in shapes.small_says(one)
    assert "还没有可以画的策略" in shapes.small_says([])


def test_each_wording_of_the_second_pictures_sentence():
    days = DAYS
    base = shapes.Book(shapes.OLD_BASE, "", "旧底仓", "open", made_up(5, 0.4, 0.09))
    good = shapes.Book("g", "", "好的", "open", made_up(12, 1.5, 0.1))
    bad = shapes.Book("b", "", "差的", "open", made_up(13, -1.0, 0.1))
    s = shapes.scatter([base, good, bad])
    said = shapes.scatter_says(s)
    assert "2 条策略里，1 条在线上面" in said
    error = 1 / math.sqrt((days[-1] - days[0]).days / 365.25)
    assert f"正负 {error:.2f}" in said
    near = sum(abs(rs.above_line(d[2], d[1], s.base)) < error for d in s.strategies)
    assert f"其中 {near} 条" in said
    assert "还没有策略可以画" in shapes.scatter_says(shapes.Scatter(s.window, s.base, [], []))
    assert shapes.left_out(s) == ""
    assert f"旧底仓是 {s.base:.2f}" in shapes.scatter_how(s)
    assert np.isclose(s.base, rs.sharpe(base.daily))


def test_the_friends_edition_has_neither_the_page_nor_the_block(site, tmp_path):
    friends.export(site, tmp_path / "out", FRIENDS_NOW)
    pages = [p for p in (tmp_path / "out").rglob("*") if p.suffix == ".html"]
    assert pages
    for p in pages:
        text = p.read_text(encoding="utf-8")
        for mark in ('href="/returns', "returns?part", "data-shp", "rh-shp"):
            assert mark not in text, (p.name, mark)
    assert not [p for p in (tmp_path / "out").rglob("*") if p.stem == "returns"]


# ----------------------------------------------------------------------------- the S&P 500 on the strategy's own clock
def test_the_open_to_open_market_is_the_screens_own_arithmetic(shelf):
    frame = spy_file().set_index("session_date")
    total = (1 + frame["ret_total"]).cumprod()
    adjusted = frame["open"] * total / frame["close"]
    want = (adjusted / adjusted.shift(1) - 1 - BILL).dropna()
    got = shapes.open_market(shelf.desk.reader)
    pd.testing.assert_series_equal(got, want, check_names=False, check_freq=False)
    assert abs(float((got - MARKET).dropna().abs().mean())) > 1e-3  # another clock


def test_a_t_after_the_market_is_against_the_market_of_the_books_own_clock(shelf):
    on = books(shelf)
    closes = basket.market(shelf.desk.reader)
    opens = shapes.open_market(shelf.desk.reader)
    screen, condition = on["IDEA-902.long"], on["IDEA-903"]
    assert screen.open_clock and not condition.open_clock
    for book, market in ((screen, opens), (condition, closes), (on["M-020"], closes)):
        want = rs.after_market(book.daily * book.shape.scale, market)
        assert book.shape.market.t == pytest.approx(want.t)
        assert book.shape.market.beta == pytest.approx(want.beta)
    other = rs.after_market(screen.daily * screen.shape.scale, closes)
    assert abs(screen.shape.market.t - other.t) > 0.01
    # a screen of futures fills at the settle: the close
    futures = on["IDEA-904.ls"]
    assert not futures.open_clock
    want = rs.after_market(futures.daily * futures.shape.scale, closes)
    assert futures.shape.market.t == pytest.approx(want.t)


def test_without_opens_the_page_stands_and_takes_no_market_from_the_wrong_clock(world):
    assert shapes.open_market(world.desk.reader) is None  # the test lake has no opens
    on = books(world)
    assert on["IDEA-902.long"].shape.market is None
    assert on["IDEA-903"].shape.market is not None
    assert "扣掉跟着" not in get(world, "/returns?part=card&card=IDEA-902")


def test_the_date_of_an_open_to_open_day_is_explained(shelf):
    assert shapes.OPEN_DAYS in get(shelf, "/returns?part=card&card=IDEA-902")
    assert shapes.OPEN_DAYS not in get(shelf, "/returns?part=card&card=IDEA-903")


# ----------------------------------------------------------------------------- days aside
def test_a_screens_days_aside_come_from_its_positions_built_again(
    shelf, tmp_path, monkeypatch
):
    from alpha_research.signals import evaluate as ev

    # the real marking, not the saved open days (tests/conftest.py, open_booked)
    monkeypatch.setattr(at_close, "mark_file", MARK_FILE)
    monkeypatch.setenv(at_close.CACHE_ENV, str(tmp_path / "at_close"))
    run, _, _ = screened(shelf.data, "sig_906")
    record = shelf.data / "signal_runs/sig_906/h1/signal_eval.json"
    record.write_text(
        json.dumps({**json.loads(record.read_text()), "cost_bps_one_way": 5.0})
    )
    cover = shelf.desk.reader.signal_run(run, "IDEA-906")
    assert cover.daily is None and "缺开盘价或收盘价" in cover.problem
    stages = shelf.data / "signal_runs/sig_906/h1/stages"
    label = pd.read_parquet(stages / "04_eval/open_to_open.parquet")
    draw = np.random.default_rng(3)
    opens = pd.DataFrame(100.0, label.index, label.columns)
    closes = opens * (1 + draw.normal(0, 0.005, label.shape))
    opens.to_parquet(stages / "01_data/etf_bars.open.parquet")
    closes.to_parquet(stages / "01_data/etf_bars.close.parquet")

    cover = shelf.desk.reader.signal_run(run, "IDEA-906")
    shelf.v.covers["IDEA-906"] = cover
    shelf.v.rows.append(SimpleNamespace(id="IDEA-906", zh="重建持仓", outcome=""))
    scores = pd.read_parquet(stages / "03_scores/scores.parquet")
    held, _ = shapes.holdings(shelf.v, shelf.desk)
    for side, weights in (
        ("long", ev.long_only_book(scores, "cross_sectional", 6)[1]),
        ("ls", ev.positions(scores, "cross_sectional", "continuous")),
    ):
        book = ev.banded_held(weights, 5, ev.band_width(label, 0.25))
        row = book.shift(2).abs().sum(axis=1)  # over the days from open to open
        # a day marked at the close holds what its own row or the next one holds
        want = np.maximum(row, row.shift(-1)).iloc[:-1]
        got = held[f"IDEA-906.{side}"]  # one day longer at the start: the first trade's
        assert np.allclose(got.iloc[1:], want.reindex(got.index[1:]))
    assert "IDEA-902.long" not in held  # its run saved no scores: nothing is guessed

    # positions that do not give the saved days back are not believed
    file = stages / "05_portfolio/portfolio_signal.parquet"
    saved = pd.read_parquet(file)
    saved.iloc[50, saved.columns.get_loc("net")] += 0.01
    saved.to_parquet(file)
    held, _ = shapes.holdings(shelf.v, shelf.desk)
    assert "IDEA-906.ls" not in held and "IDEA-906.long" in held


def test_what_a_review_and_a_condition_test_held(shelf):
    held, futures = shapes.holdings(shelf.v, shelf.desk)
    assert held["M-900" if "M-900" in held else shapes.OLD_BASE].iloc[
        5
    ] == pytest.approx(0.3)
    assert held["IDEA-903"].iloc[5] == pytest.approx(0.7)
    assert futures == {"IDEA-904"}
    on = books(shelf)
    assert on["IDEA-903"].shape.by_weights and not on["IDEA-902.long"].shape.by_weights


def test_a_conditions_targets_hold_from_the_next_open_until_the_next_target(tmp_path):
    days = pd.bdate_range("2024-01-02", periods=10)
    targets = pd.DataFrame(np.nan, days, ["A", "B"])
    targets.iloc[0] = [
        0.5,
        np.nan,
    ]  # set at the close of day 0: held from the open of day 1
    targets.iloc[3] = [
        0.0,
        0.0,
    ]  # out at the open of day 4: that day still holds the night before
    targets.iloc[7] = [np.nan, -0.2]
    run = tmp_path / "signal_runs/x/h1/stages"
    write(targets, run / "03_scores/weights_gated.parquet")
    cover = SimpleNamespace(
        path="signal_runs/x/h1/stages/05_portfolio/returns_gated.parquet",
        kind="condition",
    )
    on = shapes._held_by_run(curves.Reader(tmp_path), cover, {}, {})[""]
    assert on.tolist() == [0.0, 0.5, 0.5, 0.5, 0.5, 0.0, 0.0, 0.0, 0.2, 0.2]


def test_the_page_says_which_days_aside_are_counted(shelf):
    base = books(shelf)[shapes.OLD_BASE].daily.copy()
    base.iloc[:100] = 0.0
    guessed = shapes.assemble(
        [shapes.Book("g", "", "猜的", "open", base)], [], None, None
    )[0]
    on = pd.Series(1.0, base.index)
    on.iloc[:50] = 0.0
    known = shapes.assemble(
        [shapes.Book("k", "", "知道的", "open", base, weights=on)], [], None, None
    )[0]
    assert (guessed.shape.aside, known.shape.aside) == (100, 50)
    assert "其中收益为零 100 天" in shapes.one_html(guessed)
    assert "其中空仓 50 天" in shapes.one_html(known)
    table = shapes.table_html([guessed, known])
    assert "<small>收益为零 100</small>" in table and "<small>空仓 50</small>" in table


def test_a_book_without_readable_positions_says_so_in_its_block(shelf):
    said = "这条没有存下每天的持仓，哪些日子空着看不出来。"
    on = books(shelf)
    unread, read = on["IDEA-902.long"], on["IDEA-903"]
    assert not unread.shape.by_weights and unread.shape.aside == 0  # no day of 0 return
    assert read.shape.by_weights
    assert shapes.one_html(unread).count(said) == 1
    assert said not in shapes.one_html(read)
    assert said not in shapes.one_html(on["SPX"])  # a yardstick is the market itself
    assert said in get(shelf, "/returns?part=card&card=IDEA-902")
    assert said not in get(shelf, "/returns?part=card&card=IDEA-903")


# ----------------------------------------------------------------------------- what stands in the pictures
def rows_of(text):
    """The first picture's rows: key -> (dot, bar's left, bar's width), in per cent of the axis, and the row's words."""
    out = {}
    found = re.findall(
        r'class="(?:rh-)?shp-row[^"]*" data-shp-open="([^"]+)".*?class="(?:rh-)?shp-ci" style="left:([\d.]+)%;width:([\d.]+)%".*?'
        r'class="(?:rh-)?shp-dot" style="left:([\d.]+)%">(.*?)</button>',
        text,
        re.S,
    )
    for key, left, width, dot, _ in found:
        out[unescape(key)] = (float(dot), float(left), float(width))
    return out


def test_the_dots_and_bars_of_the_first_picture_stand_at_t_and_one_error_each_side(
    shelf,
):
    on = books(shelf)
    text = shapes.ranking_html(list(on.values()))
    ts = {k: b.shape.average.t for k, b in on.items() if b.shape}
    lo = min(-2, math.floor(min(ts.values()) - rs.Z))
    hi = max(3, math.ceil(max(ts.values()) + rs.Z))
    rows = rows_of(text)
    assert set(rows) == set(ts)
    for key, (dot, left, width) in rows.items():
        t = ts[key]  # the Newey-West t, not the plain one
        assert dot == pytest.approx(100 * (t - lo) / (hi - lo), abs=0.01)
        assert left == pytest.approx(100 * (t - rs.Z - lo) / (hi - lo), abs=0.01)
        assert width == pytest.approx(100 * 2 * rs.Z / (hi - lo), abs=0.01)


def test_the_bell_curves_of_the_average_have_its_error_and_the_range_its_ends():
    a = rs.average_of(made_up(10, 0.9, 0.1))
    fig = shapes.average_fig(a)
    luck, found, shaded = fig["data"][:3]
    for trace, centre in ((luck, 0.0), (found, 100 * a.yearly)):
        x, y = np.array(trace["x"]), np.array(trace["y"])
        assert x[y.argmax()] == pytest.approx(centre, abs=(x[1] - x[0]))
        # at one error from the centre a bell curve stands at exp(-1/2) of its top
        at = np.interp(centre + 100 * a.se, x, y)
        assert at == pytest.approx(math.exp(-0.5), abs=0.01)
    assert (shaded["x"][0], shaded["x"][-1]) == pytest.approx(
        (100 * a.low, 100 * a.high), abs=1e-5
    )


def test_the_open_bars_are_named_with_their_own_counts():
    daily = made_up(11, 0.3, 0.1)
    daily.iloc[:7] = -0.08
    daily.iloc[7:10] = 0.08
    shape = rs.return_shape(daily)
    bars = shape.daily.bars
    assert bars[0].count != bars[-1].count
    notes = [n["text"] for n in shapes.days_fig(shape)["layout"]["annotations"]]
    assert f"亏超 4%<br>{bars[0].count} 天" in notes
    assert f"赚超 4%<br>{bars[-1].count} 天" in notes


def test_the_tables_cell_of_big_losses_counts_two_per_cent_and_not_three(shelf):
    on = books(shelf)
    b = on["IDEA-902.ls"]
    two_, three = b.shape.daily.tails
    assert two_.count != three.count
    shown = dict(zip(shapes.HEADS[1:], shapes._cells(b)))["跌超 2% 的天数（钟形曲线）"]
    assert shown[1] == two_.count and shown[0].startswith(f"{two_.count}<small>")


# ----------------------------------------------------------------------------- the words and the order of the page
def test_the_top_of_the_page(shelf):
    text = get(shelf, "/returns")
    head = text[text.index("rh-shp-head") :]
    head = head[: head.index("</header>")]
    assert "圆点在红线右边的" in head and "整个在红线右边" not in head
    for said in (rs.T_NOTE, rs.SIZE_NOTE + shapes.BASKET_NOTE):
        assert said in unescape(head)
    jumps = re.findall(r'<a href="#(shp-[a-z]+)">', head)
    assert jumps == ["shp-line", "shp-sharpe", "shp-pics", "shp-numbers"]
    # the pictures come before the long table, which folds
    assert [
        at for at in re.findall(r'<section class="rh-shp-sheet" id="([^"]+)"', text)
    ] == jumps
    assert '<details class="rh-shp-fold" data-shp-fold open>' in text
    for stale in ("三张", "左线外"):
        assert stale not in text


def test_a_passed_card_is_marked_in_the_first_picture(shelf):
    text = shapes.ranking_html(list(books(shelf).values()))
    marked = [
        unescape(row.split('"')[0])
        for row in text.split('data-shp-open="')[1:]
        if "shp-pass" in row
    ]
    on = books(shelf)
    passed = {k for k, b in on.items() if b.group == "pass"}
    holdable = {
        i.key for c in shelf.app.basket.cards(shelf.v) for i in c.items if i.held
    }
    assert sorted(marked) == sorted(passed & holdable)
    # the passed card's two-way book can only be compared with (the basket page's rule), so it has no mark
    assert "IDEA-902.long" in marked and "IDEA-902.ls" in passed - set(marked)


def test_a_passed_cards_curve_that_cannot_be_held_is_not_counted_as_passed(shelf):
    on = books(shelf)
    mine = [b for b in on.values() if b.group == "pass"]
    only = [b for b in mine if not b.holdable]
    assert only and len(only) < len(mine)
    table = unescape(shapes.table_html(list(on.values())))
    assert f"通过（{len(mine) - len(only)}，另有 {len(only)} 条只能比较）" in table
    assert table.count("<small>只能比较</small>") == len(only)
    small = unescape(shapes.small_html(list(on.values())))
    assert small.count("<em>只能比较</em>") == len(only)


def test_one_plain_sentence_of_how_to_look_and_the_rest_folded(shelf):
    text = get(shelf, "/returns")
    assert text.count('<details class="rh-shp-more">') == 4
    said = shapes._how("怎么看：第一句。第二句。第三句。")
    assert said.startswith('<p class="shp-how">怎么看：第一句。</p><details class="shp-more">')
    assert "第二句。第三句。" in said
    assert shapes._how("怎么看：只有一句。") == '<p class="shp-how">怎么看：只有一句。</p>'
    assert "怎么看：点在虚线上面，往旧底仓里加一点点这条策略，合起来的夏普会变高" in unescape(text)


def test_the_table_sorts_both_ways_at_every_width_and_keeps_its_headings(shelf):
    text = get(shelf, "/returns")
    assert (
        "按哪一列排" in text and '<button type="button" data-shp-way>从大到小</button>' in text
    )
    assert "position: sticky; top: 0" in shapes.PAGE_CSS
    assert 'td[data-h="红线"] { white-space: nowrap; }' in shapes.PAGE_CSS
    assert "(max-width: 1279px)" in shapes.PAGE_CSS  # all the columns fit at 1101
    assert "i.rh-shp-dot { margin: 0 6px 0 0;" in shapes.CSS
    assert "button.rh-shp-link { min-height: 40px; }" in shapes.PAGE_CSS
    assert "按哪一列排" not in shapes.PAGE_JS and "[data-shp-way]" in shapes.PAGE_JS


def test_where_a_t_stands_is_said_in_words_that_stand_alone(shelf):
    assert shapes.SIDE_ZH == {1: "在红线右边", 0: "没到红线", -1: "在左边红线以外"}
    private = shapes.Book(
        "p", "", "授权数据的那条", "open", made_up(12, 0.5, 0.1), private=True
    )
    out = shapes.overview_html(
        shapes.assemble([private], [], None, None), shelf.app.links("", shelf.v)
    )
    assert "用了交易所授权的数据，不要外传" in out and "底仓（不做通过与否的检验）" in dict(shapes.GROUPS).values()


def test_months_are_headed_by_a_question(shelf):
    text = get(shelf, "/returns?part=card&card=IDEA-902")
    assert "按月加起来再看：更接近钟形曲线吗" in text and "为什么 t 值还能读" not in text


def test_a_yardsticks_name_stands_on_the_side_without_dots():
    dot = lambda x, y: (None, x, y)  # noqa: E731
    assert shapes.free_side(0.3, 0.5, []) == "top center"
    assert shapes.free_side(0.3, 0.5, [dot(0.3, 0.55)]) == "bottom center"
    assert (
        shapes.free_side(0.3, 0.5, [dot(0.3, 0.55), dot(0.3, 0.45)]) == "middle right"
    )
    assert shapes.free_side(0.9, 0.5, []) == "top left"
    assert shapes.free_side(0.9, 0.5, [dot(0.8, 0.55)]) == "bottom left"


def test_the_first_bar_keeps_clear_of_the_other_axis():
    fig = shapes.days_fig(rs.return_shape(made_up(11, 0.3, 0.1)))
    first_edge = fig["data"][0]["x"][0] - 100 * rs.DAY_STEP / 2
    assert fig["layout"]["xaxis"]["range"][0] <= first_edge - 100 * rs.DAY_STEP


def test_the_least_alike_is_called_opposite_when_it_moves_the_other_way():
    base = shapes.Book(shapes.OLD_BASE, "", "旧底仓", "open", made_up(5, 0.4, 0.09))
    against = shapes.Book("a", "", "反着走的", "open", -base.daily)
    books_ = shapes.assemble([base, against], [], base.daily, None)
    assert "走得最相反的是 反着走的" in shapes.table_says(books_)
    other = shapes.Book(
        "b", "", "不太像的", "open", 0.5 * base.daily + made_up(12, 0.5, 0.05)
    )
    books_ = shapes.assemble([base, other], [], base.daily, None)
    assert "走得最不像的是 不太像的" in shapes.table_says(books_)


def test_the_cards_page_leads_to_the_returns(app):
    """The page can be reached from 卡片, not only by its address; a saved copy names the live server's address."""
    head = re.compile(r'<h2>卡片</h2><p class="rh-sub">(.*?)</p>', re.S)
    v = app.home.view()
    here = head.search(page.fragment(v, app.links("", v))).group(1)
    assert '<a href="/returns">收益分布</a>' in here
    kept = page.Links(base="http://localhost:8765")
    away = head.search(page.fragment(v, kept, live=False)).group(1)
    assert '<a href="http://localhost:8765/returns"' in away
