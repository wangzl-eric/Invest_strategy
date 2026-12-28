"""The close-up page ``/closeup`` (G309).

Every series here is made up: hand-written days and random numbers, no market data and no saved run. The known answers
are worked out by hand in the comments.
"""

import dataclasses
import json
import os
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from alpha_research.portfolio import at_close
from alpha_research.portfolio import held as hd
from alpha_research.portfolio import return_shape as rs
from alpha_research.research_pack.home import basket, closeup
from tests.unit.test_basket_page import (
    BILL,
    DAYS,
    IEF,
    LONG,
    POOL,
    crisis,
    made_up_lake,
    screened,
    seen,
    world,
    write,
)

pytestmark = pytest.mark.unit
FIXTURES = (world,)  # imported for pytest to find it by name


def days(n: int, start: str = "2021-03-01") -> pd.DatetimeIndex:
    return pd.bdate_range(start, periods=n)


# ----------------------------------------------------------------------------- numbers
def test_the_total_of_a_stretch_is_compounded_and_needs_every_day():
    d = days(3)
    x = pd.Series([0.10, -0.10, 0.05], index=d)
    # 1.10 x 0.90 = 0.99
    assert closeup.total(x, d[:2]) == pytest.approx(-0.01)
    assert closeup.total(x.drop(d[1]), d[:2]) is None  # never cut to what there is
    assert closeup.total(None, d[:2]) is None
    assert closeup.total(x, d[:0]) is None


def test_a_day_that_two_stretches_share_counts_once():
    d = days(6)
    union = closeup.over_all(d, [d[1:4], d[2:5]], d)
    assert list(union) == list(d[1:5])


def test_the_two_betas_are_against_the_index_as_it_is_and_at_ten():
    # one value a month, 24 months: the index is +4% and -2% in turn, the book is half of it plus 1%.
    mid_months = pd.DatetimeIndex(
        [pd.Timestamp(2019 + i // 12, i % 12 + 1, 15) for i in range(24)]
    )
    index = pd.Series([0.04, -0.02] * 12, index=mid_months)
    book = 0.5 * index + 0.01
    # The index's deviations are +-0.03, so its sample standard deviation is 0.03 x sqrt(24/23); at 10% it is
    # multiplied by 0.10 / (that x sqrt(252)), and the slope against it is 0.5 over that multiple.
    multiple = 0.10 / (0.03 * np.sqrt(24 / 23) * np.sqrt(252))
    one, two = closeup.betas(book, index)
    assert one == pytest.approx(0.5)
    assert two == pytest.approx(0.5 / multiple)
    assert closeup.betas(book.iloc[:11], index) is None  # under a year of months


def test_what_is_left_beside_the_simple_portfolio_is_the_intercept_at_ten():
    # book = a + 0.5 x simple + e, where simple = m + x(+ - + -) and e = y(+ + - -): e averages 0 and is uncorrelated
    # with simple, so the intercept is a and the slope 0.5. At 10% the book is multiplied by kb and simple by ks, so the
    # intercept is kb x a, and the plain difference of the averages is kb x (a + 0.5 m) - ks x m.
    n, a, m, x, y = 400, 0.0002, 0.0003, 0.01, 0.004
    d = days(n)
    simple = m + pd.Series(np.tile([x, -x, x, -x], n // 4), index=d)
    noise = pd.Series(np.tile([y, y, -y, -y], n // 4), index=d)
    book = a + 0.5 * simple + noise

    def multiple(variance):
        return 0.10 / (np.sqrt(variance * n / (n - 1)) * np.sqrt(252))

    kb, ks = multiple(0.25 * x * x + y * y), multiple(x * x)
    left, t, direct = closeup.beyond(book, simple)
    assert left == pytest.approx(kb * a * 252)
    assert direct == pytest.approx((kb * (a + 0.5 * m) - ks * m) * 252)
    assert t > 0
    assert closeup.beyond(simple, simple) is None  # nothing beyond itself to put a t on


def test_every_holding_is_named_where_there_are_few():
    parts = pd.Series({"AAA": -0.02, "BBB": 0.03, hd.INTEREST: 0.001, hd.COSTS: -0.004})
    assert closeup.told(parts) == [
        ("BBB", 0.03),
        ("AAA", -0.02),
        ("现金的利息和借钱费用", 0.001),
        ("成本", -0.004),
    ]


def test_where_there_are_many_the_rows_still_add_up():
    gains = {f"G{i}": i / 100 for i in range(1, 6)}
    losses = {f"L{i}": -i / 100 for i in range(1, 6)}
    parts = pd.Series({**gains, **losses, hd.COSTS: -0.001})
    rows = closeup.told(parts)
    assert [name for name, _ in rows] == [
        "G5",
        "G4",
        "G3",
        "其余 4 只合计",
        "L3",
        "L4",
        "L5",
        "成本",
    ]
    # the rest: G2 + G1 + L1 + L2 = 0.02 + 0.01 - 0.01 - 0.02 = 0
    assert dict(rows)["其余 4 只合计"] == pytest.approx(0.0)
    assert sum(v for _, v in rows) == pytest.approx(parts.sum())


def made_case(mine, simple):
    """A case of two days a kind: only what :func:`closeup.answer` reads."""
    d = days(len(mine))
    lines = {
        "本策略": pd.Series(mine, index=d),
        "60/40（它的简单组合）": pd.Series(simple, index=d),
    }
    entry = closeup.Entry("IDEA-000", "IDEA-000", "sixty_forty")
    return (
        closeup.Case(
            entry,
            None,
            lines["本策略"],
            1.0,
            lines,
            "60/40（它的简单组合）",
            None,
            None,
            None,
            (),
        ),
        d,
    )


def test_the_answer_says_where_it_made_and_lost_and_how_it_did_beside_its_simple_portfolio():
    # two days a kind. Totals: 1.04^2 - 1 = +8.2%, 0.98^2 - 1 = -4.0% beside 60/40's 0.99^2 - 1 = -2.0% (2 points
    # apart, so about the same), and 0.94^2 - 1 = -11.6% beside -2.0% (worse).
    c, d = made_case(
        [0.04, 0.04, -0.02, -0.02, -0.06, -0.06, 0.01, 0.01], [-0.01] * 6 + [0.02, 0.02]
    )
    unions = [("衰退里", d[:2]), ("股市大跌时", d[2:4]), ("波动冲高时", d[4:6])]
    assert closeup.answer(c, unions) == (
        "回头看，它在衰退里（+8.2%）赚钱，在股市大跌时（−4.0%）、波动冲高时（−11.6%）亏钱；"
        "和60/40比，衰退里更好，股市大跌时差不多，波动冲高时更差。"
    ).replace("−", "-")
    # the other two days: 1.01^2 - 1 = +2.0% beside 1.02^2 - 1 = +4.0%
    under = closeup.under_answer(c, unions)
    assert "这三类以外的日子，它合计 +2.0%，60/40 合计 +4.0%。" in under
    assert "差不到 3 个点算差不多。" in under


def test_a_total_of_next_to_nothing_is_neither_a_gain_nor_a_loss():
    c, d = made_case([-0.001, -0.001], [-0.01, -0.01])
    assert closeup.answer(c, [("衰退里", d)]).startswith("回头看，它在衰退里（")
    assert "不赚不亏" in closeup.answer(c, [("衰退里", d)])
    # no day of the kind in the record's years is not the same as no stretch it covers from end to end
    assert closeup.answer(c, [("衰退里", d[:0])]) == (
        "这条记录的年份里没有发生过经济衰退。所以说不出坏日子里它帮了还是拖了后腿。"
    )
    assert "一段也没有完整记录" in closeup.answer(c, [("衰退里", None)])
    # one kind of two without a number: the other side of the answer says how many kinds it leaves
    two, both = made_case([0.04, -0.01], [0.01, -0.01])
    under = closeup.under_answer(two, [("衰退里", both[:1]), ("股市大跌时", None)])
    assert "这一类以外的日子" in under and "四类" not in under
    either = closeup.answer(c, [("衰退里", d[:0]), ("股市大跌时", None)])
    assert either.startswith("这条记录的年份里没有发生过经济衰退。其余几类坏日子")
    assert either.count("没有完整记录") == 1


def test_the_days_of_a_stretch_covered_in_part_are_on_neither_side():
    # six days; the record starts inside the first fall (its days 1 and 2), covers the second (day 5) in full
    c, d = made_case([-0.20, -0.20, 0.01, 0.01, -0.05, 0.01], [0.0] * 6)
    sessions = pd.bdate_range(d[0] - pd.offsets.BDay(3), d[-1])
    falls = [sessions[1:5], d[4:5]]
    s = closeup.Stretches(*[None] * len(closeup.Stretches.__dataclass_fields__))
    s = dataclasses.replace(s, falls=falls)
    partly = closeup.in_part(d, s, sessions)
    assert list(partly) == list(d[:2])
    under = closeup.under_answer(c, [("股市大跌时", d[4:5])], partly)
    # 1.01^3 - 1 = +3.0%; with the two days of the first fall it would be a loss of a third
    assert "这一类以外的日子，它合计 +3.0%" in under and "只盖住一部分" in under
    without = closeup.under_answer(c, [("股市大跌时", d[4:5])], partly[:0])
    assert "合计 -34.1%" in without and "只盖住一部分" not in without


def test_a_gap_is_read_from_the_two_totals_as_they_are_printed():
    assert closeup.compare(0.0, -0.0296)[0] == "better"  # -3.0% as printed
    assert closeup.compare(0.0, -0.0294)[0] == "near"  # -2.9% as printed
    assert closeup.compare(-0.03, 0.0)[0] == "worse"
    assert closeup.compare(None, 0.0) is None and closeup.compare(0.0, None) is None
    # 2.98 points apart as worked out, 3.0 as the two are printed: the answer and the table say the same
    c, d = made_case([0.0206], [-0.0092])
    assert "和60/40比，衰退里更好。" in closeup.answer(c, [("衰退里", d)])
    assert closeup._against(0.0206, -0.0092) == "比它好 3.0 个点"


def test_the_count_line_of_a_block_uses_the_same_three_points():
    c, _ = made_case([0.0], [0.0])
    said = closeup._counted(c, [0.02, -0.01, -0.06], [-0.02, -0.01, -0.01])
    assert said == "3 次里它赚钱 1 次。和60/40比：好 1 次，差不多 1 次，差 1 次。"
    assert "（能比的 2 次）" in closeup._counted(
        c, [0.02, -0.01, -0.06], [-0.02, None, -0.01]
    )
    assert closeup._counted(c, [0.02], [None]) == "1 次里它赚钱 1 次。"


def test_a_move_between_two_funds_of_bills_is_no_move():
    d = days(3)
    weights = pd.DataFrame(
        {"SPY": [0.4, 0.3, 0.3], "BIL": [0.6, 0.0, 0.0], "SGOV": [0.0, 0.7, 0.7]},
        index=d,
    )
    h = hd.Held(True, weights=weights, over_the_day=False)
    assert h.around(d[1:]).largest != "SPY"
    assert closeup._bills_as_one(h).around(d[1:]).largest == "SPY"


# ----------------------------------------------------------------------------- the list and the links
def test_the_list_beside_the_module_is_three_strategies():
    assert [e.key for e in closeup.entries()] == ["IDEA-086", "M-010", "IDEA-070.long"]


def test_a_simple_portfolio_that_is_not_one_of_the_two_is_refused(tmp_path):
    path = tmp_path / "list.yaml"
    path.write_text("strategies:\n  - {key: IDEA-000, card: IDEA-000, simple: gold}\n")
    with pytest.raises(ValueError, match="gold"):
        closeup.entries(path)


def test_a_link_stands_for_a_card_and_for_its_other_book():
    assert closeup.link_for(["IDEA-902"]) == ""
    one = closeup.link_for(["IDEA-070.ls"])
    assert 'href="/closeup?s=IDEA-070.long"' in one and "（IDEA-070）" not in one
    two = closeup.link_for(["IDEA-086", "M-010"], "http://h")
    assert 'href="http://h/closeup?s=IDEA-086"' in two and "（旧底仓）" in two


# ----------------------------------------------------------------------------- the page
def listed(tmp_path, monkeypatch):
    path = tmp_path / "closeup.yaml"
    path.write_text(
        "strategies:\n"
        "  - {key: IDEA-902.long, card: IDEA-902, simple: equal_shares}\n"
        "  - {key: M-010, card: IDEA-901, simple: sixty_forty}\n"
    )
    monkeypatch.setattr(closeup, "LIST", path)


@pytest.fixture
def lake(world, tmp_path, monkeypatch):
    """The basket's shelf with the made-up lake, a screen whose holdings can be proven, and the list of this test."""
    made_up_lake(world)
    bond = pd.Series(BILL, index=DAYS)
    bond.iloc[900:910] = -0.003
    bond.iloc[1700:1710] = -0.003
    level = 100 * (1 + bond).cumprod()
    write(
        pd.DataFrame(
            {
                "session_date": DAYS,
                "ret_total": bond.to_numpy(),
                "close": level.to_numpy(),
                "open": level.shift(1).fillna(100).to_numpy(),
                "tr_index": level.to_numpy(),
            }
        ),
        world.root / IEF,
    )
    run = screened(world.data, "sig_proof", first_empty=True)[0]
    # the screen's bars, which the marking at the close reads: they give its saved open-to-open returns back
    stages = world.data / "signal_runs/sig_proof/h1/stages"
    label = pd.read_parquet(stages / "04_eval/open_to_open.parquet")
    opens = 100 * (1 + label.fillna(0.0)).cumprod()
    closes = opens * (1 + np.random.default_rng(3).normal(0, 0.005, label.shape))
    high, low = np.maximum(opens, closes), np.minimum(opens, closes)
    made = dict(open=opens, high=high, low=low, close=closes, tr_index=closes)
    for field, frame in made.items():
        write(frame, stages / f"01_data/etf_bars.{field}.parquet")
    told = world.data / "signal_runs/sig_proof/h1/signal_eval.json"
    said = json.loads(
        told.read_text()
    )  # plus the cost the made-up screen charged, which the proof needs
    told.write_text(json.dumps({**said, "cost_bps_one_way": 5.0}))
    world.v.covers["IDEA-902"] = world.desk.reader.signal_run(run, "IDEA-902")
    world.v.covers[
        "IDEA-901"
    ].model = closeup.OLD  # the pool's one member stands for the old base book
    listed(tmp_path, monkeypatch)
    return world


def page_of(world, key="") -> str:
    status, kind, body = world.app.get("/closeup" + (f"?s={key}" if key else ""))
    assert status == 200 and kind.startswith("text/html")
    return body.decode()


def a_case(world, key):
    items = {i.key: i for c in world.desk.cards(world.v) for i in c.items}
    entry = next(e for e in closeup.entries() if e.key == key)
    item = items[key]
    return closeup.case(
        entry, item, items.get(closeup.OLD), world.desk.reader, world.desk._stood(item)
    )


def test_the_parts_of_a_stretch_add_up_to_the_total_of_the_line(lake):
    c = a_case(lake, LONG)
    assert c.held.proof and c.held.prices == "run"  # the real marking at the close
    assert list(c.held.returns.columns.levels[1]) == ["day", "night"]
    stretch = c.daily.index[900:910]
    parts = closeup._parts(c, stretch)
    assert parts.sum() == pytest.approx(
        closeup.total(c.lines["本策略"], stretch), abs=1e-12
    )
    assert sum(v for _, v in closeup.told(parts)) == pytest.approx(
        parts.sum(), abs=1e-4
    )


def test_every_line_stands_at_ten_over_the_strategy_s_days(lake):
    c = a_case(lake, closeup.OLD)
    assert list(c.lines) == [
        "本策略",
        "60/40（它的简单组合）",
        basket.MARKET_SHOWN,  # the index at 10%, not the index
    ]  # the old base book is not beside itself
    for line in c.lines.values():
        assert line.std() * np.sqrt(252) == pytest.approx(0.10)
    assert c.lines["本策略"].index.equals(c.daily.index)


def test_the_card_s_result_and_the_note_of_the_list_stand_under_the_title(
    lake, tmp_path, monkeypatch
):
    path = tmp_path / "noted.yaml"
    path.write_text(
        "strategies:\n  - {key: IDEA-902.long, card: IDEA-902, simple: equal_shares, note: 只检验过一半。}\n"
    )
    monkeypatch.setattr(closeup, "LIST", path)
    said = seen(page_of(lake))
    assert "这张卡在研究里的结论：通过。只检验过一半。" in said


def test_the_page_has_its_four_blocks_and_a_button_for_each_strategy(lake):
    html = page_of(lake)  # the first of the list
    for block in ("recessions", "storms", "falls", "months"):
        assert f'id="cl-{block}"' in html
    assert 'href="/closeup?s=M-010"' in html and 'aria-current="page"' in html
    said = seen(html)
    assert "赚亏在谁身上" in said and "回头看，它" in said
    assert basket.NOT_SAVED not in said
    assert "31.7" not in html  # no level of VIX, on any page
    assert html.count(at_close.SAID) == 1  # days end at the close, said once (DX218)


def test_the_stormy_days_are_a_rounded_share_with_no_count_beside_them(lake):
    storms = seen(
        page_of(lake, LONG).split('id="cl-storms"')[1].split('id="cl-falls"')[0]
    )
    assert "这些日子占记录的" in storms
    assert "个交易日，它" not in storms and " 天" not in storms


def test_a_book_without_proven_holdings_shows_results_only(lake):
    said = seen(page_of(lake, closeup.OLD))
    assert basket.NOT_SAVED in said and "赚亏在谁身上" not in said
    assert "旧底仓是记录下来的那一本账整段乘一个倍数" in said


def test_the_numbers_are_those_of_the_returns_page(lake):
    c = a_case(lake, closeup.OLD)
    book = next(b for b in lake.app.returns.books(lake.v) if b.key == closeup.OLD)
    assert rs.sharpe(c.daily) == pytest.approx(book.beside.sharpe)
    assert "收益分布页上它的夏普是" not in closeup._elsewhere(c, book)
    other = replace(book, beside=replace(book.beside, sharpe=book.beside.sharpe + 1))
    assert "收益分布页上它的夏普是" in closeup._elsewhere(c, other)


def test_an_address_the_list_does_not_have_says_so_and_shows_the_first(lake):
    html = page_of(lake, "IDEA-999")
    assert '<a href="/closeup?s=IDEA-902.long" aria-current="page">' in html
    assert "这一页没有「IDEA-999」这条策略" in seen(html)
    assert "这一页没有" not in seen(page_of(lake))
    assert "<b>" not in page_of(lake, "%3Cb%3E").split("这一页没有「")[1][:20]


def test_an_address_may_name_the_card_and_not_the_book():
    listed_ = closeup.entries()
    assert closeup.chosen(listed_, "IDEA-070").key == "IDEA-070.long"
    assert closeup.chosen(listed_, "IDEA-070.ls").key == "IDEA-070.long"
    assert closeup.chosen(listed_, "IDEA-037").key == closeup.OLD  # its card
    assert closeup.chosen(listed_, "IDEA-07") is None
    assert closeup.chosen(listed_, "") is None


def test_the_kept_page_is_made_again_when_the_list_or_a_file_of_the_lake_moves(
    lake, monkeypatch
):
    made = []
    draw = closeup.body_of
    monkeypatch.setattr(
        closeup, "body_of", lambda *a, **k: made.append(1) or draw(*a, **k)
    )
    page_of(lake, LONG)
    page_of(lake, LONG)
    assert len(made) == 1
    later = (lake.root / IEF).stat().st_mtime + 60
    os.utime(lake.root / IEF, (later, later))
    page_of(lake, LONG)
    assert len(made) == 2
    text = closeup.LIST.read_text("utf-8")
    closeup.LIST.write_text(
        text.replace("simple: equal_shares}", "simple: equal_shares, note: 改过一句。}"),
        "utf-8",
    )
    assert "改过一句。" in seen(page_of(lake, LONG))
    assert len(made) == 3


def test_the_kept_page_follows_the_card_s_result(lake, monkeypatch):
    assert "结论：通过。" in seen(page_of(lake, LONG))
    monkeypatch.setattr(closeup.page, "result_key", lambda row: "fail")
    assert "结论：没通过。" in seen(page_of(lake, LONG))


def test_a_list_that_cannot_be_read_costs_the_basket_page_one_red_line(
    lake, tmp_path, monkeypatch
):
    bad = tmp_path / "bad.yaml"
    bad.write_text("strategies:\n  - {key: IDEA-000, card: IDEA-000, simple: gold}\n")
    monkeypatch.setattr(closeup, "LIST", bad)
    html = crisis(lake, LONG)
    assert "细看链接显示不出来" in seen(html)
    assert "/closeup?s=" not in html


@pytest.mark.usefixtures("open_booked")  # the made-up screen saved no scores to mark
def test_a_computer_without_the_lake_still_opens_the_page(world, tmp_path, monkeypatch):
    listed(tmp_path, monkeypatch)
    (world.root / basket.SPY).unlink()
    html = page_of(world, POOL)
    assert "读不到这台机器上的行情数据" in seen(html)
    assert 'id="cl-storms"' not in html


def test_a_strategy_that_is_not_on_the_shelf_says_so(world):
    assert "读不到这条策略存下来的每日收益" in seen(page_of(world, "IDEA-086"))


def test_the_basket_page_leads_here_for_a_listed_strategy(lake):
    assert 'href="/closeup?s=IDEA-902.long"' in crisis(lake, LONG)


def test_the_reading_line_says_in_which_class_the_money_was_lost_and_what_stood_against_it():
    # shares lose 3 + 2 = 5, the Treasury fund makes 2, costs are not a class: 3.1 lost on the whole, so the loss leads
    parts = pd.Series({"SPY": -0.03, "EFA": -0.02, "IEF": 0.02, hd.COSTS: -0.001})
    kinds = closeup._by_class(parts)
    assert kinds["股票"] == pytest.approx(-0.05)
    assert closeup._reading(kinds, -0.031, 0.0, -0.001) == (
        "亏主要在股票（-5.0%），中长期美债补回 2.0%"
    )
    assert closeup._reading(-kinds, 0.029, 0.0, -0.001) == (
        "主要靠股票赚的（+5.0%），中长期美债亏掉 2.0%"
    )
    assert closeup._reading(kinds * 0, -0.001) == ""


def test_a_total_of_next_to_nothing_names_both_sides_and_credits_neither():
    kinds = pd.Series({"短债": 0.05, "信用债": -0.04, "股票": -0.005})
    said = closeup._reading(kinds, -0.002, 0.0, -0.007)
    assert said == "信用债、股票和成本亏掉的，由短债补回"
    more = pd.Series({"短债": 0.052, "商品": 0.048, "中长期美债": 0.03, "信用债": -0.106})
    assert closeup._reading(more, 0.0, 0.0, -0.018) == ("信用债和成本亏掉的，由短债、商品和中长期美债补回")
    assert "主要" not in said


def test_one_class_is_called_the_main_one_only_when_it_is_most_of_it():
    gains = pd.Series({"股票": 0.030, "商品": 0.025, "短债": 0.020})
    assert closeup._reading(gains, 0.075) == "赚得最多的是股票（+3.0%），其次是商品（+2.5%）"
    assert closeup._reading(-gains, -0.075) == "亏得最多的是股票（-3.0%），其次是商品（-2.5%）"
    costly = pd.Series({"股票": 0.012, "信用债": -0.002})
    assert closeup._reading(costly, -0.010, 0.0, -0.020) == "亏主要是成本，股票补回 1.2%"


def test_the_line_below_a_block_decides_on_the_book_s_own_total(monkeypatch):
    # the classes and costs add to -0.2%: neither a gain nor a loss, whatever one class made
    c, d = made_case([-0.001, -0.001], [-0.01, -0.01])
    parts = pd.Series({"SPY": -0.040, "SHY": 0.045, hd.COSTS: -0.007})
    monkeypatch.setattr(closeup, "_parts", lambda case, days_: parts)
    said = closeup._meaning(c, d)
    assert said.startswith("这些日子合起来不赚不亏：股票和成本亏掉的，由短债补回，成本一共 0.7%。")
    assert "主要靠" not in said


def test_two_totals_three_points_apart_or_less_are_about_the_same():
    assert closeup._against(-0.087, -0.114) == "和它差不多（差 2.7 个点）"
    assert closeup._against(-0.196, -0.142) == "比它差 5.4 个点"


def test_equal_shares_put_each_fund_s_night_and_day_together_before_averaging():
    # From one close to the next open A moves -, +10%, -5% and B -, -2%, +3%; from open to close A moves +25%, -20%, 0
    # and B 0, 0, +10%. The holdings' loader keeps the night's move times 1 + the daytime of the row before.
    columns = pd.MultiIndex.from_tuples(
        [(n, leg) for leg in ("night", "day") for n in ("A", "B")]
    )
    returns = pd.DataFrame(
        [
            [np.nan, np.nan, 0.25, 0.00],
            [0.10 * 1.25, -0.02 * 1.00, -0.20, 0.00],
            [-0.05 * 0.80, 0.03 * 1.00, 0.00, 0.10],
        ],
        days(3),
        columns,
    )
    got = closeup.equal_shares(hd.Held(True, returns=returns))
    # A: 0.25, 1.10 x 0.80 - 1 = -0.12, -0.05. B: 0, -0.02, 1.03 x 1.10 - 1 = 0.133. Halves of the two:
    assert got.tolist() == pytest.approx([0.125, -0.07, 0.0415], abs=1e-15)
    # mean 0.0965 / 3; squares add to 0.02224725, less 0.0965^2 / 3, over 2
    assert got.mean() == pytest.approx(0.0965 / 3, abs=1e-15)
    variance = (0.02224725 - 0.0965**2 / 3) / 2
    assert got.std() * np.sqrt(252) == pytest.approx(np.sqrt(variance * 252), abs=1e-12)


def test_the_equal_shares_are_read_from_the_holdings_loader_and_need_its_proof():
    # two funds, three days: the second day has no price for B, so the day is A's alone
    d = days(3)
    returns = pd.DataFrame(
        {"A": [0.01, 0.03, -0.02], "B": [0.03, np.nan, -0.04]}, index=d
    )
    got = closeup.equal_shares(hd.Held(True, returns=returns))
    assert got.tolist() == pytest.approx([0.02, 0.03, -0.03])
    assert closeup.equal_shares(hd.Held(False, reason="no file")) is None
    assert closeup.equal_shares(None) is None
