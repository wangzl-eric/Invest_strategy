# 2026-12-16: created by researcher session spare-4 (lead goal G144). Builds the owner page from saved outputs only.
"""2026-12-16_IDEA-096_底仓拆独立模块_回测.html: rungs R1, R2, R4 of IDEA-096's ladder, method first, in Chinese. Refits nothing.

    PYTHONPATH=. python <this folder>/build_page.py
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
FAM = ["EQ", "DURATION", "CREDIT", "COMMOD", "GOLD"]
CN = {"EQ": "股票", "DURATION": "久期", "CREDIT": "信用债", "COMMOD": "商品期货", "GOLD": "黄金白银"}
SLEEVE = {
    "EQ": "equity",
    "DURATION": "rates",
    "CREDIT": "credit",
    "COMMOD": "commodity",
    "GOLD": "other",
}
#: how each rung splits the money, in words; the formula is folded under the table
PLAIN = {
    "R0": "五组各冒一样多的风险，单只最多 25%，总仓位最多 1.5 倍，再乘趋势分",
    "R1": "每块按过去一年的波动反过来分",
    "R2": "再看五块之间的相关，让每块冒的风险一样多",
    "R3": "在 R2 上，过去夏普高的多拿一成",
    "R4": "在 R2 上，离最高点越远仓位越小，跌 10% 时空仓",
    "R5": "在 R2 上，按市场状态给每块加减仓，状态规则每年重选",
}
STATES = {
    # Which day: vol_spike by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)
    "EQ": ("equity_drawdown", "vol_spike"),
    "DURATION": ("rates_rising", "stock_bond_corr_positive"),
    "CREDIT": ("equity_drawdown", "vol_spike"),
    "COMMOD": ("equity_drawdown", "bear_rebound"),
    "GOLD": ("rates_rising", "stock_bond_corr_positive"),
}
STATES_CN = {
    "equity_drawdown": "股票回撤",
    "vol_spike": "波动跳升",
    "rates_rising": "利率上行",
    "stock_bond_corr_positive": "股债同向",
    "bear_rebound": "熊市反弹",
}
RUNG = {
    "R0": "R0 旧底仓的写法（参照）",
    "R1": "R1 五族按波动倒数",
    "R2": "R2 五族等风险贡献",
    "R3": "R3 等风险贡献按收缩夏普倾斜",
    "R4": "R4 等风险贡献加连续回撤底线",
    "R5": "R5 等风险贡献加按状态择时",
    "60/40": "60/40 股债",
}


def p(x, d=1, sign=True):
    if x is None:
        return "—"
    return f"{100 * x:+.{d}f}%" if sign else f"{100 * x:.{d}f}%"


def n(x, d=2):
    return "—" if x is None else f"{x:.{d}f}"


def table(rows, head, label, note=""):
    th = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    nt = f'<p class="note">{note}</p>' if note else ""
    return f'<p class="cap">{label}</p><div class="tw"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>{nt}'


#: every symbol of the page: how to read it, what it means, a real number
NOTATION = [
    (
        "w_j",
        "w 下标 j",
        "第 j 族（股票、久期、信用债、商品、黄金白银）拿多少",
        "比例，五族加起来是 1",
        "R1 里 2020 年久期 0.20",
    ),
    ("w^{(2)}_j", "w 上标 2", "R2 给第 j 族的权重，R3 从它出发", "比例", "2020 年久期 0.24"),
    (
        "\\hat\\sigma_j",
        "西格玛帽 下标 j",
        "第 j 族过去 252 天的波动",
        "年化 %",
        "波动大的少拿：信用债平均 0.19，黄金白银 0.21",
    ),
    ("\\hat\\Sigma", "西格玛帽（大写）", "五族一起涨跌的表（协方差），往“相关都一样”收缩", "无", "五族就是 5 × 5 的表"),
    (
        "\\widehat{SR}_j",
        "SR 帽 下标 j",
        "第 j 族到上一年底为止的夏普；上面一横是五族平均",
        "无",
        "R3 只听一成，和 R2 每日相关约 1.000",
    ),
    (
        "m_t",
        "m 下标 t",
        "R4 每天的仓位系数：在高点是 1，跌 10% 是 0",
        "0 到 1",
        "跌 1% 时 (0.99 − 0.9) ÷ 0.099 = 0.91；平均 0.81",
    ),
    ("W_t", "W 下标 t", "账户现在的净值", "元", "上一行里 0.99"),
    ("M_t", "M 下标 t", "净值的历史高点", "元", "上一行里 1"),
    (
        "g_j(z_t;\\theta_j)",
        "g 下标 j",
        "R5 按市场状态给第 j 族加减仓的系数；z 是当天的市场状态",
        "0 到 2 倍",
        "信用债平均 0.93",
    ),
    (
        "\\theta_{j1}",
        "西塔 下标 j1",
        "遇到第一个状态时加减几成；j2 是第二个状态",
        "−0.5、0 或 0.5",
        "信用债每年都选 −0.5 / −0.5",
    ),
    ("d_{a(j)}", "d 下标 a(j)", "第 j 族的第一个市场状态出现没有；b(j) 是第二个", "1 或 0", "信用债看股票回撤和波动跳升"),
    ("\\rho", "柔", "两本账每日收益的相关", "−1 到 1", "R1 对 R0：0.891"),
    ("T", "T", "测试期有几年", "年", "12；R1 对 R0 的标准误是 0.135"),
    (
        "\\hat\\sigma^{\\text{IV}}_{j,t}",
        "西格玛帽 上标 IV",
        "用期权价格（VIX）推出来的波动；IV 是隐含波动的缩写",
        "年化 %",
        "提议，没有运行",
    ),
    (
        "\\hat\\sigma^{63}_{j,t}",
        "西格玛帽 上标 63",
        "过去 63 天的波动",
        "年化 %",
        "信用债很平静时，仓位曾放大到 4.2 倍（2018 年 8 月）",
    ),
    ("k_{j,t}", "k 下标 j、t", "这一族放大几倍：10% 除以两种波动里大的那个", "倍", "提议，没有运行"),
    ("\\beta_j", "贝塔 下标 j", "把 VIX 换成这一族波动的比例", "倍", "提议，没有运行"),
    ("\\kappa", "卡帕", "VIX 比三个月 VIX 高时，再多加几分", "无", "事先定为 1"),
    (
        "\\text{VIX3M}_t",
        "三个月 VIX",
        "三个月期权推出来的波动；VIX 是一个月的",
        "点",
        "VIX 比它高 10% 时，信用债换成国债",
    ),
    (
        "\\mathrm{clip}(z,0,2)",
        "clip",
        "截住：低于下限算下限，高于上限算上限",
        "无",
        "z = 2.6 算 2，z = −1 算 0",
    ),
]


#: the rows of NOTATION that only the proposed rung of section 8 uses
IV_FROM = next(i for i, x in enumerate(NOTATION) if "text{IV}" in x[0])
IV_TO = next(i for i, x in enumerate(NOTATION) if "clip" in x[0])


def main() -> None:
    r = json.loads((RES / "ladder.json").read_text())
    d = pd.read_csv(RES / "ladder_daily.csv.gz", index_col=0, parse_dates=True)
    cap = pd.read_csv(
        RES / "capital_by_family.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    S, P, PL, C, E = (
        r["stats"],
        r["promotion"],
        r["placebo_R4"],
        r["credit"],
        r["episodes"],
    )
    PL5, T5, TH5 = r["placebo_R5"], r["timing_R5"], r["theta_R5"]
    th_rows = []
    for k in FAM:
        vals = [tuple(TH5[y][k]) for y in sorted(TH5)]
        th_rows.append(
            [
                CN[k],
                "、".join(STATES_CN[s] for s in STATES[k]),
                "；".join(f"{a:+.1f}/{b:+.1f}" for a, b in vals),
                p(T5[k]["share_not_1"], 0, False),
                n(T5[k]["mean"]),
            ]
        )
    FW, CB, FL, GB = (
        r["family_weights"],
        r["capital_by_family"],
        r["floor"],
        r["gross_binds"],
    )
    chosen = r["chosen"]
    # the credit module's own size at the month-ends the text names (saved by the module study), and its usual size
    prof = HERE.parent / "2026-12-16_module-profiles/results"
    mh = pd.read_csv(
        prof / "module_holdings.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    up = mh.loc["CREDIT"].sum(axis=1)
    if up.idxmax().strftime("%Y-%m") != "2018-08":
        raise SystemExit("the credit module was not largest in August 2018")
    up.index = up.index.strftime("%Y-%m")
    usual = json.loads((prof / "profile.json").read_text())["multiplier"]["CREDIT"]
    pr = {(x["upper"], x["lower"]): x for x in P}

    specs = {
        "R0": BookSpec(
            f"M-050 {RUNG['R0']}",
            "旧底仓的规则按模块重写，不加 VIX 线",
            "#000000",
            dash="dot",
            holds="18 只 ETF",
            differs="参照",
        ),
        "R1": BookSpec(
            f"M-070 {RUNG['R1']}",
            "五族各按过去 252 天波动倒数分钱，每年初定一次",
            "#2f6fd0",
            main=chosen == "R1",
            holds="18 只 ETF",
            differs="配置规则",
        ),
        "R2": BookSpec(
            f"M-071 {RUNG['R2']}",
            "五族等风险贡献（收缩到常数相关的协方差），每年初定一次",
            "#2a9d8f",
            main=chosen == "R2",
            holds="18 只 ETF",
            differs="配置规则",
        ),
        "R4": BookSpec(
            f"M-073 {RUNG['R4']}",
            "R2 加连续回撤底线（离高点 −10% 时仓位为 0），代替阶梯回撤规则",
            "#d62728",
            main=chosen == "R4",
            holds="18 只 ETF",
            differs="配置规则＋回撤底线",
        ),
        "R3": BookSpec(
            f"M-072 {RUNG['R3']}",
            "R2 的权重按各族过去（扩展窗口）的夏普倾斜一成（九成收缩回 R2）",
            "#8e6bbf",
            main=chosen == "R3",
            holds="18 只 ETF",
            differs="配置规则",
        ),
        "R5": BookSpec(
            f"M-074 {RUNG['R5']}",
            "R2 的权重乘按两个市场状态择时的系数（每族 2 个参数，每年用以前的数据选）",
            "#ff7f0e",
            main=chosen == "R5",
            holds="18 只 ETF",
            differs="配置规则＋择时",
        ),
        "60/40": BookSpec(
            f"M-001 {RUNG['60/40']}",
            "SPY 60%、IEF 40%，月末再平衡",
            "#8c8c8c",
            dash="dash",
            holds="SPY、IEF",
            differs="参照",
        ),
    }
    for s in specs.values():
        s.excess = True  # returns above cash already
    hold = cap.loc[chosen][FAM] * 100.0
    chart = book_chart(
        d[["R0", "R1", "R2", "R3", "R4", "R5", "60/40"]],
        specs,
        holdings=hold,
        holdings_book=chosen,
        labels={k: CN[k] for k in FAM},
        sleeves=SLEEVE,
        element_id="lad",
        fig_label="图 1",
        table_label="图 1 附表",
        include_style=True,
        caption=f"测试年 2010-2021，超过现金的收益，每日；下方是选中的 {RUNG[chosen]} 按模块汇总的持仓（% 资本，月末目标，趋势分之后、VIX 线之前）",
    )

    stat_rows = [
        [
            RUNG[k],
            n(S[k]["sharpe"]),
            p(S[k]["excess"]),
            p(S[k]["vol"], 1, False),
            p(S[k]["max_dd"]),
            n(S[k]["calmar"]),
        ]
        for k in ("R0", "R1", "R2", "R3", "R4", "R5", "60/40")
    ]
    stat_rows.insert(
        1,
        [
            "R0 候选（参照）",
            n(S["R0 candidate"]["sharpe"]),
            p(S["R0 candidate"]["excess"]),
            p(S["R0 candidate"]["vol"], 1, False),
            p(S["R0 candidate"]["max_dd"]),
            n(S["R0 candidate"]["calmar"]),
        ],
    )
    prom_rows = []
    for x in P:
        prom_rows.append(
            [
                f"{x['upper']} 对 {x['lower']}",
                f"{x['gain']:+.3f}",
                n(x["rho"], 3),
                n(x["se"], 3),
                n(x["gain_in_se"], 1),
                "是" if x["dd_ok"] else "否",
                "是" if x["calmar_ok"] else "否",
                "<b>升级</b>" if x["pass"] else "不升级",
            ]
        )
    fw_rows = []
    for rung in ("R1", "R2", "R3", "R5"):
        for k in FAM:
            ys = FW[rung]
            vals = [ys[str(y)][k] for y in range(2010, 2022)]
            fw_rows.append(
                [
                    rung,
                    CN[k],
                    f"{min(vals):.2f}",
                    f"{sum(vals) / len(vals):.2f}",
                    f"{max(vals):.2f}",
                    f"{ys['2020'][k]:.2f}",
                ]
            )
    cb_rows = [
        [RUNG[rg]]
        + [
            f"{100 * CB[rg][k]['mean']:.0f}%（{100 * CB[rg][k]['max']:.0f}%）"
            for k in FAM
        ]
        for rg in ("R1", "R2", "R3", "R4", "R5")
    ]
    cr_rows = [
        [
            RUNG[rg],
            f"{C[rg]['weight_min']:.2f} 到 {C[rg]['weight_max']:.2f}",
            p(C[rg]["capital_mean"], 0, False),
            p(C[rg]["capital_feb2020"], 0, False),
            p(C[rg]["return_2020_03"], 1),
            p(C[rg]["return_a_year"], 2),
        ]
        for rg in ("R1", "R2", "R3", "R5")
    ]
    ep_keys = list(E.keys())
    ep_rows = [
        [RUNG[k]] + [p(E[e].get(k), 1) for e in ep_keys]
        for k in ("R0", "R1", "R2", "R3", "R4", "R5", "60/40")
    ]
    method_rows = [
        [
            "R0（参照）",
            "旧底仓的规则：五组等风险（旧的五组，黄金在商品里），放大后单只 25%、总仓位 1.5 倍，趋势分，回撤分级",
            "—",
            "参照：拼得像不像已经达标，不算一级",
        ],
        [
            "R1",
            "$w_j \\propto 1/\\hat\\sigma_j$，$\\hat\\sigma_j$ 是过去 252 天的波动",
            "5 个波动",
            "最简单：波动大的少拿，不看相关",
        ],
        [
            "R2",
            "$w_j(\\hat\\Sigma w)_j = \\tfrac{1}{5}\\,w^\\top\\hat\\Sigma w$，$\\hat\\Sigma$ 收缩到常数相关（Ledoit-Wolf 2003）",
            "5 个波动＋10 个相关",
            "相关高的两族合起来少拿一点",
        ],
        [
            "R3",
            "$w_j = w^{(2)}_j\\,[1 + 0.1(\\widehat{SR}_j-\\overline{SR})]$，$\\widehat{SR}_j$ 用到上一年底为止的全部数据（扩展窗口）",
            "5 个夏普",
            "过去更好的族多拿一点，但只听一成：训练期久期的高夏普来自利率一路下行",
        ],
        [
            "R4",
            "R2 的权重，每天乘 $m_t=\\mathrm{clip}\\big(\\tfrac{W_t-0.9M_t}{0.1\\,W_t},0,1\\big)$，$W$ 是净值、$M$ 是历史高点；代替阶梯回撤规则",
            "0（0.9 事先定）",
            "离高点跌 1% 就减一成，跌到 −10% 全部现金",
        ],
        [
            "R5",
            "R2 的权重乘 $g_j=\\mathrm{clip}(1+\\theta_{j1}d_{a(j)}+\\theta_{j2}d_{b(j)},0,2)$，$d$ 是月末的 1/0 市场状态（股票回撤、波动跳升、利率上行、股债同向、熊市反弹，每族两个），$\\theta$ 每年用以前的数据从 {−0.5, 0, 0.5} 里选",
            "10（每族 2 个）",
            "在对这一族不利的状态里少拿、有利的状态里多拿；最容易拟合噪声：训练期只有八次独立的压力",
        ],
    ]
    common = [
        [
            "五个模块",
            "每个月末按过去 63 天波动调到 10%；久期是国债和 TIP 各一半风险",
            "旧的五组：股票、国债、TIP、信用、商品（含黄金），没有单独调波动",
        ],
        ["五族之间", "R1 到 R5 的规则，每年最后一个交易日用过去 252 天定一次，全年不变", "每个月末用过去 252 天做风险平价"],
        ["放大", "整本账按过去 63 天波动调到 10%", "底仓同（作为上限）；候选乘常数 3.66（训练期定的）"],
        ["上限", "总仓位 1.5 倍，超出的放现金", "底仓再加单只 25%；候选把两个上限放在趋势分之后"],
        [
            "趋势分、VIX 线",
            "每只 ETF 乘趋势分；<b>VIX 线在每一级都开着</b>：VIX÷三个月 VIX 到 1.10 时信用换 IEF 20 天",
            "底仓没有 VIX 线，候选有",
        ],
        ["回撤规则", "R1、R2、R3、R5：阶梯（−10% 减半、−20% 清仓）；R4：连续底线", "阶梯"],
    ]
    could_not = [
        "R3 和 R5 是你后来要求加跑的。R1、R2、R4 的结果已知之后才写下它们的设定（写在运行之前）；只写计划没说的部分，没有看着结果改。",
        "R5 的择时函数计划只写了 $g_j(z_t;\\theta_j)$ 和“每族 2 到 3 个参数”；运行前定为每族两个状态的线性加减（截在 0 到 2），网格 {−0.5, 0, 0.5}，按各族自己的月度夏普选。R5 和随机打乱的比较用一条简化算法（月末权重乘 ETF 超额收益，不含回撤规则和 VIX 线），真实的和随机的用同一条。",
        f"“每级都调到 10%”做不到：放大后总仓位几乎总超过 1.5 倍上限（R1 {p(GB['R1'], 0, False)}、R2 {p(GB['R2'], 0, False)} 的月份碰到），再乘趋势分，实际波动只有 {p(S['R1']['vol'], 1, False)} 到 {p(S['R4']['vol'], 1, False)}。各级碰上限的频率差不多，所以水平仍可比；但它们都不是 10% 的账。",
        "计划里的“∝”没有说明在高点放多少仓；运行前定为高点满仓、−10% 空仓。底线的每日调仓按 0.06% 近似扣成本，没有走回测引擎。",
        "单只 ETF 25% 的上限没有用（只定了 1.5 倍总仓位）。",
        "2008 年不在测试年里（2008 的权重用 2007 年的数据定），单独从 2008-01 跑了一遍，只用于表 6 的 2008 一栏。",
    ]
    r1v = [v for y, w in FW["R1"].items() if int(y) >= 2010 for v in w.values()]
    r1min, r1max = min(r1v), max(r1v)
    # every way of splitting that was run (R4 takes R2's weights)
    allv = [
        v
        for f in FW.values()
        for y, w in f.items()
        if int(y) >= 2010
        for v in w.values()
    ]
    rung_sharpe = [S[k]["sharpe"] for k in ("R1", "R2", "R3", "R4", "R5")]
    rung_vol = [S[k]["vol"] for k in ("R1", "R2", "R3", "R4", "R5")]
    g = lambda u, lo: pr[(u, lo)]  # noqa: E731
    conclusion = (
        "<b>没有。五种分钱办法都没明显好过最简单的那种：每一块按自己波动的大小反过来分，波动大的少拿。</b>"
        "原因：总仓位最多 1.5 倍，这条上限几乎月月碰到"
        f"（最简单的那种 {p(GB['R1'], 0, False)} 的月份碰到），分法怎么变，拼出来都差不多。"
        f"所以下面用最简单的 R1 当底子：测试年里夏普 {n(S['R1']['sharpe'])}，每年比现金多赚 {p(S['R1']['excess'])}，最深跌 {p(-S['R1']['max_dd'], 1, False)}；"
        f"比旧底仓的写法（R0）夏普只高 {g('R1', 'R0')['gain']:.3f}，分不出来。"
    )
    details = [
        f"四种更复杂的办法，每一种和前一种比：R2 {g('R2', 'R1')['gain']:+.3f}，R3 {g('R3', 'R2')['gain']:+.3f}，R4 {g('R4', 'R3')['gain']:+.3f}，R5 {g('R5', 'R4')['gain']:+.3f}（夏普的差）。都在碰巧的范围里，见表 4。",
        "R4 跌得浅一点，但它减仓的时机不比随机减仓好（第 4 节）。",
        f"R5 按市场状态加减仓，单独看有点意思：夏普多 {PL5['real_gain_fast_path']:.3f}，把日子打乱重来 200 次，没有一次这么好。但放进完整的账，只比 R2 多 {g('R5', 'R2')['gain']:.3f}，因为它学到的主要是“股票下跌、波动跳升时少拿信用债”，而每一级本来就开着的 VIX 开关已经在做这件事。",
        f"五块已经各自调到 10% 波动，所以怎么分都离平分不远（最简单的分法每块每年 {r1min:.2f} 到 {r1max:.2f}，五种分法合起来 {min(allv):.2f} 到 {max(allv):.2f}）。真正决定账本样子的是总仓位上限和趋势规则：钱多半在国债（平均占本金 {p(CB['R1']['DURATION']['mean'], 0, False)}），股票只有 {p(CB['R1']['EQ']['mean'], 0, False)}，整本账一年只有约 3% 的波动。",
        f"试了五次，要把运气扣掉再看：扣掉后，R1 的夏普真大于零的把握是 {n(r['dsr_chosen'])}，要到 0.95 才算数（这个数叫折算夏普，DSR）。",
    ]
    cautions = [
        "R3 的倾斜靠的是训练期的夏普，而 2006-2021 利率一路下行，久期的高夏普只属于这段时间；这里倾斜被收缩到一成，影响很小（R3 和 R2 每日相关接近 1）。",
        f"R5 是最容易拟合噪声的一级：{r['params_R5']} 个参数，训练期只有八次独立的压力。它和随机打乱比的结果（简化算法里多 {PL5['real_gain_fast_path']:.3f}，随机最好的 5% 从 {PL5['p95']:.3f} 起）要和它在完整账本里只有 {g('R5', 'R2')['gain']:+.3f} 的增益放在一起看。",
    ]
    prov = [
        [
            "R1 到 R5 测试年 2010-2021 的日收益和读数",
            "新跑，五次试验（沙盒）",
            "2026-12-16",
            "2021-12-31",
        ],
        ["2008 年那一栏", "同一规则从 2008-01 单独跑，测试年之外，描述", "2026-12-16", "2021-12-31"],
        ["五个模块（事前调波动）", "重读先前保存的结果", "2026-12-16", "2021-12-31"],
        ["R0（底仓和候选的重建）", "重读先前保存的结果", "2026-12-16", "2021-12-31"],
    ]
    prom_note = "标准误是“碰巧能差多少”：$\\approx\\sqrt{2(1-\\rho)/T}$，$T$ = 12 年。R1 对 R0 只作参考（R0 是检查，不是一级）。每一级先和它的下一级比（R2 对 R1、R3 对 R2、R4 对 R3、R5 对 R4），再和已选中的那一级比；R4、R5 对 R2 是看它们各自加的那一条规则。"
    body = f"""
<h1>五块积木怎么分钱最好？试了五种办法，最简单的就够了（IDEA-096）</h1>
<!-- 主管的读法 goes here (lead) -->
<div class="warn">这是用过去行情算的，不是持仓。2026-12-16 做的，测试年是 2010 到 2021 年。</div>
<h2>结论</h2>
<p class="what">{conclusion}</p>
<ul>{''.join(f'<li>{x}</li>' for x in details)}</ul>
<h2>1. 怎么做的</h2>
<p>五级都用同样的五个模块（股票、国债、信用债、商品、黄金白银），同样的趋势规则、VIX 开关和总仓位上限，只换五块之间怎么分钱（R4 还换了回撤规则）。每年最后一个交易日，用过去一年的数据定下一年怎么分，从 2010 到 2021 走 12 年。成本按盈透的收费（10 万美元本金）加每边 0.05% 的滑点；月末收盘决定，第二天开盘成交；借钱付现金利率加 1.5%。收益都是比现金多赚的部分。</p>
{table([[m[0], m[3], PLAIN[m[0][:2]]] for m in method_rows], ["级", "想法", "怎么分"], "表 1　每一级怎么分钱")}
{table(common, ["步骤", "阶梯的每一级", "今天的两本账"], "表 2　和今天两本账的规则比，改了什么")}
<details><summary>公式和符号（给想细看的人）</summary>
{table([[m[0], m[1], m[2]] for m in method_rows], ["级", "公式", "从数据估计的参数"], "公式")}
{notation_table(NOTATION[:IV_FROM] + NOTATION[IV_TO:], delim=("$", "$"))}
</details>
<h2>2. 走势和持仓</h2>
{chart}
<p><b>同样波动下：</b>原样看，60/40 比每一级都高出很多（1 元变 3.34 元，各级 1.14 到 1.22 元），有两个原因：它的波动是各级的三到四倍（{p(S['60/40']['vol'], 1, False)}，各级 {p(min(rung_vol), 1, False)} 到 {p(max(rung_vol), 1, False)}），每冒一份风险赚得也大约是两倍（夏普 {n(S['60/40']['sharpe'])}，各级 {n(min(rung_sharpe))} 到 {n(max(rung_sharpe))}）。都调到同样 10% 波动后，第一个原因就没有了，剩下的差距来自夏普：60/40 还是最好（3.61 元，各级 1.66 到 1.85 元）。</p>
{table(stat_rows, ["账本", "夏普", "每年超额", "波动", "最深回撤", "卡玛"], "表 3　测试年 2010-2021 的读数")}
<h2>3. 哪一级明显更好</h2>
<p>没有。要算更好，夏普差至少要有碰巧范围（标准误）的两倍，而且跌得不能更深。</p>
{table(prom_rows, ["比较", "夏普差", "每日相关 ρ", "标准误", "差÷标准误", "回撤不更差", "卡玛不更差", "结果"], "表 4　两两比较", prom_note)}
<p class="cap">两个提醒</p><ul>{''.join(f'<li>{x}</li>' for x in cautions)}</ul>
<h2>4. R4、R5 的时机是真本事吗</h2>
<p>办法：把仓位变化的日子随机打乱，看随机的能不能一样好。把 R4 每天的仓位系数 $m_t$ 按 63 天一块随机重排 200 次，乘到 R2 上，看夏普变多少。真实的 R4 比 R2 夏普 {PL['real_gain']:+.3f}；随机打乱的中位数 {PL['median']:+.3f}、最好的 5% 从 {PL['p95']:+.3f} 起；{p(PL['share_above_real'], 0, False)} 的随机结果比真实的还好。<b>真实的底线没有比随机减仓更好</b>：它减仓的时机没有信息，只付了成本。R4 平均仓位 {n(FL['mean_exposure'])}，{p(FL['share_below_1'], 0, False)} 的交易日不满仓，从没空仓。</p>
<h3>R5</h3>
<p>R5 有 <b>{r["params_R5"]} 个参数</b>（每族 2 个），每年重选。把五个市场状态一起按 63 天一块随机重排 200 次，每次重新选参数、重建账本，在同一条简化路径上和 R2 比。真实的 R5 比 R2 夏普 {PL5['real_gain_fast_path']:+.3f}；随机打乱的中位数 {PL5['median']:+.3f}、最好的 5% 从 {PL5['p95']:+.3f} 起；200 次里没有一次比真实的好。</p>
<p>它选出来的规则只有一部分稳：股票在波动跳升时年年减仓，信用债在两种状态里年年减仓；国债和黄金白银在 2017 年前后选法反了过来。每年的具体数字在出处里（表 7）。</p>
<h2>5. 上限、权重和资本</h2>
{table([[RUNG[k], p(GB[k], 0, False), p(S[k]['vol'], 1, False)] for k in ('R1', 'R2', 'R3', 'R4', 'R5')], ["级", "碰到 1.5 倍总仓位的月份", "实际波动"], "表 5a　总仓位上限多常起作用", "放大到 10% 需要的总仓位几乎总超过 1.5 倍：久期模块里 SHY 波动小、倍数大。上限之后再乘趋势分（平均约 0.36），所以实际波动只有 3% 左右。")}
{table(fw_rows, ["级", "族", "最小", "平均", "最大", "2020 年"], "表 5b　每年定下的五族权重（和为 1）")}
{table(cb_rows, ["级", *[CN[k] for k in FAM]], "表 5c　每族平均占资本（括号里是最多）", "按 VIX 开关换仓之前的目标仓位算。权重离平分不远，资本却差很多：每族的总仓位不同（久期模块是加杠杆的短债），而趋势分对商品和黄金砍得最多。")}
{table(cr_rows, ["级", "信用族权重（每年）", "平均占资本", "2020-02 月末占资本", "2020-03 信用会带来的收益", "信用每年贡献（毛）"], "表 5d　信用在每一级里：VIX 开关换仓之前", f"这张表四列都按 VIX 开关换仓之前的目标仓位算，不是账本真正拿的。没有这个开关，2020 年 3 月信用会让 R1 到 R3 少赚 2% 到 3%；R5 那时已经自己把信用减到 0。实际上开关在 2 月底就把信用换成了国债，一直到 4 月底，所以这笔亏损没有发生：R1 到 R3 那个月是 {p(E['2020-03']['R2'], 1)} 到 {p(E['2020-03']['R1'], 1)}（表 6）。单看信用模块，按波动调大小让它在 2018 年 8 月放大到 {n(up['2018-08'], 1)} 倍，2020 年 2 月底是 {n(up['2020-02'], 1)} 倍；在阶梯里还有 1.5 倍总仓位上限和趋势分挡着。")}
<h2>6. 几段行情</h2>
{table(ep_rows, ["账本", *ep_keys], "表 6　几段行情里的收益（超过现金）", "2008 一栏是从 2008-01 单独跑的同一规则（权重用 2007 年定），不在测试年里；R0 和 60/40 是同期的实际值。")}
<h2>7. 计划里没能照写运行的部分</h2>
<ul>{''.join(f'<li>{x}</li>' for x in could_not)}</ul>
<h2>8. 你的问题：用过去 63 天的波动调仓，会不会慢半拍？</h2>
<p>会。信用债平静时，按过去的波动调仓会把它放大，大跌开始时拿得仍比平时多：信用那块 2018 年 8 月最高，{n(up["2018-08"], 1)} 倍；2020 年 1 月底 {n(up["2020-01"], 1)} 倍，2 月底 {n(up["2020-02"], 1)} 倍，平时的中间数是 {n(usual["median"], 1)} 倍。VIX 在下跌一开始就跳起来，可以拿它代替过去的波动。但在今天的设定下用处不大：总仓位上限在 96% 以上的月份都起作用，上限之前怎么调，多半被它吃掉，所以没有跑。</p>
<details><summary>当时提议的写法和公式（没有跑）</summary>
<p>$$\\hat\\sigma^{{\\text{{IV}}}}_{{j,t}} = \\beta_j\\,\\frac{{\\text{{VIX}}_t}}{{100}}\\Big(\\frac{{\\text{{VIX}}_t}}{{\\text{{VIX3M}}_t}}\\Big)^{{\\kappa}},\\qquad k_{{j,t}} = \\frac{{0.10}}{{\\max\\big(\\hat\\sigma^{{\\text{{IV}}}}_{{j,t}},\\ \\hat\\sigma^{{63}}_{{j,t}}\\big)}},\\qquad j\\in\\{{\\text{{股票}},\\text{{信用}}\\}}$$</p>
<ul>
<li>$\\beta_j$：这一族的实际波动和 VIX 的比例，每年用前 252 天估一次（股票、信用各 1 个，共 <b>2 个参数</b>）。</li>
<li>$\\kappa = 1$，事先定：VIX 曲线倒挂（VIX 高于三个月 VIX）时，预测的波动比 VIX 本身更高，仓位减得更多。</li>
<li>取隐含和过去两者中较大的：隐含波动低、过去波动还高的时候，不因为 VIX 回落就提前加仓。</li>
<li>久期、商品、黄金照旧用过去 63 天；VIX 线开关照旧。</li>
</ul>
<p>直觉：信用的风险在崩盘前藏在“没人卖”的低波动里，VIX 先把它报出来；按 VIX 调仓，信用在低波动的平静期就不会加到 4 倍。安慰剂：把 VIX 和三个月 VIX 一起按 63 天一块重排。数据已在库里，核对过（三个月 VIX 从 2007-12 起，之前只用 VIX 水平）。</p>
{notation_table(NOTATION[IV_FROM:IV_TO], delim=("$", "$"))}
</details>
<h2>9. 下一步（当时的建议）</h2>
<p>这几级分不出高下，再加一级也不会：五族已经被调成一样的波动，配置规则只剩很小的空间；决定账本的是总仓位上限、趋势分和久期模块的杠杆。先回答两个设计问题，再决定还要不要试新的一级（包括第 8 节用 VIX 的那种）：（1）总仓位上限下，10% 的目标是否在趋势分之后量（不然账本只有 3% 波动）；（2）久期模块里 SHY 的倍数要不要有上限（它让“等风险”变成“多半资本在短债”）。R5 的发现（信用择时和 VIX 线重叠）说明，如果要让 VIX 进入仓位大小，应把它和现在的 VIX 线合成一条规则，而不是两条叠加。这些都会改变账本的含义，要你和主管来定。</p>
<p><b>后来（2026-12-27）：</b>这两个问题你都定了。整个底仓按 10% 波动来做，趋势分减仓以后再放大回去；借钱买的国债不单独设上限，整本账最多 1.5 倍这条不变。两条一起用，还到不了 10%：旧底仓的仓位乘 4，约三分之二的月份会碰到 1.5 倍上限，波动只到约 6%。这时怎么办，设计下一版时再定。这一页的回测结果不改。</p>
<h2>出处（给研究员看）</h2>
<details><summary>点开看</summary>
{table(th_rows, ["族", "两个状态", "每年选中的 θ（2010 到 2021）", "系数不等于 1 的月份", "平均系数"], "表 7　R5 每年选中的参数")}
{table(prov, ["数字从哪来", "种类", "做于", "数据到"], "表 8　数字的来源")}
<p class="note">五次试验（R1 到 R5），设定写在各自运行之前（run_note.md：R1、R2、R4 在 11:20，R3、R5 在 11:26 补充）。代码：ladder.py（运行）、build_page.py（本页，只读保存的结果）。每次运行记在 sandbox_log.jsonl。</p>
</details>
"""
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>IDEA-096 五块积木怎么分钱</title>
{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script>
<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script>
<style>
body{{font-family:"PingFang SC","Microsoft YaHei",sans-serif;max-width:1180px;margin:0 auto;padding:14px;color:#222;line-height:1.6}}
h1{{font-size:22px;margin:8px 0}}h2{{font-size:18px;border-bottom:2px solid #ddd;padding-bottom:4px;margin-top:30px}}
table{{border-collapse:collapse;font-size:12.5px;margin:6px 0}}td,th{{border:1px solid #ddd;padding:4px 6px;vertical-align:top}}
th{{background:#f4f4f4}}.tw{{overflow-x:auto}}.cap{{font-weight:bold;margin-top:16px}}.note{{font-size:12px;color:#666}}
.warn{{background:#fff6e5;border:1px solid #f0c36d;padding:8px 12px;border-radius:6px}}.what{{background:#f7f9fc;border:1px solid #cdd8ea;padding:8px 12px;border-radius:6px}}
</style></head><body>{body}</body></html>"""
    (HERE / "2026-12-16_IDEA-096_底仓拆独立模块_回测.html").write_text(page, encoding="utf-8")
    print("2026-12-16_IDEA-096_底仓拆独立模块_回测.html", round(len(page.encode()) / 1024), "KB")


if __name__ == "__main__":
    main()
