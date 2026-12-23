"""IDEA-109 EDA owner page (G228): 2026-12-21_IDEA-109_国债期货蝶式_数据探索.html, Chinese, from the saved results only (no data run).

Reads eda_results.json, p7_looks.json, data/p7_detail.json, data/panels.json, data/events.json and
data/book_daily.csv.gz (the training book, CME data). The return curve is drawn with knowledge.shared.book_chart
(G139), names from the lineage registry (M-192 to M-194). Every chart and table carries its number, 怎么看 /
说明什么 and the time and kind of its numbers. The lead's box (section#lead-note) is carried over if the page has one.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_treasury-butterfly/build_page.py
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
OUT = HERE / "2026-12-21_IDEA-109_国债期货蝶式_数据探索.html"
J = lambda p: json.loads((HERE / p).read_text())  # noqa: E731

K_DESC = "描述性检验 · 2026-12-21 运行 · 数据到 2025-09-30（蝶式本身的结构）"
K_TRAIN = "描述性 · 2026-12-21 运行 · 只用训练期到 2021-12-31（账户收益；2022-01 到 2024-01 留给最终运行）"
K_LOOK = "记录的 P7 看数 · 2026-12-21 记录一次 · 训练期 · 信号账本第 85、86、87 行"
K_POST = "事后描述 · 看数之后算的 · 训练期 2012-09 到 2021-12 · 不加看数，不决定任何事"
K_EVT = "事件研究 · 2026-12-21 · 训练期 · 页面只在本机（git 忽略）"
STATUS = {"holds": "成立", "refuted": "<b>被否定</b>", "undecided": "未定（描述）"}
LINK = {"who": "谁付钱", "pressure": "压力", "trace": "痕迹", "returns": "收益"}
FAIL = {
    "vol_spike": "波动骤升",
    "hiking_cycle": "加息",
    "rates_falling": "降息",
    "qe_expanding": "央行扩表",
    "zero_rates": "零利率",
}
CN = {
    "auction_cheapening": "5 年期拍卖前腹部变便宜", "supply_tilt": "5 年期供给多，腹部更便宜", "reversion_speed": "蝶式按周均值回归",
    "neutrality": "权重去掉了水平和斜率", "futures_vs_cash": "期货蝶式就是现券曲线的弯曲度", "dislocation_by_capital": "套利资本少时偏离更大",
    "episodes": "五次事件，按固定的 5% 波动测算", "policy_turns_up": "加息转向", "policy_turns_down": "降息转向",
    "qe_buckets": "央行按期限买债", "zero_rates": "零利率时 2 年期被钉住", "ctd_steps": "最便宜可交割券切换（不可测，只看能看到的）",
}  # fmt: skip
# table 2 in Chinese: the plan's implication and refutation line (English original in eda_plan.md), what the data show
T2 = {
    "auction_cheapening": ("某个期限的供给会压它的价格：5 年期拍卖前腹部变便宜，拍卖后回来", "5 年期拍卖前后的路径都在 0 的一个标准误以内",
                           "反方向：拍卖前做多腹部 +4.8 bp（标准误 4.6，168 次），拍卖后到第 5 天 +10.7 bp；2 年期拍卖前 +6.4 bp，10 年期 −7.1 bp（2011-09 到 2025-09，5% 波动的蝶式）"),
    "supply_tilt": ("5 年期发行占比高，腹部更便宜（Greenwood、Vayanos 的按期限供给）", "相关为正，区间在 0 以上",
                    "月末 5 年期占 2/5/10 年期发行的比例（过去 3 个月）和蝶式 z 的秩相关 −0.29（按年分块 95% 区间 −0.53 到 +0.03，158 个月，描述性）；训练期只有 −0.09"),
    "reversion_speed": ("蝶式在几周的尺度上均值回归（只用训练期；计划第 9 节把 2022-01 到 2024-01 留着）", "训练期 60 天方差比 ≥ 1",
                        "方差比 5 天 0.89、20 天 0.79、60 天 0.75（2011-09 到 2021-12）；10 年里有 6 年半衰期在 10 到 60 天"),
    "neutrality": ("权重去掉了水平和斜率", "大多数年份对水平和斜率回归的 R² 超过 30%",
                   "每年对 ZN 和 ZN−ZT 回归的 R²：训练期 11 年里 3 年低于 10%，4 年高于 30%；2011 到 2025 中位数 19.4%"),
    "futures_vs_cash": ("期货蝶式就是现券曲线的弯曲度，不是交割的噪声", "相关低于 0.3",
                        "每日期货蝶式和现券蝶式（2×5 年 − 2 年 − 10 年收益率）变化取负的相关 0.24（训练期 0.20，按周加总 0.30，3,576 天）"),
    "dislocation_by_capital": ("套利资本少的时候偏离更大（Hu、Pan、Wang）", "高波动时期偏离反而更小",
                               "高波动日子里没有调过波动的蝶式 21 天波动 0.57%/年，其余 0.44%；但平均 |z| 1.16，其余 1.30"),
    "episodes": ("去杠杆让偏离在收回之前先扩大：按固定的 5% 波动测算各次事件", "任何一次事件的亏损超过账户 10%（10% 线）",
                 "账户最低点（扣 1 倍成本）：F1 在序列开始之前，F2 −6.16%，F3 −1.48%，F4 −3.90%，F5 −0.86%；训练期平均每年 −5.64%（不值得做一个仓位）"),
    "policy_turns_up": ("加息转向让曲线形状长期改变：账户在 hiking_cycle 时更差", "只测算失败的大小（只用训练期，2022 年不读）",
                        "账户的训练期里一天 hiking_cycle 都没有"),
    "policy_turns_down": ("降息转向从另一边同样改变形状：账户在 rates_falling 时更差", "只测算失败的大小（只用训练期）",
                          "降息时期扣成本每年 +5.94%（139 天，最大回撤 −2.19%），其余 −6.37%：和预期相反"),
    "qe_buckets": ("央行按期限买债把偏离钉住：|z| > 1.5 的段更长、收益更低", "只测算失败的大小（只用训练期）",
                   "|z| > 1.5 的持续段：扩表时 27 段、平均 12.6 天，其余 49 段、8.8 天；账户扩表时每年 −4.30%，其余 −6.57%"),
    "zero_rates": ("零利率时 2 年期被钉住：ZT 的权重在这个状态里接近 0", "只测算失败的大小；训练期大多数日子都在这个状态时，提示样本不够",
                   "训练期 60% 的日子在零利率（样本不够分）；ZT 权重反而更大，−2.44 对 −1.35；账户每年 −4.78% 对 −6.68%"),
    "ctd_steps": ("可交割券切换让合约的敏感度跳一步：换月附近 a、b 的日变化更大", "只描述：只看这个不可测的条件能看到的部分",
                  "换月前后 5 天 a 的日变化平均 0.0081，其余 0.0086；b 0.0009 对 0.0010（72 个换月日）"),
}  # fmt: skip
BLUE, ORANGE, GRAY, RED, GREEN = "#2a6fdb", "#d9730d", "#555555", "#c0392b", "#1e7d32"


def tbl(head, rows, label, how, means, kind):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (f"<p class='cap'>{label}</p><p class='kind'>{kind}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
            f"</table><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>")  # fmt: skip


def fig_html(fig, label, how, means, kind, height=380):
    fig.update_layout(template="plotly_white", font=dict(family="PingFang SC, sans-serif", size=12),
                      margin=dict(l=60, r=20, t=30, b=40), height=height, legend=dict(orientation="h", y=1.1))  # fmt: skip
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
    det = J("data/p7_detail.json")["detail"]
    pan = J("data/panels.json")
    ev = J("data/events.json")
    ep = res["episodes"]["numbers"]
    l1, l2, l3 = looks["P7-1"], looks["P7-2"], looks["P7-3"]
    g, n1, ce = det["book_gross"], det["book_net1"], pan["cost_example"]
    p1, p3, p4, p8 = pan["P1"], pan["P3"], pan["P4"], pan["P8"]
    sc = pan["scope"]["rows"]

    # ---------------------------------------------------------------- the curve (book_chart)
    cur = pd.read_csv(
        HERE / "data" / "book_daily.csv.gz", index_col=0, parse_dates=True
    )
    cur.columns = ["net", "gross", "fly"]
    specs = {
        "net": BookSpec("M-192 IDEA-109 国债期货蝶式回归账（扣 1 倍成本）", "按蝶式 252 天 z 分数反向持有，5% 波动，每天调整，扣一个最小变动价位加每张 1.5 美元",
                        "#1f5fbf", main=True, holds="ZT、ZF、ZN 三条腿", differs="主账", excess=True),
        "gross": BookSpec("M-193 IDEA-109 同一本账不扣成本", "同 M-192，不扣交易成本", "#e07b39", holds="同主账", differs="不扣成本", excess=True),
        "fly": BookSpec("M-194 IDEA-109 对照：一直做多蝶式腹部", "仓位固定为 1，不看 z，5% 波动，不扣成本", "#888888", dash="dash",
                        holds="ZT、ZF、ZN", differs="不择时", excess=True),
    }  # fmt: skip
    chart = book_chart(
        cur, specs, marks=[("2016-07-01", "后半段 →")], element_id="bc1", fig_label="图 1", table_label="表 1",
        caption="训练期 2012-08-31 到 2021-12-31 的日收益（期货，超额收益，不减现金）。2022 年以后不画：2022-01 到 2024-01 留给最终运行（计划第 9 节）。",
    )  # fmt: skip
    curve_how = (
        "<p class='how'><b>怎么看：</b>蓝线（扣成本）和橙线（不扣成本）之间的距离就是交易成本；橙线和灰线（一直做多腹部）比，看择时有没有加东西。"
        "可以点“后半段”只看 2016-07 以后。</p>"
        f"<p class='means'><b>说明什么：</b>不扣成本的账在 9 年里几乎是平的（每月 {pc(100 * g['mean'], 3)}，t {g['t']:.2f}），扣成本后一路往下，最大回撤 {p3['max_drawdown_net1_pct']:.1f}%：钱都给了买卖价差。"
        "后半段不扣成本的账在涨（2019–2021 每年 +5% 到 +6%），但仍不够付成本。</p>"
        f"<p class='kind'>{K_TRAIN}</p>"
    )

    # ---------------------------------------------------------------- tables
    def link_cn(r):
        lk = r["link"]
        if lk in LINK:
            return LINK[lk]
        name = lk.split(":", 1)[1]
        return "失效条件：" + FAIL.get(name, "不可测")

    t2 = tbl(
        ["检验", "环节", "推论（计划）", "被否定的条件（计划）", "数据显示", "结果"],
        [[CN[c], link_cn(r), *T2[c], STATUS[r["status"]]] for c, r in res.items()],
        "表 2　经济链条逐环检验（计划第 3 节的每一行）",
        "前几行（谁付钱、压力、痕迹）是这张卡成立要靠的链条；“失效条件”几行测算卡片自己写的失败情形有多大。推论和条件是计划里提前写好的（英文原文在 eda_plan.md），这里是中文意思。",
        "蝶式确实有点均值回归（成立），但期货蝶式和现券曲线的弯曲度只相关 0.24（被否定）。拍卖、供给、偏离这几环都说不清（未定）。",
        K_DESC + "；收益和回归速度只用训练期",
    )
    t3 = tbl(
        ["看数", "问题", "统计量（训练期）", "单边 p / 族内 BH 调整", "账本"],
        [
            [
                "P7-1",
                "−z（252 天）能不能预测之后 5 天的日蝶式收益（CME 期货）",
                f"斜率 {l1['slope']:+.6f}，NW t {l1['t']:.2f}（滞后 5），{l1['n']:,} 天",
                f"{l1['p_value']:.2f} / {l1['bh_adjusted_p']:.2f}",
                "第 85 行",
            ],
            [
                "P7-2",
                "同样的问题，用更早的每周数据（pysystemtrade，跳过一周）",
                f"斜率 {l2['slope']:+.6f}，NW t {l2['t']:.2f}（滞后 2），{l2['n']} 周",
                f"{l2['p_value']:.2f} / {l2['bh_adjusted_p']:.2f}",
                "第 86 行",
            ],
            [
                "P7-3",
                "固定的每日账户扣 1 倍成本后每月平均赚钱吗",
                f"均值 <b>{pc(100 * l3['mean'])}</b>/月，NW t {l3['t']:.2f}，{l3['n']} 个月",
                f"{l3['p_value']:.2f} / {l3['bh_adjusted_p']:.2f}",
                "第 87 行",
            ],
        ],
        "表 3　三次计数的预测看数（族 rates_curve，证据 novel）",
        "P7-1 要 t ≥ 2.0 才写规格，t &lt; 1.0 就建议关闭；P7-3 均值 ≤ 0 也关闭（回归是真的，但成本吃掉了）。",
        f"P7-1 和 P7-2 方向一样但都接近 0；P7-3 每月亏 {pc(-100 * l3['mean'])}，t −4.5，非常确定是亏的。不扣成本是每月 {pc(100 * g['mean'], 3)}（t {g['t']:.2f}）。",
        K_LOOK,
    )
    names = {
        "F1": "F1 2011-08 美国降级",
        "F2": "F2 2013-05 到 07 缩减恐慌",
        "F3": "F3 2014-10-14 到 17 闪电上涨",
        "F4": "F4 2016-11 到 12 大选",
        "F5": "F5 2020-03 到 04 抢现金",
    }
    rows4 = []
    for k, lab in names.items():
        v = ep[k]
        if v["book"]:
            rows4.append(
                [
                    lab,
                    pc(v["book"]["trough_pct"]),
                    pc(v["book"]["end_pct"]),
                    f"{v['mean_abs_q']:.2f}",
                    f"{v['max_abs_z']:.1f}",
                ]
            )
        else:
            rows4.append([lab, "—（蝶式序列还没开始）", "—", "—", "—"])
    t4 = tbl(
        ["事件", "账户最低点（扣成本）", "事件结束时", "平均 |仓位|", "最大 |z|"],
        rows4,
        "表 4　五次事件：账户按计划固定的 5% 波动",
        "最低点超过 −10% 就是“按这个规模活不下来”（DX160）。",
        f"没有一次超过 10% 线：最差是缩减恐慌 {pc(ep['F2']['book']['trough_pct'])}。抢现金那次（F5）反而赚了 {pc(ep['F5']['book']['end_pct'])}：危机里的偏离确实收回来了。问题不在大事件，在平常：训练期平均每年 {pc(ep['year_mean_net1_train_pct'])}，所以“不值得做一个仓位”。",
        K_TRAIN,
    )
    rows5 = []
    for leg in ev["legs"]:
        rows5.append(
            [
                f"{leg['leg'][0]} 到 {leg['leg'][1]}",
                f"{pc(leg['gross_pct'], 1)} / {leg['cost_pct']:.1f}%",
                pc(leg["fly_move_pct"], 1),
                f"{leg['z_start']:+.2f} → {leg['z_end']:+.2f}",
                f"{leg['mean_q']:+.2f}",
                f"<code>{leg['page']}</code>",
            ]
        )
    what = {"2013": "缩减恐慌：5 年期一直变便宜，账户一直做多腹部", "2014": "9 月市场重新定价第一次加息，然后 10 月 15 日：又是做多一个一直变便宜的腹部",
            "2021": "市场开始给 2022 年加息定价：腹部变贵，账户逆着走势做空腹部，z 一路到 3.3"}  # fmt: skip
    rows5 = [
        r[:5] + [what[leg["leg"][0][:4]], r[5]] for r, leg in zip(rows5, ev["legs"])
    ]
    t5 = tbl(
        ["21 天", "账户（不扣成本 / 成本）", "蝶式本身", "z", "平均仓位", "发生了什么", "事件研究页面（本机）"],
        rows5,
        "表 5　不扣成本的账户最差的三段（各 21 个交易日），用事件研究工具放大",
        "扣成本的账户只有一段回撤，就是整个样本（成本一直在流血），所以放大的是不扣成本的账户：那才是信号自己亏钱的地方。页面画的是扣成本的账户。",
        "三段都发生在零利率时期、市场重新定价政策路径的时候：蝶式朝一个方向走了一个月，反向押注的账户一路亏。实际的联邦基金利率还没动，所以“加息”这个代理一次都没打开（表 7）。",
        K_EVT,
    )
    cn_scope = {
        "plan: factor 252, z 252, daily": ("z 窗口", "<b>252 天（计划）</b>"), "z window 63": ("z 窗口", "63 天"), "z window 126": ("z 窗口", "126 天"),
        "z window 504": ("z 窗口", "504 天"), "factor window 126": ("因子窗口", "126 天"), "factor window 504": ("因子窗口", "504 天"),
        "weekly rebalancing": ("调仓", "每周"), "weekly, no-trade band 0.25": ("调仓", "每周，变化小于 0.25 不动"),
        "z 63, weekly, band 0.25": ("两个一起", "z 63 天、每周、0.25 不动区"), "plan, outside zero_rates": ("样本", "去掉零利率时期"),
    }  # fmt: skip
    t6 = tbl(
        ["选择", "替代", "不扣成本/月", "t", "扣 1 倍/月", "t", "成本 %/年", "换手/年"],
        [
            [
                *cn_scope[k],
                pc(v["gross"]["mean_pct"], 3),
                f"{v['gross']['t']:.2f}",
                pc(v["net1"]["mean_pct"]),
                f"{v['net1']['t']:.2f}",
                f"{v['cost_year_pct']:.1f}",
                f"{v['turnover_year']:.0f}",
            ]
            for k, v in sc.items()
        ],
        "表 6　范围比较：计划靠假设定下的选择，换成邻近的做法",
        "同样的训练月份，只换一个选择。要找的是：有没有哪一行不扣成本的 t 明显大于 0。这不是挑最好的一行，也不算看数。",
        "没有一行不扣成本的 t 超过 0.6。每周调仓加不动区把成本砍掉一半（3%/年），还是亏。去掉零利率时期也没用。",
        K_POST,
    )
    st = res
    t7 = tbl(
        ["失效条件", "代理", "数据显示"],
        [
            ["去杠杆让偏离先扩大", "vol_spike", "见表 4：没有一次超过 10% 线"],
            [
                "加息转向",
                "hiking_cycle",
                "训练期一次都没打开：2015–2018 年每季度只加 25 bp，达不到半年 75 bp 的门槛",
            ],
            [
                "降息转向",
                "rates_falling",
                st["policy_turns_down"]["note"]
                .replace("book net 1x in rates_falling:", "降息时期扣成本后")
                .replace("a year over", "/年，")
                .replace("sessions", "天")
                .replace("max drawdown", "最大回撤")
                .replace("rest", "其余"),
            ],
            [
                "央行按期限买债",
                "qe_expanding",
                f"|z| &gt; 1.5 持续时间扩表时 12.6 天、其余 8.8 天；账户扩表时每年 {pc(st['qe_buckets']['numbers']['book']['in']['mean_year_pct'])}，其余 {pc(st['qe_buckets']['numbers']['book']['out']['mean_year_pct'])}",
            ],
            [
                "零利率",
                "zero_rates",
                f"训练期 60% 的日子在零利率（样本不够分）；ZT 的权重反而更大（{st['zero_rates']['numbers']['a_mean']['in']:+.2f} 对 {st['zero_rates']['numbers']['a_mean']['out']:+.2f}）、更不稳",
            ],
            ["最便宜可交割券切换", "不可测", "换月前后 5 天，权重和波动的日变化并不更大"],
        ],
        "表 7　卡片写下的每个失效条件（账户收益只用训练期）",
        "这些行不决定结论，只测算卡片自己说的失败情形。",
        "和卡片预期相反：降息、扩表这些“失效”时期账户反而亏得少。真正让它亏的是平常日子的成本，和零利率时政策路径重新定价时的趋势。",
        K_TRAIN,
    )
    t8 = tbl(
        ["项目", "结果"],
        [
            [
                "三条腿",
                f"ZT、ZF 来自 cme_ext，ZN 来自 cme；各 3,861 天（2010-06-07 到 2025-09-30），三条腿都有的 {p1['sessions_all_three']:,} 天",
            ],
            ["换月", "每条腿 61 次，按连续合约模块的规则（持仓量超过时换，或到期限）"],
            [
                "权重",
                f"平均 a {p1['a']['mean']:+.2f}（每 1 份 ZF 名义配多少 ZT）、b {p1['b']['mean']:+.2f}（ZN）；k 平均 {p1['k']['mean']:.1f}（{p1['k']['min']:.1f} 到 {p1['k']['max']:.1f}）",
            ],
            [
                "三个主成分",
                f"占方差 {100 * p1['pc_share']['pc1']:.1f}%、{100 * p1['pc_share']['pc2']:.1f}%、<b>{100 * p1['pc_share']['pc3']:.2f}%</b>：蝶式就是第三个",
            ],
            [
                "时间点",
                f"第一个权重 {p1['first_weights']}，第一个 5% 波动的蝶式收益 {p1['first_fly_return_scaled']}，第一个 z {p1['first_score']}，第一个仓位收益 {p1['first_book']}；训练月份 112 个",
            ],
            [
                "每周样本（P7-2）",
                "US10、US5 从 1993-01，US2 从 2000-03-02，到 2010-05-28（签收限制 SL-001）；打分的周数 247（2005-09 到 2010-05）",
            ],
            [
                "拍卖",
                f"2 年期 {p1['auctions_counted']['2Y']} 次、5 年期 {p1['auctions_counted']['5Y']} 次、10 年期 {p1['auctions_counted']['10Y']} 次（含续发）",
            ],
        ],
        "表 8　P1 输入核对",
        "每一行是一个可能出错的地方：缺数据、窗口、换月。",
        "数据完整。和计划不同的两处：账户从 2012-08 才开始（三个窗口叠起来），每周样本只有 4.8 年能打分（US2 2000 年才有）。",
        K_DESC,
    )
    t9 = tbl(
        ["和谁比", "月度相关（训练期，扣 1 倍成本）"],
        [
            ["ZN（久期）", f"{p8['zn']:.2f}"],
            ["IDEA-097 期货陡峭化", f"{p8['steepener_idea097_futures']:.2f}"],
            ["SPY", f"{p8['spy']:.2f}"],
            ["IDEA-049 久期利差", "没有保存的收益序列，不显示"],
        ],
        "表 9　P8 重复度",
        "相关越高，这张卡越是已有东西的翻版。",
        "和已有的东西都几乎不相关：如果它赚钱，会是新的收益来源。可惜它不赚钱。",
        K_TRAIN,
    )

    # ---------------------------------------------------------------- charts
    f2 = go.Figure()
    for k, cn, col in (
        ("book_gross", "不扣成本", ORANGE),
        ("cost_pct", "成本", RED),
        ("book_net1", "扣 1 倍成本", BLUE),
    ):
        key = {
            "book_gross": "gross_pct",
            "cost_pct": "cost_pct",
            "book_net1": "net1_pct",
        }[k]
        yrs = sorted(p4["by_year_train"], key=int)
        y = [p4["by_year_train"][x][key] * (-1 if k == "cost_pct" else 1) for x in yrs]
        f2.add_trace(
            go.Bar(
                x=yrs,
                y=y,
                name=cn,
                marker_color=col,
                hovertemplate="%{x} 年：%{y:+.1f}%<extra>" + cn + "</extra>",
            )
        )
    f2.update_layout(barmode="group")
    f2.update_yaxes(title="当年合计（占账户 %）", zeroline=True)
    g2 = fig_html(
        f2,
        "图 3　每年：不扣成本的收益、成本（画成负数）、扣成本后（2012-09 到 2021-12）",
        "橙柱是信号本身赚的，红柱是交易成本，蓝柱是两者相加。",
        "成本每年 2% 到 10%，比橙柱大得多；只有 2021 年扣成本后勉强为正（+0.1%）。2019–2021 不扣成本在赚，2013–2014、2017–2018 在亏。",
        K_TRAIN,
    )
    gs = p4["gross_by_state_year_pct"]
    order = [
        ("high_vol", "高波动"),
        ("vol_spike", "波动骤升"),
        ("rates_falling", "降息"),
        ("qe_expanding", "央行扩表"),
        ("zero_rates", "零利率"),
    ]
    f3 = go.Figure()
    f3.add_trace(
        go.Bar(
            x=[c for _, c in order],
            y=[gs[s]["in"] for s, _ in order],
            name="在这个状态里",
            marker_color=BLUE,
            hovertemplate="%{x}：每年 %{y:+.1f}%<extra>在状态里</extra>",
        )
    )
    f3.add_trace(
        go.Bar(
            x=[c for _, c in order],
            y=[gs[s]["out"] for s, _ in order],
            name="其余日子",
            marker_color=GRAY,
            hovertemplate="%{x}：每年 %{y:+.1f}%<extra>其余日子</extra>",
        )
    )
    f3.update_layout(barmode="group")
    f3.update_yaxes(title="不扣成本，年化（占账户 %）", zeroline=True)
    g3 = fig_html(
        f3,
        "图 4　不扣成本的账户：在不同市场状态里每年赚多少（训练期）",
        "蓝柱是在这个状态里的日子，灰柱是其余日子。",
        "高波动（218 天）每年 +10%、波动骤升（190 天）+7%、降息（139 天）+14%，其余日子接近 0 或略负：危机里的偏离确实会收回来，平静时期政策路径重新定价时蝶式会一路走。这是第 5 节第 1 条新假设的来源，看到结果之后才写，没有检验。",
        K_POST,
    )
    au = res["auction_cheapening"]["numbers"]
    f4 = go.Figure()
    for t, cn, col in (
        ("5Y", "5 年期拍卖", BLUE),
        ("2Y", "2 年期拍卖", ORANGE),
        ("10Y", "10 年期拍卖", GRAY),
    ):
        a = au[t]
        f4.add_trace(go.Scatter(x=a["offsets"], y=a["mean_bp"], mode="lines+markers", name=f"{cn}（{a['auctions']} 次）", line=dict(color=col, width=2),
                                error_y=dict(type="data", array=a["se_bp"], visible=(t == "5Y"), color=col),
                                hovertemplate="第 %{x} 天：%{y:+.1f} bp<extra>" + cn + "</extra>"))  # fmt: skip
    f4.update_xaxes(title="相对拍卖日的交易日（0 = 拍卖当天）")
    f4.update_yaxes(title="做多腹部的累计收益（bp，5% 波动的蝶式）", zeroline=True)
    g4 = fig_html(
        f4,
        "图 2　拍卖前后：做多 5 年期腹部的累计收益（2011-09 到 2025-09，平均和标准误）",
        "卡片预期：5 年期拍卖之前腹部变便宜，蓝线往下走；竖线是蓝线的一个标准误。",
        "蓝线反而往上走（拍卖当天 +4.8 bp，标准误 4.6）；橙线（2 年期）也往上，灰线（10 年期）往下。2、5、7 年期在同一周拍卖，这个做法分不开期限，所以“谁付钱”这一环说不清。",
        K_DESC,
    )
    f5 = go.Figure()
    labs = [cn_scope[k][1].replace("<b>", "").replace("</b>", "") for k in sc]
    f5.add_trace(
        go.Bar(
            x=labs,
            y=[v["gross"]["mean_pct"] for v in sc.values()],
            name="不扣成本",
            marker_color=ORANGE,
            hovertemplate="%{x}<br>每月 %{y:+.3f}%<extra>不扣成本</extra>",
        )
    )
    f5.add_trace(
        go.Bar(
            x=labs,
            y=[v["net1"]["mean_pct"] for v in sc.values()],
            name="扣 1 倍成本",
            marker_color=BLUE,
            hovertemplate="%{x}<br>每月 %{y:+.2f}%<extra>扣成本</extra>",
        )
    )
    f5.update_layout(barmode="group")
    f5.update_yaxes(title="每月平均（占账户 %）", zeroline=True)
    g5 = fig_html(
        f5,
        "图 5　范围比较（表 6 的图）：换一个选择，有没有收益",
        "橙柱是信号本身，蓝柱是扣成本后。",
        "橙柱都贴着 0，蓝柱都在 0 以下：换窗口、换调仓频率都救不回来。",
        K_POST,
        height=400,
    )

    notation = notation_table(
        [
            [
                "r^{X}_t",
                "r X t",
                "合约 X（ZT、ZF、ZN）从前一天结算到当天结算的收益，按名义本金",
                "% 名义本金",
                "期货超额收益，换月按连续合约规则",
            ],
            [
                "a_t,\\ b_t",
                "a、b",
                "每 1 份 ZF 名义配多少 ZT、ZN，使蝶式对前两个主成分（水平、斜率）的暴露为零",
                "倍",
                f"平均 a {p1['a']['mean']:+.2f}，b {p1['b']['mean']:+.2f}",
            ],
            [
                "r^{\\text{fly}}_t",
                "r fly",
                "蝶式收益：做多 1 份 ZF，加 a 份 ZT、b 份 ZN，权重用前一天的",
                "% 名义本金",
                "第三个主成分，占方差 0.14%",
            ],
            ["k_t", "k", "把蝶式调到 5% 年化波动的倍数（过去 63 天）", "倍", f"平均 {p1['k']['mean']:.1f}"],
            [
                "\\tilde r_t = k_{t-1} r^{\\text{fly}}_t",
                "r 波浪",
                "5% 波动的蝶式收益",
                "% 账户",
                f"训练期每月 {pc(100 * det['r_tilde']['mean'], 3)}",
            ],
            ["P_t", "P", "5% 波动蝶式收益的累计和，像一个价格", "% 账户", "从 2011-09-01 起累计"],
            [
                "\\bar P,\\ \\sigma_P",
                "P 横杠、sigma P",
                "P 在过去 252 天里的平均和标准差",
                "% 账户",
                "每天重新算，只用当天及以前",
            ],
            [
                "z_t",
                "z",
                "蝶式累计收益 P 在过去 252 天里的标准分：高 = 腹部贵",
                "无",
                f"训练期 |z| > 2 的日子 {100 * p4['share_abs_z_over_2_train']:.0f}%",
            ],
            [
                "q_t = -\\text{clip}(z_{t-1},-2,2)/2",
                "q",
                "仓位：反向持有，最多 ±1，从 t 的结算持有到 t+1",
                "无",
                f"平均 |q| {det['p7_1']['mean_abs_q']:.2f}",
            ],
        ],
        delim=("$", "$"),
    )
    cost_per = (
        ce["ZF"]["half_tick_bp"]
        + ce["ZF"]["fee_bp"]
        + ce["mean_abs_a"] * (ce["ZT"]["half_tick_bp"] + ce["ZT"]["fee_bp"])
        + ce["mean_abs_b"] * (ce["ZN"]["half_tick_bp"] + ce["ZN"]["fee_bp"])
    )
    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.65}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left;vertical-align:top}th{background:#f4f4f4}.cap{font-weight:600;margin:16px 0 0}
.kind{font-size:12px;color:#7a5c00;margin:0 0 4px}.how,.means{font-size:13.5px;margin:3px 0}.how b{color:#1f5fa8}.means b{color:#1e7d32}
.verdict{background:#f0f6ff;border-left:4px solid #1f77b4;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    body = f"""
<h1>IDEA-109 EDA：国债期货 2s5s10s 蝶式，按偏离反向持有，能赚钱吗？（G228）</h1>
<p class='note'>研究员 bond-state，2026-12-21。数据：CME ZT/ZF/ZN 期货（Databento，签收），pysystemtrade 每周 US2/US5/US10（到 2010-05），美国财政部拍卖，FRED 收益率。蝶式本身的结构读到 2025-09-30；账户收益和回归强度只读训练期到 2021-12-31，2022-01 到 2024-01 留给最终运行的结论（计划第 9 节）。</p>
<div class='disc'><b>前提：</b>收益是期货的超额收益，占账户的比例；蝶式调到 5% 年化波动；仓位每天按前一天的信息调整；成本每条腿一个最小变动价位（原以为是半个，价差多算了一倍）加每张 1.5 美元，日常调整和换月都算。</div>
<div class='toc'><b>目录：</b>结论 · 1. 怎么做的（公式、符号说明、成本算例）· 2. 账户走势（图 1，表 1）· 3. 链条逐环（图 2，表 2）· 4. 收益：三次看数（图 3，表 3）·
5. 失败复盘（图 4、图 5，表 4–7）· 6. 标准面板（表 8–9）· 7. 观察 · 8. 接下来 · 9. 数字从哪里来</div>

<h2>结论</h2>
<div class='verdict'>
<p><b>建议关闭（close）。</b>蝶式确实有一点均值回归（60 天方差比 0.75），但按 252 天 z 分数反向持有，不扣成本几乎不赚（每月 {pc(100 * g['mean'], 3)}，t {g['t']:.2f}；P7-1 t {l1['t']:.2f}；更早的每周数据 P7-2 t {l2['t']:.2f}），
扣成本后每月亏 <b>{pc(-100 * l3['mean'])}</b>（t {l3['t']:.2f}，112 个月）。成本每年 {ce['cost_year_pct']:.1f}%：蝶式只是三条腿收益方差的 0.14%，要调到 5% 波动得放大约 13 倍，每一个价位都要付 13 遍。
期货蝶式和现券曲线的弯曲度也只相关 0.24：它更多是交割和基差的噪声，不是卡片说的期限偏好压力。五次大事件都没超过 10% 线，问题出在平常的日子。</p>
<p><b>更正（2026-12-23）：</b>本页的成本算多了。程序里写的“半个价位”其实是一整个价位，买卖价差被多算了一倍。改正以后成本大约少三分之一，和这本账自己的波动差不多大，扣完成本仍然亏钱。结论不变：不算成本它就几乎不赚。</p>
<p>看到结果之后的一个方向：不扣成本的账户在高波动日子里每年赚约 10%，平常接近 0。危机里偏离会收回来，这是第 5 节的新假设，没有检验。</p>
</div>

<h2>1. 怎么做的</h2>
<ol>
<li><b>三条腿：</b>CME 2 年（ZT）、5 年（ZF）、10 年（ZN）国债期货，每条腿用近月合约的连续收益（结算到结算）。</li>
<li><b>中性权重：</b>每天用过去 252 天三条腿收益的协方差求前两个主成分（水平、斜率），选 a、b 让“做多 1 份 ZF、a 份 ZT、b 份 ZN”对这两个主成分的暴露为零。剩下的就是第三个主成分：弯曲度。</li>
<li><b>信号：</b>把蝶式调到 5% 波动，累计成价格 P，看它在过去 252 天里的标准分 z；z 高（腹部贵）就做空腹部，z 低就做多，仓位最多 ±1。</li>
<li><b>检验：</b>三次计数的看数（表 3）只用训练期；描述性检验（表 2）；五次事件（表 4）；看数之后的范围比较、事件研究和标准面板只描述。</li>
</ol>
<div class='formula'>蝶式 $r^{{\\text{{fly}}}}_t=r^{{ZF}}_t+a_{{t-1}}r^{{ZT}}_t+b_{{t-1}}r^{{ZN}}_t$；5% 波动 $\\tilde r_t=k_{{t-1}}r^{{\\text{{fly}}}}_t$；标准分 $z_t=(P_t-\\bar P)/\\sigma_P$，$P_t=\\sum_{{s\\le t}}\\tilde r_s$；仓位 $q_t=-\\text{{clip}}(z_{{t-1}},-2,2)/2$；账户 $q_{{t-1}}\\tilde r_t$ 减成本。</div>
<section class='notation'>{notation}</section>
<p><b>成本算一遍（训练期平均，真实数字）：</b>仓位每变动“1 份 ZF 名义”的蝶式，要同时交易 1 份 ZF、约 {ce['mean_abs_a']:.2f} 份 ZT、约 {ce['mean_abs_b']:.2f} 份 ZN（按名义）。
每 1 元名义的成本：ZF {ce['ZF']['half_tick_bp'] + ce['ZF']['fee_bp']:.2f} bp（一个价位 1/128 点除以价格 {ce['ZF']['mean_px']:.0f}，加手续费），ZT {ce['ZT']['half_tick_bp'] + ce['ZT']['fee_bp']:.2f} bp，ZN {ce['ZN']['half_tick_bp'] + ce['ZN']['fee_bp']:.2f} bp。
合起来每 1 份蝶式约 {cost_per:.1f} bp。因为 k 约 {ce['mean_k']:.0f}，又每天随 z 和波动调整，一年换手约 {ce['turnover_year_zf_units']:.0f} 份（以 ZF 名义、占账户计），
{ce['turnover_year_zf_units']:.0f} × {cost_per:.1f} bp ≈ {ce['turnover_year_zf_units'] * cost_per / 100:.1f}%；再加上一年四次三条腿都要换月，合计约 {ce['cost_year_pct']:.1f}%/年。而信号本身不扣成本每年只有约 {12 * 100 * g['mean']:.2f}%。</p>

<h2>2. 账户走势</h2>
{chart}
{curve_how}

<h2>3. 链条逐环：谁付钱、压力、痕迹</h2>
{g4}
{t2}

<h2>4. 收益：三次看数</h2>
{t3}
{g2}
<p>细节（训练期）：扣 2 倍成本每月 {pc(100 * det['book_net2']['mean'])}；前半段（到 2016-06）扣成本 {pc(100 * n1['halves']['2012-09..2016-06']['mean'])}、后半段 {pc(100 * n1['halves']['2016-07..2021-12']['mean'])}；
P7-1 前半段 t {det['p7_1']['halves']['2012-09..2016-06']['t']:.2f}、后半段 t {det['p7_1']['halves']['2016-07..2021-12']['t']:.2f}；按期限 1 天 t {det['p7_1']['horizons']['h1']['t']:.2f}、20 天 {det['p7_1']['horizons']['h20']['t']:.2f}、60 天 {det['p7_1']['horizons']['h60']['t']:.2f}。
账户偏度：日 {p3['skew_daily']:+.2f}、月 {p3['skew_monthly']:+.2f}，是正偏的（和 Duarte、Longstaff、Yu 对互换蝶式的发现一样）。<span class='kind'>（{K_LOOK}；细节只展示，不判断）</span></p>

<h2>5. 失败复盘</h2>
<p><b>哪里断了：</b>先是收益这一环，在扣成本之前：P7-1 t {l1['t']:.2f}，计划写规格的线是 t ≥ 2.0。然后是扣成本之后：P7-3 每月 {pc(100 * l3['mean'])}（t {l3['t']:.2f}），每年 {pc(ep['year_mean_net1_train_pct'])}，远低于“值得做一个仓位”的 0.5%/年。“痕迹”这一环也断了：期货蝶式和现券弯曲度只相关 0.24（线是 0.3）；事后用三个收益率变化自由回归，也只解释 16%。</p>
<p><b>数据里为什么：</b>一是成本（第 1 节的算例）：交易的是一个很小的成分，放大 13 倍后，每年 6% 的成本远大于信号。二是信号本身：最差的三段（表 5）都是零利率时市场重新定价政策路径，蝶式朝一个方向走了一个月，反向押注一路亏；而在高波动和降息的日子里，偏离确实收回来了（图 4）。三是工具：最便宜可交割券让 ZN 更像 7 年期、ZF 像 4.2 年期，期货蝶式更像 2s4s7s，加上每条合约自己的基差，和卡片说的现券 2s5s10s 压力不是一个东西。</p>
{t4}
{t5}
{g3}
{t6}
{g5}
{t7}
<p><b>该加什么（都是看到结果之后写的，没有检验）：</b></p>
<ol>
<li><b>只在压力时期反向持有（排第一，角色 conditioner，族 rates_curve，新卡）。</b>套利资本紧张时（高波动、波动骤升），弯曲度的偏离几周内收回；平静时期的政策路径重新定价会让它一路走。规则：只在 high_vol 或 vol_spike 的日子持有，每周调整。谁付钱：危机里被迫卖出、为资产负债表付价的人（Hu、Pan、Wang）。数据都在湖里。注意：+10%/年只有 218 天、还没扣成本；要在自己的窗口检验，2022、2023 年的压力月份还没看过。</li>
<li><b>用现券做弯曲度，或者按现券蝶式的权重（排第二，角色 alpha）。</b>卡片说的期限偏好压力在现券里（5 年期新券拍卖后）；期货隔着三个交割期权在量。FRED 有每日收益率，但真要交易现券蝶式需要回购和逐只债券价格，我们没有：这是一条“blocked by”数据线，不是检验。</li>
<li><b>一直持有的期货蝶式，没有可以再试的参数了。</b>表 6 里 z 窗口、因子窗口、调仓频率都试过，每个邻近做法都被成本吃掉。</li>
</ol>

<h2>6. 标准面板</h2>
{t8}
{t9}
<p>P2：蝶式对 ZN 的 β 每年从 −0.56（2014）到 +0.19（2021），对 SPY 从 −0.04 到 +0.12；每年对 ZN 和 ZN−ZT 回归的 R² 中位数 19%（表 2“权重去掉了水平和斜率”）。
P3：扣成本后账户最大回撤 {p3['max_drawdown_net1_pct']:.1f}%，不扣成本 {p3['max_drawdown_gross_pct']:.1f}%；和 ZN 相关 {p3['corr_book_zn']:.2f}、和 SPY {p3['corr_book_spy']:.2f}。
P6：换月时近月和次月的价差平均 ZT {pan['P6']['ZT']['roll_spread_mean_pts']:+.2f} 点、ZF {pan['P6']['ZF']['roll_spread_mean_pts']:+.2f}、ZN {pan['P6']['ZN']['roll_spread_mean_pts']:+.2f}。<span class='kind'>（{K_TRAIN}；P6 到 2025-09）</span></p>

<h2>7. 观察（看到的，没有检验过）</h2>
<ul>
<li>零利率时 2 年期被钉住，ZT 的权重反而变大、变得不稳（a 在 2013 年平均 −3.76，2022 年以后约 −0.9）：2 年期几乎不动，要用很多份才能对冲掉斜率，这些份数本身就是噪声和成本。</li>
<li>拍卖：蝶式在 2 年期和 5 年期拍卖前都上涨、在 10 年期拍卖前下跌。2/5/7 年期同一周拍卖，要分开得按拍卖当天、按期限一个个看，这次的设计做不到。</li>
<li>“加息”代理用的是实际的联邦基金利率，2015–2018 年一次都没打开；真正让蝶式走趋势的是市场对政策路径的预期（2 年期收益率），不是利率本身。以后的卡片如果要这个失效条件，应该用 2 年期收益率的变化。</li>
</ul>

<h2>8. 接下来</h2>
<p>等研究主管决定（DX54）。我建议 close；第 5 节第 1 条可以开一张派生卡。没有写规格，没有花新试验；2022-01 到 2024-01 的账户收益没有读过，留给最终运行。PR 不合并，等主管。</p>

<h2>9. 数字从哪里来</h2>
<ul>
<li>计划：<code>eda_plan.md</code>（首次提交 a4afd2ae，第 9 节 144b568f，任何数据运行之前）。</li>
<li>代码：<code>flydata.py</code>（序列）、<code>checks.py</code>、<code>run_looks.py</code>、<code>run_panels.py</code>、<code>run_events.py</code>，本页 <code>build_page.py</code>。</li>
<li>结果：<code>eda_results.json</code>、<code>p7_looks.json</code>（信号账本第 85–87 行）、<code>data/p7_detail.json</code>、<code>data/panels.json</code>、<code>data/events.json</code>、<code>data/book_daily.csv.gz</code>（图 1 的日收益）。</li>
<li>模型谱系：M-192（主账）、M-193（不扣成本）、M-194（对照）在 <code>alpha_research/research/lineage/models.yaml</code>。</li>
<li>工作记录：<code>eda.md</code>（英文，和本页同样的内容）。</li>
</ul>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-109 EDA：国债期货 2s5s10s 蝶式（G228）</title>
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
