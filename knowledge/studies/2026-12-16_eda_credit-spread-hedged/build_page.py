# 2026-12-19: created for G162 (IDEA-100 EDA). The owner page 2026-12-19_IDEA-100_久期对冲信用利差_数据探索.html, in Chinese, from saved results only.
"""Build ``2026-12-19_IDEA-100_久期对冲信用利差_数据探索.html`` from ``eda_results.json`` and ``results/`` (P7 numbers from ``results/p7_results.json``) (no new run).

    DATA_LAKE_ROOT=... PYTHONPATH=. python <this folder>/build_page.py

SPY and 60/40 (excess over DTB3) are read from the lake with the same loader as the checks, to 2021-12-31 only.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
R = HERE / "results"
spec = importlib.util.spec_from_file_location("idea100_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
WCN = list(C.WINDOWS)


def pc(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def notation(rows) -> str:
    h = "".join(f"<th>{x}</th>" for x in ["符号", "读法", "意思（白话）", "单位", "例子（真实数据）"])
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<section class='notation'><h3>符号说明</h3><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></section>"


def main() -> None:
    res = {c["check"]: c for c in json.loads((HERE / "eda_results.json").read_text())}
    N = {k: v["numbers"] for k, v in res.items()}
    lk = json.loads((R / "p7_results.json").read_text())
    nb = json.loads((R / "neighbourhood.json").read_text())
    hd = pd.read_csv(R / "hc_daily.csv.gz", index_col=0, parse_dates=True)
    hm = pd.read_csv(R / "hc_monthly.csv", index_col=0, parse_dates=True)
    sw = pd.read_csv(R / "swap_daily.csv.gz", index_col=0, parse_dates=True)
    shold = pd.read_csv(
        R / "swap_holdings.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    g143 = pd.read_csv(
        C.STUDIES / "2026-12-16_module-profiles" / "results" / "streams.csv.gz",
        index_col=0,
        parse_dates=True,
    )
    ctx = C.build_context()
    rf = ctx.rf
    spy = ctx.spy
    mix = (0.6 * ctx.ret["SPY"] + 0.4 * ctx.ret["IEF"] - rf).loc[: C.TRAIN_END]
    gross = hm[["w_LQD", "w_HYG", "w_IEF"]].abs().sum(axis=1)
    ex = hm.loc["2020-01-31"]

    # ------------------------------------------------------------------ 图 1: module HC against its neighbours
    m1 = pd.DataFrame(
        {
            "HC": hd["HC"],
            "CREDIT": g143["CREDIT"],
            "DUR": g143["DURATION"],
            "SPY": spy,
            "6040": mix,
        }
    ).loc["2003-08-01" : C.TRAIN_END]
    hold1 = (
        (hm[["w_LQD", "w_HYG", "w_IEF"]].rename(columns=lambda c: c[2:]) * 100)
        .reindex(m1.index)
        .ffill()
        .shift(1)
    )
    s1 = {
        "HC": BookSpec(
            "M-116 久期对冲信用 HC：做多 LQD、HYG，按贝塔做空 IEF",
            "每月末定对冲比例和规模，事前 10% 波动，超额收益，不扣成本",
            "#d62728",
            main=True,
            excess=True,
        ),
        "CREDIT": BookSpec(
            "M-062 信用模块（不对冲，先前）",
            "LQD、HYG、EMB 做多，事前 10% 波动，超额收益",
            "#ff7f0e",
            excess=True,
        ),
        "DUR": BookSpec(
            "M-061 久期模块（先前，被换掉的那个）",
            "国债和通胀保值国债，事前 10% 波动，超额收益",
            "#1f77b4",
            excess=True,
        ),
        "SPY": BookSpec(
            "M-002 SPY 买入持有（超额收益）",
            "SPY 总收益减三个月国库券，不扣成本",
            "#7f7f7f",
            dash="dash",
            excess=True,
        ),
        "6040": BookSpec(
            "M-001 60/40（SPY 60% + IEF 40%，超额收益）",
            "每日再平衡，减三个月国库券，不扣成本",
            "#bbbbbb",
            dash="dot",
            excess=True,
        ),
    }
    marks = [(a, k) for k, (a, b) in C.WINDOWS.items()]
    c1 = book_chart(
        m1,
        s1,
        holdings=hold1,
        holdings_book="HC",
        marks=marks,
        element_id="c1",
        fig_label="图 1",
        table_label="表 4",
        caption="2003-08 至 2021-12（训练期；2022 年以后一天也没读）。都是相对三个月国库券的日度超额收益，线性刻度，1 元的增长。HC 和两个模块不扣成本、不扣做空费；持仓面板是 HC 在每个月末定下、下个月持有的仓位（占资本 %，IEF 为负 = 做空）。",
    )

    # ------------------------------------------------------------------ 图 2: the book swap
    m2 = pd.DataFrame({"A": sw["A"], "B": sw["B"], "SPY": spy, "6040": mix}).loc[
        "2010-01-04" : C.TRAIN_END
    ]
    hb = shold.loc["B"].reindex(columns=[c for c in shold.columns]).fillna(0.0) * 100
    hb = hb.loc[:, (hb.abs() > 1e-9).any()].reindex(m2.index).ffill().shift(1)
    s2 = {
        "A": BookSpec(
            "M-070 配置梯子 R1（原样：含久期模块）",
            "五个模块按波动倒数配，趋势分、1.5 倍总仓位上限、STRESS、回撤分级；用原来的代码重算",
            "#1f77b4",
            excess=True,
        ),
        "B": BookSpec(
            "M-117 R1，久期模块换成 HC",
            "同 A，只把久期模块换成 M-116；STRESS 发作时 HC 整对平仓",
            "#d62728",
            main=True,
            excess=True,
        ),
        "SPY": BookSpec(
            "M-002 SPY 买入持有（超额收益）",
            "SPY 总收益减三个月国库券，不扣成本",
            "#7f7f7f",
            dash="dash",
            excess=True,
        ),
        "6040": BookSpec(
            "M-001 60/40（SPY 60% + IEF 40%，超额收益）",
            "每日再平衡，减三个月国库券，不扣成本",
            "#bbbbbb",
            dash="dot",
            excess=True,
        ),
    }
    c2 = book_chart(
        m2,
        s2,
        holdings=hb,
        holdings_book="B",
        marks=[m for m in marks if m[0] >= "2010"],
        element_id="c2",
        fig_label="图 2",
        table_label="表 5",
        caption="2010-01 至 2021-12（测试年份）。A、B 是扣过成本的账（下一个开盘成交、成本同底仓、杠杆部分付现金 + 1.5%），超额收益；SPY 和 60/40 不扣成本。持仓面板是 B 每月末的目标仓位（趋势分之后、STRESS 和回撤分级之前），占资本 %。描述性对照，不是一次试验。",
    )

    # ------------------------------------------------------------------ 图 3: hedge ratios (not a growth chart)
    h3 = json.dumps(
        {
            "x": [d.strftime("%Y-%m-%d") for d in hm.index],
            "L": hm["h_LQD"].round(3).tolist(),
            "H": hm["h_HYG"].round(3).tolist(),
            "g": gross.round(2).tolist(),
        }
    )
    fig3 = f"""<p class='cap'>图 3　对冲比例 h（左轴）和 HC 的总仓位（右轴），每个月末</p><div id='f3' style='height:340px'></div>
<script>(function(){{const d={h3};Plotly.newPlot('f3',[{{x:d.x,y:d.L,name:'h：LQD 对 IEF 的贝塔',line:{{color:'#ff7f0e'}}}},{{x:d.x,y:d.H,name:'h：HYG 对 IEF 的贝塔',line:{{color:'#9467bd'}}}},{{x:d.x,y:d.g,name:'HC 总仓位（倍，右轴）',yaxis:'y2',line:{{color:'#aaa',dash:'dot'}}}}],{{margin:{{t:10,r:60}},yaxis:{{title:{{text:'对冲比例（贝塔）'}},zeroline:true}},yaxis2:{{title:{{text:'总仓位（多空绝对值之和，倍）'}},overlaying:'y',side:'right'}},legend:{{orientation:'h'}},hovermode:'x unified'}},{{responsive:true}});}})();</script>
<p class='note'>2003-08 至 2021-12。2008 年 HYG 开始前只有 LQD 一条腿。</p>"""

    # ------------------------------------------------------------------ tables
    t1 = tbl(
        ["环节", "检验", "预期", "结果（2003-08 至 2021-12）", "判读"],
        [
            [
                "谁：持有人要补偿",
                "对冲后的两条腿有正溢价",
                "HC 年均 > 0",
                f"HC {pc(N['spread_premium_exists']['HC']['ann_mean'])}/年，夏普 {N['spread_premium_exists']['HC']['sharpe']:.2f}，NW t {N['spread_premium_exists']['HC']['nw_t_monthly']:.2f}（221 个月）；LQD 对冲后夏普 {N['spread_premium_exists']['LQD hedged']['sharpe']:.2f}（t {N['spread_premium_exists']['LQD hedged']['nw_t_monthly']:.2f}），HYG 对冲后 {N['spread_premium_exists']['HYG hedged']['sharpe']:.2f}（t {N['spread_premium_exists']['HYG hedged']['nw_t_monthly']:.2f}）",
                "成立，但小、噪声大",
            ],
            [
                "压力：崩盘时利差走阔",
                "SPY 最差 10% 的月份 HC 亏",
                "为负",
                f"最差 23/221 个月 HC {pc(N['spread_widens_in_falls']['hc_mean_worst'])}/月，其余 {pc(N['spread_widens_in_falls']['hc_mean_rest'])}；尾部贝塔 {N['spread_widens_in_falls']['tail_beta_on_spy_worst']:.2f}",
                "成立",
            ],
            [
                "痕迹：对冲去掉利率水平",
                "月度对 IEF 的贝塔",
                "|β| ≤ 0.2",
                f"LQD 不对冲 {N['hedge_removes_level']['LQD unhedged']['beta']:.2f}，HYG 不对冲 {N['hedge_removes_level']['HYG unhedged']['beta']:.2f}，HC {N['hedge_removes_level']['HC']['beta']:+.2f}（标准误 {N['hedge_removes_level']['HC']['se']:.2f}）",
                "成立",
            ],
            [
                "收益：不是信用模块的翻版",
                "和 M-062 的日相关",
                "< 0.9",
                f"信用 {N['overlap_with_credit']['CREDIT (M-062)']['daily']:.2f}，久期 {N['overlap_with_credit']['DURATION (M-061)']['daily']:.2f}，SPY {N['overlap_with_credit']['SPY']['daily']:.2f}，STRESS {N['overlap_with_credit']['STRESS (M-066)']['daily']:.2f}",
                "成立（但 0.86 很接近）",
            ],
            [
                "账户：拿掉久期，账更怕崩盘",
                "五个崩盘窗口里 B 的回撤比 A 深",
                "≥ 4/5",
                f"{N['book_crash_windows']['B_worse_count']}/5（只有 2018 Q4）",
                "<b>不成立</b>：B 反而更浅",
            ],
            [
                "账户：B 在股市下跌月更跟股票走",
                "下跌月对 SPY 的贝塔",
                "B 更高",
                f"A {N['book_down_months']['A']['beta_down']:+.3f}，B {N['book_down_months']['B']['beta_down']:+.3f}（44/144 个月）；全部月份 A {N['book_down_months']['A']['beta_all']:.3f}，B {N['book_down_months']['B']['beta_all']:.3f}",
                "成立，但数值很小",
            ],
        ],
        "表 1　经济链条的每一环（计划写在看数据之前）",
    )
    W = N["crash_both_legs"]["windows"]
    BW = N["book_crash_windows"]["windows"]
    t2 = tbl(
        ["窗口", "日期", "HC", "LQD 腿", "HYG 腿", "IEF 空头腿", "账 A 回撤", "账 B 回撤"],
        [
            [
                k,
                f"{a} 至 {b}",
                pc(W[k]["HC"]),
                pc(W[k]["LQD"]),
                pc(W[k]["HYG"]),
                pc(W[k]["IEF short"]),
                pc(BW[k]["A_dd"]),
                pc(BW[k]["B_dd"]),
            ]
            for k, (a, b) in C.WINDOWS.items()
        ],
        "表 2　五个崩盘窗口（事先定好的名单）",
        "HC 各腿的收益是它在 HC 里的贡献（仓位 × 超额收益）。2008 窗口的账 A、B 来自另跑的 2008-01 至 2009-12（不在测试年份里）。五个窗口只是描述，不是检验。",
    )
    t3 = tbl(
        ["失败条件", "代理", "读到的"],
        [
            [
                "崩盘时利差跳宽，两条腿一起亏",
                "股市回撤中",
                f"<b>看到了。</b>回撤日 HC {pc(N['crash_both_legs']['HC']['on_ann'])}/年，其余 {pc(N['crash_both_legs']['HC']['off_ann'])}；IEF 空头也亏（{pc(N['crash_both_legs']['IEF short']['on_ann'])} 对 {pc(N['crash_both_legs']['IEF short']['off_ann'])}）",
            ],
            ["账失去了崩盘时的对冲", "股市回撤中（账）", "<b>没看到。</b>B 在 4/5 个窗口更浅（表 2）"],
            [
                "ETF 在挤兑时折价",
                "波动偏高",
                f"<b>看到了，也收回来了。</b>2020-03-09 至 03-23 LQD 对冲后 {pc(N['etf_basis_stress']['LQD']['fall_0309_0323'])}、HYG {pc(N['etf_basis_stress']['HYG']['fall_0309_0323'])}；03-24 至 04-30 {pc(N['etf_basis_stress']['LQD']['rebound_0324_0430'])}、{pc(N['etf_basis_stress']['HYG']['rebound_0324_0430'])}",
            ],
            [
                "空头腿的融资成本",
                "测不了（手上没有融券费的数据和回购利率）",
                f"用 ZN 期货代替 IEF 做对冲，得到几乎同一个模块：日相关 {N['futures_vs_etf_hedge']['corr']:.3f}，夏普 {N['futures_vs_etf_hedge']['sharpe_zn']:.2f} 对 {N['futures_vs_etf_hedge']['sharpe_ief']:.2f}（2011-06 至 2021）",
            ],
            [
                "压力下利率贝塔会变",
                "对冲比例的路径（图 3）",
                "<b>看到了。</b>2008 年 LQD 的 h 从 0.71 掉到 0.13；HYG 的 h 本来就是负的，每个窗口里更负",
            ],
            [
                "加息",
                "利率上行",
                f"差 {pc(N['level_leaks_when_rising']['gap'])}/年，按线算“不成立”，但不是利率水平漏进来：这些天 IEF 自己是涨的（空头腿 −15.6%/年），LQD 腿 +23.6%/年，是利差收窄。这些天 SPY +16.4%/年，是风险偏好好的日子",
            ],
        ],
        "表 3　卡片上的六个失败条件",
    )
    t6 = tbl(
        ["对冲窗口（天）", "波动窗口 21", "波动窗口 63（计划）", "波动窗口 126"],
        [
            [str(w)]
            + [
                f"夏普 {r['sharpe']:.2f}（t {r['nw_t']:.2f}）"
                + ("" if not (w == 252 and v == 63) else " ←计划")
                for v in (21, 63, 126)
                for r in nb
                if r["hedge_window"] == w and r["vol_window"] == v
            ]
            for w in (126, 252, 504)
        ],
        "表 6　HC 的参数邻域（事后加的，不在计划里，只是描述；共同起点 2004-08）",
        f"另外：不做波动缩放、两条对冲腿等名义（2008-05 起）：夏普 {nb[-1]['sharpe']:.2f}，t {nb[-1]['nw_t']:.2f}，新冠窗口 {pc(nb[-1]['covid'])}（HC 是 −46.0%）。",
    )
    t7 = short(
        tbl(
            ["预测性观察", "问题", "IC", "t", "p", "碰巧的概率（同类校正后）", "账本行"],
            [
                [
                    {"P7-1": "第一次看收益", "P7-2": "第二次看收益", "P7-3": "第三次看收益"}[k],
                    q,
                    f"{lk[k]['ic_mean']:.3f}",
                    # 2026-12-24: the ledger's t counted trading days as rows; values from 2026-12-22_g238_look_lag.md
                    f"{dict(zip(('P7-1', 'P7-2', 'P7-3'), ('0.62', '-0.09', '0.34')))[k]}（账本记 {lk[k]['t']:.2f}）",
                    {"P7-1": "0.27", "P7-3": "0.37"}.get(k)
                    or f"{lk[k]['p_value']:.2f}",
                    f"{lk[k]['bh_adjusted_p']:.2f}",
                    str(lk[k]["ledger_id"]),
                ]
                for k, q in [
                    ("P7-1", "BAA10Y 利差的 z 分数高（利差宽）→ 下个月 HC 更赚？"),
                    ("P7-2", "BAA10Y 过去 63 天走阔 → 下个月 HC 更赚？"),
                    ("P7-3", "HC 自己过去 12 个月的正负号 → 下个月同号？"),
                ]
            ],
            "表 7　三次看未来收益的检验（只读训练期，到 2021-12-31；每次只跑一次）",
            "目标都是 HC 之后 21 个交易日的收益。没有一个能和噪声分开。2026-12-24 更正：账本那次把交易日数当成了行数。t 一列先写改对后的值，括号里是账本当时记的；概率也按改对后的 t；“校正后”一列仍是账本当时记的。",
        ),
        [0, 1, 2, 3, 5],
    )
    prov = tbl(
        ["是什么", "类型", "什么时候做的", "数据到"],
        [
            [
                "模块 HC 和链条检验",
                "新跑的描述",
                "2026-12-19",
                "2021-12-31",
            ],
            [
                "账 A（R1 原样）、账 B（R1 换 HC）",
                "新跑的描述性对照，不是试验；A 和以前记录的 R1 每天的差别小到可以不计",
                "2026-12-19",
                "2021-12-31",
            ],
            ["三次看收益", "看未来收益的检验", "2026-12-19", "2021-12-31"],
            ["参数邻域", "事后加的描述，不改任何设定", "2026-12-19", "2021-12-31"],
            [
                "信用模块 M-062、久期模块 M-061",
                "重读以前保存的日收益（2026-12-16 的运行）",
                "2026-12-16",
                "2021-12-31",
            ],
        ],
        "表 0　每个数字从哪来",
    )

    n_h = notation(
        [
            [
                "x<sub>f,t</sub>",
                "x 下标 f、t",
                "基金 f 在第 t 天的超额收益（总收益减当天现金收益）",
                "日收益",
                "LQD 2020-03-17：约 −5%",
            ],
            ["f", "f", "哪只信用基金：LQD（投资级）或 HYG（高收益）", "—", "LQD"],
            ["m", "m", "第 m 个月的月末那天", "日期", "2020-01-31"],
            [
                "h<sub>f,m</sub>",
                "h 下标 f、m",
                "对冲比例：过去 252 个交易日 x<sub>f</sub> 对 x<sub>IEF</sub> 回归的斜率（贝塔），在月末 m 定、下个月用",
                "倍",
                f"2020-01-31：LQD {ex['h_LQD']:.3f}，HYG {ex['h_HYG']:.3f}",
            ],
            [
                "u<sub>f,t</sub>",
                "u 下标 f、t",
                "对冲后的腿：基金超额收益减 h 倍 IEF 超额收益，只剩利差的部分",
                "日收益",
                "—",
            ],
            ["Cov, Var", "协方差、方差", "两条收益一起动的程度；一条自己动的程度", "—", "—"],
        ]
    )
    n_w = notation(
        [
            [
                "σ̂<sub>f</sub>",
                "西格玛帽 下标 f",
                "对冲后的腿 f 在过去 63 个交易日的波动（用当月的 h 算）",
                "年化 %",
                "—",
            ],
            ["a<sub>f</sub>", "a 下标 f", "两条腿的等风险权重，加起来是 1", "比例", "—"],
            ["c<sub>m</sub>", "c 下标 m", "整对的放大倍数：0.10 除以整对过去 63 天的波动", "倍", "—"],
            [
                "w<sub>LQD</sub>, w<sub>HYG</sub>, w<sub>IEF</sub>",
                "w 下标",
                "HC 在月末 m 定下、下个月持有的仓位（占资本），IEF 为负 = 做空",
                "占资本",
                f"2020-01-31：LQD {ex['w_LQD']:.2f}、HYG {ex['w_HYG']:.2f}、IEF {ex['w_IEF']:.2f}（总仓位 {gross.loc['2020-01-31']:.1f} 倍）",
            ],
            [
                "r<sup>HC</sup><sub>t</sub>",
                "r 上标 HC 下标 t",
                "HC 第 t 天的收益：月末仓位乘当天的超额收益",
                "日收益",
                "2020-02-19 至 03-23 累计 −46.0%",
            ],
        ]
    )

    A, B = N["book_whole"]["A"]["2010-2021"], N["book_whole"]["B"]["2010-2021"]
    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:22px}h2{font-size:18px;margin-top:28px;border-bottom:1px solid #ddd}table{border-collapse:collapse;margin:6px 0;font-size:13px}
td,th{border:1px solid #ddd;padding:4px 8px;vertical-align:top}th{background:#f6f6f6}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12.5px;color:#555}
.box{background:#f4f8ff;border-left:4px solid #1f77b4;padding:8px 14px}.toc{background:#fafafa;border:1px solid #eee;padding:8px 14px;font-size:13.5px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}.f{background:#fff;padding:6px 10px;font-family:Menlo,monospace;font-size:13.5px}"""
    html = f"""<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8"><title>IDEA-100 买信用债、卖掉利率风险：数据探索</title>
<style>{css}</style>{plotly_script()}</head><body>
<h1>买信用债，同时卖掉它里面的利率风险，剩下的利差值不值得拿（IDEA-100）</h1>
<p class='note'>2026-12-19 · 数据只读到 2021 年底 · 计划写在读数据之前</p>
<div class='toc'><b>目录</b>　1. 结论 · 2. 怎么做的（公式与符号说明，例子）· 3. 模块 HC 本身（图 1、表 4、图 3）· 4. 经济链条（表 1）· 5. 换进账里（图 2、表 5、表 2）· 6. 失败条件（表 3）· 7. 参数邻域（表 6）· 8. 三次看未来收益（表 7）· 9. 历史：当时怎么估达标的机会 · 10. 其他现象（看到的，没检验）· 11. 下一步</div>
<h2>1. 结论</h2>
<div class='box'><p>（研究员当时的建议是继续做正式检验，后来没有采用；这张卡已关闭。）</p><p>做多信用债基金、按利率贝塔做空国债（模块 HC），确实把利率水平拿掉了（对 IEF 的贝塔 −0.07），也赚到一个利差溢价，但很小：2003-08 至 2021-12 年均 +2.5%，夏普 0.15，和零分不开（t 0.65；t 是离零有几个误差，2 以上才算看得清）。这是把仓位放大到 10% 波动的做法；不放大、两条腿等额的做法，同一段日子夏普 0.45，t 2.19。</p>
<p>把它换进 R1 替代久期模块，组合反而更好（夏普 {B['sharpe']:.2f} 对 {A['sharpe']:.2f}，最大回撤 {pc(B['max_dd'])} 对 {pc(A['max_dd'])}，2010–2021），和卡片担心的相反；但这只是描述，夏普差 0.11，只有约 0.7 个误差。</p></div>
<p><b>关键证据。</b>① HC 夏普 0.15（t 0.65），而 HYG 单独对冲后夏普 0.57（t 2.43）。② SPY 最差 23 个月 HC 平均 −5.2%/月，五个崩盘窗口全亏，新冠窗口 −46%。③ 对 IEF 贝塔 −0.07，对比 LQD 不对冲 0.66。④ 和信用模块日相关 0.86。⑤ 账 B 在 4/5 个崩盘窗口回撤比 A 浅。</p>
<p><b>学到了什么。</b>“拿掉国债就拿掉了崩盘对冲”这个担心，在 R1 里没有发生：趋势分在下跌时会把 HC 的多头腿（连同它的 IEF 空头）一起砍掉，波动倒数配权也给 HC 比久期模块更小的份额。真正的问题在模块本身：按 63 天波动放大一个会跳的利差，平静时杠杆很高（2020-01 总仓位 5.5 倍），正好在跳之前。</p>
<h2>2. 怎么做的</h2>
<ol><li><b>样本。</b>LQD、IEF 2002-07 起，HYG 2007-04 起（yfinance 日线总收益，全程只用一家的数据）；现金是三个月国库券 DTB3（按发布日）。HC 从 2003-08 开始（要先攒一年数据算贝塔），2008-04 以前只有 LQD 一条腿。</li>
<li><b>每个月末定对冲比例</b>：每只基金对 IEF 做过去 252 天的回归，斜率就是要做空多少 IEF。</li>
<div class='f'>h<sub>f,m</sub> = Cov(x<sub>f</sub>, x<sub>IEF</sub>) / Var(x<sub>IEF</sub>)（过去 252 个交易日，截至月末 m）；　u<sub>f,t</sub> = x<sub>f,t</sub> − h<sub>f,m</sub> · x<sub>IEF,t</sub>（t 在 m 的下一个月）</div>{n_h}
<li><b>两条腿等风险，整对放大到 10% 波动</b>，都只用月末以前的数据：</li>
<div class='f'>a<sub>f</sub> = (1/σ̂<sub>f</sub>) / Σ<sub>g</sub>(1/σ̂<sub>g</sub>)；　c<sub>m</sub> = 0.10 / σ̂<sub>对</sub>；　w<sub>f</sub> = c<sub>m</sub>·a<sub>f</sub>，　w<sub>IEF</sub> = −Σ<sub>f</sub> w<sub>f</sub>·h<sub>f,m</sub>；　r<sup>HC</sup><sub>t</sub> = Σ<sub>f</sub> w<sub>f</sub>·x<sub>f,t</sub> + w<sub>IEF</sub>·x<sub>IEF,t</sub></div>{n_w}
<p><b>算一遍（2020-01-31）：</b>h<sub>LQD</sub> = {ex['h_LQD']:.3f}，h<sub>HYG</sub> = {ex['h_HYG']:.3f}（HYG 平时和国债反着走，所以“对冲”它反而要买 IEF）。整对过去 63 天很平静，放大后 w<sub>LQD</sub> = {ex['w_LQD']:.2f}、w<sub>HYG</sub> = {ex['w_HYG']:.2f}；w<sub>IEF</sub> = −({ex['w_LQD']:.2f}×{ex['h_LQD']:.3f} + {ex['w_HYG']:.2f}×({ex['h_HYG']:.3f})) = {ex['w_IEF']:.2f}。总仓位 {gross.loc['2020-01-31']:.1f} 倍。2 月 19 日到 3 月 23 日 HC 亏了 46%。</p>
<li><b>换进账里。</b>账 A 用原来的代码重算 R1（分模块的底仓）（五个模块按过去 252 天波动倒数配，每年一次；然后 10% 水平、1.5 倍总仓位上限、趋势分、STRESS、回撤分级），先核对过：它和以前存下的 R1 每天的差别小到可以不计，才读账 B。账 B 只把久期模块的收益流和持仓换成 HC：趋势分作用在 LQD、HYG 多头腿上，IEF 空头跟着它对冲的那条腿一起缩放；STRESS 发作时 HC 整对平仓到现金，信用模块照旧。</li>
<li><b>检验。</b>表 1 每一行的“预期”和“不成立的条件”都是计划里事先写好的；月度统计用 Newey-West（3 阶）。三次预测性观察只读训练期。</li></ol>
<p class='note'>利差序列：ICE BofA 的期权调整利差（BAMLC0A0CM、BAMLH0A0HYM2）手上没有，FRED 现在也只给 2023-12-18 以后的（2026-12-19 查过），盖不住 2003–2021，所以按计划改用穆迪 BAA10Y（Baa 收益率减十年期国债，1986 年起每日）。它是收益率利差，不是期权调整利差，也只有投资级。</p>
<h2>3. 模块 HC 本身</h2>{c1}
<p class='note'>怎么看：红线（HC）在 2007–08、2020-03 两次大跌，平时慢慢涨；和橙线（不对冲的信用模块）形状很像，但没有 2008 年底和 2020 年 3 月国债大涨带来的那部分。持仓面板里 IEF 是负的（做空），HYG 那条腿常常让 IEF 空头变小。</p>
<p><b>同样波动下：</b>原样看 SPY 涨得最多。调到同样 10% 波动后，60/40 最好（1 元变 3.73 元，SPY 2.69 元），HC 只有 1.20 元。</p>
{fig3}
<h2>4. 经济链条</h2>{t1}
<h2>5. 换进账里：R1 原样 vs R1 换 HC</h2>{c2}<p><b>同样波动下：</b>原样看 SPY 涨得最多。调到同样 10% 波动后，60/40 最好（1 元变 3.61 元，SPY 2.72 元）；换成 HC 的账是 2.11 元，比原样的 R1（1.85 元）好一些，但还是比不上 60/40。</p>{t2}
<h2>6. 失败条件</h2>{t3}
<h2>7. 参数邻域</h2>{t6}
<p>计划的格子（252 天对冲，63 天波动）是九个里最弱的；没有一个格子的 t 到 2。说明 HC 弱不是挑错了参数，而是这个形式本身（见第 10 节第 1 条）。</p>
<h2>8. 三次看未来收益</h2>{t7}
<h2>9. 历史：当时怎么估达标的机会（这个办法已经不用了）</h2>
<details><summary>点开看</summary><p><b>2026-12-23 补记：</b>按算出来的通过概率决定跑不跑，这个做法 2026-12-21 已废除，这一节只作历史。量出来的结果仍然对它不利：放进账里夏普只多 0.10 到 0.11，要求约 0.30；溢价的 t 只有 0.65；新冠那次下跌里换进去的账亏得多还是少，要看算到哪天：算到 3 月 23 日多亏约 2 个百分点（−2.35% 对 −0.42%），算到 3 月 18 日反而少亏（−3.50% 对 −4.26%）。</p>
<p>HC 单独：18.4 年夏普 0.15，t 0.65；要 t 到 2 需要夏普约 0.47。当时还估过：若真实夏普 0.3，12 个测试年的正式检验 t 约 1.0，P(t ≥ 2) 约 17%；这个机会现在不再当理由。放进账里：梯子的晋级线是夏普提高 ≥ 2 个标准误，标准误 = √(2(1−ρ)/12)，ρ = 0.86 时为 0.153，所以要提高 0.31；这次描述看到的是 0.11。</p></details>
<h2>10. 其他现象（看到的，没检验，不改本次结论）</h2>
<ol><li><b>波动缩放可能吃掉了溢价。</b>不缩放、两条腿等名义的对冲利差（2008-05 起）夏普 0.55，t 2.31，新冠窗口 −18%；HC 是 −46%。按过去 63 天放大会跳的东西，平静时杠杆到 5 倍。值得一张卡：固定名义或按长窗口/利差水平定规模的对冲信用。</li>
<li><b>HYG 的利率贝塔是负的</b>（中位数 −0.35）：高收益债更像股票。只对冲 LQD、HYG 不对冲（或干脆只留 HYG 的利差）可能更干净。</li>
<li><b>HC 和 STRESS（M-066）日相关 −0.67。</b>STRESS 在警报时卖信用买国债，正好在 HC 最亏的时候赚，两者放在一起可能互补。</li>
<li><b>利差值的方向对，但弱：</b>第一次看收益 IC 0.15（t 值 0.62；2026-12-24 更正：账本记的是 0.68，那次把交易日数当成了行数），和 Asvanunt–Richardson 说的方向一致；第二次看收益（走阔后溢价更大）完全没有。</li>
<li><b>ZN 期货对冲和 IEF 对冲几乎一样</b>（相关 0.979），做空 ETF 不方便时可以用期货。</li></ol>
<h2>11. 下一步</h2>
<p>这张卡已关闭。如果以后再看，更值得的是第 10 节第 1 条的形式（不按 63 天波动放大），那要先写新卡、新计划。不需要新数据。</p>
<h2>数字从哪来</h2><details><summary>出处（给研究员看）</summary>{prov}
<p class='note'>假设：HC 和两个模块的曲线不扣成本、不扣做空费（手上没有融券费的数据）；账 A、B 扣成本（下一个开盘成交，成本同底仓，杠杆付现金 + 1.5%）；SPY 和 60/40 不扣成本。月末定仓，下个月持有。权重只用当天收盘及以前的数据。</p></details>
</body></html>"""
    (HERE / "2026-12-19_IDEA-100_久期对冲信用利差_数据探索.html").write_text(html, encoding="utf-8")
    print("wrote", HERE / "2026-12-19_IDEA-100_久期对冲信用利差_数据探索.html")


if __name__ == "__main__":
    main()
