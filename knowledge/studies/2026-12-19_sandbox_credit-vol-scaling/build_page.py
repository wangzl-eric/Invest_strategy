# 2026-12-19: created for G169. The owner page 2026-12-19_IDEA-100_久期对冲信用利差_复核.html, in Chinese, from saved results only (no new run).
"""Build ``2026-12-19_IDEA-100_久期对冲信用利差_复核.html`` from ``results/`` (SPY and 60/40 read from the lake to 2021-12-31 with G162's loader).

    DATA_LAKE_ROOT=... PYTHONPATH=. python <this folder>/build_page.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script

HERE = Path(__file__).resolve().parent
R = HERE / "results"
spec = importlib.util.spec_from_file_location("g169_run", HERE / "run.py")
RUN = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RUN)
C = RUN.C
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
    res = json.loads((R / "results.json").read_text())
    ph = json.loads((R / "post_hoc_exposure.json").read_text())
    daily = pd.read_csv(R / "variants_daily.csv.gz", index_col=0, parse_dates=True)
    W = pd.read_csv(
        R / "variants_weights.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    ctx = C.build_context()
    rf = ctx.rf
    spy = ctx.spy
    mix = (0.6 * ctx.ret["SPY"] + 0.4 * ctx.ret["IEF"] - rf).loc[: C.TRAIN_END]
    a, b = RUN.DEC
    D, N = res["decision"], res["neighbourhood"]
    ex = W.loc["V1"].loc["2020-01-31"]
    ex0 = W.loc["V0"].loc["2020-01-31"]
    hm = pd.read_csv(
        RUN.G162 / "results" / "hc_monthly.csv", index_col=0, parse_dates=True
    )

    # ------------------------------------------------------------------ 图 1: every variant at 10% realised vol (display)
    raw = pd.DataFrame(
        {
            "V0": daily["V0"],
            "V1": daily["V1"],
            "V2": daily["V2"],
            "V3": daily["V3"],
            "SPY": spy,
            "6040": mix,
        }
    ).loc["2003-08-01" : C.TRAIN_END]
    k = {c: 0.10 / (raw[c].loc[a:b].std() * (252**0.5)) for c in raw}
    m1 = raw.mul(pd.Series(k))
    hold = (W.loc["V1"][["LQD", "HYG", "IEF"]] * 100).reindex(m1.index).ffill().shift(1)
    s1 = {
        "V0": BookSpec(
            "M-122 不缩放的对冲信用对（各一半名义）",
            "LQD、HYG 各 50%，按 252 天贝塔做空 IEF；不做波动缩放",
            "#2ca02c",
            main=True,
            excess=True,
        ),
        "V1": BookSpec(
            "M-116 HC：等风险，按 63 天波动放大到 10%", "G162 的模块，原样", "#d62728", excess=True
        ),
        "V2": BookSpec(
            "M-123 HC，波动改按 252 天估", "同 HC，两步都用 252 天波动", "#ff7f0e", excess=True
        ),
        "V3": BookSpec(
            "M-124 HC，多头名义上限 1 倍", "同 HC，LQD+HYG 合计不超过资本 1 倍", "#1f77b4", excess=True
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
    marks = [(s0, kk) for kk, (s0, _) in C.WINDOWS.items()]
    c1 = book_chart(
        m1,
        s1,
        holdings=hold,
        holdings_book="V1",
        marks=marks,
        presets=[
            ("全程 2003-08", "2003-08-01"),
            ("判定样本 2008-05 起", "2008-05-01"),
            ("2015 起", "2015-01-02"),
        ],
        element_id="c1",
        fig_label="图 1",
        table_label="表 3",
        caption="2003-08 至 2021-12（训练期，DX136；2022 年以后一天也没读）。<b>每条线都事后乘了一个常数，使它在 2008-05 至 2021-12 的实现波动是 10%</b>，只为把形状放在同一尺度上比较，不是可执行的仓位；夏普不受影响。超额收益（减三个月国库券），线性刻度，1 元的增长，不扣成本和做空费。持仓面板是 HC（M-116）每个月末定下、下个月持有的仓位，占资本 %（没乘那个常数）：IEF 为负 = 做空。",
    )

    # ------------------------------------------------------------------ 图 2: gross leverage V0 vs V1
    g0 = W.loc["V0"].abs().sum(axis=1)
    g1 = W.loc["V1"].abs().sum(axis=1)
    pay = json.dumps(
        {
            "x": [d.strftime("%Y-%m-%d") for d in g1.index],
            "g1": g1.round(2).tolist(),
            "g0": g0.reindex(g1.index).round(2).tolist(),
            "w": [[s0, s1_, kk] for kk, (s0, s1_) in C.WINDOWS.items()],
        },
        ensure_ascii=False,
    )
    fig2 = f"""<p class='cap'>图 2　总仓位（多空绝对值之和，占资本倍数），每个月末；灰带是五个崩盘窗口</p><div id='f2' style='height:330px'></div>
<script>(function(){{const d={pay};const sh=d.w.map(w=>({{type:'rect',xref:'x',yref:'paper',x0:w[0],x1:w[1],y0:0,y1:1,fillcolor:'#ddd',opacity:0.5,line:{{width:0}}}}));
Plotly.newPlot('f2',[{{x:d.x,y:d.g1,name:'M-116 HC（按 63 天波动放大到 10%）',line:{{color:'#d62728'}}}},{{x:d.x,y:d.g0,name:'M-122 不缩放',line:{{color:'#2ca02c'}}}}],{{margin:{{t:10}},shapes:sh,yaxis:{{title:{{text:'总仓位（倍，线性）'}}}},legend:{{orientation:'h'}},hovermode:'x unified'}},{{responsive:true}});}})();</script>
<p class='note'>2003-08 至 2021-12。2008-04 以前只有 LQD 一条腿。</p>"""

    # ------------------------------------------------------------------ tables
    name = {
        "V0": "V0 不缩放（M-122）",
        "V1": "V1 HC（M-116）",
        "V2": "V2 慢估计（M-123）",
        "V3": "V3 上限 1 倍（M-124）",
        "VW": "VW 等风险不缩放（诊断用）",
    }
    t1 = tbl(
        ["", "年化", "波动", "夏普", "NW t", "最大回撤", "平均/最大总仓位", "年换手", "2022+ 一次检验过线的概率 P"],
        [
            [
                name[v],
                pc(D[v]["ann_mean"]),
                pc(D[v]["ann_vol"]).lstrip("+"),
                f"{D[v]['sharpe']:.2f}",
                f"{D[v]['nw_t']:.2f}",
                pc(D[v]["max_dd"]),
                f"{D[v]['lev_mean']:.2f} / {D[v]['lev_max']:.1f}",
                f"{D[v]['turnover_a_year']:.2f}",
                f"{D[v]['P_pass_2022']:.2f}",
            ]
            for v in ("V0", "V1", "V2", "V3", "VW")
        ],
        "表 1　五个版本，判定样本 2008-05-01 至 2021-12-31（164 个月），不扣成本，原始仓位（没有事后缩放）",
        "P = Φ(夏普 × √4 − 2)：如果真实夏普就是训练期的夏普，2022 年起跑 4 年、t 达到 2 的概率。线是 0.10（DX130）。",
    )
    t2 = tbl(
        ["估计窗口（天）", "21", "63（计划）", "126", "252", "504"],
        [
            ["夏普（t）"]
            + [
                f"{N['estimator_window'][w]['sharpe']:.2f}（{N['estimator_window'][w]['nw_t']:.2f}）"
                for w in ("21", "63", "126", "252", "504")
            ],
            ["P"]
            + [
                f"{N['estimator_window'][w]['P_pass_2022']:.2f}"
                for w in ("21", "63", "126", "252", "504")
            ],
        ],
        "表 2a　邻域一：HC 的波动估计窗口（两步用同一个窗口），判定样本",
    )
    t2b = tbl(
        ["多头名义上限（倍）", "0.5", "1.0（计划）", "1.5", "2.0", "3.0"],
        [
            ["夏普（t）"]
            + [
                f"{N['long_cap'][c]['sharpe']:.2f}（{N['long_cap'][c]['nw_t']:.2f}）"
                for c in ("0.5", "1.0", "1.5", "2.0", "3.0")
            ],
            ["上限起作用的月份"]
            + [
                f"{N['long_cap'][c]['share_months_capped'] * 100:.0f}%"
                for c in ("0.5", "1.0", "1.5", "2.0", "3.0")
            ],
            ["P"]
            + [
                f"{N['long_cap'][c]['P_pass_2022']:.2f}"
                for c in ("0.5", "1.0", "1.5", "2.0", "3.0")
            ],
        ],
        "表 2b　邻域二：HC 加多头上限",
    )
    hn = res["D5_hedge"]["V0_hedge_window"]
    t2c = tbl(
        ["对冲窗口（天）", "126", "252（计划）", "504"],
        [
            ["V0 夏普（t）"]
            + [
                f"{hn[w]['sharpe']:.2f}（{hn[w]['nw_t']:.2f}）"
                for w in ("126", "252", "504")
            ]
        ],
        "表 2c　邻域三：V0 的对冲窗口",
    )
    d3 = res["D3_estimate_lags"]
    d4 = res["D4_leverage"]
    d5 = res["D5_hedge"]["beta_on_IEF_monthly"]
    d6 = res["D6_crash_windows"]
    e1, f1 = res["D1_early_LQD_only"], res["D1_full_2003"]
    t4 = tbl(
        ["环节", "看什么", "读到的", "判读"],
        [
            [
                "D1 样本",
                "同一段月份比",
                f"HC 的 0.15 是 2003-08 起算的；同在 2008-05 起它是 {D['V1']['sharpe']:.2f}。2003-08 至 2008-04（只有 LQD）所有版本都弱：V0 {e1['V0']['sharpe']:.2f}，V1 {e1['V1']['sharpe']:.2f}。2003 起全程 V0 {f1['V0']['sharpe']:.2f}（t {f1['V0']['nw_t']:.2f}）",
                "解释约 0.08，是一小部分",
            ],
            [
                "D2 权重",
                "等名义 vs 等风险，都不缩放",
                f"V0 {D['V0']['sharpe']:.2f}，VW {D['VW']['sharpe']:.2f}",
                "小",
            ],
            [
                "D3 波动估计滞后",
                "下个月实现波动 ÷ 预测波动，按预测分五组",
                "V1："
                + "、".join(f"{x:.2f}" for x in d3["V1"]["ratio_by_pred_quintile"])
                + f"（中位数 {d3['V1']['ratio_overall_median']:.2f}；实现超过预测两倍的月份 {d3['V1']['share_ratio_above_2'] * 100:.1f}%）；V2："
                + "、".join(f"{x:.2f}" for x in d3["V2"]["ratio_by_pred_quintile"]),
                "<b>不是主因</b>：估计没有系统性低估，慢估计更差，窗口 21–504 天夏普都在 0.23–0.35",
            ],
            [
                "D4 平静时的杠杆",
                "总仓位；进崩盘时的仓位",
                f"V1 平均 {D['V1']['lev_mean']:.1f} 倍、最高 {D['V1']['lev_max']:.1f} 倍；五个窗口开始时 "
                + "、".join(f"{v:.1f}" for v in d4["gross_at_window_start"].values())
                + " 倍（V0 是 "
                + "、".join(f"{v:.2f}" for v in d4["V0_gross_at_window_start"].values())
                + "）",
                "<b>主因</b>",
            ],
            [
                "D4（事后）",
                "V1 的多头是 V0 的几倍：进窗口时 / 之后六个月末",
                "；".join(
                    f"{kk} {v['V1_over_V0_at_start']:.1f} / {v['V1_over_V0_6_month_ends_after_mean']:.2f}"
                    for kk, v in ph.items()
                    if isinstance(v, dict)
                )
                + f"；平时中位数 {ph['V1_over_V0_median_2008_05_2021']:.2f}",
                "崩盘前加满，崩盘后（2008、2020）反而比 V0 少：吃了跌，错过反弹",
            ],
            [
                "D5 贝塔对冲",
                "对 IEF 的月度贝塔，前后两半",
                f"V0 {d5['V0']['2008-05..2014-12']:+.2f} / {d5['V0']['2015-01..2021-12']:+.2f}；V1 {d5['V1']['2008-05..2014-12']:+.2f} / {d5['V1']['2015-01..2021-12']:+.2f}",
                "杠杆放大了 HYG 负贝塔带来的利率漏出；对冲窗口本身稳（表 2c）",
            ],
            [
                "D6 崩盘窗口",
                "五个窗口内外的对数收益之和",
                f"窗口内 V0 {d6['V0']['sum_log_in_windows']:+.2f}、V1 {d6['V1']['sum_log_in_windows']:+.2f}；窗口外 V0 {d6['V0']['sum_log_outside']:+.2f}、V1 {d6['V1']['sum_log_outside']:+.2f}；去掉窗口夏普 V0 {d6['V0']['sharpe_ex_windows']:.2f}、V1 {d6['V1']['sharpe_ex_windows']:.2f}",
                "差距在窗口里：平时多赚 1.6 倍，崩盘多亏 2.7 倍",
            ],
        ],
        "表 4　哪一环出了问题（计划 §3 的 D1–D6，都是描述；五个窗口不是检验）",
    )
    t5 = tbl(
        ["窗口"] + [name[v] for v in ("V0", "V1", "V2", "V3")],
        [
            [kk] + [pc(d6[v]["windows"][kk]) for v in ("V0", "V1", "V2", "V3")]
            for kk in WCN
        ],
        "表 5　五个崩盘窗口里的收益（原始仓位）",
    )
    prov = tbl(
        ["是什么", "类型", "什么时候做的", "数据到"],
        [
            [
                "V0–V3、VW 和诊断 D1–D6（run.py → results/results.json）",
                "新跑的沙盒，不计数（DX136）；V1 与 G162 的 HC 每天差 0.0",
                "2026-12-19",
                "2021-12-31",
            ],
            [
                "前后杠杆比（post_hoc_exposure.py）",
                "事后加的描述，不改任何设定",
                "2026-12-19",
                "2021-12-31",
            ],
            [
                "“2.31”的出处",
                "G162 事后邻域表（PR #341），这里先重算：夏普 0.547，t 2.307，重现",
                "2026-12-19",
                "2021-12-31",
            ],
        ],
        "表 0　每个数字从哪来",
    )
    n_v0 = notation(
        [
            ["x<sub>f,t</sub>", "x 下标 f、t", "基金 f 第 t 天的超额收益（总收益减现金）", "日收益", "—"],
            [
                "h<sub>f,m</sub>",
                "h 下标 f、m",
                "对冲比例：过去 252 天 x<sub>f</sub> 对 x<sub>IEF</sub> 的回归斜率，月末 m 定",
                "倍",
                f"2020-01-31：LQD {hm.loc['2020-01-31', 'h_LQD']:.3f}，HYG {hm.loc['2020-01-31', 'h_HYG']:.3f}",
            ],
            [
                "w<sub>f</sub>",
                "w 下标 f",
                "基金 f 的仓位（占资本）",
                "倍",
                f"V0 在 2020-01-31：LQD {ex0['LQD']:.2f}、HYG {ex0['HYG']:.2f}、IEF {ex0['IEF']:.2f}",
            ],
            [
                "w<sub>IEF</sub>",
                "w 下标 IEF",
                "IEF 的仓位，负 = 做空；等于 −Σ w<sub>f</sub>·h<sub>f,m</sub>",
                "倍",
                f"V0：{ex0['IEF']:.2f}；V1：{ex['IEF']:.2f}",
            ],
        ]
    )
    n_v1 = notation(
        [
            [
                "σ̂<sup>(n)</sup>",
                "西格玛帽 上标 n",
                "过去 n 个交易日算出的年化波动；V1 n = 63，V2 n = 252",
                "年化 %",
                "—",
            ],
            ["a<sub>f</sub>", "a 下标 f", "等风险权重：1/σ̂<sub>f</sub> 归一，加起来是 1", "比例", "—"],
            [
                "c<sub>m</sub>",
                "c 下标 m",
                "放大倍数：0.10 除以整对的预测波动",
                "倍",
                f"V1 在 2020-01-31：LQD {ex['LQD']:.2f}、HYG {ex['HYG']:.2f}（c 约 {ex['LQD'] + ex['HYG']:.1f}）",
            ],
            ["L", "L", "V3 的多头上限：c·Σa<sub>f</sub> ≤ L，计划 L = 1", "倍", "表 2b"],
        ]
    )
    n_p = notation(
        [
            [
                "P",
                "P",
                "如果真实夏普 = 训练期夏普，2022 年起一次 4 年的检验 t ≥ 2 的概率",
                "概率",
                f"V0：{D['V0']['P_pass_2022']:.2f}",
            ],
            ["Φ", "大写 phi", "标准正态分布的累积概率", "—", "Φ(−0.905) = 0.18"],
            ["S", "S", "训练期（判定样本）的年化夏普", "—", f"V0：{D['V0']['sharpe']:.2f}"],
            ["T", "T", "检验年数，计划定为 4.0（2022-01 至 2025-12）", "年", "4.0"],
        ]
    )

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:22px}h2{font-size:18px;margin-top:28px;border-bottom:1px solid #ddd}table{border-collapse:collapse;margin:6px 0;font-size:13px}
td,th{border:1px solid #ddd;padding:4px 8px;vertical-align:top}th{background:#f6f6f6}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12.5px;color:#555}
.box{background:#f4f8ff;border-left:4px solid #1f77b4;padding:8px 14px}.toc{background:#fafafa;border:1px solid #eee;padding:8px 14px;font-size:13.5px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}.f{background:#fff;padding:6px 10px;font-family:Menlo,monospace;font-size:13.5px}"""
    v0, v1 = D["V0"], D["V1"]
    html = f"""<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8"><title>G169 对冲信用：为什么按波动放大反而更差</title>
<style>{css}</style>{plotly_script()}</head><body>
<h1>G169　久期对冲信用（IDEA-100）：为什么按 10% 波动放大反而更差</h1>
<p class='note'>2026-12-19 · 训练期沙盒，不计数（DX136），只读到 2021-12-31 · 计划先提交（6bd59268，2026-12-19 02:59）再看数据 · 研究员会话写；“主管的读法”留给主管</p>
<div class='toc'><b>目录</b>　0. 数字从哪来（表 0）· 1. 结论 · 2. 怎么做的（公式与符号说明）· 3. 参数邻域（表 2a–2c）· 4. 五个版本（表 1、图 1、表 3）· 5. 哪一环出了问题（表 4、图 2、表 5）· 6. 建议冻结的设计 · 7. 其他现象（看到的，没检验）</div>
<h2>0. 数字从哪来</h2>{prov}
<p class='note'>假设：都不扣交易成本和做空费（湖里没有融券费），换手另列（表 1）；月末定仓，下个月持有；权重只用当天收盘及以前的数据。SPY、60/40 不扣成本。</p>
<h2>1. 结论</h2>
<div class='box'><p><b>按计划 §4：建议把 V0（不缩放的对冲信用对）冻结成一个设计，在 2022 年以后跑一次计数检验；跑不跑由主管定。</b>2.31 先重算过：2008-05 至 2021-12 夏普 {v0['sharpe']:.3f}，t {v0['nw_t']:.3f}，重现。V0 的过线概率 P = {v0['P_pass_2022']:.2f}（线 0.10）。</p>
<p><b>HC 弱的原因是平时的杠杆，不是波动估计慢。</b>把一对平时只有 2–4% 波动的利差放大到 10%，平均要 {v1['lev_mean']:.1f} 倍总仓位；在五次崩盘开始时它是 V0 的 2.6–5.4 倍，2008、2020 之后的半年反而比 V0 还少。所以它全额吃了跌，又错过了利差走阔后溢价最高的那段反弹。换慢的估计（V2）不改善（夏普同为 0.23），加多头上限（V3）回到 0.44。</p></div>
<p><b>要注意。</b>“缩放有害”这个想法是从这些数据里看出来的，P = 0.18 偏乐观；按训练夏普打对折，P 只有 0.07。2008-04 以前（只有 LQD）V0 夏普 −0.07。V0 仍是吃崩盘风险的溢价：2008 窗口 −17%，2020 窗口 −18%，最大回撤 {pc(v0['max_dd'])}。</p>
<h2>2. 怎么做的</h2>
<ol><li><b>同一组对冲腿。</b>和 G162 一样：每个月末对每只基金（LQD、HYG）算过去 252 天对 IEF 的贝塔 h，下个月做多基金、做空 h 倍 IEF。各版本只在“每只基金拿多少”上不同。</li>
<div class='f'>V0：w<sub>LQD</sub> = w<sub>HYG</sub> = 0.5；　w<sub>IEF</sub> = −Σ<sub>f</sub> w<sub>f</sub>·h<sub>f,m</sub>；　r<sub>t</sub> = Σ<sub>f</sub> w<sub>f</sub>·x<sub>f,t</sub> + w<sub>IEF</sub>·x<sub>IEF,t</sub></div>{n_v0}
<div class='f'>V1/V2：a<sub>f</sub> = (1/σ̂<sup>(n)</sup><sub>f</sub>) / Σ<sub>g</sub>(1/σ̂<sup>(n)</sup><sub>g</sub>)；　c<sub>m</sub> = 0.10 / σ̂<sup>(n)</sup><sub>对</sub>；　w<sub>f</sub> = c<sub>m</sub>·a<sub>f</sub>　（V3 再加 c<sub>m</sub>·Σa<sub>f</sub> ≤ L）</div>{n_v1}
<li><b>判定样本 2008-05 至 2021-12</b>（两只基金都在，164 个月）；2003-08 至 2008-04 只单独列出，不并入判定。</li>
<li><b>过线概率</b>，计划里先写好：</li>
<div class='f'>P = Φ(S·√T − 2)，T = 4.0 年；P ≥ 0.10 且能说出经济原因 → 提议冻结设计；否则建议关卡片</div>{n_p}
<li><b>诊断</b>：样本、权重、波动估计滞后、平时杠杆、贝塔对冲、崩盘窗口，六环逐一看（表 4）。</li></ol>
<h2>3. 参数邻域（先看邻域，再下负面结论）</h2>{t2}{t2b}{t2c}
<p>HC 的估计窗口从 21 到 504 天，夏普都在 0.23–0.35，没有一个窗口救得回来；多头上限越松越差（0.45 → 0.25），单调。V0 的对冲窗口 126/252/504 天 t 都在 2.3 以上，不是挑出来的格子。</p>
<h2>4. 五个版本</h2>{t1}{c1}
<p class='note'>怎么看图 1：绿线（V0）和蓝线（V3）形状接近；红线（HC）平时涨得快，每次崩盘跌得深。持仓面板里 2017–2019 年 HC 的 LQD、HYG 加起来常在 500% 以上。</p>
<h2>5. 哪一环出了问题</h2>{t4}{fig2}{t5}
<p><b>经济上怎么读。</b>信用溢价在利差刚走阔之后最高（Asvanunt 和 Richardson 2017）。利差和波动一起上，所以“恒定波动”规则恰好在溢价高时减仓，在利差最窄、溢价最薄的平静期加到 4–7 倍。这正是波动管理会失效的情形：预期收益随风险一起上升。只要利差和波动一起动，这个关系在样本外也应成立。这只是对 14 年数据的读法，不是检验。</p>
<h2>6. 建议冻结的设计（给主管，未跑）</h2>
<ul><li>每个月末：LQD、HYG 各 50% 资本；IEF −(0.5·h<sub>LQD</sub> + 0.5·h<sub>HYG</sub>)，h 为过去 252 天贝塔。不做波动缩放，多头不借钱。</li>
<li>一次检验：2022-01-03 到数据最后一天，月度超额收益均值的 NW t（3 阶）≥ 2；不扣成本的结果为准，成本另列（年换手 {v0['turnover_a_year']:.2f}）。</li>
<li>把握度：训练夏普下 P = {v0['P_pass_2022']:.2f}，打对折 0.07。计一次试验，family credit。</li></ul>
<h2>7. 其他现象（看到的，没检验，不改本次结论）</h2>
<ol><li>波动预测在最高的那一组月份里偏高（实现 ÷ 预测 0.64）：大跌之后波动回落很快，恒定波动规则在反弹时仓位太低。</li>
<li>2015–2021 年 HC 对 IEF 的贝塔是 −0.46：HYG 的“对冲”其实是在买国债，放大之后成了一个利率多头。只对冲 LQD、HYG 不对冲，或许更干净。</li>
<li>V0 去掉五个窗口后夏普 1.72：几乎全部的风险都在崩盘里，放进底仓仍然要和崩盘时赚钱的东西配在一起（G162 看到它和 STRESS 日相关 −0.67）。</li></ol>
</body></html>"""
    (HERE / "2026-12-19_IDEA-100_久期对冲信用利差_复核.html").write_text(
        html + "\n", encoding="utf-8"
    )
    print("wrote", HERE / "2026-12-19_IDEA-100_久期对冲信用利差_复核.html")


if __name__ == "__main__":
    main()
