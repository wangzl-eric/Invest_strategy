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
from knowledge.shared.table_fold import short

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
            "LQD、HYG 各拿一半，做空 IEF 抵掉利率；不放大",
            "#2ca02c",
            main=True,
            excess=True,
        ),
        "V1": BookSpec(
            "M-116 HC：等风险，按 63 天波动放大到 10%",
            "投资级和高收益债风险各半，再放大到 10% 波动",
            "#d62728",
            excess=True,
        ),
        "V2": BookSpec(
            "M-123 HC，波动改按 252 天估", "同上，波动改看过去 252 天", "#ff7f0e", excess=True
        ),
        "V3": BookSpec(
            "M-124 HC，多头名义上限 1 倍", "同上，但 LQD 加 HYG 不超过资本 1 倍", "#1f77b4", excess=True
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
            ("2008-05 起", "2008-05-01"),
            ("2015 起", "2015-01-02"),
        ],
        element_id="c1",
        fig_label="图 1",
        table_label="表 4",
        caption="2003-08 至 2021-12，1 元的增长；2022 年以后一天也没读。每条线都事后乘了一个常数，使它在 2008-05 至 2021-12 的波动是 10%，只为放在同一尺度上比较；夏普不受影响。收益是比三个月国库券多赚的部分，不扣成本和做空费。最下面一格是“放大到 10% 波动”那个版本每个月末定下、下个月拿的仓位，占资本 %（没乘那个常数）：IEF 为负是做空。",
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
    fig2 = f"""<p class='cap'>图 2　总仓位（多空绝对值之和，占资本倍数），每个月末；灰带是五次大跌</p><div id='f2' style='height:330px'></div>
<script>(function(){{const d={pay};const sh=d.w.map(w=>({{type:'rect',xref:'x',yref:'paper',x0:w[0],x1:w[1],y0:0,y1:1,fillcolor:'#ddd',opacity:0.5,line:{{width:0}}}}));
Plotly.newPlot('f2',[{{x:d.x,y:d.g1,name:'放大到 10% 波动',line:{{color:'#d62728'}}}},{{x:d.x,y:d.g0,name:'不放大',line:{{color:'#2ca02c'}}}}],{{margin:{{t:10}},shapes:sh,yaxis:{{title:{{text:'总仓位（倍）'}}}},legend:{{orientation:'h'}},hovermode:'x unified'}},{{responsive:true}});}})();</script>
<p class='note'>2003-08 至 2021-12。2008-04 以前只有 LQD。红线在平静的时候到 4 到 7 倍，绿线一直在 1 倍多：平时借的钱就差在这里。</p>"""

    # ------------------------------------------------------------------ tables
    name = {
        "V0": "不放大，各拿一半",
        "V1": "放大到 10% 波动（看 63 天）",
        "V2": "放大到 10% 波动（看 252 天）",
        "V3": "放大，但最多 1 倍",
        "VW": "不放大，风险各半（只作对照）",
    }
    t1 = short(
        tbl(
            ["做法", "一年赚", "波动", "夏普", "t", "最大回撤", "平均/最大总仓位", "一年换手", "过线的机会（历史）"],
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
            "表 3　五种做法，2008-05 至 2021-12（164 个月），不扣成本，原来的仓位",
            "看夏普和总仓位两列：平时借钱越多，夏普越低。t 是平均收益相当于平常晃动的几倍，2 以上才算看得清。最后一列是假设以后和这段一样好，再检验 4 年 t 到 2 的机会；当时的线是 0.10（历史：这条线 2026-12-21 取消）。",
        ),
        [0, 1, 2, 3, 4, 5, 6],
    )
    t2 = tbl(
        ["看过去多少天的波动", "21", "63（计划）", "126", "252", "504"],
        [
            ["夏普（t）"]
            + [
                f"{N['estimator_window'][w]['sharpe']:.2f}（{N['estimator_window'][w]['nw_t']:.2f}）"
                for w in ("21", "63", "126", "252", "504")
            ],
            ["过线的机会（历史）"]
            + [
                f"{N['estimator_window'][w]['P_pass_2022']:.2f}"
                for w in ("21", "63", "126", "252", "504")
            ],
        ],
        "表 5　换一换：放大到 10% 波动时，看多少天的波动",
    )
    t2b = tbl(
        ["最多拿几倍", "0.5", "1.0（计划）", "1.5", "2.0", "3.0"],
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
            ["过线的机会（历史）"]
            + [
                f"{N['long_cap'][c]['P_pass_2022']:.2f}"
                for c in ("0.5", "1.0", "1.5", "2.0", "3.0")
            ],
        ],
        "表 6　换一换：放大，但设一个上限",
    )
    hn = res["D5_hedge"]["V0_hedge_window"]
    t2c = tbl(
        ["用多少天算要做空多少国债", "126", "252（计划）", "504"],
        [
            ["不放大：夏普（t）"]
            + [
                f"{hn[w]['sharpe']:.2f}（{hn[w]['nw_t']:.2f}）"
                for w in ("126", "252", "504")
            ]
        ],
        "表 7　换一换：不放大时，用多少天算对冲",
    )
    d3 = res["D3_estimate_lags"]
    d4 = res["D4_leverage"]
    d5 = res["D5_hedge"]["beta_on_IEF_monthly"]
    d6 = res["D6_crash_windows"]
    e1, f1 = res["D1_early_LQD_only"], res["D1_full_2003"]
    t4 = tbl(
        ["可能的原因", "看什么", "看到的", "是不是"],
        [
            [
                "时间段不同",
                "同一段月份比",
                f"“放大”的 0.15 是 2003-08 起算的；同在 2008-05 起它是 {D['V1']['sharpe']:.2f}。2003-08 至 2008-04（只有 LQD）所有做法都弱：不放大 {e1['V0']['sharpe']:.2f}，放大 {e1['V1']['sharpe']:.2f}。2003 起全程，不放大 {f1['V0']['sharpe']:.2f}（t {f1['V0']['nw_t']:.2f}）",
                "解释约 0.08，是一小部分",
            ],
            [
                "各拿一半还是风险各半",
                "都不放大，比两种分法",
                f"各拿一半 {D['V0']['sharpe']:.2f}，风险各半 {D['VW']['sharpe']:.2f}",
                "小",
            ],
            [
                "波动估得太慢",
                "下个月实现波动 ÷ 预测波动，按预测分五组",
                "看 63 天："
                + "、".join(f"{x:.2f}" for x in d3["V1"]["ratio_by_pred_quintile"])
                + f"（中位数 {d3['V1']['ratio_overall_median']:.2f}；实现超过预测两倍的月份 {d3['V1']['share_ratio_above_2'] * 100:.1f}%）；看 252 天："
                + "、".join(f"{x:.2f}" for x in d3["V2"]["ratio_by_pred_quintile"]),
                "<b>不是主因</b>：估计没有系统性低估，看得更久更差，21 到 504 天夏普都在 0.23–0.35",
            ],
            [
                "平时借钱太多",
                "总仓位；进崩盘时的仓位",
                f"放大的平均 {D['V1']['lev_mean']:.1f} 倍、最高 {D['V1']['lev_max']:.1f} 倍；五次大跌开始时 "
                + "、".join(f"{v:.1f}" for v in d4["gross_at_window_start"].values())
                + " 倍（不放大的是 "
                + "、".join(f"{v:.2f}" for v in d4["V0_gross_at_window_start"].values())
                + "）",
                "<b>主因</b>",
            ],
            [
                "平时借钱太多（事后再看）",
                "放大的拿的信用债是不放大的几倍：大跌开始时 / 之后半年",
                "；".join(
                    f"{kk} {v['V1_over_V0_at_start']:.1f} / {v['V1_over_V0_6_month_ends_after_mean']:.2f}"
                    for kk, v in ph.items()
                    if isinstance(v, dict)
                )
                + f"；平时中位数 {ph['V1_over_V0_median_2008_05_2021']:.2f}",
                "崩盘前加满，崩盘后（2008、2020）反而比不放大的少：吃了跌，错过反弹",
            ],
            [
                "利率没对冲干净",
                "对国债的敏感度，前后两半",
                f"不放大 {d5['V0']['2008-05..2014-12']:+.2f} / {d5['V0']['2015-01..2021-12']:+.2f}；放大 {d5['V1']['2008-05..2014-12']:+.2f} / {d5['V1']['2015-01..2021-12']:+.2f}",
                "有一点：借钱把高收益债没对冲干净的利率部分也放大了；用多少天算影响不大（表 7）",
            ],
            [
                "大跌时亏得多",
                "五次大跌里和其余时间各赚多少",
                f"大跌里 不放大 {d6['V0']['sum_log_in_windows']:+.2f}、放大 {d6['V1']['sum_log_in_windows']:+.2f}；其余时间 不放大 {d6['V0']['sum_log_outside']:+.2f}、放大 {d6['V1']['sum_log_outside']:+.2f}；去掉大跌后夏普 不放大 {d6['V0']['sharpe_ex_windows']:.2f}、放大 {d6['V1']['sharpe_ex_windows']:.2f}",
                "差距在大跌里：平时多赚 1.6 倍，崩盘多亏 2.7 倍",
            ],
        ],
        "表 1　哪里出了问题（都是描述，不是检验）",
    )
    t5 = tbl(
        ["大跌"] + [name[v] for v in ("V0", "V1", "V2", "V3")],
        [
            [kk] + [pc(d6[v]["windows"][kk]) for v in ("V0", "V1", "V2", "V3")]
            for kk in WCN
        ],
        "表 2　五次大跌里各赚多少（原来的仓位）",
    )
    prov = tbl(
        ["是什么", "类型", "什么时候做的", "数据到"],
        [
            [
                "五种做法和表 1、表 2 的描述",
                "新跑，不算试验；“放大到 10% 波动”和上次存的结果一样",
                "2026-12-19",
                "2021-12-31",
            ],
            [
                "大跌前后各拿几倍",
                "事后加的描述，不改任何设定",
                "2026-12-19",
                "2021-12-31",
            ],
            [
                "t 2.31",
                "上一份报告里先看到，这里重算：夏普 0.547，t 2.307，一样",
                "2026-12-19",
                "2021-12-31",
            ],
        ],
        "表 8　每个数字从哪来",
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
    html = f"""<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8"><title>IDEA-100 公司债的溢价，为什么放大以后更差</title>
<style>{css}</style>{plotly_script()}</head><body>
<h1>公司债那点溢价，为什么放大以后反而更差？平时借钱太多（IDEA-100）</h1>
<p class='note'>2026-12-19 · 2003 至 2021 年，2022 年以后没有读。都不扣交易成本和做空费。</p>
<div class='box'><p class='note'>后来（2026-12-19 晚）：没有再检验，卡关闭了；原因见同一张卡的回测页。</p>
<p><b>变差是因为平时借钱太多，不是波动估得慢。</b></p>
<p>买公司债、做空同样久期的国债，剩下的利差平时一年只有 2% 到 4% 的波动。要放大到 10%，平均得拿 {v1['lev_mean']:.1f} 倍的仓位。五次大跌开始时，它拿的是“不放大”的 2.6 到 5.4 倍；2008 和 2020 年大跌之后的半年，反而拿得更少。所以跌的时候全吃到，反弹时又没赶上。</p>
<p>不放大、各拿一半，2008-05 至 2021-12 的夏普是 {v0['sharpe']:.2f}，t 是 {v0['nw_t']:.2f}（t 是平均收益相当于平常晃动的几倍，2 以上才算看得清）；放大到 10% 波动只有 {v1['sharpe']:.2f}。换成看得更久的波动没有改善，加一个 1 倍的上限回到 0.44。</p>
<p>“放大有害”是从这些数据里看出来的，所以这个 {v0['sharpe']:.2f} 偏乐观。它赚的仍是怕大跌的钱：2008 年大跌亏 17%，2020 年亏 18%，最深一次跌 {pc(v0['max_dd'])[1:]}。</p></div>
<h2>1. 哪里出了问题</h2>
<p>六个可能的原因逐个看过，主要是第四个：平时借钱太多。</p>
{t4}{fig2}{t5}
<p><b>道理。</b>公司债的溢价在利差刚走阔之后最高。利差和波动一起上，所以“把波动固定在 10%”恰好在溢价高时减仓，在利差最窄、溢价最薄的平静期加到 4 到 7 倍。这只是对 14 年数据的读法，不是检验。</p>
<h2>2. 五种做法放在一起</h2>{t1}{c1}
<p class='note'>怎么看图 1：绿线（不放大）和蓝线（最多 1 倍）形状接近；红线（放大到 10% 波动）平时涨得快，每次大跌都跌得深。最下面一格里，2017–2019 年 LQD 和 HYG 加起来常在 500% 以上。</p>
<h2>3. 换几种设定，结论不变</h2>
<p>放大时看 21 到 504 天的波动，夏普都在 0.23–0.35，没有一个救得回来；上限越松越差（0.45 到 0.25）。不放大时，用 126、252、504 天算对冲，t 都在 2.3 以上，不是挑出来的。</p>
<details><summary>三张换设定的表</summary>{t2}{t2b}{t2c}</details>
<h2>4. 怎么做的</h2>
<p>每个月末，对 LQD（投资级公司债）和 HYG（高收益债）各算一次：过去 252 天里它跟着国债动多少，就做空多少 IEF（7–10 年国债），下个月拿着。各种做法只在“每只基金拿多少”上不同：不放大的各拿一半，再做空相应的国债；放大的先让两只风险各半，再把整对放大到 10% 波动。</p>
<p>比较用 2008-05 至 2021-12，两只基金都在的 164 个月；更早只有 LQD，单独列出。</p>
<details><summary>公式和符号</summary>
<p>V0 是不放大，V1 是放大（看 63 天），V2 是放大（看 252 天），V3 是放大但有上限。</p>
<div class='f'>V0：w<sub>LQD</sub> = w<sub>HYG</sub> = 0.5；　w<sub>IEF</sub> = −Σ<sub>f</sub> w<sub>f</sub>·h<sub>f,m</sub>；　r<sub>t</sub> = Σ<sub>f</sub> w<sub>f</sub>·x<sub>f,t</sub> + w<sub>IEF</sub>·x<sub>IEF,t</sub></div>{n_v0}
<div class='f'>V1/V2：a<sub>f</sub> = (1/σ̂<sup>(n)</sup><sub>f</sub>) / Σ<sub>g</sub>(1/σ̂<sup>(n)</sup><sub>g</sub>)；　c<sub>m</sub> = 0.10 / σ̂<sup>(n)</sup><sub>对</sub>；　w<sub>f</sub> = c<sub>m</sub>·a<sub>f</sub>　（V3 再加 c<sub>m</sub>·Σa<sub>f</sub> ≤ L）</div>{n_v1}
</details>
<h2>5. 当时的建议（历史）</h2>
<p>当时建议把“不放大”的做法定死，用 2022 年以后的数据检验一次。后来放进底仓一看增益太小，没有再检验。</p>
<details><summary>当时定的做法和过线机会的算法</summary>
<ul><li>每个月末 LQD、HYG 各拿资本的 50%，做空相应的 IEF，对冲比例用过去 252 天算。不放大，不借钱。</li>
<li>一次检验：2022-01-03 到最后一天，每月平均多赚的钱 t 到 2 才算过线；不扣成本，成本另列（一年换手 {v0['turnover_a_year']:.2f}）。</li>
<li>过线的机会按这段的夏普算是 {v0['P_pass_2022']:.2f}，打对折只有 0.07；当时的线是 0.10（历史：这条线 2026-12-21 取消）。</li></ul>
<div class='f'>P = Φ(S·√T − 2)，T = 4.0 年</div>{n_p}
</details>
<h2>6. 看到的，没有检验过</h2>
<ol><li>大跌之后波动回落很快，但估出来的波动还很高（实际是估计的 0.64 倍），所以反弹时放大的做法仓位太低。</li>
<li>2015–2021 年，放大的做法对国债的敏感度是 −0.46：高收益债的“对冲”其实是在押利率，放大之后更明显。只对冲投资级、不对冲高收益，或许更干净。</li>
<li>不放大的做法，去掉五次大跌，看上去很好（夏普 1.72），说明风险全在大跌里。放进底仓要和大跌时赚钱的东西配在一起。</li></ol>
<h2>7. 出处</h2>
<details><summary>每个数字从哪来</summary>{prov}</details>
</body></html>"""
    (HERE / "2026-12-19_IDEA-100_久期对冲信用利差_复核.html").write_text(
        html + "\n", encoding="utf-8"
    )
    print("wrote", HERE / "2026-12-19_IDEA-100_久期对冲信用利差_复核.html")


if __name__ == "__main__":
    main()
