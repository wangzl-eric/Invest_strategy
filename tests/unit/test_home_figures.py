"""The cover of a card without a recorded run is read from its own exploration (G277): which figure, which words, and
what does not count as one."""

import base64
import html
import io
import json
import math
import re

import numpy as np
import pandas as pd
import pytest

from alpha_research.research_pack.home import curves, figures, page

pytestmark = pytest.mark.unit
LINE = '[{"type":"scatter","name":"甲","x":["2010-01-29","2010-02-26","2010-03-31"],"y":[1,3,2]}]'


def chart(div, data=LINE, layout="{}", tag=""):
    return f'<div id="{div}"{tag}></div><script>Plotly.newPlot("{div}", {data}, {layout})</script>'


def png(width, height):
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


def notebook(*cells):
    return json.dumps({"cells": list(cells)})


def drawn(data, title="", heading=""):
    spec = {"data": json.loads(data), "layout": {"title": {"text": title}}}
    return [
        {"cell_type": "markdown", "source": [heading]},
        {"cell_type": "code", "outputs": [{"data": {figures.PLOTLY: spec}}]},
    ]


def test_the_first_chart_that_can_be_drawn_is_the_cover():
    js = '<script>Plotly.newPlot("j", [{x: days, y: rets}], layout)</script>'
    f = figures.read(
        f'<h2>一、数据</h2><div id="j"></div>{js}{chart("a")}{chart("b")}', "p.html"
    )
    assert (f.title, f.x_kind, f.source) == ("一、数据", "date", "p.html")
    assert [s.y for s in f.series] == [[1.0, 3.0, 2.0]]
    assert figures.read("<p>words only</p>", "p.html") is None


def test_the_ends_of_a_short_stretch_say_the_month():
    assert ">2010-01<" in figures.svg(figures.read(chart("a"), "p.html"))
    years = LINE.replace("2010-03-31", "2012-03-31")
    drawing = figures.svg(figures.read(chart("a", years), "p.html"))
    assert ">2010<" in drawing and ">2012<" in drawing


def test_a_page_can_name_another_figure_as_the_main_one():
    text = f'<p class="cap">图 1 甲</p>{chart("a")}<p class="cap">图 2 乙</p>{chart("b", tag=" data-cover")}'
    assert figures.read(text, "p.html").title == "图 2 乙"


def test_a_caption_is_the_figures_own_not_the_tables_above_it():
    table = '<p class="cap">表 2 数字</p><table><tr><td>1</td></tr></table>'
    below = f'<h3>斜率</h3>{table}<div id="a"></div><p class="cap">图 3 斜率</p>'
    script = f'<script>Plotly.newPlot("a", {LINE}, {{}})</script>'
    assert figures.read(below + script, "p.html").title == "图 3 斜率"
    assert figures.read(f'<h3>斜率</h3>{table}{chart("a")}', "p.html").title == "斜率"


def test_the_shared_growth_chart_and_a_table_of_figures_are_read():
    d = {
        "dates": ["2010-01-04", "2010-01-05"],
        "books": [{"name": "M-001 甲", "y": [1, 1.1]}, {"name": "乙", "y": [1, 0.9]}],
    }
    book = f'<div id="c1" class="book-chart"><p class="bc-cap">图 1 训练期</p><script>var D={json.dumps(d)},ID="c1"</script></div>'
    f = figures.read(book, "p.html")
    assert (f.title, [s.name for s in f.series]) == ("图 1 训练期", ["M-001 甲", "乙"])
    # its caption gives dates and settings only; without a bill rate the lines cannot be brought to one volatility
    assert figures.short(f) == "收益曲线。各条线波动不同，不能直接比高低"
    assert [q[2] for q in figures.keys(f)] == ["甲", "乙"]
    figs = f'<h2>各类</h2><div id="k"></div><script>const FIGS={{"k":{{"data":{LINE},"layout":{{}}}}}};</script>'
    assert figures.read(figs, "p.html").title == "各类"


def test_words_on_either_axis_are_places():
    lying = '[{"type":"scatter","mode":"markers","x":[1,2],"y":["股票","债券"]}]'
    f = figures.read(chart("a", lying), "p.html")
    assert f.lying and f.x_words == ["股票", "债券"] and f.series[0].y == [1.0, 2.0]
    bars = '[{"type":"bar","x":["股票","债券"],"y":[1,-2]}]'
    f = figures.read(chart("a", bars), "p.html")
    assert not f.lying and f.x_words == ["股票", "债券"]


def test_the_chart_library_inside_a_page_is_not_read(monkeypatch):
    """It is several MB of code that also names Plotly.newPlot; without it a page takes a tenth of the time."""
    monkeypatch.setattr(figures, "LIBRARY", 200)
    library = f'<script>/** plotly.js v4 */ {chart("a")[17:-9]} {"x" * 300}</script>'
    late = '[{"type":"scatter","x":[1,2],"y":[5,6]}]'
    f = figures.read(library + '<div id="a"></div>' + chart("b", late), "p.html")
    assert f.series[0].y == [5.0, 6.0]
    long_chart = chart("c", late, '{"note":"' + "y" * 300 + '"}')
    assert figures.read(long_chart, "p.html").series[0].y == [5.0, 6.0]


def test_a_tall_sheet_of_panels_gives_way_unless_its_page_names_it():
    from PIL import Image

    def size(uri):
        return Image.open(io.BytesIO(base64.b64decode(uri.split(",")[1]))).size

    img = '<img src="data:image/png;base64,{}">'
    tall = img.format(png(1000, 1600))
    assert figures.read(tall, "p.html") is None
    assert figures.read(img.format(png(1600, 200)), "p.html") is None  # a thin strip
    f = figures.read(tall + img.format(png(1600, 700)), "p.html")
    assert size(f.picture) == (1100, 481)
    f = figures.read(tall.replace("<img", "<img data-cover"), "p.html")
    assert size(f.thumb) == (560, 280) and size(f.picture) == (875, 1400)
    f = figures.read(img.format(png(1600, 700)), "p.html")
    assert size(f.thumb) == (560, 245)


def test_a_saved_picture_is_the_second_choice_and_an_icon_is_none():
    img = '<img src="data:image/png;base64,{}">'
    f = figures.read("<h2>面板</h2>" + img.format(png(1600, 700)), "p.html")
    assert f.title == "面板" and not f.series
    assert f.thumb.startswith("data:image/webp;base64,") and len(f.thumb) < len(
        f.picture
    )
    assert figures.read(img.format(png(32, 32)), "p.html") is None
    both = img.format(png(1600, 700)) + chart("a")
    assert figures.read(both, "p.html").series


def test_a_templates_bars_of_a_saved_table_are_not_a_cover():
    bars = '[{"type":"bar","x":["a","b"],"y":[1,2]}]'
    text = notebook(*drawn(bars, "panels.json / P1"), *drawn(LINE, heading="## 十年期利率"))
    assert figures.read(text, "eda.ipynb").title == "十年期利率"
    assert figures.read(notebook(*drawn(bars, "panels.json / P1")), "eda.ipynb") is None
    days = [f"20{y:02d}-{m:02d}-01" for y in range(10, 16) for m in range(1, 13)]
    long = json.dumps([{"type": "scatter", "x": days, "y": list(range(72))}])
    f = figures.read(notebook(*drawn(long, "daily.csv.gz：每日收益相加")), "eda.ipynb")
    assert f.title == "每日收益相加"


def test_a_caption_loses_the_colours_of_the_original():
    say = figures.caption
    assert say("图 1 三条利率（月末），灰色是衰退") == "图 1 三条利率（月末）"
    assert say("图 1 <b>利差</b>状态，黄带 = 宽") == "图 1 利差状态"
    assert say("图 1 斜率（黑线，月末）和利率（月末）") == "图 1 斜率和利率（月末）"
    assert say("图 1 日度，扣成本。持仓是每周五的名义仓位") == "图 1 日度，扣成本"
    assert say("3. Standard panels") == ""
    f = figures.Figure("图 12a · 斜率（黑线）", "p.html")
    assert figures.short(f) == "斜率"


def test_the_drawing_keeps_the_extremes_and_escapes_names():
    x = [f"2010-01-{d:02d}" for d in range(1, 29)] * 40
    y = [0.0] * len(x)
    y[555] = 9.0
    data = json.dumps(
        [{"type": "scattergl", "name": "<b>&", "x": list(range(len(x))), "y": y}]
    )
    f = figures.read(chart("a", data), "p.html")
    small, large = figures.svg(f), figures.svg(f, 720, 220)
    assert len(small) < len(large) < 40_000
    top = min(
        float(p.split(",")[1]) for p in small.split('points="')[1].split('"')[0].split()
    )
    assert 28 < top < 40  # the one high day is still there, below the label
    assert "<b>" not in small and figures.LABEL in small


def growth_page(books, tag="", cash=None, cap="图 1 超额收益，日度"):
    """A page with one shared growth chart; ``books`` is [(name, colour, width, daily returns)]."""
    days = pd.bdate_range("2015-01-01", periods=len(books[0][3]) + 1)
    d = {
        "dates": [f"{q:%Y-%m-%d}" for q in days],
        "cash": cash,
        "books": [
            {
                "name": n,
                "line": {"color": c, "width": w},
                "y": [1.0, *np.cumprod(1 + r).tolist()],
            }
            for n, c, w, r in books
        ],
    }
    return (
        f'<div id="c1" class="book-chart"{tag}><p class="bc-cap">{cap}</p>'
        f'<script>var D={json.dumps(d)},ID="c1"</script></div>'
    )


def moves(sd, seed, idle=0, n=756):
    r = np.random.default_rng(seed).normal(0.0003, sd, n)
    r[:idle] = 0.0
    return r


def vol(s):
    y = pd.Series(s.y).dropna()
    return float(y.pct_change().std() * 252**0.5)


def test_a_growth_cover_brings_every_line_to_the_same_volatility():
    page = growth_page(
        [
            ("M-9 对照", "#7f7f7f", 1.5, moves(0.012, 1)),
            ("M-8 策略（扣成本）", "#d62728", 3.2, moves(0.003, 2, idle=60)),
        ]
    )
    f = figures.read(page, "p.html")
    assert [s.name for s in f.series] == ["M-8 策略（扣成本）", "M-9 对照"]  # the strategy first
    assert [vol(s) for s in f.series] == pytest.approx([0.10, 0.10], abs=1e-3)
    # the 60 days without a position are neither drawn nor counted
    assert f.start == "2015-03-27" and len(f.series[0].x) == 756 - 60 + 1
    assert all(s.y[0] == 1.0 for s in f.series)
    assert figures.short(f) == "收益曲线，同样 10% 波动，从 2015-03-27 起"
    assert figures.keys(f) == [("f1", "■", "策略"), ("f0", "■", "对照")]
    drawing = figures.svg(f)
    assert drawing.index('class="fl f0"') < drawing.index('class="fl f1"')  # on top


def test_interest_on_cash_is_taken_off_before_the_lines_are_scaled():
    books = [("策略", "#1f5fbf", 3.2, moves(0.004, 3) + 0.0001)]
    page = growth_page(books, cap="图 1 总收益")
    f = figures.read(page, "p.html", lambda days: pd.Series(0.0001, index=days))
    y = pd.Series(f.series[0].y).pct_change().dropna()
    want = pd.Series(moves(0.004, 3))
    assert y.mean() / y.std() == pytest.approx(want.mean() / want.std(), abs=2e-3)
    assert f.same_vol and not f.cash_in
    # a book whose idle money earned nothing: the rate would be taken off money that is not there
    held = np.where(np.arange(756) % 3 == 0, moves(0.004, 3), 0.0)
    page = growth_page([("策略", "#1f5fbf", 3.2, held)], cap="图 1 总收益")
    f = figures.read(page, "p.html", lambda days: pd.Series(0.0001, index=days))
    assert f.cash_in and "没有扣现金利息" in figures.short(f)


def test_a_chart_its_page_already_scaled_is_not_scaled_twice():
    books = [("策略", "#1f5fbf", 3.2, moves(0.004, 3))]
    f = figures.read(growth_page(books, tag=' data-same-vol="open"'), "p.html")
    assert f.same_vol and not f.mults
    assert vol(f.series[0]) == pytest.approx(moves(0.004, 3).std(ddof=1) * 252**0.5)
    f = figures.read(chart("a", tag=' data-same-vol="open"'), "p.html")
    assert f.series[0].y == [1.0, 3.0, 2.0]
    assert figures.short(f) == "收益曲线，同样 10% 波动"


def test_the_abolished_chance_to_pass_is_never_a_cover():
    img = '<img alt="{}"{} src="data:image/png;base64,' + png(1600, 700) + '">'
    old = img.format("Pass probability of the screen", " data-cover")
    assert figures.read(old, "p.html") is None
    assert figures.read(old + img.format("the score by class", ""), "p.html").picture
    assert (
        figures.read(chart("a", layout='{"title":{"text":"通过概率"}}'), "p.html") is None
    )
    # nor the books an idea would be judged against, unless the page says so
    base = "The base book and 60/40"
    assert figures.read(img.format(base, ""), "p.html") is None
    assert figures.read(img.format(base, ' data-cover="底仓"'), "p.html").own == "底仓"
    shown = {"data": {"image/png": png(1600, 700)}}
    cell = {
        "cell_type": "code",
        "source": ["W.image(HERE / 'figures/power.png')"],
        "outputs": [shown],
    }
    assert figures.read(notebook(cell), "eda.ipynb") is None
    # nor any saved picture of a notebook: small, English, unreadable at the size of a cover (G284)
    cell["source"] = ["W.image(HERE / 'figures/yield.png')"]
    assert figures.read(notebook(cell), "eda.ipynb") is None


def test_a_page_can_ask_for_words_and_can_word_its_cover():
    assert figures.wants_words(chart("a", tag=' data-cover="none"'), "p.html")
    assert not figures.wants_words(chart("a", tag=" data-cover"), "p.html")
    f = figures.read(chart("a", tag=' data-cover="每次报警多赚多少"'), "p.html")
    assert figures.short(f) == "每次报警多赚多少"
    img = f'<img src="data:image/png;base64,{png(1600, 700)}">'
    assert figures.short(figures.read(img, "p.html")) == "探索页里的图（英文原图，点开看大图）"
    assert figures.short(figures.read(chart("a"), "p.html")) == "探索页里的图"
    named = chart("a") + img.replace("<img", '<img data-cover="得分"')
    assert figures.short(figures.read(named, "p.html")) == "得分"


def test_what_the_small_drawing_leaves_out_is_said():
    two = json.loads(LINE) + [
        {"type": "scatter", "name": "利率", "x": ["2010-01-29"], "y": [5], "yaxis": "y2"}
    ]
    f = figures.read("<h2>斜率和利率</h2>" + chart("a", json.dumps(two)), "p.html")
    assert figures.short(f) == "斜率和利率（这里只画了：甲）"
    page = "studies/x/2026-12-21_IDEA-097_国债期限溢价_数据探索.html"
    f = figures.Figure("斜率", page)
    assert figures.lender(f, "IDEA-099") == "IDEA-097"
    assert figures.lender(f, "IDEA-097") == ""
    assert figures.shared(f, "IDEA-099") == "和 IDEA-097 共用"
    assert figures.shared(f, "IDEA-097") == ""
    f.source = "knowledge/studies/s/2026-12-23_商品基金_数据探索.html"  # a market's page: several cards open it
    assert figures.shared(f, "IDEA-053") == "和别的卡共用"


def test_lying_bars_keep_their_names_and_their_reference_line_when_small():
    bars = '[{"type":"bar","orientation":"h","x":[0.01,0.03],"y":["2005–2012","全部"],"marker":{"color":["#1f5fbf","#b4b4b4"]}}]'
    layout = json.dumps(
        {
            "shapes": [
                {"type": "line", "x0": v, "x1": v, "y0": 0, "y1": 1, "yref": "y domain"}
                for v in (0, 0.024)
            ],
            "annotations": [{"x": 0.024, "text": "12-1 动量 0.024"}],
        }
    )
    f = figures.read("<h2>预测力</h2>" + chart("a", bars, layout), "p.html")
    small = figures.svg(f)
    assert ">2005–2012<" in small and ">全部<" in small
    assert small.count('class="fref"') == 1  # the zero line is not a reference
    assert figures.short(f) == "预测力；虚线：普通动量 0.024"
    assert small.count('"fb f0"') == 1 and small.count('"fb f1"') == 1


def test_a_cover_shows_the_lines_the_page_opens_with():
    """A chart that opens at the same 10% volatility gives the cover those lines, not the saved ones (G276)."""
    days = [f"2010-01-{n:02d}" for n in range(1, 31)]
    y = [1.0, 1.02] * 15
    d = {
        "dates": days,
        "books": [{"name": "M-001 甲", "y": y, "sharpe": "excess"}],
        "same_vol": {"target": 0.10, "open": True},
    }

    def cover():
        script = f'<script>var D={json.dumps(d)},ID="c1"</script>'
        return figures.read(
            f'<div id="c1" class="book-chart"><p class="bc-cap">图 1</p>{script}</div>',
            "p.html",
        )

    assert max(cover().series[0].y) < 1.01  # 2% a day is about 32% a year
    d["same_vol"]["open"] = False  # a page may still open as run: its cover does not
    assert max(cover().series[0].y) < 1.01


def _classes(names):
    return figures.Figure(
        "x",
        "p.html",
        series=[
            figures.Series(name=n, x=[0, 1, 2, 3, 4, 5], y=[0.1] * 6, kind="bars")
            for n in ("甲", "乙", "丙")
        ],
        x_kind="words",
        x_words=names,
        lying=True,
    )


def test_many_lying_bars_have_their_short_names_beside_them():
    """IDEA-072's cover: six classes with three bars each left no room for a name above each bar (G284)."""
    small = figures.svg(_classes(["美国行业", "国家和地区", "美国大盘", "商品", "利率", "信用"]))
    assert small.count('text-anchor="end">') >= 6 and ">国家和地区<" in small
    long = figures.svg(_classes(["一个很长很长的类别名字"] + ["商品"] * 5))
    assert ">一个很长很长的类别名字<" in long  # no room beside: above the bar, in full


def test_names_beside_bars_stand_a_line_apart():
    """Six names in the cover's 111 units lay on each other (G272): such a drawing is taller, and says so."""
    six = figures.svg(_classes(["美国行业", "国家和地区", "美国大盘", "商品", "利率", "信用"]))
    names = [
        b for b in _boxes(six) if b[4] in ("美国行业", "国家和地区", "美国大盘", "商品", "利率", "信用")
    ]
    assert len(names) == 6
    base = sorted(b[3] for b in names)
    assert min(y - x for x, y in zip(base, base[1:])) >= figures.GLYPH
    assert (
        'class="tall"' in six
        and int(re.search(r'viewBox="0 0 260 (\d+)"', six)[1]) > 111
    )
    few = figures.svg(_classes(["商品", "利率", "信用"]))
    assert 'class="tall"' not in few and 'viewBox="0 0 260 111"' in few


def test_a_colour_key_takes_the_registry_s_short_name():
    assert figures.brief("M-010 旧底仓：很长的说明", {"M-010": "旧底仓"}) == "旧底仓"


# ---- G272 step 1: no label of a drawing outside it, under a round corner, or over a bar ---------------------------
#: the width of each sign of a number as a browser sets it in the label font (share of the size), measured at 13 px
_SIGNS = dict(
    zip(
        "0123456789.-%Mk+",
        (0.62, 0.46, 0.60, 0.62, 0.64, 0.61, 0.63, 0.58, 0.63, 0.63)
        + (0.29, 0.47, 0.92, 0.87, 0.54, 0.62),
    )
)


def _boxes(svg):
    """Each label of a drawing as (left, top, right, bottom, words): where its ink is, by the drawing's own estimate."""
    out = []
    for attrs, words in re.findall(r"<text([^>]*)>([^<]*)</text>", svg):
        got = dict(re.findall(r'([\w-]+)="([^"]*)"', attrs))
        words = html.unescape(words)
        wide = figures._wide(words)
        if all(c in _SIGNS for c in words):  # a number: at the width a browser gives it
            wide = sum(_SIGNS[c] for c in words) * figures.GLYPH
        x, y = float(got["x"]), float(got["y"])
        x -= (
            wide
            * {"start": 0, "middle": 0.5, "end": 1}[got.get("text-anchor", "start")]
        )
        # digits and signs sit on the line
        low = 0.12 if any(ord(c) >= 0x2E80 for c in words) else 0.0
        out.append(
            (x, y - 0.75 * figures.GLYPH, x + wide, y + low * figures.GLYPH, words)
        )
    return out


def _cut(box, w, h, radius):
    """Why a label of a w x h drawing does not show in full ('' when it does). The card rounds its corners, and a label
    has to stay a unit clear of them: a browser sets text a little lower than this estimate.
    """
    x0, y0, x1, y1, words = box
    if x0 < -0.5 or y0 < -0.5 or x1 > w + 0.5 or y1 > h + 0.5:
        return f"{words!r} leaves the drawing"
    for cx, cy, px, py, sx, sy in (
        (radius, radius, x0, y0, -1, -1),
        (w - radius, radius, x1, y0, 1, -1),
        (w - radius, h - radius, x1, y1, 1, 1),
        (radius, h - radius, x0, y1, -1, 1),
    ):
        if (
            (px - cx) * sx > 0
            and (py - cy) * sy > 0
            and math.hypot(px - cx, py - cy) > radius - 1
        ):
            return f"{words!r} is cut by a round corner"
    return ""


def _bars(ys, percent=False, lying=False, words=("2005", "2015", "全部")):
    series = [figures.Series(name="甲", x=list(range(len(ys))), y=list(ys), kind="bars")]
    return figures.Figure(
        "x",
        "p.html",
        series=series,
        x_kind="words",
        x_words=list(words),
        y_percent=percent,
        lying=lying,
    )


def _over_the_years():
    line = figures.Series(
        name="甲", kind="line", x=[737000, 738000, 739000], y=[1.0, 1.4, 1.2]
    )
    return figures.Figure("x", "p.html", series=[line], x_kind="date")


def _on_a_log_scale(ys):
    line = figures.Series(name="甲", kind="line", x=list(range(len(ys))), y=list(ys))
    return figures.Figure("x", "p.html", series=[line], y_log=True)


@pytest.mark.parametrize(
    "figure, longest",
    [
        # IDEA-110: the first 0 was cut off at the left
        (_on_a_log_scale([-3.0, -0.5, -1.5]), "0.001"),
        (_bars([-0.2, 0.1], percent=True, words=("2005", "全部")), "-20%"),
        (_bars([-1.0, 0.5], percent=True, words=("2005", "全部")), "-100%"),
        # IDEA-115: "100" read "10(" under the round corner
        (_bars([12, 100, 55], lying=True), "100"),
        # the last year stood on the round corner of 3008 and 1512 px covers
        (_over_the_years(), "2024"),
    ],
    ids=[
        "small numbers on a log scale",
        "negative percent",
        "long percent",
        "right end of lying bars",
        "years under a line",
    ],
)
def test_every_label_of_a_drawing_shows_in_full(figure, longest):
    for size, radius in (((260, 111), 20), ((920, 220), 14), ((330, 220), 14)):
        drawing = figures.svg(figure, *size)
        assert f">{longest}<" in drawing, size  # the case is the one it says it is
        assert [
            c for c in (_cut(b, *size, radius) for b in _boxes(drawing)) if c
        ] == [], size


def test_every_label_of_a_drawing_shows_in_full_on_a_run_cover():
    """A backtested card's cover is drawn by page._svg: its years stood on the round corner too."""
    line = [("2005-01-31", 1.0), ("2015-06-30", 1.6), ("2025-12-31", 2.4)]
    run = {
        "run": "x",
        "kind": "review",
        "table": "t",
        "date": "2026-01-02",
        "verdict": "PASS",
    }
    cover = curves.Cover(
        card="IDEA-001", span=(line[0][0], line[-1][0]), curve=line, bench=line, **run
    )
    for size, radius in (((260, 111), 20), ((920, 220), 14), ((330, 220), 14)):
        # a scale that reaches down to 0.2 writes "0.25", the longest number such a cover draws
        drawing = page._svg(cover, 0.2, 4, *size)
        assert ">2025<" in drawing and ">0.25<" in drawing, size
        assert [
            c for c in (_cut(b, *size, radius) for b in _boxes(drawing)) if c
        ] == [], size


def test_no_name_of_a_bar_lies_on_a_bar():
    """IDEA-069: five names such as 2005–2021 全部 are too wide to stand beside their bars (G272)."""
    figure = _bars(
        [0.02, 0.01, 0.03, 0.015, 0.025],
        lying=True,
        words=[f"2005–20{n} 全部" for n in (19, 20, 21, 22, 23)],
    )
    for size in ((260, 111), (920, 220), (330, 220)):
        drawing = figures.svg(figure, *size)
        rects = [
            tuple(float(v) for v in m)
            for m in re.findall(
                r'<rect class="fb [^"]*" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"/>',
                drawing,
            )
        ]
        names = [b for b in _boxes(drawing) if "全部" in b[4]]
        assert len(rects) == 5 and len(names) == 5, size
        on = [
            (n[4], r)
            for n in names
            for r in rects
            if n[0] < r[0] + r[2] - 0.5
            and n[2] > r[0] + 0.5
            and n[1] < r[1] + r[3] - 0.5
            and n[3] > r[1] + 0.5
        ]
        assert on == [], size
