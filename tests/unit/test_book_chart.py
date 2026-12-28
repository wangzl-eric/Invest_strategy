"""knowledge.shared.book_chart (G139): daily numbers, rebasing, holdings, the check, page size."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from knowledge.shared import book_chart as bc

ROOT = Path(__file__).resolve().parents[2]
D = pd.to_datetime(
    ["2020-01-13", "2020-01-14", "2020-01-15", "2020-01-16"]
)  # trading days
HAS_NODE = shutil.which("node") is not None


def growth():
    # Worked by hand: +10%, +10%, -10% a day.
    return pd.DataFrame(
        {"a": [1.0, 1.1, 1.21, 1.089], "b": [1.0, 1.0, 1.0, 1.0]}, index=D
    )


def specs(keys=("a", "b")):
    return {k: bc.BookSpec(f"示例账{k}", "测试用", "#123456", main=(k == "a")) for k in keys}


def example_module():
    path = ROOT / "docs/examples/build_book_chart_example.py"
    spec = importlib.util.spec_from_file_location("book_chart_example", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def node(script: str) -> str:
    return subprocess.run(
        ["node", "-e", bc._CORE_JS + script], capture_output=True, text=True, check=True
    ).stdout


def test_drawdown_from_running_peak():
    g = pd.Series([1.0, 1.1, 0.99, 1.21, 1.089])
    assert bc.drawdown(g).round(12).tolist() == [0.0, 0.0, -0.1, 0.0, -0.1]


def test_start_index_takes_the_last_trading_day_before():
    assert (
        bc.start_index(D, "2020-01-15") == 1
    )  # 01-14 is the last trading day before 01-15
    assert (
        bc.start_index(D, "2020-01-14") == 0
    )  # a day on the start date is not before it
    assert bc.start_index(D, "2019-01-01") == 0
    assert bc.start_index(D, "2021-01-01") == 3


def test_rebase_known_answer_on_daily_data():
    # Start 2020-01-15: the base is the close of 01-14 (1.1), so 1.21 -> 1.1 and 1.089 -> 0.99.
    r = bc.rebase(growth(), "2020-01-15")
    assert list(r.index) == list(D[1:])
    assert np.allclose(r["a"], [1.0, 1.1, 0.99])
    assert np.allclose(bc.drawdown(r["a"]), [0.0, 0.0, -0.1])


def test_stats_known_answer():
    s = bc.stats(bc.rebase(growth(), "2020-01-15")).loc["a"]
    years = 2 / 365.25
    assert s["total"] == pytest.approx(-0.01)
    assert s["cagr"] == pytest.approx(0.99 ** (1 / years) - 1)
    assert s["max_dd"] == pytest.approx(-0.1)
    assert s["worst_month"] == pytest.approx(
        -0.01
    )  # one month, from the 01-14 close to 01-16
    assert s["vol"] == pytest.approx(np.std([0.1, -0.1], ddof=1) * np.sqrt(252))


def test_worst_month_compounds_daily_returns_within_the_month():
    days = pd.to_datetime(
        [
            "2020-01-30",
            "2020-01-31",
            "2020-02-03",
            "2020-02-04",
            "2020-02-28",
            "2020-03-02",
        ]
    )
    g = pd.DataFrame({"a": [1.0, 0.9, 0.99, 0.891, 0.95, 1.0]}, index=days)
    s = bc.stats(g).loc["a"]
    # January: 1.0 -> 0.9 (-10%); February: 0.9 -> 0.95 (+5.6%); March: 0.95 -> 1.0.
    assert s["worst_month"] == pytest.approx(-0.10)
    assert s["max_dd"] == pytest.approx(0.891 - 1.0)


def test_to_growth_and_plot_index():
    days = pd.bdate_range("2020-01-06", "2020-01-17")  # two full weeks
    g = bc.to_growth(pd.DataFrame({"a": 0.01}, index=days))
    assert g.iloc[0, 0] == 1.0 and g.index[0] == pd.Timestamp("2020-01-03")
    assert g.iloc[-1, 0] == pytest.approx(1.01**10)
    assert bc.plot_index(g.index) is None  # every trading day by default
    weekly = bc.plot_index(g.index, "W-FRI")
    assert [g.index[k] for k in weekly] == list(
        pd.to_datetime(["2020-01-03", "2020-01-10", "2020-01-17"])
    )


def test_holdings_sum_per_date_and_both_views_agree():
    mod = example_module()
    returns, holdings, sleeves, cash = mod.synthetic("2019-01-01", "2019-12-31")
    data = bc.payload(
        returns,
        mod.SPECS,
        holdings=holdings,
        holdings_book="main",
        sleeves=sleeves,
        cash=cash,
    )
    h = data["holdings"]
    at = np.array(h["at"])
    # Stored only on the 12 rebalance days of 2019, plus the base day before the first return (no holdings).
    assert list(at[:2]) == [0, 1] and len(at) == 13
    by_sleeve = np.sum([layer["y"] for layer in h["layers"]], axis=0)
    by_ticker = np.sum([t["y"] for t in h["tickers"]], axis=0)
    assert len(h["tickers"]) == 30
    assert np.allclose(
        by_sleeve, by_ticker, atol=1e-2
    )  # 按类别 and 按基金 carry the same totals
    assert np.allclose(by_sleeve, h["net"], atol=1e-2)
    # Stepped forward from the change days, the stored holdings give back every day's weights.
    daily = holdings.reindex(pd.DatetimeIndex(data["dates"]), method="ffill").fillna(0)
    step = np.searchsorted(at, np.arange(len(data["dates"])), side="right") - 1
    assert np.allclose(np.array(h["net"])[step], daily.sum(axis=1), rtol=1e-4)
    assert np.allclose(np.array(h["gross"])[step], daily.abs().sum(axis=1), rtol=1e-4)
    assert {layer["name"].split("（")[0] for layer in h["layers"]} >= {
        "股票",
        "利率债",
        "其他",
    }  # XYZ* are unmapped
    assert {t["sleeve"] for t in h["tickers"] if t["name"].startswith("XYZ")} == {"其他"}
    assert all(len(t.split("、")) <= 5 for t in h["top"])


def test_every_research_etf_has_a_chinese_label():
    import yaml

    def tickers(x):
        if isinstance(x, dict):
            found = {x["ticker"]} if "ticker" in x else set()
            return found.union(*(tickers(v) for v in x.values()))
        if isinstance(x, list):
            return set().union(*(tickers(v) for v in x))
        return (
            {x}
            if isinstance(x, str) and x.isupper() and len(x) <= 5 and x[0] != "^"
            else set()
        )

    universe = set()
    for f in ("config/universe/core_etfs.yaml", "config/universe/etf_lake.yaml"):
        doc = yaml.safe_load((ROOT / f).read_text())
        universe |= tickers({k: v for k, v in doc.items() if k != "selection"})
    labels = bc.etf_labels()
    assert len(universe) > 100
    assert sorted(universe - set(labels)) == []
    assert {v["sleeve"] for v in labels.values()} <= set(bc.SLEEVES)
    assert (
        labels["GLD"]["label"] == "黄金" and labels["GDX"]["sleeve"] == "equity"
    )  # miners are stocks


def test_tickers_carry_labels_and_sleeves_name_their_contents():
    days = pd.bdate_range("2020-01-06", "2020-01-10")
    hold = pd.DataFrame(
        {"GLD": 20.0, "SLV": 10.0, "SPY": 60.0, "XYZ9": 5.0}, index=days
    )
    r = pd.DataFrame({"a": 0.0}, index=days)
    with pytest.warns(UserWarning, match="XYZ9"):
        data = bc.payload(r, specs(("a",)), holdings=hold, holdings_book="a")
    h = data["holdings"]
    names = [t["name"] for t in h["tickers"]]
    assert "GLD 黄金" in names and "SLV 白银" in names and "XYZ9" in names
    assert "商品（黄金、白银）" in [layer["name"] for layer in h["layers"]]
    assert h["top"][-1].startswith("SPY 标普 500 60%、GLD 黄金 20%")
    with pytest.warns(UserWarning):
        frag = bc.book_chart(
            r, specs(("a",)), holdings=hold, holdings_book="a", labels={"GLD": "金条"}
        )
    assert "GLD 金条" in frag
    assert bc.sleeve_name("商品", ["黄金", "白银", "铜", "原油", "天然气"]) == "商品（黄金、白银、铜、原油…）"
    assert bc.sleeve_name("商品", ["黄金", "黄金"]) == "商品（黄金）"


def test_a_long_run_id_in_the_title_breaks_instead_of_widening_a_phone_page():
    """A run id is one long word: at 375 px it made 19 card pages up to 90 px too wide (G277)."""
    style = next(line for line in bc._STYLE.splitlines() if ".bc-cap{" in line)
    assert "overflow-wrap:break-word" in style.split(".bc-cap{")[1].split("}")[0]


def test_ticker_colours_are_shades_of_their_sleeve():
    base = bc.SLEEVES["equity"][1]
    shades = [bc.shade(base, n, 8) for n in range(8)]
    assert len(set(shades)) == 8
    assert bc.shade(base, 0, 1) == base
    rgb = [tuple(int(c[k : k + 2], 16) for k in (1, 3, 5)) for c in shades]
    assert all(
        r[2] >= r[0] for r in rgb
    )  # stays blue: hue kept, only lighter or darker


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
def test_browser_numbers_match_python():
    g = growth()
    cash = pd.Series([1.0, 1.001, 1.002, 1.003], index=D)
    dates = json.dumps([x.strftime("%Y-%m-%d") for x in D])
    out = json.loads(
        node(
            f"const d={dates},y={json.dumps(g['a'].tolist())},c={json.dumps(cash.tolist())},"
            "i=BookChartCore.startIndex(d,'2020-01-15');"
            "console.log(JSON.stringify({i:i,g:BookChartCore.rebased(y,i),s:BookChartCore.stats(d,y,c,i)}));"
        )
    )
    py = bc.stats(
        bc.rebase(g, "2020-01-15"),
        cash=bc.rebase(cash.to_frame("c"), "2020-01-15")["c"],
    ).loc["a"]
    assert out["i"] == 1
    assert np.allclose(out["g"], [1.0, 1.1, 0.99])
    for key in (
        "total",
        "cagr",
        "vol",
        "max_dd",
        "calmar",
        "worst_month",
        "sharpe",
        "sharpe_t",
    ):
        assert out["s"][key] == pytest.approx(py[key], rel=1e-9), key


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
def test_excess_books_subtract_no_cash_in_python_and_browser():
    g = growth()
    cash = pd.Series([1.0, 1.001, 1.002, 1.003], index=D)
    dates = json.dumps([x.strftime("%Y-%m-%d") for x in D])
    out = json.loads(
        node(
            f"const d={dates},y={json.dumps(g['a'].tolist())},c={json.dumps(cash.tolist())};"
            "console.log(JSON.stringify(BookChartCore.stats(d,y,c,0,'excess')));"
        )
    )
    py = bc.stats(g, cash=cash, excess=["a"]).loc["a"]
    plain = bc.stats(g).loc["a"]
    r = np.array([0.1, 0.1, -0.1])
    known = r.mean() * 252 / (r.std(ddof=1) * np.sqrt(252))
    assert py["sharpe"] == pytest.approx(known) == pytest.approx(plain["sharpe"])
    assert out["sharpe"] == pytest.approx(known, rel=1e-9)
    years = 3 / 365.25
    assert py["sharpe_t"] == pytest.approx(known * np.sqrt(years))
    assert out["sharpe_t"] == pytest.approx(py["sharpe_t"], rel=1e-9)
    over_cash = bc.stats(g, cash=cash).loc["a"]["sharpe"]
    assert over_cash < known  # cash earned something, so the Sharpe over cash is lower


def test_the_default_words_hold_for_a_long_only_book_saved_above_cash():
    """G278: the file of IDEA-096 holds a 60/40 above cash. It is neither a long-short book nor one of futures."""
    said = bc.sharpe_words([("60/40", "excess")], "3 个月国库券")
    assert "（所有账：本身就是超额收益（多空或期货，资金成本已在里面；或者存之前已经减掉现金），不扣现金）" in said


def test_every_table_has_sharpe_and_the_method_line_names_the_basis():
    s = {
        "a": bc.BookSpec("示例账甲 总收益", "测试用", "#123456", main=True),
        "b": bc.BookSpec("示例账乙 多空", "测试用", "#654321", excess=True),
    }
    g = growth()
    cash = pd.Series(0.0001, index=D)
    with_cash = bc.book_chart(g, s, kind="growth", cash=cash)
    no_cash = bc.book_chart(g, s, kind="growth")
    assert "<th>夏普</th><th>t</th>" in with_cash and "<th>夏普</th><th>t</th>" in no_cash
    assert "示例账甲 总收益：扣3 个月国库券" in with_cash
    assert "示例账乙 多空：本身就是超额收益" in with_cash
    assert "带 * 的夏普未扣现金" not in with_cash
    assert "示例账甲 总收益：没给现金收益，未扣现金" in no_cash
    assert "带 * 的夏普未扣现金" in no_cash
    data = bc.payload(g, s, kind="growth", cash=cash)
    assert [b["sharpe"] for b in data["books"]] == ["cash", "excess"]


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
def test_table_drawdown_stays_daily_when_the_chart_is_coarser():
    days = pd.bdate_range("2020-01-06", "2020-01-31")
    r = pd.Series(0.0, index=days)
    r[pd.Timestamp("2020-01-08")] = -0.20  # a Wednesday low ...
    r[pd.Timestamp("2020-01-09")] = 0.25  # ... recovered before Friday
    data = bc.payload(r.to_frame("a"), specs(("a",)), freq="W-FRI")
    assert len(data["books"][0]["y"]) == len(days) + 1  # the table's series is daily
    daily_dd = float(bc.drawdown(bc.to_growth(r.to_frame("a"))["a"]).min())
    weekly_dd = float(
        bc.drawdown(pd.Series([data["books"][0]["y"][k] for k in data["plot"]])).min()
    )
    assert daily_dd == pytest.approx(-0.20) and weekly_dd == pytest.approx(0.0)
    out = float(
        node(
            f"const D={json.dumps(data)};console.log(BookChartCore.stats(D.dates,D.books[0].y,null,0).max_dd);"
        )
    )
    assert out == pytest.approx(daily_dd)
    frag = bc.book_chart(r.to_frame("a"), specs(("a",)), freq="W-FRI")
    assert "图上只画每周最后一个交易日的点" in frag and "按日算" in frag


def test_names_must_say_what_the_book_is():
    for bad in ("第一名", "候选主角", "B2", "base_book_v1", "主角"):
        with pytest.raises(ValueError):
            bc.BookSpec(bad, "说明", "#000")
    with pytest.raises(ValueError):
        bc.BookSpec("M-010 风险平价底仓", "", "#000")
    assert (
        bc.BookSpec("M-010 风险平价底仓", "说明", "#000", main=True).width
        > bc.BookSpec("M-001 60/40 股债", "说明", "#000").width
    )


def test_check_passes_the_module_and_refuses_a_bare_growth_chart(tmp_path):
    import plotly.graph_objects as go

    frag = bc.book_chart(
        growth(), specs(), kind="growth", marks=[("2020-01-15", "样本外 →")]
    )
    good = tmp_path / "good.html"
    good.write_text(
        "<html><script>Plotly.newPlot</script>" + frag + "</html>", encoding="utf-8"
    )
    fig = go.Figure(go.Scatter(x=D, y=[1, 1.1, 1.2, 1.3], name="主账"))
    fig.update_yaxes(title="1 元的增长")
    bare = tmp_path / "bare.html"
    bare.write_text(fig.to_html(include_plotlyjs=False), encoding="utf-8")
    other = tmp_path / "other.html"
    other.write_text(
        go.Figure(go.Bar(x=["a"], y=[1], name="成交量")).to_html(include_plotlyjs=False)
    )
    english = tmp_path / "english.html"
    fig.update_yaxes(title="Growth of $1")
    english.write_text(fig.to_html(include_plotlyjs=False))
    assert bc.MARKER in frag
    assert bc.check([str(good), str(other)]) == 0
    assert bc.check([str(bare)]) == 1
    assert bc.check([str(english)]) == 1
    assert bc.main(["check", str(good), str(bare)]) == 1
    old = tmp_path / "old.html"
    old.write_text(
        good.read_text(encoding="utf-8").replace(bc.MARKER, 'data-book-chart="v1"')
    )
    assert (
        bc.check_page(old)
        == "a book_chart table without Sharpe (built before v2, G154)"
    )
    assert bc.check([str(old)]) == 1


def test_twenty_year_daily_page_is_small():
    mod = example_module()
    returns, holdings, sleeves, cash = mod.synthetic("2002-01-01", "2021-12-31")
    assert returns.shape[1] == 9 and holdings.shape[1] == 30
    # Worst case too: weights that move every day (a drifting book), so no day is saved.
    drifting = holdings * (1 + np.random.default_rng(1).normal(0, 0.01, holdings.shape))
    for h in (holdings, drifting):
        frag = bc.book_chart(
            returns,
            mod.SPECS,
            holdings=h,
            holdings_book="main",
            sleeves=sleeves,
            cash=cash,
        )
        # The fragment without Plotly.js, which a page carries once (about 4.8 MB).
        assert len(frag.encode("utf-8")) < 3_000_000


def test_curve_names_need_a_registry_id(tmp_path):
    for bad in ("旧底仓：风险平价＋趋势门控", "M-999 不存在的账本", "M-10 旧底仓"):
        with pytest.raises(ValueError, match="lineage"):
            bc.BookSpec(bad, "说明", "#000")
    assert bc.BookSpec("M-010 旧底仓（风险平价＋趋势）", "说明", "#000").name.startswith("M-010")
    assert bc.BookSpec("示例：随机数据的账本", "说明", "#000")  # made-up data says so instead
    with pytest.raises(ValueError, match="rank"):
        bc.BookSpec("M-010 第一名", "说明", "#000")
    # A page drawn before G146 (curve names without ids) is refused by the check; a page with ids passes.
    frag = bc.book_chart(growth(), specs(), kind="growth")
    old = tmp_path / "old.html"
    old.write_text(frag.replace("示例账a", "已记录底仓"), encoding="utf-8")
    new = tmp_path / "new.html"
    new.write_text(frag.replace("示例账a", "M-010 已记录底仓"), encoding="utf-8")
    assert bc.curve_names(new.read_text(encoding="utf-8")) == ["M-010 已记录底仓", "示例账b"]
    assert bc.check([str(new)]) == 0
    assert bc.check([str(old)]) == 1


def test_one_layer_holdings_open_by_etf_without_the_view_switch():
    """A single-sleeve book (one module) would show one block in the category view: open it by ETF (G143)."""
    idx = pd.bdate_range("2019-01-01", "2019-06-28")
    returns = pd.DataFrame({"main": 0.0003}, index=idx)
    specs = {"main": bc.BookSpec("M-060 股票模块", "五只股票 ETF", "#2f6fd0", main=True)}
    w = pd.DataFrame({"SPY": 30.0, "IWM": 20.0, "EFA": 25.0}, index=idx[::21])
    data = bc.payload(returns, specs, holdings=w, holdings_book="main")
    assert len(data["holdings"]["layers"]) == 1 and data["holdings"]["view"] == "ticker"
    frag = bc.book_chart(returns, specs, holdings=w, holdings_book="main")
    assert "三块图和下面的表" in frag and "；中：从最高点跌下来多少；下：" in frag
    assert 'data-hv="sleeve"' not in frag and 'data-hv="ticker"' not in frag
    assert '"view":"ticker"' in frag
    two = w.assign(IEF=10.0)
    data2 = bc.payload(returns, specs, holdings=two, holdings_book="main")
    assert data2["holdings"]["view"] == "sleeve"
    assert 'data-hv="sleeve"' in bc.book_chart(
        returns, specs, holdings=two, holdings_book="main"
    )


def test_holdings_view_can_be_chosen():
    idx = pd.bdate_range("2019-01-01", "2019-06-28")
    returns = pd.DataFrame({"main": 0.0003}, index=idx)
    specs = {"main": bc.BookSpec("M-061 久期模块", "国债和通胀保值国债", "#2a9d8f", main=True)}
    w = pd.DataFrame({"SHY": 40.0, "IEF": 20.0, "TIP": 25.0}, index=idx[::21])
    frag = bc.book_chart(
        returns, specs, holdings=w, holdings_book="main", holdings_view="ticker"
    )
    assert (
        '"view":"ticker"' in frag
        and '<button type="button" data-hv="ticker" class="bc-on">' in frag
    )
    with pytest.raises(ValueError):
        bc.book_chart(
            returns, specs, holdings=w, holdings_book="main", holdings_view="fund"
        )


# ------------------------------------------------------------------ every book at the same volatility (G275, DX162)
def uneven():
    """A year of two made-up books, the second three times as jumpy, and the bill rate; growth levels and daily cash."""
    idx = pd.bdate_range("2020-01-01", periods=260)
    step = np.random.default_rng(7).normal(0.0004, 0.004, (260, 2)) * [1, 3]
    step[0] = 0
    cash = pd.Series(np.r_[0.0, np.full(259, 0.0001)], index=idx)
    return (1 + pd.DataFrame(step, index=idx, columns=["a", "b"])).cumprod(), cash


@pytest.mark.parametrize("excess", [(), ("b",), ("a", "b")])
def test_every_book_runs_at_ten_percent_and_keeps_its_sharpe(excess):
    g, cash = uneven()
    level = (1 + cash).cumprod()
    drawn, k = bc.at_volatility(g, cash=level, excess=excess)
    r = drawn.pct_change(fill_method=None).iloc[1:]
    assert np.allclose(r.std(ddof=1) * np.sqrt(252), bc.TARGET_VOL, atol=2e-4)
    assert k["a"] == pytest.approx(3 * k["b"], rel=0.15)
    was = bc.stats(g, cash=level, excess=excess)["sharpe"]
    now = bc.stats(drawn, excess=("a", "b"))["sharpe"]
    assert np.allclose(now.astype(float), was.astype(float), atol=5e-3)


def test_a_book_that_does_not_move_is_left_alone():
    drawn, k = bc.at_volatility(growth())
    assert k["b"] == 1.0 and (drawn["b"] == 1.0).all()


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
def test_the_start_is_typed_and_read_year_first():
    """A date field is drawn in the browser's own order (month first), so the start is text, read here."""
    call = "console.log(JSON.stringify({}.map(v=>BookChartCore.day(v,'2001-01-02','2025-09-30'))))"
    typed = [
        "2010-03-05",
        "2010/3/5",
        " 2010.03.05 ",
        "20100305",
        "2010-3",
        "2010",
        "03/05/2010",
        "2010-13-01",
        "x",
    ]
    read = ["2010-03-05"] * 4 + ["2010-03-01", "2010-01-01", None, None, None]
    assert json.loads(node(call.format(json.dumps(typed)))) == read
    # before the first day and after the last: the ends
    assert json.loads(node(call.format("['1990', '2040']"))) == [
        "2001-01-02",
        "2025-09-30",
    ]


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
@pytest.mark.parametrize("basis", ["cash", "excess"])
def test_browser_scales_like_python_from_the_chosen_start(basis):
    g, cash = uneven()
    level = (1 + cash).cumprod()
    out = json.loads(
        node(
            f"console.log(JSON.stringify(BookChartCore.atVol({json.dumps(g['a'].tolist())},"
            f"{json.dumps(level.tolist())},40,'{basis}',{bc.TARGET_VOL})))"
        )
    )
    drawn, k = bc.at_volatility(
        g[["a"]].iloc[40:], cash=level.iloc[40:], excess=("a",) * (basis == "excess")
    )
    assert out["k"] == pytest.approx(k["a"], rel=1e-9)
    assert out["y"][:41] == [1] * 41 and np.allclose(out["y"][40:], drawn["a"])


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
def test_a_mix_booked_at_different_hours_carries_its_own_volatility():
    """``vol_times`` (G278): python and browser scale by it and read the Sharpe ratio at it; other books carry nothing."""
    g, _ = uneven()
    ys, dates = json.dumps(g["a"].tolist()), json.dumps(
        [f"{d:%Y-%m-%d}" for d in g.index]
    )
    out = json.loads(
        node(
            f"const y={ys},s=BookChartCore.stats({dates},y,null,0,'excess',1.25);"
            f"console.log(JSON.stringify([BookChartCore.atVol(y,null,0,'excess',{bc.TARGET_VOL},1.25).k,s.vol,s.sharpe]))"
        )
    )
    plain, right = (bc.stats(g, vol_times=v).loc["a"] for v in (None, {"a": 1.25}))
    assert right["vol"] == pytest.approx(1.25 * plain["vol"])
    assert right["sharpe"] == pytest.approx(plain["sharpe"] / 1.25)
    k = bc.at_volatility(g, vol_times={"a": 1.25})[1]["a"]
    assert k == pytest.approx(bc.at_volatility(g)[1]["a"] / 1.25)
    assert out == pytest.approx([k, right["vol"], right["sharpe"]], rel=1e-9)
    two = specs()
    two["a"].vol_times = 1.25
    books = bc.payload(g.pct_change(fill_method=None).iloc[1:], two)["books"]
    assert books[0]["vt"] == 1.25 and "vt" not in books[1]


def test_the_notes_name_the_panels_there_are_and_a_mix_of_hours():
    g, cash = uneven()
    two = specs()
    plain = bc.book_chart(g, two, kind="growth", cash=cash)
    assert "两块图和下面的表都从所选起点重算" in plain
    assert "；下：从最高点跌下来多少。" in plain and "中：" not in plain
    assert "不同的时刻" not in plain
    two["a"].vol_times = 1.25
    mixed = bc.book_chart(g, two, kind="growth", cash=cash)
    short = two["a"].name.split("：")[0]
    assert f"没有计自相关；{short}里的几本账每天收在不同的时刻，它的年波动改按每月的相关算" in mixed
    assert "折算的倍数取自整段，改了起点就是近似" in mixed
    two["a"].vol_how = "把错开的半天也算进去了"
    other = bc.book_chart(g, two, kind="growth", cash=cash)
    assert "它的年波动把错开的半天也算进去了（折算的倍数取自整段" in other and "按每月的相关" not in other
    two["b"].vol_times = 1.1
    with pytest.raises(ValueError, match="one way of measuring"):
        bc.book_chart(g, two, kind="growth", cash=cash)


def test_the_switch_says_where_it_opens_and_refuses_without_cash():
    g, cash = uneven()

    def chart(**kw):
        return bc.book_chart(g, specs(), kind="growth", **kw)

    assert 'data-same-vol="open"' in chart(cash=cash)  # what a reader sees first
    both = chart(cash=cash, same_vol="switch")
    assert (
        "showSendToCloud:false" in both
    )  # plotly.js 4 offers to upload the chart's data by default
    assert 'data-same-vol="switch"' in both and "同样 10% 波动" in both
    assert 'data-same-vol="open"' in chart(cash=cash, same_vol="open")
    bare = chart()
    assert 'data-same-vol="none"' in bare and "没给现金利率" in bare
    assert "怎么比" not in chart(cash=cash, same_vol="off")
    with pytest.raises(ValueError, match="cash="):
        chart(same_vol="open")
    with pytest.raises(ValueError, match="'only', 'switch', 'off' or 'not-a-contest'"):
        chart(cash=cash, same_vol="always")
    why = "三条线是同一份收益的三个部分"
    parts = chart(cash=cash, same_vol="not-a-contest", not_a_contest=why)
    assert 'data-same-vol="not-a-contest"' in parts and why in parts
    with pytest.raises(ValueError, match="says why"):
        chart(cash=cash, same_vol="not-a-contest")


def drawn_table(html: str) -> str:
    """The table the page's own script writes, with just enough of a browser around it."""
    stub = (
        "const cells={},el=id=>cells[id]||(cells[id]={addEventListener(){},getAttribute:()=>'',data:[]});"
        "globalThis.window={innerWidth:1200};globalThis.Plotly={react(){}};"
        "globalThis.document={getElementById:el,querySelectorAll:()=>[]};"
    )
    code = ";".join(re.findall(r"<script>(.*?)</script>", html, re.S))
    end = ";console.log(Object.keys(cells).filter(k=>k.endsWith('_tab')).map(k=>cells[k].innerHTML)[0])"
    return subprocess.run(
        ["node", "-e", stub + code + end], capture_output=True, text=True, check=True
    ).stdout


def test_curves_handed_in_at_one_volatility_offer_no_way_back():
    """``same_vol="only"`` (G278): no button to a saved return the page does not have and no multiples, for one book too."""
    g, cash = uneven()
    own = {k: replace(s, excess=True) for k, s in specs().items()}
    why = "已经减掉现金"

    def chart(books=("a", "b"), **kw):
        some = {k: own[k] for k in books}
        return bc.book_chart(g[list(books)], some, kind="growth", **kw)

    for books in (("a", "b"), ("a",)):
        html = chart(books, same_vol="only", excess_name=why)
        assert 'data-same-vol="open"' in html and '"only":true' in html.replace(" ", "")
        read = re.sub(r"<script>.*?</script>", "", html, flags=re.S)
        assert "原样" not in read and "怎么比" not in read and "倍数" not in read
        assert f"所有账：{why}" in read and bc.EXCESS_WORDS not in read
    usual = chart(same_vol="open")
    assert '"only"' not in usual and "原样" in usual and bc.EXCESS_WORDS in usual
    if HAS_NODE:
        assert "放大倍数" in drawn_table(usual)
        table = drawn_table(chart(same_vol="only"))
        assert "放大倍数" not in table and table.count("<td>10.0%</td>") == 2
    with pytest.raises(ValueError, match="cash="):
        bc.book_chart(g, specs(), kind="growth", same_vol="only")


@pytest.mark.parametrize(
    "name, mode, fine",
    [
        ("2026-12-24_IDEA-900_示例_回测.html", "open", True),
        ("2026-12-24_IDEA-900_示例_回测.html", "switch", False),
        ("2026-12-24_IDEA-900_示例_筛选.html", "off", False),
        ("2026-12-24_IDEA-900_示例_数据探索.html", "switch", False),
        ("2026-12-24_IDEA-900_示例_数据探索.html", "open", True),
        ("2026-12-20_IDEA-900_示例_回测.html", "switch", True),  # older than the rule
    ],
)
def test_a_new_backtest_page_must_open_at_the_same_volatility(
    tmp_path, name, mode, fine
):
    g, cash = uneven()
    page = tmp_path / name
    page.write_text(
        bc.book_chart(g, specs(), kind="growth", cash=cash, same_vol=mode),
        encoding="utf-8",
    )
    why = bc.check_page(page)
    assert (why is None) == fine and (fine or "same volatility" in why)


def test_every_chart_of_a_new_page_counts_and_an_exception_gives_its_reason(tmp_path):
    g, cash = uneven()
    good = bc.book_chart(g, specs(), kind="growth", cash=cash, element_id="c1")
    bad = bc.book_chart(
        g, specs(), kind="growth", cash=cash, element_id="c2", same_vol="switch"
    )
    folder = tmp_path / "2026-12-24_eda_example"  # the page's date is its folder's
    folder.mkdir()
    page = folder / "page.html"
    page.write_text(good + bad, encoding="utf-8")
    assert "chart 2 (c2" in bc.check_page(page)
    mark = 'data-same-vol="switch"'
    page.write_text(
        good + bad.replace(mark, 'data-same-vol="not-a-contest"'), encoding="utf-8"
    )
    assert "has no reason" in bc.check_page(page)
    page.write_text(
        good + bad.replace(mark, bc.not_a_contest_attr("两条线是同一份收益的两个部分")),
        encoding="utf-8",
    )
    assert bc.check_page(page) is None


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
@pytest.mark.parametrize("still, late", [(60, 59), (10, 0)])
def test_a_fund_launched_later_is_measured_from_its_launch(still, late):
    g, cash = uneven()
    y = g["b"] / g["b"].iloc[still - 1]
    y.iloc[:still] = 1.0
    level = (1 + cash).cumprod()
    assert bc.not_started(y) == (late if late else 0)
    out = json.loads(
        node(
            f"console.log(JSON.stringify(BookChartCore.atVol({json.dumps(y.tolist())},"
            f"{json.dumps(level.tolist())},0,'cash',{bc.TARGET_VOL})))"
        )
    )
    data = {"cash": level.tolist(), "books": [{"name": "b", "y": y.tolist()}]}
    assert out["k"] == pytest.approx(bc.book_multiples(data)["b"], rel=1e-9)
    r = np.diff(out["y"]) / np.array(out["y"][:-1])
    assert np.std(r[late:], ddof=1) * np.sqrt(252) == pytest.approx(0.10, rel=1e-6)


def test_the_compact_chart_keeps_the_controls_and_folds_the_method():
    """The card page of the research home page (G284): start and volatility above, the method under one fold."""
    g = growth()
    cash = pd.Series(0.0, index=g.index)
    kw = dict(kind="growth", cash=cash, same_vol="open")
    full = bc.book_chart(g, specs(), **kw)
    small = bc.book_chart(g, specs(), compact=True, **kw)
    assert "怎么比" in small and "起点" in small
    assert "<summary>这些数怎么算的</summary>" in small
    assert "<summary>这些数怎么算的</summary>" not in full


def told(table: str) -> list:
    """The rows of a drawn table, each cell under the name of its column."""
    head, *rows = [
        re.findall(r"<t[dh]>(.*?)</t[dh]>", row) for row in table.split("</tr>")[:-1]
    ]
    return [dict(zip(head, row)) for row in rows]


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
def test_the_compact_table_says_what_the_full_one_says():
    """The two forms have a table each. A mix booked at different hours is read at its own volatility in both (G278)."""
    g, cash = uneven()
    sharpe = {}
    for times in (1.0, 1.25):
        two = specs()
        two["b"].vol_times = times
        full, small = (
            told(
                drawn_table(bc.book_chart(g, two, kind="growth", cash=cash, compact=c))
            )
            for c in (False, True)
        )
        assert len(small) == 2 and list(small[0])[:3] == ["账本", "夏普", "最大回撤"]
        assert small == [{k: row[k] for k in small[0]} for row in full]
        assert {row["每年波动"] for row in small} == {"10.0%"}  # the line itself too
        sharpe[times] = float(small[1]["夏普"])
    assert sharpe[1.25] == pytest.approx(sharpe[1.0] / 1.25, abs=0.01)
    assert abs(sharpe[1.25] - sharpe[1.0]) > 0.1  # a table that forgot it would show


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
def test_the_phone_table_keeps_names_whole_and_says_when_it_goes_on():
    """A phone cut the compact table at its right edge with no sign of more columns (G272): the narrow form keeps a
    model id in one piece, lets the long label break, and marks a box it does not fit.
    """
    g, cash = uneven()
    two = specs()
    two["a"] = replace(two["a"], name="M-002 一号账")
    html = bc.book_chart(g, two, kind="growth", cash=cash, compact=True)
    assert ".bc-scroll.bc-more::before" in html
    assert ".bc-scroll.bc-more::before" not in bc.book_chart(
        g, two, kind="growth", cash=cash
    )
    # a phone 375 px wide whose box is 300 px, with a table that needs 400
    stub = (
        "const cells={},marks={};const el=id=>cells[id]||(cells[id]={addEventListener(){},getAttribute:()=>'',data:[],"
        "clientWidth:300,scrollWidth:400,classList:{toggle(c,on){marks[id+' '+c]=on;}}});"
        "globalThis.window={innerWidth:375};globalThis.Plotly={react(){}};"
        "globalThis.document={getElementById:el,querySelectorAll:()=>[]};"
    )
    code = ";".join(re.findall(r"<script>(.*?)</script>", html, re.S))
    end = ";console.log(Object.keys(marks).join()+'='+Object.values(marks).join());" + (
        "console.log(Object.keys(cells).filter(k=>k.endsWith('_tab')).map(k=>cells[k].innerHTML)[0])"
    )
    said = subprocess.run(
        ["node", "-e", stub + code + end], capture_output=True, text=True, check=True
    ).stdout
    mark, table = said.split("\n", 1)
    assert mark.endswith("_tab bc-more=true")
    assert 'class="bc-table bc-tall"' in table
    assert '<span class="bc-id">M-002</span> 一号账' in table


def test_a_compact_chart_of_curves_at_one_volatility_has_no_switch_and_no_words_about_one():
    g, cash = uneven()
    own = {k: replace(s, excess=True) for k, s in specs().items()}

    def read(mode):
        html = bc.book_chart(g, own, kind="growth", same_vol=mode, compact=True)
        return re.sub(r"<script>.*?</script>", "", html, flags=re.S)

    at_ten = "两条线都放大或缩小到一年 10% 波动，冒的险一样，越陡越好。"
    for mode, switch in (("open", True), ("only", False)):
        text = read(mode)
        for word in ("怎么比", "原样", "倍数"):
            assert (word in text) is switch, (mode, word)
        assert at_ten in text  # it is true of both
        assert "<summary>这些数怎么算的</summary>" in text


# ------------------------------------------------- the names of a compact chart hide and show their lines (G301)
def named(keys=("a", "b", "c"), **kw):
    """A compact chart of made-up books whose names have words behind a 「：」."""
    g, cash = uneven()
    g["c"] = g["a"] ** 0.5
    two = {
        k: bc.BookSpec(f"示例账{k}：说明{k}", "测试用", "#123456", main=(k == "a")) for k in keys
    }
    kw.setdefault("compact", True)
    return bc.book_chart(g[list(keys)], two, kind="growth", cash=cash, **kw)


def clicked(html: str, steps: list) -> list:
    """The page's own script, its name buttons clicked (a number) or the start typed (a date), and what each step leaves."""
    lines = re.findall(r'data-line="([^"]+)"', html)
    stub = (
        "const cells={},el=id=>cells[id]||(cells[id]={on:{},addEventListener(t,f){this.on[t]=f},getAttribute:()=>'',data:[]});"
        "globalThis.window={innerWidth:375};globalThis.Plotly={react(id,tr){el(id).data=tr}};"
        f"const B={json.dumps(lines)}.map(k=>({{at:{{'data-line':k,'aria-pressed':'true'}},off:false,"
        "getAttribute(n){return this.at[n]},setAttribute(n,v){this.at[n]=v},addEventListener(t,f){this.click=f},"
        "classList:{toggle(c,on){if(c==='bc-off')this.b.off=on}}}));B.forEach(b=>b.classList.b=b);"
        "globalThis.document={getElementById:el,querySelectorAll:s=>s.includes('[data-line]')?B:[]};"
    )
    code = ";".join(re.findall(r"<script>(.*?)</script>", html, re.S))
    end = (
        f";console.log(JSON.stringify({json.dumps(steps)}.map(s=>{{"
        "if(typeof s==='number')B[s].click();else el('bc1_start').on.change({target:{value:s}});"
        "return {hidden:el('bc1_fig').data.filter(t=>t.visible==='legendonly').map(t=>t.meta+' '+t.yaxis),"
        "pressed:B.map(b=>b.at['aria-pressed']),off:B.map(b=>b.off),from:el('bc1_from').textContent,"
        "rows:el('bc1_tab').innerHTML}})));"
    )
    out = subprocess.run(
        ["node", "-e", stub + code + end], capture_output=True, text=True, check=True
    )
    return json.loads(out.stdout)


def test_each_name_of_a_compact_chart_is_a_button_and_the_hint_needs_two_lines():
    html = named()
    buttons = re.findall(
        r'<button type="button" class="bc-line" data-line="b:(\w)" aria-pressed="true"><i [^>]*></i>([^<]*)</button>'
        r"([^<]*)</span>",
        html,
    )
    assert buttons == [(k, f"示例账{k}", f"：说明{k}") for k in "abc"]
    hint = '<span class="bc-note">点名字可以藏起一条线，再点一下放回来。</span></div>'
    assert html.count(hint) == 1 and "button.bc-line.bc-off" in html
    # a second chart on the page brings the look of its buttons itself
    assert "button.bc-line" in named(include_style=False)
    held = pd.DataFrame({"SPY": 100.0}, index=uneven()[0].index)
    for plain in (
        named(("a",)),
        named(compact=False),
        named(holdings=held, holdings_book="a"),
        named(compact=False, holdings=held, holdings_book="a"),
    ):
        for trace in ("data-line", "bc-line", "bc-off", "点名字"):
            assert trace not in plain
    assert "></i>示例账a：说明a</span>" in named(("a",))  # one line: the text it was


@pytest.mark.skipif(not HAS_NODE, reason="node not installed")
def test_a_click_on_a_name_hides_its_line_in_both_panels_until_clicked_again():
    one, later, back, *rest = clicked(named(), [1, "2020-06-01", 1, 0, 1, 2])
    assert one["hidden"] == ["b:b y", "b:b y2"]
    assert one["pressed"] == ["true", "false", "true"]
    assert one["off"] == [False, True, False]
    assert all(f"示例账{k}" in one["rows"] for k in "abc")  # the table keeps every book
    # a new start date redraws, and the choice stays
    assert later["from"] > one["from"] and later["hidden"] == one["hidden"]
    assert back["hidden"] == [] and back["off"] == [False] * 3
    assert back["pressed"] == ["true"] * 3
    # hiding the last line that shows brings all of them back
    two, last = rest[1], rest[2]
    assert two["pressed"] == ["false", "false", "true"]
    assert last["hidden"] == [] and last["pressed"] == ["true"] * 3
