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
STATES = {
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
    "R0": "R0 已记录底仓的重建（参照）",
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
        "信用债很平静时，仓位曾放大到 4.2 倍",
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
    pr = {(x["upper"], x["lower"]): x for x in P}

    specs = {
        "R0": BookSpec(
            f"M-050 {RUNG['R0']}",
            "G142 的 R0：今天底仓的规则按模块重写，不加 VIX 线",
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
            "R0 候选（G137，参照）",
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
            "今天底仓的规则：五组等风险（旧的五组，黄金在商品里），放大后单只 25%、总仓位 1.5 倍，趋势分，回撤分级",
            "—",
            "G142 已通过，不是一级",
        ],
        [
            "R1",
            "$w_j \\propto 1/\\hat\\sigma_j$，$\\hat\\sigma_j$ 是过去 252 天的波动",
            "5 个波动",
            "最简单的等风险，不看相关",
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
            "在对这一族不利的状态里少拿、有利的状态里多拿；最容易拟合噪声：训练期只有约五次独立的压力",
        ],
    ]
    common = [
        [
            "五个模块",
            "每个月末按过去 63 天波动调到 10%（事前，G143）；久期是国债和 TIP 各一半风险",
            "旧的五组：股票、国债、TIP、信用、商品（含黄金），没有单独调波动",
        ],
        ["五族之间", "R1 到 R5 的规则，每年最后一个交易日用过去 252 天定一次，全年不变", "每个月末用过去 252 天做风险平价"],
        ["放大", "整本账按过去 63 天波动调到 10%", "底仓同（作为上限）；候选乘常数 3.66（训练期定的）"],
        ["上限", "总仓位 1.5 倍（工厂限额），超出放现金", "底仓再加单只 25%；候选把两个上限放在趋势分之后"],
        [
            "趋势分、VIX 线",
            "每只 ETF 乘趋势分；<b>VIX 线在每一级都开着</b>：VIX÷三个月 VIX 到 1.10 时信用换 IEF 20 天",
            "底仓没有 VIX 线，候选有",
        ],
        ["回撤规则", "R1、R2、R3、R5：阶梯（−10% 减半、−20% 清仓）；R4：连续底线", "阶梯"],
    ]
    could_not = [
        "R3 和 R5 是后来加跑的（主人：“所有都跑了”）。R1、R2、R4 的结果已知之后才写下它们的设定（run_note.md 补充，11:26 提交，先于运行）；只写计划没说的部分，没有看着结果改。",
        "R5 的择时函数计划只写了 $g_j(z_t;\\theta_j)$ 和“每族 2 到 3 个参数”；运行前定为每族两个状态的线性加减（截在 0 到 2），网格 {−0.5, 0, 0.5}，按各族自己的月度夏普选。R5 的安慰剂在一条简化路径上读（月末权重乘 ETF 超额收益，不含回撤规则和 VIX 线），真实和安慰剂用同一条路径。",
        f"“每级都调到 10%”（计划 §7.3）做不到：放大后总仓位几乎总超过 1.5 倍上限（R1 {p(GB['R1'], 0, False)}、R2 {p(GB['R2'], 0, False)} 的月份碰到），再乘趋势分，实际波动只有 {p(S['R1']['vol'], 1, False)} 到 {p(S['R4']['vol'], 1, False)}。各级碰上限的频率差不多，所以水平仍可比；但它们都不是 10% 的账。",
        "计划里的“∝”没有说明在高点放多少仓；运行前定为高点满仓、−10% 空仓（run_note.md）。底线的每日调仓按每单位总仓位 6bp 近似扣成本，没有走回测引擎。",
        "单只 ETF 25% 的上限没有用（主管只点了 1.5 倍总仓位）。",
        "2008 年不在测试年里（2008 的权重用 2007 年的数据定），单独从 2008-01 跑了一遍，只用于表 6 的 2008 一栏。",
    ]
    r1v = [v for y, w in FW["R1"].items() if int(y) >= 2010 for v in w.values()]
    r1min, r1max = min(r1v), max(r1v)
    g = lambda u, lo: pr[(u, lo)]  # noqa: E731
    conclusion = (
        f"<b>五级里没有一级升级，{RUNG['R1']} 留作基础。</b>"
        f"R2 比 R1 夏普 {g('R2', 'R1')['gain']:+.3f}（{g('R2', 'R1')['gain_in_se']:+.1f} 个标准误）；"
        f"R3 比 R2 {g('R3', 'R2')['gain']:+.3f}（{g('R3', 'R2')['gain_in_se']:+.1f}），收缩九成后的夏普倾斜几乎不动权重；"
        f"R4 比 R3 {g('R4', 'R3')['gain']:+.3f}（{g('R4', 'R3')['gain_in_se']:+.1f}），回撤浅一点但卡玛更差，安慰剂也没过；"
        f"R5 比 R4 {g('R5', 'R4')['gain']:+.3f}（{g('R5', 'R4')['gain_in_se']:+.1f}），不到 2 个标准误，最深回撤还更差（{p(S['R5']['max_dd'])}）。"
        f"R5 是唯一有点意思的：在不含 VIX 线和回撤规则的简化路径上，它的择时比 R2 多 {PL5['real_gain_fast_path']:+.3f}，200 个安慰剂没有一个这么好（95 分位 {PL5['p95']:+.3f}）；"
        f"但放进完整的账本，它只比 R2 多 {g('R5', 'R2')['gain']:+.3f}。原因是它学到的主要是“股票回撤、波动跳升时少拿信用”，而每一级都开着的 VIX 线已经在做这件事。"
        f"阶梯分不出高下的根本原因：五个模块已经各自调到 10% 波动，R1 就接近等权（2010-2021 每族每年 {r1min:.2f} 到 {r1max:.2f}），R2、R3 只在边上挪；"
        f"决定账本样子的是 1.5 倍总仓位上限（{p(GB['R1'], 0, False)} 的月份碰到）和趋势分，它们把钱压到久期（平均 {p(CB['R1']['DURATION']['mean'], 0, False)} 资本），股票只有 {p(CB['R1']['EQ']['mean'], 0, False)}，账本只有约 3% 波动。"
        f"R1 在测试年夏普 {n(S['R1']['sharpe'])}、每年 {p(S['R1']['excess'])}、最深回撤 {p(S['R1']['max_dd'])}；比 R0（今天底仓的重建）只高 {g('R1', 'R0')['gain']:+.3f}，不显著；五次试验下的折算夏普（DSR）{n(r['dsr_chosen'])}，不到 0.95。"
    )
    cautions = [
        "R3 的倾斜靠的是训练期的夏普，而 2006-2021 利率一路下行，久期的高夏普只属于这段时间；这里倾斜被收缩到一成，影响很小（R3 和 R2 每日相关接近 1）。",
        f"R5 是最容易拟合噪声的一级：{r['params_R5']} 个参数，训练期只有约五次独立的压力。它的安慰剂结果（简化路径上 +{PL5['real_gain_fast_path']:.3f} 对 95 分位 +{PL5['p95']:.3f}）要和它在完整账本里只有 {g('R5', 'R2')['gain']:+.3f} 的增益放在一起看。",
    ]
    prov = [
        [
            "R1 到 R5 测试年 2010-2021 的日收益和读数",
            "新跑，五次试验（沙盒，DX136）",
            "2026-12-16",
            "2021-12-31",
        ],
        ["2008 年那一栏", "同一规则从 2008-01 单独跑，测试年之外，描述", "2026-12-16", "2021-12-31"],
        ["五个模块（事前调波动）", "重读 G143 保存的结果", "2026-12-16", "2021-12-31"],
        ["R0（底仓和候选的重建）", "重读 G142 保存的结果", "2026-12-16", "2021-12-31"],
    ]
    prom_note = "标准误 $\\approx\\sqrt{2(1-\\rho)/T}$，$T$ = 12 年。R1 对 R0 只作参考（R0 是检查，不是一级）。每一级先和它的下一级比（R2 对 R1、R3 对 R2、R4 对 R3、R5 对 R4），再和已选中的那一级比；R4、R5 对 R2 是看它们各自加的那一条规则。"
    body = f"""
<h1>配置阶梯 R1 到 R5：只用训练期，测试年 2010-2021</h1>
<!-- 主管的读法 goes here (lead) -->
<div class="warn">回测，不是持仓，不是投资建议。只读到 2021-12-31。IDEA-096 的计划（G142 eda_plan.md §5 和 §7），五次试验（R1 到 R5），运行前的设定写在 run_note.md（R1、R2、R4：11:20 提交；R3、R5：11:26 补充，均先于各自的运行）。研究员 G144，2026-12-16。</div>
<p class="note">假设：扣成本，IBKR Tiered（按10万美元）＋每边 5bp 滑点；月末收盘决定、次日开盘成交；杠杆按现金＋1.5% 付利息。收益都是超过现金的部分。</p>
{table(prov, ["数字从哪来", "种类", "做于", "数据到"], "表 A　数字的来源")}
<h2>结论</h2>
<p class="what">{conclusion}</p>
<h2>1. 方法：每一级是什么</h2>
<p>三级都用同样的五个模块（股票、久期、信用、商品、黄金白银），同样的趋势分、VIX 线和总仓位上限；只换五族之间怎么分钱（R4 还换了回撤规则）。走步检验：每年最后一个交易日用过去 252 天定下一年的权重，测试年 2010 到 2021，共 12 年。</p>
{table(method_rows, ["级", "公式", "从数据估计的参数", "直觉"], "表 1　每一级的规则")}
{table(common, ["步骤", "阶梯的每一级", "今天的两本账"], "表 2　和今天两本账的规则比，改了什么")}
{notation_table(NOTATION, delim=("$", "$"))}
<h2>2. 走势和持仓</h2>
{chart}
<p><b>同样波动下：</b>原样看，60/40 比每一级都高出很多（1 元变 3.34 元，各级 1.14 到 1.22 元），主要因为各级只有 2% 到 3% 的波动。调到同样 10% 波动后差距小了一半多，但 60/40 还是最好（3.61 元，各级 1.66 到 1.85 元）。</p>
{table(stat_rows, ["账本", "夏普", "每年超额", "波动", "最深回撤", "卡玛"], "表 3　测试年 2010-2021 的读数")}
<h2>3. 升级表</h2>
{table(prom_rows, ["比较", "夏普差", "每日相关 ρ", "标准误", "差÷标准误", "回撤不更差", "卡玛不更差", "结果"], "表 4　升级规则：夏普差至少 2 个标准误，且最深回撤和卡玛不更差", prom_note)}
<p class="cap">两个提醒</p><ul>{''.join(f'<li>{x}</li>' for x in cautions)}</ul>
<h2>4. 动态级的安慰剂（R4、R5）</h2>
<p>把 R4 每天的仓位系数 $m_t$ 按 63 天一块随机重排 200 次，乘到 R2 上，看夏普变多少。真实的 R4 比 R2 夏普 {PL['real_gain']:+.3f}；安慰剂中位 {PL['median']:+.3f}、95 分位 {PL['p95']:+.3f}；{p(PL['share_above_real'], 0, False)} 的安慰剂比真实的还好。<b>真实的底线没有比随机减仓更好</b>：它减仓的时机没有信息，只付了成本。R4 平均仓位 {n(FL['mean_exposure'])}，{p(FL['share_below_1'], 0, False)} 的交易日不满仓，从没空仓。</p>
<h3>R5 的安慰剂和参数</h3>
<p>R5 有 <b>{r["params_R5"]} 个参数</b>（每族 2 个），每年重选。把五个市场状态一起按 63 天一块随机重排 200 次，每次重新选参数、重建账本，在同一条简化路径上和 R2 比。真实的 R5 比 R2 夏普 {PL5['real_gain_fast_path']:+.3f}；安慰剂中位 {PL5['median']:+.3f}、95 分位 {PL5['p95']:+.3f}；{p(PL5['share_above_real'], 0, False)} 的安慰剂和真实的一样好或更好。</p>
{table(th_rows, ["族", "两个状态", "每年选中的 θ（2010 到 2021）", "系数不等于 1 的月份", "平均系数"], "表 4b　R5 每年选中的参数")}
<h2>5. 上限、权重和资本</h2>
{table([[RUNG[k], p(GB[k], 0, False), p(S[k]['vol'], 1, False)] for k in ('R1', 'R2', 'R3', 'R4', 'R5')], ["级", "碰到 1.5 倍总仓位的月份", "实际波动"], "表 5a　总仓位上限多常起作用", "放大到 10% 需要的总仓位几乎总超过 1.5 倍：久期模块里 SHY 波动小、倍数大。上限之后再乘趋势分（平均约 0.36），所以实际波动只有 3% 左右。")}
{table(fw_rows, ["级", "族", "最小", "平均", "最大", "2020 年"], "表 5b　每年定下的五族权重（和为 1）")}
{table(cb_rows, ["级", *[CN[k] for k in FAM]], "表 5c　每族平均占资本（括号里是最多）", "权重差不多相等，资本却差很多：每族的总仓位不同（久期模块是加杠杆的短债），而趋势分对商品和黄金砍得最多。")}
{table(cr_rows, ["级", "信用族权重（每年）", "平均占资本", "2020-02 月末占资本", "2020-03 信用带来的收益", "信用每年贡献（毛）"], "表 5d　信用在每一级里", "单看信用模块时，事前调波动让它在 2020 年前加到 4.2 倍（G143）。在阶梯里有 1.5 倍总仓位上限和趋势分挡着，2020-03 信用只让整本账少了 2% 到 3%。")}
<h2>6. 几段行情</h2>
{table(ep_rows, ["账本", *ep_keys], "表 6　几段行情里的收益（超过现金）", "2008 一栏是从 2008-01 单独跑的同一规则（权重用 2007 年定），不在测试年里；R0 和 60/40 是同期的实际值。")}
<h2>7. 计划里没能照写运行的部分</h2>
<ul>{''.join(f'<li>{x}</li>' for x in could_not)}</ul>
<h2>8. 前瞻风险：用隐含波动代替过去的波动（提议的下一级，没有运行）</h2>
<p>主人的问题：过去 63 天的波动是滞后的统计量；崩盘前信用债波动很低，按它调仓反而在崩盘前拿得最多（G143：信用模块在 2020-03 前加到 4.2 倍）。VIX 是下一个月的保险价格，它在下跌开始时就跳起来。现在 VIX 只用在一个开关上（VIX÷三个月 VIX 到 1.10 时信用换 IEF，每一级都开着）；它没有进入仓位大小。提议的一级把它放进仓位大小：</p>
<p>$$\\hat\\sigma^{{\\text{{IV}}}}_{{j,t}} = \\beta_j\\,\\frac{{\\text{{VIX}}_t}}{{100}}\\Big(\\frac{{\\text{{VIX}}_t}}{{\\text{{VIX3M}}_t}}\\Big)^{{\\kappa}},\\qquad k_{{j,t}} = \\frac{{0.10}}{{\\max\\big(\\hat\\sigma^{{\\text{{IV}}}}_{{j,t}},\\ \\hat\\sigma^{{63}}_{{j,t}}\\big)}},\\qquad j\\in\\{{\\text{{股票}},\\text{{信用}}\\}}$$</p>
<ul>
<li>$\\beta_j$：这一族的实际波动和 VIX 的比例，每年用前 252 天估一次（股票、信用各 1 个，共 <b>2 个参数</b>）。</li>
<li>$\\kappa = 1$，事先定：VIX 曲线倒挂（VIX 高于三个月 VIX）时，预测的波动比 VIX 本身更高，仓位减得更多。</li>
<li>取隐含和过去两者中较大的：隐含波动低、过去波动还高的时候，不因为 VIX 回落就提前加仓。</li>
<li>久期、商品、黄金照旧用过去 63 天；VIX 线开关照旧。</li>
</ul>
<p>直觉：信用的风险在崩盘前藏在“没人卖”的低波动里，VIX 先把它报出来；按 VIX 调仓，信用在低波动的平静期就不会加到 4 倍。安慰剂：把 VIX 和三个月 VIX 一起按 63 天一块重排。数据已在库里（FRED VIXCLS、VXVCLS，时点对齐，已签收；三个月 VIX 从 2007-12 起，之前只用 VIX 水平）。</p>
<p><b>它在今天的设定下作用有限</b>：1.5 倍总仓位上限 96% 以上的月份都在起作用，仓位大小在上限之前的变化大多被上限吃掉。只有在下面第 9 节的两个设计问题有了答案之后，这一级才值得花一次试验。这是一个新的试验，需要先写进 IDEA-096 的计划。</p>
<h2>9. 下一步（我的建议）</h2>
<p>阶梯在这套输入上分不出高下，再加一级也不会：五族已经被调成一样的波动，配置规则只剩很小的空间；决定账本的是总仓位上限、趋势分和久期模块的杠杆。先回答两个设计问题，再决定还要不要试新的一级（包括第 8 节的前瞻风险）：（1）总仓位上限下，10% 的目标是否在趋势分之后量（不然账本只有 3% 波动）；（2）久期模块里 SHY 的倍数要不要有上限（它让“等风险”变成“多半资本在短债”）。R5 的发现（信用择时和 VIX 线重叠）说明，如果要让 VIX 进入仓位大小，应把它和现在的 VIX 线合成一条规则，而不是两条叠加。这些都会改变账本的含义，是主人和主管的决定。</p>
<p class="note">代码：ladder.py（运行）、build_page.py（本页，只读保存的结果）。每次运行记在 sandbox_log.jsonl（五条 trial: true）。</p>
"""
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>配置阶梯 R1 到 R5（训练期）</title>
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
