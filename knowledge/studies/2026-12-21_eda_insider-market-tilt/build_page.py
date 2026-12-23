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
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-22_IDEA-112_全市场内部人买入_数据探索.html"
J = lambda p: json.loads((HERE / p).read_text())  # noqa: E731

K_DESC = "2026-12-21 算 · 申报数据到 2025-09-30；看市场收益的只到 2021-12-31"
K_TRAIN = "2026-12-21 算 · 只用 2010-01 到 2021-12"
K_LOOK = "2026-12-21 记录一次 · 只用 2010-01 到 2021-12"
K_POST = "看到结果之后算的，把已记录的结果拆开看"
K_FILE = "2026-12-21 算 · 申报数据 2006-01 到 2025-09，不读收益"
STATUS = {"holds": "成立", "refuted": "<b>不成立</b>", "undecided": "说不清"}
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
    "buying_follows_falls": ("整体看，高管在市场下跌之后买入", "相关为正",
                             "买入广度 b 和 SPY 过去 63 天收益的秩相关 −0.49，过去 126 天 −0.68（2006-12 到 2021-12，180 个月末）"),
    "not_only_price": ("分数含有价格以外的信息", "和 SPY 过去 6 个月收益的秩相关低于 −0.8（那就只是价格信号）",
                       "分数 s 和 SPY 过去 126 天收益的秩相关 −0.53，和离 252 天高点的回撤 −0.38（2009-11 到 2021-12，145 个月末）"),
    "not_a_filer_count": ("分数跟着买入走，不是跟着申报公司的多少走", "和只用买入公司数算的分数相关低于 0.5",
                          "相关 0.97；线性趋势只解释 b 方差的 21%；一年里有申报的公司 5,207 到 7,849 家"),
    "sales_mirror": ("卖出带着反方向的看法，更弱", "（描述）", "b 和卖出广度的秩相关 −0.70；卖出广度和 SPY 过去 126 天收益 +0.54（到 2021-12）"),
    "episodes": ("崩盘里买入跳升而波动还在涨，倾斜在最坏的时候加风险", "训练期倾斜账户的最大回撤比一直持有深五分之一以上",
                 "四次事件（倾斜对持有）：E1 −19.6% 对 −17.8%（平均仓位 1.08），E2 −12.0% 对 −11.7%（1.36），E3 −22.9% 对 −19.2%（0.99），E4 −26.4% 对 −33.4%（0.79）；训练期月度账户最大回撤 −19.8% 对 −24.0%：没有更深"),
    "early_in_bears": ("长期下跌里高管买得太早", "（只测算失败的大小）",
                       "训练期以 equity_bear 开始的持有期只有 1 个（2020-03-31 定的仓位，即 2020 年 4 月，倾斜 +7.42%）；另外 11 个熊市月末在 2008–09，第一个分数之前：测不了"),
    "easy_money": ("央行扩表把一切都抬起来时，高管的谨慎说明不了什么", "（只测算失败的大小）", "扩表月份倾斜扣成本每月 +0.114%（63 个月），其余 +0.141%（80 个月）：差不多"),
    "measure_drift": ("表格规则的变化改变申报的内容，指标会漂移", "（描述）",
                      "2022-01 到 2025-09 对 2010–2021：每月买入申报 974 对 1,208，b 0.181 对 0.202，平均分数 −0.37 对 −0.16（2021 年以后的收益没读）"),
    "plan_trades": ("计划内（10b5-1）的买入不是看法", "（描述）", "2023-07 以后，有勾选 10b5-1 买入的公司占买入公司的 2.4%；去掉它们 b 平均只低 0.004（27 个月末）"),
}  # fmt: skip
CN = {
    "buyers_are_insiders": "买的人是高管", "buying_follows_falls": "跌了之后才买", "not_only_price": "不只是价格",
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
        "tilt": BookSpec("M-195 IDEA-112 内部人买入倾斜（SPY 仓位 1+s/4，扣 1 倍成本）", "月末按全市场高管买入广度的分数定 SPY 仓位 0.5–1.5，跳过一个交易日持有到下个月末",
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
        caption="2010-01-06 到 2021-12-31，超过现金的部分。2022 年以后没有看过，不画。",
    )  # fmt: skip
    curve_how = (
        "<p class='how'><b>怎么看：</b>蓝线（按分数多拿少拿，下面叫“倾斜”）和灰线（一直持有）的差就是倾斜本身赚的；下面一格是 SPY 仓位，在 50% 到 150% 之间。点“新冠下跌”可以从 2020-02-19 开始看。</p>"
        f"<p class='means'><b>说明什么：</b>2010 到 2019 年两条线几乎贴在一起，十年加起来只多赚约 4%。"
        f"差距几乎全部来自 2020 年：下跌前仓位 0.73，反弹时 1.5。简单平均，倾斜每年 {pc(p3['daily']['tilt_ann_pct'], 1)}，持有 {pc(p3['daily']['hold_ann_pct'], 1)}；最大回撤 {p3['daily']['tilt_mdd_pct']:.1f}% 对 {p3['daily']['hold_mdd_pct']:.1f}%。表 1 里的年收益是算上利滚利的，所以数字不同。</p>"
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
        "图 2　全市场高管买入广度的分数，2009-12 到 2025-09",
        "分数高 = 买入的公司比过去三年多，仓位 1+s/4 就高。红色是事先定好的四次下跌，灰色是 2022 年以后（只看申报，没有看收益）。",
        "分数在每次下跌之后跳高（2011、2015–16、2020），在长时间上涨里一直偏低（2013–14、2017、2021）。所以倾斜做的是“跌了多买、涨了少买”，和“跌多了就买”很像（排名相关 −0.53）。2022 年以后分数平均 −0.37：仓位平均约 0.91。",
        K_FILE,
    )

    # ---------------------------------------------------------------- figure 3: the tilt by year (failure review)
    by = fr["by_year"]
    yrs = [y for y in sorted(by, key=int) if int(y) >= 2010]
    f3 = go.Figure(go.Bar(x=yrs, y=[by[y]["sum_pct"] for y in yrs], marker_color=[BLUE if by[y]["sum_pct"] >= 0 else ORANGE for y in yrs],
                          hovertemplate="%{x}：%{y:+.2f}%<extra></extra>"))  # fmt: skip
    f3.update_yaxes(title="比一直持有多赚（% 账户，当年加总）")
    g3 = fig_html(
        f3,
        "图 3　多拿或少拿股票，每年多赚多少",
        "每根柱是一年里比一直持有多赚的部分，扣了成本。蓝色赚，橙色亏。",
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
        "图 4　高管买得越多，之后一年标普赚得越多吗（132 个月末，按分数分成五组）",
        "横轴是分数从低到高的五组，纵轴是每组之后 252 个交易日 SPY 的平均超额收益。",
        "一组比一组高（12.2% 到 18.0%），方向对。但相邻两个月的“之后一年”有 11 个月是重叠的，132 个月末只相当于约 11 个独立的年份，所以 t 只有 1.35。",
        K_LOOK,
    )

    # ---------------------------------------------------------------- tables
    def link_cn(r):
        lk = r["link"]
        if lk in LINK:
            return LINK[lk]
        name = lk.split(":", 1)[1]
        return "什么时候会失效：" + FAIL.get(name, "量不了（2023 年以前申报表上没有“计划内交易”这一栏）")

    t2 = short(
        tbl(
            ["看什么", "哪一步", "事先的推论", "什么算推翻", "数据显示", "结果"],
            [[CN[c], link_cn(r), *T2[c], STATUS[r["status"]]] for c, r in res.items()],
            "表 2　这个想法的每一步，数据怎么说",
            "前五行是这个想法要靠的几步，后面几行看它什么时候会失效。推论和推翻条件都在看数据之前写好。",
            "前几步都成立：买的确实是高管和董事，他们确实在下跌后买，分数也不只是价格。断在最后一步“能不能多赚”（表 3）。",
            K_DESC,
        ),
        [0, 4, 5],
        "点开看当时写的推论和推翻条件",
    )
    t3 = tbl(
        ["检验", "问题", "结果", "t", "碰巧的概率（单边）"],
        [
            ["第一次", "分数能不能预测标普之后一年的收益", f"分数每高 1，之后一年多 {100 * l1['slope']:.1f}%（{l1['n']} 个月末）", f"{l1['t']:.2f}", f"{l1['p_value']:.3f}"],
            ["第二次", "按分数多拿少拿，扣成本后每月赚钱吗", f"平均每月 <b>{pc(100 * l2['mean'], 3)}</b>（{l2['n']} 个月）", f"{l2['t']:.2f}", f"{l2['p_value']:.3f}"],
        ],
        "表 3　两次检验：能不能预测之后的股票收益",
        "t 是平均数相当于平常晃动的几倍，2 以上才算看得清。事先定的线：第一次要到 2.0，第二次要到 1.65。",
        f"两个方向都对，但都不够。去掉 2020 年 2 到 6 月，第一次的 t 只剩 {d1['without_covid_windows']['t']:.2f}，第二次变成每月 {pc(100 * d2['without_2020_02_06']['mean'], 3)}。",
        K_LOOK,
    )  # fmt: skip
    t3b = tbl(
        ["换一个条件", "第一次：斜率（t）", "第二次：每月（t）"],
        [
            ["同时考虑标普过去 24 个月的收益", f"{d1['with_prior24_control']['slope']:+.4f}（{d1['with_prior24_control']['t']:.2f}）", "—"],
            ["换成小盘股 IWM（论文里效应在这里）", f"{d1['iwm']['slope']:+.4f}（{d1['iwm']['t']:.2f}）", "—"],
            ["只看之后 63 天", f"{d1['h63']['slope']:+.4f}（{d1['h63']['t']:.2f}）", "—"],
            ["不扣成本 / 扣 2 倍成本", "—", f"{pc(100 * d2['gross']['mean'], 3)}（{d2['gross']['t']:.2f}）/ {pc(100 * d2['net2']['mean'], 3)}（{d2['net2']['t']:.2f}）"],
            ["去掉 2020-02 到 2020-06", f"{d1['without_covid_windows']['slope']:+.4f}（{d1['without_covid_windows']['t']:.2f}）", f"{pc(100 * d2['without_2020_02_06']['mean'], 3)}（{d2['without_2020_02_06']['t']:.2f}）"],
            ["前半段（到 2015-12）", f"{d1['half_to_2015']['slope']:+.4f}（{d1['half_to_2015']['t']:.2f}）", f"{pc(100 * d2['half_to_2015']['mean'], 3)}（{d2['half_to_2015']['t']:.2f}）"],
            ["后半段（2016-01 以后）", f"{d1['half_from_2016']['slope']:+.4f}（{d1['half_from_2016']['t']:.2f}）", f"{pc(100 * d2['half_from_2016']['mean'], 3)}（{d2['half_from_2016']['t']:.2f}）"],
            ["五只 ETF 的股票袋同样倾斜", "—", f"{pc(100 * d2['sleeve_tilt']['mean'], 3)}（{d2['sleeve_tilt']['t']:.2f}）"],
        ],
        "表 4　换几个条件再看这两次检验",
        "每一行换一个条件，看结果还在不在。",
        "前半段（2010–2015）两个都是负的；后半段为正，但后半段包括 2020。考虑过去 24 个月的价格以后，t 从 1.35 到 1.27，变化不大：分数不全是价格。",
        K_LOOK + "，只展示",
    )  # fmt: skip
    t5 = tbl(
        ["选择", "原来选的", "换成", "结果"],
        [
            ["倾斜什么", "SPY", "底仓的五只 ETF 股票袋（按波动倒数）", f"每月 {pc(100 * d2['tilt_net1']['mean'] if 'tilt_net1' in d2 else 100 * l2['mean'], 3)} 对 {pc(100 * d2['sleeve_tilt']['mean'], 3)}（t {l2['t']:.2f} 对 {d2['sleeve_tilt']['t']:.2f}）"],
            ["哪个市场", "SPY（大盘）", "IWM（小盘）", f"第一次看收益斜率 {l1['slope']:+.3f}（t {l1['t']:.2f}）对 {d1['iwm']['slope']:+.3f}（t {d1['iwm']['t']:.2f}）"],
            ["期限", "252 天", "63 天", f"t {l1['t']:.2f} 对 {d1['h63']['t']:.2f}"],
            ["动作", "两边都倾斜（0.5 到 1.5）", "只在分数为正时加仓", f"仓位 &gt; 1 的 52 期加总 {pc(fr['by_side_sum']['up'], 1) if 'by_side_sum' in fr else '+28.8%'}，仓位 &lt; 1 的 91 期 {pc(fr['by_side_sum']['down'], 1) if 'by_side_sum' in fr else '−10.4%'}（拆开看，不是检验）"],
            ["控制", "没有", "加 SPY 过去 24 个月收益", f"t {l1['t']:.2f} 对 {d1['with_prior24_control']['t']:.2f}"],
        ],
        "表 6　换一种做法会怎样",
        "同一段时间、同样的成本，每行只换一个选择。",
        "换什么都差不多，也都离不开 2020 年。只有“只加仓、不减仓”不一样：少拿股票的那一边一直在亏。",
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
        "表 7　申报数据有多少（年平均，高管或董事自己掏钱的买卖）",
        "b = 有买入的公司 ÷ 有申报的公司。2025 年只到 9 月。",
        f"买入在 2008 年最多、2024 年最少；有申报的公司从 7,700 家降到 5,300 家左右，所以要用比例而不是个数。申报日期往后挪一天只影响平均 {100 * p1['dating_lag_share_mean']:.1f}% 的买入公司。",
        K_FILE,
    )  # fmt: skip
    ep = res["episodes"]["numbers"]
    rows7 = [[lab, f"{ep[k]['m_mean']:.2f}", pc(ep[k]["hold_pct"], 1), pc(ep[k]["tilt_pct"], 1)]
             for k, lab in [("E1", "2011 美国降级和欧债"), ("E2", "2015–16 人民币和油价"), ("E3", "2018 四季度"), ("E4", "2020 新冠")]]  # fmt: skip
    t7 = tbl(
        ["下跌", "平均仓位", "一直持有", "按分数多拿少拿"],
        rows7,
        "表 5　四次大跌里的表现",
        "仓位在下跌里平均是多少（1 就是一直持有），两本账各亏多少。",
        "只有新冠那次倾斜少亏了 7 个点（进去时仓位 0.79，因为 2019 年大涨后高管买得少）；2011 和 2018 年它反而多亏了 1.8 和 3.7 个点。",
        K_TRAIN + "；2020 年那次在别的研究里已经看过",
    )  # fmt: skip
    t8 = tbl(
        ["和谁比", "相关（月度，到 2021-12）"],
        [["SPY 超额收益", f"{p8['corr_spy_excess']:+.2f}"], ["SPY 过去 6 个月收益", f"{p8['corr_spy_trailing_126']:+.2f}"],
         ["旧底仓（M-010）", f"{p8['corr_m010']:+.2f}（{p8['m010_months']} 个月）"], ["恐慌时加仓（IDEA-052）", "没有存下来的数据"]],
        "表 8　多赚的部分和什么一起动",
        "接近 0，说明它带来的是别处没有的东西。",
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
<h1>公司高管一起买自家股票时，多拿点股票能多赚吗？证据太弱，已关闭（IDEA-112）</h1>
<p class='note'>2026-12-21 · 高管申报数据到 2025-09-30，市场收益只看到 2021-12-31。</p>

<h2>结论</h2>
<div class='verdict'>
<p><b>多赚的几乎全来自 2020 年 3、4 月那一次反弹，别的年份不赚不亏。这张卡已关闭。</b></p>
<p>做法是：最近买自家股票的高管比平时多，就多拿一点标普；比平时少，就少拿一点。</p>
<p>方向是对的，但看不清：高管买得多的时候，标普之后一年确实多赚一些，t 只有 {l1['t']:.2f}（2 以上才算看得清）。照着做，扣掉成本每月多赚 {pc(100 * l2['mean'], 3)}，t {l2['t']:.2f}。</p>
<p>高管多半在市场跌了以后买。光看价格也能猜到大半，所以分不清是他们知道得多，还是市场自己反弹。</p>
<p>高管买得少、我们也少拿股票的 91 个月，合计少赚 10.4%；多拿的 52 个月合计多赚 28.8%。全部多赚的部分里，{100 * fr['top3_share_of_total']:.0f}% 来自三个月，去掉它们每月只剩 {pc(100 * fr['without_top3']['mean'], 3)}。</p>
</div>

<h2>1. 怎么做的</h2>
<ol>
<li><b>有多少公司的高管在买：</b>每个月末，数过去 3 个月里有多少家公司的高管或董事自己掏钱买了自家股票，除以过去 12 个月有任何申报的公司数。</li>
<li><b>分数和仓位：</b>和自己过去 36 个月比，高了多少，最多算到正负 2。标普的仓位 = 1 + 分数/4，也就是在 0.5 到 1.5 之间。</li>
<li><b>买卖：</b>仓位每月末定，隔一个交易日再换，拿到下个月末。每买卖 1 元算 0.02% 的成本。收益都是超过现金的部分。</li>
<li><b>哪些不能算新证据：</b>2008 年和 2020 年在 IDEA-084 的研究里已经看过。</li>
</ol>
<details><summary>公式和符号</summary>
<div class='formula'>$b_t=\\dfrac{{\\#\\{{\\text{{3 个月内有高管买入的公司}}\\}}}}{{\\#\\{{\\text{{12 个月内有申报的公司}}\\}}}}$；$s_t=\\text{{clip}}\\big((b_t-\\bar b_{{36}})/\\sigma_{{36}},-2,2\\big)$；$m_t=1+s_t/4$；倾斜本身 $(m_t-1)\\,r^{{SPY}}_{{t\\to t+1}}-|\\Delta m_t|\\times 2\\text{{ bp}}$。</div>
<section class='notation'>{notation}</section>
</details>
<p><b>成本不是问题：</b>分数一个月的自相关 {p4['autocorr_s']['1']:.2f}，仓位每月平均只变 {d2['mean_abs_dm']:.2f}，每边 2 bp，一年成本约 {d2['cost_year_pct']:.2f}%。</p>

<h2>2. 账户走势</h2>
{chart}
{curve_how}

<h2>3. 是谁在买，什么时候买</h2>
<p>80% 的买入申报来自高管和董事。他们在市场跌了之后买：买的公司多不多，和标普过去 6 个月的涨跌方向相反（排名相关 −0.68，−1 是完全相反）。分数本身和价格的排名相关是 −0.53，所以不全是价格。</p>
{g2}
{t2}

<h2>4. 能不能多赚：两次检验</h2>
{t3}
{g4}
{t3b}

<h2>5. 为什么没成</h2>

<ul>
<li>三个月占了全部多赚部分的 {100 * fr['top3_share_of_total']:.0f}%：2020 年 4 月（仓位 1.50，标普涨 14.9%，多赚 7.4%），2020 年 3 月（仓位 0.73，标普跌 19.9%，少亏 5.3%），2015 年 10 月（仓位 1.50，标普涨 9.5%，多赚 4.8%）。</li>
<li>按年（图 3）：2010、2013、2014、2017、2021 年都少赚 2% 到 5%，这些年市场一路涨，高管买得少，平均仓位 0.78 到 0.94。</li>
<li>2020 年 3 月之前仓位低，是因为 2019 年大涨后高管买得少，不是因为他们看到了疫情。3 月高管一起买，仓位连续三个月在最高的 1.5，赚到了反弹。</li>
<li>赚钱的几次都在急跌之后。12 年里只有三次，太少，分不清是高管知道得多，还是跌多了自己会反弹。</li>
</ul>
{g3}
{t7}
{t5}
<p><b>还能怎么改（看到结果之后想的，没有检验）：</b></p>
<ol>
<li><b>只加仓，从不减仓。</b>论文里（Lakonishok 和 Lee、Seyhun）有用的信息在买入一边。涨市里高管不买说明不了什么，不该因此少拿股票。但它在 2021 年以前赚的也是这三次反弹，只有 2022 年以后的数据能公平地检验它。</li>
<li><b>把价格的影响去掉。</b>只用标普过去 6 个月涨跌解释不了的那部分分数。</li>
<li><b>等更多次大跌。</b>12 年只有三次赚钱的机会，这是最根本的问题。</li>
</ol>

<h2>6. 数据有多少，和别的东西像不像</h2>
{t6}
{t8}
<p>多赚的部分一年波动 {p3['vol_year_pct']:.1f}%，最差的月份是 2018-11 的 −3.4% 和 2011-08 的 −2.9%。{p4['months_train']} 个月末里（2006-12 到 2021-12），{p4['months_in_state_train']['equity_bear']} 个月处在熊市，{p4['months_in_state_train']['vol_spike']} 个月波动急升。</p>

<h2>7. 结果</h2>
<p>已关闭。“高管买得多不多”这个数据留着，以后可以帮别的策略判断市场状态，不单独拿来交易。2022 年以后的市场收益没有看过。</p>

<h2>8. 出处</h2>
<details><summary>数据、代码和记录（给研究员看）</summary>
<p>数据：美国证监会的高管申报（Form 4，高管或董事在公开市场的买入），SPY 等 ETF 的日线（雅虎财经），3 个月国库券（FRED），都核对过。高管申报的筛选和 IDEA-084 一样。</p>
<ul>
<li>计划：<code>eda_plan.md</code>（23cca333，任何数据运行之前提交）。</li>
<li>代码：<code>insiderdata.py</code>（序列，调用 IDEA-084 的筛选）、<code>checks.py</code>、<code>run_looks.py</code>、<code>run_panels.py</code>，本页 <code>build_page.py</code>。</li>
<li>结果：<code>eda_results.json</code>、<code>p7_looks.json</code>（信号账本第 88、89 行）、<code>data/p7_detail.json</code>、<code>data/panels.json</code>、<code>data/book_daily.csv.gz</code>（图 1）、<code>data/monthly.csv.gz</code>（图 2、3）。</li>
<li>模型谱系：M-195（倾斜账户）、M-196（对照）在 <code>alpha_research/research/lineage/models.yaml</code>。</li>
<li>工作记录：<code>eda.md</code>（英文）。</li>
</ul></details>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>公司高管一起买股票时多拿点股票（IDEA-112）</title>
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
