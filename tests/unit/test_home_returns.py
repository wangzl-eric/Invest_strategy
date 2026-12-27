"""The home page's 收益分布 (G306): ``/returns`` and the folded block on a card's page.

Every series here is made up (the strategy basket's test shelf): no market data and no saved run.
"""

import gzip
import json
import math
import re
from html import unescape

import numpy as np
import pandas as pd
import pytest

from alpha_research.portfolio import return_shape as rs
from alpha_research.research_pack.home import basket, friends, shapes
from tests.unit.test_basket_page import BASE, BILL, DAYS, MARKET, made_up, seen, world
from tests.unit.test_home_friends import NOW as FRIENDS_NOW
from tests.unit.test_home_friends import site
from tests.unit.test_research_home import app, home

pytestmark = pytest.mark.unit
FIXTURES = (app, home, site, world)  # imported for pytest to find them by name


@pytest.fixture
def shelf(world):
    """The basket's test shelf, with the pool's member as the old base book and the two yardsticks' file."""
    world.v.covers["IDEA-901"].model = shapes.OLD_BASE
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
    rows = re.findall(r'class="rh-shp-row[^"]*" data-shp-open="([^"]+)"', text)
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
    assert sum(drawn[0]["data"][0]["y"]) == shape.days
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
