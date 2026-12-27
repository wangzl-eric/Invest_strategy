"""The Chinese page "Combining strategies, and optimizers" (G281, 2026-12-23).

Reads only ``results.json`` (written by ``study.py``); nothing is computed here except differences and counts of its
numbers. Usage (repo root):
    python knowledge/studies/2026-12-23_combination_and_optimizers/build_page.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import (
    EXCESS_WORDS,
    BookSpec,
    book_chart,
    plotly_script,
)
from knowledge.shared.page_look import FONT, INK, LINK, LOOKS, favicon

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-23_组合和优化器_参考资料.html"
R = json.loads((HERE / "results.json").read_text())
B, K, N, OPT = R["beside"], R["known_before"], R["newcomer"], R["optimizers"]
LOOK = LOOKS["note"]
GREY, ORANGE, TEAL, BLUE = "#8c959f", "#d9622b", "#0b7fa3", "#1553a8"
BROWN = (
    "#7a3b12"  # the whole-share replay: the same family as 070 on paper, much darker
)
FULL = "2005-10 到 2025-02，233 个月"
LATE = "2006-09 到 2025-09，229 个月"
METHODS = [
    ("EV", "同样波动", "每个成员先放到同样的波动，再平分"),
    ("EC", "同样的钱", "每个成员放一样多的钱"),
    ("ERC", "同样的风险贡献", "再看相关性，让每个成员给整体带来一样多的波动"),
    ("MINV", "波动最小", "只求整体波动最低"),
    ("MAXD", "最分散", "让成员之间抵消得最多"),
    ("HRP", "分层平价（按钱）", "先把像的归成一组，再一层层分"),
    ("HRPu", "分层平价（按同样波动）", "同上，但先把每个成员放到同样的波动"),
    ("MV", "按过去的收益优化", "过去赚得多的多给，过去的收益先往平均值拉回一些"),
]
_fig, _tab, _toc = [0], [0], []

CSS = f"""
body{{font-family:{FONT};color:{INK};background:#fff;margin:0 auto;max-width:920px;padding:0 16px 60px;line-height:1.7;font-size:15.5px}}
header{{background:{LOOK.ground};border-left:8px solid {LOOK.sign};padding:16px 18px;margin:0 -16px 18px}}
header p{{margin:4px 0;color:{LOOK.words}}}h1{{font-size:24px;line-height:1.35;margin:2px 0 6px}}
h2{{font-size:19px;border-bottom:2px solid {LOOK.sign};padding-bottom:4px;margin-top:40px}}h3{{font-size:16px;margin:22px 0 4px}}
a{{color:{LINK}}}.small{{color:#57606a;font-size:13.5px}}
.box{{border:2px solid {LOOK.sign};border-radius:8px;padding:6px 16px;background:#fafafa}}.box li{{margin:9px 0}}
.wide{{overflow-x:auto;max-width:100%}}table{{border-collapse:collapse;font-size:13.5px;margin:4px 0}}
th,td{{border:1px solid #d0d7de;padding:5px 8px;vertical-align:top;text-align:left}}th{{background:{LOOK.ground};color:{LOOK.words}}}
.num td{{white-space:nowrap}}.num td+td{{text-align:right}}.cap{{font-weight:600;margin:22px 0 4px}}
.how,.means{{margin:4px 0;font-size:14.5px}}.how{{color:#57606a}}
details{{border:1px solid #d0d7de;border-radius:6px;padding:6px 14px;margin-top:36px}}summary{{cursor:pointer;font-weight:600}}
code{{overflow-wrap:anywhere}}
@media (max-width:600px){{body{{font-size:15px}}table{{font-size:12.5px}}th,td{{padding:4px 5px}}th{{min-width:3.4em}}
.num td:first-child{{white-space:normal;min-width:8em}}table.text{{min-width:560px}}}}
.swipe{{color:#57606a;font-size:12.5px;margin:2px 0}}.bc-table td:first-child{{min-width:10.5em}}
.toc a{{display:inline-block;margin:2px 14px 2px 0}}.plotly-graph-div{{max-width:100%}}
"""

# the shared chart's table: Sharpe and drawdown right after the name, so that a phone shows them first; and one line above
# every table that is wider than the screen
TABLES = """<script>
(function () {
  var box = document.getElementById('bc1_tab');
  function reorder() {
    var head = Array.from(box.querySelectorAll('thead th')).map(function (c) { return c.textContent; });
    if (head[1] === '夏普') return;
    var first = ['夏普', '最大回撤'].map(function (n) { return head.indexOf(n); });
    box.querySelectorAll('tr').forEach(function (row) {
      var cells = Array.from(row.children), after = cells[0];
      first.forEach(function (i) { after.after(cells[i]); after = cells[i]; });
    });
  }
  new MutationObserver(reorder).observe(box, {childList: true});
  reorder();
  function cues() {
    document.querySelectorAll('.wide,.bc-scroll').forEach(function (d) {
      var cue = d.previousElementSibling, has = cue && cue.className === 'swipe';
      var need = d.scrollWidth > d.clientWidth + 2;
      if (need && !has) d.insertAdjacentHTML('beforebegin', "<p class='swipe'>表比屏幕宽，可以左右滑。</p>");
      if (!need && has) cue.remove();
    });
  }
  window.addEventListener('load', cues);
  window.addEventListener('resize', cues);
  document.addEventListener('toggle', cues, true);
})();
</script>"""

# a wrapped legend on a narrow screen must not sit on the plot
FIT_LEGENDS = """<script>
function fitLegends() {
  document.querySelectorAll('.own-chart .js-plotly-plot').forEach(function (g) {
    var legend = g.querySelector('.legend');
    if (!legend) return;
    var need = Math.ceil(legend.getBoundingClientRect().bottom - g.getBoundingClientRect().top) + 8;
    var top = g._fullLayout.margin.t;
    if (need > top) {
      var tall = g._fullLayout.height + need - top;
      g.style.height = tall + 'px';
      g.closest('.own-chart').style.height = tall + 'px';
      Plotly.relayout(g, {'margin.t': need, height: tall});
    }
  });
}
window.addEventListener('load', function () { setTimeout(fitLegends, 100); });
window.addEventListener('resize', function () { setTimeout(fitLegends, 400); });
</script>"""


# ------------------------------------------------------------------------------------------------------------- pieces
def own_words(html: str) -> str:
    """The shared chart's fixed text, where it does not fit this page: two panels, books that are already above cash, no
    button bar, room for the axis title on a phone. A text the shared chart has corrected itself is left alone.
    """
    for old, new in (
        (re.escape(EXCESS_WORDS), "现金利息已经先扣掉，这里不再扣"),
        ("三块图和下面的表", "两块图和下面的表"),
        ("；中：从最高点", "；下：从最高点"),
        ("(图 \\d+)里每本账", r"\1 里每本账"),
        (r"displayModeBar:NARROW\?false:'hover'", "displayModeBar:false"),
        (r"margin:\{l:NARROW\?46:62", "margin:{l:NARROW?60:66"),
    ):
        html = re.sub(old, new, html)
    return html


def h2(title: str) -> str:
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def p(text: str, cls: str = "") -> str:
    return f"<p class='{cls}'>{text}</p>" if cls else f"<p>{text}</p>"


def table(title, head, rows, num=True) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    cls = f" class='{'num' if num else 'text'}'"
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table{cls}>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
    )


def read(how: str, means: str) -> str:
    return (
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def chart(title, fig, how, means, height, legend=True) -> str:
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family=FONT, size=12, color=INK),
        margin=dict(l=8, r=8, t=58 if legend else 14, b=30),
        height=height,
        showlegend=legend,
        hovermode="closest",
        legend=dict(orientation="h", x=0, yref="container", y=0.995, yanchor="top"),
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    config = dict(
        displayModeBar=False, responsive=True, displaylogo=False, plotlyServerURL=""
    )
    div = fig.to_html(full_html=False, include_plotlyjs=False, config=config)
    return (
        f"<p class='cap'>图 {_fig[0]}　{title}</p><div class='own-chart'>{div}</div>"
        + read(how, means)
    )


def nu(x, n=2, sign=False) -> str:
    x = round(x, n) + 0.0  # no "−0.0"
    return f"{x:{'+' if sign and x else ''}.{n}f}".replace("-", "−")


def pc(x, n=1, sign=False) -> str:
    return nu(100 * x, n, sign) + "%"


def at(name: str, share: float, what: str = "sharpe") -> float:
    return B[name][what][B["shares"].index(share)]


def rows_of(**want):
    return [r for r in OPT["rows"] if all(r[k] == v for k, v in want.items())]


def one(**want) -> dict:
    """The reference setting: sizes set every month from the past three years (equal money needs no estimate)."""
    size = "money" if want["method"] == "EC" else "units"
    got = rows_of(
        **{"reset": "monthly", "look": 3, "sample": "out", "size": size, **want}
    )
    assert len(got) == 1, want
    return got[0]


def comparisons():
    """Every out-of-sample variant except the yardstick itself (equal volatility at the same setting)."""
    return [
        r for r in rows_of(sample="out") if (r["method"], r["size"]) != ("EV", "units")
    ]


T = np.array([r["t"] for r in comparisons()])
LOW = [r for r in comparisons() if r["t"] < -2]
OTHERS = [
    r for r in comparisons() if r["method"] != "EV"
]  # without equal volatility itself, sized as a whole
OTHERS_UP = sum(r["t"] > 2 for r in OTHERS)
OTHERS_LOW = sum(r["t"] < -2 for r in OTHERS)
MV_ALL = [one(set=q, method="MV") for q in ("a", "a3", "c", "b1", "b")]
assert (len(T), len(OTHERS)) == (460, 430), (len(T), len(OTHERS))
assert (
    max(abs(r["t"]) for r in MV_ALL) < 2
)  # "none of it clear", said twice on the page
MV_UP = "零一两三四五"[sum(r["diff"] > 0 for r in MV_ALL)]
MV_DOWN = "零一两三四五"[sum(r["diff"] <= 0 for r in MV_ALL)]
BIG = "大组（37 个）"


# ------------------------------------------------------------------------------------------------------------ sections
def conclusion() -> str:
    a = B["alone"]
    pr = OPT["persistence"]
    drawn_mv, in_mv = one(set="a", method="MV"), one(set="a", method="MV", sample="in")
    about = OPT["sets"]
    return (
        "<div class='box'><h3>先看结论</h3><ul>"
        f"<li><b>手上还没有哪个策略，加进底仓后能明显变好。</b>底仓（M-010，五类资产按风险平分、跌了就减）单独的夏普比率是 {nu(a['M-010']['sharpe'])}"
        "（夏普比率：比现金多赚的钱除以波动，越高越划算）。拿出一成风险给 070（ETF 动量只做多），纸面上（假设金额能任意拆）是 "
        f"{nu(at('paper', 0.1))}，等于没变；按整股回放（只买整股、扣佣金，开关关掉时全部卖掉）是 {nu(at('replay', 0.1))}，给得越多越低，给一半时只剩 {nu(at('replay', 0.5))}"
        f"（{FULL}）。另外读了 {N['count']} 个存下来的组合，{N['above_lift_line']} 个看上去够用；扣掉底仓和标普 500 的涨跌以后，"
        "没有一个还明显（第 4 节）。</li>"
        "<li><b>权重照旧用“同样波动”：每个成员先放到一样的波动，再平分。</b>"
        f"另外七种分法一共比了 {len(OTHERS)} 次，明显更好的 {OTHERS_UP} 次，明显更差的 {OTHERS_LOW} 次"
        f"（五组成员，最长的一组从 {about['b']['first']} 起，最晚到 {about['a']['last']}）。更差的大多是看相关性的几种，也大多输在成员最多的那一组。"
        "12 月 27 日改正了 017 和 051 两张卡的账（第 4 节），改正以前是 6 次和 50 次。</li>"
        "<li><b>过去的收益说不准以后。</b>前三年谁波动大，后三年多半还是谁；前三年谁赚得多，后三年留下的次序很少"
        f"（1 是名次完全不变，0 是毫无关系：波动 {nu(pr['volatility']['mean'])}，同涨同跌 {nu(pr['correlation']['mean'])}，赚钱多少 {nu(pr['sharpe']['mean'])}；"
        f"{pr['first']} 到 {pr['last']}）。所以按过去收益定权重，事后看最漂亮，真用时缩水最多：在 070 的两种和两本底仓这四个成员上，夏普从 "
        f"{nu(in_mv['sharpe'])} 缩到 {nu(drawn_mv['sharpe'])}（{about['a']['first']} 到 {about['a']['last']}）。和“同样波动”比，五组成员里它{MV_UP}组好、{MV_DOWN}组差，都不明显。</li>"
        "<li><b>下一个成员要带来三样东西：</b>扣掉标普 500 的涨跌以后还有收益；和底仓的相关性在 0.2 以下；自己的夏普接近 0.4。"
        f"相关性 0.2 时，给它四分之一的风险，自己的夏普要到 {nu(N['lift_at']['0.2'])}，才能把整体抬高 0.05（按底仓 {FULL}的夏普算）。</li></ul></div>"
    )


def sec_beside() -> str:
    a, y, o = B["alone"], B["past36"], B["paper_base"]
    assert nu(o["alone"]) == nu(o["paper"])
    x = [100 * s for s in B["shares"]]
    fig = go.Figure()
    for k, name, color, dash in (
        ("SPY", "标普 500（SPY，只作对照）", GREY, "solid"),
        ("paper", "070 纸面序列", ORANGE, "solid"),
        ("replay", "070 整股回放", BROWN, "dash"),
    ):
        fig.add_scatter(
            x=x,
            y=B[k]["sharpe"],
            name=name,
            mode="lines+markers",
            line=dict(color=color, width=2, dash=dash),
            marker=dict(size=6),
            hovertemplate=name + "占 %{x:.0f}%<br>整体夏普 %{y:.2f}<extra></extra>",
        )
    fig.add_hline(y=a["M-010"]["sharpe"], line=dict(color=INK, width=1, dash="dot"))
    fig.add_annotation(
        x=50,
        y=a["M-010"]["sharpe"],
        text="底仓单独 0.59",
        showarrow=False,
        xanchor="right",
        yanchor="bottom",
    )
    fig.update_xaxes(title_text="分给新成员的风险，%", dtick=10)
    fig.update_yaxes(title_text="整体夏普")
    names = {
        "paper": "070 纸面序列",
        "replay": "070 整股回放",
        "SPY": "标普 500（对照）",
    }
    rows = [
        [
            "底仓单独",
            "无",
            nu(a["M-010"]["sharpe"]),
            pc(a["M-010"]["dd"]),
            pc(a["M-010"]["bad"]),
        ]
    ]
    for k, n in names.items():
        for s in (0.1, 0.2, 0.3, 0.5):
            rows.append(
                [
                    n,
                    f"{100 * s:.0f}%",
                    nu(at(k, s)),
                    pc(at(k, s, "dd")),
                    pc(at(k, s, "bad")),
                ]
            )
    return (
        h2("把 070 加进底仓，值不值")
        + p(
            "070 是“上个月动量亏了钱，这个月就先停用”的 ETF 动量，只做多。它有两条收益：<b>纸面序列</b>假设金额可以任意拆，成本按每只 ETF 量出来的比例扣；"
            "<b>整股回放</b>按同样的信号重做一遍：5 万美元起步，只买整股，每笔扣佣金（有最低收费）和万分之五的滑点。"
            "还有一处不同：开关关掉时，纸面那本只卖到“不交易带”的边缘（离目标不远就不动），还留着约四分之一的仓位；回放会全部卖掉。"
            "所以两条线的差，一部分是交易成本，一部分是这些没卖掉的仓位。"
        )
        + p(
            "底仓在图 1 到图 3、表 1、表 2 和这一节最后一段里，用的也是整股回放（10 万美元起步）。"
            f"换成底仓的纸面序列，单独是 {nu(o['alone'])}，加一成 070 纸面还是 {nu(o['paper'])}，加一成 070 回放是 {nu(o['replay'])}，结论一样。"
        )
        + p("下面每个成员都先放到每年 10% 的波动，" "再按风险分份额；放大缩小用的是整段的波动，只为了看，不是当时能知道的数。")
        + chart(
            "加 070 几乎不变或变差，加标普 500 反而变好",
            fig,
            f"横轴是从底仓拿出多少风险给新成员，纵轴是混合以后的夏普。虚的横线是底仓自己。{FULL}，都已扣掉现金利息。",
            f"纸面上，给 070 一成到两成，整体夏普从 {nu(a['M-010']['sharpe'], 3)} 到 {nu(at('paper', 0.1), 3)} 和 {nu(at('paper', 0.2), 3)}，分不出差别；"
            f"按整股回放，每加一点都在变差。070 自己的夏普，纸面 {nu(a['paper']['sharpe'])}，回放只有 {nu(a['replay']['sharpe'])}。"
            f"标普 500 那条线往上走，说明的是底仓里股票风险很少（两者相关 {nu(a['SPY']['corr'])}），而这二十年美股特别好；"
            f"它不是加标普 500 的建议：2006-09 到 2010 年，加四分之一标普 500 会让夏普低 {nu(-K['by_period']['2006-09–2010']['spy_less_alone'])}。",
            400,
        )
        + table(
            f"同样 10% 波动下，回撤和最差的月份也没有变好（{FULL}）",
            ["新成员", "风险份额", "夏普", "最大回撤（月末看）", f"标普最差 {B['bad_months']} 个月，平均每月"],
            rows,
        )
        + p(
            f"只看月末，回撤会显得浅。同一本底仓、同一个放大倍数，每天看，2020 年 3 月最深跌到 {pc(K['daily_dd']['dd'])}（{K['daily_dd']['trough']}）；"
            f"只看月末是 {pc(K['daily_dd']['month_end'])}（{LATE}，底仓的纸面序列，每月按当时已知的波动定大小）。"
        )
        + p(
            f"如果每个月只用前 36 个月的波动来定大小（2008-10 到 2025-02，{y['months']} 个月），底仓夏普是 {nu(y['paper'][0], 3)}；"
            f"加一成 070 纸面是 {nu(y['paper'][2], 3)}，加一成整股回放是 {nu(y['replay'][2], 3)}，加一成标普 500 是 {nu(y['SPY'][2], 3)}。结论一样。"
        )
    )


def sec_growth() -> str:
    d = R["daily"]
    frame = pd.DataFrame(
        {k: np.array(v) / 1e6 for k, v in d["books"].items()},
        index=pd.to_datetime(d["dates"]),
    )
    days, late, y = B["days"], B["days_2010"], B["years"]
    gap = np.array([y["paper"], y["replay"]]) * 100
    fig = go.Figure()
    for v, name, color in (
        (gap[0], "加一成 070（纸面）", ORANGE),
        (gap[1], "加一成 070（整股回放）", BROWN),
    ):
        fig.add_bar(
            x=y["year"],
            y=v,
            name=name,
            marker=dict(color=color),
            hovertemplate=name + "<br>%{x} 年比底仓单独 %{y:+.1f} 个百分点<extra></extra>",
        )
    fig.update_layout(barmode="group", bargap=0.3)
    fig.update_yaxes(title_text="比底仓单独多赚，百分点", zerolinecolor="#8c959f")
    fig.update_xaxes(dtick=3, tick0=2006)
    specs = {
        "M-010": BookSpec(
            "M-010 旧底仓：风险平价＋趋势门控",
            "五类资产按风险平分，跌破趋势就减",
            BLUE,
            main=True,
            excess=True,
        ),
        "M-230": BookSpec(
            "M-230 底仓九成＋070 一成（纸面）",
            "一成风险换成 070 的纸面序列",
            ORANGE,
            excess=True,
        ),
        "M-231": BookSpec(
            "M-231 底仓九成＋070 一成（整股回放）",
            "一成风险换成 070 的整股回放",
            BROWN,
            dash="dash",
            excess=True,
        ),
        "M-001": BookSpec(
            "M-001 60/40 股债", "60% 标普 500，40% 7–10 年国债", GREY, excess=True
        ),
    }
    _fig[0] += 1
    _tab[0] += 1
    return (
        h2("把一成 070 放进去，看走势")
        + own_words(
            book_chart(
                frame,
                specs,
                freq="W",
                same_vol="open",
                presets=[
                    ("全程", d["dates"][0]),
                    ("从 2010 年起", "2010-01-04"),
                ],
                fig_label=f"图 {_fig[0]}",
                table_label=f"表 {_tab[0]}",
                caption="加一成 070，净值几乎重合（同样 10% 波动，已扣掉现金利息，可改起点）",
            )
        )
        + read(
            "上面是增长，下面是离最高点跌了多少。2005-10-03 到 2025-02-28 的每日收益。图里的“旧底仓”就是这一页说的底仓；叫“旧”，是因为后来还试过别的版本。"
            "四条线存下来时已经放到 10% 波动，所以从头看时倍数都是 1，“同样波动”和“原样”画出来一样；改了起点，倍数就会变。",
            f"加不加这一成，线几乎叠在一起：每天算的夏普是 {nu(days['M-010']['sharpe'])}（底仓）、{nu(days['M-230']['sharpe'])}（加纸面）、{nu(days['M-231']['sharpe'])}（加回放），"
            f"最深都在 2020-03-18，跌 {nu(-100 * days['M-010']['dd'], 1)}%、{nu(-100 * days['M-230']['dd'], 1)}%、{nu(-100 * days['M-231']['dd'], 1)}%。"
            f"60/40 的夏普更高（{nu(days['M-001']['sharpe'])}），但 2009 年 3 月跌得更深（{nu(-100 * days['M-001']['dd'], 1)}%）。"
            f"换个起点，这一点会反过来：从 2010 年起，60/40 的夏普是 {nu(late['M-001']['sharpe'])}，最深跌 {nu(-100 * late['M-001']['dd'], 1)}%；"
            f"底仓只有 {nu(late['M-010']['sharpe'])}，最深跌 {nu(-100 * late['M-010']['dd'], 1)}%。"
            "这里的夏普按每天的波动算，比上一节按月算的低一些，不能混着比（第 8 节有一张对照表）。",
        )
        + chart(
            "一年一年看，加一成 070 时好时坏",
            fig,
            "每根柱子是那一年加了 070 以后比底仓单独多赚或少赚多少，0 是一样。都放到同样 10% 波动，已扣掉现金利息，2006 到 2024 年的整年。",
            f"{len(y['year'])} 年里，纸面有 {int((gap[0] > 0).sum())} 年更好，整股回放有 {int((gap[1] > 0).sum())} 年更好；平均每年 {nu(gap[0].mean(), 1, True)} 和 {nu(gap[1].mean(), 1, True)} 个百分点。"
            f"差得最多的是 {y['year'][int(np.abs(gap[1]).argmax())]} 年，股票大跌的那一年，回放少赚 {nu(-gap[1].min(), 1)} 个百分点。",
            300,
        )
    )


def sec_what_070_is() -> str:
    s = K["stock"]
    assert s["lost"]["paper"] == s["worst"]
    y = K["by_period"]
    rows = [
        [
            n,
            f"{s['lost'][k]} / {s['worst']}",
            pc(s["mean"][k], 1, True),
            pc(s["median"][k], 1, True),
        ]
        for k, n in (
            ("paper", "070 只做多"),
            ("SPY", "标普 500"),
            ("M-010", "底仓"),
            ("ls", "070 多空（同时做空弱的）"),
        )
    ]
    return (
        h2("070 只做多，拿的其实是股票")
        + table(
            f"标普 500 最差的 {s['worst']} 个月里，谁亏了（{LATE}，取最差的一成；同样 10% 波动，纸面序列）",
            ["组合", "亏钱的月数", "平均每月", "居中的一个月"],
            rows,
        )
        + read(
            f"第一列数字是 {s['worst']} 个最差的月里亏了几个月，后两列是这些月的平均数和中位数（排在正中间的那个月）。",
            f"纸面上，070 只做多在 {s['worst']} 个月里每个月都亏。整股回放里开关躲开了几次（2008 年 9 月和 10 月、2018 年 12 月、2022 年 12 月几乎没亏），"
            f"但平均每月仍亏 {pc(-s['replay']['mean'])}（同样 10% 波动）。它和标普 500 的相关是 {nu(s['corr_spy'])}，和“同一个开关下，把它能买的 ETF 全部等额买下”的相关是 {nu(s['corr_all_equal'])}，"
            f"挑选的作用很小。多空版本平均没亏，但 {s['worst']} 个月里仍有 {s['lost']['ls']} 个月亏钱，是最好的三个月（加起来 {pc(s['best3']['ls'], 0, True)}）撑起来的。它的好处也集中在一段："
            f"给四分之一风险时，多空比只做多的整体夏普，2011 到 2015 年高 {nu(y['2011–2015']['ls_less_paper'])}；"
            f"2006-09 到 2010 年是 {nu(y['2006-09–2010']['ls_less_paper'])}，2016 到 2020 年 {nu(y['2016–2020']['ls_less_paper'])}，2021 到 2025-09 {nu(y['2021–2025-09']['ls_less_paper'])}。",
        )
    )


def need(pool: float, corr: float, lift: float = 0.05, share: float = 0.25) -> float:
    """The upper line of the chart (closed formula, as in ``study.needed``)."""
    size = ((1 - share) ** 2 + share**2 + 2 * share * (1 - share) * corr) ** 0.5
    return ((pool + lift) * size - (1 - share) * pool) / share


def sec_needed() -> str:
    a = B["alone"]
    g = N["grid"]
    fig = go.Figure()
    fig.add_scatter(
        x=g,
        y=N["enter"],
        name="最低线：高过它才有一点点帮助",
        mode="lines",
        line=dict(color=INK, width=2, dash="dot"),
        hovertemplate="相关 %{x:.2f}<br>最少要 %{y:.2f}<extra></extra>",
    )
    fig.add_scatter(
        x=g,
        y=N["lift"],
        name="够用线：给四分之一风险，整体夏普高 0.05",
        mode="lines",
        line=dict(color=INK, width=2),
        hovertemplate="相关 %{x:.2f}<br>要到 %{y:.2f}<extra></extra>",
    )

    def group(r):
        if r["card"] == "IDEA-037":
            return "own"
        return "stock" if r["corr_spy"] > 0.4 else "other"

    enough = [r for r in N["books"] if r["sharpe"] > need(r["pool"], r["corr"])]
    assert len(enough) == N["above_lift_line"]  # none of them reads the VIX
    for key, name, symbol in (
        ("other", "存下来的组合", "circle"),
        ("stock", "同上，和标普 500 的相关超过 0.4", "square"),
        ("own", "底仓自己那张卡（037）的组合", "circle-open"),
    ):
        q = [r for r in N["books"] if group(r) == key]
        fig.add_scatter(
            x=[r["corr"] for r in q],
            y=[r["sharpe"] for r in q],
            name=name,
            mode="markers",
            marker=dict(
                color="#7fb6c9" if key == "stock" else TEAL,
                size=8,
                symbol=symbol,
                line=dict(width=1.5, color=TEAL),
            ),
            customdata=[
                [
                    f"{r['card'][5:]} {r['what']}（{r['form']}）",
                    f"{r['first']} 到 {r['last']}",
                    nu(r["t_spy"], 1),
                    nu(r["corr_spy"]),
                ]
                for r in q
            ],
            hovertemplate="%{customdata[0]}<br>自己的夏普 %{y:.2f}<br>和底仓相关 %{x:.2f}，和标普相关 %{customdata[3]}"
            "<br>扣掉两者后的 t 值 %{customdata[2]}<br>%{customdata[1]}<extra></extra>",
        )
    for r in enough:
        both = sum(q["card"] == r["card"] for q in enough) > 1
        fig.add_annotation(
            x=r["corr"],
            y=r["sharpe"],
            text=r["card"][5:] + (f" {r['form']}" if both else ""),
            showarrow=False,
            yshift=12,
            xanchor="right" if r["corr"] < 0 else "center",
            font=dict(size=11, color="#07566f"),
        )
    pts = [
        ("paper", "070 纸面", -9, 0, "right"),
        ("replay", "070 回放", 0, -15, "center"),
        ("ls", "070 多空", 0, -15, "center"),
    ]
    fig.add_scatter(
        x=[a[k]["corr"] for k, *_ in pts],
        y=[a[k]["sharpe"] for k, *_ in pts],
        text=[n for _, n, *_ in pts],
        name="070 的三个点（另算）",
        mode="markers",
        marker=dict(
            color=ORANGE, size=11, symbol="diamond", line=dict(width=1, color="#fff")
        ),
        hovertemplate="%{text}<br>自己的夏普 %{y:.2f}<br>和底仓相关 %{x:.2f}<br>2005-10 到 2025-02<extra></extra>",
    )
    for k, n, dx, dy, side in pts:
        fig.add_annotation(
            x=a[k]["corr"],
            y=a[k]["sharpe"],
            text=n,
            showarrow=False,
            xshift=dx,
            yshift=dy,
            xanchor=side,
            bgcolor="rgba(255,255,255,0.85)",
            borderpad=1,
            font=dict(size=11, color="#a8420f"),
        )
    fig.update_xaxes(
        title_text="和底仓的相关性",
        range=[-0.42, 0.92],
        zeroline=True,
        zerolinecolor="#d0d7de",
    )
    fig.update_yaxes(title_text="自己的夏普", zeroline=True, zerolinecolor="#d0d7de")
    b = N["best"]
    left = N["count"] - len(N["books"])
    over = [r for r in N["books"] if r["sharpe"] > r["corr"] * r["pool"]]
    like = sum(r["corr_spy"] > 0.4 for r in over)
    own = sum(r["corr_spy"] > 0.4 and group(r) == "own" for r in over)
    strong = [r for r in enough if r["t"] >= 2]
    assert len(strong) == N["t2"] and N["t2_with_spy"] == 0
    top = next(
        r for r in N["books"] if (r["card"], r["form"]) == (b["card"], b["form"])
    )
    assert b["card"] == "IDEA-051" and b["form"] == "多空" and top not in enough
    long051 = next(r for r in enough if r["card"] == "IDEA-051")
    failed = sum(r["verdict"] == "FAIL" for r in enough)
    m = K["over_m020"]
    return (
        h2("新成员要多好才够")
        + p(
            "一个新策略不必比底仓好，只要够不一样。最低的要求是：<b>自己的夏普，高过“和底仓的相关性 × 底仓的夏普”。</b>"
            f"底仓是 {nu(N['pool'])}，相关 0.3 的策略自己要有 {nu(0.3 * N['pool'])}。但刚过这条线，好处小到量不出来；"
            "想让整体夏普高 0.05，要求就高得多。"
        )
        + chart(
            f"{N['count']} 个组合里，{N['above_own_line']} 个高过最低线，{N['above_lift_line']} 个高过够用线",
            fig,
            "每个点是一个存下来的组合，越靠左越不像底仓，越靠上自己越赚。点一下看名字和年份（多数是 2005 或 2006 到 2025 年）；高过够用线的标了卡号。"
            f"一共读了 {N['count']} 个，来自 {N['cards']} 张卡，画出 {len(N['books'])} 个；另外 {left} 个拿 VIX 当输入，只计数不画。070 的三个点另算，不在 {N['count']} 个里。"
            "数的时候，每个组合按它自己的月份和底仓比；图上的线用 233 个月的 0.59，所以自己数点会差一个。",
            f"高过最低线的不等于有用：画出来的 {len(over)} 个里，{like} 个和标普 500 的相关超过 0.4（{like - own} 个浅色方块，另 {own} 个是底仓自己那张卡的空心圆），拿的多半是股票。"
            f"高过够用线的 {len(enough)} 个，在下面的表里一个一个扣掉重复的部分。",
            470,
        )
        + table(
            f"高过够用线的 {len(enough)} 个：扣掉底仓和标普 500 以后，还剩多少",
            ["组合", "自己的夏普", "和底仓相关", "和标普相关", "扣掉底仓，t 值", "再扣标普，t 值"],
            [
                [
                    f"{r['card'][5:]} {r['what']}（{r['form']}）",
                    nu(r["sharpe"]),
                    nu(r["corr"]),
                    nu(r["corr_spy"]),
                    nu(r["t"], 1),
                    nu(r["t_spy"], 1),
                ]
                for r in sorted(enough, key=lambda r: -r["t_spy"])
            ],
        )
        + read(
            "t 值是剩下的平均收益除以它的误差，2 以上算明显。“带开关”是条件不好时离场。年份：2005-09 或 2006-05 起，到 2025 年。",
            f"只扣掉底仓，有 {len(strong)} 个在 2 以上；再扣掉标普 500，没有一个还在 2 以上。"
            f"{N['count']} 个里 t 值最高的是美元趋势（{b['card'][5:]}）多空，也只有 {nu(b['t'], 1)}；它自己的夏普是 {nu(top['sharpe'])}，不到够用线，所以不在表里。"
            f"这 {len(enough)} 个里有 {failed} 个自己的检验不达标。",
        )
        + p(
            "<b>2026-12-27 更正：</b>017 只做多那本账记错了：两只公司债基金分数一样时，旧账两只都没买，258 次调仓里有 155 次空着。各买一半以后，"
            "这一页用到它的地方（图 4、表 4、第 5 节的 37 本账）都重新算过。表 4 这一行原来是夏普 0.74，和底仓相关 0.22，和标普相关 0.48，"
            "扣掉底仓 t 2.6，再扣标普 t 1.8。它还在够用线以上。"
        )
        + p(
            "<b>同一天也更正了 051 的两本账：</b>美联储每周一才公布上一周的美元指数，旧账当成第二天就知道，看早了几天。按公布的日子重做以后，"
            f"多空那本的夏普从 0.30 变成 {nu(top['sharpe'])}，再扣标普的 t 从 2.9 变成 {nu(top['t_spy'], 1)}，掉到了够用线以下；"
            f"只做多那本的夏普从 0.61 变成 {nu(long051['sharpe'])}，扣掉底仓的 t 从 2.3 变成 {nu(long051['t'], 1)}，再扣标普的 t 从 1.5 变成 {nu(long051['t_spy'], 1)}。"
            "这一页以前写过“还有一个明显，就是美元趋势”，这句话不对，现在一个都没有。其余的结论没有变。"
        )
        + table(
            "给新成员四分之一的风险，想让整体夏普高 0.05，它自己要多好（公式算出，底仓夏普 0.59）",
            ["和底仓的相关性", "最低线", "够用线"],
            [
                [nu(r, 1), nu(r * N["pool"]), nu(N["lift_at"][str(r)])]
                for r in (0.0, 0.2, 0.5)
            ],
        )
        + p(
            "070 对不减仓的底仓（M-020，跌了也不减）更像一个合格的新成员，但也不稳："
            f"在同一段月份里（{m['first']} 到 {m['last']}，{m['months']} 个月），070 纸面 {nu(m['own'])}，M-020 {nu(m['held'])}，相关 {nu(m['corr'])}。"
            f"相关性只要低于 {nu(m['most'])} 就过最低线；如果 070 将来的夏普只有纸面的一半，就要低于 {nu(m['most_halved'])}，实际的 {nu(m['corr'])} 过不了。"
        )
    )


def sec_optimizers() -> str:
    _s = OPT["sets"]
    edges = np.arange(-4.5, 3.01, 0.5)
    late = [r["t"] for r in comparisons() if r["set"] == "b"]
    rest = [r["t"] for r in comparisons() if r["set"] != "b"]
    assert edges[0] < T.min() and T.max() < edges[-1], (T.min(), T.max())
    fig = go.Figure()
    for v, name, color in ((rest, "其他四组成员", BLUE), (late, f"{BIG}，多数检验不达标", GREY)):
        n, _ = np.histogram(v, edges)
        fig.add_bar(
            x=edges[:-1] + 0.25,
            y=n,
            name=name,
            marker=dict(color=color),
            width=0.46,
            customdata=[f"{nu(e, 1)} 到 {nu(e + 0.5, 1)}" for e in edges[:-1]],
            hovertemplate=name + "<br>t 值 %{customdata}<br>%{y} 次<extra></extra>",
        )
    fig.update_layout(barmode="stack")
    for v, text, side in ((-2, "明显更差", "right"), (2, "明显更好", "left")):
        fig.add_vline(x=v, line=dict(color=INK, width=1, dash="dot"))
        fig.add_annotation(
            x=v,
            y=1,
            yref="paper",
            text=text,
            showarrow=False,
            xanchor=side,
            yanchor="top",
        )
    fig.update_xaxes(title_text="和“同样波动”比，差多少个误差（t 值）", dtick=1)
    fig.update_yaxes(title_text="比较次数")
    groups = [
        [
            "070 两种＋两本底仓",
            4,
            f"{_s['a']['first']} 到 {_s['a']['last']}",
            _s["a"]["months"],
            "070 只做多、070 多空、底仓（M-010）、不减仓的底仓（M-020）",
        ],
        [
            "同上，去掉 070 多空",
            3,
            f"{_s['a3']['first']} 到 {_s['a3']['last']}",
            _s["a3"]["months"],
            "全部只做多",
        ],
        [
            "底仓里的五类资产",
            5,
            f"{_s['c']['first']} 到 {_s['c']['last']}",
            _s["c"]["months"],
            "股票、利率、通胀、信用、商品",
        ],
        [
            "大组里每张卡只取一个",
            f"{_s['b1']['fewest']} 到 {_s['b1']['most']}",
            f"{_s['b1']['first']} 到 {_s['b1']['last']}",
            _s["b1"]["months"],
            "不要多空那一本",
        ],
        [
            BIG,
            f"{_s['b']['fewest']} 到 {_s['b']['most']}",
            f"{_s['b']['first']} 到 {_s['b']['last']}",
            _s["b"]["months"],
            "20 张卡各取一个信号，做多和多空各一本（带开关的只有一本），加两本底仓；存满三年才加入。多数检验不达标，只看方法",
        ],
    ]
    first, second, third = [], [], []
    for m, name, what in METHODS:
        a, i = one(set="a", method=m), one(set="a", method=m, sample="in")
        first.append(
            [
                name,
                nu(a["sharpe"]),
                nu(i["sharpe"]),
                pc(a["dd"]),
                pc(a["bad"]),
                what,
            ]
        )
        mine = [r for r in comparisons() if r["method"] == m]
        lost = [r for r in mine if r["t"] < -2]
        second.append(
            [
                name + ("（整体再调到 10%）" if m == "EV" else ""),
                len(mine),
                sum(r["t"] > 2 for r in mine),
                len(lost),
                sum(r["set"] == "b" for r in lost),
            ]
        )
        if m != "EV":
            third.append(
                [name]
                + [
                    f"{nu(100 * one(set=s, method=m)['diff'], 1, True)}（{nu(one(set=s, method=m)['t'], 1)}）"
                    for s in ("a", "a3", "c", "b1", "b")
                ]
            )
    L = OPT["from_2011"]
    in_b = sum(r["set"] == "b" for r in LOW)
    second.append(["合计", len(T), int((T > 2).sum()), len(LOW), in_b])
    looks_at_corr = sum(
        r["t"] < -2 and r["method"] in ("ERC", "MINV", "MAXD", "HRP", "HRPu")
        for r in OTHERS
    )
    mv = [r for r in comparisons() if r["method"] == "MV"]
    return (
        h2("用优化器定权重，赢不了“同样波动”")
        + p(
            "优化器就是用过去的波动、相关性或收益，算出“最好”的权重。这里每到月末，八种分法都只看当天以前 1、3 或 5 年的数据，"
            "从下个月开始赚钱，每次调仓扣万分之五。在五组成员上比，标尺是同一设置下的“同样波动”。"
            "下面每个结果，最后都放到同样的 10% 波动再比，已扣掉现金利息。"
        )
        + table("比较用的五组成员", ["成员", "几个", "哪几年", "月数", "说明"], groups, num=False)
        + p(
            f"“大组”和第 4 节的 {N['count']} 个不是同一批：第 4 节不算底仓和 070，但同一张卡的几个信号都算；大组每张卡只取一个信号，另外加进了两本底仓、070 和一种配置办法，其中 4 个拿 VIX 当输入。"
        )
        + chart(
            f"{len(T)} 次比较，明显更差的 {len(LOW)} 次，明显更好的 {int((T > 2).sum())} 次",
            fig,
            "横轴是优化器减去“同样波动”，除以这个差的误差。0 是一样，两条虚线外面算明显。"
            f"{len(T)} 次 = 五组成员 × 八种分法的不同设置（回看 1、3、5 年，每月或每季调，每次调仓时要不要按估计把整体也调到 10% 波动）。"
            f"其中 {len(T) - len(OTHERS)} 次是“同样波动”自己调和不调的比，另外七种分法是 {len(OTHERS)} 次。",
            f"大多数落在两条虚线中间：换分法，多半分不出差别。更差的 {len(LOW)} 次里，{in_b} 次来自大组，"
            "其中多数卡的检验不达标，所以它说的是方法会怎么失手，不是策略好坏。"
            f"更好的 {int((T > 2).sum())} 次，如果全凭运气，{len(T)} 次里也该有十来次。",
            400,
        )
        + table(
            f"070 两种加两本底仓：真能用的结果，和事后看的结果（{_s['a']['first']} 到 {_s['a']['last']}，每月调，回看三年）",
            [
                "分法",
                "夏普（只用过去）",
                "夏普（事后看）",
                "最大回撤（月末）",
                "标普最差的一成月份，平均每月",
                "做法",
            ],
            first,
            num=False,
        )
        + read(
            "“事后看”是用那个月所在的三年（包括以后的月份）来定权重，真做不到，只用来量一量数字有多会骗人。回撤和最差月份是“只用过去”的结果。",
            f"除了最后一种，别的都在 {nu(min(one(set='a', method=m)['sharpe'] for m, _, _ in METHODS[:-1]))} 到 "
            f"{nu(max(one(set='a', method=m)['sharpe'] for m, _, _ in METHODS[:-1]))} 之间，选哪个都差不多。"
            f"按过去收益优化，事后是最好的（{nu(one(set='a', method='MV', sample='in')['sharpe'])}），真用起来是最差的（{nu(one(set='a', method='MV')['sharpe'])}）。"
            "只有它去追收益，所以只有它事后看会虚高这么多；别的分法不追求夏普，事后看不一定更好。",
        )
        + table(
            "八种分法各比了几次，明显的有几次（五组成员、全部设置）",
            ["分法", "比较次数", "明显更好", "明显更差", "更差的里，来自大组"],
            second,
        )
        + read(
            f"“明显”是 t 值在 2 以上或 −2 以下。合计 {len(T)} 次，去掉第一行就是另外七种分法的 {len(OTHERS)} 次。",
            f"七种分法明显更差的 {OTHERS_LOW} 次里，{looks_at_corr} 次来自看相关性的五种，{OTHERS_LOW - looks_at_corr} 次来自“同样的钱”。"
            f"按过去收益优化的那种反而一次都没有明显更差（{len(mv)} 次里 {sum(r['t'] > 2 for r in mv)} 次明显更好，平均每年 {nu(100 * np.mean([r['diff'] for r in mv]), 1, True)} 个百分点）："
            "它的毛病是事后看太漂亮，不是一定会输。",
        )
        + table(
            "每种分法比“同样波动”每年多赚多少个百分点（括号里是 t 值；每月调，回看三年；年份见表 6）",
            ["分法", "070 两种＋两本底仓", "同左，去掉 070 多空", "五类资产", "每张卡一个", BIG],
            third,
        )
        + p(
            f"“同样的风险贡献”在大组上每年少 {nu(-100 * one(set='b', method='ERC')['diff'], 1)} 个百分点，不过主要是早年的事："
            f"从 2011 年起是少 {nu(-100 * L['ERC']['diff'], 1)} 个百分点（t 值 {nu(L['ERC']['t'], 1)}），已经不明显。"
            f"“波动最小”从 2011 年起仍然少 {nu(-100 * L['MINV']['diff'], 1)} 个百分点（t 值 {nu(L['MINV']['t'], 1)}）。"
        )
    )


def sec_why() -> str:
    q = OPT["persistence"]
    fig = go.Figure()
    names = [("sharpe", "谁赚得多（夏普）"), ("correlation", "谁和谁同涨同跌"), ("volatility", "谁波动大")]
    for i, (k, n) in enumerate(names):
        fig.add_scatter(
            x=q[k]["starts"],
            y=[n] * len(q[k]["starts"]),
            name="从某一个月开始切",
            mode="markers",
            showlegend=i == 0,
            marker=dict(color=GREY, size=9, symbol="circle-open", line=dict(width=1.2)),
            hovertemplate=n + "<br>换一个起始月 %{x:.2f}<extra></extra>",
        )
        fig.add_scatter(
            x=[q[k]["mean"]],
            y=[n],
            name=f"{len(q[k]['starts'])} 个起始月的平均",
            mode="markers+text",
            showlegend=i == 0,
            text=[nu(q[k]["mean"])],
            textposition="top center",
            marker=dict(color=BLUE, size=13),
            hovertemplate=n + "<br>平均 %{x:.2f}<extra></extra>",
        )
    fig.update_xaxes(
        title_text="前三年和后三年的排名相关", range=[-0.05, 1.05], zerolinecolor="#8c959f"
    )
    fig.update_yaxes(range=[-0.5, 2.6])
    g = R["true_gap"]
    return (
        h2("过去的收益说不准以后")
        + chart(
            "波动记得住，收益留下得很少",
            fig,
            f"把 {q['first']} 到 {q['last']} 切成一段段三年，前后相邻的两段比一次，一共 {q['fewest']} 到 {q['most']} 次，看前三年的名次到后三年还在不在：1 是次序完全不变，0 是没有关系。"
            f"从哪个月开始切是随意的，所以 {len(q['sharpe']['starts'])} 个起始月都算了一遍：每个灰圈是一个起始月的平均，蓝点是它们的平均。灰圈之间用的月份大多重叠，不是独立的证据。成员是大组里当时已有的。",
            f"波动的名次留得住（{nu(q['volatility']['mean'])}）；同涨同跌的关系留下一半多（{nu(q['correlation']['mean'])}）；"
            f"赚钱多少的名次留下得很少（平均 {nu(q['sharpe']['mean'])}，起始月不同，在 {nu(q['sharpe']['low'])} 到 {nu(q['sharpe']['high'])} 之间）。"
            f"所以波动可以拿来定权重，相关性要打折扣。用到过去收益的，事后看最漂亮、真用时缩水最多；好坏随成员变：五组里{MV_UP}组比“同样波动”好，{MV_DOWN}组差，都不明显（表 9）。",
            300,
        )
        + p(
            "用公式也能看出来：两个策略相关 "
            f"{nu(g['rho'], 1)}、各有 {g['years']} 年记录，量出来的夏普之差本身就有 {nu(g['se'])} 的误差。"
            f"两者真实的夏普要差 {nu(g['gap'])} 以上，按量出来的夏普分权重才比平分好（公式直接算，平均夏普取 {nu(g['mean'], 1)}）。手上的策略很难差这么多还看得准。"
        )
    )


def sec_papers() -> str:
    def link(url, name):
        return f"<a href='{url}'>{name}</a>"

    rows = [
        [
            link("https://arxiv.org/abs/1807.09864", "Benhamou、Guez 2018"),
            "新成员的夏普要高过“相关性 × 组合的夏普”，才值得放进来",
            "第 4 节的最低线。它只说要不要，没说好处有多大",
        ],
        [
            link("https://arxiv.org/abs/2105.01380", "Falck、Rej、Thesmar 2021"),
            "72 个发表过的美股因子，发表以后的夏普中位数只剩原来的 0.55",
            "回测的夏普先打对折，再拿去和要求比",
        ],
        [
            link(
                "https://www.cxoadvisory.com/big-ideas/live-performance-of-alternative-beta-products/",
                "Suhonen、Lennkh、Perez 2017（摘要页）",
            ),
            "215 个银行策略，夏普中位数回测 1.20，实盘 0.31",
            "同一个方向，打折更狠",
        ],
        [
            link(
                "https://people.duke.edu/~charvey/Teaching/BA453_2006/Chopra_The_effect_of_1993.pdf",
                "Chopra、Ziemba 1993",
            ),
            "收益估错的代价，约是波动估错的 11 倍（倍数随愿意冒的险变，保守时是 3 倍）",
            "和图 6 一致：最要紧的一项最估不准",
        ],
        [
            link(
                "https://www.econ.uzh.ch/dam/jcr:ee86799b-f478-4495-b6c5-9e3ee0b07a51/rfs_2017.pdf",
                "Ledoit、Wolf 2017",
            ),
            "30 只股票，改进相关性的估法只把波动从 14.21% 降到 14.08%",
            "成员只有两三个时，换估法没有意义",
        ],
        [
            link("https://guofuzhou.github.io/TZ_JFE_10.pdf", "Tu、Zhou 2011（反例）"),
            "3 个因子、20 年数据时，优化胜过平分（折算成每年 12.08% 对 3.46%）",
            "七组数据里只有这一组成立，另外六组直接优化都是负的",
        ],
    ]
    return h2("别人的研究怎么说") + table(
        "六篇文章，各取一个数", ["文章", "它的发现", "对我们的意思"], rows, num=False
    )


def sec_checked() -> str:
    e, c = K["equal"], K["chosen"]
    L = OPT["from_2011"]["ERC"]

    d, y36, whole = K["daily_dd"], B["past36"], B["alone"]["M-010"]
    share = "整股回放（10 万美元）"
    base = [
        [
            f"<b>第 1 节，图 1</b>（{FULL}）",
            share,
            "按月",
            "整段的波动",
            f"<b>{nu(whole['sharpe'])}</b>",
            f"{pc(whole['dd'])}（月末）",
        ],
        [
            "第 2 节，图 2（同样的月份）",
            share,
            "按天",
            "整段的波动",
            nu(B["days"]["M-010"]["sharpe"]),
            f"{pc(B['days']['M-010']['dd'])}（每天）",
        ],
        [
            f"第 1 节最后一段（{y36['first']} 到 {y36['last']}，{y36['months']} 个月）",
            share,
            "按月",
            "前 36 个月的波动",
            nu(y36["paper"][0]),
            f"{pc(y36['dd'])}（月末）",
        ],
        [
            f"第 3 节（{LATE}）",
            "纸面",
            "按月",
            "以前全部历史的波动",
            nu(d["monthly_sharpe"]),
            f"{pc(d['monthly'])}（月末）",
        ],
        [
            "<b>同上，每天看</b>",
            "纸面",
            "按天",
            "以前全部历史的波动",
            nu(d["sharpe"]),
            f"<b>{pc(d['dd'])}</b>（每天）；只看月末 {pc(d['month_end'])}",
        ],
    ]
    ways = [
        [
            name,
            *(
                f"{nu(e[way][k]['sharpe'])}（{pc(e[way][k]['dd'])}）"
                for k in ("M-010", "paper", "ls", "both")
            ),
        ]
        for way, name in (
            ("all past", "以前全部历史"),
            ("3 years", "过去三年"),
            ("1 year", "过去一年"),
            ("fixed", "事后固定"),
        )
    ]
    assert max(abs(e[w][k]["t"]) for w in e for k in ("paper", "ls", "both")) < 2
    higher = {
        w: [
            k
            for k in ("paper", "ls", "both")
            if e[w][k]["sharpe"] > e[w]["M-010"]["sharpe"]
        ]
        for w in e
    }
    assert higher == {
        "all past": [],
        "3 years": ["ls", "both"],
        "1 year": ["paper", "ls", "both"],
        "fixed": [],
    }
    rows = [
        [
            "平分风险加 070，没有一种比底仓好",
            "只有用以前全部历史或事后固定的波动定大小时成立；只看三年或一年时不成立（表 12）",
            LATE,
        ],
        [
            "底仓在 10% 回撤下每年能赚 3.3%",
            f"太乐观：这是只看月末算的。同一本组合月末看最深 {pc(d['month_end'])}，每天看是 {pc(d['dd'])}",
            LATE,
        ],
        [
            "“同样的风险贡献”明显更差",
            f"主要是早年：全程 t 值 {nu(one(set='b', method='ERC')['t'], 1)}，2011 年起 {nu(L['t'], 1)}",
            f"{OPT['sets']['b']['first']} 到 {OPT['sets']['b']['last']}",
        ],
        [
            "070 能进不减仓的底仓（M-020）",
            f"原来两边的年份不同。换成同样的月份，相关性要低于 {nu(K['over_m020']['most'])}；070 打对折后要低于 {nu(K['over_m020']['most_halved'])}，实际 {nu(K['over_m020']['corr'])}",
            f"{K['over_m020']['first']} 到 {K['over_m020']['last']}",
        ],
        [
            "加标普 500 的结果最强，第一遍漏写了",
            f"每年一月用以前的数据选份额，夏普 {nu(c['all past']['sharpe'])}，底仓 {nu(c['all past']['alone'])}（t 值 {nu(c['all past']['t'], 1)}）。"
            "说明底仓里股票风险少，这些年美股又特别好；不是加它的建议",
            "2010-01 到 2025-09",
        ],
        [
            f"{N['count']} 个别的组合",
            f"其中 {N['own_card']} 个就是底仓自己那张卡的，不算外人",
            "多数 2005-09 到 2025-02",
        ],
        ["文献里的反例（Tu、Zhou）", "只在七组数据中的一组成立", "见第 7 节"],
    ]
    t = R["tried"]
    return (
        h2("底仓的数字为什么有好几个，一共试了多少")
        + table(
            "同一本底仓，序列和算法不同，数字就不同（都放到 10% 波动，已扣掉现金利息）",
            ["用在哪里", "序列", "收益按什么算", "放大缩小用什么", "夏普", "最大回撤"],
            base,
            num=False,
        )
        + p(
            f"只记两个就够：<b>夏普 {nu(whole['sharpe'])}</b>，是这一页比较用的；<b>回撤 {pc(d['dd'])}</b>，最接近真拿着它时会碰到的。"
            "按天和按月量出来的波动不一样大，放到 10% 的倍数也就不同，所以两种回撤不能直接相减。"
        )
        + table(
            f"平分风险加 070：定大小的办法一换，次序就变（夏普，括号里是月末看的最大回撤；{LATE}）",
            ["定大小用的波动", "底仓", "加 070 只做多", "加 070 多空", "两个都加"],
            ways,
        )
        + p(
            "用以前全部历史或事后固定的波动，加了 070 的都不比底仓高；只看过去三年，加多空和两个都加比底仓高；只看过去一年，三种都比底仓高。没有一个差别是明显的，所以不能拿其中好看的一行当结论。"
        )
        + "<details><summary>第一遍算错或漏掉的几处</summary>"
        + p("这一页的题目同一天算过两遍，第二遍用另一份独立写的代码。上面的正文用的已经是改好的数；这里列出改了什么。", "small")
        + table("第一遍的说法，和核对以后的说法", ["原来的说法", "核对以后", "哪几年"], rows, num=False)
        + "</details>"
        + p(
            f"<b>一共试了多少：</b>{t['combinations']} 种组合（成员、份额、定大小的办法），{t['optimizers']:,} 种优化器设置（含事后看的），"
            f"另有约 {t['checker']} 种是核对时的重算，几乎都是重复。页面只画了其中一小部分。"
            "<b>试了这么多，最好的那几个一定有运气的成分，</b>所以这里只拿它们说明方法，不拿来挑策略。"
        )
        + p(
            "<b>没有放进来的：</b>用交易所数据算出来的几张卡和它们的组合，因为数据许可不允许公开，图、表和计数里都没有。"
            "另有一张卡因为数据的读取限制，只留在组合总数里，不画也不列。"
        )
    )


def sec_unknown() -> str:
    return (
        h2("还不知道的")
        + "<ul><li>这些组合大多只有二十年记录，还都在同一段美股牛市里。两个夏普差 0.1 或 0.2，在这么短的时间里多半分不出来。"
        f"有一个例外：2010 年以后，加标普 500（份额每年一月只用以前的数据选，在 0 到一半之间）比底仓单独高 {nu(K['chosen']['all past']['sharpe'] - K['chosen']['all past']['alone'])}（t 值 {nu(K['chosen']['all past']['t'], 1)}），靠的是那些年美股特别好。</li>"
        "<li>070 的整股回放只做了 5 万美元起步这一种。本金更大时，每笔最低佣金的影响应该会小一些，小多少没有算。</li>"
        "<li>这里没有新的检验，也没有动任何卡片的结论。把存下来的收益混在一起看，只能帮着决定下一步找什么。</li></ul>"
    )


def researchers() -> str:
    return (
        "<details><summary>给研究者：数据、算法和文件</summary>"
        "<p class='small'>底仓的 233 个月用 <code>data/backtest_runs/d8cba4eb</code> 的整股回放日收益（10 万美元起步，到 2025-03-25），"
        "229 个月、第 4 节的 45 个组合和第 5 节用底仓研究的纸面日收益，到 2025-09-30（<code>knowledge/studies/2026-12-12_base_book_components</code>）。"
        "070 用 <code>momentum_after_gain_xs_idea070@5841d4e5</code> 的 <code>portfolio_top_25</code>（纸面，M-226）、"
        "<code>native_returns_top_25</code>（整股回放）和 <code>portfolio_signal</code>（多空，M-222）。现金是 3 个月国库券利率（DTB3）。"
        "月收益由日收益连乘；夏普 = 月均超额 ÷ 标准差 × √12。</p>"
        "<p class='small'>070 纸面和筛选存下来的组合，扣的现金利息只有国库券利率的约七成（利率除以 360，只算交易日）；"
        "按全额扣，070 纸面的夏普是 0.22，不是 0.24，加一成后的整体是 0.592，结论不变。</p>"
        "<p class='small'>两个夏普之差的 t 值按 Ledoit、Wolf（2008）的办法，允许相邻月份有关；优化器的 t 值是月度差的均值除以 Newey-West 误差（6 个月）。"
        "协方差用 Ledoit-Wolf 收缩；按收益优化的一种先用 Bayes-Stein 把过去的夏普拉向平均，权重不为负。“最分散”和“只求在同样波动下波动最低”是同一个解，不重复计数。</p>"
        "<p class='small'>重做：<code>study.py</code> 算数，写 <code>results.json</code>；<code>optimizers.py</code> 是八种分法；"
        "<code>build_page.py</code> 画这一页；<code>eda.ipynb</code> 可以换成员和份额。</p></details>"
    )


def build() -> Path:
    body = [
        sec_beside(),
        sec_growth(),
        sec_what_070_is(),
        sec_needed(),
        sec_optimizers(),
        sec_why(),
        sec_papers(),
        sec_checked(),
        sec_unknown(),
        researchers(),
    ]
    toc = (
        "<p class='toc'>"
        + "".join(f"<a href='#s{n}'>{n} {t}</a>" for n, t in _toc)
        + "</p>"
    )
    page = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>组合和优化器 · 参考资料</title><link rel='icon' href=\"{favicon('note')}\">"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<header><p>参考资料 · 只把存下来的收益混在一起看，没有检验新策略</p><h1>第二个策略值不值得加，权重要不要用优化器</h1>"
        "<p>底仓 M-010、070 号卡和另外约二十张卡 · 2005 年 9 月到 2025 年 9 月（优化器从 2004 年起，图 6 从 2001 年起） · 做于 2026-12-23</p></header>"
        "<p class='small'><b>2026-12-24 更正：</b>096 号卡那本账（把底仓拆成几块）存下来时已经扣过现金利息，算的时候又扣了一次，"
        "它 2010 到 2021 年的夏普被算成 0.45，应是 0.66。改掉以后，只有含它的两组（37 本账、一张卡一本）的数动了一点，"
        "主要结论不变：430 次里明显更好 6 次、明显更差 50 次。过去赚钱多少的排名相关，最高值从 0.40 变成 0.39。（这是当天的数，12 月 27 日又改了 017 和 051 的账，见第 4 节。）</p>"
        + conclusion()
        + toc
        + "".join(body)
        + FIT_LEGENDS
        + TABLES
        + "</body></html>"
    )
    OUT.write_text(page + "\n")
    return OUT


if __name__ == "__main__":
    out = build()
    print(
        out.name,
        f"{out.stat().st_size / 1024:.0f} KB,",
        _fig[0],
        "charts,",
        _tab[0],
        "tables",
    )
