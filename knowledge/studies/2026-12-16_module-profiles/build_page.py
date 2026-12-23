# 2026-12-16: created by researcher session spare-4 (lead goal G143). Builds the owner page from saved outputs only.
"""modules.html: what today's optimizer is (section 0), then one profile per module, in Chinese. Refits nothing.

    PYTHONPATH=. python <this folder>/build_page.py
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, etf_labels, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
G142 = HERE.parent / "2026-12-16_eda_modular-book" / "results"
LAB = etf_labels()
MODS = ["EQ", "DURATION", "CREDIT", "COMMOD", "GOLD"]
#: the registry id of each module's return stream (alpha_research/research/lineage/models.yaml)
MODEL = {
    "EQ": "M-060",
    "DURATION": "M-061",
    "CREDIT": "M-062",
    "COMMOD": "M-063",
    "GOLD": "M-064",
    "TREND": "M-065",
    "STRESS": "M-066",
    "DD": "M-067",
}

CN = {
    "EQ": "股票",
    "DURATION": "久期（国债＋通胀保值国债）",
    "CREDIT": "信用债",
    "COMMOD": "商品期货",
    "GOLD": "黄金白银",
    "TREND": "趋势择时",
    "STRESS": "压力切换（VIX 线）",
    "DD": "回撤规则",
    "LIMITS": "仓位上限",
    "VOLT": "波动率择时",
}
TICK = {
    "EQ": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "DURATION": ["SHY", "IEF", "TLT", "TIP"],
    "CREDIT": ["LQD", "HYG", "EMB"],
    "COMMOD": ["USO", "CPER", "DBA", "GSG"],
    "GOLD": ["GLD", "SLV"],
}
COL = {
    "EQ": "#2f6fd0",
    "DURATION": "#2a9d8f",
    "CREDIT": "#8e6bbf",
    "COMMOD": "#c8553d",
    "GOLD": "#d4a017",
    "TREND": "#d62728",
    "STRESS": "#ff7f0e",
    "DD": "#e377c2",
}
SLEEVE = {
    "EQ": "equity",
    "DURATION": "rates",
    "CREDIT": "credit",
    "COMMOD": "commodity",
    "GOLD": "other",
}


def p(x, d=1, sign=True):
    if x is None:
        return "—"
    return f"{100 * x:+.{d}f}%" if sign else f"{100 * x:.{d}f}%"


def n(x, d=2):
    return "—" if x is None else f"{x:.{d}f}"


def tick(t):
    return f"{t} {LAB[t]['label']}" if t in LAB else t


def table(rows, head, label, note=""):
    th = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    nt = f'<p class="note">{note}</p>' if note else ""
    return f'<p class="cap">{label}</p><div class="tw"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>{nt}'


REF = {
    "SPY": BookSpec(
        "M-002 标普500 买入持有",
        "SPY 买入持有，不调波动",
        "#8c8c8c",
        dash="dash",
        holds="SPY",
        differs="参照",
    ),
    "6040": BookSpec(
        "M-001 60/40 股债",
        "SPY 60%、IEF 40%，月末再平衡",
        "#555555",
        dash="dot",
        holds="SPY、IEF",
        differs="参照",
    ),
}


#: every symbol of the page: how to read it, what it means, a real number
NOTATION = [
    ("w_{i,t}", "w 下标 i、t", "第 t 天 ETF i 最后拿多少，占资本", "占资本", "单只最多 0.25"),
    ("u_{i,t}", "u 下标 i、t", "组内怎么分：波动小的多拿", "比例，组内加起来是 1", "股票组里 SPY 平均约四分之一"),
    ("v_{i,t}", "v 下标 i、t", "和 u 是同一个东西，主管的公式里用 v 写", "比例", "同上"),
    (
        "\\hat\\sigma_{i,t}",
        "西格玛帽",
        "过去 63 天的波动（下标是 j 或“账”时，是那一项或整本账的波动）",
        "年化 %",
        "模块每月末按它调到 10%",
    ),
    ("\\sigma_k", "西格玛 下标 k", "模块 k 的波动", "年化 %", "同上"),
    ("N_s", "N 下标 s", "第 s 组拿多少钱，让五组冒的险一样大", "占资本", "趋势分之前国债平均约 38%，股票约 12%"),
    ("b_k", "b 下标 k", "模块 k 拿多少钱，意思同 N", "占资本", "同上"),
    ("\\Sigma", "西格玛（大写）", "各组收益一起涨跌的表（协方差），用过去 252 天，往简单形状收缩", "无", "五组就是 5 × 5 的表"),
    ("k_t", "k 下标 t", "整本账放大几倍，总仓位最多 1.5 倍", "倍", "放大后趋势分之前平均总仓位 1.12 倍"),
    ("s_t", "s 下标 t", "主管公式里的放大倍数，和 k 一样（在 R3 里 s 是夏普听几成）", "倍", "R3：收缩 90%，只听一成"),
    (
        "z_{i,t}",
        "z 下标 i、t",
        "趋势预测：九个快慢信号的平均，正是涨势、负是跌势；上面一横表示平均",
        "无，常见 −2 到 2",
        "−1 就空仓，2 就拿满",
    ),
    ("\\bar z_i", "z 上面一横", "九个信号的平均，同上", "无", "同上"),
    ("g_{i,t}", "g 下标 i、t", "趋势分：把 z 截在 0 到 2 再除以 2", "0 到 1", "训练期平均 0.36"),
    ("x_{i,t}", "x 下标 i、t", "乘趋势分之前的仓位", "占资本", "全部加起来平均 1.12"),
    ("D_t", "D 下标 t", "回撤分级：平时 1，跌 10% 变 0.5，跌 20% 变 0", "1、0.5 或 0", "底仓训练期一直是 1"),
    ("a_k", "a 下标 k", "模块 k 在趋势分之前的总资金", "占资本", "等于 D × s × b"),
    ("u^{EQ}_t", "u 上标 EQ", "股票组内的分法；EQ 是股票", "比例", "乘 0.2427，让股票平均占 10% 资本"),
    ("f_t", "f 下标 t", "股票要不要砍一点，把它的风险压到 40% 以下", "0 到 1", "训练期平均 0.75"),
    ("K", "K", "候选整本账乘的固定倍数（主管公式里 K 是模块的个数）", "倍", "3.66"),
    ("w^{(2)}_j", "w 上标 2", "R2 给模块 j 的权重，R3 从它出发", "比例", "没有运行"),
    (
        "\\widehat{SR}_j",
        "SR 帽 下标 j",
        "模块 j 过去的夏普；上面一横是五个模块的平均",
        "无",
        "训练期久期 0.51，股票 0.35",
    ),
    ("W_t", "W 下标 t", "账户现在的净值", "元", "从 100 跌到 95 时，W = 95"),
    ("M_t", "M 下标 t", "净值的历史高点", "元", "上一行里 M = 100，(95 − 90) ÷ 95 = 0.053"),
    (
        "g_j(z_t;\\theta_j)",
        "g 下标 j，西塔",
        "R5 按市场状态加减仓的系数；西塔是要估的参数，每族 2 到 3 个",
        "倍",
        "没有运行",
    ),
    (
        "\\mathrm{clip}(z,0,2)",
        "clip",
        "截住：低于下限算下限，高于上限算上限",
        "无",
        "z = 2.6 算 2，z = −1 算 0",
    ),
]


def main() -> None:
    r = json.loads((RES / "profile.json").read_text())
    st = pd.read_csv(RES / "streams.csv.gz", index_col=0, parse_dates=True)
    mh = pd.read_csv(
        RES / "module_holdings.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    bm = pd.read_csv(
        RES / "book_modules.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    r0 = json.loads((G142 / "r0.json").read_text())
    F, O, R, E = r["features"], r["overlays"], r["roles"], r["rule_evidence"]
    FX, MULT = r["fixed_features"], r["multiplier"]
    cor = r["corr"]
    bind = r["limits_bind"]
    rec, cand = R["recorded"], R["candidate"]
    ra, ca = r0["recorded"]["attribution"], r0["candidate"]["attribution"]
    K = E["candidate_K"]
    sfac = E["candidate_stock_factor_mean"]
    nid = [0]

    def chart(
        cols: dict,
        specs: dict,
        caption: str,
        label: str,
        holdings=None,
        hb=None,
        labels=None,
        sleeves=None,
        view=None,
        **kw,
    ):
        nid[0] += 1
        if nid[0] <= 10:
            for s in specs.values():
                s.excess = True  # returns above cash already
        return book_chart(
            pd.DataFrame(cols),
            specs,
            holdings=holdings,
            holdings_book=hb,
            holdings_view=view,
            labels=labels,
            sleeves=sleeves,
            element_id=f"m{nid[0]}",
            fig_label=label,
            table_label=f"{label} 附表",
            include_style=nid[0] == 1,
            caption=caption,
            **kw,
        )

    # ------------------------------------------------------------------------------------------------ section 0
    mod_labels = {k: CN[k] for k in MODS}
    names = {
        "recorded": ("已记录底仓（风险平价＋趋势）", "rp_trend_book_v1：18 只 ETF 五组，组间等风险，趋势减仓，回撤分级"),
        "candidate": (
            "股票加重的风险平价（G137 候选）",
            "其余按配置器×3.66，股票 1/σ 且风险不超 40%，趋势减仓，限额在分数之后，VIX 线，回撤分级",
        ),
    }
    sec0_charts = []
    for i, b in enumerate(("recorded", "candidate")):
        specs = {
            b: BookSpec(
                f"{'M-010' if b == 'recorded' else 'M-030'} {names[b][0]}",
                names[b][1],
                "#000000" if b == "recorded" else "#d62728",
                main=True,
                holds="18 只 ETF，按模块汇总",
                differs="主账",
            ),
            **REF,
        }
        sec0_charts.append(
            chart(
                {b: st[b], "SPY": st["SPY"], "6040": st["60/40"]},
                specs,
                f"{names[b][0]}：超过现金的收益，每日；下方持仓按模块汇总（% 资本，月末目标，次日开盘成交），看规则怎样在模块之间挪钱",
                f"图 0.{i + 1}",
                holdings=bm.loc[b][MODS] * 100.0,
                hb=b,
                labels=mod_labels,
                sleeves=SLEEVE,
            )
        )
    share_rows = [
        [
            CN[k],
            p(rec[k]["capital_mean"], 1, False),
            p(rec[k]["risk_share"], 0, False),
            p(cand[k]["capital_mean"], 1, False),
            p(cand[k]["risk_share"], 0, False),
        ]
        for k in MODS
    ]
    share_rows.append(
        [
            "合计（其余是现金）",
            p(rec["_total"]["capital_mean"], 1, False),
            "100%",
            p(cand["_total"]["capital_mean"], 1, False),
            "100%",
        ]
    )
    rp, eqm = (
        E["risk_parity_vs_equal_money"]["rp"],
        E["risk_parity_vs_equal_money"]["equal"],
    )
    iv = E["inverse_vol_vs_equal_inside"]
    reason_rows = [
        [
            "模块内按波动倒数",
            "每只 ETF 出一样多的风险，不让波动大的那只主导模块",
            f"六个模块里五个和“等金额”夏普差不到 0.06；只有国债明显更好（{n(iv['TERM']['iv']['sharpe'])} 对 {n(iv['TERM']['equal']['sharpe'])}），因为它把钱多放在波动小的 SHY",
            "已显示（毛收益，不扣成本，不含趋势分）",
        ],
        [
            "模块间等风险（风险平价）",
            "不预测哪个溢价更好，只让每块出一样多的风险，衰退和通胀冲击都扛一部分",
            f"同样的总仓位下，风险平价夏普 {n(rp['sharpe'])}、最深回撤 {p(rp['max_dd'], 0)}；等金额夏普 {n(eqm['sharpe'])}、最深回撤 {p(eqm['max_dd'], 0)}。代价：它靠久期，2006-2021 利率一路下行是顺风（G142 F2）",
            "已显示（毛收益）；顺风那部分只是论证",
        ],
        [
            "候选：股票 10%、风险不超 40%",
            "股票溢价最厚，但风险平价只给它很少；加到 10% 资本，再用 40% 上限防止它压过其他模块",
            f"股票在候选里平均占风险 {p(cand['EQ']['risk_share'], 0, False)}（这是整个训练期的平均，各月不同；底仓平均 {p(rec['EQ']['risk_share'], 0, False)}）；40% 上限平均把股票乘以 {n(sfac)}，但后面的趋势分和限额让实际风险占比又超过了 40%",
            "只部分显示",
        ],
        [
            "候选：整体乘 3.66",
            "把整本账放大到每年约 10% 波动",
            f"3.66 是用整个训练期的波动算出来的常数（样本内），不随时间变；放大后趋势分之前平均总仓位 {n(bind['candidate']['gross_before_score'])} 倍",
            "只是论证（这是在训练期上定的数）",
        ],
        [
            "趋势分乘每只 ETF",
            "跌了几个月的东西，被迫卖出的人还在卖；先让开，代价是错过一部分反弹",
            f"择时部分每年 {p(F['TREND']['excess'], 2)}（几乎为零）；平静年份每年 {p(O['TREND']['calm_years_mean'], 2)}，四段下跌合计 {p(O['TREND']['falls_sum'])}；去掉择时，最深回撤底仓 −7.3% → −10.3%，候选 −13.3% → −34.7%（G142）",
            "已显示",
        ],
        [
            "候选：VIX 线",
            "VIX 曲线深度倒挂时信用和国债会分道扬镳几周，先把信用换成国债",
            f"在 {O['STRESS']['on_days']} 个交易日（{p(O['STRESS']['on_share'], 0, False)}）起作用；候选里每年 {p(ca['A4 + STRESS (deep VIX line)']['mean'], 2)}；但只有 2008-06 之后几次警报",
            "已显示，次数少",
        ],
        [
            "限额（单只 25%、总仓位 1.5 倍）",
            "主人的风险上限，不是收益来源",
            f"底仓每年 {p(ra['A3 + 25% cap before the score']['mean'], 2)}，候选 {p(ca['A3 + 25% per ETF and 1.5x gross after the score']['mean'], 2)}；候选 {p(bind['candidate']['gross_cap_share'], 0, False)} 的月份碰到总仓位上限",
            "已显示成本；好处只是论证",
        ],
        [
            "回撤分级",
            "主人的 10% 回撤线",
            f"底仓训练期从没触发；候选每年 {p(ca['A5 + DD tiers = R0']['mean'], 2)}；单独看（事前调到 10% 波动的溢价组合上）在四段下跌合计 {p(O['DD']['falls_sum'])}，跌后减仓、错过反弹",
            "已显示：训练期是花钱的",
        ],
    ]
    ladder = [
        [
            "R1",
            "跨模块从“等风险贡献（用相关）”换成“只按波动倒数（不用相关）”",
            "$w_j \\propto 1/\\hat\\sigma_j$",
            "5 个波动率",
            "最简单的等风险；相关性不进来",
        ],
        [
            "R2（默认）",
            "按模块族做等风险贡献，久期族内两个等风险；股票不再单独加码",
            "$w_j(\\Sigma w)_j = \\tfrac{1}{5}\\,w^\\top\\Sigma w$",
            "5 个波动＋10 个相关",
            "和今天底仓的规则最像，只是按模块而不是按旧的五组",
        ],
        [
            "R3",
            "R2 按收缩后的夏普倾斜",
            "$w_j = w^{(2)}_j\\,[1 + s(\\widehat{SR}_j - \\overline{SR})]$，$s$ 收缩 90%",
            "5 个夏普",
            "听一点过去的表现，但只听一成",
        ],
        [
            "R4",
            "R2 加整本账的波动目标和连续回撤底线",
            "$w_t \\propto (W_t - 0.9\\,M_t)/W_t$",
            "1 个窗口",
            "跌得越多仓位越小（取代今天的阶梯式回撤规则）",
        ],
        [
            "R5",
            "R2 加按状态的择时",
            "$w_{j,t} = w_j\\,g_j(z_t;\\theta_j)$",
            "每族 2-3 个：10 到 15",
            "最灵活也最容易拟合噪声：训练期只有约 8 次危机",
        ],
    ]
    ladder = [[*row, "未运行"] for row in ladder]

    # ------------------------------------------------------------------------------------------------ module profiles
    order = ["EQ", "DURATION", "CREDIT", "COMMOD", "GOLD", "TREND", "STRESS", "DD"]
    others = ["EQ", "DURATION", "CREDIT", "COMMOD", "GOLD", "TREND", "STRESS", "DD"]

    def feat_rows(k):
        rows = [("事前倍数（本页）", F[k])]
        if k in FX:
            rows.append(("全期固定倍数（只为比较，含期内后见）", FX[k]))
        return [
            [
                lab,
                n(x["sharpe"]),
                p(x["excess"]),
                p(x["vol"], 1, False),
                p(x["max_dd"]),
                n(x["calmar"]),
                n(x["skew_monthly"]),
                p(x["worst_month"]),
                p(x["up_months"], 0, False),
                n(x["beta_spy"]),
                n(x["beta_6040"]),
            ]
            for lab, x in rows
        ]

    feat_head = [
        "",
        "夏普",
        "每年超额",
        "波动",
        "最深回撤",
        "卡玛",
        "月度偏度",
        "最差月份",
        "上涨月份",
        "β(SPY)",
        "β(60/40)",
    ]
    ep_head = [
        "2008 全年",
        "2008-09 到 11 月",
        "2013 缩减恐慌（5/22-6/24）",
        "2015-08",
        "2018 Q4",
        "2020-03",
    ]
    ep_keys = ["2008", "2008-09 到 11 月", "2013 缩减恐慌", "2015-08", "2018 Q4", "2020-03"]

    def corr_rows(k):
        return [
            [lab] + [n(cor[w][k][o]) if o != k else "—" for o in others]
            for lab, w in (
                ("全期", "all"),
                (f"压力日（{cor['stress_days']} 天）", "stress"),
                ("平静日", "calm"),
            )
        ]

    def role_rows(k):
        rows = []
        for b, lab, rr in (("recorded", "已记录底仓", rec), ("candidate", "G137 候选", cand)):
            if k in rr:
                rows.append(
                    [
                        lab,
                        p(rr[k]["capital_mean"], 1, False),
                        f"{p(rr[k]['capital_min'], 0, False)} 到 {p(rr[k]['capital_max'], 0, False)}",
                        p(rr[k]["return_gross"], 2),
                        p(rr[k]["risk_share"], 0, False),
                    ]
                )
        return rows

    what = {
        "EQ": f"美国大盘、小盘、发达、新兴和日本股票五只 ETF，组内按 63 日波动倒数分钱（平均 SPY 约四分之一），每月末调一次。它赚的是股票风险溢价：扛不住衰退和崩盘的人付钱给扛得住的人；训练期按事前 10% 波动每年 {p(F['EQ']['excess'])}，但 2008 年 {p(F['EQ']['2008'])}、最深回撤 {p(F['EQ']['max_dd'])}。它在衰退、信用收紧和股债同跌时失灵。",
        "DURATION": f"三只美国国债（1-3 年、7-10 年、20 年以上）和通胀保值国债 TIP，国债和 TIP 各出一半风险，组内按波动倒数（国债里钱大多在 SHY），每月末调一次。它赚的是期限和实际利率溢价，又是股灾时的避险资产：2008 年 {p(F['DURATION']['2008'])}，和股票相关 {n(cor['all']['DURATION']['EQ'])}；训练期每年 {p(F['DURATION']['excess'])}，但这是利率一路下行的 16 年。它在利率全面上升和通胀冲击时失灵（2013 缩减恐慌 {p(F['DURATION']['2013 缩减恐慌'])}）。",
        "CREDIT": f"投资级公司债、高收益债、新兴市场美元债三只 ETF，组内按波动倒数，每月末调一次。它赚的是违约和流动性溢价：银行、保险在最差时被迫卖出，买的人收钱；训练期每年 {p(F['CREDIT']['excess'])}，夏普 {n(F['CREDIT']['sharpe'])}；按全期固定倍数是 {n(FX['CREDIT']['sharpe'])}，差别在于事前调波动：平静时信用波动低、倍数中位 {n(MULT['CREDIT']['median'], 1)}、最高 {n(MULT['CREDIT']['max'], 1)} 倍，崩的时候正好拿得最多。它和股票一起跌（相关 {n(cor['all']['CREDIT']['EQ'])}），2020-03 {p(F['CREDIT']['2020-03'])}，最差月份 {p(F['CREDIT']['worst_month'])}。",
        "COMMOD": f"原油、铜、农产品、综合商品四只 ETF，组内按波动倒数，每月末调一次。它本该赚生产者对冲付出的展期和保险溢价，但训练期每年 {p(F['COMMOD']['excess'])}、最深回撤 {p(F['COMMOD']['max_dd'])}，是唯一亏钱的模块。它在供给过剩（2014-2016 原油）和衰退时失灵。",
        "GOLD": f"黄金和白银两只 ETF，组内按波动倒数（黄金为主），每月末调一次。它不是有现金流付款人的溢价，是实际利率下行、美元走弱和系统受怀疑时的对冲；训练期每年 {p(F['GOLD']['excess'])}，和股票相关只有 {n(cor['all']['GOLD']['EQ'])}。它在实际利率上升时失灵（2013 缩减恐慌 {p(F['GOLD']['2013 缩减恐慌'])}）。",
        "TREND": f"每只 ETF 有一个 0 到 1 的趋势分（四个速度的均线交叉加五个回看期的突破，平均 {n(O['TREND']['score_mean'])}，{p(O['TREND']['zero_share'], 0, False)} 的时候为 0），账本按分数持有、减掉的放现金；这里的“趋势择时”只是分数高于或低于它自己平均的那部分。它是保险：被迫卖出的人还在卖时先让开，代价是错过反弹；择时部分每年 {p(F['TREND']['excess'], 2)}，2008 年 {p(F['TREND']['2008'])}。它在熊市后的急涨里亏得最多（G142 F3：每年 −22%），快速崩盘也来不及反应。",
        "STRESS": f"VIX 和三个月 VIX 的比值第一次到 1.10（且十天内曾到 1）时，把趋势分之后剩下的信用债换成 7-10 年国债 IEF，持有 20 个交易日；只在 {p(O['STRESS']['on_share'], 0, False)} 的交易日起作用（2008-06 起）。它是信用的保险：在事前调到 10% 波动的信用上 2008 年 {p(F['STRESS']['2008'])}（2008 年秋信用波动已高、仓位已小）、2020-03 {p(F['STRESS']['2020-03'])}；平静年份每年只花 {p(O['STRESS']['calm_years_mean'], 2)}。它在国债也一起跌、或者警报来晚时失灵。",
        "DD": f"整本账从高点跌 10% 就减半，跌 20% 清仓；回到 −5% 以上后先空仓 21 天、再试探 21 天。它是主人的回撤线，在事前调到 10% 波动的溢价组合上有 {p(O['DD']['on_share'], 0, False)} 的交易日在减仓。训练期它是花钱的：四段下跌合计 {p(O['DD']['falls_sum'])}，因为跌后才减、反弹时不在场；它在长而缓的下跌里才有用。",
    }

    def share_panel(k, i):
        traces, rows = [], []
        for b, lab, col in (
            ("recorded", "已记录底仓", "#000000"),
            ("candidate", "G137 候选", "#d62728"),
        ):
            x = bm.loc[b][k] * 100.0
            traces.append(
                {
                    "x": [d.strftime("%Y-%m-%d") for d in x.index],
                    "y": [round(v, 2) for v in x],
                    "name": lab,
                    "type": "scatter",
                    "mode": "lines",
                    "line": {"color": col, "shape": "hv", "width": 1.5},
                    "hovertemplate": "%{x}<br>" + lab + "：%{y:.1f}%<extra></extra>",
                }
            )
            rows.append(
                [
                    lab,
                    f"{x.min():.1f}%",
                    f"{x.median():.1f}%",
                    f"{x.max():.1f}%",
                    f"{x.mean():.1f}%",
                ]
            )
        lay = {
            "height": 260,
            "margin": {"l": 55, "r": 10, "t": 10, "b": 35},
            "yaxis": {"title": {"text": "占这本账资本 %"}, "rangemode": "tozero"},
            "xaxis": {"type": "date"},
            "legend": {"orientation": "h", "y": 1.12},
        }
        div = (
            f'<p class="cap">图 {i}s　在两本账里的份额随时间（{CN[k]}模块占每本账资本的比例，月末目标，趋势分和限额之后）</p>'
            f'<div id="sh{k}"></div><script>Plotly.newPlot("sh{k}",{json.dumps(traces, ensure_ascii=False)},'
            f"{json.dumps(lay, ensure_ascii=False)},{{responsive:true,displaylogo:false}});</script>"
        )
        return div + table(
            rows, ["账本", "最少", "中位", "最多", "平均"], f"表 {i}s　{CN[k]}模块占资本：最少、中位、最多"
        )

    sections = []
    for i, k in enumerate(order, start=1):
        is_prem = k in MODS
        specs = {
            k: BookSpec(
                f"{MODEL[k]} {CN[k]}模块",
                "每个月末按过去 63 天的波动调到每年 10%（事前，只用当时以前的数据）"
                if is_prem
                else "加上这条规则减不加，作用在事前调到 10% 波动的溢价上",
                COL[k],
                main=True,
                holds="、".join(TICK.get(k, [])) or "—",
                differs="单个模块",
            ),
            **REF,
        }
        hold, hb = None, None
        if k in mh.index.get_level_values(0):
            h = mh.loc[k] * 100.0
            hold, hb = h.loc[:, (h.abs() > 1e-9).any()], k
        cap_extra = "；下方是模块持仓（% 资本，按基金）" if hold is not None else "；规则没有自己的持仓"
        if k == "TREND":
            cap_extra = "；下方是“比平均趋势分多持或少持”的部分（% 资本，负数是少持）"
        ch = chart(
            {k: st[k], "SPY": st["SPY"], "6040": st["60/40"]},
            specs,
            f"{CN[k]}模块单独看：超过现金的收益，每日"
            + (
                "；模块大小每个月末按过去 63 天波动定（10%÷波动），所以下方占资本随风险变：波动低时多持、波动高时少持"
                if is_prem
                else ""
            )
            + cap_extra,
            f"图 {i}",
            holdings=hold,
            hb=hb,
            view="ticker",  # a module's own ETFs, not one category block (G143 fix)
        )
        ov = ""
        if k == "TREND":
            ov = table(
                [
                    [
                        n(O["TREND"]["score_mean"]),
                        p(O["TREND"]["zero_share"], 0, False),
                        p(O["TREND"]["cut_mean"], 0, False),
                        f"{n(r['turnover']['TREND']['monthly_score_change'])} / 月",
                        p(O["TREND"]["calm_years_mean"], 2),
                        p(O["TREND"]["falls_sum"]),
                    ]
                ],
                ["平均趋势分", "分数为 0 的时间", "平均减掉", "分数平均每月变动", "平静年份每年", "四段下跌合计"],
                f"表 {i}c　规则多常起作用、减多少、花多少、省多少",
                f"平静年份：{', '.join(map(str, O['calm_years']))}（全年没有一天标普离一年高点跌超 10%）。四段下跌：2008-09 到 11 月、2015-08、2018 Q4、2020-03。",
            )
        elif k == "STRESS":
            ov = table(
                [
                    [
                        f"{O['STRESS']['on_days']} 天（{p(O['STRESS']['on_share'], 1, False)}）",
                        p(O["STRESS"]["credit_score_on_alarm_days"], 0, False),
                        p(O["STRESS"]["calm_years_mean"], 2),
                        p(O["STRESS"]["falls_sum"]),
                    ]
                ],
                ["起作用的交易日", "警报日候选还持有的信用（趋势分后）", "平静年份每年", "四段下跌合计"],
                f"表 {i}c　规则多常起作用、花多少、省多少",
                "这里按事前调到 10% 波动的全部信用算；在候选里它只作用在趋势分之后剩下的约三成信用上，所以候选里贡献每年 "
                + p(ca["A4 + STRESS (deep VIX line)"]["mean"], 2)
                + "。",
            )
        elif k == "DD":
            ov = table(
                [
                    [
                        p(O["DD"]["on_share"], 0, False),
                        p(O["DD"]["calm_years_mean"], 2),
                        p(O["DD"]["falls_sum"]),
                        "从没触发",
                        p(ca["A5 + DD tiers = R0"]["mean"], 2),
                    ]
                ],
                ["减仓的交易日", "平静年份每年", "四段下跌合计", "在底仓里", "在候选里每年"],
                f"表 {i}c　规则多常起作用、花多少、省多少",
            )
        turn = ""
        if is_prem:
            mm = MULT[k]
            turn += f'<p class="note">事前倍数（10%÷过去 63 天年化波动，乘在组内 1 元的权重上）：最小 {mm["min"]:.2f}、中位 {mm["median"]:.2f}、最大 {mm["max"]:.2f}；模块的实际年化波动是 {p(F[k]["vol"], 1, False)}，高于 10% 是因为波动突然升高时倍数要到下个月末才降。</p>'
            turn += share_panel(k, i)
            t = r["turnover"][k]
            turn += f"<p class=\"note\">模块内部换手：每月单边 {p(t['monthly'], 1, False)}，相当于平均持有约 {t['holding_months']:.0f} 个月（只是组内比例的变化，不含趋势分和模块大小的变化）。</p>"
        role = ""
        if is_prem:
            role = table(
                role_rows(k),
                ["账本", "平均占资本", "最少到最多", "每年贡献（毛）", "平均占风险"],
                f"表 {i}d　在两本账里的角色",
                "资本＝月末目标仓位；贡献和风险占比按每天持有的仓位乘 ETF 日收益（毛收益，不扣成本），风险占比＝它和整本账日收益的协方差÷整本账方差，五块加起来是 100%。",
            )
        else:
            role_txt = {
                "TREND": f"两本账都用：底仓每年 {p(ra['A2 + TREND timing']['mean'], 2)}，候选 {p(ca['A2 + TREND timing']['mean'], 2)}（G142 R0 归因）。均值几乎为零，但它决定了每天的走势：去掉它，重建和账本的 R² 从 0.99 掉到 0.29（底仓）。",
                "STRESS": f"只有候选用：每年 {p(ca['A4 + STRESS (deep VIX line)']['mean'], 2)}，是候选里除溢价外最大的一块（G142）。底仓没有它。",
                "DD": f"两本账都有：底仓训练期从没触发（0），候选每年 {p(ca['A5 + DD tiers = R0']['mean'], 2)}（G142）。",
            }[k]
            role = f'<p class="cap">表 {i}d　在两本账里的角色</p><p>{role_txt}</p>'
        sections.append(
            f"""<h2 id="m{k}">{i}. {CN[k]}模块</h2>
<p class="what"><b>是什么。</b>{what[k]}</p>
{ch}
{table(feat_rows(k), feat_head, f"表 {i}a　特征（训练期 {r['window'][0]} 到 {r['window'][1]}，" + ("事前调到 10% 波动；实际波动见“波动”列）" if is_prem else "作用单位）"))}
{table([[p(F[k][e]) for e in ep_keys]], ep_head, f"表 {i}b　几段行情里的收益")}
{table(corr_rows(k), ["", *[CN[o] for o in others]], f"表 {i}e　和其他模块的相关（日收益）", "压力日＝VIX 收盘高于 25 或标普离一年高点跌超 10%。")}
{ov}{turn}{role}"""
        )
    # limits
    i = len(order) + 1
    lspecs = {
        "LIMITS|recorded": BookSpec(
            "M-050 里的仓位上限（底仓，分数前单只 25%）",
            "加上限减不加，底仓的单位",
            "#555555",
            main=True,
            differs="规则",
        ),
        "LIMITS|candidate": BookSpec(
            "M-051 里的仓位上限（候选，分数后单只 25%、总仓位 1.5 倍）",
            "加上限减不加，候选的单位",
            "#d62728",
            main=True,
            differs="规则",
        ),
    }
    lch = chart(
        {k: st[k] for k in lspecs},
        lspecs,
        "仓位上限单独看：加上限减不加，每本账自己的单位（不是 10% 波动）；规则没有自己的持仓",
        f"图 {i}",
        same_vol="not-a-contest",
        not_a_contest="两条线各是一本账里“加上限减不加”的差额，单位不同，不是谁赢谁输",
    )
    lrows = [
        [
            "已记录底仓",
            p(bind["recorded"]["etf_cap_share"], 0, False),
            "—",
            n(bind["recorded"]["gross_before_score"]),
            n(bind["recorded"]["gross_after_score"]),
            p(ra["A3 + 25% cap before the score"]["mean"], 2),
            p(O["LIMITS|recorded"]["falls_sum"], 2),
        ],
        [
            "G137 候选",
            p(bind["candidate"]["etf_cap_share"], 0, False),
            p(bind["candidate"]["gross_cap_share"], 0, False),
            n(bind["candidate"]["gross_before_score"]),
            n(bind["candidate"]["gross_after_score"]),
            p(ca["A3 + 25% per ETF and 1.5x gross after the score"]["mean"], 2),
            p(O["LIMITS|candidate"]["falls_sum"], 2),
        ],
    ]
    sections.append(
        f"""<h2 id="mLIMITS">{i}. 仓位上限</h2>
<p class="what"><b>是什么。</b>单只 ETF 不超过资本的 25%，整本账不超过 1.5 倍；超出的部分放回现金。它不是收益来源，是主人的风险上限：底仓在趋势分之前就截（几乎每个月都有一只碰到 25%，但截掉的很少，每年 {p(ra['A3 + 25% cap before the score']['mean'], 2)}），候选在趋势分之后截（{p(bind['candidate']['gross_cap_share'], 0, False)} 的月份碰到 1.5 倍，每年 {p(ca['A3 + 25% per ETF and 1.5x gross after the score']['mean'], 2)}）。它在放大后的账本里最要紧：候选放大 3.66 倍后，趋势分前平均总仓位 {n(bind['candidate']['gross_before_score'])} 倍。</p>
{lch}
{table(lrows, ["账本", "碰到单只 25% 的月份", "碰到总仓位 1.5 倍的月份", "分数前平均总仓位", "分数后平均总仓位", "每年贡献（G142）", "四段下跌合计"], f"表 {i}a　多常起作用、花多少")}
"""
    )
    v = F["VOLT"]
    sections.append(
        f"""<h2 id="mVOLT">{i + 1}. 波动率择时（权重为 0，只作说明）</h2>
<p class="what">每个溢价按“1÷过去 252 天波动”相对它训练期平均的倍数加减仓（波动高时少持）。文献说这能提高单位风险的收益，但训练期这个版本夏普 {n(v['sharpe'])}、每年 {p(v['excess'], 2)}，两本账都没有用它（G141、G142）。它作为单独模块留着，权重为 0，等阶梯里需要时再看。</p>"""
    )

    # ------------------------------------------------------------------------------------------------ summary table
    role_line = {
        "EQ": "收股票风险溢价，扛衰退和崩盘",
        "DURATION": "收期限溢价，股灾时避险",
        "CREDIT": "收违约和流动性溢价，和股票一起跌",
        "COMMOD": "本该收展期溢价，训练期亏钱",
        "GOLD": "对冲实际利率和美元，和股票几乎无关",
        "TREND": "保险：跌势里先让开，均值约为零",
        "STRESS": "信用的保险，只在 VIX 曲线倒挂时起作用",
        "DD": "主人的回撤线，训练期花钱",
    }
    summ = []
    for k in order:
        x = F[k]
        rr = (
            (
                p(rec[k]["capital_mean"], 0, False)
                + " / "
                + p(rec[k]["risk_share"], 0, False)
            )
            if k in rec
            else {"TREND": "用", "STRESS": "不用", "DD": "有，没触发"}[k]
        )
        cc = (
            (
                p(cand[k]["capital_mean"], 0, False)
                + " / "
                + p(cand[k]["risk_share"], 0, False)
            )
            if k in cand
            else {"TREND": "用", "STRESS": "用", "DD": "有"}[k]
        )
        summ.append(
            [
                f'<a href="#m{k}">{CN[k]}</a>',
                role_line[k],
                n(x["sharpe"]),
                p(x["excess"]),
                p(x["max_dd"]),
                p(x["2008"]),
                n(cor["all"][k]["EQ"]) if k != "EQ" else "—",
                rr,
                cc,
            ]
        )
    summ.append(
        [
            f'<a href="#mLIMITS">{CN["LIMITS"]}</a>',
            "主人的风险上限，不是收益来源",
            "—",
            f"{p(ra['A3 + 25% cap before the score']['mean'], 2)} / {p(ca['A3 + 25% per ETF and 1.5x gross after the score']['mean'], 2)}",
            "—",
            "—",
            "—",
            "分数前截",
            "分数后截",
        ]
    )
    summ.append(
        [
            f'<a href="#mVOLT">{CN["VOLT"]}</a>',
            "权重为 0，只作说明",
            n(v["sharpe"]),
            p(v["excess"]),
            p(v["max_dd"]),
            p(v["2008"]),
            "—",
            "不用",
            "不用",
        ]
    )

    prov = [
        [
            "波动率择时的日收益（G141）；G141 的组内权重和趋势分",
            "重读 G141 保存的结果",
            "2026-12-16",
            "2021-12-31",
        ],
        ["两本账的日收益、R0 归因（限额、压力切换、回撤规则的贡献）", "重读 G142 保存的结果", "2026-12-16", "2021-12-31"],
        [
            "五个溢价模块（和国债、TIP 两半）按事前波动调到 10% 的日收益；趋势只留择时部分；压力切换和回撤规则作用在这些事前模块上",
            "新跑，训练期，沙盒（DX136）",
            "2026-12-16",
            "2021-12-31",
        ],
        [
            "全期固定倍数的模块（表 na 第二行，只为比较）",
            "重读 G141（倍数用整个训练期的波动，含期内后见）",
            "2026-12-16",
            "2021-12-31",
        ],
        [
            "特征、相关、换手、规则起作用的频率、两本账按模块的资本/收益/风险占比、两组毛收益对比",
            "新算（描述），训练期",
            "2026-12-16",
            "2021-12-31",
        ],
        ["阶梯 R1-R5", "设计，没有运行", "2026-12-16", "—"],
    ]
    toc = " ".join(f'<a href="#m{k}">{CN[k]}</a>' for k in [*order, "LIMITS", "VOLT"])
    body = f"""
<h1>模块画像：现在的优化器是什么，每个模块是什么（只用训练期 2006-08 到 2021-12）</h1>
<!-- 主管的读法 goes here (lead) -->
<div class="warn">回测，不是持仓，不是投资建议。只读到 2021-12-31。纯描述：没有试验、没有拟合、没有新的配置规则。研究员 G143，2026-12-16。</div>
<p class="note">假设：扣成本，IBKR Tiered（按10万美元）＋每边 5bp 滑点；月末收盘决定、次日开盘成交；目标权重持有到下个月末；两本账的杠杆按现金＋1.5% 付利息；单个模块单独看时只按现金利率付（同 G141）。单个模块每个月末按过去 63 天波动调到每年 10%（事前，只用当时以前的数据），所以它占的资本随风险变；G141 用整个训练期的波动定一个固定倍数，那样每个模块的总仓位是一条直线，而且用到了期内后见，本页只把它留作比较。收益都是超过现金的部分。注明“毛收益”的数字不扣成本。</p>
{table(prov, ["数字从哪来", "种类", "做于", "数据到"], "表 A　数字的来源")}
<p class="cap">表 B　一张表看完每个模块</p>
{table(summ, ["模块", "这块是干什么的", "夏普", "每年超额", "最深回撤", "2008", "和股票相关", "底仓：平均资本 / 平均风险", "候选：平均资本 / 平均风险"], "", "溢价模块每个月末按过去 63 天波动调到 10%（事前）；规则模块是“加上减不加”。资本＝平均占资本（其余是现金），风险＝占整本账风险的比例（毛收益算）。")}
<p class="toc">跳到：<a href="#s0">0. 现在的优化器</a> {toc}</p>

<h2 id="s0">0. 现在的优化器是什么</h2>
<p><b>先说结论。</b>现在两本账都没有“优化器”在挑模块：钱怎么分，是几条固定规则一步步决定的，没有任何一步看过去的收益。G142 的 R0 也不是新的优化器，它只是把这些旧规则按模块重新写一遍，所以能把两本账重建到 R² 0.99 和 0.98。主人的问题是对的：这些规则有的有证据（风险平价、趋势分、VIX 线），有的只是论证或者花钱（3.66 倍、回撤规则），见 0.3。</p>
<h3>0.1 已记录底仓的规则（按执行顺序）</h3>
<ol>
<li><b>组内按波动倒数。</b>$u_{{i,t}} = \\dfrac{{1/\\hat\\sigma_{{i,t}}}}{{\\sum_{{j\\in s}} 1/\\hat\\sigma_{{j,t}}}}$，$\\hat\\sigma$ 是过去 63 天的日波动。五组：股票 5 只、国债 3 只、TIP、信用 3 只、商品 6 只（黄金白银和原油、铜、农产品、综合商品在同一组）。</li>
<li><b>组间等风险（风险平价）。</b>五组的金额 $N_s$ 让每组对整本账的风险贡献相等：$N_s(\\Sigma N)_s = \\tfrac{{1}}{{5}}N^\\top\\Sigma N$，$\\Sigma$ 是过去 252 天、Ledoit-Wolf 收缩的协方差。结果：波动小的国债拿最多的钱，训练期平均国债约 {p(r0['recorded']['notional_mean']['TERM'], 0, False)} 的资本、股票只有 {p(r0['recorded']['notional_mean']['EQ'], 0, False)}。</li>
<li><b>放大并设上限。</b>整本账乘 $k_t = \\min(0.10/\\hat\\sigma_{{\\text{{账}}}},\\ 1.5/\\text{{总仓位}})$；单只 ETF 超过 25% 的部分放回现金。趋势分之前平均总仓位 {n(bind['recorded']['gross_before_score'])} 倍。</li>
<li><b>趋势分乘每只 ETF。</b>$w_{{i,t}} = g_{{i,t}}\\,x_{{i,t}}$，$g_{{i,t}} = \\tfrac{{1}}{{2}}\\,\\mathrm{{clip}}(z_{{i,t}}, 0, 2)$，$z$ 是四个速度的均线交叉（8/16/32/64 天）和五个回看期的突破（20 到 320 天）的平均预测。减掉的放现金。平均分数 {n(O['TREND']['score_mean'])}，所以趋势分之后平均总仓位只剩 {n(bind['recorded']['gross_after_score'])} 倍：<b>这本账平均一半是现金</b>。</li>
<li><b>回撤分级。</b>净值从高点跌 10% 减半、跌 20% 清仓；回到 −5% 以上先空仓 21 天、再试探 21 天。训练期从没触发。</li>
</ol>
<h3>0.2 G137 候选的规则（按执行顺序）</h3>
<ol>
<li><b>组内按波动倒数</b>，同上。</li>
<li><b>股票以外</b>：用底仓的组间等风险，但不设趋势分前的上限（股票那组拿出去）。</li>
<li><b>股票</b>：$0.2427\\,u^{{EQ}}_t \\times f_t$。0.2427 让股票在趋势分之后平均占 10% 资本；$f_t \\le 1$ 把股票的风险占比压到 40% 以下（训练期平均 $f$ = {n(sfac)}）。</li>
<li><b>整体乘常数</b> $K = {K:.2f}$：让整本账在整个训练期的波动是 10%（这是在训练期上定的数）。趋势分之前平均总仓位 {n(bind['candidate']['gross_before_score'])} 倍。</li>
<li><b>趋势分乘每只 ETF</b>（包括股票），同上；之后平均 {n(bind['candidate']['gross_after_score'])} 倍。</li>
<li><b>限额在趋势分之后</b>：单只不超 25%、整本账不超 1.5 倍，超出放现金（{p(bind['candidate']['etf_cap_share'], 0, False)} 的月份有 ETF 碰到 25%，{p(bind['candidate']['gross_cap_share'], 0, False)} 的月份碰到 1.5 倍）。</li>
<li><b>VIX 线</b>：VIX÷三个月 VIX 第一次到 1.10（十天内曾到 1）时，把剩下的信用债换成 IEF，持有 20 天；{O['STRESS']['on_days']} 个交易日起作用。</li>
<li><b>回撤分级</b>，同上。</li>
</ol>
{notation_table(NOTATION, delim=("$", "$"))}
<h3>0.3 两本账的钱随时间在模块之间怎么挪</h3>
{sec0_charts[0]}
{sec0_charts[1]}
<p><b>同样波动下：</b>原样看标普涨得最多，那是因为它波动大。调到同样 10% 波动后，60/40 最好（1 元变 3.01 元，标普 2.25 元）；底仓是 2.32 元，候选是 2.54 元。下面每个模块的图也是这样：没有一个模块单独赢过 60/40。</p>
{table(share_rows, ["模块", "底仓：平均占资本", "底仓：平均占风险", "候选：平均占资本", "候选：平均占风险"], "表 0.1　每个模块平均占多少资本、多少风险", "资本＝月末目标仓位的平均；风险＝模块日贡献和整本账日收益的协方差÷整本账方差（毛收益）。底仓风险的 45% 在久期，股票只占 14%；候选把股票推到平均 46%。这些都是整个训练期的平均，每个月不同：股票在底仓里从 0 到 19%，在候选里从 0 到 79%（见每个模块的“在两本账里的份额随时间”）。")}
<h3>0.4 有没有道理：每条规则的理由和训练期证据</h3>
{table(reason_rows, ["规则", "经济理由", "训练期证据", "是显示了还是只是论证"], "表 0.2　规则的理由和证据")}
<h3>0.5 下一步可能换掉的规则：阶梯 R1-R5（都没有运行）</h3>
{table(ladder, ["级", "比今天的规则改了什么", "公式", "从数据估计的参数", "直觉", "状态"], "表 0.3　阶梯（G140、G142 计划第 5 节）", "R0 是今天的规则本身，已通过（G142）。每级一次试验；只有比下一级的配对夏普高出 2 个标准误、且最大回撤和卡玛不更差才升级。")}
{''.join(sections)}
<p class="note">代码：profile.py（新算的部分）、build_page.py（本页，只读保存的结果）。每次运行记在 sandbox_log.jsonl。</p>
"""
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>模块画像与现在的优化器（训练期）</title>
{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script>
<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script>
<style>
body{{font-family:"PingFang SC","Microsoft YaHei",sans-serif;max-width:1180px;margin:0 auto;padding:14px;color:#222;line-height:1.6}}
h1{{font-size:22px;margin:8px 0}}h2{{font-size:18px;border-bottom:2px solid #ddd;padding-bottom:4px;margin-top:34px}}h3{{font-size:15px;margin-top:20px}}
table{{border-collapse:collapse;font-size:12.5px;margin:6px 0}}td,th{{border:1px solid #ddd;padding:4px 6px;vertical-align:top}}
th{{background:#f4f4f4}}.tw{{overflow-x:auto}}.cap{{font-weight:bold;margin-top:16px}}.note{{font-size:12px;color:#666}}
.warn{{background:#fff6e5;border:1px solid #f0c36d;padding:8px 12px;border-radius:6px}}.what{{background:#f7f9fc;border:1px solid #cdd8ea;padding:8px 12px;border-radius:6px}}
.toc a{{margin-right:10px}}
</style></head><body>{body}</body></html>"""
    (HERE / "modules.html").write_text(page, encoding="utf-8")
    print("modules.html", round(len(page.encode()) / 1024), "KB")


if __name__ == "__main__":
    main()
