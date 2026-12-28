"""The sentence on every card with a curve: what is strong about it and what is weak (G282). Every series is made up."""

import json

import numpy as np
import pandas as pd
import pytest

from alpha_research.research_pack.home import curves, page, strengths

pytestmark = pytest.mark.usefixtures("open_booked")
DAYS = pd.bdate_range("2004-01-01", "2023-12-29")


def market(seed=1):
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(0.0004, 0.01, len(DAYS)), index=DAYS)


def own(mean, seed, vol=0.005):
    """A book that has nothing to do with the market, with the mean and volatility asked for, exactly."""
    x = np.random.default_rng(seed).normal(0, 1, len(DAYS))
    return pd.Series((x - x.mean()) / x.std(ddof=1) * vol + mean, index=DAYS)


def facts(**given):
    base = dict(sharpe=0.6, dd=-0.3, corr=0.5, worst=-0.04, up=2, n=20)
    base |= dict(mkt_sharpe=0.5, mkt_dd=-0.3, mkt_worst=-0.04)
    return strengths.Facts(**(base | given))


def test_the_four_numbers_are_read_at_the_same_volatility():
    spy = market()
    same = strengths.measure(
        spy * 0.3, spy
    )  # the market at a third of the size is the market
    assert same.sharpe == pytest.approx(same.mkt_sharpe)
    assert same.dd == pytest.approx(same.mkt_dd)
    assert same.corr == pytest.approx(1.0) and same.share == pytest.approx(1.0)
    assert same.n == 24 and same.up == 0  # a tenth of 240 months, all of them down

    against = strengths.measure(-spy, spy)
    assert against.corr < -0.99 and against.share < -0.9 and against.up == against.n


def test_the_days_before_the_first_position_do_not_count():
    spy = market()
    late = own(0.0003, 2)
    late.iloc[:2000] = 0.0
    got = strengths.measure(late, spy)
    fresh = strengths.measure(late.iloc[2000:], spy)
    assert got == fresh


def test_a_short_or_empty_book_has_no_sentence():
    spy = market()
    assert strengths.measure(own(0.0003, 2).iloc[:200], spy) is None
    assert strengths.measure(own(0.0003, 2) * 0.0, spy) is None
    three_years = strengths.measure(own(0.0003, 2).iloc[:756], spy)
    assert (
        three_years.worst is None and three_years.n == 0
    )  # too few bad months to speak of


@pytest.mark.parametrize(
    "given, strong, weak",
    [
        (dict(worst=0.02, up=14), "标普大跌时反而赚", ""),
        (
            dict(worst=0.02, up=8),
            "标普大跌时几乎不跟着跌",
            "",
        ),  # one good month does it: not "gains"
        (dict(worst=-0.002), "标普大跌时几乎不跟着跌", ""),
        (dict(worst=-0.018), "标普大跌时只跌一半左右", ""),
        (dict(dd=-0.2), "回撤比标普小", "标普大跌时照样跌"),
        (dict(worst=-0.002, dd=-0.2), "标普大跌时几乎不跟着跌，回撤也小", ""),
        (dict(sharpe=0.9), "同样波动下赚得比标普多", "标普大跌时照样跌"),
        (dict(worst=None, up=0, n=0, corr=0.1), "和标普不同步", ""),
        (dict(sharpe=0.5, worst=-0.002), "标普大跌时几乎不跟着跌", "没比标普多赚"),
        (dict(sharpe=0.2, worst=-0.002), "标普大跌时几乎不跟着跌", "赚得比标普少"),
        (dict(sharpe=-0.2, worst=0.02, up=14), "标普大跌时反而赚", "长期还不如放现金"),
        (dict(sharpe=0.3, dd=-0.45), "", "赚得比标普少，标普大跌时照样跌"),
    ],
)
def test_the_sentence_follows_the_numbers(given, strong, weak):
    e = strengths.judge(facts(**given))
    assert ("，".join(e.strong), "，".join(e.weak)) == (strong, weak)


def test_a_book_that_earns_nothing_is_not_praised_for_standing_still():
    e = strengths.judge(facts(sharpe=0.0, worst=0.0, dd=-0.1, corr=0.0))
    assert e.strong == [] and e.text == "没有明显的强项，长期和放现金差不多"


def test_a_long_short_strength_that_the_long_only_book_lacks_is_said():
    f = facts(worst=-0.002)
    assert strengths.judge(f, long_only=facts(worst=-0.04)).weak == ["只做多的版本照样跟着跌"]
    assert strengths.judge(f, long_only=facts(worst=-0.015)).weak == ["只做多的版本还是会跌一些"]
    assert strengths.judge(f, long_only=facts(worst=0.0)).weak == []


def test_the_line_to_beat_is_named_when_the_book_does_not_beat_it():
    f = facts(sharpe=0.6, worst=-0.018)
    assert strengths.judge(f, rival=0.58).weak == ["没比自己的对照赚得多"]
    assert strengths.judge(f, rival=0.58, rival_zh="60/40").weak == ["没比 60/40 赚得多"]
    assert strengths.judge(f, rival=0.3).weak == []


def test_why_it_passed_comes_from_the_cards_own_passed_tests():
    run = {"signal_id": "gate_xs_idea201", "ideas": ["IDEA-201"], "verdict": "PASS"}
    failed = {**run, "signal_id": "other_ts_idea201", "verdict": "FAIL"}
    gate = {**run, "signal_id": "cond_trend_x", "ideas": ["IDEA-202"]}
    review = {"signal_id": "", "ideas": ["IDEA-203"], "verdict": "PASS"}
    runs = [run, failed, gate, review]
    assert strengths.passed_for(runs, "IDEA-201") == strengths.WHY_XS
    crisis = lambda r: "crisis_month_mean"  # noqa: E731
    assert strengths.passed_for(runs, "IDEA-202", crisis) == strengths.WHY_GATE
    assert (
        strengths.passed_for(runs, "IDEA-202") == ""
    )  # nothing is said when the file is gone
    assert strengths.passed_for(runs, "IDEA-203") == ""


# ------------------------------------------------------------------ from saved files to the tile
class Row:
    def __init__(self, card, outcome):
        self.id, self.outcome = card, outcome


@pytest.fixture
def lake(tmp_path):
    """data/ and the lake of a made-up checkout: SPY, the bill rate and one screen with its two books."""
    spy = tmp_path / strengths.SPY
    spy.parent.mkdir(parents=True)
    pd.DataFrame({"session_date": DAYS, "ret_total": market().to_numpy()}).to_parquet(
        spy
    )
    bills = tmp_path / curves.LAKE_BILLS
    bills.parent.mkdir(parents=True)
    pd.DataFrame({"date": DAYS, "value": 0.0}).to_parquet(bills)
    book = tmp_path / "data/signal_runs/up_xs_idea201/h1/stages/05_portfolio"
    book.mkdir(parents=True)
    pd.DataFrame({"net": own(0.0002, 3)}).to_parquet(book / "portfolio_signal.parquet")
    pd.DataFrame({"net": market() * 0.5}).to_parquet(book / "portfolio_top_4.parquet")
    return tmp_path


def cover(**more):
    c = curves.Cover(
        "IDEA-201", "up_xs_idea201@h1", "screen", "signal_ledger", "2026-01-05", "PASS"
    )
    c.daily, c.above_cash = own(0.0002, 3), True
    c.path = "signal_runs/up_xs_idea201/h1/stages/05_portfolio/portfolio_signal.parquet"
    c.curve = [("2004-01", 1.0), ("2023-12", 2.0)]
    for k, v in more.items():
        setattr(c, k, v)
    return c


RUNS = [
    {
        "signal_id": "up_xs_idea201",
        "spec_hash": "h1",
        "ideas": ["IDEA-201"],
        "verdict": "PASS",
    }
]


def test_every_card_with_a_curve_gets_its_sentence(lake):
    covers = {"IDEA-201": cover()}
    strengths.attach(
        covers, [Row("IDEA-201", "pass")], RUNS, curves.Reader(lake / "data")
    )
    e = covers["IDEA-201"].edge
    assert e.why == strengths.WHY_XS and "标普大跌时几乎不跟着跌" in e.strong
    assert e.weak[-1] == "只做多的版本照样跟着跌"  # read from the long-only book of the same run
    tile = page._edge_line(covers["IDEA-201"])
    assert "<b>为什么过</b>排在前面的" in tile and "<b>强在</b>标普大跌时" in tile
    own_page = page._edge_block(covers["IDEA-201"])
    assert "同一次运行的只做多版本" in own_page and "标普 500 最差的 24 个月" in own_page


def test_a_failed_card_is_not_told_why_it_passed(lake):
    covers = {"IDEA-201": cover()}
    strengths.attach(
        covers, [Row("IDEA-201", "fail")], RUNS, curves.Reader(lake / "data")
    )
    assert (
        covers["IDEA-201"].edge.why == "" and "为什么过" not in covers["IDEA-201"].edge.text
    )


@pytest.mark.parametrize("gone", [strengths.SPY, curves.LAKE_BILLS])
def test_without_the_market_file_the_page_only_lacks_the_sentence(lake, gone):
    (lake / gone).unlink()
    covers = {"IDEA-201": cover()}
    strengths.attach(
        covers, [Row("IDEA-201", "pass")], RUNS, curves.Reader(lake / "data")
    )
    assert covers["IDEA-201"].edge is None
    assert (
        page._edge_line(covers["IDEA-201"])
        == page._edge_block(covers["IDEA-201"])
        == ""
    )


def test_a_sandbox_run_and_a_missing_curve_get_no_sentence(lake):
    covers = {
        "a": cover(sandbox=True),
        "b": cover(problem="曲线文件缺失"),
        "c": cover(daily=None),
    }
    strengths.attach(covers, [], RUNS, curves.Reader(lake / "data"))
    assert [c.edge for c in covers.values()] == [None, None, None]


def test_the_passed_condition_test_says_what_it_compared(lake):
    folder = lake / "data/signal_runs/cond_gate_x/h2"
    folder.mkdir(parents=True)
    (folder / "condition_eval.json").write_text(
        json.dumps({"primary": {"metric": "delta_ic"}})
    )
    run = {
        "signal_id": "cond_gate_x",
        "spec_hash": "h2",
        "ideas": ["IDEA-201"],
        "verdict": "PASS",
    }
    covers = {"IDEA-201": cover()}
    strengths.attach(
        covers, [Row("IDEA-201", "pass")], [run], curves.Reader(lake / "data")
    )
    assert covers["IDEA-201"].edge.why == strengths.WHY_GATE_IC


def test_what_a_pass_rests_on_follows_the_reason_it_passed(lake):
    """IDEA-037's switch lost less in bad months by holding fewer shares: measured later, so a person writes it (G287)."""
    folder = lake / "data/signal_runs/cond_gate_x/h2"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "condition_eval.json").write_text(
        json.dumps({"primary": {"metric": "crisis_month_mean"}})
    )
    run = {"signal_id": "cond_gate_x", "spec_hash": "h2", "ideas": ["IDEA-201"]}
    row = Row("IDEA-201", "pass")
    row.how = "主要因为股票拿得少"
    reader = curves.Reader(lake / "data")
    covers = {"IDEA-201": cover()}
    strengths.attach(covers, [row], [{**run, "verdict": "PASS"}], reader)
    assert covers["IDEA-201"].edge.why == strengths.WHY_GATE + "，主要因为股票拿得少"
    covers = {"IDEA-201": cover()}  # no passed test, nothing to explain
    strengths.attach(covers, [row], [{**run, "verdict": "FAIL"}], reader)
    assert covers["IDEA-201"].edge.why == ""


def test_a_long_only_book_booked_again_is_read_from_its_corrected_days(tmp_path):
    """IDEA-017's saved book stood empty where two funds tied (G302): the sentence reads the corrected days, and the
    run's own again once a re-run stands in its place."""
    run = "credit_equity_wedge_idea017/6b4613fc0728" + "0" * 52
    for stages, mended in (("stages", True), ("stages_v2", False)):
        folder = tmp_path / "signal_runs" / run / stages / "05_portfolio"
        folder.mkdir(parents=True)
        saved = folder / "portfolio_top_1.parquet"
        pd.DataFrame({"net": own(0.0003, 5)}).to_parquet(saved)
        assert (strengths._corrected(saved) is not None) == mended
    other = tmp_path / "signal_runs/s/h/stages/05_portfolio/portfolio_top_1.parquet"
    assert strengths._corrected(other) is None


def test_a_cover_of_a_book_booked_again_draws_the_corrected_days_and_says_so(tmp_path):
    """IDEA-051's cover drew the recorded book, made with the dollar index before its release (G302)."""
    reader = curves.Reader(tmp_path)

    def cover(run, book, days):
        c = curves.Cover("IDEA-051", run, "screen", "signals", "2026-11-09", "FAIL")
        c.sharpe, c.sharpe_basis = 0.27, "信号组合扣成本后"
        spec = run.replace("@", "/") + "0" * 52
        c.path = f"signal_runs/{spec}/stages/05_portfolio/portfolio_{book}.parquet"
        return c, reader._booked_again(c, days)

    saved = own(0.0003, 5)
    c, drawn = cover("dollar_trend_idea051@7c5b5f792e13", "signal", saved)
    assert len(drawn) == 4835 and round(c.sharpe, 2) == 0.18
    assert c.mended == "这本账后来改正过，当时记下的夏普是 0.27"
    assert c.sharpe_basis.endswith(c.mended)
    c, drawn = cover("other@7c5b5f792e13", "signal", saved)
    assert drawn is saved and c.sharpe == 0.27 and not c.mended
    # IDEA-017's long-short book is listed there too, but the fault did not touch it: nothing is said
    run = "credit_equity_wedge_idea017@6b4613fc0728"
    same = strengths._corrected(tmp_path / cover(run, "signal", saved)[0].path)
    same.index = pd.to_datetime(same.index)
    c, drawn = cover(run, "signal", same)
    assert drawn is same and c.sharpe == 0.27 and not c.mended
