"""The Chinese exploration page of IDEA-070 (goal G270): survey.py's numbers, the eight checks and the two looks.

2026-12-23: researcher session rf-team-g160-bond-state. Nothing new is computed about a later return here.
Usage (repo root): python knowledge/studies/2026-12-02_eda_idea070_factor_momentum_gate/build_page.py
"""

from __future__ import annotations

import json
from pathlib import Path

import plotly.graph_objects as go

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "2026-12-23_IDEA-070_动量停一停_数据探索.html"
INK, GREY = "#1f2328", "#8c959f"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
_fig, _tab, _toc = [0], [0], []

EVENTS = {
    "gfc_start": "金融危机前股市见顶",
    "lehman": "雷曼倒闭",
    "gfc_bottom": "金融危机股市见底",
    "us_downgrade": "美国评级下调、欧债危机",
    "taper_tantrum": "缩减购债恐慌",
    "oil_crash_start": "油价见顶下跌",
    "cny_devaluation": "人民币贬值",
    "oil_crash_bottom": "油价见底",
    "volmageddon": "做空波动率产品爆仓",
    "q4_2018_start": "2018 年四季度下跌开始",
    "q4_2018_bottom": "2018 年底见底",
    "covid_peak": "疫情前高点",
    "covid_bottom": "疫情底部",
    "first_hike_2022": "2022 年首次加息",
    "uk_ldi": "英国养老金危机",
    "svb": "硅谷银行倒闭",
    "yen_carry_unwind": "日元套息交易平仓",
    "us_election_2024": "美国大选",
    "liberation_day": "美国宣布关税",
    "israel_iran": "以色列与伊朗冲突",
}

CSS = """
body{font-family:-apple-system,"PingFang SC",sans-serif;color:#1f2328;margin:0 auto;max-width:900px;padding:12px 14px 60px;line-height:1.65;font-size:15px}
h1{font-size:22px;line-height:1.35}h2{font-size:18px;border-bottom:1px solid #d0d7de;padding-bottom:4px;margin-top:34px}h3{font-size:15px}
.sub,.small{color:#57606a;font-size:13px}.box{border:2px solid #0969da;border-radius:10px;padding:8px 14px;background:#f6f8fa}
.box li{margin:6px 0}.wide{overflow-x:auto;max-width:100%}
table{border-collapse:collapse;font-size:13px;margin:4px 0}th,td{border:1px solid #d0d7de;padding:4px 7px;vertical-align:top}
th{background:#f6f8fa;text-align:left}.tight td{white-space:nowrap}.cap{font-weight:600;margin:18px 0 4px;font-size:14px}
.how,.means{font-size:13.5px;margin:4px 0}.how{color:#57606a}
.toc a{display:inline-block;margin:2px 10px 2px 0;font-size:13.5px}.plotly-graph-div{max-width:100%}
.notation{overflow-x:auto}mjx-container{max-width:100%;overflow-x:auto;overflow-y:hidden}.notation h3{margin:8px 0 2px}
"""

# a wrapped legend on a narrow screen must not sit on the plot or on a sub-title
FIT_LEGENDS = """<script>
function fitLegends() {
  document.querySelectorAll('.js-plotly-plot').forEach(function (g) {
    var legend = g.querySelector('.legend');
    if (!legend) return;
    var bottom = legend.getBoundingClientRect().bottom - g.getBoundingClientRect().top;
    var need = Math.ceil(bottom) + (g.querySelector('.annotation-text') ? 28 : 6);
    var top = g._fullLayout.margin.t;
    if (need > top) Plotly.relayout(g, {'margin.t': need, height: g._fullLayout.height + need - top});
  });
}
window.addEventListener('load', function () { setTimeout(fitLegends, 100); });
window.addEventListener('resize', function () { setTimeout(fitLegends, 400); });
</script>"""


def h2(title: str) -> str:
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def table(title, head, rows, tight=True) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    cls = " class='tight'" if tight else ""
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table{cls}>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
    )


def chart(title, fig, how, means, height, legend=True, top=14) -> str:
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        margin=dict(l=8, r=8, t=top, b=30),
        height=height,
        showlegend=legend,
        hovermode="closest",
        legend=dict(orientation="h", x=0, yref="container", y=0.995, yanchor="top"),
    )
    if legend:
        fig.update_layout(margin=dict(t=max(top, 58)))
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"displayModeBar": False, "responsive": True},
    )
    return (
        f"<p class='cap'>图 {_fig[0]}　{title}</p>{div}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def load(name: str):
    return json.loads((HERE / name).read_text())


def pct(x, d=0, sign=False) -> str:
    return f"{x * 100:{'+' if sign else ''}.{d}f}%"


def bars(x, y, name, color, **kw):
    return go.Bar(
        x=x,
        y=y,
        name=name,
        marker_color=color,
        cliponaxis=False,
        hovertemplate="%{x}：%{y}<extra>" + name + "</extra>",
        **kw,
    )


def conclusion(s, looks, diff) -> str:
    off, on = looks["P7-1"], looks["P7-2"]
    m = s["market"]
    return (
        "<div class='box'><b>结论（研究员，2026-12-23）</b><ul>"
        "<li><b>赢家刚赢过一个月时，动量排名有用；刚输过一个月时，没用。</b>"
        f"在 2001–2021 年，前一个月“赢家跑赢输家”的 {on['n']} 个月末，按过去 12 个月（跳过最近一个月）排名与下个月涨幅次序的相关平均 "
        f"<b>{on['ic_mean']:+.3f}</b>（t = {on['t']:.2f}）；赢家刚输过的 {off['n']} 个月末是 <b>{off['ic_mean']:+.3f}</b>（t = {off['t']:.2f}）。"
        f"两者相差 <b>{diff['on_minus_off']:+.3f}</b>，标准误 {diff['se']:.3f}，t = {diff['t']:.2f}。</li>"
        "<li><b>这不是第二份独立证据。</b>卡片上早就记着：价差本身一个月接一个月的自相关是 0.14（训练期）。上面的结果是同一件事换了个量法。</li>"
        "<li><b>亏损月并不只是“大盘拐了个弯”。</b>大盘当月回报只解释价差起伏的 "
        f"{pct(m['r2_all'])}；用“大盘这个月逆着过去一年走”去猜开关，猜对 {pct(m['rule_accuracy'])}，一直猜“开”也有 {pct(m['always_on_accuracy'])}。"
        "只有在大盘过去一年下跌之后（占四分之一的月份），价差才明显随大盘反弹而亏。</li>"
        "<li><b>链条：</b>八项检查里，“亏损月多在市场拐弯处”“开关既不是熊市状态也不是抛硬币”和两次读取成立；"
        "“钱不再追赢家”（成交额）没分出来，三个失败条件也都没分出来。按事先写定的读法，这张卡落在“支持”和“否定”之间。</li>"
        "<li><b>建议：</b>做一次条件检验（12-1 动量只在开着时持有）。主管的决定：检验要做，办法换掉，见最上面的框。</li>"
        "<li><b>为什么没有曲线：</b>没有写规格、没跑回测；计划也不允许画开关组合的收益曲线。</li>"
        "</ul></div>"
    )


def sec_looks(s, looks, diff) -> str:
    off, on = looks["P7-1"], looks["P7-2"]
    vals = [on["ic_mean"], off["ic_mean"]]
    labels = [
        f"{name}<br><b>{v:+.3f}</b>".replace("-", "−")
        for name, v in zip(("开着（赢家刚赢）", "关着（赢家刚输）"), vals)
    ]
    errs = [1.96 * r["ic_mean"] / r["t"] for r in (on, off)]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=vals,
            marker_color=[BLUE, ORANGE],
            error_y=dict(type="data", array=[abs(e) for e in errs], color=INK),
            hovertemplate="%{x}：%{y:+.4f}<extra></extra>",
        )
    )
    fig.add_hline(y=0, line=dict(color=INK, width=1))
    fig.update_yaxes(title="排序相关的月均值")
    return (
        h2("两次读取：开着和关着时，排名准不准")
        + "<p>每个月末先看一个开关：上个月末排名最高的三分之一基金，这 21 个交易日有没有跑赢最低的三分之一。</p>"
        "<p>$F_m=\\bar r^{\\,top}_m-\\bar r^{\\,bottom}_m$</p>"
        "<p>$G_m=1$（开）当 $F_m>0$，否则 $G_m=0$（关）</p>"
        "<p>然后问：这个月末的 $Y$ 名次，和下一个 21 个交易日收益的名次，相关有多大（每个月末一个数，再取平均）。</p>"
        + notation_table(
            [
                (
                    "Y_{i,m}",
                    "Y i m",
                    "基金 i 在月末 m 的 12-1 动量：过去 252 个交易日、跳过最近 21 天的回报",
                    "百分比",
                    "SPY，2009-03 末：−47.3%",
                ),
                (
                    "F_m",
                    "价差",
                    "高三分之一与低三分之一的基金这个月的等权回报之差",
                    "百分比",
                    "2009-04：−10.9%",
                ),
                (
                    "\\bar r^{top}_m",
                    "r bar top m",
                    "高三分之一的基金过去 21 个交易日回报的等权平均",
                    "百分比",
                    "2009-04：+8.7%",
                ),
                (
                    "\\bar r^{bottom}_m",
                    "r bar bottom m",
                    "低三分之一的基金过去 21 个交易日回报的等权平均",
                    "百分比",
                    "2009-04：+19.6%",
                ),
                ("G_m", "开关", "价差为正记 1（开），否则记 0（关）", "0 或 1", "2009-04：0"),
                ("i", "i", "哪一只基金", "—", "SPY"),
                ("m", "m", "哪一个月末", "日期", "2009-04"),
            ],
            delim=("$", "$"),
            note="三分之一按上一个月末的 Y 来分，所以用不到当月以后的数据。",
        )
        + chart(
            "开着与关着时的排名相关（训练期 2001–2021）",
            fig,
            "柱高是相关的月均值，细线是大约 95% 的误差范围（±1.96 个标准误）。零以上表示排名靠前的下个月平均涨得多。",
            f"开着时的范围不含零（t = {on['t']:.2f}），关着时含零（t = {off['t']:.2f}），两者之差 {diff['on_minus_off']:+.3f}（t = {diff['t']:.2f}）。"
            "不能说“关着时反着做有用”。在这一族（动量排名）里已经记了 10 次读取，开着那一组经这个校正后的 p 值是 "
            f"{on['bh_adjusted_p']:.3f}。",
            300,
            legend=False,
        )
    )


def sec_market(s) -> str:
    m = s["market"]
    cells = m["cells"]
    rows = [[k, v["months"], v["off"], pct(v["off_share"])] for k, v in cells.items()]
    fig = go.Figure()
    p = m["points"]
    for up, name, color in (
        (True, "过去一年大盘涨", BLUE),
        (False, "过去一年大盘跌", ORANGE),
    ):
        k = [i for i, u in enumerate(p["up"]) if u == up]
        x = [p["x"][i] * 100 for i in k]
        y = [p["y"][i] * 100 for i in k]
        fig.add_trace(
            go.Scatter(
                x=x,
                y=y,
                mode="markers",
                name=name,
                marker=dict(color=color, size=6, opacity=0.65),
                customdata=[p["month"][i][:7] for i in k],
                hovertemplate="%{customdata}：大盘 %{x:.1f}%，价差 %{y:.1f}%<extra></extra>",
            )
        )
        f = m["fits"]["up" if up else "down"]
        xs = [min(x), max(x)]
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=[f["alpha"] * 100 + f["beta"] * v for v in xs],
                mode="lines",
                name=f"{name[-1]}后的拟合线",
                line=dict(color=color, width=2),
                hoverinfo="skip",
            )
        )
    fig.add_hline(y=0, line=dict(color=INK, width=1))
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.update_xaxes(title="大盘（SPY）当月回报 %")
    fig.update_yaxes(title="价差 F %")

    b = s["betas"]
    fig2 = go.Figure(
        [
            bars(
                ["过去一年涨之后", "过去一年跌之后"],
                [b["up"]["top_beta"], b["down"]["top_beta"]],
                "高三分之一（赢家）",
                BLUE,
                text=[f"{b[k]['top_beta']:.2f}" for k in ("up", "down")],
                textposition="outside",
            ),
            bars(
                ["过去一年涨之后", "过去一年跌之后"],
                [b["up"]["bottom_beta"], b["down"]["bottom_beta"]],
                "低三分之一（输家）",
                GREY,
                text=[f"{b[k]['bottom_beta']:.2f}" for k in ("up", "down")],
                textposition="outside",
            ),
        ]
    )
    fig2.update_yaxes(title="对大盘的敏感度（beta）", range=[0, 1.3])
    up_fit, dn = m["fits"]["up"], m["fits"]["down"]
    return (
        h2("亏损月是不是只是大盘拐了个弯")
        + "<p>这是主管指定先看的一张。过去一年（形成名次用的那段窗口）大盘涨或跌，和大盘当月涨或跌，交叉成四格。</p>"
        + table(
            "四种情形下开关关着的比例（2001-02 至 2025-09）", ["过去一年 · 当月", "月数", "关着", "比例"], rows
        )
        + chart(
            "价差与大盘当月回报（同一个月）",
            fig,
            "每个点是一个月：横轴大盘当月涨跌，纵轴赢家减输家。蓝色是过去一年大盘上涨之后的月份，橙色是下跌之后。线是各自的拟合。",
            f"上涨之后（{up_fit['months']} 个月）线几乎是平的：大盘涨跌和价差无关（解释 {pct(up_fit['r2'], 1)}）。"
            f"下跌之后（{dn['months']} 个月）线向下：大盘反弹时赢家输得多（beta {dn['beta']:+.2f}，解释 {pct(dn['r2'])}）。"
            f"关着的月份里扣掉大盘当月涨跌能解释的那部分之后，仍有 {pct(m['off_still_negative_after_market'])} 是负的。",
            420,
        )
        + chart(
            "赢家和输家对大盘的敏感度（形成名次那天，过去 252 天）",
            fig2,
            "柱越高，大盘动 1% 时这组基金平均动得越多。",
            f"大盘涨过一年之后，两组的敏感度几乎一样（{b['up']['top_beta']:.2f} 对 {b['up']['bottom_beta']:.2f}）。"
            f"跌过一年之后，赢家是防御型（{b['down']['top_beta']:.2f} 对 {b['down']['bottom_beta']:.2f}，{pct(1 - b['down']['top_higher_share'])} 的月份赢家更低），"
            "所以反弹时价差亏钱。这部分亏损月确实就是市场拐弯。",
            320,
        )
        + "<p class='means'><b>直接回答：</b>不是。大盘下跌一年之后有这层关系；上涨之后（大多数时候）没有。"
        f"合起来看，大盘解释价差起伏的 {pct(m['r2_all'])}，“大盘逆着过去一年走”猜对 {pct(m['rule_accuracy'])} 的开关，"
        f"一直猜开是 {pct(m['always_on_accuracy'])}。两次读取之差里有多少来自大盘，这里回答不了：那需要再做一次读取，本页没有做。</p>"
    )


def sec_dist(s) -> str:
    d = s["dist"]
    base, t = d["base"], s["spread_mean"]
    vals = [v * 100 for v in d["F"]["value"]]
    fig = go.Figure(
        go.Histogram(
            x=vals,
            xbins=dict(start=-12, end=12, size=1),
            marker_color=BLUE,
            hovertemplate="%{x}%：%{y} 个月<extra></extra>",
        )
    )
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.update_xaxes(title="价差 F %（每月一个）")
    fig.update_yaxes(title="月数")
    worst = [
        [
            w["month"],
            pct(w["F"], 1, True),
            pct(w["top"], 1, True),
            pct(w["bottom"], 1, True),
            pct(w["spy"], 1, True),
            pct(w["spy_year"], 0, True),
        ]
        for w in d["worst"]
    ]
    cut = [
        [
            k,
            v["months_out"],
            pct(v["mean"], 2, True),
            pct(v["sd"], 1),
            f"{v['skew']:+.2f}",
            pct(v["sum_out"], 1, True),
        ]
        for k, v in d["without"].items()
    ]
    cut.insert(
        0,
        [
            "全部月份",
            0,
            pct(base["mean"], 2, True),
            pct(base["sd"], 1),
            f"{base['skew']:+.2f}",
            "—",
        ],
    )
    return (
        h2("价差本身长什么样")
        + f"<p>平均每月 {pct(base['mean'], 2, True)}（t = {t['t']:.2f}，和零分不开），波动 {pct(base['sd'], 1)}，"
        f"{pct(base['share_negative'])} 的月份为负。</p>"
        + chart(
            "价差的分布（296 个月）",
            fig,
            "横轴是一个月的赢家减输家，纵轴是这样的月份有几个。",
            f"左右大致对称，略偏左（偏度 {base['skew']:+.2f}）。关着的月份多数只是小亏，不是大亏。",
            300,
            legend=False,
        )
        + table(
            "价差最差的 10 个月",
            ["月份", "价差", "赢家组", "输家组", "大盘当月", "大盘此前一年"],
            worst,
        )
        + "<p class='means'><b>说明什么：</b>最差的月份多是大跌之后的急涨（2009-03 至 05、2008-12、2020-11、2003-04）："
        "赢家组也涨了，只是涨得远不如输家组。</p>"
        + table(
            "去掉几段特殊月份后",
            ["去掉什么", "月数", "平均", "波动", "偏度", "去掉部分合计"],
            cut,
        )
        + "<p class='means'><b>说明什么：</b>去掉这 6 个月，平均从 "
        f"{pct(base['mean'], 2, True)} 变成 {pct(d['without']['以上全部']['mean'], 2, True)}，偏度接近零。结论不靠某一段。</p>"
    )


def sec_timeline(s) -> str:
    d = s["dist"]["F"]
    dates = d["date"]
    vals = [v * 100 for v in d["value"]]
    fig = go.Figure(
        go.Bar(
            x=dates,
            y=vals,
            marker_color=[BLUE if v > 0 else ORANGE for v in vals],
            hovertemplate="%{x|%Y-%m}：%{y:.1f}%<extra></extra>",
        )
    )
    for lo, hi in s["recessions"]["spans"]:
        fig.add_vrect(x0=lo, x1=hi, fillcolor=GREY, opacity=0.18, line_width=0)
    fig.update_yaxes(title="价差 F %")
    fig.update_layout(bargap=0)

    r = s["time"]["off_12m"]
    fig2 = go.Figure(
        go.Scatter(
            x=r["date"],
            y=[v * 100 for v in r["value"]],
            mode="lines",
            line=dict(color=INK, width=1.6),
            hovertemplate="%{x|%Y-%m}：%{y:.0f}%<extra></extra>",
        )
    )
    fig2.add_hline(y=s["runs"]["off_share"] * 100, line=dict(color=GREY, dash="dash"))
    fig2.update_yaxes(title="过去 12 个月关着的比例 %")
    rec, c = s["recessions"], s["time"]["cusum"]
    return (
        h2("关着的月份落在哪里")
        + chart(
            "每个月的价差（橙色 = 关着），灰底是美国衰退期",
            fig,
            "向下的橙色柱就是开关关着的月份；灰色底是 NBER 认定的衰退。",
            f"衰退里关着的比例是 {pct(rec['inside']['share'])}（{rec['inside']['n']} 个月），衰退外是 {pct(rec['outside']['share'])}："
            "差别很小，关着的月份到处都有。",
            320,
            legend=False,
        )
        + chart(
            "滚动 12 个月里关着的比例（虚线是整个样本的平均）",
            fig2,
            "线高说明最近一年赢家常常输。",
            f"上下摆动但没有长期趋势：检验“平均值有没有变过”的统计量是 {c['stat']:.2f}，5% 门槛是 {c['crit_5pct']:.2f}，没有过。",
            300,
            legend=False,
        )
    )


def sec_runs(s) -> str:
    r = s["runs"]
    k = [f"{i} 个月" for i in range(1, len(r["observed"]) + 1)]
    fig = go.Figure(
        [
            bars(k, r["observed"], "实际", BLUE),
            bars(k, [round(v, 1) for v in r["coin"]], "同样偏向的抛硬币", GREY),
        ]
    )
    fig.update_yaxes(title="这样长度的段数")
    return h2("一关能关多久") + chart(
        "连续关着的段数，和抛硬币比",
        fig,
        f"灰柱是一枚“{pct(r['off_share'])} 出关”的硬币、同样段数下应该看到的长度分布（按公式算，没有模拟）。",
        f"实际平均 {r['mean']:.2f} 个月，硬币 {r['coin_mean']:.2f}；{r['runs']} 段里有 {r['observed'][0]} 段只关 1 个月，最长 {r['longest']} 个月。"
        f"比硬币黏一点：每月换状态 {r['changes_per_month']:.2f} 次，硬币是 {r['coin_changes']:.2f}。这和价差那点自相关是同一件事。",
        300,
    )


def sec_overlap(s) -> str:
    o = s["overlap"]
    rows = [
        [k, pct(v["share_off"]), pct(v["share_on"]), f"{v['phi']:+.2f}"]
        for k, v in o["rows"].items()
    ]
    return (
        h2("它和别的状态重合多少")
        + table(
            "关着时和开着时，各状态出现的比例",
            ["状态", "关着时", "开着时", "重合程度（0 无关，1 完全一样）"],
            rows,
            tight=False,
        )
        + "<p class='how'><b>怎么看：</b>phi 是两个“是/否”之间的相关，0 表示无关，1 表示完全相同。</p>"
        f"<p class='means'><b>说明什么：</b>没有一个状态能代替这个开关（全部放在一起也只能解释 {pct(o['r2_all'])}）。"
        "它和熊市状态、高波动几乎无关。</p>"
    )


def sec_winners(s) -> str:
    w = s["winners"]
    g = list(w["groups"])
    fig = go.Figure(
        [
            bars(g, [w["groups"][k]["off"] * 100 for k in g], "关着时的赢家", ORANGE),
            bars(g, [w["groups"][k]["on"] * 100 for k in g], "开着时的赢家", BLUE),
            bars(g, [w["groups"][k]["universe"] * 100 for k in g], "全部 77 只里占比", GREY),
        ]
    )
    fig.update_yaxes(title="占赢家组的 %")
    names = [
        ["关着时", "、".join(f"{t}（{pct(v)}）" for t, v in w["top_names"]["off"][:6])],
        ["开着时", "、".join(f"{t}（{pct(v)}）" for t, v in w["top_names"]["on"][:6])],
    ]
    return (
        h2("关着时赢家是谁")
        + chart(
            "赢家组（高三分之一）里各类基金的占比",
            fig,
            "橙是关着的月份，蓝是开着的月份，灰是如果随便挑应有的占比。",
            "两种状态下赢家的构成几乎一样：开关挑的是时间，不是另一批基金。",
            320,
        )
        + table("最常当赢家的基金（括号内是这种月份里进赢家组的比例）", ["状态", "基金"], names, tight=False)
        + f"<p class='means'><b>说明什么：</b>没有哪只基金长期霸占赢家组（最高不到一半的月份）。上个月的赢家组有 {pct(w['top_third_kept_next_month'])} 下个月还在。</p>"
    )


def sec_volume(s) -> str:
    v = s["volume"]["row"]
    p = s["volume"]["per_name_median"]
    fig = go.Figure(
        go.Scatter(
            x=s["volume"]["series"]["date"],
            y=s["volume"]["series"]["value"],
            mode="lines",
            line=dict(color=INK, width=1.2),
            hovertemplate="%{x|%Y-%m}：%{y:.2f} 倍<extra></extra>",
        )
    )
    fig.add_hline(y=1, line=dict(color=GREY, dash="dash"))
    fig.update_yaxes(
        type="log",
        title="赢家组 ÷ 输家组（对数刻度）",
        tickvals=[0.01, 0.1, 0.3, 1, 3, 10],
        ticktext=["0.01", "0.1", "0.3", "1", "3", "10"],
    )
    rows = [
        [
            label,
            pct(p[k]["inside"], 0, True),
            pct(p[k]["outside"], 0, True),
            f"{p[k]['diff'] * 100:+.0f} 个百分点（t {p[k]['t']:.1f}）",
        ]
        for k, label in (("top", "赢家组"), ("bottom", "输家组"), ("gap", "两组之差"))
    ]
    return (
        h2("钱是不是不再追赢家（成交额）")
        + "<p>计划里写定的量法是：两组基金各取平均日成交额，相除，再和这个比值自己过去 12 个月比。</p>"
        + chart(
            "赢家组与输家组平均成交额之比",
            fig,
            "1 倍表示两组一样。",
            f"这个量法不好用：比值在 {v['ratio_q10']:.2f} 到 {v['ratio_q90']:.2f} 倍之间（10% 到 90% 分位）大幅跳动，"
            f"原因是一只 SPY 的成交额就盖过了一整组。SPY 在赢家组的 {v['months_spy_top']} 个月末，比值中位数 {v['ratio_median_spy_top']:.1f}；"
            f"在输家组的 {v['months_spy_bottom']} 个月末是 {v['ratio_median_spy_bottom']:.2f}。按写定的读法这一行没分出来。",
            300,
            legend=False,
        )
        + table(
            "换一个量法（看完上面那行以后才加的，只是描述）：每只基金的成交额比自己过去 12 个月，再取组内中位数",
            ["组", "关着时", "开着时", "差"],
            rows,
        )
        + "<p class='means'><b>说明什么：</b>赢家组的成交额在关着时并没有变少。差别来自输家组：关着时输家成交更热（涨得多的时候换手也多）。"
        "这支持不了“钱不再追赢家”这一环。</p>"
    )


def sec_states(s) -> str:
    m = s["macro"]
    k = list(m["rows"])
    fig = go.Figure(
        [
            go.Bar(
                y=k,
                x=[m["rows"][n]["inside"]["share"] * 100 for n in k],
                name="状态里",
                orientation="h",
                marker_color=ORANGE,
                customdata=[m["rows"][n]["inside"]["n"] for n in k],
                hovertemplate="%{y}：%{x:.0f}%（%{customdata} 个月）<extra></extra>",
            ),
            go.Bar(
                y=k,
                x=[m["rows"][n]["outside"]["share"] * 100 for n in k],
                name="状态外",
                orientation="h",
                marker_color=GREY,
                customdata=[m["rows"][n]["outside"]["n"] for n in k],
                hovertemplate="%{y}：%{x:.0f}%（%{customdata} 个月）<extra></extra>",
            ),
        ]
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="开关关着的比例 %")
    ev = [
        [
            EVENTS[r["event"]],
            r["month_end"][:7],
            pct(r["F"], 1, True),
            r["gate"],
            r["next_gate"],
        ]
        for r in s["time"]["events"]
    ]
    return (
        h2("宏观与市场状态、事件")
        + chart(
            "各种状态下开关关着的比例",
            fig,
            "橙是状态发生时，灰是其余月份。悬停看月数。",
            "多数状态下差别在 10 个百分点以内。利率急升（十年期 63 天升超 0.5 点，37 个月，62% 对 44%）和 VIX 急升（18 个月，61% 对 45%）差别较大，"
            "但月数少，是看了很多行之后挑出来的，只能当线索。",
            420,
        )
        + table("大事件前后的开关", ["事件", "月末", "当月价差", "当月末开关", "下一个月末"], ev)
    )


#: the saved notes in Chinese, same numbers (a note that is not here is shown as it was saved)
NOTES = {
    "-6.7% when off (t -0.2)": "关着时少 6.7%（t -0.2，和零分不开）",
    "a turn in 47% of off months against 35% of on months": "关着的月份里 47% 碰上大盘拐弯，开着的 35%",
    "phi +0.08, mean off run 2.2 months": "和熊市的重合程度 +0.08；关一次平均 2.2 个月",
    "rank IC -0.0268 (t -0.86) when off": "关着时排名相关 -0.0268（t -0.86）",
    "rank IC +0.0751 (t 3.00) when on": "开着时排名相关 +0.0751（t 3.00）",
    "0.46 changes a month inside, 0.41 outside": "高波动时一个月换向 0.46 次，其余 0.41 次",
    "off 46% inside, 46% outside": "熊市里 46% 的月份关着，其余也是 46%",
    "0.42 changes a month after, 0.42 before": "之后一个月换向 0.42 次，之前 0.42 次",
}


def sec_rows() -> str:
    res = load("eda_results.json")
    rows = res if isinstance(res, list) else res.get("results", res.get("checks", []))
    names = {
        "winners_volume_eases_when_off": "钱不再追赢家（成交额）",
        "off_months_follow_market_turns": "亏损月多在大盘拐弯处",
        "gate_is_its_own_state": "开关不是熊市状态，也不是抛硬币",
        "p7_y_ic_gate_off": "关着时排名相关低于零",
        "p7_y_ic_gate_on": "开着时排名相关高于 0.024",
        "gate_flips_more_in_high_vol": "高波动时开关乱跳",
        "off_in_the_bear_rebound": "熊市里更常关着",
        "gate_flips_more_after_2021": "2021 年以后开关更乱",
    }
    said = {"holds": "成立", "refuted": "否定", "undecided": "说不清"}
    out = []
    for r in rows:
        key = r.get("name") or r.get("check")
        out.append(
            [
                names[key],
                said[r["status"]],
                NOTES.get(r.get("note", ""), r.get("note", "")),
            ]
        )
    return (
        h2("事先写定的八项检查")
        + table("结果（门槛在看数据之前写定）", ["检查", "结果", "关键数字"], out, tight=False)
        + "<p class='small'>读法规则（事先写定）：第 1、2 行都成立算支持，都被否定算不支持，关着时的相关不低于开着时则不需要试验。"
        "实际是第 1 行没分出来、第 2 行成立、关着低于开着，所以两边都不是。</p>"
    )


def sec_limits(s) -> str:
    p = s["p1"]
    return (
        h2("这份结果能说到哪一步") + "<ul>"
        f"<li><b>训练期内。</b>两次读取只用到 2021-12-31，2022 年以后的排名表现没有看。</li>"
        "<li><b>和自相关是同一件事。</b>开着时准、关着时不准，就是价差一个月接一个月有一点惯性。它不是新的独立证据。</li>"
        f"<li><b>只有活到今天的基金。</b>月末参加排名的基金从 {p['names_first']} 只增加到 {p['names_last']} 只（其中 {p['months_under_40_names']} 个月末不足 40 只）。</li>"
        "<li><b>短记忆。</b>只看一个月；更长的“停一停”定义是另一个想法。</li>"
        "<li><b>底层动量不在任何组合里。</b>它单独做过检验没过（IDEA-064），所以这个开关现在没有可开关的东西。（这是检验之前写的；2026-12-23 起它是入池备选。）</li>"
        "</ul>" + h2("建议") + "<p>研究员建议做一次条件检验：12-1 动量排名在 77 只股票基金上，只在开关开着时持有。"
        "理由：经济故事有出处（因子本身有惯性），两次读取方向都和想法一致，差 0.102，和这一族里另一个开关（熊市开关，差 0.096）差不多大。"
        "反对的理由：这一族已经读了 10 次；成交额那一环没站住；差别等于早就知道的自相关。</p><p><b>主管的决定（2026-12-23）：</b>检验要做，但直接检验这条规则本身，不做条件检验。理由和做法写在最上面的框里。</p>"
        "<p class='small'>数据：研究库里 yfinance 的 ETF 日线（77 只股票基金，总回报含派息；数据检查过，有小问题但可以用，2026-11-18 确认；也和 IBKR 的价格对过），"
        "FRED 的 CPI、VIX、联邦基金利率与十年期收益率（按发布时间对齐），NBER 衰退日期（nber.org，引用须注明来源）。描述到 2025-09-30。</p>"
    )


def build() -> Path:
    s = load("survey_results.json")
    looks = {r["look_id"]: r for r in load("p7_looks.json") if r.get("recorded")}
    diff = load("p7_difference.json")
    body = [
        sec_looks(s, looks, diff),
        sec_market(s),
        sec_dist(s),
        sec_timeline(s),
        sec_runs(s),
        sec_overlap(s),
        sec_winners(s),
        sec_volume(s),
        sec_states(s),
        sec_rows(),
        sec_limits(s),
    ]
    toc = (
        "<div class='toc'><b>目录</b><br>"
        + "".join(f"<a href='#s{n}'>{n} {t}</a>" for n, t in _toc)
        + "</div>"
    )
    mathjax = (
        "<script>MathJax={tex:{inlineMath:[['$','$']]}};</script>"
        "<script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js'></script>"
    )
    html = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>IDEA-070 动量停一停 · 数据探索</title>"
        f"<style>{CSS}</style>{mathjax}{plotly_script()}</head><body>"
        "<h1>赢家刚输过一个月，动量还灵不灵（IDEA-070）· 数据探索</h1>"
        "<p class='sub'>2026-12-23 · 77 只股票基金 · 两次读取到 2021-12-31，描述到 2025-09-30 · 这是探索页，不是回测报告</p>"
        + conclusion(s, looks, diff)
        + toc
        + "".join(body)
        + FIT_LEGENDS
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    return OUT


if __name__ == "__main__":
    out = build()
    print(
        out.relative_to(ROOT),
        f"{out.stat().st_size / 1024:.0f} KB,",
        _fig[0],
        "charts,",
        _tab[0],
        "tables",
    )
