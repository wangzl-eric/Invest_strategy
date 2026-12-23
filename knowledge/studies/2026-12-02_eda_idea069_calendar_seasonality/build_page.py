"""The Chinese exploration page of IDEA-069 (goal G269): survey.py's numbers, the nine checks and the two looks.

2026-12-22: researcher session rf-team-g160-bond-state. Nothing new is computed about a later return here.
Usage (repo root): python knowledge/studies/2026-12-02_eda_idea069_calendar_seasonality/build_page.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import yaml
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "2026-12-22_IDEA-069_日历季节性_数据探索.html"
LINKED_PAGE = (
    "../2026-12-02_eda_idea068_linked_baskets/2026-12-22_IDEA-068_关联的篮子_数据探索.html"
)
INK, GREY = "#1f2328", "#8c959f"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
GROUP_COLOR = {"美国基金": BLUE, "国家和地区基金": ORANGE, "全球主题基金": AQUA}
MONTHS = [f"{m}月" for m in range(1, 13)]
_fig, _tab, _toc = [0], [0], []

_spec = importlib.util.spec_from_file_location("idea069_season", HERE / "season.py")
season = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(season)

#: the platform's event list, in the words of IDEA-070's page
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
.notation{overflow-x:auto}.notation h3{margin:8px 0 2px}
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


def bars(x, y, name, color, text=None, fmt="%{y:.2f}", **kw):
    return go.Bar(
        x=x,
        y=y,
        name=name,
        marker_color=color,
        text=text,
        textposition="outside" if text else None,
        cliponaxis=False,
        hovertemplate="%{x}：" + fmt + "<extra>" + name + "</extra>",
        **kw,
    )


def conclusion(s, looks, split) -> str:
    a, b = looks["P7-1"], looks["P7-2"]
    mp, m = s["month_p"], s["map"]
    parts = "、".join(f"{v['mean']:+.3f}" for v in split.values())
    return (
        "<div class='box'><b>结论（研究主管，2026-12-22）：关闭，不做试验。研究员也这样建议。</b><ul>"
        f"<li><b>“往年这个月涨得多的基金，今年这个月还涨得多”在 77 只股票基金上不成立。</b>2005–2021 年 {a['n']} 个月末，"
        f"按得分排出的次序和下个月实际涨幅次序的相关平均 <b>{a['ic_mean']:+.3f}</b>（t = {a['t']:.2f}），略偏反向；"
        f"三段时间分别是 {parts}。只看 26 只国家和地区基金更差：<b>{b['ic_mean']:+.3f}</b>（t = {b['t']:.2f}）。"
        "按事先写定的读法，这个数不大于零就结束，不花试验。</li>"
        f"<li>基金之间按月份的差别和掷骰子一样：{len(mp['p'])} 只里只有 {mp['below_005']} 只过 5% 的门槛，"
        f"纯碰运气也该有约 {mp['expected_005']:.0f} 只。</li>"
        "<li>得分拉开的距离，和用“错开三个月的窗口”（它不含当月的日历信息）算出来的一样大："
        f"两者之比中位数 0.97。当前 {m['cells']} 个“基金 × 月份”格子里超过两倍噪声的有 {m['share_beyond_2']:.1%}，"
        f"错开窗口版本是 {m['share_beyond_2_placebo']:.1%}。</li>"
        f"<li>原因是样本太短：一只基金某个月只有 5–20 个观测，单月收益的标准差约 {s['p1']['monthly_sd_median']:.1%}，"
        "15 年平均下来误差仍有约 1.8 个百分点，比得分本身的横向差距（约 1.5 个百分点）还大。</li>"
        "<li><b>为什么没有曲线：</b>没有形成任何策略（没写规格、没跑回测），计划也不允许画收益曲线。</li>"
        "</ul></div>"
    )


def sec_looks(looks, split) -> str:
    a, b = looks["P7-1"], looks["P7-2"]
    labels = [k.replace("-", "–") for k in split] + ["2005–2021 全部", "只看国家基金"]
    vals = [v["mean"] for v in split.values()] + [a["ic_mean"], b["ic_mean"]]
    ts = [v["t"] for v in split.values()] + [a["t"], b["t"]]
    fig = go.Figure(
        go.Bar(
            x=vals,
            y=labels,
            orientation="h",
            marker_color=[BLUE] * 3 + [INK, ORANGE],
            text=[f"{v:+.3f}" for v in vals],
            textposition="auto",
            customdata=ts,
            hovertemplate="%{y}：%{x:+.4f}（t = %{customdata:.2f}）<extra></extra>",
        )
    )
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.add_vline(
        x=0.024,
        line=dict(color=AQUA, width=2, dash="dash"),
        annotation_text="12-1 动量 0.024",
        annotation_position="top",
    )
    fig.update_xaxes(range=[-0.05, 0.035], title="排序相关的月均值")
    fig.update_yaxes(autorange="reversed")
    return h2(
        "对下个月有没有用"
    ) + "<p>得分的定义（和以前在另一批基金上测过的完全一样）：</p>" "<p>$Z_{i,t} = s_{i,t} - a_{i,t}$</p>" + notation_table(
        [
            (
                "Z_{i,t}",
                "Z i t",
                "基金 i 在月末 t 的日历得分；正 = 往年的这段时间比它自己平时好",
                "百分点",
                "SPY，2021-02-26：−0.83",
            ),
            (
                "s_{i,t}",
                "同期均值",
                "过去最多 20 年里，同一日期之后 21 个交易日的平均收益（至少 5 年）",
                "百分点",
                "−0.23（20 年）",
            ),
            ("a_{i,t}", "平时均值", "同一批年份里任意 21 个交易日的平均收益", "百分点", "+0.60"),
            ("i", "i", "哪一只基金", "—", "SPY"),
            ("t", "t", "哪一个月末（打分日）", "日期", "2021-02-26"),
        ],
        delim=("$", "$"),
        note="收益都是含派息的对数收益。",
    ) + chart(
        "按得分排序对下月的预测力（训练期 2005–2021）",
        fig,
        "每根条是“得分次序与下月收益次序的相关”的月均值。大于零才有用；绿色虚线是同一批基金上 按过去 12 个月涨幅（跳过最近 1 个月）排名的水平（以下叫动量），"
        "一个排序策略至少要超过它。",
        "全期和三个子时期都在零以下。t 值绝对值都不到 2，所以不能说“反着做有用”，只能说没有用。"
        "以前在 12 只美国规模风格和大区基金上测过同一个得分（到 2025-03），结果是 +0.016（t = 0.85），同样没过。",
        300,
        legend=False,
        top=30,
    )


def noise_note(s) -> str:
    n = s["noise"]
    m, d = n["monthly"]["全部"], n["daily_scaled"]["全部"]
    return (
        "<p><b>换一个量法</b>：把得分除以它“应有的噪声”（这只基金 21 个交易日收益的标准差 ÷ 往年数的平方根），再平方取平均。"
        f"没有日历规律时应当在 1 左右，有规律则明显大于 1。结果：得分 {m['score']:.2f}，错开窗口的对照 {m['placebo']:.2f}，"
        "没有差别。</p>"
        f"<p class='small'>事先写的是用日波动乘以 √21 当作月噪声，那样得到 {d['score']:.2f} 对 {d['placebo']:.2f}："
        "实际收益在一个月内部分回吐，日波动会高估月噪声，所以上面改为直接按 21 日收益量。这个数只作描述，不判定任何一条。</p>"
    )


def sec_placebo(s, time) -> str:
    r = time["ratio_12m_median"]
    fig = go.Figure(
        go.Scatter(
            x=r["date"],
            y=r["value"],
            mode="lines",
            line=dict(color=BLUE, width=1.8),
            hovertemplate="%{x|%Y-%m}：%{y:.2f}<extra></extra>",
        )
    )
    cycles = yaml.safe_load(
        (ROOT / "knowledge/shared/eda/nber_cycles.yaml").read_text()
    )
    for c in cycles["recessions"]:
        lo = pd.Timestamp(str(c["peak"])[:7] + "-01") + pd.offsets.MonthBegin(1)
        hi = pd.Timestamp(str(c["trough"])[:7] + "-01") + pd.offsets.MonthEnd(1)
        if lo >= pd.Timestamp("2006-01-01"):
            fig.add_vrect(x0=lo, x1=hi, fillcolor=GREY, opacity=0.18, line_width=0)
    fig.add_hline(y=1.0, line=dict(color=INK, width=1, dash="dash"))
    fig.update_yaxes(title="得分离散度 ÷ 对照离散度", range=[0.7, 1.3])
    events = [
        [EVENTS[e["event"]], e["month_end"][:7], f"{e['ratio']:.2f}"]
        for e in time["events"]
    ]
    return h2(
        "得分和“不含日历”的对照比"
    ) + "<p>对照 = 同样的算法，但把往年的窗口往前和往后各错开 63 个交易日（也就是别的月份）。" "对照里没有当月的日历信息，只有噪声和基金自身的特点。</p>" + chart(
        "得分拉得开吗：和“不含日历”的对照比，1 倍就是一样（12 个月滚动中位数，灰条 = NBER 衰退）",
        fig,
        "1.0（虚线）= 得分拉开的距离和对照一样大。事先写定的门槛：1.1 以上算有东西，1.0 以下算没有。",
        f"249 个月末的中位数是 0.97，大部分时间在 0.9–1.1 之间摆动，平均水平前后也没有变过"
        f"（专门的检验得 {time['cusum']['stat']:.2f}，要超过 1.36 才算变了）。衰退、危机和平时看不出区别。",
        300,
        legend=False,
    ) + noise_note(
        s
    ) + table(
        "大事件当月的比值（事件清单是研究平台固定的那一套）", ["事件", "月末", "比值"], events
    )


def sec_years(s) -> str:
    y = s["years"]
    n = list(y)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[int(k) for k in n],
            y=[y[k]["score"] * 100 for k in n],
            name="得分",
            mode="lines+markers",
            line=dict(color=BLUE, width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[int(k) for k in n],
            y=[y[k]["placebo"] * 100 for k in n],
            name="错开窗口的对照",
            mode="lines+markers",
            line=dict(color=ORANGE, width=2, dash="dot"),
        )
    )
    fig.update_xaxes(title="用多少个往年")
    fig.update_yaxes(title="横向标准差（百分点）", rangemode="tozero")
    return h2("多用几年历史有没有帮助") + chart(
        "得分的横向离散度随往年数的变化",
        fig,
        "每个点是 249 个月末横向标准差的中位数。同一批基金，只改最多用几个往年。",
        "两条线几乎重合，而且都在 8–10 年后不再下降：往年更多并没有让“当月”的部分露出来。"
        "不降的原因之一是早期月末很多基金本来就只有 5–10 年历史（月末中位数从 8 年到 20 年）。",
        300,
    )


def sec_map(s) -> str:
    m = s["map"]
    groups = [("美国", season.US), ("国家地区", season.COUNTRY), ("主题", season.THEMES)]
    names, z = [], []
    for _, members in groups:
        for c in members:
            names.append(c)
            z.append(m["z"][c])
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=MONTHS,
            y=names,
            zmin=-3,
            zmax=3,
            colorscale=[[0, "#b4232c"], [0.5, "#f0f1f3"], [1, "#1f5fb4"]],
            colorbar=dict(title=None, thickness=10, len=0.3, y=0.85),
            hovertemplate="%{y} · %{x}：%{z:.1f} 倍噪声<extra></extra>",
            xgap=1,
            ygap=1,
        )
    )
    cut = 0
    for label, members in groups[:-1]:
        cut += len(members)
        fig.add_hline(y=cut - 0.5, line=dict(color=INK, width=2))
    fig.update_yaxes(
        autorange="reversed",
        tickmode="array",
        tickvals=names,
        ticktext=names,
        tickfont=dict(size=9),
    )
    fig.update_xaxes(side="top")
    return (
        h2("现在的得分长什么样，稳不稳")
        + chart(
            "每只基金、每个未来月份的得分（除以它自己的噪声）",
            fig,
            "一格 = 最近 12 个月末里指向该月份的那次得分。蓝 = 往年这个月比平时好，红 = 差；颜色深浅是“几倍噪声”，"
            "超过 ±2 才值得看。黑线分开美国基金、国家地区基金、全球主题基金。",
            f"看得出竖条：4 月、7 月、12 月普遍偏蓝，3 月、8 月、10 月普遍偏红。这是全市场一起的月份（大盘自己的季节性），"
            "基金之间排序时会被减掉；它只是一条时间序列，不是 77 份独立证据。"
            f"即使带着这部分，{m['cells']} 格里超过两倍噪声的也只占 {m['share_beyond_2']:.1%}"
            f"（错开窗口的对照是 {m['share_beyond_2_placebo']:.1%}）。",
            940,
            legend=False,
            top=30,
        )
        + table(
            f"去掉十年再算一遍（有满 20 年历史的 {m['funds_with_20_years']} 只基金，和完整版逐格求相关）",
            ["版本", "和完整版的相关"],
            [
                ["只用最近 10 年（去掉更早的 10 年）", f"{m['corr_full_vs_recent_ten']:.2f}"],
                ["只用更早的 10 年（去掉最近 10 年）", f"{m['corr_full_vs_older_ten']:.2f}"],
                ["纯噪声下仅因为数据重叠就会有的值", f"{m['corr_expected_from_overlap']:.2f}"],
            ],
        )
        + "<p class='means'><b>说明什么：</b>两个版本和完整版的相关都在“纯噪声也会有”的水平附近（一个略高一个略低），"
        "看不出某个十年之外还稳定存在的月份规律。</p>"
    )


def sec_month_p(s) -> str:
    mp = s["month_p"]
    edges = [f"{i * 0.05:.2f}" for i in range(20)]
    fig = go.Figure(
        go.Bar(
            x=edges,
            y=mp["hist"],
            marker_color=BLUE,
            hovertemplate="p 值 %{x} 起：%{y} 只<extra></extra>",
        )
    )
    fig.add_hline(y=len(mp["p"]) / 20, line=dict(color=INK, width=1, dash="dash"))
    fig.update_xaxes(title="p 值（越靠左，月份之间差别越不像碰巧）", tickvals=edges[::4])
    fig.update_yaxes(title="基金只数")
    return h2("有没有哪只基金的月份差别超出运气") + chart(
        "77 只基金各自的“12 个月份是否一样”检验（训练期，扣掉当月全体平均）",
        fig,
        "如果所有基金都没有日历规律，柱子应当大致一样高（虚线）。左端明显高出来才说明有。",
        f"左端没有隆起：p 值小于 0.05 的只有 {mp['below_005']} 只（预期 {mp['expected_005']:.0f} 只），"
        f"小于 0.10 的 {mp['below_010']} 只（预期 8 只），中位数 {mp['median_p']:.2f}。",
        290,
        legend=False,
    )


def sec_payout(s) -> str:
    cal = s["calendar"]
    fig = go.Figure()
    for g in ("美国基金", "国家和地区基金"):
        fig.add_trace(
            bars(MONTHS, cal[g]["payout_bp"], g, GROUP_COLOR[g], fmt="%{y:.0f} 个基点")
        )
    fig.update_yaxes(title="当月平均派息（基点 = 0.01%）")
    a, b = cal["美国基金"]["payout_bp"], cal["国家和地区基金"]["payout_bp"]
    return h2("真正按日历发生的事：派息") + chart(
        "各月派息（总回报减价格回报，到 2025-09-30 的平均）",
        fig,
        "每根柱是该组基金在这个月平均派出的金额占价格的比例。",
        f"美国基金按季度派（3、6、9、12 月各约 {a[2]:.0f}、{a[5]:.0f}、{a[8]:.0f}、{a[11]:.0f} 个基点），"
        f"国家基金多是半年派（6 月约 {b[5]:.0f}、12 月约 {b[11]:.0f} 个基点）。这是确定的日历规律，"
        "但总回报已经包含它：价格跌多少、现金就到手多少，本身不是可赚的钱。",
        300,
    )


def sec_activity(s) -> str:
    cal = s["calendar"]
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.14,
        subplot_titles=("实际波动率（相对当年平均）", "成交金额（相对当年平均）"),
    )
    for g in GROUP_COLOR:
        for row, key in ((1, "vol"), (2, "dollar_volume")):
            fig.add_trace(
                go.Scatter(
                    x=MONTHS,
                    y=cal[g][key],
                    name=g,
                    legendgroup=g,
                    showlegend=row == 1,
                    mode="lines+markers",
                    line=dict(color=GROUP_COLOR[g], width=1.8),
                    hovertemplate="%{x}：%{y:.2f}<extra>" + g + "</extra>",
                ),
                row=row,
                col=1,
            )
    for row in (1, 2):
        fig.add_hline(
            y=1.0, line=dict(color=GREY, width=1, dash="dash"), row=row, col=1
        )
    a = cal["全部"]
    v, d = a["vol"], a["dollar_volume"]
    vm, dm, high = a["vol_mean"], a["dollar_volume_mean"], a["august_high_years"]
    age = a["december_dollar_volume_by_age"]
    top = "、".join(str(x["year"]) for x in high if x["rank_in_year"] == 1)
    for row, key in ((1, "vol"), (2, "dollar_volume")):
        fig.add_trace(
            go.Scatter(
                x=MONTHS,
                y=a[f"{key}_mean"],
                name="全部基金：均值",
                legendgroup="mean",
                showlegend=row == 1,
                mode="lines+markers",
                line=dict(color=INK, width=1.6, dash="dot"),
                hovertemplate="%{x}：%{y:.2f}<extra>全部基金均值</extra>",
            ),
            row=row,
            col=1,
        )
    return h2("波动和成交的季节性") + chart(
        "各月的波动率与成交金额（到 2025-09-30；彩线是各组的中位数，黑点线是全部基金的均值）",
        fig,
        "每个数是“这个月 ÷ 这只基金当年的平均”。彩线看平常的年份：这个比值偏斜，所有月份的中位数本来就只有 "
        f"{a['vol_all_months_median']:.2f}（成交 {a['dollar_volume_all_months_median']:.2f}），中位数要和它比，不是和 1 比。"
        "黑点线是均值，和 1（灰虚线）比，把出事的年份也算进去。",
        f"<b>平常的年份</b>里 8 月和 12 月偏平静（中位数 {v[7]:.2f}、{v[11]:.2f}，所有月份 {a['vol_all_months_median']:.2f}）。"
        f"但<b>8 月平均并不更平静</b>（均值 {vm[7]:.2f}，标准误 {a['vol_mean_se'][7]:.2f}）：{a['vol_years']} 年里有 {len(high)} 年 8 月比当年平均高 20% 以上"
        f"（{'、'.join(str(x['year']) for x in high)}），其中 {top} 年的 8 月是全年最剧烈的月份。淡季不等于安全。"
        f"成交在 7、8 月确实清淡（均值 {dm[6]:.2f}、{dm[7]:.2f}；中位数 {d[6]:.2f}、{d[7]:.2f}）。"
        f"成交均值 12 月高到 {dm[11]:.2f}，不是 12 月交易旺，是新基金还在长大，年底自然比年初多："
        f"上市后第一个完整年 {age[0]['mean']:.2f}，第九年起只有 {age[-1]['mean']:.2f}。"
        "三组基金的中位数形状相近，是全市场一起的事，不提供基金之间的排序。",
        460,
        top=30,
    )


def sec_traits(s) -> str:
    t = s["traits"]
    groups = list(t["by_group"])
    colors = {"12-1 动量": BLUE, "对 SPY 的 beta": ORANGE, "波动率倒数": AQUA}
    fig = go.Figure()
    for k, color in colors.items():
        fig.add_trace(
            bars(
                groups, [t["by_group"][g][k] for g in groups], k, color, fmt="%{y:+.3f}"
            )
        )
    fig.update_yaxes(title="横向排序相关", range=[-0.2, 0.2])
    p = t["persistence"]["mean_rank_corr"]
    return h2("得分是不是别的东西换了个名字") + chart(
        "得分与常见特征的排序相关（月末平均，到 2025-09-30）",
        fig,
        "±1 = 次序完全相同或相反；0 = 毫无关系。",
        f"全部接近零：它既不是动量，也不是高低 beta 或低波动（这三样合起来只能解释约 {1 - t['residual_share']:.0%}）。"
        f"排名换得很快（相邻月相关 {p['1']:.2f}），隔 12 个月又几乎一样（{p['12']:.2f}，因为用的往年窗口绝大部分相同）。"
        "所以它是独立的东西，只是这个东西对下月没有预测力。",
        320,
    )


def sec_states(s) -> str:
    mc = s["macro"]
    labels = list(mc)
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=False,
        vertical_spacing=0.3,
        subplot_titles=("得分离散度 ÷ 对照离散度", "下月收益离散度 ÷ 得分离散度"),
    )
    short = ["衰退", "高通胀", "SPY高波动", "熊市", "VIX&gt;25"]
    short = [x.replace("&gt;", ">") for x in short]
    for row, key in ((1, "ratio"), (2, "later_over_score")):
        for part, name, color in (("inside", "状态内", ORANGE), ("outside", "状态外", GREY)):
            fig.add_trace(
                go.Bar(
                    x=short,
                    y=[mc[x][f"{key}_{part}"] for x in labels],
                    name=name,
                    marker_color=color,
                    showlegend=row == 1,
                    legendgroup=name,
                    hovertemplate="%{x}：%{y:.2f}<extra>" + name + "</extra>",
                ),
                row=row,
                col=1,
            )
    rows = [
        [
            x,
            mc[x]["months_inside"],
            f"{mc[x]['ratio_inside']:.2f} / {mc[x]['ratio_outside']:.2f}",
            f"{mc[x]['noise2_inside']:.2f} / {mc[x]['noise2_outside']:.2f}",
            f"{mc[x]['later_over_score_inside']:.2f} / {mc[x]['later_over_score_outside']:.2f}",
        ]
        for x in labels
    ]
    return (
        h2("换个经济环境会不会有")
        + chart(
            "五种环境内外的对比（月末，2005-01 到 2025-09）",
            fig,
            "上图：得分相对对照有没有变大（大于 1 才算有东西）。下图：下个月实际收益的横向差距是得分差距的几倍"
            "（越大，日历那点差别越被淹没）。下图只看差距大小，不把得分和收益配对。",
            "上图五种环境里都在 1 附近，没有哪种环境让日历冒出来。下图在熊市、衰退、高波动时明显更高：" "这些时候即使有日历规律，也更看不见。",
            460,
            top=30,
        )
        + table(
            "同一组数字（状态内 / 状态外）",
            ["环境", "月末数", "得分÷对照", "噪声单位平方（约 1 = 无日历）", "下月差距÷得分差距"],
            rows,
        )
    )


def sec_rows() -> str:
    res = load("eda_results.json")
    res = res if isinstance(res, list) else res.get("checks", res.get("results", []))
    zh = {
        "month_effects_beyond_chance": ("谁", "月份之间的差别超出运气（≥10% 的基金过 5% 门槛；≤5% 算没有）"),
        "calendar_score_beats_placebo": ("压力", "得分比对照拉得开（中位数比值 ≥1.1；≤1.0 算没有）"),
        "countries_carry_more_calendar": (
            "痕迹",
            "国家基金的日历部分比美国基金大（扣掉对照后 ≥0.2 个百分点且 t≥2；≤0 算没有）",
        ),
        "p7_score_rank_ic": ("回报", "得分能排出下月次序（≤0 算没有）"),
        "p7_score_rank_ic_countries": ("回报", "在国家基金上更强（≤0 算没有）"),
        "crash_swamps_the_season": ("失效条件", "熊市里日历被淹没（下月差距÷得分差距高出 ≥20%）"),
        "noise_dwarfs_the_season": ("失效条件", "高波动时日历被淹没（同上）"),
        "us_baskets_share_one_calendar": ("失效条件", "美国基金共用一个日历（比值比国家基金低 ≥0.05）"),
        "season_fades_after_2021": ("失效条件", "2021 年以后消退（比值下降 ≥0.05）"),
    }
    word = {"holds": "成立", "refuted": "<b>不成立</b>", "undecided": "说不清"}
    worry = {"holds": "发生了", "refuted": "没有发生", "undecided": "说不清"}
    value = {
        "month_effects_beyond_chance": lambda n: f"{n['share']:.0%}（{n['funds_p_below_005']}/{n['funds']}）",
        "calendar_score_beats_placebo": lambda n: f"{n['median_ratio']:.2f}（按原文算法 {n['median_ratio_as_written']:.2f}）",
        "countries_carry_more_calendar": lambda n: f"{n['net_pp']:+.2f} 个百分点（t {n['net_t']:.1f}；原文算法 {n['as_written_pp']:+.2f}）",
        "p7_score_rank_ic": lambda n: f"{n['ic_mean']:+.3f}（t {n['t']:.2f}）",
        "p7_score_rank_ic_countries": lambda n: f"{n['ic_mean']:+.3f}（t {n['t']:.2f}）",
        "crash_swamps_the_season": lambda n: f"{n['relative']:+.0%}",
        "noise_dwarfs_the_season": lambda n: f"{n['relative']:+.0%}",
        "us_baskets_share_one_calendar": lambda n: f"美国 {n['us']:.2f}，国家 {n['countries']:.2f}",
        "season_fades_after_2021": lambda n: f"之后 {n['inside']:.2f}，之前 {n['outside']:.2f}",
    }
    rows = []
    for r in res:
        key = r.get("check") or r.get("name")
        rows.append(
            [
                zh[key][0],
                zh[key][1],
                value[key](r["numbers"]),
                (worry if zh[key][0] == "失效条件" else word)[r["status"]],
            ]
        )
    return (
        h2("事先写好的九条")
        + table("看数据之前提交的对照表和结果", ["环节", "要看到什么", "数字", "结果"], rows, tight=False)
        + "<p class='small'>跑数据之前改过两处并已注明日期提交：原文写法下，第 2 条在完全没有日历规律的假数据上也会得到 1.41"
        "（两个对照先平均再求离散度，噪声自然变小），第 3 条只因为国家基金波动大就会偏正。改后的算法在假数据上分别是 0.98 和 −0.01，"
        "原文算法的数字仍并列给出。注意第 2、3 条看不见“每个月都有”的日历规律，能看见它的是上面那两次预测力检查。</p>"
    )


def sec_limits(s) -> str:
    p1 = s["p1"]
    d = p1["drift_days"]
    return (
        h2("这份结果能说到哪一步") + "<ul>"
        f"<li><b>历史短。</b>月末有得分的基金从 {p1['names_first']} 只增加到 {p1['names_last']} 只，往年数中位数从 "
        f"{p1['years_median_first']:.0f} 年到 {p1['years_median_last']:.0f} 年。结论是“用这点历史排不出来”，不是“世上没有季节性”。</li>"
        "<li><b>只有活到今天的基金。</b>清盘的基金不在库里。</li>"
        "<li><b>日期会漂。</b>得分按每 252 个交易日往回数一年，实际一年约 251.7 个交易日，最早的窗口偏离同一日历日期："
        f"10 年前中位偏 {abs(d['10']['median_days']):.0f} 天，20 年前中位偏 {abs(d['20']['median_days']):.0f} 天"
        f"（95% 在 {d['20']['p95_abs_days']:.0f} 天以内）。得分沿用旧定义，没有改。</li>"
        "<li><b>分不出是哪类事件。</b>即使某个月有差别，也不知道是税务、派息、财报还是指数调整造成的。</li>"
        f"<li><b>极端情形</b>（大跌时这 77 只基金怎样一起动）在<a href='{LINKED_PAGE}'>关联篮子那张页面</a>里看过，这里不重复。</li>"
        "</ul>"
        + h2("建议")
        + "<p>关闭这张卡，不写规格、不做试验。原来的经济故事是“各市场在一年不同时段承担的风险不同，所以同一时段的回报会重复”；"
        "在这批基金、这段历史上，既看不到月份差别超出运气，也看不到它对下月排序有用。能让结论改变的只有两样："
        "长得多的指数历史（库里没有），或者个股层面（文献里效果最明显的地方，库里没有带退市股的个股历史）。两样都不建议现在去做。</p>"
        "<p class='small'>数据：研究库里 yfinance 的 ETF 日线（77 只股票基金，总回报含派息；数据检查过，有小问题但可以用，2026-11-18 确认（含与 IBKR 的交叉核对）），"
        "FRED 的 CPI 与 VIX（按发布时间对齐），NBER 衰退日期（nber.org，引用须注明来源）。预测力检查只用到 2021-12-31；"
        "其余描述到 2025-09-30。</p>"
    )


def build() -> Path:
    s = load("survey_results.json")
    looks = {r["look_id"]: r for r in load("p7_looks.json") if r.get("recorded")}
    split = load("p7_split.json")
    body = [
        sec_looks(looks, split),
        sec_placebo(s, s["time"]),
        sec_years(s),
        sec_map(s),
        sec_month_p(s),
        sec_payout(s),
        sec_activity(s),
        sec_traits(s),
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
        "<title>IDEA-069 日历季节性 · 数据探索</title>"
        f"<style>{CSS}</style>{mathjax}{plotly_script()}</head><body>"
        "<h1>往年同一个月涨得多的市场，今年这个月还会涨得多吗（IDEA-069）· 数据探索</h1>"
        "<p class='sub'>2026-12-22 · 77 只股票基金 · 预测力检查到 2021-12-31，描述到 2025-09-30 · 这是探索页，不是回测报告</p>"
        + conclusion(s, looks, split)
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
