"""G263 page: 慢债券按压力期波动定仓 (IDEA-090), the data exploration (DX178). 2026-12-22, researcher session
rf-team-g160-bond-state (Claude).

Every number on the page is computed here or in stress_vol.py; the verdicts of the checks come from eda_results.json.
Lake only, nothing after 2025-09-30, nothing before 1993. No return is sorted by something known earlier and no return
curve of the resized book is drawn.

Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-13_eda_stress_vol_sizing/build_page.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stress_vol as S  # noqa: E402

OUT = HERE / "2026-12-22_IDEA-090_按压力期波动定仓_数据探索.html"

INK, BLUE, RED, GREY, AMBER, GREEN = (
    "#1f2328",
    "#0969da",
    "#cf222e",
    "#8c959f",
    "#bf8700",
    "#1a7f37",
)
CN = {
    "LQD": "投资级公司债",
    "HYG": "高收益债",
    "EMB": "新兴市场债",
    "TIP": "通胀保值债",
    "SPY": "标普 500",
    "IEF": "7–10 年国债",
    "GLD": "黄金",
}
COLOR = {
    "LQD": "#0969da",
    "HYG": "#8250df",
    "EMB": "#bc4c00",
    "TIP": "#1a7f37",
    "SPY": "#57606a",
    "IEF": "#8c959f",
    "GLD": "#bf8700",
}
BAA_NOTE = "数据：穆迪 Baa 收益率，经 FRED（圣路易斯联储）；版权归穆迪"

_fig = [0]
_tab = [0]
_toc: list = []


def lab(t: str) -> str:
    return f"{t} {CN[t]}"


def pct(x, d: int = 1) -> str:
    return "—" if x is None or pd.isna(x) else f"{x * 100:.{d}f}%"


def num(x, d: int = 2) -> str:
    return "—" if x is None or pd.isna(x) else f"{x:.{d}f}"


def h2(n: int, title: str) -> str:
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def table(title, head, rows, how=None, means=None) -> str:
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    tail = (
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
        if how
        else ""
    )
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
        f"</table></div>{tail}"
    )


def chart(title, fig, how, means, height, legend=True, top=30, note="") -> str:
    _fig[0] += 1
    # turned names under the bars need the room below the axis: the legend then goes on top
    above = legend and fig.layout.xaxis.tickangle == -45
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        margin=dict(l=8, r=8, t=max(top, 44) if above else top, b=30),
        height=height,
        showlegend=legend,
        legend=(
            dict(orientation="h", y=1.03, x=0, yanchor="bottom")
            if above
            else dict(orientation="h", y=-0.14, x=0, yanchor="top")
        ),
        hovermode="closest",
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"displayModeBar": False, "responsive": True},
    )
    src = f"<p class='src'>{note}</p>" if note else ""
    return (
        f"<p class='cap'>图 {_fig[0]}　{title}</p>{div}{src}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def results() -> dict:
    return {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}


# ---------------------------------------------------------------------------------------------------------- the top
def head_box(d, R) -> str:
    q = S.ratio_by_percentile(d)
    p = q[q.q == 0.95].iloc[0]  # unrounded: the saved file keeps two decimals
    j = d.jump.reindex([pd.Timestamp("2008-08-29"), pd.Timestamp("2020-02-28")])
    runs = pd.concat(
        [j[["LQD", "HYG", "EMB"]].stack(), j.loc[["2020-02-28"], ["TIP"]].stack()]
    )
    liquid = j[S.LIQUID].stack()
    st = R["trace_standing_cut"]["numbers"]
    rb = R["rest_of_book"]["numbers"]
    rt = R["returns_paid_for_stress"]["numbers"]
    return (
        "<div class='box'><b>结论（先看这里）</b>"
        "<p>投资级公司债、高收益债、新兴市场债、通胀保值债这四只基金，只在两次抢现金（2008 年秋、2020 年春）前后，波动跳得远超股票和国债；平时的坏月份里并不特别。"
        "按各自历史最差一个季度定仓位，等于长期把它们砍到两成左右，所以我建议<b>关闭这张卡</b>（把握中等："
        "决定性的那一项是打平，见下）。</p><ol>"
        f"<li><b>决定性的检查打平：</b>最颠的那 5% 月份里，四只的波动跳到上一季的 {p['four']:.2f} 倍，股票、国债、黄金也是 "
        f"{p['liquid']:.2f} 倍，几乎一样（比值 {p['ratio']:.2f}；事先写的预期是至少 1.25，1.0 以下就算推翻）。</li>"
        f"<li><b>抢现金前则不同：</b>2008-08 和 2020-02 的月末之后，公司债、新兴市场债等波动是之前的 {runs.min():.0f} 到 "
        f"{runs.max():.0f} 倍，股票、国债、黄金 {liquid.min():.0f} 到 {liquid.max():.0f} 倍（2008 年的通胀保值债只有 "
        f"{j.loc['2008-08-29', 'TIP']:.1f} 倍）。但这种事窗口里只有两次。</li>"
        f"<li><b>规则几乎是固定低配：</b>权重平均只剩 {st['mean_g'] * 100:.0f}%（现在是 100%）。</li>"
        f"<li><b>省下的地方被股票补上：</b>股票在组合风险里从 {rb['stock_risk_share_before'] * 100:.0f}% 升到 "
        f"{rb['stock_risk_share_after'] * 100:.0f}%，现金从 {rb['cash_before'] * 100:.0f}% 升到 {rb['cash_after'] * 100:.0f}%。</li>"
        f"<li><b>四只基金的报酬确实薄：</b>每单位“压力波动”的超额收益 {rt['return_over_S_LQD']:.3f}–{rt['return_over_S_TIP']:.3f}，"
        f"标普 500 为 {rt['return_over_S_SPY']:.3f}。</li></ol>"
        "<p class='small'>这是描述：没有做任何预测检验，也没有画改过仓位的组合收益曲线。</p></div>"
    )


def provenance() -> str:
    return table(
        "数字是什么时候做的",
        ["内容", "性质", "何时做", "数据到"],
        [
            [
                "事先写的检查（第 7、8 节）",
                "描述性检查，规则在读数据前提交",
                "计划 2026-12-13，运行 2026-12-22",
                "2025-09-30",
            ],
            ["分布、尾部、宏观分组（第 3–6 节）", "描述", "2026-12-22", "2025-09-30"],
            [
                "换保护范围（第 10 节）、其他分位数（第 7 节）",
                "事后看，不改结论",
                "2026-12-22",
                "2025-09-30",
            ],
            ["组合权重和风险占比（第 9 节）", "只用权重和过去的协方差，没有收益", "2026-12-22", "2025-09-30"],
        ],
    )


# -------------------------------------------------------------------------------------------------------- sections
def sec_funds(d) -> str:
    first = {t: d.ret[t].first_valid_index() for t in S.FOUR}
    who = {
        "LQD": ("美国大公司发的投资级债券", "养老和保险之外的散户、顾问账户，也有机构用来临时调仓"),
        "HYG": ("评级低的公司债（高收益债）", "追收益的散户、对冲基金和短期交易者"),
        "EMB": ("新兴市场政府的美元债", "追收益的资金、新兴市场配置账户"),
        "TIP": ("本金随通胀调整的美国国债", "防通胀的长期账户"),
    }
    rows = [[lab(t), who[t][0], who[t][1], f"{first[t]:%Y-%m}"] for t in S.FOUR]
    lqd = d.ret["LQD"]
    days = [
        pd.Timestamp("2008-09-29"),
        pd.Timestamp("2008-09-30"),
        pd.Timestamp("2020-03-23"),
    ]
    ex = "、".join(f"{x:%Y-%m-%d} {pct(lqd[x])}" for x in days)
    win = lqd.loc["2008-09-01":"2008-10-31"]
    f = go.Figure(
        go.Bar(
            x=win.index,
            y=win * 100,
            marker_color=[RED if v < 0 else BLUE for v in win],
            name="LQD",
        )
    )
    f.update_yaxes(title_text="当天涨跌（%）")
    return (
        h2(1, "这四只基金是什么") + "<p>它们都是交易所买卖基金：份额随时能在股票市场卖，里面装的债券却不一定当天卖得出去（很多公司债几天才成交一次）。"
        "想走的人很多时，基金份额先跌，跌到比里面债券的估值还低，直到有人愿意接。这是<b>第 1 步要读懂的机制</b>："
        "价格可以比债券本身的成交跌得快。</p>"
        + table("四只基金", ["基金", "买什么", "谁在持有（常识归纳，没有用持仓数据核对）", "上市"], rows)
        + chart(
            "LQD 投资级公司债在 2008 年 9–10 月的每日涨跌",
            f,
            "每根柱是一天的涨跌，蓝色涨、红色跌。",
            f"一篮子投资级公司债一天跌 {pct(-lqd[days[0]], 0)}、第二天涨 {pct(lqd[days[1]], 0)}，不像债券本身的行情（{ex}）。更常见的解释是基金价格偏离了里面债券的估值；"
            "我们手里没有基金净值数据，这一点这里没有核实。",
            300,
            legend=False,
        )
    )


def sec_method(d, R) -> str:
    day = pd.Timestamp("2008-08-29")
    x = {k: getattr(d, k).loc[day, "LQD"] for k in ("sigma", "stress", "jump", "g")}
    after = d.ahead.loc[day, "LQD"]
    peak = d.sigma["LQD"].idxmax()
    four = S.four_after()
    w0, w1 = (
        four["before"]["LQD"].loc[:day].iloc[-1],
        four["after"]["LQD"].loc[:day].iloc[-1],
    )
    notation = [
        [
            "σ",
            "西格玛",
            "过去 63 个交易日日收益的年化标准差（现在账本定仓位用的数）",
            "每年 %",
            f"LQD 2008-08-29：{pct(x['sigma'])}",
        ],
        ["S", "压力波动", "到这天为止，σ 出现过的最大值（只升不降）", "每年 %", f"同一天：{pct(x['stress'])}"],
        [
            "J",
            "跳升倍数",
            "随后 21 个交易日的波动 ÷ 这天的 σ",
            "倍",
            f"同一天：{num(x['jump'])}（随后 {pct(after)}）",
        ],
        ["g", "缩放系数", "σ ÷ S，乘在原权重上，最大为 1", "无单位", f"同一天：{num(x['g'])}"],
    ]
    steps = (
        "<ol><li>每天算两个数：这只基金过去一季的波动，和它有记录以来最差一季的波动。前者除以后者，就是该留几成仓位。</li>"
        "<li>每个月末看随后一个月的波动跳到上一季的几倍，也就是“上一季的波动有多不可靠”。</li>"
        "<li>规则：新权重 = 该留的几成 × 原权重，省下的钱放短期国债（SGOV/BIL）。其余 13 只 ETF 不动，不加杠杆。</li>"
        "<li>样本：210 个月末（2008-03 到 2025-08）。2020 年 2–4 月是这个想法的来源（事后挑的窗口），从所有检查里去掉，单独放在旁边。</li>"
        "<li>输入：yfinance 的 ETF 日线；美联储数据库的公司债利差、10 年国债收益率（从 1993 起，更早的年份留着不看）、短期国库券利率、恐慌指数和通胀。"
        "组合用现有的风险平价底仓（18 只 ETF 去掉 CPER，五个大类）。</li></ol>"
    )
    return (
        h2(2, "怎么做的")
        + steps
        + "<details><summary>公式和符号（点开）</summary>"
        + "<p class='formula'>S<sub>i,t</sub> = max<sub>s≤t</sub> σ<sub>i,s</sub><br>J<sub>i,t</sub> = σ21<sub>i,t+1..t+21</sub> / σ<sub>i,t</sub><br>"
        "g<sub>i,t</sub> = σ<sub>i,t</sub> / S<sub>i,t</sub> ≤ 1<br>w′<sub>i,t</sub> = g<sub>i,t</sub> × w<sub>i,t</sub></p>"
        + "<section class='notation'><h3>符号说明</h3><div class='wide'><table><thead><tr><th>符号</th><th>读法</th><th>意思</th>"
        "<th>单位</th><th>例子（真实数据）</th></tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in notation
        )
        + "</tbody></table></div></section></details>"
        + f"<p><b>一个完整例子。</b>2008-08-29，LQD 过去一季的波动 {pct(x['sigma'])}，它到那天为止最差的一季是 {pct(x['stress'])}，"
        f"所以 g = {num(x['g'])}；组合原本给它 {pct(w0)}，按规则给 {pct(w1)}。随后一个月它的实际波动是 {pct(after)}"
        f"（跳升 {num(x['jump'])} 倍）。S 在 {peak:%Y-%m} 达到 {pct(d.stress['LQD'].iloc[-1])}，之后再没有被超过。</p>"
    )


def sec_dist(d) -> str:
    rd = S.return_distribution(d)
    out = [h2(3, "收益长什么样")]
    daily = d.ret[S.FOUR].loc[S.SINCE :]
    calm = daily.drop(daily.loc["2008-09-01":"2008-10-31"].index)
    k_all, k_cut = daily["LQD"].kurt(), calm["LQD"].kurt()
    for freq, label in (("月", "月收益"), ("日", "日收益")):
        rows = []
        for t in S.SEVEN:
            a = rd[
                (rd.freq == freq) & (rd["sample"] == "含 2020 年春") & (rd.fund == t)
            ].iloc[0]
            b = rd[
                (rd.freq == freq) & (rd["sample"] == "不含 2020 年春") & (rd.fund == t)
            ].iloc[0]
            rows.append(
                [
                    lab(t),
                    num(a["skew"]),
                    num(b["skew"]),
                    num(a["kurt"], 1),
                    num(b["kurt"], 1),
                    pct(a["p01"]),
                    pct(a["p05"]),
                ]
            )
        out.append(
            table(
                f"{label}的分布，2008-01 到 2025-09（偏度和超额峰度两种样本并列；最差 1% 和 5% 含 2020 年春）",
                [
                    "资产",
                    "偏度",
                    "偏度（不含 2020 年春天）",
                    "超额峰度",
                    "超额峰度（不含 2020 年春天）",
                    "最差 1%",
                    "最差 5%",
                ],
                rows,
                "偏度为负表示大跌比大涨多；超额峰度越高，极端日子越多（正态分布是 0）。",
                f"四只债券基金的日收益峰度远高于国债和黄金：平时很平，偶尔极端。LQD 去掉 2008 年 9、10 月后从 {k_all:.0f} 降到 {k_cut:.0f}，仍然很高。"
                if freq == "日"
                else "月收益上，新兴市场债和通胀保值债偏左，四只的峰度都远高于股票和黄金。",
            )
        )
    m = S.monthly(d)
    f = go.Figure()
    for t in S.SEVEN:
        f.add_trace(
            go.Box(
                y=m[t] * 100,
                name=lab(t),
                marker_color=COLOR[t],
                boxpoints="outliers",
                marker_size=3,
            )
        )
    f.update_yaxes(title_text="月收益（%）")
    f.update_xaxes(tickangle=-45)
    out.append(
        chart(
            "各资产月收益的分布（2008-01 到 2025-09）",
            f,
            "箱子是中间一半的月份，横线是中位数，点是离群月。所有资产同一刻度。",
            "债券基金的箱子很窄（平时波动小），下面的离群点却很深：平时小、偶尔大，正是这张卡担心的形状。",
            380,
            legend=False,
        )
    )
    return "".join(out)


def no_spring(sv, t: str, col: str) -> float:
    return sv[(sv["sample"] == "不含 2020 年春") & (sv.fund == t)].iloc[0][col]


def raw_beta(tails, t: str) -> str:
    x = tails[(tails.fund == t) & (tails.against == "SPY")].iloc[0]
    return f"{x.beta:.2f}→{x.beta_down:.2f}"


def sec_same_vol(d) -> str:
    sv = S.same_vol(d)
    tails = S.tails(d)
    f = go.Figure()
    for label, color in (("含 2020 年春", BLUE), ("不含 2020 年春", GREY)):
        x = sv[sv["sample"] == label]
        f.add_trace(
            go.Bar(
                x=[lab(t) for t in x.fund],
                y=x.worst5_month * 100,
                name=label,
                marker_color=color,
            )
        )
    f.update_layout(barmode="group")
    f.update_yaxes(title_text="最差 5% 月份的平均超额收益（%）")
    f.update_xaxes(tickangle=-45)
    with_spy = sv[sv["sample"] == "含 2020 年春"].set_index("fund")
    rows = []
    for t in S.SEVEN:
        a = with_spy.loc[t]
        b = sv[(sv["sample"] == "不含 2020 年春") & (sv.fund == t)].iloc[0]
        rows.append(
            [
                lab(t),
                num(a.k, 2),
                num(a.tail_beta_SPY) if t != "SPY" else "—",
                num(b.tail_beta_SPY) if t != "SPY" else "—",
                num(a.tail_beta_IEF) if t != "IEF" else "—",
                num(b.tail_beta_IEF) if t != "IEF" else "—",
            ]
        )
    rows_raw = []
    for t in S.FOUR:
        s_, i_ = (
            tails[(tails.fund == t) & (tails.against == "SPY")].iloc[0],
            tails[(tails.fund == t) & (tails.against == "IEF")].iloc[0],
        )
        rows_raw.append(
            [
                lab(t),
                num(s_.beta),
                num(s_.beta_down),
                num(s_.corr_lower_5),
                num(i_.beta),
                num(i_.beta_down),
                num(i_.corr_lower_5),
            ]
        )
    return (
        h2(4, "放到和股票一样的波动上看尾部")
        + "<p>把每个资产的超额收益放大（杠杆倍数 k），让它的波动和标普 500 一样大，再比最差的日子。否则低波动资产看起来总是更安全。</p>"
        + chart(
            "和标普同样波动时，最差 5% 月份的平均超额收益",
            f,
            "柱越往下，尾部越差。蓝色含 2020 年春，灰色不含。",
            "同样波动下，四只债券基金的最差月份比标普还深，其中新兴市场债最深；低波动只是规模小，不是尾部轻。",
            360,
        )
        + table(
            "同样波动下的尾部贝塔（对方下跌超过两个标准差的日子）",
            [
                "资产",
                "放大倍数 k",
                "对标普（含 2020 年春天）",
                "对标普（不含 2020 年春天）",
                "对国债（含 2020 年春天）",
                "对国债（不含 2020 年春天）",
            ],
            rows,
            "尾部贝塔：股票（或国债）大跌那些天，这项资产跟着跌多少；1 表示同样幅度。",
            f"高收益债对股市的尾部贝塔含 2020 年春天 {with_spy.loc['HYG', 'tail_beta_SPY']:.2f}、不含 {no_spring(sv, 'HYG', 'tail_beta_SPY'):.2f}，比较稳；"
            f"投资级公司债对国债含 2020 年春天 {with_spy.loc['LQD', 'tail_beta_IEF']:.2f}、不含 {no_spring(sv, 'LQD', 'tail_beta_IEF'):.2f}，差得很远："
            "这些数只靠少数几天，读时要打折扣。",
        )
        + table(
            "原始波动下，四只基金对股票和国债（全样本与下跌日对比，最差 5% 日子里的相关）",
            ["资产", "对标普贝塔", "标普大跌日贝塔", "最差日相关", "对国债贝塔", "国债大跌日贝塔", "最差日相关"],
            rows_raw,
            "“大跌日贝塔”减“贝塔”是关系在危机里变了多少。",
            f"投资级公司债、新兴市场债在股市大跌时对股票的敏感度明显上升（{raw_beta(tails, 'LQD')}，{raw_beta(tails, 'EMB')}）；通胀保值债则像国债。",
        )
    )


def sec_states(d) -> str:
    st_ = S.by_state(d)
    base = st_[st_["sample"] == "含 2020 年春"]
    kinds = {"衰退": ["扩张", "衰退"], "通胀": ["通胀在降", "通胀在升"], "利率": ["其他时候", "利率急升"]}
    titles = {"衰退": "美国衰退（NBER 日期）和扩张", "通胀": "通胀同比在升还是在降", "利率": "10 年期国债收益率急升的月份"}
    out = [
        h2(5, "衰退、通胀、利率")
        + "<p>按<b>当月</b>发生了什么分组（衰退日期是事后认定的），所以这不是能用来下单的信号，只是描述这些资产在不同环境里的样子。</p>"
    ]
    for kind, (a, b) in kinds.items():
        x = base[base.kind == kind]
        n = {v: int(x[x.state == v].months.iloc[0]) for v in (a, b)}
        for col, ylab in (("vol", "年化波动（%）"), ("ret", "月均收益折年（%）")):
            f = go.Figure()
            for v, color in ((a, GREY), (b, RED)):
                y = x[x.state == v].set_index("fund").reindex(S.SEVEN)[col] * 100
                f.add_trace(
                    go.Bar(
                        x=[lab(t) for t in S.SEVEN],
                        y=y,
                        name=f"{v}（{n[v]} 个月）",
                        marker_color=color,
                    )
                )
            f.update_layout(barmode="group")
            f.update_yaxes(title_text=ylab)
            f.update_xaxes(tickangle=-45)
            what = "波动" if col == "vol" else "收益"
            out.append(
                chart(
                    f"{titles[kind]}：{what}",
                    f,
                    f"每个资产两根柱：灰色是“{a}”，红色是“{b}”。",
                    state_note(base, kind, col),
                    330,
                )
            )
    return "".join(out)


def state_note(base, kind: str, col: str) -> str:
    """The "说明什么" line of a state chart, its numbers read from the table the chart draws."""
    a, b = {"衰退": ("扩张", "衰退"), "通胀": ("通胀在降", "通胀在升"), "利率": ("其他时候", "利率急升")}[kind]
    x = base[base.kind == kind].pivot(index="fund", columns="state", values=col)
    n = int(base[(base.kind == kind) & (base.state == b)].months.iloc[0])
    if (kind, col) == ("衰退", "vol"):
        up = x[b] / x[a]
        return (
            f"衰退月里四只债券基金的波动是扩张期的 {up[S.FOUR].min():.1f} 到 {up[S.FOUR].max():.1f} 倍，股票是 {up['SPY']:.1f} 倍，"
            f"国债只有 {up['IEF']:.1f} 倍。"
        )
    if (kind, col) == ("衰退", "ret"):
        return (
            f"衰退月只有 {n} 个，数很不稳。股票折年 {pct(x.loc['SPY', b], 0)}、国债 {pct(x.loc['IEF', b], 0)}、黄金 "
            f"{pct(x.loc['GLD', b], 0)}；高收益债 {pct(x.loc['HYG', b], 0)}、新兴市场债 {pct(x.loc['EMB', b], 0)}、"
            f"投资级公司债 {pct(x.loc['LQD', b], 0)}。"
        )
    if (kind, col) == ("通胀", "vol"):
        return (
            f"通胀在降的月份波动更高（股票 {pct(x.loc['SPY', a], 0)} 对 {pct(x.loc['SPY', b], 0)}，高收益债 {pct(x.loc['HYG', a], 0)} 对 "
            f"{pct(x.loc['HYG', b], 0)}）：2008 年和 2020 年的大跌都落在这一组。"
        )
    if (kind, col) == ("通胀", "ret"):
        lower = int((x[b] < x[a]).sum())
        return (
            f"{len(x)} 个资产里有 {lower} 个在通胀上升时平均收益更低：股票 {pct(x.loc['SPY', b], 0)} 对 {pct(x.loc['SPY', a], 0)}，"
            f"高收益债 {pct(x.loc['HYG', b], 0)} 对 {pct(x.loc['HYG', a], 0)}，通胀保值债 {pct(x.loc['TIP', b], 0)} 对 {pct(x.loc['TIP', a], 0)}。"
        )
    if (kind, col) == ("利率", "vol"):
        return (
            f"利率急升时波动只略高（股票 {pct(x.loc['SPY', b], 0)} 对 {pct(x.loc['SPY', a], 0)}，投资级公司债 "
            f"{pct(x.loc['LQD', b], 0)} 对 {pct(x.loc['LQD', a], 0)}），远没有衰退时的幅度：利率冲击是一连串普通大小的日子。"
        )
    return (
        f"利率急升的 {n} 个月里，国债折年 {pct(x.loc['IEF', b], 0)}、投资级公司债 {pct(x.loc['LQD', b], 0)}、新兴市场债 "
        f"{pct(x.loc['EMB', b], 0)}、通胀保值债 {pct(x.loc['TIP', b], 0)}，高收益债 {pct(x.loc['HYG', b], 0)}，股票 {pct(x.loc['SPY', b], 0)}。"
        "这类下跌规则帮不上忙（波动没有跳）。"
    )


def sec_vix(d) -> str:
    v = S.vix_link(d)
    rows = [
        [
            lab(t),
            num(v.loc[t, "corr_vix_change"]),
            pct(v.loc[t, "worst_months_vix_above_25"], 0),
        ]
        for t in S.SEVEN
    ]
    every = v.all_months_vix_above_25.iloc[0]
    return h2(6, "和恐慌指数的关系") + table(
        "月收益和当月 VIX 变化的相关；最差 5% 月份里月末 VIX 超过 25 的比例",
        ["资产", "和 VIX 变化的相关", "最差月份里 VIX 高于 25 的比例"],
        rows,
        f"相关为负：VIX 上升时下跌。所有月份里 VIX 高于 25 的比例是 {pct(every, 0)}，拿它当基准。",
        "高收益债、新兴市场债和股票一样，最差月份几乎都在恐慌时；国债和黄金不是。",
    )


def sec_checks(d, R) -> str:
    out = [h2(7, "事先写好的检查：结果")]
    zh = {
        "who_trade_in_stress": ("谁", "跳升月份里持有人抢着交易（成交额放大）"),
        "pressure_jump_is_theirs": ("压力", "四只基金的波动跳得比股票、国债、黄金大"),
        "trace_calm_hides_it": ("痕迹", "过去越平静，之后的跳升越大，四只尤甚"),
        "trace_peak_covers": ("痕迹", "历史最差一季能盖住以后大多数月份"),
        "trace_longer_memory": ("痕迹", "记录够长的话，2008 年并非无从记起"),
        "trace_standing_cut": ("痕迹", "规则是长期低配，不是择时"),
        "returns_paid_for_stress": ("收益", "按压力波动算，四只的报酬不高于股票和国债"),
    }
    word = {"holds": "成立", "refuted": "<b class='red'>被推翻</b>", "undecided": "只记录"}
    rows = [[zh[k][0], zh[k][1], word[R[k]["status"]]] for k in zh]
    out.append(
        table(
            "七条链条的结果（推翻条件在读数据前写好）",
            ["环节", "问题", "结果"],
            rows,
            "“被推翻”指达到了事先写的推翻线。",
            "压力和“平静藏风险”两条被推翻；按事先写的规则，压力这一条被推翻就关闭。",
        )
    )

    p = R["pressure_jump_is_theirs"]["numbers"]
    q = S.ratio_by_percentile(d)
    exact = q[q.q == 0.95].iloc[0]["ratio"]
    f = go.Figure(
        go.Bar(
            x=[lab(t) for t in S.SEVEN],
            y=[p[f"p95_J_{t}"] for t in S.SEVEN],
            marker_color=[COLOR[t] for t in S.SEVEN],
            text=[f"{p[f'p95_J_{t}']:.2f}" for t in S.SEVEN],
            textposition="outside",
        )
    )
    f.add_hline(y=p["liquid_median"], line_dash="dot", line_color=INK)
    f.update_yaxes(title_text="J 的 95 分位（倍）", range=[0, 2.5])
    f.update_xaxes(tickangle=-45)
    out.append(
        chart(
            "决定结论的检查：各资产跳升倍数的 95 分位",
            f,
            "柱越高，偶尔跳得越狠。虚线是股票、国债、黄金三者的中位数。",
            f"高收益债和新兴市场债高于虚线，投资级公司债和通胀保值债低于虚线；四只的中位数和虚线几乎重合（比值 {exact:.4f}）。"
            "事先写的预期是高出四分之一以上。",
            360,
            legend=False,
        )
    )
    decisive = _fig[0]
    r = S.ratio_by_percentile(d)
    out.append(
        table(
            "换别的分位数看同一个比值（事后看，不改结论）",
            ["分位", "四只中位", "股票国债黄金中位", "比值"],
            [
                [pct(x.q, 1), num(x.four), num(x.liquid), num(x.ratio)]
                for x in r.itertuples()
            ],
            "比值大于 1 表示四只跳得更狠。",
            f"五个分位的比值在 {r['ratio'].min():.2f} 到 {r['ratio'].max():.2f} 之间上下浮动，打平与否要看取哪个分位；稳的是哪一个分位都到不了 1.25。",
        )
    )

    c = R["trace_calm_hides_it"]["numbers"]
    f = go.Figure(
        go.Bar(
            x=[lab(t) for t in S.SEVEN],
            y=[c[f"rank_corr_{t}"] for t in S.SEVEN],
            marker_color=[COLOR[t] for t in S.SEVEN],
        )
    )
    f.update_yaxes(title_text="秩相关", range=[-0.5, 0])
    f.update_xaxes(tickangle=-45)
    out.append(
        chart(
            "平静是否藏着跳升：过去波动（相对自己历史）和随后跳升倍数的秩相关",
            f,
            "越负：越平静，之后跳得越大。秩相关指按名次比，不受极端值影响。",
            "所有资产都是负的，股票和黄金和四只一样负：这是波动回到常态的普通现象，不是这四只独有。",
            340,
            legend=False,
        )
    )

    sig, stress = d.sigma[S.FOUR].reindex(d.months), d.stress[S.FOUR].reindex(d.months)
    jumps = d.jump.reindex(d.months)
    f = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        subplot_titles=[lab(t) for t in S.FOUR],
        vertical_spacing=0.06,
    )
    for i, t in enumerate(S.FOUR, 1):
        f.add_trace(
            go.Scatter(
                x=sig.index,
                y=sig[t] * 100,
                name="过去一季波动 σ",
                line=dict(color=BLUE, width=1.4),
                legendgroup="s",
                showlegend=i == 1,
            ),
            row=i,
            col=1,
        )
        f.add_trace(
            go.Scatter(
                x=stress.index,
                y=stress[t] * 100,
                name="压力波动 S",
                line=dict(color=INK, width=1.2, dash="dot"),
                legendgroup="S",
                showlegend=i == 1,
            ),
            row=i,
            col=1,
        )
        hit = jumps.index[jumps[t] >= 2]
        f.add_trace(
            go.Scatter(
                x=hit,
                y=sig[t].reindex(hit) * 100,
                mode="markers",
                name="随后跳升 2 倍以上",
                marker=dict(color=RED, size=8),
                legendgroup="J",
                showlegend=i == 1,
                text=[
                    f"J={jumps.loc[x, t]:.1f}　{S.CAUSES.get(f'{x:%Y-%m}', '没有指认')}"
                    for x in hit
                ],
                hovertemplate="%{x|%Y-%m} %{text}<extra></extra>",
            ),
            row=i,
            col=1,
        )
    f.update_yaxes(title_text="年化波动（%）", range=[0, 52])
    out.append(
        chart(
            "四只基金的波动、压力波动，以及之后出现大跳升的月末",
            f,
            "蓝线是现在定仓位用的数，虚线是规则用的数，红点是之后一个月波动翻倍以上的月末（手机上点一下看原因）。四张图同一刻度。",
            "虚线在 2008 年末定下后再没有动过，蓝线几乎一直在它下面很远处。红点大多出现在蓝线很低的时候。",
            900,
            top=40,
        )
    )
    jm = S.jump_months(d)
    rows = [
        [
            f"{x:%Y-%m}",
            num(r_.LQD, 1),
            num(r_.HYG, 1),
            num(r_.EMB, 1),
            num(r_.TIP, 1),
            num(r_.SPY, 1),
            num(r_.IEF, 1),
            num(r_.GLD, 1),
            r_.cause,
        ]
        for x, r_ in jm.iterrows()
    ]
    out.append(
        table(
            "任一只基金随后波动翻倍以上的月末：七个资产各自的跳升倍数",
            [
                "月末",
                "LQD",
                "HYG",
                "EMB",
                "TIP",
                "SPY",
                "IEF",
                "GLD",
                "当时发生了什么（按常识指认，未逐一核对）",
            ],
            rows,
            f"倍数大于 2 为大跳升。名单是按四只挑出来的，所以不能拿它比谁跳得多；要比看图 {decisive} 的分位数。",
            "两次抢现金（2008-08、2020-02）里四只跳得远超另外三个资产（2008 年的通胀保值债除外）；其他月份里常常只是一两只。",
        )
    )

    pc = S.peak_covers(d)
    pf = pc["per_fund"]
    rows = [
        [
            lab(t),
            int(pf.loc[t, "n"]),
            pct(pf.loc[t, "share_stress"], 0),
            pct(pf.loc[t, "share_recent"], 0),
            f"{pct(pf.loc[t, 'share_stress_early'], 0)}（{int(pf.loc[t, 'n_early'])} 个月）",
            f"{int(round(pf.loc[t, 'share_stress_spring'] * pf.loc[t, 'n_spring']))}/{int(pf.loc[t, 'n_spring'])}",
        ]
        for t in S.FOUR
    ]
    out.append(
        table(
            "“历史最差一季”盖住后续月份的比例",
            ["基金", "2009 起月末数", "S 盖住", "σ 盖住", "2008 年秋以前，S 盖住", "2020 年春 S 盖住"],
            rows,
            "盖住：随后一个月的波动没有超过这个数。",
            "2009 年以来 S 从没被超过，但这几乎是构造出来的：2008 年的峰值太高，只有 2020 年春超过它。2008 年秋以前、记录还短时，它只盖住 "
            f"{pct(pf.loc[S.FOUR, 'share_stress_early'].min(), 0)} 到 {pct(pf.loc[S.FOUR, 'share_stress_early'].max(), 0)}。",
        )
    )

    lm = S.longer_memory(d)
    f = go.Figure()
    f.add_trace(
        go.Bar(
            x=["Baa 利差记录（1993 起）", "LQD 自己的记录（2002 起）"],
            y=[lm["baa"]["ratio"], lm["lqd"]["ratio"]],
            marker_color=[AMBER, BLUE],
            text=[pct(lm["baa"]["ratio"], 0), pct(lm["lqd"]["ratio"], 0)],
            textposition="outside",
        )
    )
    f.add_hline(y=1.0, line_dash="dot", line_color=INK)
    f.update_yaxes(title_text="记录里最差一季 ÷ 2008 年秋实际", range=[0, 1.15])
    out.append(
        chart(
            "2008 年秋之前，记忆能看到多少",
            f,
            "虚线 1 表示记忆里的最差一季和秋天实际发生的一样大。",
            f"用更长的 Baa 收益率记录能看到 {pct(lm['baa']['ratio'], 0)}（峰值在 {lm['baa']['peak_day']:%Y} 年的加息里），只用 LQD 自己的记录只有 "
            f"{pct(lm['lqd']['ratio'], 0)}：信用债的问题主要是记录太短。新兴市场债和通胀保值债没有这样的长记录。",
            300,
            legend=False,
            note=BAA_NOTE,
        )
    )
    return "".join(out)


def sec_book(d, R) -> str:
    g = d.g[S.FOUR].reindex(d.months)
    f = go.Figure()
    for t in S.FOUR:
        f.add_trace(
            go.Scatter(
                x=g.index, y=g[t], name=lab(t), line=dict(color=COLOR[t], width=1.2)
            )
        )
    f.update_yaxes(title_text="g = σ / S", range=[0, 1.05])
    out = [h2(8, "规则几乎是固定低配")]
    out.append(
        chart(
            "缩放系数 g 随时间",
            f,
            "g 是规则留下的权重比例：1 表示不变，0.2 表示只留两成。",
            f"2009 年以来 g 的中位数在 {g.loc['2009':].median().min():.2f} 到 {g.loc['2009':].median().max():.2f} 之间，只在波动高时回升："
            "它不是在坏时候减仓，而是长期减仓，坏时候反而少减一些。",
            340,
        )
    )
    gy = S.g_by_year(d)
    out.append(
        table(
            "g 的年均值",
            ["年"] + S.FOUR,
            [
                [str(y)] + [num(v, 2) for v in row]
                for y, row in zip(gy.index, gy.to_numpy())
            ],
            "每年每只基金 g 的平均。",
            f"2008 年还在 {gy.loc[2008].min():.2f} 以上（峰值正在形成）；此后每年都不超过 {gy.loc[2009:].max().max():.2f}。",
        )
    )
    f = go.Figure()
    jm = R["who_trade_in_stress"]["numbers"]
    f.add_trace(
        go.Bar(
            x=[lab(t) for t in S.FOUR],
            y=[jm[f"{t}_other_months"] for t in S.FOUR],
            name="其他月份",
            marker_color=GREY,
        )
    )
    f.add_trace(
        go.Bar(
            x=[lab(t) for t in S.FOUR],
            y=[jm[f"{t}_jump_months"] for t in S.FOUR],
            name="跳升最大的 5% 月份",
            marker_color=RED,
        )
    )
    f.update_layout(barmode="group")
    f.update_yaxes(title_text="成交额 ÷ 之前 63 天中位数")
    out.append(
        chart(
            "跳升月份里的成交额",
            f,
            "高于 1 表示比平时交易更多。成交有买就有卖，所以只算间接证据。",
            f"波动跳升时四只基金的成交额是之前的 {min(jm[f'{t}_jump_months'] for t in S.FOUR):.1f} 到 "
            f"{max(jm[f'{t}_jump_months'] for t in S.FOUR):.1f} 倍：确实有人在急着换手。",
            320,
        )
    )
    rt = R["returns_paid_for_stress"]["numbers"]
    f = go.Figure(
        go.Bar(
            x=[lab(t) for t in S.SEVEN],
            y=[rt[f"return_over_S_{t}"] for t in S.SEVEN],
            marker_color=[COLOR[t] for t in S.SEVEN],
        )
    )
    f.update_yaxes(title_text="年化超额收益 ÷ S")
    f.update_xaxes(tickangle=-45)
    out.append(
        chart(
            "每单位压力波动换到的超额收益（2008-01 到 2025-09，不含 2020 年 2–4 月）",
            f,
            "分子是这段时间的平均超额收益，分母是期末的 S。柱越高，为承担压力拿的报酬越多。",
            f"四只都低于标普、国债和黄金。换成普通夏普比率，四只（{min(rt[f'sharpe_{t}'] for t in S.FOUR):.2f}–{max(rt[f'sharpe_{t}'] for t in S.FOUR):.2f}）"
            f"仍低于标普（{rt['sharpe_SPY']:.2f}），但高于国债（{rt['sharpe_IEF']:.2f}）：“不如国债”这一点是换了分母才有的。",
            340,
            legend=False,
        )
    )
    f1, f3 = R["fail_first_run"]["numbers"], R["fail_long_calm"]["numbers"]
    bs = R["fail_backstop"]["numbers"]
    rows = [
        [
            "基金的第一次危机（2008）",
            "2008-08-29 已知的 S 只有后来实际的 "
            + pct(min(f1[f"S_over_came_{t}"] for t in S.FOUR), 0)
            + " 到 "
            + pct(max(f1[f"S_over_came_{t}"] for t in S.FOUR), 0),
        ],
        ["利率急升（加息冲击）", "四只的跳升倍数在急升时和平时差不多：规则看不出这类下跌"],
        [
            "长期平静的市场",
            f"VIX 低于 15 时 g 平均 {num(f3['mean_g_inside_LQD'])}（LQD），四只都低于一半的最长连续 {int(f3['longest_run_months_all_below_half'])} 个月",
        ],
        [
            "央行购债时",
            f"跳升后恢复中位天数：购债期 {int(bs['median_sessions_inside'])} 天、其他 {int(bs['median_sessions_outside'])} 天（2020 年春 {int(bs['median_sessions_spring_2020'])} 天）",
        ],
    ]
    out.append(
        table(
            "卡片列的四个失效条件，数据里看到什么",
            ["条件", "看到什么"],
            rows,
            "这些没有事先的推翻线，只记录。",
            "第一次危机和长期平静两条是真的；央行兜底在普通时候看不出来。",
        )
    )
    red = S.redundancy(d)
    out.append(
        table(
            "g 和几个已有状态变量的秩相关（按月末，只用水平值）",
            ["基金"] + list(red.columns),
            [[lab(t)] + [num(red.loc[t, c]) for c in red.columns] for t in red.index],
            "接近 1 或 -1：两个量说的是一件事。",
            f"和“两速波动比”相关 {red.iloc[:, 0].min():.2f}–{red.iloc[:, 0].max():.2f}：g 逐月的变化很大部分别的量已经在说；和趋势门控是反向的。",
        )
    )
    return "".join(out)


def sec_weights(d, R) -> str:
    rb = S.rest_of_book()
    med = rb["risk"].groupby("book").median(numeric_only=True)
    wmed = rb["weights"].groupby("book").median(numeric_only=True)
    colors = [BLUE, AMBER, GREEN, "#8250df", "#57606a"]
    vol = rb["vol"].groupby("book").median(numeric_only=True)
    out = [h2(9, "放进组合里会怎样（只看权重和风险占比，不看收益）")]
    notes = {
        "风险": f"股票占风险的比例从 {pct(med.loc['before', '股票'], 0)} 升到 {pct(med.loc['after', '股票'], 0)}，几乎翻倍，但中位数还没超过三分之一（卡片里写的提醒线）。",
        "权重": f"现金从 {pct(wmed.loc['before', '现金'], 0)} 升到 {pct(wmed.loc['after', '现金'], 0)}：省下的钱没有别处可放。",
    }
    for name, frame, ylab in (
        ("各大类占预测风险的比例（中位数）", med, "风险占比（%）"),
        ("各大类权重和现金（中位数）", wmed, "权重（%）"),
    ):
        f = go.Figure()
        cols = list(frame.columns)
        for i, c in enumerate(cols):
            f.add_trace(
                go.Bar(
                    x=["现在的底仓", "加上规则"],
                    y=[frame.loc["before", c] * 100, frame.loc["after", c] * 100],
                    name=c,
                    marker_color=colors[i % len(colors)] if c != "现金" else "#d0d7de",
                )
            )
        f.update_layout(barmode="stack")
        f.update_yaxes(title_text=ylab)
        out.append(
            chart(
                name,
                f,
                "两根柱对比：左是现在，右是加上规则。中位数各自计算，加起来不一定正好 100%。",
                notes["风险" if "风险" in name else "权重"],
                360,
            )
        )
    s = rb["risk"][rb["risk"].book == "after"].set_index("date")["股票"]
    s0 = rb["risk"][rb["risk"].book == "before"].set_index("date")["股票"]
    f = go.Figure()
    f.add_trace(
        go.Scatter(x=s0.index, y=s0 * 100, name="现在", line=dict(color=GREY, width=1.3))
    )
    f.add_trace(
        go.Scatter(x=s.index, y=s * 100, name="加上规则", line=dict(color=RED, width=1.3))
    )
    f.add_hline(y=33.3, line_dash="dot", line_color=INK)
    f.update_yaxes(title_text="股票占预测风险（%）")
    out.append(
        chart(
            "股票这一类占风险的比例随时间",
            f,
            "虚线是三分之一。",
            f"加上规则后，{pct((s > 1 / 3).mean(), 0)} 的月份里股票超过三分之一（现在是 {pct((s0 > 1 / 3).mean(), 0)}）。",
            300,
        )
    )
    out.append(
        table(
            "组合的预测波动和投入比例（中位数）",
            ["", "预测年化波动", "投入比例"],
            [
                [
                    "现在",
                    pct(vol.loc["before", "vol"]),
                    pct(vol.loc["before", "invested"], 0),
                ],
                [
                    "加上规则",
                    pct(vol.loc["after", "vol"]),
                    pct(vol.loc["after", "invested"], 0),
                ],
            ],
            "预测波动用过去 252 天的协方差算。",
            f"加上规则后整个组合的预测风险少了 {pct(1 - vol.loc['after', 'vol'] / vol.loc['before', 'vol'], 0)}。如果再放大回原波动，股票占风险的比例不变。",
        )
    )
    return "".join(out)


def sec_scope(d) -> str:
    sc, sb = S.scope_table(d), S.scope_book()
    he = sc.loc["只保护 HYG、EMB", "over_liquid"]
    rows = []
    for name in sb.index:
        a = sc.loc[name] if name in sc.index else None
        rows.append(
            [
                name,
                num(a.p95) if a is not None else "—",
                num(a.over_liquid) if a is not None else "—",
                num(a.J_2008_08, 1) if a is not None else "—",
                pct(sb.loc[name, "stock_share"], 0),
                pct(sb.loc[name, "forecast_vol"]),
                pct(sb.loc[name, "cash"], 0),
            ]
        )
    return (
        h2(10, "换别的保护范围（事后看）")
        + "<p>卡片一开始就把“保护谁”定成四只。这里同样的月末、同样的规则，换别的组，只比跳升和组合形状，不看收益。</p>"
        + table(
            "不同保护范围",
            ["范围", "J 的 95 分位", "÷ 股票国债黄金", "2008-08 的 J", "股票风险占比", "预测波动", "现金"],
            rows,
            "“÷ 股票国债黄金”大于 1.25 才达到事先的预期。",
            f"只有高收益债和新兴市场债在普通坏月份里跳得更多（{he:.2f}），仍不到 1.25；把投资级公司债和通胀保值债砍掉，是股票占比升高的主要原因。"
            "“什么时候启动”和“省下的钱放哪里”两个选择这里没法比：那要看改过的组合收益。",
        )
    )


def tail_sections(d) -> str:
    vix = S.redundancy(d)["VIX"]
    return (
        h2(11, "其他看到的（观察到，没有检验）")
        + f"<ul><li>g 和 VIX 正相关（{vix.min():.2f}–{vix.max():.2f}）：这条规则在恐慌时反而减得少。</li>"
        "<li>LQD 投资级公司债的日收益超额峰度很高，约一半来自 2008 年 9、10 月那几周价格的大起大落。</li>"
        "<li>通胀保值债在尾部像国债，不像信用债：它更像国债那一类里的一部分。</li></ul>"
        + h2(12, "我建议下一步")
        + "<ol><li>关闭这张卡（按事先写的规则）；不立试验。主管可以改判。</li>"
        "<li>如果想在底仓里少放高收益债和新兴市场债，当成一个<b>设计选择</b>直接定权重，算一次底仓试验，不走这条波动规则。</li>"
        "<li>关于“抢现金时更惨”的主张，需要更多次危机才能判断（1998、2002 年的高收益债和新兴市场债日数据，我们手里没有；不用替代数据）。</li></ol>"
    )


CSS = """
body{font-family:-apple-system,"PingFang SC",sans-serif;color:#1f2328;margin:0 auto;max-width:900px;padding:12px 14px 60px;line-height:1.65;font-size:15px}
h1{font-size:22px;line-height:1.35}h2{font-size:18px;border-bottom:1px solid #d0d7de;padding-bottom:4px;margin-top:34px}h3{font-size:15px}
.sub{color:#57606a;font-size:13px}.box{border:2px solid #0969da;border-radius:10px;padding:8px 14px;background:#f6f8fa}
.box li{margin:6px 0}.small,.src{color:#57606a;font-size:12px}.wide{overflow-x:auto;max-width:100%}
table{border-collapse:collapse;font-size:13px;margin:4px 0}th,td{border:1px solid #d0d7de;padding:4px 7px;vertical-align:top}
th{background:#f6f8fa;text-align:left}.cap{font-weight:600;margin:18px 0 4px;font-size:14px}
.how,.means{font-size:13.5px;margin:4px 0}.how{color:#57606a}.red{color:#cf222e}
.formula{background:#f6f8fa;border-radius:8px;padding:8px 10px;overflow-x:auto;font-family:ui-serif,serif}
.toc a{display:inline-block;margin:2px 10px 2px 0;font-size:13.5px}
.plotly-graph-div{max-width:100%}
"""


def build() -> Path:
    d = S.load()
    R = results()
    prov = provenance()
    body = [
        sec_funds(d),
        sec_method(d, R),
        sec_dist(d),
        sec_same_vol(d),
        sec_states(d),
        sec_vix(d),
        sec_checks(d, R),
        sec_book(d, R),
        sec_weights(d, R),
        sec_scope(d),
        tail_sections(d),
    ]
    head = head_box(d, R)
    toc = (
        "<div class='toc'><b>目录</b><br>"
        + "".join(f"<a href='#s{n}'>{n} {t}</a>" for n, t in _toc)
        + "</div>"
    )
    html = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>IDEA-090 慢债券按压力期波动定仓 · 数据探索</title>"
        f"<style>{CSS}</style>{plotly_script()}</head><body>"
        "<h1>四只流动性差的债券基金，该不该按最坏时候的波动少买（IDEA-090）· 数据探索</h1>"
        "<p class='sub'>2026-12-22 · 数据到 2025-09-30 · 这是探索页，不是回测报告</p>"
        + head
        + prov
        + toc
        + "".join(body)
        + "<p class='small'>数据：yfinance ETF 日线；FRED（BAA10Y、DGS10、DTB3、VIXCLS、CPIAUCSL）；衰退日期：NBER。"
        + BAA_NOTE
        + "。</p></body></html>"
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
