"""The benchmark lines the site adds to every shared growth chart (G312). Every price here is made up."""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import tracker
from alpha_research.research_pack.home import server, state
from knowledge.shared import benchmark_lines as bl
from knowledge.shared import book_chart as bc
from knowledge.shared import same_vol

HANDBOOK = (
    Path(__file__).resolve().parents[2]
    / "alpha_research/research/strategies/base_book_v1/handbook"
)
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node not installed")


def node(script: str) -> str:
    return subprocess.run(
        ["node", "-e", bc._CORE_JS + script], capture_output=True, text=True, check=True
    ).stdout


# ------------------------------------------------------------------ the arithmetic of the two betas


@needs_node
def test_the_slope_and_the_months_against_hand_arithmetic():
    # deviations (.00667, -.02333, .01667) and (0, -.03, .03): 0.0012 over 0.0018
    said = node(
        "console.log(BookChartCore.slope([.02,-.01,.03],[.01,-.02,.04]).toFixed(6))"
    )
    assert said.strip() == "0.666667"
    dates = ["2020-01-30", "2020-01-31", "2020-02-03", "2020-02-28", "2020-03-02"]
    y = [1.0, 1.1, 1.21, 1.089, 1.1979]
    cash = [1.0, 1.01, 1.01, 1.01, 1.01]
    call = "console.log(JSON.stringify(BookChartCore.months({},{},{},0,{})))"
    d, v = json.dumps(dates), json.dumps(y)
    # January: +10%. February: +10% then -10%. March, only begun: +10%.
    raw = json.loads(node(call.format(d, v, "null", "'raw'")))
    assert raw == pytest.approx([0.1, 1.1 * 0.9 - 1, 0.1])
    less = json.loads(node(call.format(d, v, json.dumps(cash), "'cash'")))
    assert less == pytest.approx([0.09, 1.1 * 0.9 - 1, 0.1])
    above = json.loads(node(call.format(d, v, json.dumps(cash), "'excess'")))
    assert above == pytest.approx(raw)


# ------------------------------------------------------------------ a made-up lake and made-up charts

DAYS = pd.bdate_range("2020-01-01", "2021-12-31")


def made_returns(seed: int, vol: float = 0.006, days=DAYS) -> pd.Series:
    r = np.random.default_rng(seed).normal(0.0002, vol, len(days))
    return pd.Series(r, index=days)


SPY, IEF = made_returns(1), made_returns(2, 0.003)
CASH = pd.Series(0.00008, index=DAYS[1:])


def put(root: Path, symbol: str, returns: pd.Series) -> None:
    path = root / bl.LAKE / bl.BARS.format(*bl._where(symbol))
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {"session_date": returns.index.date, "ret_total": returns.to_numpy()}
    ).to_parquet(path)


@pytest.fixture
def lake(tmp_path, monkeypatch):
    """SPY and IEF with a wild return after the last day of every chart; bills that pay 2% a year."""
    root = tmp_path / "lake"
    after = pd.bdate_range("2022-01-03", periods=3)
    for symbol, r in (("SPY", SPY), ("IEF", IEF)):
        put(root, symbol, pd.concat([r, pd.Series(0.5, index=after)]))
    monkeypatch.setenv("IBKR_SHARED_ROOT", str(root))
    paid = pd.Series(2.0, index=pd.bdate_range("2019-12-01", "2022-01-31"))
    monkeypatch.setattr(same_vol, "bills", lambda: paid)
    return root


def spec(model: str, **kw) -> bc.BookSpec:
    return bc.BookSpec(f"{model} 测试用的账", "测试用", "#123456", **kw)


def chart(books=None, *, cash=CASH, **kw) -> str:
    """A shared chart from hand-made returns: by default two books that are none of the lines of the list."""
    books = books or {"M-010": made_returns(3)[1:], "M-020": made_returns(4)[1:]}
    specs = {k: spec(k, excess=cash is None) for k in books}
    return bc.book_chart(pd.DataFrame(books), specs, cash=cash, **kw)


def page(*charts: str, title: str = "一页") -> bytes:
    body = "".join(charts)
    return f"<!doctype html><title>{title}</title><p>正文</p>{body}<p>尾</p>".encode()


def data_of(blob: bytes) -> list:
    text, read = blob.decode("utf-8"), json.JSONDecoder().raw_decode
    return [read(text, m.end())[0] for m in re.finditer(r"var D=(?=\{)", text)]


def refs(blob: bytes) -> dict:
    """Added line -> whether it starts hidden, for the one chart of a page."""
    return {
        b["key"]: bool(b.get("hide")) for b in data_of(blob)[0]["books"] if "ref" in b
    }


# ------------------------------------------------------------------ the list


def test_the_real_list_passes_and_bare_on_off_still_read(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "IBKR_SHARED_ROOT", str(tmp_path)
    )  # no lake: prices not asked for
    assert bl.check() == []
    listed = bl.read()
    assert listed["betas"] is True and listed["max_drawn"] == 6
    ways = {x["model"]: x["show"] for x in listed["lines"]}
    assert ways == {
        "M-002": "on",
        "M-001": "on",
        "M-253": "click",
        "M-254": "click",
        "M-255": "click",
    }


def test_check_refuses_a_wrong_line(tmp_path, lake):
    wrong = tmp_path / "list.yaml"
    wrong.write_text(
        "betas: on\nlines:\n"
        '  - {model: M-999, made_of: {SPY: 1.0}, show: on, color: "#000000"}\n'
        '  - {model: M-002, made_of: {SPY: 0.5}, show: maybe, color: "red"}\n'
        '  - {model: M-002, made_of: {QQQ: 1.0}, show: click, color: "#000000"}\n',
        encoding="utf-8",
    )
    said = "\n".join(bl.check(wrong))
    for words in (
        "M-999: not in the lineage registry",
        "M-002: listed twice",
        "show is 'maybe'",
        "do not add to 1",
        "is not #rrggbb",
        "no prices in the lake for QQQ",
    ):
        assert words in said


def test_a_fund_of_another_dataset_is_named_and_needs_its_sign_off(
    tmp_path, lake, monkeypatch
):
    """The list says dataset and symbol. Prices the owner has not signed off cannot be switched on."""
    put(lake, "benchmark_etf/QQQ", SPY)
    copy = tmp_path / "list.yaml"
    text = bl.LIST.read_text(encoding="utf-8")
    copy.write_text(text, encoding="utf-8")
    word = {"kind": "signoff", "dataset": "yfinance/bars/benchmark_etf/1d"}
    events = [{**word, "dataset": "yfinance/bars/etf_us/1d", "status": "WARN"}]
    monkeypatch.setattr(tracker, "read_events", lambda: events)
    for status in (None, "WARN", "FAIL"):  # no word yet, signed off, taken back
        if status:
            events.append({**word, "status": status})
        copy.write_text(text, encoding="utf-8")
        if status == "WARN":
            bl.switch("M-254", "on", copy)
            assert {x["model"]: x["show"] for x in bl.read(copy)["lines"]}[
                "M-254"
            ] == "on"
            continue
        with pytest.raises(ValueError, match="benchmark_etf are not signed off"):
            bl.switch("M-254", "on", copy)
        assert copy.read_text(encoding="utf-8") == text
    line = bl.growth({"benchmark_etf/QQQ": 1.0})
    assert line.iloc[-1] == pytest.approx(float((1 + SPY).prod()))
    assert bl.growth({"QQQ": 1.0}) is None  # not looked for in another dataset


def test_one_word_switches_a_line_and_the_comments_stay(tmp_path):
    copy = tmp_path / "list.yaml"
    copy.write_text(bl.LIST.read_text(encoding="utf-8"), encoding="utf-8")
    bl.switch("M-253", "on", copy)
    before = bl.LIST.read_text(encoding="utf-8").splitlines()
    after = copy.read_text(encoding="utf-8").splitlines()
    changed = [(a, b) for a, b in zip(before, after) if a != b]
    assert changed == [
        (changed[0][0], changed[0][0].replace("show: click", "show: on"))
    ]
    assert "M-253" in changed[0][0] and len(before) == len(after)
    with pytest.raises(ValueError):
        bl.switch("M-999", "on", copy)


# ------------------------------------------------------------------ a page as it is sent


def test_nothing_to_add_leaves_the_bytes(tmp_path, lake, monkeypatch):
    plain = b"<!doctype html><title>x</title><p>no chart</p>"
    assert bl.on_page(plain) is plain
    off = tmp_path / "off.yaml"
    off.write_text(
        'betas: off\nlines:\n  - {model: M-002, made_of: {SPY: 1.0}, show: off, color: "#000000"}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(bl, "LIST", off)
    blob = page(chart())
    assert bl.on_page(blob) is blob


def test_the_lines_and_the_market_go_in_and_the_page_keeps_the_rest(lake):
    blob = page(chart())
    new = bl.on_page(blob)
    assert refs(new) == {"ref_m002": False, "ref_m001": False, "ref_m253": True}
    old, now = data_of(blob)[0], data_of(new)[0]
    assert now["books"][:2] == old["books"]  # the page's own books are as they were
    spy = now["books"][2]
    assert spy["name"] == "M-002 一直拿标普 500" and spy["sharpe"] == "cash"
    assert spy["line"] == {"color": "#9c2f73", "dash": "dot", "width": 1.4}
    # nothing after the chart's last day: one value a date, the last one before the wild days of the lake
    assert len(spy["y"]) == len(now["dates"]) == len(now["market"]["y"])
    assert spy["y"][-1] == pytest.approx((1 + SPY[1:]).prod(), rel=1e-8)
    text = new.decode("utf-8")
    assert (
        "图例里标着“仅作对照”的细点线，是网站加的参考线，不在报告原件里。打开就画的是一直拿标普 500、60/40 股债；点名字才画的是一直拿美债。"
        in text
    )
    assert text.count("贝塔：标普 500 涨 1%") == 1
    assert text.startswith("<!doctype html><title>一页</title><p>正文</p>")
    assert text.endswith("</div><p>尾</p>")
    assert bl.on_page(new) is new  # a page that has its lines is not lined again


def test_a_part_of_a_page_that_ends_with_the_chart_s_script_gets_its_lines(lake):
    # what /basket sends when another strategy is ticked: the results alone, with the script last
    text = page(chart()).decode("utf-8")
    part = text[text.index("<p>正文") : text.rindex("</script>") + len("</script>")]
    assert refs(bl.on_page(part.encode())) == refs(bl.on_page(text.encode())) != {}


def test_a_page_that_names_the_line_ends_gets_the_names_of_the_added_lines(lake):
    named = '<div data-short="{&quot;s&quot;: &quot;这个&quot;}">'.encode()
    blob = page(chart()).replace("<p>正文</p>".encode(), named)
    new = bl.on_page(blob).decode("utf-8")
    kept = json.loads(html.unescape(re.search(r'data-short="([^"]*)"', new)[1]))
    assert kept == {
        "s": "这个",
        "ref_m002": "一直拿标普 500",
        "ref_m001": "60/40 股债",
        "ref_m253": "一直拿美债",
        "ref_m254": "一直拿纳斯达克100",
        "ref_m255": "一直拿道琼斯",
    }


def test_a_chart_without_cash_gets_lines_above_cash(lake):
    new = bl.on_page(page(chart(cash=None)))
    spy = data_of(new)[0]["books"][2]
    assert spy["sharpe"] == "excess"
    bill = np.asarray(same_vol.cash_growth(data_of(new)[0]["dates"]))
    above = np.prod(1 + SPY[1:].to_numpy() - (bill[1:] / bill[:-1] - 1))
    assert spy["y"][-1] == pytest.approx(above, rel=1e-6)
    assert spy["y"] == data_of(new)[0]["market"]["y"]


def test_what_is_skipped(lake):
    # the model is there already, and SPY alone is there under another id
    there = chart({"M-001": made_returns(3)[1:], "M-010": SPY[1:]})
    assert refs(bl.on_page(page(there))) == {"ref_m253": True}
    # no 10% switch (no contest): the page is left byte for byte
    parts = page(chart(same_vol="not-a-contest", not_a_contest="两条线是同一份收益的两个部分"))
    raw = page(chart(cash=None).replace('"sharpe":"excess"', '"sharpe":"raw"'))
    made_up = page(chart(), title="【假数据·不是研究结果】")
    one = page(chart({"M-010": made_returns(3)[1:]}))
    example = page(chart().replace("M-010 测试用的账", "示例账"))
    for blob in (parts, raw, made_up, one, example):
        assert bl.on_page(blob) is blob


@pytest.mark.parametrize(
    "days, words",
    [
        (("2019-01-01", "2021-12-31"), "价格从 2020-01-01 才有，这张图从 2019-01-"),
        (("2021-01-01", "2022-03-31"), "价格只到 2022-01-05，这张图画到 2022-03-31"),
    ],
)
def test_prices_that_do_not_cover_the_chart_are_said_not_drawn(lake, days, words):
    long = made_returns(3, days=pd.bdate_range(*days))
    cash = pd.Series(0.00008, index=long.index[1:])
    books = {"M-010": long[1:], "M-020": long[1:] * 0.5}
    new = bl.on_page(page(chart(books, cash=cash)))
    text = new.decode()
    assert refs(new) == {} and "market" not in data_of(new)[0]
    assert "参考线里没画：一直拿标普 500（" + words in text
    assert "贝塔两列没加：标普 500 的" + words in text
    assert "细点线是网站加的参考线" not in text


def test_a_weekend_after_the_last_price_is_covered_a_weekday_is_not():
    line = pd.Series([1.0, 1.1], index=pd.to_datetime(["2021-07-29", "2021-07-30"]))
    assert bl.uncovered(line, ["2021-07-29", "2021-08-01"]) == ""  # a Sunday
    assert "价格只到 2021-07-30" in bl.uncovered(line, ["2021-07-29", "2021-08-02"])


def use(monkeypatch, tmp_path, text: str) -> Path:
    path = tmp_path / "list.yaml"
    path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(bl, "LIST", path)
    return path


def test_a_line_switched_off_leaves_the_page(tmp_path, lake, monkeypatch):
    path = use(monkeypatch, tmp_path, bl.LIST.read_text(encoding="utf-8"))
    bl.switch("M-001", "off", path)
    assert refs(bl.on_page(page(chart()))) == {"ref_m002": False, "ref_m253": True}
    bl.switch("M-001", "on", path)
    assert "ref_m001" in refs(bl.on_page(page(chart())))


def test_one_new_line_in_the_list_is_on_the_page(tmp_path, lake, monkeypatch):
    for fund in ("SHY", "benchmark_etf/QQQ", "benchmark_etf/DIA"):
        put(lake, fund, made_returns(9, 0.001))
    new_line = '  - {model: M-011, made_of: {SHY: 1.0}, show: on, color: "#112233"}\n'
    use(monkeypatch, tmp_path, bl.LIST.read_text(encoding="utf-8") + new_line)
    assert bl.check() == []
    new = bl.on_page(page(chart()))
    assert refs(new)["ref_m011"] is False
    assert f"M-011 {bl.short_name('M-011')}" in [
        b["name"] for b in data_of(new)[0]["books"]
    ]


def test_the_seventh_line_starts_hidden(lake):
    books = {f"M-{n:03d}": made_returns(n)[1:] for n in (10, 20, 3, 11, 21)}
    assert refs(bl.on_page(page(chart(books)))) == {
        "ref_m002": False,  # the sixth
        "ref_m001": True,
        "ref_m253": True,
    }


def test_sixty_forty_is_set_back_every_day(tmp_path, monkeypatch):
    days = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-06"])
    put(tmp_path, "SPY", pd.Series([0.10, -0.10, 0.02], index=days))
    put(tmp_path, "IEF", pd.Series([0.00, 0.05, -0.01], index=days))
    monkeypatch.setenv("IBKR_SHARED_ROOT", str(tmp_path))
    line = bl.growth({"SPY": 0.6, "IEF": 0.4})
    # +6%, then -6% + 2% = -4%, then 1.2% - 0.4% = 0.8%
    assert line.tolist() == pytest.approx([1.06, 1.06 * 0.96, 1.06 * 0.96 * 1.008])
    on = bl.on_dates(line, ["2020-01-03", "2020-01-05", "2020-01-06"])
    assert on.tolist() == pytest.approx([1.0, 1.0, 1.008])
    assert bl.on_dates(line, ["2020-01-01", "2020-01-06"]) is None  # prices start later
    assert bl.on_dates(line, ["2020-01-02", "2020-01-07"]) is None  # prices stop early


# ------------------------------------------------------------------ what the browser does with it

STUB = (
    "const cells={},el=id=>cells[id]||(cells[id]={data:[],h:{},addEventListener(n,f){this.h[n]=f},"
    "getAttribute:()=>''});"
    "globalThis.window={innerWidth:1200};"
    "globalThis.Plotly={react(id,tr){const e=el(id);e.data=tr;e.on=(n,f)=>{e.h[n]=f};}};"
    "globalThis.document={getElementById:el,querySelectorAll:()=>[]};"
)


def scripts(blob: bytes) -> str:
    return ";".join(re.findall(r"<script>(.*?)</script>", blob.decode(), re.S))


def drawn(blob: bytes, then: str = "") -> dict:
    """The page's own script run: its table rows and the words under the figure, before and after ``then``."""
    look = (
        "const look=()=>({rows:[...el('bc1_tab').innerHTML.matchAll(/<tr>(.*?)<\\/tr>/g)]"
        ".map(m=>[...m[1].matchAll(/<t[hd]>(.*?)<\\/t[hd]>/g)].map(c=>c[1].replace(/<[^>]*>/g,''))),"
        "words:el('bc1_mult').textContent});"
    )
    code = f"{STUB}{scripts(blob)};{look}const out=[look()];{then};out.push(look());console.log(JSON.stringify(out))"
    said = subprocess.run(
        ["node", "-e", code], capture_output=True, text=True, check=True
    ).stdout
    first, last = json.loads(said)
    return {"first": first, "last": last}


def table(rows: list) -> dict:
    return {r[0].split(" ")[0]: dict(zip(rows[0], r)) for r in rows[1:]}


@needs_node
def test_the_two_betas_of_the_index_and_of_half_of_it(lake):
    half = CASH + 0.5 * (SPY[1:] - CASH)
    new = bl.on_page(page(chart({"M-010": half, "M-020": made_returns(4)[1:]})))
    data = data_of(new)[0]
    # the line of half the index is the index to the correlation test, so M-002 is not added: ask the function itself
    spy = bl._above(bl.on_dates(bl.growth({"SPY": 1.0}), data["dates"]), data["cash"])
    half_line = data["books"][0]
    index = {"y": bl._above(spy, None).tolist(), "sharpe": "excess"}
    call = "console.log(JSON.stringify(BookChartCore.betas(D.dates,{b},D.cash,D.market.y,0,0.1,{v})))"
    blob = json.dumps({k: data[k] for k in ("dates", "cash", "market")})

    def betas(book, scaled):
        return json.loads(
            node(f"var D={blob};" + call.format(b=json.dumps(book), v=scaled))
        )

    vol = float((SPY[1:] - CASH).std() * 252**0.5)
    first, second = betas(index, "true")
    assert second == pytest.approx(1.0, abs=1e-6)
    assert first == pytest.approx(0.1 / vol, rel=0.01)
    own, same = betas(half_line, "false")
    assert own == pytest.approx(0.5, rel=0.01) and same == pytest.approx(1.0, rel=0.01)


@needs_node
def test_a_book_s_two_betas_by_hand():
    # twelve months. The index: +2 +2 -2 -2 (%), three times. The book: +3 +1 -1 -3. Covariance 4, variance of the
    # index 4, of the book 5: beta 1 as it is; at the same volatility it is the correlation, 4 / (2 * 5**0.5).
    m = [0.02, 0.02, -0.02, -0.02] * 3
    b = [0.03, 0.01, -0.01, -0.03] * 3
    dates = [
        f"{d:%Y-%m-%d}"
        for d in pd.date_range("2020-12-31", periods=13, freq=pd.offsets.MonthEnd())
    ]
    grow = lambda r: [1.0, *np.cumprod(1 + np.asarray(r)).tolist()]  # noqa: E731
    book = json.dumps({"y": grow(b), "sharpe": "excess"})
    call = f"BookChartCore.betas({json.dumps(dates)},{book},null,{json.dumps(grow(m))},0,0.1,false)"
    own, same = json.loads(node(f"console.log(JSON.stringify({call}))"))
    assert own == pytest.approx(1.0) and same == pytest.approx(2 / 5**0.5)


@needs_node
def test_after_the_start_moves_the_table_and_the_lines_agree(lake):
    new = bl.on_page(page(chart()))
    move = "el('bc1_start').h.change({target:{value:'2020-07-01'}})"
    look = (
        "const t=el('bc1_fig').data.filter(t=>t.showlegend!==false&&t.visible===true&&t.meta.startsWith('b:'));"
        "console.log(JSON.stringify(t.map(t=>({name:t.name,x:t.x,y:t.y}))))"
    )
    code = f"{STUB}{scripts(new)};{move};{look}"
    said = subprocess.run(
        ["node", "-e", code], capture_output=True, text=True, check=True
    ).stdout
    lines = json.loads(said)
    assert [t["name"].endswith("（仅作对照）") for t in lines] == [False, False, True, True]
    for (
        t
    ) in (
        lines
    ):  # every line starts again on the same day, at 1, and runs at 10% over what is drawn
        assert t["x"] == lines[0]["x"] and t["x"][0] >= "2020-06-30"
        assert t["y"][0] == pytest.approx(1.0)
        y = np.asarray(t["y"], dtype=float)
        cash = 0.00008  # what the made-up bills of the chart pay a day
        assert np.std(y[1:] / y[:-1] - 1 - cash, ddof=1) * 252**0.5 == pytest.approx(
            0.1, rel=0.01
        )
    out = drawn(new, move)
    before, after = table(out["first"]["rows"]), table(out["last"]["rows"])
    assert list(after) == ["M-010", "M-020", "M-002", "M-001"]
    assert {r["每年波动"] for r in after.values()} == {"10.0%"}
    assert after["M-002"]["贝塔：同波动标普"] == "1.00"
    assert after["M-002"]["累计"] != before["M-002"]["累计"]
    total = lines[2]["y"][-1] - 1
    assert float(after["M-002"]["累计"].rstrip("%")) == pytest.approx(
        100 * total, abs=0.3
    )


@needs_node
def test_the_table_has_the_added_rows_and_follows_the_legend(lake):
    new = bl.on_page(page(chart()))
    show = (
        "const gd=el('bc1_fig');gd.data.forEach(t=>{if(t.meta==='b:ref_m253')t.visible=true;"
        "if(t.meta==='b:ref_m001')t.visible='legendonly'});gd.h.plotly_restyle()"
    )
    out = drawn(new, show)
    first, last = out["first"], out["last"]
    assert first["rows"][0][-2:] == ["贝塔：真实标普", "贝塔：同波动标普"]
    rows = table(first["rows"])
    assert list(rows) == ["M-010", "M-020", "M-002", "M-001"]  # M-253 is not drawn
    assert rows["M-002"]["贝塔：同波动标普"] == "1.00"
    assert "M-002" in first["words"] and "M-253" not in first["words"]
    assert list(table(last["rows"])) == ["M-010", "M-020", "M-002", "M-253"]
    assert "M-253" in last["words"] and "M-001" not in last["words"]


@needs_node
def test_fewer_than_twelve_months_give_no_beta(lake):
    short = {k: made_returns(n)[1:150] for k, n in (("M-010", 3), ("M-020", 4))}
    rows = table(
        drawn(bl.on_page(page(chart(short, cash=CASH[:149]))))["first"]["rows"]
    )
    assert rows["M-002"]["贝塔：真实标普"] == rows["M-002"]["贝塔：同波动标普"] == "—"


@needs_node
def test_a_compact_chart_has_a_button_a_line_and_its_script_runs(tmp_path, lake):
    blob = page(chart(compact=True))
    text = bl.on_page(blob).decode()
    buttons = re.findall(
        r'<button type="button" class="(bc-line[^"]*)" data-line="b:([\w-]+)" aria-pressed="(\w+)">'
        r"<i [^>]*border-top:2px (\w+) ",
        text,
    )
    assert buttons == [
        ("bc-line", "M-010", "true", "solid"),
        ("bc-line", "M-020", "true", "solid"),
        ("bc-line bc-ref", "ref_m002", "true", "dotted"),
        ("bc-line bc-ref", "ref_m001", "true", "dotted"),
        ("bc-line bc-ref bc-off", "ref_m253", "false", "dotted"),
    ]
    assert text.count("（仅作对照）</button>") == 3
    assert "点名字显示或藏起一条线，灰色的现在没画。" in text
    assert "两条线都" not in text and text.count("每条线都放大或缩小") == 2
    assert ".bc-key button.bc-line.bc-ref.bc-off{text-decoration:none}" in text
    script = tmp_path / "page.js"
    script.write_text(scripts(text.encode()), encoding="utf-8")
    subprocess.run(["node", "--check", str(script)], check=True, capture_output=True)


# ------------------------------------------------------------------ the server


def test_the_server_adds_the_lines_and_raw_does_not(tmp_path, lake):
    folder, data = tmp_path / "reports", tmp_path / "data"
    (data / "backtest_runs").mkdir(parents=True)
    folder.mkdir()
    blob = page(chart())
    (folder / "one.html").write_bytes(blob)
    (data / "backtest_runs/one.html").write_bytes(blob)
    home = state.Home(tmp_path, tmp_path / "none.db", ref="main", reports_dir=folder)
    app = server.App(home, data, folder)
    for path in ("/reports/one.html", "/backtest_runs/one.html"):
        assert b"ref_m002" in app.get(path)[2]
        assert app.get(path + "?raw=1")[2] == blob
    assert b"ref_m002" in server.App._html(blob.decode())[2]
    assert (folder / "one.html").read_bytes() == blob  # the file is not changed


def test_a_line_that_fails_leaves_the_page(monkeypatch, capsys):
    def fails(blob):
        raise KeyError("x")

    monkeypatch.setattr(bl, "on_page", fails)
    blob = page("<p>x</p>")
    assert server._lined(blob) is blob
    assert "no benchmark lines" in capsys.readouterr().err


# ------------------------------------------------------------------ the real lake, where there is one


def test_the_lines_are_the_handbook_s_own_on_its_days():
    if bl.growth({"SPY": 0.6, "IEF": 0.4}) is None:
        pytest.skip("no data lake here")
    saved = pd.read_csv(HANDBOOK / "daily.csv.gz", index_col="date", parse_dates=True)
    start = saved.index[0] - pd.offsets.BDay(1)
    dates = [f"{d:%Y-%m-%d}" for d in [start, *saved.index]]
    for made_of, column in (
        ({"SPY": 0.6, "IEF": 0.4}, "r_m001"),
        ({"SPY": 1.0}, "spy_tr"),
    ):
        line = bl.on_dates(bl.growth(made_of), dates)
        ours = line.pct_change(fill_method=None).iloc[1:].to_numpy()
        assert float(np.abs(ours - saved[column].to_numpy()).max()) < 1e-9


def test_a_script_the_page_wrapped_stays_wrapped(tmp_path, lake):
    wait = "addEventListener('plotly-ready',function(){"
    held = chart().replace("<script>", "<script>" + wait, 1)
    held = held.replace("</script></div>", "\n});</script></div>")
    new = bl.on_page(page(held)).decode()
    assert "ref_m002" in new and f"<script>{wait}\nvar BookChartCore" in new
    assert "\n});</script></div>" in new
    script = tmp_path / "page.js"
    script.write_text(scripts(new.encode()), encoding="utf-8")
    subprocess.run(["node", "--check", str(script)], check=True, capture_output=True)


def test_a_chart_held_back_as_text_keeps_its_tag(lake):
    tag = '<script type="text/plain" class="late">'
    held = page(chart().replace("<script>", tag))
    new = bl.on_page(held).decode()
    assert new.count(tag) == 1 and "<script>" not in new and "ref_m002" in new
