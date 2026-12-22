"""IDEA-112 EDA owner page (G229): 2026-12-22_IDEA-112_全市场内部人买入_数据探索.html, Chinese, from the saved results only (no data run).

Reads eda_results.json, p7_looks.json, data/p7_detail.json, data/panels.json, data/book_daily.csv.gz and
data/monthly.csv.gz. The return curve is drawn with knowledge.shared.book_chart (G139), names from the lineage
registry (M-195, M-196). Every chart and table carries its number, 怎么看 / 说明什么 and the time and kind of its
numbers. The lead's box (section#lead-note) is carried over if the page has one.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_insider-market-tilt/build_page.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-22_IDEA-112_全市场内部人买入_数据探索.html"
J = lambda p: json.loads((HERE / p).read_text())  # noqa: E731

K_DESC = "描述性检验 · 2026-12-21 运行 · 申报数据到 2025-09-30；凡是读市场收益的只读训练期到 2021-12-31"
K_TRAIN = "描述性 · 2026-12-21 运行 · 只用训练期 2010-01 到 2021-12（2022 年以后的收益留给最终运行）"
K_LOOK = "记录的 P7 看数 · 2026-12-21 记录一次 · 训练期 · 信号账本第 88、89 行"
K_POST = "事后描述 · 看数之后算的 · 把已记录的 P7-2 序列拆开看 · 不加看数，不决定任何事"
K_FILE = "描述性 · 2026-12-21 运行 · SEC 内部人申报 2006-01 到 2025-09（只数申报，不读收益）"
STATUS = {"holds": "成立", "refuted": "<b>被否定</b>", "undecided": "未定（描述）"}
LINK = {"who": "谁付钱", "pressure": "压力", "trace": "痕迹", "returns": "收益"}
FAIL = {
    "vol_spike": "波动骤升",
    "equity_bear": "股市熊市",
    "qe_expanding": "央行扩表",
    "post_2021": "2021 年以后",
}
T2 = {
    "buyers_are_insiders": ("买入是高管和董事自己的判断，不是计划内交易", "符合条件的买入申报里，有高管或董事的不到一半",
                            "80% 的 377,777 份买入申报（2006 到 2025-09）有高管或董事（最低的一年 71%）；2023-04 以后回答了 10b5-1 勾选框的 26,021 份高管董事买入申报中，勾选的只有 4.2%"),
    "buying_follows_falls": ("整体看，内部人在市场下跌之后买入", "相关为正",
                             "买入广度 b 和 SPY 过去 63 天收益的秩相关 −0.49，过去 126 天 −0.68（2006-12 到 2021-12，180 个月末）"),
    "not_only_price": ("分数含有价格以外的信息", "和 SPY 过去 6 个月收益的秩相关低于 −0.8（那就只是价格信号）",
                       "分数 s 和 SPY 过去 126 天收益的秩相关 −0.53，和离 252 天高点的回撤 −0.38（2009-11 到 2021-12，145 个月末）"),
    "not_a_filer_count": ("分数跟着买入走，不是跟着申报公司的多少走", "和只用买入公司数算的分数相关低于 0.5",
                          "相关 0.97；线性趋势只解释 b 方差的 21%；一年里有申报的公司 5,207 到 7,849 家"),
    "sales_mirror": ("卖出带着反方向的看法，更弱", "（描述）", "b 和卖出广度的秩相关 −0.70；卖出广度和 SPY 过去 126 天收益 +0.54（到 2021-12）"),
    "episodes": ("崩盘里买入跳升而波动还在涨，倾斜在最坏的时候加风险", "训练期倾斜账户的最大回撤比一直持有深五分之一以上",
                 "四次事件（倾斜对持有）：E1 −19.6% 对 −17.8%（平均仓位 1.08），E2 −12.0% 对 −11.7%（1.36），E3 −22.9% 对 −19.2%（0.99），E4 −26.4% 对 −33.4%（0.79）；训练期月度账户最大回撤 −19.8% 对 −24.0%：没有更深"),
    "early_in_bears": ("长期下跌里内部人买得太早", "（只测算失败的大小）",
                       "训练期以 equity_bear 开始的持有期只有 1 个（2020-03-31 定的仓位，即 2020 年 4 月，倾斜 +7.42%）；另外 11 个熊市月末在 2008–09，第一个分数之前：测不了"),
    "easy_money": ("央行扩表把一切都抬起来时，内部人的谨慎说明不了什么", "（只测算失败的大小）", "扩表月份倾斜扣成本每月 +0.114%（63 个月），其余 +0.141%（80 个月）：差不多"),
    "measure_drift": ("表格规则的变化改变申报的内容，指标会漂移", "（描述）",
                      "2022-01 到 2025-09 对 2010–2021：每月买入申报 974 对 1,208，b 0.181 对 0.202，平均分数 −0.37 对 −0.16（2021 年以后的收益没读）"),
    "plan_trades": ("计划内（10b5-1）的买入不是看法", "（描述）", "2023-07 以后，有勾选 10b5-1 买入的公司占买入公司的 2.4%；去掉它们 b 平均只低 0.004（27 个月末）"),
}  # fmt: skip
CN = {
    "buyers_are_insiders": "买的人是内部人", "buying_follows_falls": "跌了之后才买", "not_only_price": "不只是价格",
    "not_a_filer_count": "不是申报公司数", "sales_mirror": "卖出是镜像", "episodes": "四次下跌事件", "early_in_bears": "熊市里买得太早",
    "easy_money": "宽松的钱", "measure_drift": "指标漂移", "plan_trades": "计划内交易",
}  # fmt: skip
BLUE, ORANGE, GRAY = "#2a6fdb", "#d9730d", "#888888"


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


def pc(x, k=2):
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
    mon = pd.read_csv(HERE / "data" / "monthly.csv.gz", index_col=0, parse_dates=True)

    # ---------------------------------------------------------------- figure 1: the curve (book_chart)
    cur = pd.read_csv(
        HERE / "data" / "book_daily.csv.gz", index_col=0, parse_dates=True
    )
    specs = {
        "tilt": BookSpec("M-195 IDEA-112 内部人买入倾斜（SPY 仓位 1+s/4，扣 1 倍成本）", "月末按全市场内部人买入广度的分数定 SPY 仓位 0.5–1.5，跳过一个交易日持有到下个月末",
                         BLUE, main=True, holds="SPY", differs="主账", excess=True),
        "hold": BookSpec("M-196 IDEA-112 对照：一直持有 SPY", "仓位固定为 1", GRAY, dash="dash", holds="SPY", differs="不倾斜", excess=True),
    }  # fmt: skip
    hold_w = (mon["m"].dropna() * 100).rename("SPY").to_frame()
    days = cur.index
    pos = days.searchsorted(hold_w.index)
    hold_w.index = days[[min(p + 2, len(days) - 1) for p in pos]]
    hold_w = hold_w[~hold_w.index.duplicated(keep="last")].reindex(days).ffill()
    chart = book_chart(
        cur, specs, holdings=hold_w, holdings_book="tilt", sleeves={"SPY": "股票"}, labels={"SPY": "标普 500（SPY）"},
        marks=[("2020-02-19", "新冠下跌"), ("2016-01-04", "后半段 →")], element_id="bc1", fig_label="图 1", table_label="表 1",
        caption="训练期 2010-01-06 到 2021-12-31 的日超额收益（减 3 个月国库券）。2022 年以后不画：留给最终运行。",
    )  # fmt: skip
    curve_how = (
        "<p class='how'><b>怎么看：</b>蓝线（倾斜）和灰线（一直持有）的差就是倾斜本身赚的；下面一格是 SPY 仓位，在 50% 到 150% 之间。点“新冠下跌”可以从 2020-02-19 开始看。</p>"
        f"<p class='means'><b>说明什么：</b>2010 到 2019 年两条线几乎贴在一起：2010、2013、2014、2017 年蓝线落后（内部人买得少、仓位低于 1，市场却在涨），2012、2015、2019 年追回来，十年加起来倾斜只多赚约 4%。"
        f"差距几乎全部来自 2020 年：下跌前仓位 0.73，反弹时 1.5。全期倾斜每年 {pc(p3['daily']['tilt_ann_pct'], 1)}，持有 {pc(p3['daily']['hold_ann_pct'], 1)}；最大回撤 {p3['daily']['tilt_mdd_pct']:.1f}% 对 {p3['daily']['hold_mdd_pct']:.1f}%。</p>"
        f"<p class='kind'>{K_TRAIN}</p>"
    )  # fmt: skip

    # ---------------------------------------------------------------- figure 2: the score over time
    s = mon["s"].dropna()
    f2 = go.Figure()
    for a, b in [
        ("2011-07-22", "2011-10-03"),
        ("2015-08-17", "2016-02-11"),
        ("2018-09-20", "2018-12-24"),
        ("2020-02-19", "2020-03-23"),
    ]:
        f2.add_vrect(x0=a, x1=b, fillcolor="#c0392b", opacity=0.12, line_width=0)
    f2.add_vrect(
        x0="2022-01-01",
        x1="2025-09-30",
        fillcolor="#999999",
        opacity=0.10,
        line_width=0,
    )
    f2.add_trace(go.Scatter(x=s.index, y=s, name="分数 s（36 个月 z，截在 ±2）", line=dict(color=BLUE, width=2),
                            hovertemplate="%{x|%Y-%m}：%{y:.2f}<extra></extra>"))  # fmt: skip
    f2.add_hline(y=0, line_color="#555", line_width=1)
    f2.update_yaxes(title="分数 s（无单位）", range=[-2.3, 2.3])
    g2 = fig_html(
        f2,
        "图 2　全市场内部人买入广度的分数，2009-12 到 2025-09",
        "分数高 = 买入的公司比过去三年多，仓位 1+s/4 就高。红色是计划里的四次下跌（E1–E4），灰色是 2022 年以后（只看申报，不读收益）。",
        "分数在每次下跌之后跳高（2011、2015–16、2020），在长时间上涨里一直偏低（2013–14、2017、2021）。所以倾斜做的是“跌了多买、涨了少买”，和价格反转很像（秩相关 −0.53）。2022 年以后分数平均 −0.37：仓位平均约 0.91。",
        K_FILE,
    )

    # ---------------------------------------------------------------- figure 3: the tilt by year (failure review)
    by = fr["by_year"]
    yrs = [y for y in sorted(by, key=int) if int(y) >= 2010]
    f3 = go.Figure(go.Bar(x=yrs, y=[by[y]["sum_pct"] for y in yrs], marker_color=[BLUE if by[y]["sum_pct"] >= 0 else ORANGE for y in yrs],
                          hovertemplate="%{x}：%{y:+.2f}%<extra></extra>"))  # fmt: skip
    f3.update_yaxes(title="倾斜本身的收益，扣 1 倍成本（% 账户，当年加总）")
    g3 = fig_html(
        f3,
        "图 3　倾斜本身每年赚多少（P7-2 那条序列按年拆开）",
        "每根柱是一年里 (m−1)×SPY 超额收益的加总，扣成本。蓝色赚，橙色亏。",
        f"2020 年一年 {pc(by['2020']['sum_pct'], 1)}，其余年份有赚有亏、加起来接近 0。最好的三个月（2020-04、2020-03、2015-10）占全部 {fr['total_sum_pct']:.1f}% 的 {100 * fr['top3_share_of_total']:.0f}%；去掉它们每月 {pc(100 * fr['without_top3']['mean'], 3)}（t {fr['without_top3']['t']:.2f}）。",
        K_POST,
    )

    # ---------------------------------------------------------------- figure 4: P2 fifths
    fifth = d1["by_fifth"]
    f4 = go.Figure(go.Bar(x=["最低", "第二", "第三", "第四", "最高"], y=[100 * fifth[k] for k in sorted(fifth)], marker_color=BLUE,
                          hovertemplate="%{x}：%{y:.1f}%<extra></extra>"))  # fmt: skip
    f4.update_yaxes(title="之后 252 天 SPY 超额收益（%）")
    g4 = fig_html(
        f4,
        "图 4　按分数五等分，之后一年 SPY 的超额收益（P2，训练期 132 个月末）",
        "横轴是分数从低到高的五组，纵轴是每组之后 252 个交易日 SPY 的平均超额收益。",
        "从低到高单调上升（12.2% 到 18.0%），方向和卡片说的一样。但相邻月份的一年收益重叠 11 个月，132 行只相当于约 11 个独立的年份；P7-1 的 t 只有 1.35。",
        K_LOOK + "（P7-1 的细节，只展示）",
    )

    # ---------------------------------------------------------------- tables
    def link_cn(r):
        lk = r["link"]
        if lk in LINK:
            return LINK[lk]
        name = lk.split(":", 1)[1]
        return "失效条件：" + FAIL.get(name, "不可测（2023 年以前没有 10b5-1 勾选框）")

    t2 = tbl(
        ["检验", "环节", "推论（计划）", "被否定的条件（计划）", "数据显示", "结果"],
        [[CN[c], link_cn(r), *T2[c], STATUS[r["status"]]] for c, r in res.items()],
        "表 2　经济链条逐环检验（计划第 3 节的每一行）",
        "前五行（谁付钱、压力、痕迹）是卡片成立要靠的链条；“失效条件”几行测算卡片自己写的失败情形有多大。推论和条件是计划里提前写好的（英文原文在 eda_plan.md），这里是中文意思。",
        "链条的前半段都成立：买的确实是高管董事，他们确实在下跌后买，分数也不只是价格。断在最后一环“收益”（表 3）。",
        K_DESC,
    )
    t3 = tbl(
        ["看数", "问题", "统计量（训练期）", "单边 p / 族内 BH 调整", "账本"],
        [
            ["P7-1", "分数能不能预测之后 252 个交易日 SPY 的超额收益（跳过一天）",
             f"斜率 {l1['slope']:+.4f}（分数每高 1，之后一年多 {100 * l1['slope']:.1f}%），NW t {l1['t']:.2f}（滞后 12），{l1['n']} 个月末", f"{l1['p_value']:.3f} / {l1['bh_adjusted_p']:.3f}", "第 88 行"],
            ["P7-2", "倾斜本身扣 1 倍成本后每月平均赚钱吗", f"均值 <b>{pc(100 * l2['mean'], 3)}</b>/月，NW t {l2['t']:.2f}（滞后 1），{l2['n']} 个月",
             f"{l2['p_value']:.3f} / {l2['bh_adjusted_p']:.3f}", "第 89 行"],
        ],
        "表 3　两次计数的预测看数（族 value，证据 novel）",
        "计划第 6 节：P7-1 要 t ≥ 2.0 才写规格，t &lt; 1.0 就关闭；1.0 到 1.65 之间是“收窄，关闭之前先做失败复盘”。",
        f"两个都是正的，但都不够：P7-1 t {l1['t']:.2f}，落在“收窄”那一档。去掉 2020-02 到 2020-06：P7-1 斜率还是正的但 t 只有 {d1['without_covid_windows']['t']:.2f}，P7-2 变成 {pc(100 * d2['without_2020_02_06']['mean'], 3)}。",
        K_LOOK,
    )  # fmt: skip
    t3b = tbl(
        ["细节", "P7-1 斜率（t）", "P7-2 每月（t）"],
        [
            ["加 SPY 过去 24 个月收益做控制（Lakonishok & Lee）", f"{d1['with_prior24_control']['slope']:+.4f}（{d1['with_prior24_control']['t']:.2f}）", "—"],
            ["IWM（小盘，论文里效应在这里）", f"{d1['iwm']['slope']:+.4f}（{d1['iwm']['t']:.2f}）", "—"],
            ["63 天", f"{d1['h63']['slope']:+.4f}（{d1['h63']['t']:.2f}）", "—"],
            ["不扣成本 / 扣 2 倍成本", "—", f"{pc(100 * d2['gross']['mean'], 3)}（{d2['gross']['t']:.2f}）/ {pc(100 * d2['net2']['mean'], 3)}（{d2['net2']['t']:.2f}）"],
            ["去掉 2020-02 到 2020-06", f"{d1['without_covid_windows']['slope']:+.4f}（{d1['without_covid_windows']['t']:.2f}）", f"{pc(100 * d2['without_2020_02_06']['mean'], 3)}（{d2['without_2020_02_06']['t']:.2f}）"],
            ["前半段（到 2015-12）", f"{d1['half_to_2015']['slope']:+.4f}（{d1['half_to_2015']['t']:.2f}）", f"{pc(100 * d2['half_to_2015']['mean'], 3)}（{d2['half_to_2015']['t']:.2f}）"],
            ["后半段（2016-01 以后）", f"{d1['half_from_2016']['slope']:+.4f}（{d1['half_from_2016']['t']:.2f}）", f"{pc(100 * d2['half_from_2016']['mean'], 3)}（{d2['half_from_2016']['t']:.2f}）"],
            ["五只 ETF 的股票袋同样倾斜", "—", f"{pc(100 * d2['sleeve_tilt']['mean'], 3)}（{d2['sleeve_tilt']['t']:.2f}）"],
        ],
        "表 4　两次看数的细节（计划里写好要报告的，只展示）",
        "每一行换一个条件，看结果还在不在。",
        "前半段（2010–2015）两个都是负的；后半段为正，但后半段包括 2020。加了过去 24 个月的价格控制，t 从 1.35 到 1.27，变化不大：分数不全是价格。",
        K_LOOK + "（细节，只展示，不判断）",
    )  # fmt: skip
    t5 = tbl(
        ["范围选择", "卡片选的", "另一个选择", "训练期结果"],
        [
            ["倾斜什么", "SPY", "底仓的五只 ETF 股票袋（按波动倒数）", f"每月 {pc(100 * d2['tilt_net1']['mean'] if 'tilt_net1' in d2 else 100 * l2['mean'], 3)} 对 {pc(100 * d2['sleeve_tilt']['mean'], 3)}（t {l2['t']:.2f} 对 {d2['sleeve_tilt']['t']:.2f}）"],
            ["哪个市场", "SPY（大盘）", "IWM（小盘）", f"P7-1 斜率 {l1['slope']:+.3f}（t {l1['t']:.2f}）对 {d1['iwm']['slope']:+.3f}（t {d1['iwm']['t']:.2f}）"],
            ["期限", "252 天", "63 天", f"t {l1['t']:.2f} 对 {d1['h63']['t']:.2f}"],
            ["动作", "两边都倾斜（0.5 到 1.5）", "只在分数为正时加仓", f"仓位 &gt; 1 的 52 期加总 {pc(fr['by_side_sum']['up'], 1) if 'by_side_sum' in fr else '+28.8%'}，仓位 &lt; 1 的 91 期 {pc(fr['by_side_sum']['down'], 1) if 'by_side_sum' in fr else '−10.4%'}（拆开看，不是检验）"],
            ["控制", "没有", "加 SPY 过去 24 个月收益", f"t {l1['t']:.2f} 对 {d1['with_prior24_control']['t']:.2f}"],
        ],
        "表 5　范围比较：卡片假设好的选择，换一个会怎样（失败复盘第 4 步）",
        "同一段训练期、同样的成本，每行只换一个选择。数字都来自已记录的看数和它们的细节，没有新的看数。",
        "除了“动作”这一行，换什么都差不多，也都离不开 2020。只有“只在分数为正时加仓”形状不同：少买的那一边一直在亏。",
        K_POST,
    )  # fmt: skip
    rows6 = []
    for y in [
        "2007",
        "2008",
        "2010",
        "2013",
        "2017",
        "2020",
        "2021",
        "2022",
        "2024",
        "2025",
    ]:
        v = p1["by_year"][y]
        rows6.append([y, f"{v['buy_filings_month']:,.0f}", f"{v['purchasing_issuers']:,.0f}", f"{v['selling_issuers']:,.0f}", f"{v['filing_issuers']:,.0f}", f"{v['b']:.3f}"])  # fmt: skip
    t6 = tbl(
        ["年", "每月买入申报", "3 个月内有买入的公司", "3 个月内有卖出的公司", "12 个月内有申报的公司", "买入广度 b"],
        rows6,
        "表 6　P1 申报数据检查（年平均，高管或董事的公开市场买卖）",
        "b = 有买入的公司 ÷ 有申报的公司。2025 年只到 9 月。",
        f"买入在 2008 年最多、2024 年最少；有申报的公司从 7,700 家降到 5,300 家左右，所以要用比例而不是个数。申报日期往后挪一天只影响平均 {100 * p1['dating_lag_share_mean']:.1f}% 的买入公司。",
        K_FILE,
    )  # fmt: skip
    ep = res["episodes"]["numbers"]
    rows7 = [[k + " " + lab, f"{ep[k]['m_mean']:.2f}", pc(ep[k]["hold_pct"], 1), pc(ep[k]["tilt_pct"], 1)]
             for k, lab in [("E1", "2011 美国降级和欧债"), ("E2", "2015–16 人民币和油价"), ("E3", "2018 四季度"), ("E4", "2020 新冠")]]  # fmt: skip
    t7 = tbl(
        ["事件", "平均仓位 m", "一直持有 SPY", "倾斜账户"],
        rows7,
        "表 7　四次下跌事件（计划第 4 节，日收益）",
        "仓位 m 在事件里平均是多少，两本账在窗口里各亏多少。",
        "只有新冠那次倾斜少亏了 7 个点（进去时仓位 0.79，因为 2019 年大涨后内部人买得少）；2011 和 2018 年它反而多亏了 1.8 和 3.7 个点。",
        K_TRAIN + "；E4 在 IDEA-084 的 EDA 里看过",
    )  # fmt: skip
    t8 = tbl(
        ["和谁比", "相关（训练期月度）"],
        [["SPY 超额收益", f"{p8['corr_spy_excess']:+.2f}"], ["SPY 过去 6 个月收益", f"{p8['corr_spy_trailing_126']:+.2f}"],
         ["底仓 M-010（运行 d8cba4eb）", f"{p8['corr_m010']:+.2f}（{p8['m010_months']} 个月）"], ["IDEA-052 恐慌加仓", "没有存档的序列"]],
        "表 8　P8 冗余：倾斜本身的月收益和什么相关",
        "接近 0 = 倾斜带来的是别处没有的东西。",
        "和底仓几乎不相关（−0.11），和过去 6 个月的收益负相关（−0.28）：它在跌后加仓，像一个慢的反转。",
        K_TRAIN,
    )  # fmt: skip

    notation = notation_table(
        [
            ["b_t", "b", "月末 t：过去 3 个月有高管或董事公开市场买入的公司 ÷ 过去 12 个月有任何 Form 4 申报的公司（申报日算到 t 的前一个交易日）", "比例", "0.147 到 0.340，平均 0.203"],
            ["\\bar b_{36},\\ \\sigma_{36}", "b 横杠、sigma", "b 在包括 t 在内的过去 36 个月末里的平均和标准差", "比例", "2020-02 末约 0.20 和 0.02"],
            ["\\text{clip}(x,-2,2)", "截断", "x 小于 −2 记为 −2，大于 2 记为 2", "无", f"分数到 ±2 的月份占 {100 * p4['s_share_at_clip']:.0f}%"],
            ["s_t", "s", "b 在过去 36 个月末里的标准分，截在 ±2", "无", f"自相关：1 个月 {p4['autocorr_s']['1']:.2f}，12 个月 {p4['autocorr_s']['12']:.2f}"],
            ["m_t = 1 + s_t/4", "m", "SPY 的仓位：0.5 到 1.5", "倍", "2020-02 末 0.73，2020-03 末 1.50"],
            ["r^{SPY}", "r SPY", "SPY 的超额收益（含分红，减 3 个月国库券），从 t+1 收盘到下个月末的下一天收盘", "%", "训练期每期平均 1.19%"],
            ["(m_t-1)\\,r^{SPY}", "倾斜本身", "倾斜比一直持有多赚的部分，再减成本 |Δm|×2 bp", "% 账户", f"每月 {pc(100 * l2['mean'], 3)}"],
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
<h1>IDEA-112 EDA：全市场的内部人一起买入时，股票多拿一点，能多赚吗？（G229）</h1>
<p class='note'>研究员 bond-state，2026-12-21。数据：SEC 内部人申报（Form 4，签收），SPY 等 ETF 日数据（yfinance，签收），FRED 3 个月国库券。申报读到 2025-09-30；凡是读市场收益的只读训练期到 2021-12-31，2022 年以后留给最终运行。</p>
<div class='disc'><b>前提：</b>收益是 SPY 的超额收益（减国库券）；仓位每月末定，跳过一个交易日，持有到下个月末的下一天；成本按仓位变动 |Δm| 每边 2 bp（筛选规则 3 的下限）。之前看过的数据：IDEA-084 的 EDA 读过全市场买入比例，所以 2008 和 2020 年不能算新证据。</div>
<div class='toc'><b>目录：</b>结论 · 1. 怎么做的（公式、符号说明）· 2. 账户走势（图 1，表 1）· 3. 链条逐环（图 2，表 2）· 4. 收益：两次看数（图 4，表 3–4）· 5. 失败复盘（图 3，表 5、7）· 6. 标准面板（表 6、8）· 7. 接下来 · 8. 数字从哪里来</div>

<h2>结论</h2>
<div class='verdict'>
<p><b>按计划第 6 节是“收窄”（narrow）；我的看法是收窄后的卡也只能靠留出期来检验，关闭也说得过去，请主管定。</b></p>
<p>链条前半段都成立：80% 的买入申报来自高管和董事；他们在市场跌了之后买（买入广度和过去 6 个月 SPY 收益秩相关 −0.68）；分数不只是价格（−0.53）。
但收益这一环很弱：P7-1 分数预测之后一年 SPY，t {l1['t']:.2f}（要 2.0）；P7-2 倾斜本身扣成本每月 {pc(100 * l2['mean'], 3)}，t {l2['t']:.2f}。</p>
<p>失败复盘找到了原因：训练期全部收益的 {100 * fr['top3_share_of_total']:.0f}% 来自三个月，其中两个是 2020 年 3、4 月（新冠下跌时仓位 0.73，反弹时 1.5），IDEA-084 已经看过那一段。去掉这三个月，每月 {pc(100 * fr['without_top3']['mean'], 3)}。
其余年份里，“涨了少买”的那一边一直在亏（仓位低于 1 的 91 期加总 −10.4%），“跌了多买”的那一边在赚（52 期 +28.8%）。</p>
<p>如果收窄：只在分数为正时加仓、从不减仓（论文里信息在买入，不在卖出）。但它在训练期赚的也是同样几次反弹，唯一干净的检验是 2022 年以后的留出期。</p>
</div>

<h2>1. 怎么做的</h2>
<ol>
<li><b>买入广度：</b>每个月末，数过去 3 个月里有多少家公司的高管或董事在公开市场买了自己公司的股票（Form 4 原始申报，交易代码 P），除以过去 12 个月有任何申报的公司数。筛选规则和 IDEA-084 完全一样（直接调用它的代码）。</li>
<li><b>分数和仓位：</b>广度在自己过去 36 个月里的标准分，截在 ±2；SPY 仓位 = 1 + 分数/4。</li>
<li><b>检验：</b>两次计数的看数（表 3）只用训练期；描述性检验（表 2）；四次下跌事件（表 7）；看数之后的拆分和范围比较只描述。</li>
</ol>
<div class='formula'>$b_t=\\dfrac{{\\#\\{{\\text{{3 个月内有内部人买入的公司}}\\}}}}{{\\#\\{{\\text{{12 个月内有申报的公司}}\\}}}}$；$s_t=\\text{{clip}}\\big((b_t-\\bar b_{{36}})/\\sigma_{{36}},-2,2\\big)$；$m_t=1+s_t/4$；倾斜本身 $(m_t-1)\\,r^{{SPY}}_{{t\\to t+1}}-|\\Delta m_t|\\times 2\\text{{ bp}}$。</div>
<section class='notation'>{notation}</section>
<p><b>成本算一遍：</b>分数一个月的自相关 {p4['autocorr_s']['1']:.2f}，仓位每月平均变 {d2['mean_abs_dm']:.2f}，每边 2 bp，一年成本约 {d2['cost_year_pct']:.2f}%：成本不是问题，问题是信号。</p>

<h2>2. 账户走势</h2>
{chart}
{curve_how}

<h2>3. 链条逐环：谁付钱、压力、痕迹</h2>
{g2}
{t2}

<h2>4. 收益：两次看数</h2>
{t3}
{g4}
{t3b}

<h2>5. 失败复盘</h2>
<p><b>哪里断了：</b>收益这一环。P7-1 t {l1['t']:.2f}，计划写规格的线是 2.0；P7-2 t {l2['t']:.2f}，线是 1.65。两个都是正的，但都离不开 2020 年。</p>
<p><b>数据里为什么：</b></p>
<ul>
<li>三个月占了训练期倾斜收益的 {100 * fr['top3_share_of_total']:.0f}%：2020-03-31 定的仓位（4 月，m 1.50，SPY +14.9%，倾斜 +7.4%），2020-02-28 定的（3 月，m 0.73，SPY −19.9%，+5.3%），2015-09-30 定的（10 月，m 1.50，SPY +9.5%，+4.8%）。</li>
<li>按年（图 3）：2010、2013、2014、2017、2021 年都亏 2% 到 5%，这些年市场一路涨，内部人买得少，平均仓位 0.78 到 0.94。</li>
<li>2020 年怎么来的：2019 年大涨后，买入广度从 0.217（2019-10）降到 0.172（2020-02），2 月末分数 −1.07。仓位低于 1 进入 3 月，是因为前面涨了，不是因为看到了疫情。3 月广度跳到 0.301，分数连续三个月在 +2，赚到了反弹。</li>
<li>能把赚和亏分开的是：赚钱的几期都在急跌之后，这时内部人一起买，和市场自己的反弹分不开。12 年里只有三次这样的事件，太少，分不清是内部人的信息还是反转。</li>
</ul>
{g3}
{t7}
{t5}
<p><b>该加什么（都是看到结果之后写的，没有检验；收窄就是一张新卡，族 value，链接 IDEA-112）：</b></p>
<ol>
<li><b>只在买入时加仓，从不减仓（排第一）。</b>$m_t=1+\\max(s_t,0)/4$。论文里（Lakonishok & Lee、Seyhun）信息在买入一边，卖出几乎没有；涨市里内部人不买说明不了什么，所以不该减仓。数据都在湖里。注意：它在训练期赚的也是这三次反弹，唯一公平的检验是留出期。</li>
<li><b>把内部人信息和价格下跌分开。</b>把分数对 SPY 过去 6 个月收益做回归，只用剩下的部分。这才能说明它不只是一个反转规则；不需要新数据，但训练期的读数算一次看数。</li>
<li><b>事件太少是一个诚实的答案。</b>12 年里三次赚钱的事件。能改变这个的是时间：2022–2025 年的申报已经有了，但它们之后的收益是留出期。</li>
</ol>

<h2>6. 标准面板</h2>
{t6}
{t8}
<p>P3：倾斜本身的月收益偏度 {p3['skew']:+.2f}，波动 {p3['vol_year_pct']:.1f}%/年；最差的月份 2018-11 −3.4%、2011-08 −2.9%。P4：训练期月末在 equity_bear {p4['months_in_state_train']['equity_bear']} 个、vol_spike {p4['months_in_state_train']['vol_spike']} 个、qe_expanding {p4['months_in_state_train']['qe_expanding']} 个（共 {p4['months_train']} 个）；分数到 ±2 的月份占 {100 * p4['s_share_at_clip']:.0f}%。<span class='kind'>（{K_TRAIN}）</span></p>

<h2>7. 接下来</h2>
<p>等研究主管决定（DX54）：收窄（开一张“只在买入时加仓”的派生卡，只用留出期检验）或关闭。没有写规格，没有花新的试验；2022 年以后的收益没有读过。PR 不合并，等主管。另外：顺手改了 IDEA-084 卡片里 Jiang & Zaman 的期刊名（是 Journal of Banking &amp; Finance）。</p>

<h2>8. 数字从哪里来</h2>
<ul>
<li>计划：<code>eda_plan.md</code>（23cca333，任何数据运行之前提交）。</li>
<li>代码：<code>insiderdata.py</code>（序列，调用 IDEA-084 的筛选）、<code>checks.py</code>、<code>run_looks.py</code>、<code>run_panels.py</code>，本页 <code>build_page.py</code>。</li>
<li>结果：<code>eda_results.json</code>、<code>p7_looks.json</code>（信号账本第 88、89 行）、<code>data/p7_detail.json</code>、<code>data/panels.json</code>、<code>data/book_daily.csv.gz</code>（图 1）、<code>data/monthly.csv.gz</code>（图 2、3）。</li>
<li>模型谱系：M-195（倾斜账户）、M-196（对照）在 <code>alpha_research/research/lineage/models.yaml</code>。</li>
<li>工作记录：<code>eda.md</code>（英文，和本页同样的内容）。</li>
</ul>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-112 EDA：内部人买入广度倾斜（G229）</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
</body></html>
"""
    old = OUT.read_text() if OUT.exists() else ""
    box = re.search(r'<section id="lead-note".*?</section>', old, flags=re.S)
    if box:
        page = page.replace("</h1>", "</h1>" + box.group(0), 1)
    OUT.write_text(page)
    print("wrote", OUT, len(page) // 1024, "KB")


if __name__ == "__main__":
    main()
