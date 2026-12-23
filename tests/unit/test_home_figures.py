"""The cover of a card without a recorded run is read from its own exploration (G277): which figure, which words, and
what does not count as one."""

import base64
import io
import json

import pytest

from alpha_research.research_pack.home import figures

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
    assert figures.short(f) == "收益曲线：甲、乙"  # its caption gives dates and settings only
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


def test_a_tall_sheet_of_panels_shows_its_top_on_the_cover():
    from PIL import Image

    def size(uri):
        return Image.open(io.BytesIO(base64.b64decode(uri.split(",")[1]))).size

    img = '<img src="data:image/png;base64,{}">'
    f = figures.read(img.format(png(1000, 1600)), "p.html")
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
    d["same_vol"]["open"] = False
    assert max(cover().series[0].y) == 1.02
