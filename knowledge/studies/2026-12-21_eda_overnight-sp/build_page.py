"""IDEA-113 EDA owner page (G231): 2026-12-22_IDEA-113_只隔夜持有标普_数据探索.html, Chinese, from the saved results only (no data run).

Reads eda_results.json, p7_looks.json, data/p7_detail.json, data/panels.json, data/book_daily.csv.gz and
data/night_day.csv.gz. The return curves are drawn with knowledge.shared.book_chart (G139), names from the lineage
registry (M-197 to M-199). Every chart and table carries its number, 怎么看 / 说明什么 and the time and kind of its
numbers. The lead's box (section#lead-note) is carried over if the page has one.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_overnight-sp/build_page.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared import same_vol
from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-22_IDEA-113_只隔夜持有标普_数据探索.html"
J = lambda p: json.loads((HERE / p).read_text())  # noqa: E731

K_DESC = "描述性检验 · 2026-12-22 运行 · SPY 1993-02 到 2025-09-30（yfinance，签收）；ES 只做数据核对，2010-06 到 2021-12"
K_TRAIN = "描述性 · 2026-12-22 运行 · 只用训练期 1993-05 到 2021-12"
K_LOOK = "记录的 P7 看数 · 2026-12-22 记录一次 · 训练期 · 信号账本第 90、91 行"
K_POST = "事后描述 · 看数之后算的 · 把已记录的超额收益序列拆开看 · 不加看数，不决定任何事"
STATUS = {"holds": "成立", "refuted": "<b>被否定</b>", "undecided": "未定（描述）"}
LINK = {"who": "谁付钱", "pressure": "压力", "trace": "痕迹", "returns": "收益"}
FAIL = {"vol_spike": "波动骤升（跳空）", "equity_bear": "股市熊市", "post_2021": "2021 年以后"}
CN = {
    "night_and_day": "收益在夜里", "gap_risk_paid": "跳空风险有补偿", "attention_at_open": "开盘的关注买盘", "close_selling": "收盘卖压",
    "open_print_quality": "开盘价是真成交", "es_check": "和 ES 期货核对", "gap_crashes": "七次跳空事件", "bear_nights": "熊市里的夜",
    "crowded_now": "现在挤了", "retail_attention": "谁在开盘买", "closing_imbalance": "收盘失衡（事后补的一行）",
}  # fmt: skip
T2 = {
    "night_and_day": ("标普的收益大多在夜里", "1993–2009 年白天平均高于夜里",
                      "每年（简单平均）：1993–1999 夜 +20.2%、白天 +0.3%；2000–2009 夜 +5.0%、白天 −3.5%；2010–2019 夜 +8.7%、白天 +5.0%；2020–2025-09 夜 +8.7%、白天 +7.7%；70% 的年份夜比白天高"),
    "gap_risk_paid": ("夜里的收益是承担跳空风险的补偿", "过去隔夜波动最高的五分之一，夜里收益反而比最低的五分之一低",
                      "按过去 63 天隔夜波动分五组，从低到高夜里每年 +9.9%、+8.5%、+10.5%、+14.7%、+6.0%；每单位波动的收益从 0.136 降到 0.022"),
    "attention_at_open": ("引人注意的日子之后，开盘的买盘抬高夜里、压低白天", "之后的夜里反而更低",
                          "|全天收益| 最大的十分之一天之后（823 天）：夜里 +2.4 bp，其余 +4.1；白天 +7.8，其余 0.0。按成交量也一样：夜 +3.2 对 +4.0"),
    "close_selling": ("交易商在收盘接下卖盘，夜里拿补偿，大跌之后更多（Boyarchenko 等）", "大多数十年里大跌之后的夜反而更低",
                      "白天收益最低十分之一之后的夜 对 最高十分之一之后：1990 年代 +7.3 对 +12.6 bp，2000 年代 +0.9 对 +1.5，2010 年代 +6.2 对 +7.1，2020 年后 +0.5 对 −16.1；秩相关都在 −0.05 到 −0.02"),
    "open_print_quality": ("开盘价是真成交（规则在计划第 3a 节修订，2026-12-22）", "某年超过 1% 的开盘价缺失或在当天高低之外：那一年剔除",
                           "没有剔除任何一年（高低之外 0、缺失 0）。开盘等于前收盘的比例和最小价位推算的比例：1993 年 14.2% 对 10.5%（1/32 美元）；2016、2017 年 4.0%、5.2% 对约 0.5%，标记"),
    "es_check": ("SPY 的夜和白天不是数据商的问题", "隔夜相关低于 0.8", "和 ES 期货（另一家数据商）比，2,854 天：隔夜相关 0.997，白天 0.997；平均差 夜 +0.30 bp、白天 −0.02 bp"),
    "gap_crashes": ("跳空风险兑现：崩盘的夜", "任何一次事件亏损超过账户 10%，并且比全天持有多亏",
                    "隔夜账（等波动、扣 1 倍成本）对全天持有：2001 年 9·11 复市 −23.1% 对 −10.2%，2020 年新冠 −38.3% 对 −33.5%：都没过 10% 线；2008 年 −25.1% 对 −34.2%"),
    "bear_nights": ("长期下跌里夜不再赚钱", "（只测算失败的大小）", "熊市状态开始的 538 天：超额 每年 −38.4%（隔夜账 −23.8%，全天持有 +14.5%）；其余 +3.8%"),
    "crowded_now": ("发表、被交易之后，隔夜溢价变小", "（描述）", "2022-01 到 2025-09 对 1993–2021：夜 每年 +4.4% 对 +10.7%，白天 +7.8% 对 +1.1%；超额 扣 1 倍成本 −12.1% 对 +0.6%（不算看数）"),
    "closing_imbalance": ("收盘的买卖失衡小了，交易商要的补偿就少，夜里不再赚（计划第 3b 节，事后补上，不读新数据，不决定任何事）", "（描述；湖里没有收盘失衡数据，只能复用“收盘卖压”那一行）",
                          "大跌日之后的夜比大涨日之后的夜低，每个十年都是：看不到交易商因为接卖盘而拿补偿"),
    "retail_attention": ("如果付钱的是追关注的买家，关注退了夜里就不赚", "（描述；湖里没有散户买单数据）",
                         "大波动日之后夜里减去其余：1990 年代 +0.7 bp，2000 年代 +4.0，2010 年代 +0.3，2020 年后 −16.0；白天反而更高"),
}  # fmt: skip
BLUE, ORANGE, GRAY, RED = "#2a6fdb", "#d9730d", "#888888", "#c0392b"


def tbl(head, rows, label, how, means, kind):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (f"<p class='cap'>{label}</p><p class='kind'>{kind}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
            f"</table><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>")  # fmt: skip


def fig_html(fig, label, how, means, kind, height=360):
    fig.update_layout(template="plotly_white", font=dict(family="PingFang SC, sans-serif", size=12),
                      margin=dict(l=60, r=20, t=30, b=40), height=height, legend=dict(orientation="h", y=1.12))  # fmt: skip
    div = fig.to_html(
        full_html=False, include_plotlyjs=False, config={"displaylogo": False}
    )
    return (f"<p class='cap'>{label}</p><p class='kind'>{kind}</p>{div}"
            f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>")  # fmt: skip


def pc(x, k=1):
    return f"{x:+.{k}f}%"


def main() -> None:
    res = {r["check"]: r for r in J("eda_results.json")}
    looks = {r["look_id"]: r for r in J("p7_looks.json")}
    det = J("data/p7_detail.json")
    pan = J("data/panels.json")
    l1, l2 = looks["P7-1"], looks["P7-2"]
    d1, d2 = det["p7_1"], det["p7_2"]
    p1, p3, p4, p8, fr = (
        pan["P1"],
        pan["P3"],
        pan["P4"],
        pan["P8"],
        pan["failure_review"],
    )
    bp = fr["by_period"]

    # ---------------------------------------------------------------- figure 1: the books (book_chart)
    cur = pd.read_csv(
        HERE / "data" / "book_daily.csv.gz", index_col=0, parse_dates=True
    )
    specs = {
        "night_1x": BookSpec("M-197 IDEA-113 隔夜持有 SPY（等波动，每边 0.5 bp）", "收盘买、开盘卖，仓位 = 全天波动 ÷ 隔夜波动，最多 2 倍",
                             BLUE, main=True, holds="SPY（只在夜里）", differs="主账", excess=True),
        "night_floor": BookSpec("M-198 IDEA-113 同一本账，每边 2 bp（筛选下限）", "同 M-197，成本按筛选规则 3 的下限", ORANGE, holds="同主账", differs="成本 2 bp", excess=True),
        "hold": BookSpec("M-199 IDEA-113 对照：全天持有 SPY", "仓位 1，收盘到收盘，不交易", GRAY, dash="dash", holds="SPY", differs="全天持有", excess=True),
    }  # fmt: skip
    chart = book_chart(
        cur, specs, marks=[("2000-01-03", "2000 年起 →"), ("2010-01-04", "2010 年起（看过）→")], element_id="bc1", fig_label="图 1",
        table_label="表 1", caption="训练期 1993-05-05 到 2021-12-31 的日超额收益（减 3 个月国库券）。2022 年以后不画。",
    )  # fmt: skip
    curve_how = (
        "<p class='how'><b>怎么看：</b>蓝线（隔夜，0.5 bp）和灰线（全天持有）比；橙线是同一本账按 2 bp 的成本。点“2000 年起”可以只看 2000 年以后。</p>"
        f"<p class='means'><b>说明什么：</b>蓝线比灰线高的部分几乎都在 1990 年代（那时白天一年只有 {pc(bp['1993-1999']['day_pct_yr'])}）；从 2000 年起两条线差不多，2010 年以后蓝线落后。"
        f"橙线一路往下：每天两次成交、仓位约 1.8 倍，2 bp 时一年成本 17% 到 19%。原样的训练期最大回撤 蓝 {p3['train']['book_1x']['mdd_pct']:.1f}%、灰 {p3['train']['hold']['mdd_pct']:.1f}%。</p>"
        f"<p class='kind'>{K_TRAIN}</p>"
    )  # fmt: skip

    # ---------------------------------------------------------------- figure 2: night and day, cumulative (log scale, one axis)
    nd = pd.read_csv(HERE / "data" / "night_day.csv.gz", index_col=0, parse_dates=True)
    f2 = go.Figure()
    for col, name, color in (
        ("rN", "只拿夜里（收盘到开盘）", BLUE),
        ("rD", "只拿白天（开盘到收盘）", ORANGE),
        ("rA", "全天持有", GRAY),
    ):
        g = (1 + nd[col]).cumprod()
        f2.add_trace(go.Scatter(x=g.index, y=g, name=name, line=dict(color=color, width=2, dash="dash" if col == "rA" else None),
                                hovertemplate="%{x|%Y-%m-%d}：%{y:.2f}<extra>" + name + "</extra>"))  # fmt: skip
    f2.add_vrect(
        x0="2022-01-01",
        x1="2025-09-30",
        fillcolor="#999999",
        opacity=0.10,
        line_width=0,
    )
    f2.update_yaxes(type="log", title="1 美元变成多少（对数刻度，含分红，不减现金）")
    g2 = fig_html(
        f2,
        "图 2　SPY 的夜和白天，各自累计，1993-02 到 2025-09",
        "三条线都是 1 美元起：蓝线只拿每天收盘到第二天开盘，橙线只拿开盘到收盘，灰线是全天。对数刻度上斜率就是年化收益。灰色区域是 2022 年以后（只描述）。",
        f"1990 年代白天几乎是平的（每年 {pc(bp['1993-1999']['day_pct_yr'])}），收益全在夜里（{pc(bp['1993-1999']['night_pct_yr'])}）；2000 年代白天是负的；2010 年以后白天也在涨（{pc(bp['2010-2021']['day_pct_yr'])}），2022 年以后白天比夜里涨得多。调到同样 10% 波动再比，只拿夜里最好（1 元变 8.53 元，全天 4.40 元，白天 1.27 元）；原样看是全天最高，因为它波动大。这里没有扣成本，扣了成本要看图 1。",
        K_DESC,
    )

    # ---------------------------------------------------------------- figure 3: edge by year
    ey = p4["edge_by_year_pct"]
    yrs = sorted(ey, key=int)
    f3 = go.Figure()
    f3.add_trace(
        go.Bar(
            x=yrs,
            y=[ey[y]["gross"] for y in yrs],
            name="不扣成本",
            marker_color=GRAY,
            hovertemplate="%{x}：%{y:+.1f}%<extra>不扣成本</extra>",
        )
    )
    f3.add_trace(
        go.Bar(
            x=yrs,
            y=[ey[y]["net_1x"] for y in yrs],
            name="扣每边 0.5 bp",
            marker_color=BLUE,
            hovertemplate="%{x}：%{y:+.1f}%<extra>0.5 bp</extra>",
        )
    )
    f3.update_layout(barmode="group", bargap=0.25)
    f3.update_yaxes(title="隔夜账减全天持有（% 账户，当年加总）")
    g3 = fig_html(
        f3,
        "图 3　每年隔夜账比全天持有多赚多少（P7 两次看数那条序列按年拆开）",
        "灰柱是不扣成本，蓝柱扣每边 0.5 bp；两柱之差就是一年的成交成本（约 4–5%）。",
        "1990 年代大多数年份灰柱很高；2000 年以后灰柱在 0 上下，蓝柱大多在 0 以下。2001 和 2020 年的跳空让账户比全天持有亏得多。",
        K_POST,
        height=380,
    )

    # ---------------------------------------------------------------- tables
    def link_cn(r):
        lk = r["link"]
        if lk in LINK:
            return LINK[lk]
        name = lk.split(":", 1)[1]
        return "失效条件：" + FAIL.get(
            name, "不可测（收盘失衡）" if "imbalance" in name else "不可测（谁在开盘买）"
        )

    t2 = tbl(
        ["检验", "环节", "推论（计划）", "被否定的条件（计划）", "数据显示", "结果"],
        [[CN[c], link_cn(r), *T2[c], STATUS[r["status"]]] for c, r in res.items()],
        "表 2　经济链条逐环检验（计划第 3 节的每一行）",
        "前六行是卡片成立要靠的链条（谁付钱、压力、痕迹）；“失效条件”几行测算卡片自己写的失败情形。推论和条件是计划里提前写好的（英文原文在 eda_plan.md）。",
        "只有“收益在夜里”和两项数据核对成立；卡片点名的付钱的人一个也没留下痕迹：跳空风险没有补偿，大波动日和大跌之后的夜反而更低。",
        K_DESC,
    )
    t3 = tbl(
        ["看数", "窗口", "每月平均超额，扣每边 0.5 bp", "单边 p / 族内 BH 调整", "账本"],
        [
            ["P7-1", "1993-05 到 2009-12（以前没人读过）", f"<b>{pc(100 * l1['mean'], 3)}</b>，NW t {l1['t']:.2f}，{l1['n']} 个月", f"{l1['p_value']:.3f} / {l1['bh_adjusted_p']:.3f}", "第 90 行"],
            ["P7-2", "2010-01 到 2021-12（看过）", f"<b>{pc(100 * l2['mean'], 3)}</b>，NW t {l2['t']:.2f}，{l2['n']} 个月", f"{l2['p_value']:.3f} / {l2['bh_adjusted_p']:.3f}", "第 91 行"],
        ],
        "表 3　两次计数的预测看数（族 flow_positioning，证据 novel）",
        "计划第 6 节：P7-1 要 t ≥ 1.65、P7-2 为正、在 2 bp 时也为正才写规格；P7-1 ≤ 0 或两次方向相反且 |t| 都 ≥ 1 就关闭；0.5 bp 时为正而 2 bp 时为负是“收窄”。",
        f"P7-1 为正（每年约 {pc(d1['net_1x']['pct_yr'])}），t 只有 {l1['t']:.2f}；P7-2 为负。方向相反，但 P7-1 的 |t| 差一点到 1，所以没碰到关闭线。",
        K_LOOK,
    )  # fmt: skip

    def cell(x):
        return f"{pc(x['pct_yr'])}（{x['t']:.2f}）"

    t4 = tbl(
        ["细节（每年，括号里是 t）", "P7-1（1993–2009）", "P7-2（2010–2021）"],
        [
            ["不扣成本", cell(d1["gross"]), cell(d2["gross"])],
            ["扣每边 0.5 bp（看数本身）", cell(d1["net_1x"]), cell(d2["net_1x"])],
            ["每边 2 bp（筛选下限）", cell(d1["floor_2bp"]), cell(d2["floor_2bp"])],
            ["等贝塔（仓位 1，不放大），0.5 bp", cell(d1["equal_beta_1x"]), cell(d2["equal_beta_1x"])],
            ["只到 1999 / 2000 年起", f"{cell(d1['to_1999'])} / {cell(d1['from_2000'])}", "—"],
            ["去掉 2020 年", "—", cell(d2["without_2020"])],
        ],
        "表 4　两次看数的细节（计划里写好要报告的，只展示）",
        "每一行换一个条件。“等贝塔”是不放大仓位、只在夜里持有 1 倍。",
        "不扣成本时 1993–2009 每年 +8.5%（t 2.07），但几乎全在 1990 年代；2000 年起扣成本只剩 +0.8%。2 bp 时两段都大幅为负。",
        K_LOOK + "（细节，只展示，不判断）",
    )  # fmt: skip
    ep = res["gap_crashes"]["numbers"]
    names = {
        "G1": "1997-10 亚洲危机",
        "G2": "2001-09 9·11 复市",
        "G3": "2008-09 到 11 雷曼",
        "G4": "2011-08 美国降级",
        "G5": "2015-08-24 开盘",
        "G6": "2018-02 波动率崩盘",
        "G7": "2020-02 到 03 新冠",
    }
    rows5 = [
        [
            k + " " + v,
            f"{ep[k]['w_mean']:.2f}",
            pc(ep[k]["hold_pct"]),
            pc(ep[k]["night_pct"]),
            "<b>没过</b>" if k in ep["fail"] else "过",
        ]
        for k, v in names.items()
    ]
    t5 = tbl(
        ["事件", "平均仓位 w", "全天持有", "隔夜账（0.5 bp）", "10% 线（比持有多亏且超过 10%）"],
        rows5,
        "表 5　七次跳空事件（计划第 4 节）",
        "每次事件窗口里两本账各亏多少。只有比全天持有多亏、又超过账户 10% 才算这张卡自己的失败。",
        "2001 年复市那一夜（−8.2%）和 2020 年 3 月的几夜，在接近 2 倍的仓位上让账户多亏了 13 和 5 个点；2008、2011、2015、2018 年反而比持有亏得少。",
        K_TRAIN,
    )  # fmt: skip
    rows6 = [[p, pc(v["night_pct_yr"]), pc(v["day_pct_yr"]), f"{v['w']:.2f}", pc(v["edge_gross_pct_yr"]), f"{v['cost_1x_pct_yr']:.1f}% / {v['cost_floor_pct_yr']:.1f}%", pc(v["edge_1x_pct_yr"])]
             for p, v in bp.items()]  # fmt: skip
    t6 = tbl(
        ["时期", "夜（每年）", "白天（每年）", "平均仓位 w", "超额，不扣成本", "成本 0.5 bp / 2 bp", "超额，扣 0.5 bp"],
        rows6,
        "表 6　失败复盘：边际从哪里来、成本吃掉多少",
        "超额 = 隔夜账减全天持有，都减现金。成本 = 2 × w × 每边成本 × 252。",
        "1990 年代夜比白天多 20 个点，放大后不扣成本每年 +12.8%；2000 年代 +5.6%，2010–2021 只有 +0.5%。成本每年 4–5%（0.5 bp）或 17–19%（2 bp），按 0.5 bp 算，2000–2009 年几乎吃光边际，2010 年起比边际还大。",
        K_POST,
    )  # fmt: skip
    t7 = tbl(
        ["范围选择", "卡片选的", "另一个选择", "P7-1（1993–2009）", "P7-2（2010–2021）"],
        [
            ["仓位", "等波动（w ≤ 2）", "等贝塔（w = 1）", f"{pc(d1['net_1x']['pct_yr'])} 对 {pc(d1['equal_beta_1x']['pct_yr'])}", f"{pc(d2['net_1x']['pct_yr'])} 对 {pc(d2['equal_beta_1x']['pct_yr'])}"],
            ["成本", "每边 0.5 bp", "不扣", f"{pc(d1['net_1x']['pct_yr'])} 对 {pc(d1['gross']['pct_yr'])}", f"{pc(d2['net_1x']['pct_yr'])} 对 {pc(d2['gross']['pct_yr'])}"],
            ["成本", "每边 0.5 bp", "每边 2 bp", f"{pc(d1['net_1x']['pct_yr'])} 对 {pc(d1['floor_2bp']['pct_yr'])}", f"{pc(d2['net_1x']['pct_yr'])} 对 {pc(d2['floor_2bp']['pct_yr'])}"],
            ["窗口", "1993–2009", "只看 2000–2009", f"{pc(d1['net_1x']['pct_yr'])} 对 {pc(d1['from_2000']['pct_yr'])}", "—"],
        ],
        "表 7　范围比较：卡片假设好的选择，换一个会怎样（失败复盘第 4 步）",
        "同样的日子，每行只换一个选择；数字都来自已记录的看数和它们的细节。",
        "扣成本后，2000–2009 年只剩约 +0.8%，2010 年起为负，换哪个选择都救不回来。不放大仓位更差：那样等于放弃了全天的收益。",
        K_POST,
    )  # fmt: skip
    q = res["open_print_quality"]["numbers"]["years"]
    rows8 = [[y, q[y]["tick"], f"{100 * q[y]['observed_share']:.1f}%", f"{100 * q[y]['expected_share']:.1f}%", "标记" if int(y) in res["open_print_quality"]["numbers"]["flagged"] else ""]
             for y in ["1993", "1994", "1996", "1999", "2001", "2006", "2010", "2016", "2017", "2020", "2024"]]  # fmt: skip
    t8 = tbl(
        ["年", "最小价位", "开盘等于前收盘（实际）", "按价位和隔夜波动推算", "实际超过推算的两倍"],
        rows8,
        "表 8　P1 开盘价检查（规则在计划第 3a 节修订：只有缺失或在高低之外才剔除，没有一年被剔除）",
        "推算比例 ≈ 最小价位 ÷（2.5 × 前收盘到开盘变动的标准差，美元）。实际远高于推算，说明有的开盘价可能是“陈旧的”（照抄前收盘）。",
        "1993 年的 14% 大多是真成交（推算 10.5%）。2016、2017 年明显偏高（23 天）：这些天夜里记为 0、整天的波动算给白天，对“夜里赚钱”这个假设是不利的，所以保留是保守的。如果这些夜等于当年平均，P7-2 每年只高约 0.07%。",
        K_DESC,
    )  # fmt: skip
    t9 = tbl(
        ["和谁比", "相关（训练期月度）"],
        [["SPY 超额收益", f"{p8['corr_spy_excess']:+.2f}"], ["底仓 M-010（运行 d8cba4eb）", f"{p8['corr_m010']:+.2f}（{p8['m010_months']} 个月）"], ["当月 VIX 变化", f"{p8['corr_dvix']:+.2f}"]],
        "表 9　P8 冗余：隔夜账减全天持有的月收益和什么相关",
        "如果和 VIX 变化负相关，说明它是在卖波动率；正相关则相反。",
        "和 SPY 负相关（−0.43）、和 VIX 上升正相关（+0.21）：市场跌的月份全天持有亏得更多，所以超额反而高；它不是卖波动率的收益。和底仓几乎不相关。",
        K_TRAIN,
    )  # fmt: skip

    notation = notation_table(
        [
            ["O_t,\\ C_t", "O、C", "SPY 在交易日 t 的开盘价和收盘价（实际成交价）", "美元", "2020-03-16 开盘 241.18"],
            ["D_t", "D", "t 日除息的现金分红，算在前一天收盘持有的人头上，所以属于夜里", "美元", "每年 3 到 5 次"],
            ["r^N_t = (O_t + D_t)/C_{t-1} - 1", "夜", "前一天收盘到当天开盘的收益（含分红）", "%", "2020-03-16 为 −10.4%"],
            ["r^D_t = C_t/O_t - 1", "白天", "开盘到收盘的收益", "%", "2008-10-09 为 −9.0%"],
            ["r^A_t", "全天", "收盘到收盘的总收益；(1+夜)(1+白天) = 1+全天", "%", "训练期每年约 +9.7%（超额）"],
            ["\\hat\\sigma^A,\\ \\hat\\sigma^N", "sigma", "过去 63 天全天收益和隔夜收益的标准差（到前一天为止）", "%", "隔夜大约是全天的一半多"],
            ["w_t = \\min(2,\\ \\hat\\sigma^A/\\hat\\sigma^N)", "w", "隔夜账的仓位：让它和全天持有一样波动，最多 2 倍", "倍", f"训练期平均 {p1['w_mean']:.2f}，{100 * p1['w_capped_share']:.0f}% 的天数顶到 2"],
            ["c_t", "c", "当天的现金收益（3 个月国库券 DTB3 ÷ 252）", "%", "2007 年平均 0.017%/天"],
            ["\\text{bp}", "基点", "万分之一；每边 0.5 bp = 每成交 1 万美元付 0.5 美元", "无", "两次成交 × 1.8 倍 × 0.5 bp × 252 天 ≈ 每年 4.5%"],
        ],
        delim=("$", "$"),
    )  # fmt: skip
    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.65}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left;vertical-align:top}th{background:#f4f4f4}.cap{font-weight:600;margin:16px 0 0}
.kind{font-size:12px;color:#7a5c00;margin:0 0 4px}.how,.means{font-size:13.5px;margin:3px 0}.how b{color:#1f5fa8}.means b{color:#1e7d32}
.verdict{background:#f0f6ff;border-left:4px solid #1f77b4;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    body = f"""
<h1>IDEA-113 EDA：标普 500 只在夜里持有（收盘买、开盘卖），能比全天持有赚得多吗？（G231）</h1>
<p class='note'>研究员 bond-state，2026-12-22。数据：SPY 日数据，开盘价、收盘价和含分红收益（yfinance，签收，一家数据商到底）；FRED 3 个月国库券和 VIX；ES 期货只用来核对（Databento，2010-06 到 2021-12）。描述读到 2025-09-30；两次看数只读训练期到 2021-12-31。</p>
<div class='disc'><b>前提：</b>收益都减现金。隔夜账每天收盘买、第二天开盘卖，仓位按全天持有的波动放大（最多 2 倍），每天两次成交，成本每边 0.5 bp（竞价成交）并列出筛选规则 3 的下限每边 2 bp。之前看过的数据：最佳底仓 EDA 和流量特征探索读过 2010–2021 年 ES 的夜和白天，所以 P7-2 不是新证据；1993–2009 年这里没人读过（P7-1）。开盘价检查的规则在读任何收益之前经主管同意修订（计划第 3a 节）。</div>
<div class='toc'><b>目录：</b>结论 · 1. 怎么做的（公式、符号说明、成本算例）· 2. 账户走势（图 1，表 1）· 3. 夜和白天（图 2）· 4. 链条逐环（表 2）· 5. 收益：两次看数（表 3–4）· 6. 失败复盘（图 3，表 5–7）· 7. 标准面板（表 8–9）· 8. 接下来 · 9. 数字从哪里来</div>

<h2>结论</h2>
<div class='verdict'>
<p><b>按计划第 6 节是“收窄”（narrow）：0.5 bp 时为正、2 bp 时为负，按规则要等负责人对竞价成本的决定。我的看法是关闭，不建议把成本问题拿给负责人。</b></p>
<p>SPY 的收益确实多在夜里，但这主要是 1990 年代的事：那时夜里每年 {pc(bp['1993-1999']['night_pct_yr'])}，白天 {pc(bp['1993-1999']['day_pct_yr'])}。
以前没人读过的 1993–2009 年（P7-1），隔夜账扣每边 0.5 bp 后每年比全天持有多 {pc(d1['net_1x']['pct_yr'])}，t 只有 {l1['t']:.2f}；2000 年起只剩 {pc(d1['from_2000']['pct_yr'])}。看过的 2010–2021 年（P7-2）每年 {pc(d2['net_1x']['pct_yr'])}；2022 年以后（只描述）{pc(res['crowded_now']['numbers']['edge_1x_pct_yr']['post'])}。</p>
<p>卡片点名的付钱的人都没有留下痕迹：跳空风险没有补偿（波动最高时夜里赚得最少），大波动日和大跌之后的夜反而更低。要和全天持有一样波动，仓位得放大约 1.8 倍、每天成交两次，0.5 bp 时一年成本就 4–5%，2000–2009 年几乎吃光边际，2010 年起比边际还大。2001 年复市和 2020 年 3 月的跳空，在这个仓位上都比全天持有多亏，超过 10% 线。</p>
</div>

<h2>1. 怎么做的</h2>
<ol>
<li><b>拆开一天：</b>每天的收益拆成“夜”（前一天收盘到当天开盘，含当天除息的分红）和“白天”（开盘到收盘），两者相乘正好是全天。</li>
<li><b>隔夜账：</b>每天收盘买 SPY、第二天开盘卖；仓位 w = 过去 63 天全天波动 ÷ 隔夜波动，最多 2 倍，让它和全天持有一样波动。</li>
<li><b>检验：</b>两次计数的看数（表 3）比较隔夜账和全天持有每月的差；描述性检验（表 2）；七次跳空事件（表 5）；看数之后的拆分和范围比较只描述。</li>
</ol>
<div class='formula'>夜 $r^N_t=(O_t+D_t)/C_{{t-1}}-1$；白天 $r^D_t=C_t/O_t-1$；仓位 $w_t=\\min(2,\\hat\\sigma^A/\\hat\\sigma^N)$；每天的超额 $=w_t\\,(r^N_{{t+1}}-c)-2\\,w_t\\times 0.5\\text{{ bp}}-(r^A_{{t+1}}-c)$。</div>
<section class='notation'>{notation}</section>
<p><b>成本算一遍：</b>训练期平均仓位 {p1['w_mean']:.2f} 倍，每天收盘买一次、开盘卖一次，一年 252 天：2 × 1.8 × 0.5 bp × 252 ≈ 4.5% 一年；按 2 bp 的下限就是约 18%。1990 年代不扣成本的边际每年 {pc(bp['1993-1999']['edge_gross_pct_yr'])}，付得起；2000 年代 {pc(bp['2000-2009']['edge_gross_pct_yr'])}，扣完只剩约 +0.8%；2010–2021 年 {pc(bp['2010-2021']['edge_gross_pct_yr'])}，付不起。</p>

<h2>2. 账户走势</h2>
{chart}
{curve_how}

<h2>3. 夜和白天</h2>
{g2}

<h2>4. 链条逐环：谁付钱、压力、痕迹</h2>
{t2}

<h2>5. 收益：两次看数</h2>
{t3}
{t4}

<h2>6. 失败复盘</h2>
<p><b>哪里断了：</b>收益这一环，扣成本之后、1990 年代之后。P7-1 t {l1['t']:.2f}（写规格要 1.65），2 bp 时每年 {pc(d1['floor_2bp']['pct_yr'])}；P7-2 为负。痕迹这一环也断了：说明谁付钱的四行里三行被否定。</p>
<p><b>数据里为什么：</b>一是夜里的优势主要在 1990 年代（图 2，表 6）。二是要和全天持有一样波动就得放大约 1.8 倍，成本也跟着放大。三是跳空风险是兑现了，不是拿到了补偿：2001 年 9 月 17 日复市那一夜 −8.2%、2020 年 3 月 16 日 −10.4%，在接近 2 倍的仓位上，比全天持有多亏 13 和 5 个点（表 5）。四是熊市里反弹发生在白天：熊市状态的日子全天持有每年 +14.5%，隔夜账 −23.8%。陈旧的开盘价不是原因（表 8），ES 期货核对相关 0.997。</p>
{g3}
{t5}
{t6}
{t7}
<p><b>该加什么（都是看到结果之后写的，没有检验）：</b></p>
<ol>
<li><b>只在非熊市时隔夜持有（排得低）。</b>非熊市的日子训练期超额每年 +3.8%（0.5 bp），但大多来自 1990 年代，而且这个拆分已经在这里读过，只能用没看过的月份检验；也说不出现在谁在付钱。</li>
<li><b>把“夜里收益占比”当作条件变量而不是一本账。</b>它也许能提示开盘时追关注的买盘是不是太挤；需要散户开盘买单数据，湖里没有：这是一条 blocked by 数据线，不是检验。</li>
<li><b>这本账本身没有下一个假设。</b>已发表的结果（期货隔夜漂移 2021–25 年接近 0，隔夜 ETF 关闭）和 SPY 自己 2022–2025 年都和这次 EDA 一致。</li>
</ol>

<h2>7. 标准面板</h2>
{t8}
{t9}
<p>P2：隔夜账对当天全天收益的贝塔 {pan['P2']['beta_same']:.2f}，对第二天 {pan['P2']['beta_next']:+.2f}。P3：最差的夜 2020-03-16 −10.4%、2008-10-24 −8.3%、2001-09-17 −8.2%；最差的白天 2008-10-09 −9.0%；偏度 夜 {p3['skew']['rN']:+.2f}、白天 {p3['skew']['rD']:+.2f}、全天 {p3['skew']['rA']:+.2f}：夜里的尾部更厚。
训练期隔夜账（0.5 bp）每年 {pc(p3['train']['book_1x']['ann_pct'])}、波动 {p3['train']['book_1x']['vol_pct']:.1f}%；全天持有 {pc(p3['train']['hold']['ann_pct'])}、{p3['train']['hold']['vol_pct']:.1f}%。P4：训练期 7,219 天里 vol_spike {p4['sessions_in_state_train']['vol_spike']} 天、equity_bear {p4['sessions_in_state_train']['equity_bear']} 天。<span class='kind'>（{K_TRAIN}）</span></p>

<h2>8. 接下来</h2>
<p>等研究主管决定（DX54）。按规则是“收窄”（等负责人决定竞价成本）；我建议关闭，不把成本问题拿给负责人，因为即使成本为 0，2000 年以后的边际也撑不起一个仓位。没有写规格，没有花新的试验；2025-10 以后的数据没有读。PR 不合并，等主管。</p>

<h2>9. 数字从哪里来</h2>
<ul>
<li>计划：<code>eda_plan.md</code>（8135d085，任何数据运行之前提交；第 3a 节 0edf8cc7，经主管同意，在读任何收益之前）。</li>
<li>代码：<code>overnightdata.py</code>（序列和账户）、<code>checks.py</code>、<code>run_looks.py</code>、<code>run_panels.py</code>，本页 <code>build_page.py</code>。</li>
<li>结果：<code>eda_results.json</code>、<code>p7_looks.json</code>（信号账本第 90、91 行）、<code>data/p7_detail.json</code>、<code>data/panels.json</code>、<code>data/book_daily.csv.gz</code>（图 1）、<code>data/night_day.csv.gz</code>（图 2）。</li>
<li>模型谱系：M-197（隔夜账）、M-198（2 bp）、M-199（对照）在 <code>alpha_research/research/lineage/models.yaml</code>。</li>
<li>工作记录：<code>eda.md</code>（英文，和本页同样的内容）。</li>
</ul>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-113 EDA：标普 500 只在夜里持有（G231）</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
</body></html>
"""
    old = OUT.read_text() if OUT.exists() else ""
    box = re.search(r'<section id="lead-note".*?</section>', old, flags=re.S)
    if box:
        page = page.replace("</h1>", "</h1>" + box.group(0), 1)
    # figure 2 is a plain Plotly figure: the same-volatility view is added to the finished page (chart 2 of the page)
    page = same_vol.apply(page, {2: {"basis": "cash", "no_cash": ["只拿白天（开盘到收盘）"]}})
    OUT.write_text(page)
    print("wrote", OUT, len(page) // 1024, "KB")
    _ = np


if __name__ == "__main__":
    main()
