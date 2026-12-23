"""G264 page: 跌后涨回的月份 (IDEA-091), the data exploration (DX178). 2026-12-22, researcher session
rf-team-g160-bond-state (Claude).

Every number on the page is computed here or in falls.py; the verdicts of the checks come from eda_results.json.
Lake only, nothing after 2025-09-30, nothing before 1993. No return of the core with the rule is computed or drawn, and
no later return is grouped by the rule or the kind of fall; later volatility is. No VIX or VIX3M value is written.

Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-13_eda_won_back_falls/build_page.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import falls as F  # noqa: E402

OUT = HERE / "2026-12-22_IDEA-091_跌后涨回的月份_数据探索.html"

INK, BLUE, RED, GREY, AMBER, GREEN = (
    "#1f2328",
    "#0969da",
    "#cf222e",
    "#8c959f",
    "#bf8700",
    "#1a7f37",
)
SHORT_NAME = {
    "SPY": "SPY 标普 500",
    "LQD": "LQD 投资级公司债",
    "HYG": "HYG 高收益债",
    "EMB": "EMB 新兴市场债",
    "TIP": "TIP 通胀保值债",
    "IEF": "IEF 7–10 年国债",
    "GLD": "GLD 黄金",
    "core": "底仓核心",
}
ORDER = F.ASSETS + ["core"]
CASES = {
    "2008-09-30": "2008 年 9 月",
    "2008-10-31": "2008 年 10 月",
    "2020-03-31": "2020 年 3 月",
    "2022-05-31": "2022 年 5 月",
}

_fig = [0]
_tab = [0]
_toc: list = []


def pct(x, d: int = 1) -> str:
    return "—" if x is None or pd.isna(x) else f"{x * 100:.{d}f}%"


def num(x, d: int = 2) -> str:
    return "—" if x is None or pd.isna(x) else f"{x:.{d}f}"


def h2(n: int, title: str) -> str:
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def table(title, head, rows, how, means) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
        f"</table></div><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def chart(title, fig, how, means, height, legend=True, top=10, bottom=36) -> str:
    """The legend sits above the plot, so that it never lies over dates or turned names."""
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        margin=dict(l=8, r=8, t=max(top, 48) if legend else top, b=bottom),
        height=height,
        showlegend=legend,
        legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom"),
        hovermode="closest",
    )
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


def results() -> dict:
    return {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}


class Data:
    """Everything more than one section reads."""

    def __init__(self):
        self.d = d = F.load(None)
        self.R = results()
        self.f = F.forecasts(None)
        self.months = d.months[~d.months["discovery"]]
        self.falls = self.months[self.months["falls"]]
        self.won = self.months[self.months["won"]]
        self.other = self.months[self.months["other_fall"]]
        self.asset = {a: F.asset_months(d, a) for a in F.ASSETS}
        self.asset["core"] = pd.DataFrame(
            {
                "fall": d.months["fall"],
                "back": d.months["back"],
                "discovery": d.months["discovery"],
                "falls": d.months["falls"],
            }
        )
        self.persist = F.persistence(d)
        self.core_daily = pd.concat(
            [F.held(d, d.full, r["t_prev"], t) for t, r in d.months.iterrows()]
        )
        level = pd.Series(
            {
                t: F.vol(F.risk_series(d, r["t_prev"]).loc[: r["t_prev"]].tail(F.COV))
                for t, r in self.months.iterrows()
            }
        )
        self.all_paths = {
            "core": F.vol_after(d, self.core_daily, self.months, level)[0]
        }
        for a in F.ASSETS:
            m = self.asset[a][~self.asset[a]["discovery"]]
            self.all_paths[a] = F.vol_after(d, d.ret[a], m, m["level"])[0]
        ratio = {}
        for t, r in self.months.iterrows():
            p = F.risk_series(d, r["t_prev"])
            after = p.loc[p.index > t]
            if len(after) >= F.SHORT:
                ratio[t] = F.vol(after.iloc[: F.SHORT]) / F.vol(p.loc[:t].tail(F.COV))
        self.ratio = pd.Series(ratio)  # next quarter over the usual window
        self.book = F.book_risk(d)
        self.stake = F.at_stake(d)


# ---------------------------------------------------------------------------------------------------------- the top
def head_box(X) -> str:
    n = X.R["trace_better_forecast"]["numbers"]
    after = F.after_vs_window(X.d)
    a, b = after.loc["大跌月之后"], after.loc["其他月份之后"]
    march = X.d.months.loc["2020-03-31"]
    return (
        "<div class='box'><b>结论（先看这里）</b>"
        "<p><b>建议关闭这张卡</b>（把握较高，两条事先写的线都没过）。跌后涨回一半，不能说明风险过去了："
        "大跌之后的波动通常比一年窗口说的<b>更高</b>，把那个月从窗口里拿掉只会估得更低。</p><ol>"
        f"<li><b>预测更差：</b>把涨回的月份拿掉，只有 {pct(n['won_share'], 0)} 的情况预测更准（线是超过 50%）；"
        f"没涨回的大跌月拿掉更差（{pct(n['other_share'], 0)}）。</li>"
        f"<li><b>大跌后风险偏高：</b>下一季波动高于窗口的次数，大跌月之后 {pct(a['下一季：高于原窗口的比例'], 0)}"
        f"（中位 {a['下一季：中位数']:.2f} 倍），其他月份之后 {pct(b['下一季：高于原窗口的比例'], 0)}（{b['下一季：中位数']:.2f} 倍）。</li>"
        f"<li><b>拿掉几乎没有分量：</b>仓位平均多 {X.stake['extra_share'] * 100:.1f} 个百分点，一年大约多赚 "
        f"{X.stake['bp_a_year'] / 100:.2f}%（事先要求至少 0.05%）。涨回的月份本来就小，跌幅中位数 {pct(X.won['fall'].median(), 2)}。</li>"
        f"<li><b>引出想法的那次碰不到：</b>2020 年 3 月核心跌 {pct(march['fall'], 2)}，月末只涨回 {pct(march['back'], 0)}，"
        "差一点到一半。</li></ol>"
        "<p class='small'>这是描述：没有做预测检验，没有算“加上规则以后赚多少”，这张卡没有回测报告。</p></div>"
    )


def provenance() -> str:
    return table(
        "数字是什么时候做的",
        ["内容", "性质", "何时做", "数据到"],
        [
            [
                "事先写的检查（第 4 节）",
                "新跑的描述性检查，规则在读数据前提交并推送",
                "计划 2026-12-13，补充和运行 2026-12-22",
                "2025-09-30",
            ],
            ["跌幅、波动、宏观分组（第 2、3、5 节）", "描述", "2026-12-22", "2025-09-30"],
            [
                "换涨回线、只去掉下跌那几天（表里注明“事后看”）",
                "事后看，不改结论；只看波动",
                "2026-12-22",
                "2025-09-30",
            ],
            ["组合仓位和波动（第 6 节）", "只用权重和波动，没有收益曲线", "2026-12-22", "2025-09-30"],
        ],
        "“事后看”是看到结果以后才做的比较，只能当线索。",
        "这页没有任何一个数来自记录过的回测。",
    )


def how_done(X) -> str:
    row = X.f.loc[pd.Timestamp("2022-05-31")]
    m = X.d.months.loc["2022-05-31"]
    e_u = abs(np.log(row["usual"] / row["short_real"]))
    e_w = abs(np.log(row["without"] / row["short_real"]))
    notation = [
        ["V<sub>s</sub>", "V", "核心在这个月内第 s 天的价值，上次调仓那天是 1", "无单位", "—"],
        [
            "F",
            "月内最深回撤",
            "从月内某个高点到之后最低点跌了几成",
            "%",
            f"2022 年 5 月：{pct(m['fall'], 2)}",
        ],
        [
            "H、L、E",
            "高点、低点、月末",
            "这次回撤的高点价值、低点价值，和调仓日的价值",
            "无单位",
            f"{m['high']:%m-%d} 到 {m['low']:%m-%d}",
        ],
        ["b", "涨回几成", "(E − L) ÷ (H − L)；大于 1 表示超过了原高点", "无单位", f"{num(m['back'])}"],
        [
            "N",
            "一个普通月",
            "目标年波动 2.1% ÷ √12",
            "%",
            f"{pct(F.NORMAL, 2)}",
        ],
        [
            "σ<sub>原</sub>",
            "西格玛 原",
            "过去 252 个交易日的年化波动（现在的做法）",
            "每年 %",
            f"{pct(row['usual'], 2)}",
        ],
        [
            "σ<sub>去</sub>",
            "西格玛 去",
            "同样取 252 天，但跳过刚过去那个月，用更早的日子补上",
            "每年 %",
            f"{pct(row['without'], 2)}",
        ],
        [
            "σ<sub>后</sub>",
            "西格玛 后",
            "调仓之后实际发生的波动：下 63 日，或第 64–252 日",
            "每年 %",
            f"下一季 {pct(row['short_real'], 2)}",
        ],
        [
            "e",
            "误差",
            "|ln(预测 ÷ 实际)|，ln 是自然对数；高估一倍和低估一半算一样大",
            "无单位",
            f"原 {num(e_u)}，去 {num(e_w)}",
        ],
    ]
    rows = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in notation
    )
    return (
        "<h2 id='how'>怎么做的</h2><ol>"
        "<li><b>被研究的账户：</b>草案底仓的核心。18 只 ETF 分五类（股票、利率、通胀、信用、商品），越颠的基金买得越少，五类资产各担差不多的风险，每月调一次。闲钱放短期国债。"
        "<details><summary>细节（点开）</summary>类内按过去 63 天波动的倒数分；类间用过去 252 天的协方差（做了收缩）让各类风险相当；"
        "整体调到年化 2.1% 波动，单只上限 25%，总敞口上限 1.5，没有趋势开关。</details></li>"
        "<li><b>样本：</b>2005-09 到 2025-09 共 241 个月；一个“月”是两次调仓之间的交易日。引出想法的 2008 年 9、10 月和 2020 年 3 月不计入任何检查，单独摆出来。</li>"
        "<li><b>规则：</b>月内最深回撤 F ≥ N，且到调仓日涨回 b ≥ 一半，这个月的日子就从 252 天窗口里去掉（这次和以后）。</li>"
        "<li><b>怎么判对错：</b>在调仓日只用当时的数据给两个预测（σ<sub>原</sub>、σ<sub>去</sub>），和之后的实际波动比误差 e；"
        "误差更小就记“更准”。事先写的线：涨回的月份里更准的要超过一半，且比没涨回的大跌月更常更准。另一条线：多出来的仓位一年至少值 5 个基点。</li>"
        "<li><b>对照：</b>一个常见的快估计（指数加权，半衰期 63 天），只摆出来看，不参与判定。</li></ol>"
        "<p class='formula'>F = max<sub>s</sub> (1 − V<sub>s</sub> / max<sub>u≤s</sub> V<sub>u</sub>)<br>"
        "b = (E − L) / (H − L)<br>去掉这个月 ⇔ F ≥ N 且 b ≥ ½（这个月跌得比平常一个月多，而且月末涨回一半以上，就不算它）<br>e = |ln(σ<sub>预测</sub> / σ<sub>后</sub>)|</p>"
        "<section class='notation'><h3>符号说明</h3><div class='wide'><table><thead><tr><th>符号</th><th>读法</th><th>意思</th>"
        f"<th>单位</th><th>例子（真实数据）</th></tr></thead><tbody>{rows}</tbody></table></div></section>"
        f"<p><b>一个完整例子（2022 年 5 月）。</b>核心月内跌了 {pct(m['fall'], 2)}（超过一个普通月 {pct(F.NORMAL, 2)}），"
        f"月末涨回 {pct(m['back'], 0)}，按规则去掉。原窗口预测 {pct(row['usual'], 2)}，去掉后预测 {pct(row['without'], 2)}，"
        f"下一季实际 {pct(row['short_real'], 2)}。两个误差是 {num(e_u)} 和 {num(e_w)}：去掉反而更差，记“不准”。</p>"
    )


# -------------------------------------------------------------------------------------------------------- sections
def failure(X) -> str:
    n = X.R["trace_better_forecast"]["numbers"]
    march = X.d.months.loc["2020-03-31"]
    x = X.f.loc[pd.Timestamp("2020-03-31")]
    sep, octo = X.f.loc[pd.Timestamp("2008-09-30")], X.f.loc[pd.Timestamp("2008-10-31")]
    big = X.ratio.reindex(X.falls.index).dropna()
    calm = X.ratio.reindex(X.months[~X.months["falls"]].index).dropna()
    alt = F.alternatives(X.d)
    rows = [
        [
            name,
            int(r["涨回组月份"]),
            pct(r["涨回组更准的比例"], 0),
            int(r["其他大跌组月份"]),
            pct(r["其他大跌组更准的比例"], 0),
            pct(r["涨回组更准的比例（只到 2021-12）"], 0),
            pct(r["其他大跌组更准的比例（只到 2021-12）"], 0),
        ]
        for name, r in alt.iterrows()
    ]
    return (
        "<h2 id='fail'>失败复盘：为什么没过</h2>"
        "<h3>断在哪一环</h3>"
        "<p>卡片的链条是：急跌时大家被迫卖 → 价格跌过头 → 月末涨回一半，说明卖压过去了 → 这个月不该再算进风险。"
        f"<b>断在第三到第四步</b>：价格涨回来，之后的风险并没有变小。去掉涨回月后预测更准的比例只有 {pct(n['won_share'], 0)}"
        "（线是超过 50%）；仓位上的差别一年只值 "
        f"{X.stake['bp_a_year']:.1f} 个基点（线是 5）。</p>"
        "<h3>数据里为什么（逐个看）</h3><ul>"
        f"<li><b>大跌之后风险偏高，不偏低。</b>下一季波动高于一年窗口的比例，大跌月之后 {pct((big > 1).mean(), 0)}"
        f"（中位 {big.median():.2f} 倍），其他月份之后 {pct((calm > 1).mean(), 0)}（{calm.median():.2f} 倍）。"
        "再拿掉大跌的日子，是把本来就偏低的估计压得更低。</li>"
        f"<li><b>涨回的月份本来就小。</b>{len(X.won)} 个涨回月，跌幅中位数 {pct(X.won['fall'].median(), 2)}，最大 "
        f"{pct(X.won['fall'].max(), 2)}。拿掉一个月，预测只变约 4%，没有多少东西可还回来。</li>"
        f"<li><b>引出想法的 2020 年 3 月不算涨回。</b>核心跌 {pct(march['fall'], 2)}，月末涨回 {pct(march['back'], 0)}。"
        f"就算算它，下一季原窗口预测 {pct(x['usual'])} 对实际 {pct(x['short_real'])}，去掉后只有 {pct(x['without'])}；"
        f"只在第 64–252 日（实际 {pct(x['long_real'])}）去掉更近。</li>"
        f"<li><b>2008 年秋方向相反。</b>9、10 月涨回不到一半，规则不碰；若去掉会错得厉害：两个月末原窗口 {pct(sep['usual'])}、"
        f"{pct(octo['usual'])}，去掉后 {pct(sep['without'])}、{pct(octo['without'])}，下一季实际 {pct(sep['short_real'])}、"
        f"{pct(octo['short_real'])}。</li></ul>"
        "<h3>卡片里默认的选择，换掉会怎样（事后看，只看波动）</h3>"
        "<p>卡片默认了三件事：涨回一半这条线、拿掉整个月、解决办法是拿掉日子。同一批大跌月，各种做法比原窗口误差更小的比例：</p>"
        + table(
            "换一条线、换一种去法",
            [
                "做法",
                "涨回组月份",
                "涨回组更准",
                "另一组月份",
                "另一组更准",
                "涨回组（到 2021-12）",
                "另一组（到 2021-12）",
            ],
            rows,
            "最后两列只读到 2021 年底，之后的数据一点不碰。第一行是卡片的规则。",
            "凡是“去掉日子”的做法，更准的次数在两个样本里都不过半；涨回多少也没有稳定的信息（线提到三分之二或只去掉下跌那几天，"
            "涨回组并不明显比另一组好）。",
        )
        + "<h3>可以加什么（按可能性排序）</h3><ol>"
        "<li><b>不要任何“从窗口里去掉日子”的规则。</b>证据指向反面：一个普通月幅度的大跌之后，不管涨没涨回，风险倾向于高于一年窗口。</li>"
        "<li><b>大跌之后用更快的波动估计定仓</b>（把握低）。理由：波动扎堆，252 天的窗口升和降都慢。快估计更准的次数略过半，"
        "但平均误差几乎一样；IDEA-048 的两速估计在风险平价组合上的记录检验也没过（暂定）。现在不为它立卡。</li>"
        "<li><b>把涨回线降到三分之一好让 2020 年 3 月算进去：不建议</b>，预测仍在六成多的情况下更差。</li></ol>"
        "<p class='small'>更好的想法得说清楚哪一类大跌之后会变平静，用涨回以外的东西判断，而且要靠比现在这两次更多的危机来检验。</p>"
    )


def sec_cases(X) -> str:
    d = X.d
    colors = dict(zip(CASES, (RED, AMBER, INK, BLUE)))
    f = go.Figure()
    for t, label in CASES.items():
        m = d.months.loc[t]
        r = F.held(d, d.full, m["t_prev"], pd.Timestamp(t))
        value = 100 * np.concatenate([[1.0], np.cumprod(1.0 + r.to_numpy())])
        f.add_trace(
            go.Scatter(
                x=list(range(len(value))),
                y=value.round(3),
                name=label,
                line=dict(color=colors[t], width=2),
                mode="lines+markers",
                marker_size=4,
                customdata=[m["t_prev"].strftime("%Y-%m-%d")]
                + [x.strftime("%Y-%m-%d") for x in r.index],
                hovertemplate="%{customdata}：%{y:.2f}",
            )
        )
    f.update_yaxes(title_text="核心的价值（上次调仓日 = 100）")
    f.update_xaxes(title_text="这个月的第几个交易日")
    out = [
        h2(1, "一个真实的例子，再说规则") + "<p>一个按风险定大小的账户，靠过去一年的波动决定拿多少。一次急跌以后，这一年里都记着它，账户就一直小。"
        "<b>想法是：</b>如果月末已经涨回一半，说明卖压过去了，那这个月不该再算进风险里。下面是四个真实的月份。</p>",
        chart(
            "四个大跌月里核心的价值（含引出想法的那 3 个月）",
            f,
            "每条线从上次调仓日的 100 出发。看最低点在哪，月末回到了哪。",
            "2020 年 3 月跌得最深，月末涨回将近一半。2022 年 5 月跌得浅、涨回得多：规则会去掉它。2008 年两个月几乎没涨回：规则不碰。",
            340,
        ),
    ]
    f = go.Figure()
    for key, label, color in (
        ("usual", "原窗口预测", GREY),
        ("without", "去掉当月的预测", BLUE),
        ("short_real", "下一季实际", RED),
        ("long_real", "第 64–252 日实际", AMBER),
    ):
        y = [X.f.loc[pd.Timestamp(t), key] * 100 for t in CASES]
        f.add_trace(
            go.Bar(
                x=list(CASES.values()),
                y=np.round(y, 2),
                name=label,
                marker_color=color,
                hovertemplate="%{x}：%{y:.2f}%",
            )
        )
    f.update_yaxes(title_text="年化波动（%）")
    f.update_layout(barmode="group")
    x = X.f.loc[pd.Timestamp("2020-03-31")]
    y = X.f.loc[pd.Timestamp("2008-09-30")]
    out.append(
        chart(
            "这四个月末：两个预测和之后实际（含引出想法的那 3 个月）",
            f,
            "灰、蓝是调仓日当时能算出的两个预测，红、橙是后来发生的。预测和红柱越接近越好。",
            f"2020 年 3 月，原窗口 {pct(x['usual'])}，下一季正好 {pct(x['short_real'])}；去掉当月只有 {pct(x['without'])}。"
            f"不过再往后（第 64–252 日，{pct(x['long_real'])}）反而去掉的更近。2008 年 9 月末两个预测都远低于实际（{pct(y['short_real'])}）。",
            340,
        )
    )
    return "".join(out)


def sec_falls(X) -> str:
    out = [h2(2, "月内的大跌长什么样")]
    out.append("<p>每个资产用自己的尺子：月内最深回撤达到它当时的一个普通月（过去一年波动 ÷ √12）算一次大跌；核心用 0.61%。</p>")
    f = go.Figure()
    for a in ORDER:
        m = X.asset[a]
        m = m[~m["discovery"].astype(bool)]
        f.add_trace(
            go.Box(
                y=(m["fall"] * 100).round(2),
                name=SHORT_NAME[a],
                marker_color=INK if a == "core" else BLUE,
                marker_size=3,
                boxpoints="outliers",
            )
        )
    f.update_yaxes(title_text="月内最深回撤（%）")
    f.update_xaxes(tickangle=-45)
    out.append(
        chart(
            "每个月内最深跌了多少：全部月份（不含引出想法的那 3 个月）",
            f,
            "箱子是中间一半的月份，横线是中位数，点是离群月。所有资产同一刻度。",
            "核心是分散的、还调到 2.1% 的波动，跌得比单个资产浅得多。股票和黄金的月内回撤最深，长尾也最长。",
            380,
            legend=False,
        )
    )
    rows, buckets = [], {}
    for a in ORDER:
        m = X.asset[a]
        m = m[~m["discovery"].astype(bool)]
        big = m[m["falls"].astype(bool)]
        back = big["back"].astype(float)
        buckets[a] = [
            float((back < 0.1).mean()),
            float(((back >= 0.1) & (back < 0.5)).mean()),
            float(((back >= 0.5) & (back < 1)).mean()),
            float((back >= 1).mean()),
        ]
        rows.append(
            [
                SHORT_NAME[a],
                len(m),
                len(big),
                pct(len(big) / len(m), 0),
                pct(big["fall"].astype(float).median(), 2),
                pct(m["fall"].astype(float).max(), 1),
                pct((back >= 0.5).mean(), 0),
            ]
        )
    out.append(
        table(
            "大跌的频率、深度和涨回（不含引出想法的那 3 个月）",
            ["资产", "月份数", "大跌月", "占比", "大跌月跌幅中位数", "最深", "月末涨回过半"],
            rows,
            "“涨回过半”是大跌月里月末涨回一半以上的比例。",
            "多数资产有三到四成的大跌在月末涨回过半，黄金只有两成多。涨回过半是常见事，不是稀有信号。",
        )
    )
    f = go.Figure()
    labels = ["几乎没涨回（<10%）", "涨回 10%–50%", "涨回过半", "超过原高点"]
    for i, (label, color) in enumerate(zip(labels, (RED, "#e8b4b8", "#9ec5f4", BLUE))):
        f.add_trace(
            go.Bar(
                x=[SHORT_NAME[a] for a in ORDER],
                y=[round(buckets[a][i] * 100, 1) for a in ORDER],
                name=label,
                marker_color=color,
                hovertemplate="%{x}：%{y:.0f}%",
            )
        )
    f.update_layout(barmode="stack")
    f.update_yaxes(title_text="占大跌月的比例（%）")
    f.update_xaxes(tickangle=-45)
    out.append(
        chart(
            "大跌月到月末涨回了多少（不含引出想法的那 3 个月）",
            f,
            "每根柱加起来是 100%。蓝色两段是涨回过半。",
            "各资产形状差不多：两成多到三成多几乎没涨回。",
            400,
        )
    )
    rows = []
    for a in ORDER:
        if a == "core":
            x = X.core_daily
        else:
            x = X.d.ret[a]
        mm = []
        for t, r in X.d.months.iterrows():
            s = x.loc[(x.index > r["t_prev"]) & (x.index <= t)]
            if len(s) and s.notna().all():
                mm.append(float(np.prod(1.0 + s.to_numpy()) - 1.0))
        s = pd.Series(mm)
        rows.append(
            [
                SHORT_NAME[a],
                len(s),
                num(s.skew()),
                num(s.kurt(), 1),
                pct(s.quantile(0.01)),
                pct(s.quantile(0.05)),
            ]
        )
    out.append(
        table(
            "月收益的分布，全部月份（含引出想法的那 3 个月）",
            ["资产", "月份数", "偏度", "超额峰度", "最差 1%", "最差 5%"],
            rows,
            "偏度为负表示大跌多于大涨；超额峰度越高，极端月份越多（正态分布是 0）。",
            "公司债和新兴市场债的尾部明显厚于国债和黄金；核心分散后尾部小，但仍偏左。",
        )
    )
    return "".join(out)


def path_stats(paths: pd.DataFrame):
    q = paths.quantile([0.25, 0.5, 0.75])
    return q.loc[0.25].to_numpy(), q.loc[0.5].to_numpy(), q.loc[0.75].to_numpy()


def sec_persist(X) -> str:
    out = [h2(3, "大跌以后波动多久才降下来")]
    out.append(
        "<p>对每次大跌，从那个月末起往后 252 天，算每天的 21 日波动，除以大跌前一年的波动。1.0 表示回到原来的水平。"
        "灰线是同样算法在<b>全部</b>月份上的中位数，用来对照：平常月份这个比值本来就略低于 1（波动有长尾，多数时候在均值以下）。</p>"
    )
    grid = make_subplots(
        4,
        2,
        subplot_titles=[SHORT_NAME[a] for a in ORDER],
        shared_yaxes=True,
        shared_xaxes=True,
        vertical_spacing=0.07,
        horizontal_spacing=0.04,
    )
    for i, a in enumerate(ORDER):
        at = dict(row=i // 2 + 1, col=i % 2 + 1)
        lo, med, hi = path_stats(X.persist[a][0])
        base = X.all_paths[a].median().to_numpy()
        xs = list(range(len(med)))
        for y, name, line, show in (
            (hi, "大跌后：上下四分位", dict(color=BLUE, width=1, dash="dot"), i == 0),
            (lo, "大跌后：下四分位", dict(color=BLUE, width=1, dash="dot"), False),
            (med, "大跌后：中位数", dict(color=BLUE, width=2), i == 0),
            (base, "全部月份：中位数", dict(color=GREY, width=1.6), i == 0),
        ):
            grid.add_trace(
                go.Scatter(x=xs, y=y.round(3), name=name, line=line, showlegend=show),
                **at,
            )
        grid.update_yaxes(range=[0.4, 2.05], **at)
        grid.add_hline(y=1.0, line=dict(color=INK, width=0.6), **at)
    grid.update_annotations(font=dict(size=11, color=INK))
    out.append(
        chart(
            "大跌之后的波动 ÷ 大跌之前一年的波动（不含引出想法的那 3 个月）",
            grid,
            "横轴是月末之后第几个交易日；蓝线高于灰线，说明大跌之后比平时更颠。八张小图同一刻度。",
            "头一个月多数资产比大跌前高，两三个月后回到大跌前附近（1.0）；IEF 和黄金起点几乎不高。但除黄金和核心外，蓝线一整年都在灰线之上：回到原水平以后，仍比平常月份之后颠。核心的蓝线大约半年后不再高于灰线。",
            900,
            top=70,
        )
    )
    rows = []
    for a in ORDER + ["core_all_six", "core_rest"]:
        paths, t = X.persist[a]
        half = t["half"].dropna()
        name = SHORT_NAME.get(a) or ("核心：六类全跌" if a == "core_all_six" else "核心：没有全跌")
        rows.append(
            [
                name,
                len(t),
                F.years(t.index),
                num(t["start"].median()),
                len(half),
                f"{half.median():.0f}",
                f"{half.quantile(.25):.0f}–{half.quantile(.75):.0f}",
                pct((half >= F.LONG).mean(), 0),
            ]
        )
    out.append(
        table(
            "多余的波动多快降一半（不含引出想法的那 3 个月）",
            [
                "范围",
                "大跌次数",
                "相隔一年以上的组数",
                "月末时的比值（中位）",
                "其中月末高于原水平",
                "降一半用的天数（中位）",
                "四分位",
                "一年没降一半",
            ],
            rows,
            "“降一半”只对月末比值大于 1 的那些次算。事件之间会重叠，看“组数”更接近独立次数。",
            "多余的波动通常两三周就降一半，但降一半之后仍可能高于平时（看上面的图）。",
        )
    )
    f = go.Figure()
    for a, label, color in (
        ("core_all_six", "核心：六类全跌", RED),
        ("core_rest", "核心：没有全跌", BLUE),
    ):
        lo, med, hi = path_stats(X.persist[a][0])
        f.add_trace(go.Scatter(y=med.round(3), name=label, line=dict(color=color)))
    f.add_trace(
        go.Scatter(
            y=X.all_paths["core"].median().to_numpy().round(3),
            name="全部月份",
            line=dict(color=GREY),
        )
    )
    f.add_hline(y=1.0, line=dict(color=INK, width=0.6))
    f.update_yaxes(title_text="波动 ÷ 之前一年")
    f.update_xaxes(title_text="月末之后第几个交易日")
    six, rest = X.persist["core_all_six"][1], X.persist["core_rest"][1]
    out.append(
        chart(
            "核心：一起跌和不一起跌（中位数，不含引出想法的那 3 个月）",
            f,
            "红线是六类资产全都下跌的大跌月，蓝线是其余大跌月。",
            f"一起跌的时候，波动停在高位更久（降一半的中位天数 {six['half'].median():.0f} 对 {rest['half'].median():.0f}）。"
            f"样本只有 {len(six)} 次对 {len(rest)} 次，分散在 {F.years(six.index)} 组里，只当线索。",
            340,
        )
    )
    return "".join(out)


def sec_check(X) -> str:
    R, f = X.R, X.f
    n = R["trace_better_forecast"]["numbers"]
    out = [h2(4, "决定性的检查，和事先写的几种失败情形")]
    f1 = go.Figure()
    groups = ["下一季（63 天）", "第 64–252 天", "两段平均"]
    for key, label, color in (("won", "涨回过半", BLUE), ("other", "没涨回过半", GREY)):
        y = [n[f"{key}_short_share"], n[f"{key}_long_share"], n[f"{key}_share"]]
        f1.add_trace(
            go.Bar(
                x=groups,
                y=[round(v * 100, 1) for v in y],
                name=label,
                marker_color=color,
                text=[f"{v:.0%}" for v in y],
                textposition="inside",
            )
        )
    f1.add_hline(y=50, line_dash="dot", line_color=INK)
    f1.update_yaxes(title_text="去掉当月后更准的比例（%）", range=[0, 65])
    f1.update_layout(barmode="group")
    out.append(
        chart(
            "去掉这个月，预测更准的情况占多少（不含引出想法的那 3 个月）",
            f1,
            "虚线是 50%：高于它才算“去掉更好”。蓝柱是规则会去掉的月份，灰柱是其他大跌月。",
            "六根柱都在虚线下面。涨回的月份比没涨回的略好，但两者都不如保留。",
            340,
        )
    )
    won = f[(f["group"] == "won") & ~f["discovery"]]
    labels = [f"{t:%Y-%m}" for t in won.index]
    f2 = go.Figure()
    for key, label, color, symbol in (
        ("usual", "原窗口预测", GREY, "circle"),
        ("without", "去掉当月的预测", BLUE, "diamond"),
        ("short_real", "下一季实际", RED, "x"),
    ):
        f2.add_trace(
            go.Scatter(
                x=labels,
                y=(won[key] * 100).round(2),
                name=label,
                mode="markers",
                marker=dict(color=color, size=9, symbol=symbol),
                hovertemplate="%{x}：%{y:.2f}%",
            )
        )
    f2.update_yaxes(title_text="年化波动（%）")
    f2.update_xaxes(tickangle=-90, type="category")
    out.append(
        chart(
            "每个涨回月：两个预测和下一季实际（不含引出想法的那 3 个月）",
            f2,
            "每一列是一个月末。灰点和蓝菱形几乎重叠，红叉是后来发生的。",
            "两个预测几乎一样（去掉一个月，预测的中位变化约 4%），红叉离它们的距离常常远大于两者之间的距离：误差主要来自之后的波动，不是窗口里这一个月。",
            360,
        )
    )
    rows = []
    for key, label in (("won", "涨回过半"), ("other", "没涨回过半")):
        for h, hl in (("short", "下一季"), ("long", "第 64–252 天")):
            rows.append(
                [
                    label,
                    hl,
                    int(n[f"{key}_{h}_n"]),
                    int(n[f"{key}_{h}_years"]),
                    pct(n[f"{key}_{h}_share"], 0),
                    num(n[f"{key}_{h}_error_usual"], 3),
                    num(n[f"{key}_{h}_error_new"], 3),
                ]
            )
    out.append(
        table(
            "决定性的数（不含引出想法的那 3 个月）",
            ["组", "时段", "月份", "相隔一年以上的组数", "去掉后更准", "原窗口平均误差", "去掉后平均误差"],
            rows,
            "误差 e = |ln(预测 ÷ 实际)|，越小越好。组数少，说明月份彼此靠得近、不独立。",
            "平均误差也没有改善。对照的快估计比原窗口更准的次数略过半（涨回月约 59%，其他大跌月 51%），平均误差和原窗口几乎一样。",
        )
    )
    f3 = go.Figure()
    for label, ids, color in (
        ("大跌月之后", X.falls.index, BLUE),
        ("其他月份之后", X.months[~X.months["falls"]].index, GREY),
    ):
        y = X.ratio.reindex(ids).dropna()
        f3.add_trace(
            go.Box(
                y=y.round(3),
                name=label,
                marker_color=color,
                boxpoints="all",
                marker_size=3,
            )
        )
    f3.add_hline(y=1.0, line_dash="dot", line_color=INK)
    f3.update_yaxes(
        title_text="下一季波动 ÷ 原窗口预测（对数刻度）",
        type="log",
        tickvals=[0.5, 0.7, 1, 1.5, 2, 3, 5],
    )
    a = X.ratio.reindex(X.falls.index).dropna()
    b = X.ratio.reindex(X.months[~X.months["falls"]].index).dropna()
    out.append(
        chart(
            "一年窗口估低了还是估高了（不含引出想法的那 3 个月）",
            f3,
            "大于 1 是实际比窗口高（估低了）。纵轴是对数刻度。",
            f"大跌月之后多数是估低了（{pct((a > 1).mean(), 0)}，中位 {a.median():.2f} 倍），平常月份之后估低的只有 {pct((b > 1).mean(), 0)}（中位 {b.median():.2f} 倍）。"
            "所以再去掉大跌的日子，方向正好反了。涨回过半的和没涨回的大跌月，中位数都是 1.10 倍。",
            380,
            legend=False,
        )
    )
    out.append("<p>换一条涨回线、换一种去法的对照，见前面的失败复盘（表 2）。</p>")
    rows = []
    for key, label, proxy in (
        ("fail_pause", "熊市里反弹只是喘口气", "标普从一年高点跌超 20%"),
        ("fail_rate_shock", "利率上行中的下跌反弹后继续", "10 年期国债收益率一季升 50 基点以上"),
        ("fail_vol_stays", "价格回来了，日波动没缩小", "VIX 高于 25"),
        ("fail_no_hedge", "之后股债一起跌", "股债相关为正"),
    ):
        k = R[key]["numbers"]
        rows.append(
            [
                label,
                proxy,
                int(k["inside_months"]),
                pct(k["inside_better_share"], 0),
                int(k["outside_months"]),
                pct(k["outside_better_share"], 0),
            ]
        )
    out.append(
        table(
            "卡片写的失败情形：涨回月里，状态内外去掉后更准的比例",
            ["情形", "代理指标", "状态内月份", "状态内更准", "状态外月份", "状态外更准"],
            rows,
            "事先没给这几行写推翻线，只记录。",
            "只有“波动没缩小”（VIX 高于 25）看得出差别：状态内明显更差。熊市只有 1 个涨回月，说不了任何话。",
        )
    )
    return "".join(out)


def sec_macro(X) -> str:
    d = X.d
    out = [h2(5, "经济周期、通胀、利率：大跌多不多，波动停多久")]
    m = d.months
    f = go.Figure()
    for label, mask, color in (
        ("涨回过半的大跌月", m["won"], BLUE),
        ("没涨回过半的大跌月", m["other_fall"], AMBER),
        ("其他月份", ~m["falls"], "#c9d1d9"),
    ):
        x = m[mask.astype(bool)]
        f.add_trace(
            go.Bar(
                x=x.index,
                y=(x["fall"] * 100).round(2),
                name=label,
                marker_color=color,
                width=25 * 86400000,
                hovertemplate="%{x|%Y-%m}：%{y:.2f}%",
            )
        )
    f.add_hline(y=F.NORMAL * 100, line_dash="dot", line_color=INK)
    # NBER recessions: the months after the peak through the trough, as falls.py marks them
    rec = d.states["nber"].reindex(m.index).fillna(0.0)
    start = None
    for t, v in rec.items():
        if v > 0 and start is None:
            start = m.loc[t, "t_prev"]
        if v <= 0 and start is not None:
            f.add_vrect(
                x0=start,
                x1=m.loc[t, "t_prev"],
                fillcolor="rgba(120,120,120,0.18)",
                line_width=0,
                layer="below",
            )
            start = None
    f.update_layout(barmode="overlay", bargap=0.0)
    f.update_yaxes(title_text="核心月内最深回撤（%）")
    out.append(
        chart(
            "核心每个月内最深跌了多少（含引出想法的那 3 个月）",
            f,
            "虚线是一个普通月（0.61%）。灰色带是 NBER 认定的衰退。最高的一根是 2020 年 3 月。",
            "大跌月分散在各个时期，衰退里更密，最高的两根（2008 年 10 月、2020 年 3 月）也在衰退里；但多数大跌发生在衰退之外。",
            340,
        )
    )
    states = (
        ("nber", "NBER 衰退"),
        ("cpi_rising", "通胀在上升"),
        ("rates_rising", "利率急升"),
        ("equity_bear", "股市熊市"),
    )
    half = X.persist["core"][1]["half"]
    rows = []
    for col, label in states:
        inside = X.months[X.months[col] > 0]
        outside = X.months[X.months[col] == 0]
        fi, fo = inside[inside["falls"]], outside[outside["falls"]]
        rows.append(
            [
                label,
                len(inside),
                f"{pct(inside['falls'].mean(), 0)}（{len(fi)} 次）",
                f"{pct(outside['falls'].mean(), 0)}（{len(fo)} 次）",
                f"{pct(fi['fall'].median(), 2)} / {pct(fo['fall'].median(), 2)}",
                f"{num(X.ratio.reindex(fi.index).median())} / {num(X.ratio.reindex(fo.index).median())}",
                f"{half.reindex(fi.index).median():.0f} / {half.reindex(fo.index).median():.0f}",
            ]
        )
    out.append(
        table(
            "按宏观状态分（不含引出想法的那 3 个月）",
            [
                "状态",
                "状态内月数",
                "大跌月占比（内）",
                "大跌月占比（外）",
                "跌幅中位数 内/外",
                "下一季波动÷窗口 内/外",
                "降一半天数 内/外",
            ],
            rows,
            "“内/外”两个数并排。状态按当时可知的数据判定；通胀和利率只分方向。降一半天数只算月末波动高于原水平的那些次。",
            "通胀上升、利率急升和衰退时大跌更常见。利率急升时大跌之后下一季更颠（1.30 倍对 1.03 倍）。衰退和熊市只有几次大跌，这两行的数不稳；衰退里大跌的跌幅中位数反而更小。",
        )
    )
    return "".join(out)


def sec_book(X) -> str:
    out = [h2(6, "放进组合里会怎样（只看仓位和波动，不看收益）")]
    with_, without = X.book["share_with"], X.book["share_without"]
    y0 = without.groupby(without.index.year).mean() * 100
    y1 = with_.groupby(with_.index.year).mean() * 100
    f = go.Figure()
    f.add_trace(
        go.Bar(x=y0.index.astype(str), y=y0.round(1), name="现在", marker_color=GREY)
    )
    f.add_trace(
        go.Bar(x=y1.index.astype(str), y=y1.round(1), name="加上规则", marker_color=BLUE)
    )
    f.update_layout(barmode="group")
    f.update_yaxes(title_text="投资比例，年平均（%）")
    f.update_xaxes(tickangle=-90, type="category")
    out.append(
        chart(
            "每年平均的投资比例（含引出想法的那 3 个月）",
            f,
            "两根柱越接近，规则越没分量。",
            "多数年份两根几乎一样高；差得明显的是 2006–2008、2011、2012、2017、2022、2025。",
            360,
        )
    )
    diff = (with_ - without) * 100
    f = go.Figure(
        go.Bar(
            x=diff.index,
            y=diff.round(2),
            marker_color=np.where(diff >= 0, BLUE, RED).tolist(),
            width=25 * 86400000,
            hovertemplate="%{x|%Y-%m}：%{y:.1f} 个百分点",
        )
    )
    f.update_yaxes(title_text="规则带来的仓位变化（百分点）")
    out.append(
        chart(
            "每个调仓日：加上规则比现在多投多少（含引出想法的那 3 个月）",
            f,
            "蓝色是规则让仓位更大，红色是更小。",
            f"平均多 {diff.mean():.1f} 个百分点，范围 {diff.min():.1f} 到 {diff.max():.1f}。负的那些是去掉日子后协方差的结构变了，总仓位反而略小。",
            300,
            legend=False,
        )
    )
    b = X.R["limits_bind"]["numbers"]
    v = X.book["vol"]
    out.append(
        table(
            "风险上限和实际波动",
            ["", "现在", "加上规则"],
            [
                ["单只 25% 上限起作用的调仓日", int(b["cap_without"]), int(b["cap_with"])],
                ["总敞口 1.5 倍上限起作用", int(b["gross_without"]), int(b["gross_with"])],
                ["实际年化波动", pct(v["without"], 2), pct(v["with"], 2)],
                ["目标", "2.10%", "2.10%"],
            ],
            f"一共 {int(b['rebalances'])} 个调仓日。“起作用”是指那天这个上限把仓位压低了。",
            f"单只上限在规则下更常起作用（多 {int(b['cap_with_only'])} 天是只在规则下才有）。实际波动高出 {(v['with'] - v['without']) * 1e4:.0f} 个基点："
            "多出来的仓位主要是多担一点风险，量很小。",
        )
    )
    return "".join(out)


def sec_overlap(X) -> str:
    red = F.redundancy(X.d)
    cut = F.slow_funds_cut(X.d)
    out = [h2(7, "和已经知道的状态重合多少")]
    rows = [
        [
            name,
            pct(r["涨回月：当月出现过"], 0),
            pct(r["全部月份：当月出现过"], 0),
            pct(r["涨回月：月末仍在"], 0),
            pct(r["全部月份：月末仍在"], 0),
        ]
        for name, r in red.iterrows()
    ]
    out.append(
        table(
            "涨回月里出现各种压力状态的比例（不含引出想法的那 3 个月）",
            ["状态", "涨回月：当月出现过", "所有月份", "涨回月：月末仍在", "所有月份"],
            rows,
            "只给比例。对比同一行里两组的差。",
            "涨回月里当月出现过倒挂、波动压力的比例高于平时；月末仍倒挂或仍在压力里的比例也高，但多数涨回月到月末指标已经回落。VIX 急升在月末和平常月份没有差别。",
        )
    )
    out.append(
        f"<p>涨回月的月末，组合本来就没降多少仓（中位数 {pct(cut['median_cut_usual'])}）。如果同时按另一张卡 IDEA-090 的办法给四只慢债券定仓，"
        f"同一批月份是 {pct(cut['median_cut_slow_sized'])}：几乎不变。</p>"
    )
    return "".join(out)


def sec_dates(X) -> str:
    d = X.d
    out = [h2(8, "名单，以及还不知道的事")]
    rows = []
    for t, r in d.months[d.months["falls"]].iterrows():
        kind = "涨回过半" if r["won"] else "没过半"
        if r["discovery"]:
            kind += "（引出想法的月份）"
        q = X.ratio.get(t)
        if r["discovery"] and t in X.f.index:
            q = X.f.loc[t, "short_real"] / X.f.loc[t, "usual"]
        rows.append(
            [
                f"{t:%Y-%m}",
                kind,
                pct(r["fall"], 2),
                pct(r["back"], 0),
                int(r["n_fell"]),
                num(q),
            ]
        )
    out.append(
        table(
            "全部大跌月（含引出想法的那 3 个月）",
            ["月份", "类别", "月内最深", "月末涨回", "六类里跌了几个", "下一季波动÷原窗口"],
            rows,
            "最后一列大于 1 表示下一季比窗口说的颠。“—”是后面还不够一个季度。",
            "没有哪一类大跌之后固定变平静：两类的最后一列都有大有小。",
        )
    )
    out.append(
        "<p><b>还不知道的：</b></p><ul>"
        "<li>样本里大的系统性抢现金只有两次（2008、2020），而且都不算进检查。</li>"
        "<li>这 18 只 ETF 里最晚的 2011-11 才上市，早年的核心是少几只的版本。</li>"
        "<li>没有看过规则对组合收益的影响：那要一次记账的检验，这一步不做。</li></ul>"
    )
    return "".join(out)


def sec_next(X) -> str:
    return (
        h2(9, "其他看到的（观察到，没有检验）和下一步")
        + "<ul><li>大跌之后下一季多半比窗口说的颠（中位 1.10 倍）。这指向“大跌后仓位应当更小”，和卡片的方向相反。"
        "但更快的波动估计在误差上没有明显赢过原窗口，按这个改仓位的把握不高。</li>"
        "<li>六类资产一起跌时，高波动停留更久（次数少，分散在少数几年里）。</li></ul>"
        "<ol><li>关闭这张卡（按事先写的规则）；不立试验。主管可以改判。</li>"
        "<li>不要再从“去掉某些日子”这个方向做文章。</li></ol>"
    )


CSS = """
body{font-family:-apple-system,"PingFang SC",sans-serif;color:#1f2328;margin:0 auto;max-width:900px;padding:12px 14px 60px;line-height:1.65;font-size:15px}
h1{font-size:22px;line-height:1.35}h2{font-size:18px;border-bottom:1px solid #d0d7de;padding-bottom:4px;margin-top:34px}h3{font-size:15px}
.sub{color:#57606a;font-size:13px}.box{border:2px solid #0969da;border-radius:10px;padding:8px 14px;background:#f6f8fa}
.box li{margin:6px 0}.small{color:#57606a;font-size:12px}.wide{overflow-x:auto;max-width:100%}
table{border-collapse:collapse;font-size:13px;margin:4px 0}th,td{border:1px solid #d0d7de;padding:4px 7px;vertical-align:top}
th{background:#f6f8fa;text-align:left}.cap{font-weight:600;margin:18px 0 4px;font-size:14px}
.how,.means{font-size:13.5px;margin:4px 0}.how{color:#57606a}
.formula{background:#f6f8fa;border-radius:8px;padding:8px 10px;overflow-x:auto;font-family:ui-serif,serif}
.toc a{display:inline-block;margin:2px 10px 2px 0;font-size:13.5px}
.plotly-graph-div{max-width:100%}
"""


def build() -> Path:
    X = Data()
    head = head_box(X)
    prov = provenance()
    fail = failure(X)
    how = how_done(X)
    body = [
        sec_cases(X),
        sec_falls(X),
        sec_persist(X),
        sec_check(X),
        sec_macro(X),
        sec_book(X),
        sec_overlap(X),
        sec_dates(X),
        sec_next(X),
    ]
    toc = (
        "<div class='toc'><b>目录</b><br><a href='#fail'>失败复盘</a> <a href='#how'>怎么做的</a>"
        + "".join(f"<a href='#s{n}'>{n} {t}</a>" for n, t in _toc)
        + "</div>"
    )
    html = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>IDEA-091 跌后涨回的月份 · 数据探索</title>"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<h1>大跌后已经涨回一半的月份，估计风险时能不能不算（IDEA-091）· 数据探索</h1><p>我们按过去一年的波动决定拿多少仓位；一次大跌会在这一年里一直压低仓位。</p>"
        "<p class='sub'>2026-12-22 · 数据到 2025-09-30 · 这是探索页，不是回测报告</p>"
        + head
        + prov
        + fail
        + toc
        + how
        + "".join(body)
        + "<p class='small'>数据：yfinance ETF 日线；FRED（DTB3、VIXCLS、VXVCLS、DGS10、CPIAUCSL）；衰退日期：NBER。</p></body></html>"
    )
    OUT.write_text(html + "\n")
    return OUT


if __name__ == "__main__":
    print(
        build(),
        f"{OUT.stat().st_size / 1024:.0f} KB",
        "figures",
        _fig[0],
        "tables",
        _tab[0],
    )
