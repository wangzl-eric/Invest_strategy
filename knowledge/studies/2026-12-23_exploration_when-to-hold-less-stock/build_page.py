"""The Chinese exploration page "美股：什么时候少拿一点" (G279, 2026-12-23) from ``results/*.json``; nothing is computed here.

Numbers of the finished tests in the card sections are typed from the cards in ``knowledge/reports/IDEAS.md`` (as recorded).

Run: PYTHONPATH=. python knowledge/studies/2026-12-23_exploration_when-to-hold-less-stock/build_page.py
"""

from __future__ import annotations

import json
from pathlib import Path

import plotly.graph_objects as go

from knowledge.shared import page_look as look
from knowledge.shared.book_chart import plotly_script

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-23_美股什么时候少拿一点_数据探索.html"
INK, TEAL = look.INK, look.LOOKS["explore"].sign
PURPLE, PINK = look.LOOKS["screen"].ground, look.LOOKS["event"].sign
BROWN, GREY = look.LOOKS["data"].sign, look.LOOKS["unknown"].ground
SLATE = look.LOOKS["review"].sign
CONFIG = {
    "displaylogo": False,
    "displayModeBar": False,
    "plotlyServerURL": "",
    "responsive": True,
}
_fig, _tab, _toc = [0], [0], []

CSS = f"""
body{{background:#fff;font-family:{look.FONT};color:{INK};margin:0 auto;max-width:920px;padding:12px 14px 60px;line-height:1.7;font-size:15px}}
h1{{font-size:24px;line-height:1.35;margin:10px 0 4px}}h2{{font-size:19px;border-bottom:2px solid {look.LOOKS["explore"].ground};padding-bottom:4px;margin-top:40px}}
h3{{font-size:16px;margin:22px 0 4px}}.sub,.small{{color:#52606d;font-size:13px}}
.box{{border-left:5px solid {TEAL};background:{look.LOOKS["explore"].ground};padding:8px 16px;border-radius:4px}}.box li{{margin:7px 0}}
.wide{{overflow-x:auto;max-width:100%}}table{{border-collapse:collapse;font-size:13px;margin:4px 0}}
th,td{{border-bottom:1px solid #d5dde5;padding:5px 8px;vertical-align:top;text-align:left}}th{{background:#f3f7f9}}
.tight td{{white-space:nowrap}}.tight th{{min-width:4.2em}}td.n{{text-align:right;font-variant-numeric:tabular-nums}}
.cap{{font-weight:600;margin:24px 0 4px;font-size:15px}}.how,.means{{font-size:14px;margin:4px 0}}.how{{color:#52606d}}
.toc a{{display:inline-block;margin:2px 12px 2px 0;font-size:14px;color:{look.LINK}}}.plotly-graph-div{{max-width:100%}}
.card p{{margin:4px 0}}
"""


# ----------------------------------------------------------------------------------------------------------- helpers
def load(name: str):
    return json.loads((HERE / "results" / f"{name}.json").read_text())


def pct(x, d=1, sign=False) -> str:
    return f"{x * 100:{'+' if sign else ''}.{d}f}%".replace("-", "−")


def num(x, d=2, sign=False) -> str:
    return f"{x:{'+' if sign else ''}.{d}f}".replace("-", "−")


def h2(title: str) -> str:
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def table(title, head, rows, tight=True, note="") -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    cls = " class='tight'" if tight else ""
    tail = f"<p class='small'>{note}</p>" if note else ""
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table{cls}>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>{tail}"
    )


def chart(title, fig, how, means, height, legend=True, top=14) -> str:
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family=look.FONT, size=12, color=INK),
        margin=dict(l=8, r=12, t=max(top, 48) if legend else top, b=34),
        height=height,
        showlegend=legend,
        hovermode="closest",
        legend=dict(orientation="h", x=0, yref="container", y=0.995, yanchor="top"),
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(full_html=False, include_plotlyjs=False, config=CONFIG)
    return (
        f"<p class='cap'>图 {_fig[0]}　{title}</p>{div}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


FIT_LEGENDS = """<script>
function fitLegends() {
  document.querySelectorAll('.js-plotly-plot').forEach(function (g) {
    var legend = g.querySelector('.legend');
    if (!legend) return;
    var need = Math.ceil(legend.getBoundingClientRect().bottom - g.getBoundingClientRect().top) + 8;
    var top = g._fullLayout.margin.t;
    if (need <= top) return;
    var tall = g._fullLayout.height + need - top;
    g.style.height = g.parentElement.style.height = tall + 'px';
    Plotly.relayout(g, {'margin.t': need, height: tall});
  });
}
window.addEventListener('load', function () { setTimeout(fitLegends, 100); });
window.addEventListener('resize', function () { setTimeout(fitLegends, 400); });
</script>"""


# ---------------------------------------------------------------------------------------------------------- sections
def conclusion(R) -> str:
    t, a = R["timing"]["summary"], R["agreement"]
    b = R["books"]["cond_trend_gate_equity_rp"]
    h = R["held"]["recorded"]["cond_trend_gate_equity_rp"]
    sw = {r["key"]: r for r in R["switches"]["rows"]}
    day, ief = R["shape"]["day"], R["relations"]["IEF"]
    return (
        "<div class='box'><b>先看结论</b><ol>"
        f"<li><b>这些开关都是跌了以后才亮。</b>1993 年以来标普 500 有 14 次一成以上的下跌。最快的“恐慌突然升高”，"
        f"中位数在高点后 {t['spike']['median_sessions']:.0f} 个交易日亮，那时已经跌了 {pct(abs(t['spike']['median_lost']))}；"
        f"“趋势向下”亮的时候已经跌了 {pct(abs(t['trend']['median_lost']))}，还有 "
        f"{t['trend']['readable'] - t['trend']['came_on']} 次从头到尾没亮。对这些卡片来说：它们躲不开下跌的开头。</li>"
        f"<li><b>趋势规则在坏月份少亏，但总账没有变好。</b>拿五只股票基金测，用了它，股票平均从 {pct(h['without'], 0)} 降到 "
        f"{pct(h['with'], 0)}，波动当然也小。把两边都调到一年 10% 的波动，平均拿的股票就差不多了（{pct(b['ungated']['stock_same_vol'], 0)} 对 "
        f"{pct(b['gated']['stock_same_vol'], 0)}）。差别在股市最差的十分之一月份：用了它只拿 {pct(b['gated']['stock_same_vol_worst'], 0)}，"
        f"不用拿 {pct(b['ungated']['stock_same_vol_worst'], 0)}，每月平均亏 {pct(abs(b['gated']['worst_tenth']))} 对 "
        f"{pct(abs(b['ungated']['worst_tenth']))}。可是夏普比率（每承担一份波动，比国库券多赚几份）是 {num(b['gated']['sharpe'])} 对 "
        f"{num(b['ungated']['sharpe'])}，最大回撤 {pct(b['gated']['maxdd'])} 对 {pct(b['ungated']['maxdd'])}，都略差一点。对趋势那张卡来说：它像一份保险，不是多赚钱的办法。</li>"
        f"<li><b>几个开关说的不是同一件事。</b>危险开关有五个：恐慌突然升高、恐慌曲线倒挂、波动很高、趋势向下、已经跌了一成。2007 年底以来，"
        f"至少亮一个的日子占 {pct(a['any'], 0)}，五个一起亮的只有 {a['all']} 天，全在 2008、2020 和 2025 年。"
        "只有“趋势向下”和“已经跌了一成”很像。对这些卡片来说：换一个开关，就换了一套持仓。</li>"
        f"<li><b>只在月末看，会漏掉短的警报。</b>恐慌曲线倒挂过 {sw['term']['on']} 天，散在 {sw['term']['months_touched']} 个月里，"
        f"月末那天还亮着的只有 {sw['term']['month_ends_on']} 次。测“曲线倒挂”的那张卡按月调仓，其实只测到了这几次。</li>"
        f"<li><b>美股的大跌大涨比想象中多，国债不总能接住。</b>一天涨跌超过三倍标准差（约 3.5%）的有 {day['beyond3']} 天，正态分布只该有 "
        f"{day['normal_beyond3']:.0f} 天。股票最差的月份里，七到十年期国债 2020 年以前平均涨 {pct(ief['worst_before']['mean'])}，"
        f"2020 年以后平均跌 {pct(abs(ief['worst_2020s']['mean']))}；不过这个下跌全来自 2022 年，去掉它，剩下 "
        f"{ief['worst_2020s_without_2022']['n']} 个月平均还是涨 {pct(ief['worst_2020s_without_2022']['mean'])}。"
        "对股债那张卡来说：国债失灵，目前只有 2022 年这一次像样的证据。</li></ol></div>"
    )


GAUGE_TEXT = [
    ("趋势向下", "过去一年买标普 500，还不如把钱放在短期国库券里", "IDEA-037", "少拿"),
    ("波动很高", "最近 21 个交易日的波动，比它自己历史上 97.5% 的日子都高", "IDEA-047 的对照", "少拿"),
    ("波动高于长期平均", "最近 63 个交易日的波动，高于它自己过去十年的平均", "IDEA-048", "少拿（按波动连续调）"),
    ("恐慌曲线倒挂", "一个月的恐慌指数比三个月的高出一成以上", "IDEA-047", "少拿"),
    ("恐慌突然升高", "恐慌指数比它过去一年的中位数高出约 22% 以上", "IDEA-052", "<b>多拿</b>"),
    ("已经跌了一成", "离过去一年的最高点跌了 10% 以上", "不属于哪张卡，当尺子", "—"),
    ("股债一起动", "过去半年，股票和长期国债每天的涨跌大体同向（相关大于零）", "IDEA-001", "少拿<b>国债</b>，股票不变"),
    ("涨到一年高位", "价格在过去一年高低点之间，处在最上面一成", "IDEA-040", "少拿"),
    ("触发点挤在一起", "18 只基金离各自趋势信号的触发点，几乎一样近", "IDEA-036", "减半"),
]


def sec_what(R) -> str:
    y = R["example"]["years"]
    rows = [
        [
            k,
            f"{100 * (1 + v['price']):.1f} 美元",
            f"{100 * v['dividends']:.1f} 美元",
            f"<b>{100 * (1 + v['total']):.1f} 美元</b>",
            f"{100 * (1 + v['bills']):.1f} 美元",
        ]
        for k, v in y.items()
    ]
    e = R["example"]["one_day"]
    mark = lambda k: "<b>亮</b>" if e[k] == 1 else "不亮"  # noqa: E731
    ex = [
        ["已经跌了一成", f"离过去一年最高点 {pct(e['below_high'])}", "跌 10% 以上", mark("drawdown")],
        ["趋势向下", f"过去一年标普 500 {pct(e['stock_year'], 1, True)}，国库券 {pct(e['bills_year'], 1, True)}",
         "标普 500 不如国库券", mark("trend")],
        ["波动很高", f"最近 21 天的波动，折成一年 {pct(e['vol21'], 0)}", f"高于 {pct(e['vol21_limit'], 0)}", mark("rv_high")],
        ["恐慌突然升高", "数值有版权，这里只写结果", "比一年中位数高约 22%", mark("spike")],
        ["恐慌曲线倒挂", "同上", "一个月的比三个月的高一成", mark("term")],
    ]  # fmt: skip
    return (
        h2("这是什么东西")
        + "<p><b>美股。</b>这一页的“美股”是标普 500 指数基金（代码 SPY）：买一份，等于按市值买下美国最大的约五百家公司。"
        "养老金、共同基金、保险公司和普通家庭都拿着它。赚的钱有两块：公司的分红，和别人愿意为未来利润付更高的价。"
        "亏钱也有两种：利润真的变差，或者大家突然不愿意冒险、只肯付更低的价。"
        "拿着它的人一年里可能亏掉三四成，所以长期要求比存短债更高的回报，这多出来的部分叫风险溢价。</p>"
        + table(
            "年初放 100 美元，年底剩多少",
            ["年份", "只看价格", "分红（含再投入）", "合计", "放在短期国库券"],
            rows,
            note="2008 和 2022 是两个坏年份，2024 是一个好年份。短期国库券是美国政府三个月期的借条，这里当现金用。",
        )
        + "<p><b>开关。</b>八张卡片问的是同一个问题：什么时候该少拿一点股票。它们各看一样东西。开关“亮”，就按卡片的说法改变持仓。"
        "恐慌指数（VIX）由标普 500 的期权价格倒推，是市场预期未来一个月的波动；同样的算法用在三个月期权上，就是它的三个月版本。</p>"
        + table(
            "九个开关，各看什么",
            ["开关", "什么时候算亮", "来自哪张卡", "亮了以后"],
            [list(r) for r in GAUGE_TEXT],
            tight=False,
            note="为了能放在一起比，前八个都用标普 500 重新算了一遍，门槛在看数据之前写定。最后一个取自当时检验存下来的信号。"
            f"和各张卡存下来的开关对一遍：曲线倒挂有 {pct(R['saved_agreement']['term']['same'], 0)} 的日子一样，波动很高 "
            f"{pct(R['saved_agreement']['rv_high']['same'], 0)}，股债一起动 {pct(R['saved_agreement']['sbcorr']['same'], 0)}，"
            f"趋势向下 {pct(R['saved_agreement']['trend']['same'], 0)}（卡片把几种长短的趋势合在一起看，这里只看一年）。",
        )
        + table(
            "把五个开关算一遍：2020 年 2 月 28 日收盘",
            ["开关", "当天的数字", "门槛", "结果"],
            ex,
            tight=False,
            note="同一天，三个亮、两个不亮。趋势看的是一整年，一年前的价格还低，所以跌了一成多它仍然说“在涨”。" "这就是快开关和慢开关的差别。",
        )
    )


ORDER = [
    "spike", "term", "rv_high", "rv_above", "trend", "drawdown", "near_high", "sbcorr", "crowded",
]  # fmt: skip


def sec_when(R) -> str:
    s = R["switches"]
    rows = {r["key"]: r for r in s["rows"]}
    q = sorted({k for v in s["quarter"].values() for k in v})
    label = [f"{k[:4]} 年第 {k[-1]} 季" for k in q]
    z = [
        [
            None if s["quarter"][k].get(c) is None else 100 * s["quarter"][k][c]
            for c in q
        ]
        for k in ORDER
    ]
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=[int(k[:4]) + (int(k[-1]) - 1) / 4 + 0.125 for k in q],
            y=[rows[k]["name"] for k in ORDER],
            customdata=[label] * len(ORDER),
            colorscale=[[0, "#eef4f7"], [0.5, "#6db3c9"], [1, "#063f52"]],
            zmin=0,
            zmax=100,
            ygap=3,
            colorbar=dict(
                title=dict(text="亮着的日子占比（%）", side="top"),
                orientation="h",
                thickness=10,
                len=0.7,
                x=0,
                xanchor="left",
                y=1.02,
                yanchor="bottom",
            ),
            hovertemplate="%{y}<br>%{customdata}：%{z:.0f}% 的日子亮着<extra></extra>",
        )
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(dtick=5, title="年份（每格一个季度）", showgrid=False)
    body = [
        [
            rows[k]["name"],
            rows[k]["from"][:7],
            pct(rows[k]["share"], 1),
            rows[k]["spells"],
            f"{rows[k]['mean_spell']:.0f} 天",
            f"{rows[k]['month_ends_on']} / {rows[k]['month_ends']}",
            f"{rows[k]['touched_not_at_end']} / {rows[k]['months_touched']}",
        ]
        for k in ORDER
    ]
    return (
        h2("开关什么时候亮")
        + chart(
            "危险的开关集中在 2001–2003、2008、2020 和 2022 年，中间有好几年几乎全灭",
            fig,
            "一行一个开关，一格一个季度。颜色越深，这个季度里亮着的日子越多；空白是还没有数据。",
            f"“趋势向下”一共亮了 {pct(rows['trend']['share'], 0)} 的日子，大部分在三段长熊市里：2001 年 "
            f"{pct(s['year']['trend']['2001'], 0)}、2008 年 {pct(s['year']['trend']['2008'], 0)}、2022 年 "
            f"{pct(s['year']['trend']['2022'], 0)}。“股债一起动”相反：2008 到 2012 年一天没亮，2023 年起 "
            f"{pct(s['year']['sbcorr']['2023'], 0)} 以上的日子亮着。",
            400,
            legend=False,
            top=66,
        )
        + table(
            "每个开关亮多久、多常亮，以及月末看得到多少",
            ["开关", "从何时开始", "亮着的日子", "亮过几次", "每次平均", "月末亮着", "亮过但月末已灭的月份"],
            body,
            note="最后一列的意思：2007 年底以来有 20 个月里曲线倒挂过，其中 15 个月到月末已经恢复，按月调仓的人看不到。" "天指交易日。",
        )
        + "<p><b>月末这一天公平吗？</b>亮着的比例，月末和每月第 5、第 10 个交易日差不多：趋势是 "
        f"{pct(rows['trend']['share_month_end'])}、{pct(rows['trend']['share_5th'])}、{pct(rows['trend']['share_10th'])}；"
        f"恐慌突然升高是 {pct(rows['spike']['share_month_end'])}、{pct(rows['spike']['share_5th'])}、{pct(rows['spike']['share_10th'])}。"
        "所以月末没有偏，只是看得太少：警报越短，漏得越多。</p>"
        f"<p><b>“波动很高”为什么后来很少亮？</b>它的门槛是自己历史的 97.5%。2008 年把门槛从 "
        f"{pct(R['limits']['limit']['2007-12-31'], 0)} 推到了 {pct(R['limits']['limit']['2009-12-31'], 0)}，"
        f"到 2025 年 9 月还是 {pct(R['limits']['limit']['2025-09-30'], 0)}。2022 年那次下跌，波动最高到 "
        f"{pct(R['limits']['top_of_fall']['2022-01'], 0)}，够不着，所以一天没亮。</p>"
    )


STRESS = ["spike", "term", "rv_high", "trend", "drawdown"]


def sec_agree(R) -> str:
    a = R["agreement"]
    name = {r["key"]: r["name"] for r in R["switches"]["rows"]}
    c = {(x["a"], x["b"]): x for x in a["cells"]}
    share = {r["key"]: r["share"] for r in R["switches"]["rows"]}
    z, text = [], []
    for i in STRESS:
        row = [None if i == j else 100 * c[i, j]["b_given_a"] for j in STRESS]
        z.append(row)
        text.append(["—" if v is None else f"{v:.0f}" for v in row])
    z.append([100 * share[j] for j in STRESS])
    text.append([f"{100 * share[j]:.0f}" for j in STRESS])
    short = {
        "spike": "恐慌<br>升高",
        "term": "曲线<br>倒挂",
        "rv_high": "波动<br>很高",
        "trend": "趋势<br>向下",
        "drawdown": "跌了<br>一成",
    }
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=[short[k] for k in STRESS],
            y=[name[k] + " 亮时" for k in STRESS] + ["<b>不管别的，平时</b>"],
            text=text,
            texttemplate="%{text}",
            textfont=dict(size=14, color=INK),
            colorscale=[[0, "#f5f8fa"], [0.5, "#b5dae5"], [1, "#6db9d0"]],
            zmin=0,
            zmax=100,
            showscale=False,
            xgap=3,
            ygap=3,
            hovertemplate="%{y}，“%{x}”也亮的日子占 %{z:.0f}%<extra></extra>",
        )
    )
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(side="top", showgrid=False)
    n = a["count_share"]
    return (
        h2("它们说的是同一件事吗")
        + chart(
            "“趋势向下”和“跌了一成”很像；趋势向下时，恐慌升高的日子只有三分之一",
            fig,
            "先挑一行：这个开关亮着的日子里，每一列的开关有百分之几的日子也亮着。最下面一行是平时的比例，用来比（各自从有数据那天算起）。",
            f"趋势向下时，已经跌了一成的日子占 {pct(c['trend', 'drawdown']['b_given_a'], 0)}（平时 {pct(share['drawdown'], 0)}），"
            f"恐慌升高的只占 {pct(c['trend', 'spike']['b_given_a'], 0)}（平时 {pct(share['spike'], 0)}）。"
            f"曲线倒挂时恐慌一定已经升高（{pct(c['term', 'spike']['b_given_a'], 0)}），反过来只有 {pct(c['spike', 'term']['b_given_a'], 0)}："
            "它是恐慌里最急的那一小段。",
            360,
            legend=False,
            top=60,
        )
        + f"<p>五个开关都能读的日子从 2007 年 12 月开始，共 {a['count_sessions']:,} 天。一个都不亮的占 {pct(n['0'], 0)}，"
        f"亮一个 {pct(n['1'], 0)}，两个 {pct(n['2'], 0)}，三个 {pct(n['3'], 0)}，四个 {pct(n['4'], 0)}，五个 {pct(n['5'], 1)}。"
        "也就是说，有警报的日子里，多数时候只有一两个开关在亮。</p>"
        f"<p>另外几个开关看的是别的东西。“股债一起动”和五个危险开关几乎无关（和趋势的相关是 "
        f"{num(c['sbcorr', 'trend']['phi'])}）。“涨到一年高位”差不多是它们的反面：它亮着时，趋势向下的日子只有 "
        f"{pct(c['near_high', 'trend']['b_given_a'])}。“触发点挤在一起”和哪一个都不像，相关都在 ±0.25 以内。</p>"
    )


def sec_falls(R) -> str:
    fs, tm = R["falls"], R["timing"]
    y = [f["high"][:7] for f in fs]
    at = {m: i for i, m in enumerate(y)}
    fig = go.Figure(
        go.Bar(
            x=[100 * f["depth"] for f in fs],
            y=list(at.values()),
            customdata=y,
            orientation="h",
            marker_color=GREY,
            name="最后跌了多少",
            width=0.8,
            hovertemplate="%{customdata} 起的下跌，最深 %{x:.1f}%<extra></extra>",
        )
    )
    style = [
        ("spike", "恐慌突然升高", PINK, "circle", -0.3),
        ("term", "恐慌曲线倒挂", PURPLE, "diamond", -0.1),
        ("rv_high", "波动很高", BROWN, "square", 0.1),
        ("trend", "趋势向下", TEAL, "triangle-up", 0.3),
    ]
    for k, name, color, symbol, dy in style:
        r = [x for x in tm["rows"] if x["gauge"] == k and x["state"] == "on"]
        fig.add_scatter(
            x=[100 * x["lost"] for x in r],
            y=[at[x["high"][:7]] + dy for x in r],
            mode="markers",
            name=name,
            marker=dict(
                color=color, symbol=symbol, size=9, line=dict(color="white", width=1)
            ),
            customdata=[[x["first"], x["sessions"], x["high"][:7]] for x in r],
            hovertemplate="%{customdata[2]} 起的下跌<br>"
            + name
            + "：%{customdata[0]} 第一次亮<br>高点后 %{customdata[1]} 个交易日，已跌 %{x:.1f}%<extra></extra>",
        )
    fig.update_yaxes(
        tickvals=list(at.values()),
        ticktext=y,
        range=[len(y) - 0.4, -0.6],
        title="高点所在的月份",
        showgrid=False,
    )
    fig.update_xaxes(title="从高点算起跌了多少（%）", range=[-58, 1])
    s = tm["summary"]
    names = [
        ("spike", "恐慌突然升高"), ("term", "恐慌曲线倒挂"), ("rv_high", "波动很高"),
        ("trend", "趋势向下"), ("drawdown", "已经跌了一成"), ("rv_above", "波动高于长期平均"),
    ]  # fmt: skip
    rows = [
        [
            n,
            f"{s[k]['came_on']} / {s[k]['readable']}",
            s[k]["already_on"],
            f"{num(s[k]['median_sessions'], 0) if s[k]['median_sessions'] % 1 == 0 else num(s[k]['median_sessions'], 1)}（{s[k]['mean_sessions']:.0f}）",
            f"{pct(s[k]['median_lost'])}（{pct(s[k]['mean_lost'])}）",
            f"{s[k]['on_at_low']} / {s[k]['came_on']}",
            f"{num(s[k]['median_off'], 0) if s[k]['median_off'] % 1 == 0 else num(s[k]['median_off'], 1)}（{s[k]['mean_off']:.0f}）",
        ]
        for k, n in names
    ]
    ph = R["phases"]
    fig2 = go.Figure()
    six = ["spike", "term", "rv_high", "trend", "drawdown", "rv_above"]
    nm = dict(names)
    for key, lab, color in (("fall", "从高点跌到低点", PINK), ("climb", "从低点爬回原来的高点", TEAL),
                            ("other", "其余的日子", "#b9c4cd")):  # fmt: skip
        fig2.add_bar(
            y=[nm[k] for k in six],
            x=[100 * ph["share"][k][key] for k in six],
            orientation="h",
            name=lab,
            marker_color=color,
            text=[f"{100 * ph['share'][k][key]:.0f}" for k in six],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}，" + lab + "：%{x:.1f}% 的日子亮着<extra></extra>",
        )
    fig2.update_layout(barmode="group", bargap=0.28)
    fig2.update_yaxes(autorange="reversed")
    fig2.update_xaxes(title="亮着的日子占比（%）", range=[0, 95])
    p = ph["share"]
    return (
        h2("在十四次下跌里，亮得早还是晚")
        + "<p>一次“下跌”这样算：从过去一年的最高点往下，收盘跌满 10% 才算一次，最低的那天是低点。含分红。</p>"
        + chart(
            "“恐慌突然升高”几乎总是最先亮，“趋势向下”要等到跌掉 8% 到 19%",
            fig,
            "灰条是这次下跌最后有多深。每个记号是一个开关第一次亮的时候，指数已经跌了多少；越靠右，亮的时候亏得越少。没有记号就是从高点到低点一直没亮（曲线倒挂 2007 年底才有数据）。",
            f"高点那天，这四个开关一次都没有亮着。最快的是恐慌升高：1997 年以来 14 次里亮了 {s['spike']['came_on']} 次，中位数 "
            f"{s['spike']['median_sessions']:.0f} 个交易日。趋势只亮了 {s['trend']['came_on']} 次，短而急的下跌它来不及反应："
            "2018 年 1 月那次从高点到低点只有 9 个交易日。1999 年那次，四个开关一个都没亮。",
            760,
        )
        + table(
            "第一次亮和熄灭，中位数在前，括号里是平均",
            ["开关", "亮过 / 能读的下跌", "高点当天已亮", "高点后几个交易日亮", "那天已跌", "低点当天还亮着", "低点后几个交易日灭"],
            rows,
            note="第四、五列只算高点当天还没亮的那些次。恐慌曲线的数据从 2007 年 12 月开始，所以只能读 8 次下跌。"
            "“波动高于长期平均”有 6 次在高点那天已经亮着，因为 1997 到 2000 年它几乎没灭过，那不算预警。",
        )
        + chart(
            "趋势在一半多的下跌日子里亮着，回升的路上也还有近四分之一的日子没放开",
            fig2,
            "把 1993 年以来的日子分成三段：正在下跌、正在爬回原来的高点、其余。每根条是这一段里开关亮着的日子占比。",
            f"下跌途中，趋势亮着 {pct(p['trend']['fall'], 0)}、曲线倒挂只亮着 {pct(p['term']['fall'], 0)}：前者大半时间拿得少，"
            f"后者大半时间照常拿着。往回爬的时候，趋势还有 {pct(p['trend']['climb'], 0)} 的日子亮着：股市在涨，它还少拿着，这就是代价。",
            470,
        )
        + "<p class='small'>低点在哪天，要事后才知道。所以这张图描述历史，不能当作信号；这里也没有算开关亮了以后股票涨跌多少。</p>"
        + f"<p>慢的开关灭得也慢：趋势在低点后中位数 {s['trend']['median_off']:.1f} 个交易日才灭（2002 年那次等了 171 天），"
        f"曲线倒挂是 {s['term']['median_off']:.0f} 天。</p>"
    )


def sec_held(R) -> str:
    h, b = R["held"]["recorded"], R["books"]
    order = [
        ("cond_trend_gate_equity_rp", "趋势（037）"),
        ("cond_vix_term_gate_equity_rp", "恐慌曲线（047）"),
        ("cond_rv_stress_gate_equity_rp", "实际波动（047 对照）"),
        ("cond_thresh_disp_gate_track_a_rp", "触发点（036）"),
        ("cond_vol_blend_track_a_rp", "两种速度的波动（048）"),
        ("cond_sbcorr_gate_6040_bond_leg", "股债相关（001）"),
    ]
    fig = go.Figure()
    for key, lab, color in (("without", "不用开关", "#b9c4cd"), ("with", "用了开关", TEAL)):
        fig.add_bar(
            y=[n for _, n in order],
            x=[100 * h[k][key] for k, _ in order],
            orientation="h",
            name=lab,
            marker_color=color,
            text=[f"{100 * h[k][key]:.0f}" for k, _ in order],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}，" + lab + "：平均 %{x:.1f}% 的钱在股票里<extra></extra>",
        )
    fig.update_layout(barmode="group", bargap=0.3)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="月末平均，股票占多少（%）", range=[0, 72])
    rows = []
    for k, n in order:
        u, g = b[k]["ungated"], b[k]["gated"]
        rows.append(
            [
                n,
                b[k]["base"],
                f"{b[k]['from'][:7]} 到 {b[k]['to'][:7]}",
                f"{num(u['sharpe'])} → {num(g['sharpe'])}",
                f"{pct(u['maxdd'])} → {pct(g['maxdd'])}",
                f"{pct(u['worst_tenth'])} → {pct(g['worst_tenth'])}",
                f"{num(u['beta'] * u['scale'])} → {num(g['beta'] * g['scale'])}",
            ]
        )
    t = h["cond_trend_gate_equity_rp"]
    bt = b["cond_trend_gate_equity_rp"]
    d = R["dials"]
    bond = h["cond_sbcorr_gate_6040_bond_leg"]
    plain = R["held"]["plain"]
    return (
        h2("平均拿了多少股票")
        + chart(
            "趋势把股票从六成多减到不到三成；两条恐慌、波动的规则几乎没动",
            fig,
            "数字来自当时检验存下来的持仓。灰色是原来的组合，青色是加了开关以后；余下的钱在债券、商品或现金里。",
            f"趋势把股票从 {pct(t['without'], 0)} 减到 {pct(t['with'], 0)}：它不只是开和关，涨势弱的时候也只拿一部分。"
            f"曲线倒挂几乎没动（{pct(h['cond_vix_term_gate_equity_rp']['without'], 1)} 对 "
            f"{pct(h['cond_vix_term_gate_equity_rp']['with'], 1)}）。触发点和两种速度的波动，测的那个组合里股票本来只有 "
            f"{pct(h['cond_thresh_disp_gate_track_a_rp']['without'], 0)}（后者又减掉一半），所以那两次检验对“美股该拿多少”几乎没说什么。",
            400,
        )
        + f"<p>如果只有标普 500 一样东西，开关一亮就全部换成现金，平均会拿多少？趋势 {pct(plain['trend'], 0)}，"
        f"波动很高 {pct(plain['rv_high'], 0)}，曲线倒挂 {pct(plain['term'], 0)}。“股债一起动”不减股票，它把国债从 "
        f"{pct(bond['bond_without'], 0)} 减到平均 {pct(bond['bond_with'], 0)}。</p>"
        + "<p>下面把做完的检验再看一遍，两边都调到一年 10% 的波动，收益都扣掉短期国库券。放大或缩小的倍数用了整段历史，"
        "只为了好比较，当时做不到。夏普比率是每承担一份波动，比国库券多赚几份。</p>"
        + table(
            "同样是一年 10% 的波动，不用开关 → 用了开关",
            ["开关", "原来的组合", "期间", "夏普比率", "最大回撤", "股市最差十分之一月份，平均每月", "标普 500 跌 1%，它跌"],
            rows,
            note="最后一列是对标普 500 的敏感度，0.46 就是标普 500 跌 1% 时平均跟跌 0.46%。最差十分之一月份："
            "各行 15 到 26 个月。这些是旧检验的重画，结论以当时的记录为准；国库券利息这里按日历天数算，所以夏普比率和记录会差 0.01 左右。",
        )
        + f"<p><b>怎么读趋势这一行。</b>调到同样的波动以后，两边平均拿的股票差不多：不用开关 {pct(bt['ungated']['stock_same_vol'], 0)}，"
        f"用了开关 {pct(bt['gated']['stock_same_vol'], 0)}。所以坏月份少亏，不是因为它一直拿得少，而是因为那些月份里它拿得少："
        f"{pct(bt['gated']['stock_same_vol_worst'], 0)} 对 {pct(bt['ungated']['stock_same_vol_worst'], 0)}。最差的十分之一月份，平均从 "
        f"{pct(bt['ungated']['worst_tenth'])} 变成 {pct(bt['gated']['worst_tenth'])}，中位数从 {pct(bt['ungated']['worst_tenth_median'])} 变成 "
        f"{pct(bt['gated']['worst_tenth_median'])}。</p>"
        f"<p>这份好处没有留在总账里：夏普比率没有提高，最大回撤也没有变浅，两边最深的一段都是 2018 年 1 月到 2020 年 3 月。"
        f"它对标普 500 的敏感度也从 {num(bt['ungated']['beta'] * bt['ungated']['scale'])} 降到 {num(bt['gated']['beta'] * bt['gated']['scale'])}。"
        f"把不用开关的组合缩小到同样的敏感度，它在坏月份平均也只亏 {pct(abs(bt['ungated_worst_tenth_same_beta']))}，趋势的好处就只剩下每月 "
        f"{num(100 * (bt['gated']['worst_tenth'] - bt['ungated_worst_tenth_same_beta']), 1)} 个百分点。也就是说，坏月份少亏的部分，大半靠直接少拿一点股票也能做到。</p>"
        "<p class='small'>当时的记录里，回撤是 −11.9%（不用）对 −10.5%（用了），方向和这里相反。原因是那里两边的波动只有 4.6%，又把国库券利息算进了收益；"
        "波动越小，利息能盖住的亏损就越多。</p>"
        f"<p><b>波动刻度盘。</b>IDEA-048 不是开关，是一个连续的刻度：波动越高拿得越少。假如目标是一年 15% 的波动、最多拿满，"
        f"用最近 63 天的波动来定，标普 500 平均拿 {pct(d['mean']['plain'], 0)}，下跌途中拿 {pct(d['in_falls']['plain'], 0)}；"
        f"换成卡片的“快慢混合”，是 {pct(d['mean']['blend'], 0)} 和 {pct(d['in_falls']['blend'], 0)}。两种刻度的相关有 "
        f"{num(d['corr'])}，每月平均改动反而是混合的大一点（{pct(d['month_change']['blend'])} 对 {pct(d['month_change']['plain'])}）。</p>"
    )


def sec_cards(R) -> str:
    sw = {r["key"]: r for r in R["switches"]["rows"]}
    yr = R["switches"]["year"]
    lb = R["low_beta"]
    ph = R["phases"]["share"]

    def card(n, title, what, look_like, test) -> str:
        return (
            f"<div class='card'><h3>{title}（IDEA-{n}）</h3><p><b>想法：</b>{what}</p>"
            f"<p><b>信号长什么样：</b>{look_like}</p><p><b>做完的检验：</b>{test}</p></div>"
        )

    return h2(
        "八张卡，各自的想法和做完的检验"
    ) + "<p>检验都是 2026 年 10 月和 11 月做的，数字照当时的记录抄，这里没有重做。“达标”只是说统计检验过了门槛，不等于可以投钱。</p>" "<p>两个词先说清楚。<b>信号相关</b>：信号高的时候，之后一个月是不是真的涨得多。1 是全对，0 是瞎猜，负数是反了；好的信号也常常只有 0.05 左右。<b>p 值</b>：假如完全没有效果，碰巧看到这么好结果的机会，0.027 就是不到百分之三。</p>" + card(
        "001",
        "股票和国债一起跌的时候，国债就不再是保险",
        "很多人同时拿股票和国债，指望一个跌另一个涨。如果两者开始同涨同跌，国债就保不了险。" "付钱的是不管相关性、照固定比例买国债的养老和目标日期基金。",
        f"看过去半年股票和长期国债每天涨跌的相关。2003 年以来 {pct(sw['sbcorr']['share'], 0)} 的日子为正：2005、2006 年一段，"
        f"2021 年 5 月以后一段（2023 年 {pct(yr['sbcorr']['2023'], 0)}，2024 年 {pct(yr['sbcorr']['2024'], 0)}）。"
        f"股市下跌的途中只有 {pct(ph['sbcorr']['fall'], 0)} 的日子亮着，它不是股市的警报。",
        "不达标。用它猜五样资产之后的涨跌，信号相关约等于零（0.002）。用它决定六成股票、四成国债的组合要不要拿国债：这个组合最差的 27 个月里平均每月好 0.15 个百分点"
        "（−4.28% 对 −4.42%，t 值 1.55），其中约四成来自 2022 年 9 月这一个月；夏普比率 0.61 对 0.62。",
    ) + card(
        "008",
        "低波动的股票加杠杆",
        "不能借钱的投资者想多赚，只好去买波动大的股票，把它们买贵了；波动小的因此便宜。能借钱的人买便宜的那一边。" "付钱的是不能加杠杆的基金。",
        "它不是开关，说的是买哪些基金。看每只基金对大盘的敏感度：12 只股票基金里，低波动基金（USMV）平均 "
        f"{num(lb['mean_beta']['USMV'])}，小盘成长基金（IWO）平均 {num(lb['mean_beta']['IWO'])}，最高和最低只差 {num(lb['spread'])}。"
        f"次序很稳：今年年底和去年年底排名的相关有 {num(lb['year_rank_corr'])}，USMV 每个月都在低的那一半。",
        "不达标。低敏感度的基金后来并没有更好：按敏感度排的名次和后来涨跌的名次，相关是 −0.018（t 值 −0.78）。只留下一条用法：比较股票时先把敏感度拉平。"
        "基金之间的差别本来就小，个股上的结论这里看不到。",
    ) + card(
        "036",
        "很多市场同时靠近趋势信号的触发点",
        "跟趋势的资金买卖都要经过同一批做市商。如果很多市场同时到了触发点，大家一起挤，价格会被推得更远。"
        "付钱的是同时被触发、不得不买卖的人；先退一步的人躲开它。",
        f"看 18 只基金离触发点的距离有多分散，太集中就把整个组合减半。{pct(sw['crowded']['share'], 0)} 的日子亮着，"
        f"一次平均只有 {sw['crowded']['mean_spell']:.0f} 天，2023 年最多（{pct(yr['crowded']['2023'], 0)}），"
        f"2020 年几乎没有（{pct(yr['crowded']['2020'], 0)}）。",
        "不达标。夏普比率 0.135 变成 0.132（t 值 −0.04）；同样波动下最大回撤 −12.5% 变成 −12.0%。"
        "测的组合里股票只有 7%，所以它主要在说债券和现金。",
    ) + card(
        "037",
        "跟着过去一年的趋势",
        "消息要一段时间才被价格吃透，还有一批人因为规定必须对冲、不看价格，所以涨的会接着涨一段。付钱的是反应慢的人和被迫对冲的人。"
        "它在长熊市里像保险，在急跌急涨里两头挨打。",
        f"标普 500 过去一年跑输国库券的日子占 {pct(sw['trend']['share'], 0)}，一次平均 {sw['trend']['mean_spell']:.0f} 天，"
        "但很不均匀：2000–2003、2008–2009 和 2022–2023 年占了大部分。",
        "三种写法在 18 只基金上都不达标：信号有一点用（信号相关 0.037 到 0.060），但赚得不如把钱平均分给每只基金。"
        "用它给五只股票基金减仓，检验达标：在六成股票、四成国债的组合最差的那些月份，平均 −0.89% 对 −1.59%（两边都是一年 4.6% 的波动），调整后的 p 值 0.027；夏普比率 0.282 变成 0.275。"
        "后来补算：再把两边对这个股债组合的敏感度拉平，好处约等于零（每月 −0.04 个百分点，t 值 −0.2）。也就是说，它做的事主要就是在下跌趋势里少拿股票。",
    ) + card(
        "040",
        "跟趋势的资金已经拿满了",
        "一批按规则投资的资金，仓位有上限。拿满以后只能卖、不能再买，这时买卖力量变成单边。付钱的是受规定限制的资金，" "赚钱的是在它们被迫平仓时接手的人。",
        "没有真实仓位可看，用价格在过去一年高低点之间的位置来猜。标普 500 "
        f"有 {pct(sw['near_high']['share'], 0)} 的日子在最上面一成，2017 年 {pct(yr['near_high']['2017'], 0)}，"
        f"2022 年 {pct(yr['near_high']['2022'], 0)}。对一个长期往上走的指数，“涨到高位”是常态，不是异常。",
        "不达标。信号相关 −0.044（t 值 −1.63），方向反了：处在高位的后来并不差。那次运行的截止日期用错了（2025-05-06，"
        "应为 2025-03-25），当时已记下，没有重跑。",
    ) + card(
        "047",
        "恐慌曲线倒挂得很深",
        "平时，一个月的保护比三个月的便宜（按波动报价）。倒过来，说明有人不计代价要马上买保护：被迫减仓的基金和做市商。付钱的就是他们。"
        "倒挂还在，被迫的卖出就还没完，所以先让开。",
        f"2007 年底以来只有 {pct(sw['term']['share'])} 的日子（{sw['term']['on']} 天、{sw['term']['spells']} 次，每次约 "
        f"{sw['term']['mean_spell']:.0f} 天）。2008 年 {pct(yr['term']['2008'], 0)}，2020 年 {pct(yr['term']['2020'], 0)}；"
        "2022 年一整年没倒挂过：那次是慢慢跌，短期保护没有比长期的贵出一成。",
        "不达标。21 个最差的月份里平均每月好 0.27 个百分点（t 值 0.48）。好处全部来自两个月：2008 年 10 月（+5.2 个百分点）"
        "和 2020 年 3 月（+9.8），另外 19 个月开关没有动，两边拿的一样；算出来平均差 0.50，只是因为比较时把没加开关的那边缩小到了 0.88 倍，不是开关让账变差。夏普比率 0.28 对 0.19 也因此不能当证据。"
        "用实际波动代替恐慌曲线，好 0.11 个百分点（t 值 0.40），也没过。",
    ) + card(
        "048",
        "波动有快慢两种记忆",
        "一次冲击过后，波动很快回落一截；剩下的部分却会拖很久。只用一种速度去估，总有一头不准。没有人付钱，" "好处只来自自己少犯仓位错误。",
        f"波动高于自己长期平均的日子占 {pct(sw['rv_above']['share'], 0)}，每次平均 {sw['rv_above']['mean_spell']:.0f} 天，"
        f"一亮就是几个月：2004 到 2006 年一天没有，2022 年 {pct(yr['rv_above']['2022'], 0)}。",
        "不达标，而且更差：夏普比率 0.105 变成 0.024（t 值 −1.64）。约三分之一的损失来自比较方法（闲钱放的现金基金比国库券少付一点），"
        "补上以后仍是负的。",
    ) + card(
        "052",
        "恐慌飙升时，别人卖过了头",
        "恐慌一起，按波动调仓的基金和跟趋势的资金必须卖，不管价格。敢在这时买的人，赚的是接盘的报酬。方向和 IDEA-047 正好相反："
        "同样是恐慌，它要<b>多拿</b>。",
        f"恐慌指数明显高过自己一年中位数的日子有 {pct(sw['spike']['share'], 0)}，分成 {sw['spike']['spells']} 次，每次约 "
        f"{sw['spike']['mean_spell']:.0f} 天。它比倒挂常见得多，倒挂的日子它全都亮着。所以这两张卡在最急的那几天意见正好相反。",
        "不达标。信号相关 0.076，看着高，但 t 值只有 1.22，赚得也不如平均分配。恐慌高有一部分是真的坏消息，信号分不出是被迫卖还是该卖。",
    )


def hist_chart(h, step, title, how, means, log, rng) -> str:
    e = h["edges"]
    mid = [50 * (a + b) for a, b in zip(e[:-1], e[1:])]
    fig = go.Figure(
        go.Bar(
            x=mid,
            y=h["count"],
            name="实际",
            marker_color=TEAL,
            width=step * 0.86,
            hovertemplate="%{x:.2f}% 附近：%{y} 次<extra>实际</extra>",
        )
    )
    fig.add_scatter(
        x=mid,
        y=h["normal"],
        mode="lines",
        name="同样宽度的正态分布该有",
        line=dict(color=INK, width=2),
        hovertemplate="%{x:.2f}% 附近：%{y:.1f} 次<extra>正态</extra>",
    )
    fig.update_xaxes(title="涨跌（%）", range=rng)
    if log:
        fig.update_yaxes(
            type="log",
            range=[-0.3, 3.5],
            title="次数（每格十倍）",
            tickvals=[1, 10, 100, 1000],
            ticktext=["1", "10", "100", "1000"],
        )
    else:
        fig.update_yaxes(title="月数")
    return chart(title, fig, how, means, 360)


def sec_shape(R) -> str:
    s = R["shape"]
    d, m = s["day"], s["month"]
    worst = "、".join(f"{x['date']}（{pct(x['ret'])}）" for x in s["worst_days"][:5])
    best = "、".join(
        f"{x['date']}（{pct(x['ret'], sign=True)}）" for x in s["best_days"][:5]
    )
    lags = list(range(1, 253))
    fig = go.Figure()
    fig.add_hrect(
        y0=-s["band"], y1=s["band"], fillcolor=GREY, opacity=0.6, line_width=0
    )
    fig.add_scatter(x=lags, y=s["acf_curve"]["abs"], mode="lines", name="涨跌的大小（不管方向）",
                    line=dict(color=PINK, width=2), hovertemplate="隔 %{x} 天：%{y:.2f}<extra>大小</extra>")  # fmt: skip
    fig.add_scatter(x=lags, y=s["acf_curve"]["ret"], mode="lines", name="涨跌的方向",
                    line=dict(color=TEAL, width=2), hovertemplate="隔 %{x} 天：%{y:.2f}<extra>方向</extra>")  # fmt: skip
    fig.update_xaxes(title="隔了几个交易日（252 个约等于一年）", tickvals=[1, 21, 63, 126, 189, 252])
    fig.update_yaxes(title="和今天的相关")
    a, n = s["acf_abs"], s["acf_abs_no_crises"]
    fs = R["falls"]
    y = [f"{f['high'][:7]}  {pct(f['depth'], 0)}" for f in fs]
    fig2 = go.Figure()
    fig2.add_bar(y=y, x=[f["down_sessions"] / 21 for f in fs], orientation="h", name="跌了多久", marker_color=PINK,
                 customdata=[[f["high"], f["low"], f["down_sessions"]] for f in fs],
                 hovertemplate="%{customdata[0]} 到 %{customdata[1]}<br>跌了 %{customdata[2]} 个交易日<extra></extra>")  # fmt: skip
    fig2.add_bar(y=y, x=[f["back_sessions"] / 21 for f in fs], orientation="h", name="爬回原来的高点用了多久",
                 marker_color=TEAL, customdata=[[f["low"], f["back"], f["back_sessions"]] for f in fs],
                 hovertemplate="%{customdata[0]} 到 %{customdata[1]}<br>用了 %{customdata[2]} 个交易日<extra></extra>")  # fmt: skip
    fig2.update_layout(barmode="stack", bargap=0.3, legend_traceorder="normal")
    fig2.update_yaxes(autorange="reversed", type="category")
    fig2.update_xaxes(title="月数（每月按 21 个交易日）")
    ph = R["phases"]["sessions"]
    tot = sum(ph.values())
    short = [f for f in fs if f["depth"] > -0.20]
    return h2(
        "美股自己：每天、每月涨跌的样子"
    ) + f"<p>先说一把尺子。<b>标准差</b>是平常的一天离平均有多远，这里是 {pct(d['sd'])}。如果涨跌服从<b>正态分布</b>（像掷很多次硬币加起来那样），三天里有两天在一个标准差以内，三个标准差以外一年还不到一天。<b>偏度</b>看左右哪边的尾巴更长，负数是左边，也就是大跌更远。</p>" + hist_chart(
        s["hist"]["day"],
        0.5,
        f"每天的涨跌：三倍标准差以外的日子有 {d['beyond3']} 天，正态分布只该有 {d['normal_beyond3']:.0f} 天",
        "条是实际的天数，黑线是假如涨跌服从正态分布该有的天数。纵轴每一格是十倍，这样两头的少数日子才看得见。",
        f"一天的标准差是 {pct(d['sd'])}，但不能只看它：四倍标准差以外的日子，正态分布 33 年里还不到一天，实际有 "
        f"{d['beyond4']} 天。大跌和大涨的天数差不多（偏度 {num(d['skew'])}）：怕的不是只跌不涨，是忽然之间涨跌都变得很大。",
        True,
        [-12, 15.5],
    ) + f"<p>最差的五天：{worst}。最好的五天：{best}。最差和最好的各十天里，有 {s['big_in_2008_2020']} 天在 2008 和 2020 年；" f"最好的十天里有 {s['best_within_worst_2w']} 天，离某个最差的日子不到两周。大跌和大涨挤在同一段时间里。</p>" + hist_chart(
        s["hist"]["month"],
        1,
        "每月的涨跌：接近正态，但左边的尾巴更长",
        f"同一种画法，纵轴是普通刻度。一共 {m['n']} 个月，每格 1 个百分点。",
        f"到了月，两头没那么厚了，偏度却变成 {num(m['skew'])}：坏月份比好月份离得更远。涨的月份占 {pct(m['up_share'], 0)}，"
        f"平均 {pct(m['mean'], 2, True)}，中位数 {pct(m['median'], 2, True)}。最差是 {s['worst_months'][0]['month']}（"
        f"{pct(s['worst_months'][0]['ret'])}），最好是 {s['best_months'][0]['month']}（{pct(s['best_months'][0]['ret'], sign=True)}）。",
        False,
        [-18, 14],
    ) + chart(
        "今天波动大，往后几个月也容易大；今天涨跌的方向，明天就基本忘了",
        fig,
        "每个点问一句：今天的涨跌，和隔了这么多天的涨跌有多像。1 是一模一样，0 是没关系。灰带以内可以当作零。",
        f"大小的相关隔 1 天是 {num(a['1'])}，隔 21 天 {num(a['21'])}，隔 63 天 {num(a['63'])}，一年后剩 {num(a['252'])}。"
        f"去掉 2008–2009 和 2020 年春天两段，隔 21 天仍有 {num(n['21'])}。方向隔 1 天是 {num(s['acf_ret']['1'])}，略微反着来，再往后大致是零。所以波动可以估，方向难估。"
        "波动类的开关靠的就是前一半；它们的短处在后一半：波动大不等于会跌。",
        350,
    ) + chart(
        "十四次下跌里，十一次在一年内连跌带爬走完；另外三次用了两到六年半",
        fig2,
        "每行一次下跌，左边写着高点的月份和最深的跌幅。粉色是跌的时间，青色是爬回原来高点的时间。",
        f"跌幅不到两成的有 {len(short)} 次，从低点爬回去用 {min(f['back_sessions'] for f in short)} 到 "
        f"{max(f['back_sessions'] for f in short)} 个交易日。2000 年和 2007 年那两次分别用了 "
        f"{fs[4]['back_sessions']:,} 和 {fs[5]['back_sessions']} 个交易日，也就是四年和三年半。"
        f"1993 年以来，{pct(ph['fall'] / tot, 0)} 的日子在下跌途中，{pct(ph['climb'] / tot, 0)} 在往回爬。",
        520,
    )


def sec_macro(R) -> str:
    m = R["macro"]
    rec = m["recessions"]
    y = [f"{r['peak'][:4]} 年" for r in rec]
    fig = go.Figure()
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    marks = [
        ("cut_vs_peak", "第一次降息", BROWN, "square"),
        ("high_vs_peak", "股市高点", TEAL, "triangle-up"),
        ("spread_vs_peak", "信用利差最高", PURPLE, "diamond"),
        ("low_vs_peak", "股市低点", PINK, "triangle-down"),
        ("trough_vs_peak", "衰退结束", INK, "x"),
    ]
    dates = {"cut_vs_peak": "first_cut", "high_vs_peak": "stock_high", "spread_vs_peak": "spread_top",
             "low_vs_peak": "stock_low", "trough_vs_peak": "trough"}  # fmt: skip
    shift = {
        "cut_vs_peak": -0.24,
        "high_vs_peak": -0.12,
        "spread_vs_peak": 0,
        "low_vs_peak": 0.12,
        "trough_vs_peak": 0.24,
    }
    for k, n, c, s in marks:
        fig.add_scatter(
            x=[r[k] for r in rec],
            y=[i + shift[k] for i in range(3)],
            mode="markers",
            name=n,
            marker=dict(color=c, symbol=s, size=12),
            customdata=[[r[dates[k]], y[i]] for i, r in enumerate(rec)],
            hovertemplate="%{customdata[1]}的衰退<br>"
            + n
            + "：%{customdata[0]}，衰退开始后 %{x} 个月<extra></extra>",
        )
    fig.update_yaxes(tickvals=[0, 1, 2], ticktext=y, range=[2.5, -0.5])
    fig.update_xaxes(title="离衰退开始几个月（负数 = 在它之前）", dtick=6)
    groups = [("衰退中", m["in_recession"], PINK), ("衰退以外", m["outside"], PINK)]
    groups += [(f"物价同比 {k}", v, TEAL) for k, v in m["cpi"].items()]
    groups += [(f"美联储{k}", v, PURPLE) for k, v in m["fed"].items()]
    fig2 = go.Figure(
        go.Bar(
            y=[f"{g[0]}（{g[1]['n']}）" for g in groups],
            x=[100 * g[1]["mean"] for g in groups],
            orientation="h",
            marker_color=[g[2] for g in groups],
            text=[f"{100 * g[1]['mean']:+.2f}".replace("-", "−") for g in groups],
            textposition="outside",
            cliponaxis=False,
            customdata=[
                [100 * g[1]["median"], g[1]["t"] or 0, 100 * g[1]["down_share"]]
                for g in groups
            ],
            hovertemplate="%{y}：平均 %{x:.2f}%<br>中位数 %{customdata[0]:.2f}%，t 值 %{customdata[1]:.1f}，"
            "跌的月份 %{customdata[2]:.0f}%<extra></extra>",
        )
    )
    fig2.update_yaxes(autorange="reversed")
    fig2.update_xaxes(title="同月平均，比国库券多赚（%）", range=[-2.3, 2.3])
    c, f = m["cpi"], m["fed"]
    hot = m["cpi_hot_years"]
    ce = m["fed_cut_each"]
    sm = m["same_month"]
    cols = ["1993–1999", "2000–2009", "2010–2019", "2020–2025"]
    rows = [
        [k, *[("—" if v[x] is None else num(v[x], 2, True)) for x in cols], num(v["all"], 2, True),
         f"{num(100 * v['change_in_worst'], 0, True)}（{num(100 * v['change_in_worst_median'], 0, True)}）", f"{pct(v['rose_in_worst'], 0)}"]
        for k, v in sm.items()
    ]  # fmt: skip
    return (
        h2("和宏观的关系")
        + chart(
            "三次衰退里，股市见底有时比衰退结束早三个月，有时晚十一个月",
            fig,
            "竖线是衰退开始的月份（美国国家经济研究局定的）。每个记号离竖线几格，就是早了或晚了几个月。",
            f"股市高点都不晚于衰退开始：早 {abs(rec[0]['high_vs_peak'])}、{abs(rec[1]['high_vs_peak'])}、{abs(rec[2]['high_vs_peak'])} 个月。"
            f"第一次降息三次都在衰退之前（早 {abs(rec[0]['cut_vs_peak'])}、{abs(rec[1]['cut_vs_peak'])}、{abs(rec[2]['cut_vs_peak'])} 个月）。"
            "信用利差最高的那天，2002 和 2020 年就是股市最低的那天，2008 年早了三个月。只有三次，别当规律。",
            330,
        )
        + "<p>反过来看更重要：十四次一成以上的下跌里，只有这三次碰上了衰退，十一次没有。等衰退确认再减仓，会错过大多数下跌；"
        "看到下跌就认定衰退，也大多会错。"
        f"衰退里的 {m['in_recession']['n']} 个月，股票每月平均 {pct(m['in_recession']['mean'], 2, True)}（中位数 {pct(m['in_recession']['median'], 2, True)}），"
        f"但 t 值只有 {num(m['in_recession']['t'], 1)}，因为 2009 和 2020 年的反弹也算在衰退里。"
        "<b>t 值</b>是结果相当于它自己误差的几倍，绝对值不到 2，就不能排除是运气。</p>"
        + chart(
            "通胀在 3% 以上的月份，股票几乎没有多赚；降息的月份平均还亏",
            fig2,
            "每根条是这种月份里，标普 500 平均比国库券多赚多少。说的是同一个月，不是之后。名字后面的括号是月数。",
            f"物价同比在 3% 以上时平均 {pct(c['3% 及以上']['mean'], 2, True)}（中位数 {pct(c['3% 及以上']['median'], 2, True)}，t 值 "
            f"{num(c['3% 及以上']['t'], 1)}），低于 2% 时 {pct(c['低于 2%']['mean'], 2, True)}。高通胀的 {c['3% 及以上']['n']} 个月里，"
            f"{hot['2022'] + hot['2023']} 个在 2022 和 2023 年，{hot['2000'] + hot['2008']} 个在 2000 和 2008 年，等于只有几段独立的历史。"
            f"降息的月份平均 {pct(f['降息']['mean'], 2, True)}，但中位数是 {pct(f['降息']['median'], 2, True)}："
            f"亏在 2001 到 2003 年（每月 {pct(ce['2001-01']['mean'], 1, True)}）和 2007 到 2008 年（{pct(ce['2007-09']['mean'], 1, True)}），"
            f"而 1995 年（{pct(ce['1995-07']['mean'], 1, True)}）和 2024 年以后（{pct(ce['2024-09']['mean'], 1, True)}）是赚的。要看为什么降：经济出事才降，股票跟着跌；经济没事顺手降，股票照样涨。",
            430,
            legend=False,
        )
        + table(
            "同一个月里，股票的涨跌和利率、利差的变化有多像",
            ["", *cols, "全部", "最差月份里平均变了几个基点（中位数）", "最差月份里上升的比例"],
            rows,
            note="1 是完全同向，−1 是完全反向。一个基点是 0.01 个百分点。实际收益率是扣掉预期通胀以后的利率，数据从 2003 年开始。"
            "信用利差是 Baa 级公司债比十年期国债多付的利率。数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。",
        )
        + f"<p>利率和股票的关系翻过两次。九十年代利率升、股票跌（{num(sm['十年期国债收益率']['1993–1999'])}）；"
        f"2010 年代利率升往往是经济好，股票一起涨（{num(sm['十年期国债收益率']['2010–2019'], 2, True)}）；2020 年以后又翻回去"
        f"（{num(sm['十年期国债收益率']['2020–2025'])}），扣掉通胀的实际利率更明显（{num(sm['十年期实际收益率']['2020–2025'])}）。"
        f"信用利差从 2000 年起一直反向，最差的月份里有 {pct(sm['信用利差']['rose_in_worst'], 0)} 在上升，它和股市同时动，不是提前预告。</p>"
    )


def sec_decades(R) -> str:
    rows = [
        [
            r["name"],
            pct(r["ann_return"]),
            pct(r["cash"]),
            pct(r["vol"]),
            num(r["sharpe"]),
            num(r["t"], 1),
            pct(r["maxdd"]),
            pct(r["worst_tenth"]),
            pct(r["raw_maxdd"]),
        ]
        for r in R["decades"]
    ]
    d = {r["name"]: r for r in R["decades"]}
    return (
        h2("不同时期")
        + table(
            "同一个标普 500，四段日子",
            [
                "时期",
                "一年赚",
                "国库券一年赚",
                "实际波动",
                "夏普比率",
                "t 值",
                "最大回撤（10% 波动）",
                "最差十分之一月份（10% 波动）",
                "实际最大回撤",
            ],
            rows,
            note="写着“10% 波动”的两列，每一段各自调到一年 10% 的波动，扣掉国库券，用的是那一段自己的数字，只为比较。t 值大致是夏普比率乘以年数的平方根。",
        )
        + f"<p>一个 33 年的平均数盖住了很大的差别。2000 到 2009 年十年里，拿着标普 500 每年 {pct(d['2000–2009']['ann_return'])}，"
        f"不如国库券的 {pct(d['2000–2009']['cash'])}。另外三段的夏普比率在 {num(d['2020–2025.9']['sharpe'])} 到 {num(d['1993–1999']['sharpe'])} 之间。"
        "在那十年里，少拿股票大体是对的；在另外三段里，少拿就是少赚。所以检验从哪一年开始，结论就会不一样。这一页引用的旧检验都从 2003 年或更晚开始，没有包括 2000 到 2002 年的下跌。</p>"
    )


NAMES = {
    "IEF": "七到十年期国债", "TLT": "二十年以上国债", "GLD": "黄金", "USD": "美元", "GSG": "大宗商品",
    "IWM": "美国小盘股", "EFA": "发达市场股票", "EEM": "新兴市场股票",
}  # fmt: skip


def sec_relations(R) -> str:
    r = R["relations"]
    fig = go.Figure()
    for key, lab, color in (
        ("worst_before", "2020 年以前", "#b9c4cd"),
        ("worst_2020s", "2020 年以后", TEAL),
    ):
        fig.add_bar(
            y=[NAMES[k] for k in NAMES],
            x=[100 * r[k][key]["mean"] for k in NAMES],
            orientation="h",
            name=lab,
            marker_color=color,
            text=[f"{100 * r[k][key]['mean']:+.1f}".replace("-", "−") for k in NAMES],
            textposition="outside",
            cliponaxis=False,
            customdata=[[r[k][key]["n"], 100 * r[k][key]["up"]] for k in NAMES],
            hovertemplate="%{y}，"
            + lab
            + "：平均 %{x:.1f}%<br>%{customdata[0]} 个月，涨的占 %{customdata[1]:.0f}%<extra></extra>",
        )
    fig.update_layout(barmode="group", bargap=0.28)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="同一个月平均涨跌（%）", range=[-15, 6])
    cols = ["2000–2009", "2010–2019", "2020–2025.9"]
    rows = [
        [
            n,
            r[k]["from"],
            num(r[k]["corr"], 2, True),
            *[("—" if r[k][c] is None else num(r[k][c], 2, True)) for c in cols],
            num(r[k]["corr_worst"], 2, True),
            f"{pct(r[k]['worst_mean'], 1, True)}（{pct(r[k]['worst_median'], 1, True)}）",
            f"{pct(r[k]['worst_up'], 0)}（{r[k]['worst_n']} 个月）",
        ]
        for k, n in NAMES.items()
    ]
    return (
        h2("和别的东西的关系")
        + chart(
            "股票最差的月份里，国债从涨变成跌，跌的是 2022 年；美元前后两段平均都涨",
            fig,
            "把标普 500 的月份从坏到好排，取最差的十分之一，看别的东西同一个月平均涨跌多少。零线右边是帮上了忙。",
            f"七到十年期国债从 {pct(r['IEF']['worst_before']['mean'], 1, True)}（{r['IEF']['worst_before']['n']} 个月）变成 "
            f"{pct(r['IEF']['worst_2020s']['mean'], 1, True)}（{r['IEF']['worst_2020s']['n']} 个月）。美元是 "
            f"{pct(r['USD']['worst_before']['mean'], 1, True)} 和 {pct(r['USD']['worst_2020s']['mean'], 1, True)}。"
            f"但 2020 年以后每样东西只有六到十个这样的月份。国债的九个里有五个在 2022 年，去掉这一年，剩下四个月平均 "
            f"{pct(r['IEF']['worst_2020s_without_2022']['mean'], 1, True)}。黄金的 {pct(r['GLD']['worst_2020s']['mean'], 1, True)} 靠 2025 年 3 月一个月撑着，"
            f"中位数是 {pct(r['GLD']['worst_2020s']['median'], 1, True)}。美元八个月里涨了 {r['USD']['worst_2020s']['up_n']} 个。小盘股和海外股票帮不上忙，一起跌。",
            520,
        )
        + table(
            "美元一直和标普 500 反着走，国债 2020 年以后不再反着走（按月的相关）",
            ["", "从何时开始", "全部", *cols, "只看最差的月份", "最差月份平均（中位数）", "最差月份里上涨的比例"],
            rows,
            note="每样东西从自己的数据开始那年算起，所以“最差的十分之一”不完全是同一批月份。美元是美联储的广义贸易加权指数，不能直接买卖。"
            "2000–2009 一列里美元、黄金和大宗商品只有几年。",
        )
    )


def sec_end(R) -> str:
    chk = R["macro"]["fed_date_check_bp"]
    return (
        h2("数据从哪来，哪里有问题") + "<ul>"
        "<li><b>价格：</b>标普 500（SPY）和另外七只基金的日线，含分红，来自雅虎财经，全部同一个来源，数据检查已签收。SPY 从 1993 年 1 月 29 日开始，"
        "所以这里没有 1987 年，也没有七十年代的通胀。</li>"
        "<li><b>恐慌指数：</b>来自圣路易斯联储的数据库，三个月版本从 2007 年 12 月才有，因此“曲线倒挂”没有经历过 2000 到 2002 年。"
        "它的逐日数值有版权，这里只给次数、比例和日期。</li>"
        "<li><b>利率、物价、信用利差、美元：</b>也来自圣路易斯联储。物价按它所属的月份对齐，不是公布的日子，所以只能描述同月，不能当信号。</li>"
        "<li><b>美联储加息降息的日期：</b>照美联储公布的历史手工录入，再拿市场实际利率核对。三个起点当时利率只变了一点："
        f"1994 年 2 月（{num(chk['1994-02-04'], 0, True)} 个基点）、1999 年 6 月（{num(chk['1999-06-30'], 0, True)}）、1998 年 9 月"
        f"（{num(chk['1998-09-29'], 0, True)}）。日期保留，对月平均影响不大。</li>"
        "<li><b>旧检验：</b>信号、持仓和收益读的是当时存下来的文件，截止到 2025 年 3 月到 5 月。没有重新运行。</li>"
        "<li><b>自己定的门槛：</b>97.5%、1.10、0.2、一成，多数沿用卡片，都在看数据前写好。换一个门槛，次数会变；这里没有试别的门槛。</li>"
        "<li><b>样本少：</b>十四次下跌、三次衰退，曲线倒挂只有八次下跌可看。中位数和平均都给了，但一两次就能改变它们。</li></ul>"
        + h2("能衍生的想法（只是想法，没有测）")
        + "<ol><li><b>警报按天看，不等月末。</b>曲线倒挂平均五天就结束，月末只看到 5 次。付钱的是急着买保护、不计代价的人。先泼一盆冷水：类似的按天规则在公司债和通胀保值债上看过（IDEA-089），2008 到 2021 年 34 次警报平均每次反而亏 0.16%，那张卡已经关掉；股票上还没看过。"
        "怎样算推翻：去掉 2008 年 10 月和 2020 年 3 月以后，按天执行仍然没有好处，或者好处被来回交易的成本吃掉。</li>"
        "<li><b>股债一起动的时候，把一部分国债换成美元。</b>股票最差的月份里，美元前后两段平均都涨；黄金不行，2020 年以后靠一个月撑着。也有反例：2025 年 3 月美元和股票一起跌。付钱的是平时借美元、一出事就必须买回美元还债的海外机构。"
        "怎样算推翻：只看股债同向的年份，美元在股票最差的月份里并不涨；或者平时拿着它的成本大过那几个月的好处。</li>"
        "<li><b>再加一把尺子：对股市的敏感度也要拉平。</b>趋势规则在同样波动下，坏月份少亏了一半多；敏感度一拉平，好处大半就没了。这一页上的其他规则还没有这样量过。"
        "没有人付钱，这是一把尺子。怎样算推翻它有用：其余的规则用它再量一遍，结论一条都没变。</li></ol>"
        + h2("还不知道的")
        + "<ul><li>这些开关亮了以后股票怎么走。这一页故意没有算，那要另外做正式检验。</li>"
        "<li>谁真的在卖。被迫减仓、仓位拿满、做市商容量，都是从价格猜的，没有持仓数据。</li>"
        "<li>国债接不住股票，只是 2022 年高通胀的事，还是新的常态。2022 年以外只有四个坏月份，说不清。</li>"
        "<li>1993 年以前是什么样子。更早的数据留着以后做最后的检验，这里没有打开。</li></ul>"
        "<p class='small'>数据截止 2025 年 9 月 30 日。衰退日期：美国国家经济研究局（nber.org）。</p>"
    )


def build() -> Path:
    R = {
        p.stem: json.loads(p.read_text())
        for p in sorted((HERE / "results").glob("*.json"))
    }
    body = [f(R) for f in (sec_what, sec_when, sec_agree, sec_falls, sec_held, sec_shape, sec_macro, sec_decades,
                           sec_relations, sec_cards, sec_end)]  # fmt: skip
    toc = (
        "<div class='toc'>"
        + "".join(f"<a href='#s{n}'>{n} {t}</a>" for n, t in _toc)
        + "</div>"
    )
    html = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>美股：什么时候少拿一点 · 数据探索</title>"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<h1>美股：什么时候少拿一点</h1>"
        "<p class='sub'>数据探索 · 2026-12-23 · 标普 500，1993 年 1 月到 2025 年 9 月 · 八张卡片共用这一页 · 这里只描述，不是回测</p>"
        + conclusion(R) + toc + "".join(body) + FIT_LEGENDS + "</body></html>"
    )  # fmt: skip
    OUT.write_text(html + "\n", encoding="utf-8")
    return OUT


if __name__ == "__main__":
    out = build()
    print(
        out.name,
        f"{out.stat().st_size / 1024:.0f} KB, {_fig[0]} charts, {_tab[0]} tables",
    )
