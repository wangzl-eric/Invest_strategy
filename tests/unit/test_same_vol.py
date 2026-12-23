"""knowledge.shared.same_vol (G276): the growth charts of a saved page at the same 10% volatility a year."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from knowledge.shared import book_chart as bc
from knowledge.shared import same_vol as sv

pytestmark = pytest.mark.unit
N = 252
DAYS = pd.bdate_range("2020-01-01", periods=N + 1)
DATES = [d.strftime("%Y-%m-%d") for d in DAYS]
#: +1 and -1 in turn, scaled so that a year of them has exactly the volatility asked for
WAVE = np.tile([1.0, -1.0], N // 2)
WAVE = WAVE / WAVE.std(ddof=1) / np.sqrt(252)


def line(vol, drift):
    """A year of made-up daily returns: volatility ``vol``, the same ``drift`` every day."""
    return np.concatenate([[1.0], np.cumprod(1 + drift + vol * WAVE)])


def answer(vol, drift):
    """Where the line ends at 10%: every daily return times 10% / its own volatility."""
    k = 0.10 / vol
    return k, float(np.prod(1 + k * (drift + vol * WAVE)))


def trace(name, y, **more):
    return {
        "type": "scatter",
        "mode": "lines",
        "name": name,
        "x": DATES,
        "y": list(y),
        **more,
    }


def fall(y):
    y = np.asarray(y)
    return y / np.maximum.accumulate(y) - 1


def page(traces, layout=None, head=""):
    layout = layout or {"yaxis": {"title": {"text": "1 元变成"}, "type": "log"}}
    return (
        f'<html><body><section id="lead-note"><p>主管的话</p></section>{head}<div id="g1"></div>'
        f'<script>Plotly.newPlot("g1", {json.dumps(traces)}, {json.dumps(layout)})</script><p>后文</p></body></html>'
    )


def two():
    return [trace("稳的", line(0.05, 0.0002)), trace("猛的", line(0.20, 0.0004))]


def test_five_and_twenty_percent_end_where_the_arithmetic_says():
    got = {t["name"]: sv.rescale(DATES, t["y"])[1] for t in two()}
    for name, vol, drift in (("稳的", 0.05, 0.0002), ("猛的", 0.20, 0.0004)):
        k, end = answer(vol, drift)
        assert got[name]["vol"] == pytest.approx(vol, rel=1e-9)
        assert got[name]["multiple"] == pytest.approx(k, rel=1e-9)
        assert got[name]["end_same_vol"] == pytest.approx(end, rel=1e-9)
    # as drawn the jumpy one is ahead; at the same volatility the calm one is
    assert got["猛的"]["end"] > got["稳的"]["end"]
    assert got["稳的"]["end_same_vol"] > got["猛的"]["end_same_vol"]


def test_a_plain_chart_is_redrawn_and_keeps_the_original_behind_the_switch():
    lines = two() + [trace("猛的", fall(line(0.20, 0.0004)), yaxis="y2")]
    before = page(lines, {"yaxis": {"title": "1 元"}, "yaxis2": {"range": [-0.3, 0]}})
    after = sv.apply(before, {1: "excess"})
    c = sv.charts(after)[0]
    assert c.state == "open" and sv.unequal_charts(after) == []
    assert '<section id="lead-note"><p>主管的话</p></section>' in after
    assert "<p>后文</p>" in after and "原样" in after and "同样 10% 波动" in after
    assert c.books[0][2][-1] == pytest.approx(answer(0.05, 0.0002)[1], abs=1e-5)
    end = answer(0.20, 0.0004)[1]
    assert c.books[1][2][-1] == pytest.approx(end, abs=1e-5)
    # the drawdown line of the same name follows its growth line
    assert np.allclose(c.more["traces"][2]["y"], fall(c.books[1][2]), atol=1e-5)
    assert "波动都是 10%" in c.more["layout"]["yaxis"]["title"]["text"]
    assert "range" not in c.more["layout"]["yaxis2"]
    said = re.search(r'id="g1_mult">(.*?)</p>', after)[1]
    assert "2.0" in said and "0.5" in said  # the multiple of each line
    kept = json.JSONDecoder().raw_decode(after, after.index("var D=") + 6)[0]
    assert np.allclose(kept["raw"]["y"][0], lines[0]["y"], atol=1e-6)
    assert sv.apply(after, {1: "excess"}) == after  # a builder may call it every time


def test_cash_comes_off_a_line_that_includes_it():
    rate = pd.Series([5.0], index=[pd.Timestamp("2019-12-01")])  # 5% bills all year
    cash = np.asarray(sv.cash_growth(DATES, rate))
    per_day = cash[1:] / cash[:-1] - 1
    assert cash[-1] == pytest.approx(1.05, abs=0.004)
    above = 0.0002 + 0.05 * WAVE
    held = np.concatenate([[1.0], np.cumprod(1 + above + per_day)])
    after = sv.apply(
        page([trace("含现金", held), trace("不含", line(0.20, 0.0004))]),
        {"g1": {"basis": "cash", "no_cash": ["不含"]}},
        dtb3=rate,
    )
    ends = [b[2][-1] for b in sv.charts(after)[0].books]
    assert ends[0] == pytest.approx(answer(0.05, 0.0002)[1], abs=2e-4)
    assert ends[1] == pytest.approx(answer(0.20, 0.0004)[1], abs=1e-5)


def test_it_refuses_when_it_is_not_told_what_the_returns_are():
    with pytest.raises(ValueError, match="cash or excess"):
        sv.apply(page(two()), {1: "saved"})
    with pytest.raises(ValueError, match="no growth chart"):
        sv.apply(page(two()), {2: "excess"})
    with pytest.raises(ValueError, match="nothing to be compared"):
        sv.apply(page(two()[:1]), {1: "excess"})


def test_prices_rates_and_short_lines_are_not_growth_charts():
    price = trace("价格", 40 * line(0.2, 0))
    rate = trace("利率", np.linspace(-1, 2, N + 1))
    bars = {**trace("柱", line(0.2, 0)), "type": "bar"}
    assert sv.charts(page([price, rate, bars])) == []


def shared(**kw):
    g = pd.DataFrame({"a": line(0.05, 0.0002), "b": line(0.20, 0.0004)}, index=DAYS)
    books = {
        k: bc.BookSpec(f"示例账{k}", "测试用", "#123456", main=k == "a", excess=True)
        for k in g
    }
    return bc.book_chart(g, books, kind="growth", element_id="c1", **kw)


def test_a_saved_book_chart_opens_at_the_same_volatility():
    old = shared(same_vol="off").replace(bc.MARKER, 'data-book-chart="v2"')
    assert len(sv.unequal_charts(old)) == 1
    after = sv.apply("<p>前文</p>" + old, {"c1": "saved"})
    c = sv.charts(after)[0]
    assert c.state == "open" and bc.MARKER in c.tag and after.startswith("<p>前文</p>")
    assert after.count('id="c1_mult"') == 1 and "同样 10% 波动" in after
    # a book_chart keeps the saved lines and scales them in the page; the home page's cover reads them the same way
    seen = sv.opened_lines(c.more["data"])
    assert [b["y"][-1] for b in seen] == pytest.approx(
        [answer(0.05, 0.0002)[1], answer(0.20, 0.0004)[1]], abs=1e-4
    )
    assert sv.apply(after, {"c1": "saved"}) == after


def test_a_chart_left_alone_says_why():
    with pytest.raises(ValueError):
        sv.leave(page(two()), {1: "无"})
    after = sv.leave(page(two()), {1: "两条线是同一份收益的两个部分"})
    assert sv.unequal_charts(after) == []
    assert sv.charts(after)[0].books[1][2][-1] == two()[1]["y"][-1]  # untouched


def test_the_command_line(tmp_path: Path, capsys):
    p = tmp_path / "page.html"
    p.write_text(page(two()), encoding="utf-8")
    assert sv.main(["check", str(p)]) == 1
    assert "not at the same volatility" in capsys.readouterr().out
    assert sv.main(["apply", str(p), "--chart", "1"]) == 2  # does not say cash or not
    assert sv.main(["list", str(p)]) == 0
    assert "20.0%  猛的" in capsys.readouterr().out
    assert sv.main(["apply", str(p), "--chart", "1", "--excess"]) == 0
    assert sv.main(["check", str(p)]) == 0


def test_a_test_report_draws_its_books_at_ten_percent_with_the_original_folded():
    from alpha_research.research_pack import iplots, plots

    rate = pd.Series([5.0], index=[pd.Timestamp("2019-12-01")])
    cash = np.asarray(sv.cash_growth(DATES, rate))
    held = pd.Series(0.0002 + 0.05 * WAVE + cash[1:] / cash[:-1] - 1, index=DAYS[1:])
    same, k = iplots.funded_at_same_volatility({"gated": held}, rate)
    assert k["gated"] == pytest.approx(2.0, abs=0.01)
    assert (1 + same["gated"]).prod() == pytest.approx(
        answer(0.05, 0.0002)[1], abs=2e-3
    )
    books = {"signal": pd.DataFrame({"net": 0.20 * WAVE}, index=DAYS[1:])}
    assert plots.multiples(books) == {"signal": pytest.approx(0.5)}
    text = "\n".join(
        plots.same_volatility_block({"cumulative": "cumulative"}, {"signal": 0.5})
    )
    shown, folded = text.split("<details>")
    assert "](report_assets/cumulative.png)" in shown and "signal ×0.50" in shown
    assert "](report_assets/cumulative_raw.png)" in folded and "原样" in folded
