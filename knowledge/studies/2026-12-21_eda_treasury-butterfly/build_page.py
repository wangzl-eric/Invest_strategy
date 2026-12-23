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
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-21_IDEA-109_国债期货蝶式_数据探索.html"
J = lambda p: json.loads((HERE / p).read_text())  # noqa: E731

COST = "这里的成本多算了，真实成本低一些，结论不变"
K_DESC = "2026-12-21 算 · 数据到 2025-09-30"
K_TRAIN = "2026-12-21 算 · 只用到 2021 年底"
K_LOOK = "2026-12-21 记录一次 · 只用到 2021 年底"
K_POST = "看到结果之后算的 · 2012-09 到 2021-12"
STATUS = {"holds": "成立", "refuted": "<b>不成立</b>", "undecided": "说不清"}
LINK = {"who": "谁付钱", "pressure": "压力", "trace": "痕迹", "returns": "收益"}
FAIL = {
    "vol_spike": "波动骤升",
    "hiking_cycle": "加息",
    "rates_falling": "降息",
    "qe_expanding": "央行扩表",
    "zero_rates": "零利率",
}
CN = {
    "auction_cheapening": "拍卖前 5 年期变便宜", "supply_tilt": "5 年期发得多，就更便宜", "reversion_speed": "贵贱几周内会回到平常",
    "neutrality": "配比去掉了利率升降和陡平", "futures_vs_cash": "期货的贵贱就是国债本身的贵贱", "dislocation_by_capital": "市场缺钱时偏得更远",
    "episodes": "五次大事里亏多少", "policy_turns_up": "开始加息的时候", "policy_turns_down": "开始降息的时候",
    "qe_buckets": "央行按期限买债", "zero_rates": "零利率时 2 年期被钉住", "ctd_steps": "期货实际对应的那只国债换了（量不了，只看能看到的）",
}  # fmt: skip
# table 2 in Chinese: the plan's implication and refutation line (English original in eda_plan.md), what the data show
T2 = {
    "auction_cheapening": ("某个期限的供给会压它的价格：5 年期拍卖前变便宜，拍卖后回来", "拍卖前后的涨跌都分不清是不是 0",
                           "反方向：拍卖前反而涨了 4.8 bp（误差约 4.6，168 次），拍卖后到第 5 天 +10.7 bp；2 年期拍卖前 +6.4 bp，10 年期 −7.1 bp（2011-09 到 2025-09）"),
    "supply_tilt": ("5 年期发得多，就更便宜（Greenwood、Vayanos 的研究）", "两者没有一起变",
                    "月末 5 年期占 2/5/10 年期发行的比例（过去 3 个月）和贵贱程度的相关 −0.29（95% 范围 −0.53 到 +0.03，158 个月）；到 2021 年只有 −0.09"),
    "reversion_speed": ("偏离平常之后，几周内会回来（只用到 2021 年）", "60 天的方差比不低于 1（低于 1 才说明会回来）",
                        "方差比 5 天 0.89、20 天 0.79、60 天 0.75（2011-09 到 2021-12）；10 年里有 6 年，偏离走回一半要 10 到 60 天"),
    "neutrality": ("利率一起升降、曲线变陡变平时，这笔交易不受影响", "大多数年份里，三成以上的涨跌还是来自这两样",
                   "每年的涨跌里来自这两样的比例：到 2021 年的 11 年里 3 年低于 10%，4 年高于 30%；2011 到 2025 年一般是 19.4%"),
    "futures_vs_cash": ("期货量到的就是国债本身中间那段的贵贱，不是交割的杂音", "相关低于 0.3",
                        "每天的变化和国债收益率算出来的相关只有 0.24（到 2021 年 0.20，按周看 0.30，3,576 天）"),
    "dislocation_by_capital": ("套利资本少的时候偏离更大（Hu、Pan、Wang）", "市场动荡时偏离反而更小",
                               "动荡的日子里它一年波动 0.57%，平时 0.44%；但偏离平常的程度 1.16，平时 1.30"),
    "episodes": ("大家被迫卖出时，偏离会先扩大再回来", "任何一次亏掉账户的 10% 以上",
                 "最多亏 6.16%（2013 年缩减恐慌），其余见表 4；到 2021 年平均每年 −5.64%"),
    "policy_turns_up": ("开始加息会长期改变曲线的形状，账户更差", "只量大小，不判断",
                        "到 2021 年，一天都没有达到“加息”的标准"),
    "policy_turns_down": ("开始降息也会改变形状，账户更差", "只量大小，不判断",
                          "降息时期扣成本每年 +5.94%（139 天，最大回撤 −2.19%），其余 −6.37%：和预期相反"),
    "qe_buckets": ("央行买债会把偏离钉住，更久才回来，收益更低", "只量大小，不判断",
                   "偏得很远的时候：扩表时 27 次、平均 12.6 天，其余 49 次、8.8 天；账户扩表时每年 −4.30%，其余 −6.57%"),
    "zero_rates": ("零利率时 2 年期几乎不动，配比里 2 年期应该接近 0", "只量大小，不判断",
                   "到 2021 年 60% 的日子是零利率；2 年期的配比反而更大，−2.44 对 −1.35；账户每年 −4.78% 对 −6.68%"),
    "ctd_steps": ("期货实际对应的国债换了一只，配比会跳一下", "量不了，只看能看到的部分",
                  "换月前后 5 天，2 年期配比每天平均变 0.0081，其余 0.0086；10 年期配比 0.0009 对 0.0010（72 个换月日）"),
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
        caption="2012-08-31 到 2021-12-31，超过现金的部分。2022 年以后不画。",
    )  # fmt: skip
    curve_how = (
        "<p class='how'><b>怎么看：</b>蓝线（扣成本）和橙线（不扣成本）之间的距离就是交易成本；灰线是不管贵贱、一直买 5 年期这一边。"
        "点“后半段”可以只看 2016-07 以后。</p>"
        f"<p class='means'><b>说明什么：</b>不扣成本，9 年里几乎是平的（每月 {pc(100 * g['mean'], 3)}，t {g['t']:.2f}），扣成本后一路往下，最深跌 {p3['max_drawdown_net1_pct']:.1f}%：钱都给了买卖价差。"
        "后半段不扣成本是涨的（2019–2021 年每年 +5% 到 +6%），但仍不够付成本。</p>"
        f"<p class='kind'>{K_TRAIN} · {COST}</p>"
    )

    # ---------------------------------------------------------------- tables
    def link_cn(r):
        lk = r["link"]
        if lk in LINK:
            return LINK[lk]
        name = lk.split(":", 1)[1]
        return "什么时候会失效：" + FAIL.get(name, "量不了")

    t2 = short(
        tbl(
            ["看什么", "哪一步", "事先的推论", "什么算推翻", "数据显示", "结果"],
            [[CN[c], link_cn(r), *T2[c], STATUS[r["status"]]] for c, r in res.items()],
            "表 2　这个想法的每一步，数据怎么说",
            "前几行是这个想法要靠的几步，后面几行看它什么时候会失效。什么算推翻，在看数据之前就写好了。1 bp 是万分之一。",
            "贵贱确实会慢慢回来，但期货量到的和国债本身的贵贱只有 0.24 的相关，不是一回事。拍卖、发行量、市场缺钱这几步都说不清。",
            K_DESC,
        ),
        [0, 4, 5],
        "点开看当时写的推论和推翻条件",
    )
    t3 = tbl(
        ["检验", "看什么", "多少数据", "结果", "t", "碰巧的概率（单边）"],
        [
            ["第一次", "偏得越远，之后 5 天赚得越多吗", f"{l1['n']:,} 天", "几乎看不出", f"{l1['t']:.2f}", f"{l1['p_value']:.2f}"],
            ["第二次", "同样的问题，换成 2010 年以前的每周数据", f"{l2['n']} 周", "几乎看不出", f"{l2['t']:.2f}", f"{l2['p_value']:.2f}"],
            ["第三次", "扣掉成本，每月平均赚钱吗", f"{l3['n']} 个月", f"每月 <b>{pc(100 * l3['mean'])}</b>", f"{l3['t']:.2f}", f"{l3['p_value']:.2f}"],
        ],
        "表 3　三次收益检验",
        "t 是平均数相当于平常晃动的几倍，2 以上才算看得清。事先定的线：第一次要到 2，低于 1 就关闭。",
        f"前两次方向对，但都接近 0。第三次很清楚，扣掉成本是亏的。不扣成本是每月 {pc(100 * g['mean'], 3)}（t {g['t']:.2f}）。",
        K_LOOK + " · " + COST,
    )  # fmt: skip
    names = {
        "F1": "2011-08 美国降级",
        "F2": "2013-05 到 07 缩减恐慌",
        "F3": "2014-10-14 到 17 闪电上涨",
        "F4": "2016-11 到 12 大选",
        "F5": "2020-03 到 04 抢现金",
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
            rows4.append([lab, "—（数据还没开始）", "—", "—", "—"])
    t4 = tbl(
        ["事件", "账户最低点（扣成本）", "事件结束时", "平均仓位（最多 1）", "偏离平常最远（几倍标准差）"],
        rows4,
        "表 4　五次大事里亏多少",
        "最低点跌过 10%，就超过了你能接受的回撤。",
        f"没有一次跌过 10%：最差是缩减恐慌 {pc(ep['F2']['book']['trough_pct'])}。2020 年抢现金那次反而赚了 {pc(ep['F5']['book']['end_pct'])}，偏离确实收回来了。问题在平常的日子：平均每年 {pc(ep['year_mean_net1_train_pct'])}。",
        K_TRAIN + " · " + COST,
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
            ]
        )
    what = {"2013": "缩减恐慌：5 年期一直变便宜，账户一直买它", "2014": "9 月市场重新定价第一次加息，然后 10 月 15 日：又是一直买一个越来越便宜的 5 年期",
            "2021": "市场开始给 2022 年加息定价：5 年期变贵，账户逆着走势卖它，越卖越贵"}  # fmt: skip
    rows5 = [
        [r[0], what[leg["leg"][0][:4]], *r[1:]] for r, leg in zip(rows5, ev["legs"])
    ]
    t5 = tbl(
        ["哪 21 天", "发生了什么", "账户（不扣成本 / 成本）", "5 年期相对涨跌", "偏离平常（几倍标准差）", "平均仓位"],
        rows5,
        "表 5　最差的三段（不扣成本，各 21 个交易日）",
        "扣掉成本的账户一路都在跌，看不出哪一段特别差，所以这里看不扣成本的。仓位为正是买 5 年期这一边，为负是卖。",
        "三段都是零利率时，市场突然改变了对加息的看法：5 年期朝一个方向走了一个月，赌它回来的账户一路亏。",
        K_TRAIN,
    )
    cn_scope = {
        "plan: factor 252, z 252, daily": ("和多久比贵贱", "<b>252 天（原来的）</b>"), "z window 63": ("和多久比贵贱", "63 天"), "z window 126": ("和多久比贵贱", "126 天"),
        "z window 504": ("和多久比贵贱", "504 天"), "factor window 126": ("用多久算配比", "126 天"), "factor window 504": ("用多久算配比", "504 天"),
        "weekly rebalancing": ("多久调一次", "每周"), "weekly, no-trade band 0.25": ("多久调一次", "每周，变化太小就不动"),
        "z 63, weekly, band 0.25": ("两个一起", "63 天，每周，变化太小就不动"), "plan, outside zero_rates": ("看哪些日子", "去掉零利率时期"),
    }  # fmt: skip
    t6 = tbl(
        ["选择", "换成", "不扣成本，每月", "t", "扣成本，每月", "t", "成本（每年 %）", "一年换手几倍"],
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
        "表 6　换一种做法会怎样",
        "同样的月份，每行只换一个选择。看有没有哪一行，不扣成本的 t 明显大于 0。",
        "没有一行不扣成本的 t 超过 0.6。每周调一次、小变化不动，成本少一半（每年 3%），还是亏。去掉零利率时期也没用。",
        K_POST + " · " + COST,
    )
    st = res
    t7 = tbl(
        ["什么时候会失效", "数据显示"],
        [
            ["大家被迫卖出，偏离先扩大", "见表 4：没有一次跌过 10%"],
            [
                "开始加息",
                "到 2021 年一次都没有达到标准：2015–2018 年每季度只加 0.25%，标准是半年 0.75%",
            ],
            [
                "开始降息",
                st["policy_turns_down"]["note"]
                .replace("book net 1x in rates_falling:", "降息时期扣成本后")
                .replace("a year over", "/年，")
                .replace("sessions", "天")
                .replace("max drawdown", "最深跌")
                .replace("rest", "其余"),
            ],
            [
                "央行买债",
                f"偏得很远的时候，扩表时平均持续 12.6 天、其余 8.8 天；账户扩表时每年 {pc(st['qe_buckets']['numbers']['book']['in']['mean_year_pct'])}，其余 {pc(st['qe_buckets']['numbers']['book']['out']['mean_year_pct'])}",
            ],
            [
                "零利率",
                f"到 2021 年 60% 的日子是零利率；2 年期的配比反而更大（{st['zero_rates']['numbers']['a_mean']['in']:+.2f} 对 {st['zero_rates']['numbers']['a_mean']['out']:+.2f}）、更不稳",
            ],
            ["期货实际对应的国债换了一只", "量不了；换月前后 5 天，配比和波动没有变得更大"],
        ],
        "表 7　它什么时候会失效",
        "每行是事先写下的一种会失效的情形。",
        "和事先想的相反：降息、央行买债的时候反而亏得少。真正让它亏的是平常日子的成本，还有零利率时市场突然改变对加息的看法。",
        K_TRAIN + " · " + COST,
    )
    t8 = tbl(
        ["项目", "结果"],
        [
            [
                "三种期货",
                f"各 3,861 天（2010-06-07 到 2025-09-30），三种都有的 {p1['sessions_all_three']:,} 天",
            ],
            ["换月", "每种 61 次，下一张合约的持仓量更大时就换"],
            [
                "配比",
                f"每 1 份 5 年期，平均配 2 年期 {p1['a']['mean']:+.2f}、10 年期 {p1['b']['mean']:+.2f}；放大倍数平均 {p1['k']['mean']:.1f}（{p1['k']['min']:.1f} 到 {p1['k']['max']:.1f}）",
            ],
            [
                "三种期货的涨跌来自哪里",
                f"利率一起升降 {100 * p1['pc_share']['pc1']:.1f}%、曲线变陡变平 {100 * p1['pc_share']['pc2']:.1f}%、中间那段弯不弯 <b>{100 * p1['pc_share']['pc3']:.2f}%</b>：这笔交易只做最后这一点",
            ],
            [
                "从哪天开始",
                f"配比 {p1['first_weights']}，收益 {p1['first_fly_return_scaled']}，贵贱程度 {p1['first_score']}，账户 {p1['first_book']}；到 2021 年底一共 112 个月",
            ],
            [
                "2010 年以前的每周数据",
                "10 年和 5 年期从 1993-01，2 年期从 2000-03-02，到 2010-05-28；能用的 247 周（2005-09 到 2010-05）",
            ],
            [
                "拍卖",
                f"2 年期 {p1['auctions_counted']['2Y']} 次、5 年期 {p1['auctions_counted']['5Y']} 次、10 年期 {p1['auctions_counted']['10Y']} 次（含续发）",
            ],
        ],
        "表 8　数据可靠吗",
        "每一行是一个可能出错的地方：缺数据、窗口、换月。",
        "数据完整。能用的比原来想的短：账户要攒够历史，从 2012-08 才开始；每周数据只有 4.8 年能用。",
        K_DESC,
    )
    t9 = tbl(
        ["和谁比", "相关（月度，到 2021 年）"],
        [
            ["10 年期国债期货", f"{p8['zn']:.2f}"],
            ["赌曲线变陡的做法（IDEA-097）", f"{p8['steepener_idea097_futures']:.2f}"],
            ["股票（SPY）", f"{p8['spy']:.2f}"],
        ],
        "表 9　和已有的东西像不像",
        "相关越高，越像已有的东西。",
        "都几乎不相关。如果它赚钱，会是新的来源，可惜它不赚钱。",
        K_TRAIN,
    )

    # ---------------------------------------------------------------- charts
    f2 = go.Figure()
    for k, cn, col in (
        ("book_gross", "不扣成本", ORANGE),
        ("cost_pct", "成本", RED),
        ("book_net1", "扣成本", BLUE),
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
        "图 3　每年赚多少，成本多少（2012-09 到 2021-12）",
        "橙柱是不扣成本赚的，红柱是成本（画成负数），蓝柱是两者相加。",
        "成本每年 2% 到 10%，比橙柱大得多；只有 2021 年扣成本后勉强为正（+0.1%）。",
        K_TRAIN + " · " + COST,
    )
    gs = p4["gross_by_state_year_pct"]
    order = [
        ("high_vol", "市场动荡"),
        ("vol_spike", "波动突然变大"),
        ("rates_falling", "降息"),
        ("qe_expanding", "央行扩表"),
        ("zero_rates", "零利率"),
    ]
    f3 = go.Figure()
    f3.add_trace(
        go.Bar(
            x=[c for _, c in order],
            y=[gs[s]["in"] for s, _ in order],
            name="这种市场里",
            marker_color=BLUE,
            hovertemplate="%{x}：每年 %{y:+.1f}%<extra>这种市场里</extra>",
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
        "图 4　什么样的市场里它能赚钱（不扣成本）",
        "蓝柱是这种市场里的日子，灰柱是其余日子。",
        "市场动荡（218 天）时每年 +10%，波动突然变大（190 天）+7%，降息（139 天）+14%，其余日子接近 0 或略亏。危机里偏离确实会收回来。这是看到结果之后才发现的，没有检验。",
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
    f4.update_xaxes(title="拍卖前后第几个交易日（0 是拍卖当天）")
    f4.update_yaxes(title="买 5 年期这一边，累计涨跌（bp）", zeroline=True)
    g4 = fig_html(
        f4,
        "图 2　国债拍卖前后，5 年期相对变便宜了吗（2011-09 到 2025-09 的平均）",
        "如果想法对，5 年期拍卖之前它会变便宜，蓝线往下走。竖线是蓝线的误差范围。",
        "蓝线反而往上走（拍卖当天 +4.8 bp，误差 4.6）。2、5、7 年期在同一周拍卖，分不开是谁的影响，所以“谁在付钱”说不清。",
        K_DESC,
    )
    f5 = go.Figure()
    labs = [cn_scope[k][1].replace("<b>", "").replace("</b>", "") for k in sc]
    f5.add_trace(
        go.Bar(
            y=labs,
            x=[v["gross"]["mean_pct"] for v in sc.values()],
            orientation="h",
            name="不扣成本",
            marker_color=ORANGE,
            hovertemplate="%{y}<br>每月 %{x:+.3f}%<extra>不扣成本</extra>",
        )
    )
    f5.add_trace(
        go.Bar(
            y=labs,
            x=[v["net1"]["mean_pct"] for v in sc.values()],
            orientation="h",
            name="扣成本",
            marker_color=BLUE,
            hovertemplate="%{y}<br>每月 %{x:+.2f}%<extra>扣成本</extra>",
        )
    )
    f5.update_layout(barmode="group")
    f5.update_xaxes(title="每月平均（占账户 %）", zeroline=True)
    f5.update_yaxes(autorange="reversed", automargin=True)
    g5 = fig_html(
        f5,
        "图 5　换一种做法，有没有收益（表 6 的图）",
        "橙柱不扣成本，蓝柱扣成本。",
        "橙柱都贴着 0，蓝柱都在 0 的左边：怎么换都救不回来。",
        K_POST + " · " + COST,
        height=520,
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
                f"到 2021 年每月 {pc(100 * det['r_tilde']['mean'], 3)}",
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
                "蝶式累计收益 P 在过去 252 天里的标准分：高 = 5 年期贵",
                "无",
                f"到 2021 年 |z| > 2 的日子 {100 * p4['share_abs_z_over_2_train']:.0f}%",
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
<h1>2 年、5 年、10 年国债之间的相对贵贱会自己回来，能靠它赚钱吗？不能（IDEA-109，已关闭）</h1>
<p class='note'>2026-12-21 · 国债期货 2010 年到 2025 年 9 月；账户收益只看到 2021 年底。</p>

<h2>结论</h2>
<div class='verdict'>
<p><b>不能。不扣成本也几乎不赚，扣掉成本就亏。这张卡已关闭。</b></p>
<p>做法是买 5 年期国债期货、卖 2 年和 10 年期（或反过来），赌三者的相对贵贱会回到平常水平。</p>
<p>贵贱确实会慢慢回来一点，但赚不到钱：不扣成本每月 {pc(100 * g['mean'], 3)}（t {g['t']:.2f}，2 以上才算看得清），扣成本后每月收益是 {pc(100 * l3['mean'])}（t {l3['t']:.2f}，112 个月）。</p>
<p><b>为什么成本这么重：</b>三种期货的涨跌几乎都是利率一起升降，“中间贵不贵”只占 0.14%。要让它有一点像样的收益，得放大约 13 倍，买卖成本也跟着放大 13 倍。</p>
<p>期货量到的贵贱和国债本身的贵贱也只有 0.24 的相关，多半是期货交割规则带来的杂音。</p>
<p><b>成本多算了（2026-12-23 更正）：</b>买卖价差被多算了一倍。改正以后成本大约少三分之一，扣完成本仍然亏钱，结论不变。</p>
</div>

<h2>1. 怎么做的</h2>
<ol>
<li><b>配比：</b>三种期货的配比每天调整，使整条利率曲线一起升降或变陡变平时，这笔交易都不赚不亏，只剩中间那段弯不弯。</li>
<li><b>什么时候买卖：</b>和过去一年比，5 年期偏贵就卖它、买另外两个，偏便宜就反过来。偏得越远，仓位越大。</li>
<li><b>大小：</b>整笔交易放大到一年波动 5%。</li>
<li><b>成本：</b>每次买卖按一个最小价位加每张 1.5 美元算，换月也算。这比真实成本高，见上面的更正。</li>
</ol>
<details><summary>公式、符号和成本怎么算</summary>
<div class='formula'>蝶式 $r^{{\\text{{fly}}}}_t=r^{{ZF}}_t+a_{{t-1}}r^{{ZT}}_t+b_{{t-1}}r^{{ZN}}_t$<br>5% 波动 $\\tilde r_t=k_{{t-1}}r^{{\\text{{fly}}}}_t$<br>累计 $P_t=\\sum_{{s\\le t}}\\tilde r_s$，标准分 $z_t=(P_t-\\bar P)/\\sigma_P$<br>仓位 $q_t=-\\text{{clip}}(z_{{t-1}},-2,2)/2$，账户 $q_{{t-1}}\\tilde r_t$ 减成本</div>
<p>配比 $a$、$b$ 的算法：用过去 252 天三种期货收益的协方差求前两个主成分（升降、陡平），让整笔交易对这两个的暴露为零。</p>
<section class='notation'>{notation}</section>
<p><b>成本算一遍（2021 年以前的平均；价差多算了一倍）：</b>每 1 份 5 年期，要同时买卖约 {ce['mean_abs_a']:.2f} 份 2 年期、约 {ce['mean_abs_b']:.2f} 份 10 年期。
每 1 元的成本：5 年期 {ce['ZF']['half_tick_bp'] + ce['ZF']['fee_bp']:.2f} bp，2 年期 {ce['ZT']['half_tick_bp'] + ce['ZT']['fee_bp']:.2f} bp，10 年期 {ce['ZN']['half_tick_bp'] + ce['ZN']['fee_bp']:.2f} bp，合起来约 {cost_per:.1f} bp。
放大约 {ce['mean_k']:.0f} 倍、又每天调整，一年换手约 {ce['turnover_year_zf_units']:.0f} 份，{ce['turnover_year_zf_units']:.0f} × {cost_per:.1f} bp ≈ {ce['turnover_year_zf_units'] * cost_per / 100:.1f}%；加上换月，一年约 {ce['cost_year_pct']:.1f}%。不扣成本一年只赚约 {12 * 100 * g['mean']:.2f}%。</p>
</details>

<h2>2. 账户走势</h2>
{chart}
{curve_how}

<h2>3. 贵贱为什么会偏离，又为什么会回来</h2>
{g4}
{t2}

<h2>4. 能不能赚钱：三次检验</h2>
{t3}
{g2}
<p>分两段看：扣成本，2016 年 6 月以前每月 {pc(100 * n1['halves']['2012-09..2016-06']['mean'])}，之后 {pc(100 * n1['halves']['2016-07..2021-12']['mean'])}。不看 5 天，看之后 1 天、20 天、60 天，t 是 {det['p7_1']['horizons']['h1']['t']:.2f}、{det['p7_1']['horizons']['h20']['t']:.2f}、{det['p7_1']['horizons']['h60']['t']:.2f}，都看不清。</p>

<h2>5. 为什么没成</h2>
<ol>
<li><b>成本。</b>做的是很小的一点差别，放大 13 倍以后，成本远大于能赚的。</li>
<li><b>信号本身。</b>最差的三段（表 5）都是零利率时，市场突然改变对加息的看法，贵的越来越贵，赌它回来就一路亏。市场动荡和降息的日子里，偏离倒是收回来了（图 4）。</li>
<li><b>工具不对。</b>期货实际对应的国债期限和名字不一样：10 年期期货更像 7 年期，5 年期更像 4.2 年期。所以期货量到的，不是想要的 2 年、5 年、10 年之间的贵贱。</li>
</ol>
{t4}
{t5}
{g3}
{t6}
{g5}
{t7}
<p><b>还能怎么改（看到结果之后想的，没有检验）：</b></p>
<ol>
<li><b>只在市场动荡时做。</b>那时有人被迫卖出，偏离几周内会收回来。每年 +10% 只来自 218 天，还没扣成本，要用别的年份另外检验。</li>
<li><b>直接用国债做。</b>想要的贵贱在国债本身，不在期货。但要有每只国债的价格和融资成本，这些数据现在没有。</li>
<li><b>照原样一直做，没有可以再试的了。</b>表 6 里几种换法都试过，都亏。</li>
</ol>

<h2>6. 数据可靠吗，和别的东西像不像</h2>
{t8}
{t9}
<p>最深跌：扣成本 {p3['max_drawdown_net1_pct']:.1f}%，不扣成本 {p3['max_drawdown_gross_pct']:.1f}%。</p>

<h2>7. 顺便看到的（没有检验）</h2>
<ul>
<li>零利率时 2 年期几乎不动，要用很多份才能抵消曲线变陡变平（2013 年平均 3.76 份，2022 年以后约 0.9 份），这些份数本身就带来杂音和成本。</li>
<li>2 年期和 5 年期拍卖前它都上涨，10 年期拍卖前下跌。同一周拍卖好几种，要分开得一次一次看。</li>
<li>“加息”用的是联邦基金利率，2015–2018 年一次都没达到标准。真正有影响的是市场对加息的预期，以后应该看 2 年期利率的变化。</li>
</ul>

<h2>8. 出处</h2>
<details><summary>数据、代码和记录（给研究员看）</summary>
<p>数据：CME ZT/ZF/ZN 期货（Databento），pysystemtrade 每周 US2/US5/US10（到 2010-05），美国财政部拍卖，FRED 收益率，都核对过。</p>
<ul>
<li>计划：<code>eda_plan.md</code>（首次提交 a4afd2ae，第 9 节 144b568f，任何数据运行之前）。</li>
<li>代码：<code>flydata.py</code>（序列）、<code>checks.py</code>、<code>run_looks.py</code>、<code>run_panels.py</code>、<code>run_events.py</code>，本页 <code>build_page.py</code>。</li>
<li>结果：<code>eda_results.json</code>、<code>p7_looks.json</code>（信号账本第 85–87 行）、<code>data/p7_detail.json</code>、<code>data/panels.json</code>、<code>data/events.json</code>、<code>data/book_daily.csv.gz</code>（图 1 的日收益）。</li>
<li>模型谱系：M-192（主账）、M-193（不扣成本）、M-194（对照）在 <code>alpha_research/research/lineage/models.yaml</code>。</li>
<li>工作记录：<code>eda.md</code>（英文）。</li>
</ul></details>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>2 年、5 年、10 年国债的相对贵贱能赚钱吗（IDEA-109）</title>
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
