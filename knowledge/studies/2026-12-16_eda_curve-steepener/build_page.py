"""IDEA-097 EDA page in Chinese (G148): 2026-12-16_IDEA-097_做陡动量替代久期_数据探索.html from the saved results (no look, no new statistic on returns).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-16_eda_curve-steepener/build_page.py``.
Reads eda_results.json, p7_looks.json, results/rest.json and results/daily.csv.gz; the DV01 table re-reads FRED to 2021-12-31.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.notation import notation_table
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("idea097_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

CN_CHECK = {
    "front_end_follows_policy": ("谁在动", "2 年期随政策利率走，10 年期少得多"),
    "easing_underpriced": ("压力", "首次降息时，2 年期定价的降息少于实际"),
    "slope_trend_persistence": ("痕迹", "斜率按月有趋势（6 个月方差比 > 1）"),
    "steepening_in_easing": ("痕迹", "首次降息后 12 个月曲线变陡"),
    "carry_when_inverted": ("失效：倒挂", "倒挂时持有要倒贴"),
    "hiking_flattens": ("失效：加息", "加息周期里曲线变平"),
    "policy_turns": ("失效：政策转向", "政策转向时斜率趋势断掉（计数）"),
    "bear_steepening": ("失效：高通胀", "高通胀时熊陡（斜率随 10 年期上行）"),
    "zlb_pins_front": ("失效：零利率", "零利率时 2 年期不动，斜率只跟 10 年期"),
    "fred_vs_futures": ("痕迹", "FRED 构造与 ZT/ZN 期货构造一致"),
    "level_neutral": ("收益", "按 DV01 中性后，几乎不带利率水平或股票风险"),
}
#: each check's numbers in words, in the order of the table
CN_NUMBERS = {
    "front_end_follows_policy": "政策利率动 1，2 年期动 {beta_DGS2:.3f}（误差 {se_DGS2:.3f}），10 年期动 {beta_DGS10:.3f}（误差 {se_DGS10:.3f}）；{n_6m_windows} 个半年",
    "easing_underpriced": "{of} 次里 {more_easing_than_priced} 次，实际降得比定价多",
    "slope_trend_persistence": "{VR6:.3f}（延续的话应大于 1；离 1 有 {z_robust:.2f} 个误差）；{months} 个月",
    "steepening_in_easing": "{of} 次里 {steepened} 次变陡",
    "carry_when_inverted": "10% 波动下，光拿着每年：倒挂时 {carry_inverted:+.2%}，其余时间 {carry_other:+.2%}；倒挂 {days_inverted} 天",
    "hiking_flattens": "6 个月里长短利差平均变：加息时 {mean_6m_change_hiking:+.3f} 个百分点，其余时间 {mean_6m_change_other:+.3f}；加息 {hiking_months} 个月，信号有 {mean_share_flattener:.0%} 的时间做平",
    "policy_turns": "政策转向 {turns} 次，{signal_agrees_within_3m_share:.0%} 的转向后 3 个月内信号跟上",
    "bear_steepening": "长短利差和 10 年期利率的相关：高通胀时 {corr_high_inflation:+.3f}，其余时间 {corr_other:+.3f}；高通胀 {months_high} 个月",
    "zlb_pins_front": "2 年期能解释长短利差变化的几成：零利率时 {R2_zero_rates:.1%}，其余时间 {R2_other:.1%}；零利率 {months_zlb} 个月",
    "fred_vs_futures": "和期货的相关：按日 {corr_daily_futures:.3f}，按月 {corr_monthly_futures:.2f}（{first} 起 {days} 天）；和两只国债基金的相关：按日 {corr_daily_etf_shy_ief:.3f}，按月 {corr_monthly_etf_shy_ief:.3f}；期货的波动是它的 {vol_ratio_futures_over_fred:.3f} 倍",
    "level_neutral": "7-10 年国债（IEF）动 1，它动 {beta_IEF:.2f}（误差 {se_IEF:.3f}）；股票（SPY）动 1，它动 {beta_SPY:.3f}（误差 {se_SPY:.3f}）；{months} 个月",
}
CN_STATUS = {"holds": "成立", "refuted": "<b>不成立</b>", "undecided": "说不清"}


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def dv01_rows(ctx):
    y = ctx.y
    rows = []
    for d in [
        "1981-08-31",
        "2000-05-31",
        "2007-08-31",
        "2012-06-29",
        "2019-07-31",
        "2021-12-31",
    ]:
        t = y.index[y.index <= d][-1]
        y2, y5, y10 = y.loc[t, "DGS2"], y.loc[t, "DGS5"], y.loc[t, "DGS10"]
        d2, d10 = float(C.par_duration(2, y2)), float(C.par_duration(10, y10))
        d7 = float(C.par_duration(7, y5 + 0.4 * (y10 - y5)))
        zt_dv01 = 200_000 * d2 * 1e-4  # ZT face USD 200k
        zn_dv01 = 100_000 * d7 * 1e-4  # ZN face USD 100k
        k = ctx.k.loc[:t].dropna()
        rows.append(
            [
                t.date(),
                f"{y2 * 100:.2f}% / {y10 * 100:.2f}%",
                f"{d2:.2f}",
                f"{d10:.2f}",
                f"{d10 / d2:.2f}",
                f"{1e4 / (d2 * 1e-4) / 1e6:.1f} / {1e4 / (d10 * 1e-4) / 1e6:.1f}",
                f"{zt_dv01:.1f} / {zn_dv01:.1f}",
                f"{zn_dv01 / zt_dv01:.2f}",
                f"{k.iloc[-1]:.1f}" if len(k) else "—",
            ]
        )
    return rows


def notation_rows(ctx):
    """符号说明 rows with real numbers on 2019-07-31 (G158)."""
    t = pd.Timestamp("2019-07-31")
    y, D, fred = ctx.y, ctx.D, ctx.fred
    y2, y10, y3m = (100 * y.loc[t, c] for c in ("DGS2", "DGS10", "DTB3"))
    u = pd.Timestamp(
        "2019-08-01"
    )  # the next session: yields moved, so the leg returns are not ~0
    tp = y.index[y.index < u][-1]
    k = float(ctx.k.loc[u])  # set at the 2019-07 month-end, used from 2019-08-01
    dy2, dy10 = (
        y.loc[u, "DGS2"] - y.loc[tp, "DGS2"],
        y.loc[u, "DGS10"] - y.loc[tp, "DGS10"],
    )
    r2 = (y.loc[tp, "DGS2"] - y.loc[tp, "DTB3"]) / C.TD - D.loc[tp, "D2"] * dy2
    r10 = (y.loc[tp, "DGS10"] - y.loc[tp, "DTB3"]) / C.TD - D.loc[tp, "D10"] * dy10
    d2, d10 = D.loc[t, "D2"], D.loc[t, "D10"]
    s = fred["DGS10"] - fred["DGS2"]
    ago = s.index[s.index <= t][-1 - 126]
    sig = 1 if s.loc[t] > s.loc[ago] else -1
    dff = fred["DFF"]
    dchg = dff.loc[t] - dff.loc[ago]
    return [
        (
            "s_t",
            "s 下标 t",
            "第 t 天的曲线斜率：10 年期收益率减 2 年期收益率；月末那天记作 s_m",
            "百分点",
            f"2019-07-31：{y10:.2f} − {y2:.2f} = {y10 - y2:.2f}",
        ),
        (
            "y^n_t",
            "y 上标 n、下标 t",
            "第 t 天 n 年期国债收益率（FRED 恒定期限 DGS2、DGS10）；上标 n 是期限，不是 n 次方",
            "年化 %",
            f"2019-07-31：y² = {y2:.2f}%，y¹⁰ = {y10:.2f}%",
        ),
        (
            "y^{3m}_t",
            "y 上标 3m",
            "3 个月国库券收益率（DTB3），持有债券的资金成本",
            "年化 %",
            f"2019-07-31：{y3m:.2f}%",
        ),
        (
            r"\Delta y^n_t",
            "delta y",
            "n 年期收益率当天变了多少",
            "小数（0.0001 = 1 个基点）",
            f"2019-08-01：2 年期 {1e4 * dy2:+.0f} 个基点，10 年期 {1e4 * dy10:+.0f} 个基点",
        ),
        (
            "r^n_t",
            "r 上标 n、下标 t",
            "持有 1 美元 n 年期平价债一天的超额收益：前一天的息差（收益率减国库券，分到 252 天）减去 久期 × 收益率变化",
            "小数（日）",
            f"2019-08-01：r² = {100 * r2:+.3f}%，r¹⁰ = {100 * r10:+.3f}%",
        ),
        (
            "D(n,y),\\ D_2,\\ D_{10}",
            "D",
            "久期：收益率变 1 个百分点，n 年期平价债价格变约 D %；D_2、D_10 是 2 年、10 年那条",
            "年",
            f"2019-07-31：D_2 = {d2:.2f}，D_10 = {d10:.2f}，所以 2 年期腿的名义是 10 年期的 {d10 / d2:.1f} 倍",
        ),
        (
            r"r^{\text{陡}}_t",
            "r 陡",
            "陡峭化腿一天的收益：每 1 单位 DV01 做多 2 年、做空 10 年（曲线变陡赚钱）",
            "每单位 DV01 的小数收益",
            f"2019-08-01：{100 * r2:+.3f}% ÷ {D.loc[tp, 'D2']:.2f} − ({100 * r10:+.3f}% ÷ {D.loc[tp, 'D10']:.2f}) = "
            f"{100 * (r2 / D.loc[tp, 'D2'] - r10 / D.loc[tp, 'D10']):+.4f}%，乘 k 后 {100 * k * (r2 / D.loc[tp, 'D2'] - r10 / D.loc[tp, 'D10']):+.2f}%",
        ),
        (
            r"\hat\sigma_{63}",
            "sigma 帽 63",
            "过去 63 个交易日陡峭化腿日收益的年化波动估计（帽子 = 估计值）",
            "年化（每单位 DV01）",
            f"2019-07 月末：{100 * 0.10 / k:.3f}%",
        ),
        (
            "k_m",
            "k 下标 m",
            "月末 m 定下、下个月用的缩放倍数 0.10 ÷ σ̂_63，让腿到 10% 年化波动",
            "倍",
            f"2019-07 月末：{k:.1f}",
        ),
        (
            "S_m",
            "S 下标 m",
            "月末 m 的方向：斜率比 126 个交易日前高记 +1（做陡），低记 −1（做平）",
            "无单位",
            f"2019-07-31：s 从 {s.loc[ago]:.2f} 到 {s.loc[t]:.2f}，S = {sig:+d}",
        ),
        (
            r"x^{\text{M-094}}_m = 1",
            "M-094 的仓位",
            "M-094 一直做陡：每天收益 = k_m × r^陡_t",
            "仓位",
            "每个月都是 1",
        ),
        (
            r"x^{\text{M-095}}_m = S_m",
            "M-095 的仓位",
            "M-095（第一次看收益）：按 6 个月斜率动量方向做陡或做平，月末定、持有下个月",
            "仓位",
            f"2019-08 的仓位 = {sig:+d}",
        ),
        (
            r"x^{\text{M-096}}_m = \mathbb{1}[\text{DFF}_m - \text{DFF}_{m-126} < -0.75]",
            "M-096 的仓位",
            "M-096（第二次看收益）：联邦基金利率（DFF）126 个交易日里降了超过 0.75 个百分点（降息状态）才做陡，否则空仓",
            "仓位（0 或 1）",
            f"2019-07-31：DFF 变化 {dchg:+.2f}，未到 −0.75，2019-08 仓位 0",
        ),
        (
            r"x^{\text{M-097}}_m = 1",
            "M-097 的仓位",
            "M-097：同 M-094 一直做陡，但用 CME 期货（做多 ZT、做空 ZN，按 DV01 配比）的实际持有合约收益",
            "仓位",
            "每个月都是 1",
        ),
    ]


def main() -> None:
    ctx = C.build_context()
    res = json.loads((HERE / "eda_results.json").read_text())
    rest = json.loads((HERE / "results" / "rest.json").read_text())
    looks = rest["looks"]
    d = pd.read_csv(HERE / "results" / "daily.csv.gz", index_col=0, parse_dates=True)
    checks = {c["check"]: c for c in res}

    # easing-state curve: the P7-2 object (state at month-end, held the next month); drawn after the look was recorded
    dff = d["dff"].dropna()
    me = C.month_ends(dff.index)
    state = ((dff - dff.shift(126)).loc[me] < -0.75).astype(float)
    pos2 = state.reindex(d.index).shift(1).ffill()
    easing = (pos2 * d["steep"]).loc["1977-01-01":]
    fred1 = pd.DataFrame(
        {
            "unsigned": d["steep"].loc["1977-01-01":],
            "mom": d["steep_signed"].loc["1977-01-01":],
            "easing": easing,
        }
    ).dropna(subset=["unsigned"])
    marks = [(f"{ym}-01", f"首次降息 {ym}") for ym in C.FIRST_CUTS]
    specs1 = {
        "unsigned": BookSpec(
            "M-094 陡峭化（一直持有）",
            "做多 2 年、做空 10 年，按 DV01 中性，10% 目标波动",
            "#7f7f7f",
            dash="dash",
            excess=True,
        ),
        "mom": BookSpec(
            "M-095 陡峭化 × 6 个月斜率动量方向（第一次看收益）",
            "月末斜率比 6 个月前高就做陡，低就做平，持有下个月",
            "#d62728",
            main=True,
            excess=True,
        ),
        "easing": BookSpec(
            "M-096 仅在降息状态做陡（第二次看收益）",
            "月末联邦基金利率 126 个交易日下降超过 0.75 个百分点时做陡，否则空仓",
            "#1f77b4",
            excess=True,
        ),
    }
    c1 = book_chart(
        fred1,
        specs1,
        marks=marks,
        presets=[
            ("全程", "1977-01-03"),
            ("2000 年起", "2000-01-03"),
            ("2010 年起", "2010-06-01"),
        ],
        element_id="c1",
        fig_label="图 1",
        table_label="表 3",
        caption="FRED 恒定期限构造，1977-01 至 2021-12-31（训练期），日度，超额收益（相对 3 个月国库券），无交易成本。"
        "红线和蓝线是前两次看未来收益的检验的对象，在查看记录之后才画出（描述，不是新的检验）。",
    )
    fut = (
        pd.DataFrame({"fut": d["fut_steep"], "fred": d["steep"]})
        .loc["2010-10-01":]
        .dropna()
    )
    specs2 = {
        "fut": BookSpec(
            "M-097 期货陡峭化（ZT 多 / ZN 空）",
            "CME 实际持有合约收益，按 DV01 配比，10% 目标波动",
            "#2ca02c",
            main=True,
            excess=True,
        ),
        "fred": BookSpec(
            "M-094 FRED 陡峭化（2 年 / 10 年恒定期限）",
            "同一时段，同样的波动缩放",
            "#7f7f7f",
            dash="dash",
            excess=True,
        ),
    }
    c2 = book_chart(
        fut,
        specs2,
        element_id="c2",
        same_vol="off",  # futures built from exchange files: no new numbers from them on the page
        fig_label="图 2",
        table_label="表 4",
        include_style=False,
        caption="2010-10 至 2021-12-31，两条都不带方向（一直做陡）。期货腿是 7 年名义期限的 ZN，不是 10 年，所以波动只有 FRED 构造的 0.84。",
    )
    # figure 3: slope and policy rate (levels, not a growth curve)
    s = d[["slope", "dff"]].dropna().resample("W").last()
    fig3 = {
        "data": [
            {
                "x": s.index.strftime("%Y-%m-%d").tolist(),
                "y": s["slope"].round(3).tolist(),
                "name": "10 年减 2 年（百分点）",
                "type": "scatter",
                "line": {"color": "#d62728", "width": 1.3},
            },
            {
                "x": s.index.strftime("%Y-%m-%d").tolist(),
                "y": s["dff"].round(3).tolist(),
                "name": "联邦基金利率（%，右轴）",
                "type": "scatter",
                "yaxis": "y2",
                "line": {"color": "#555", "width": 1},
            },
        ],
        "layout": {
            "height": 380,
            "margin": {"l": 50, "r": 50, "t": 20, "b": 40},
            "yaxis": {"title": {"text": "斜率，百分点"}, "zeroline": True},
            "yaxis2": {
                "title": {"text": "联邦基金利率 %"},
                "overlaying": "y",
                "side": "right",
                "showgrid": False,
            },
            "shapes": [
                {
                    "type": "line",
                    "x0": f"{ym}-01",
                    "x1": f"{ym}-01",
                    "yref": "paper",
                    "y0": 0,
                    "y1": 1,
                    "line": {"color": "#1f77b4", "dash": "dot", "width": 1},
                }
                for ym in C.FIRST_CUTS
            ],
            "legend": {"orientation": "h", "y": -0.12},
        },
    }

    chk_rows = []
    for name, (link, imp) in CN_CHECK.items():
        c = checks[name]
        nums = c.get("numbers", {})
        chk_rows.append(
            [
                link,
                imp,
                CN_STATUS[c["status"]],
                CN_NUMBERS[name].format(**nums),
            ]
        )
    # 2026-12-24: the ledger's t of these looks counted trading days as rows. t and one-sided p with the right count are
    # copied from alpha_research/research/framework_audit/2026-12-22_g238_look_lag.md; the ledger is not rewritten.
    fixed = {
        "P7-1": ("3.09", "0.001"),
        "P7-2": ("3.42", None),
        "P7-3": ("-0.59", "0.723"),
    }
    look_rows = [
        [
            {"P7-1": "第一次", "P7-2": "第二次", "P7-3": "第三次"}[lid],
            q,
            f"{looks[lid]['ic_mean']:.3f}",
            f"{fixed[lid][0]}（账本记 {looks[lid]['t']:.2f}）",
            fixed[lid][1] or f"{looks[lid]['p_value']:.4f}",
            f"{looks[lid]['bh_adjusted_p']:.3f}",
            looks[lid]["n"],
            looks[lid]["ledger_id"],
        ]
        for lid, q in (
            ("P7-1", "6 个月斜率变化的方向"),
            ("P7-2", "降息状态（1 / 0）"),
            ("P7-3", "陡峭化 carry 的方向"),
        )
    ]
    sc = rest["scope_comparison"]
    scope_rows = [
        [
            k,
            sc[k]["VR3"],
            f"{sc[k]['VR6']}（z {sc[k]['z6']}）",
            f"{sc[k]['steepened_after_first_cut']} / 7",
            f"{sc[k]['mean_change_12m_after_cut']:+.2f}",
        ]
        for k in ("2s10s", "2s5s", "3m10y")
    ]
    st_rows = [
        [
            {"easing": "降息", "hiking": "加息", "other": "其他"}[k],
            v["months"],
            f"{v['autocorr_1m']:+.3f}",
            f"{v['mean_change_bp']:+.1f}",
        ]
        for k, v in sc["slope_change_by_state"].items()
    ]
    ep = checks["steepening_in_easing"]["numbers"]["episodes"]
    eu = checks["easing_underpriced"]["numbers"]["episodes"]
    ep_rows = [
        [
            e["first_cut"],
            f"{u['dff_before']:.2f}",
            f"{u['priced_12m']:+.2f}",
            f"{u['realised_12m']:+.2f}",
            f"{e['slope_before']:+.2f}",
            f"{e['change']:+.2f}",
        ]
        for e, u in zip(ep, eu)
    ]

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:24px}h2{font-size:19px;margin-top:32px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 8px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#fff4f0;border-left:4px solid #d62728;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px;font-family:Menlo,monospace;font-size:13px;white-space:pre-wrap}"""
    body = f"""
<h1>赌长短利率之差继续拉大：看过去 6 个月的方向行不行（IDEA-097）</h1>
<p class='note'>2026-12-16 · 数据只读到 2021 年底 · 计划写在读数据之前</p>
<div class='verdict'><b>结论：不行，按计划里写好的规则关掉这张卡。</b>卡片假设长短利率之差有惯性，过去 6 个月往哪走，接着还往哪走。这一环在数据里不成立：
看 6 个月，长短利差的变化没有延续（延续的话这个数应大于 1，这里是 0.93）。另外，用公开利率算出来的收益和期货的日度相关是 0.876，也没到计划要求的 0.90。
<br>看过去的收益，两种做法都有正的苗头：按 6 个月方向做，一致程度 0.118（t 值 3.1；2026-12-24 更正：账本记的是 3.2，那次把交易日数当成了行数）；只在降息时做陡，0.135（t 3.4）。一致程度 0 是瞎猜，1 是全对；t 在 2 以上才算看得清。但背后只有约七次降息。按 6 个月方向做的这本账从 1977 年到 2021 年全程夏普 0.45，t 值 3.0（约等于 0.45 × √45 年）。
钱不全来自降息：按月方向那条线，大约三分之二来自降息以外的日子（2026-12-16 更正）。失败复盘把它变成了一张新卡的候选：只在降息时做陡。</div>

<h2>1. 方法：陡峭化怎么构造</h2>
<p><b>先说做法：</b>买 2 年、卖 10 年，按比例配好，利率整体涨跌不赚不亏，只有两者的差变大才赚。</p>
<details><summary>公式和配比怎么算</summary><p>斜率 $s_t = y^{{10}}_t - y^{{2}}_t$（FRED DGS10、DGS2，按发布滞后 1 天对齐）。每一条腿用恒定期限的平价债近似，日度超额收益（相对 3 个月国库券 DTB3）：</p>
<div class='formula'>$$r^n_t = \\frac{{y^n_{{t-1}} - y^{{3m}}_{{t-1}}}}{{252}} - D(n, y^n_{{t-1}})\\,\\Delta y^n_t,\\qquad D(n,y) = \\frac{{1}}{{y}}\\Big(1-(1+y/2)^{{-2n}}\\Big)$$
$$r^{{\\text{{陡}}}}_t = \\frac{{r^2_t}}{{D_2}} - \\frac{{r^{{10}}_t}}{{D_{{10}}}}\\quad\\text{{（每 1 单位 DV01 做多 2 年、做空 10 年）}}$$</div>
<p>除以久期就是 DV01 中性：两条腿对利率平行移动 1 bp 的盈亏相同、方向相反，剩下的只是斜率变化。表 1 用真实数字说明：
2019-07-31（那次首次降息前一天），2 年期久期 1.95、10 年期 9.00，所以每 1 元 10 年期空头要配 4.6 元 2 年期多头。
期货版本用 ZT（面值 20 万美元，按 2 年久期）和 ZN（面值 10 万美元，按 7 年久期，在 DGS5 与 DGS10 之间线性插值），每一份 ZN 配约 1.6 份 ZT。
最后整条腿按 $0.10/\\hat\\sigma_{{63}}$ 缩放到 10% 年化波动，在月末定、下个月持有（事前，没有前视）。</p></details>
{tbl(["日期", "2 年 / 10 年收益率", "$D_2$", "$D_{10}$", "名义比 $D_{10}/D_2$", "每 1 万美元/bp 的名义（百万美元）2 年 / 10 年", "每份合约 DV01（美元/bp）ZT / ZN", "每份 ZN 配几份 ZT", "波动缩放倍数 k"], dv01_rows(ctx), "表 1 · DV01 权重（真实数字）", "收益率越低，长端久期越大，要配的 2 年期越多：1981 年 3.1 倍，2021 年 4.7 倍。k 是每 1 单位 DV01 收益再乘的倍数，让陡峭化达到 10% 年化波动。")}
<p>信号：$S_m = \\operatorname{{sign}}(s_m - s_{{m-126}})$，月末看，持有下个月。三次看未来收益的检验都用 FRED 构造、10% 波动、月末打分、下 21 个交易日的收益、1977–2021。</p>
{notation_table(notation_rows(ctx), delim=("$", "$"), note="每个符号的读法和意思；例子是 2019-07-31（首次降息那天）前后的真实数字，FRED 收益率按发布滞后 1 天对齐。")}

<h2>2. 经济链条与十一项检查</h2>
{tbl(["环节", "含义", "结果", "关键数字"], chk_rows, "表 2 · 十一项描述性检查", "“倒挂时持有要倒贴”这一条没有发生，是好事：只算利息、不算顺着曲线变短赚的钱，倒挂时陡峭化相对 3 个月票据仍有 +1.9%/年。这句是看完数据后写的（事后）。")}
{tbl(["首次降息", "降息前联邦基金利率", "2 年期定价的 12 个月变化", "实际 12 个月变化", "降息前斜率", "之后 12 个月斜率变化"], ep_rows, "表 2a · 七次首次降息，逐个看（7 个独立事件）", "强的三次（1984、2001、2007）实际降息比定价多 3–4 个百分点；弱的（1998 +0.06）实际降息比定价还少。区分强弱的是预期误差的大小，不是动量。")}
<div id='f3'></div><p class='cap'>图 3 · 10 年减 2 年斜率与联邦基金利率，周度，1976-06 至 2021-12；蓝色虚线是七次首次降息</p>

<h2>3. 收益曲线</h2>
{c1}
<p><b>同样波动下：</b>原样看红线涨得最多，因为它一直有仓位，波动大。调到同样 10% 波动后，只在降息时做陡的蓝线最好（1 元变 10.70 元，红线 5.93 元，一直做陡 1.52 元）。这里没有扣交易成本。</p>
{c2}

<h2>4. 三次看未来收益的检验</h2>
{short(tbl(["哪一次", "看了什么", "一致程度（IC）", "t", "碰巧的概率", "碰巧的概率（校正后）", "月数", "账本行"], look_rows, "表 5 · 三次看未来收益的结果", "2026-12-24 更正：账本那次把交易日数当成了行数。t 一列先写按月数改对后的值，括号里是账本当时记的；碰巧的概率第一、第三次也按改对后的 t；“校正后”一列仍是账本当时记的。结论不变。540 个月看起来很多，但降息周期只有 7 个，有效样本小得多。"), [1, 2, 3, 5, 6])}

<h2>5. 失败复盘</h2>
<p><b>哪里失败：</b>决定结果的是"痕迹"这一环——斜率按 6 个月没有趋势（方差比 0.93）。<b>为什么：</b>斜率的持续性短而且看状态：</p>
{tbl(["状态", "月数", "月度斜率变化的一阶自相关", "平均月度变化（bp）"], st_rows, "表 6 · 斜率变化按政策状态分（描述）", "加息时斜率变化反转（−0.25），其余时间延续一两个月（+0.18 到 +0.27）。6 个月里反转抵消了延续。")}
{tbl(["斜率", "3 个月方差比", "6 个月方差比（z）", "首次降息后变陡", "之后 12 个月平均变化（百分点）"], scope_rows, "表 7 · 范围对比：同样的七次事件、同样的统计，换斜率", "每条斜率的 6 个月持续性都低于 1；降息后变陡是普遍的，3m10y（最贴近政策利率）最大。")}
<p><b>要补的逻辑（按先后，都要写成新卡）：</b>
① 只在降息状态做陡，前腿用 3 个月（第二次看收益的形式）；② 1–3 个月的短期斜率延续，加息周期关掉；③ 按回归 beta 而不是 DV01 配腿，去掉利率水平暴露（现在对 IEF 的 beta −0.65，这个数属于一直做陡那条线，不是动量那条；2026-12-16 更正）。</p>

<h2>6. 出处（给研究员看）</h2>
<details><summary>点开看</summary>
{tbl(["数字", "种类", "生成时间", "来源"], [
        ["十一项检查", "新运行", "2026-12-16", "数据探索程序"],
        ["三次看收益", "新运行，看未来收益的检验", "2026-12-16", "记在信号账本里"],
        ["面板、范围对比、曲线", "新运行，描述", "2026-12-16", "同一批程序"],
        ["FRED 收益率、联邦基金利率", "数据", "读到 2021-12-31", "美联储经济数据库（核对过，有几处小问题，不影响结论）"],
        ["ZT、ZN 期货", "数据", "2010-06 至 2021-12", "芝商所期货（核对过，有几处小问题，不影响结论）"],
        ["SHY、IEF、SPY", "数据", "—", "ETF 日线"],
        ["期货的展期收益", "未运行", "—", "偏离计划：没有算，用公开利率算的持有收益代替"],
    ], "表 8 · 每个数字从哪来")}</details>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-097 长短利率之差的动量：数据探索</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
<script>Plotly.newPlot('f3',{json.dumps(fig3['data'], ensure_ascii=False)},{json.dumps(fig3['layout'], ensure_ascii=False)},{{responsive:true}});</script>
</body></html>"""
    (HERE / "2026-12-16_IDEA-097_做陡动量替代久期_数据探索.html").write_text(page)
    print(
        "wrote",
        HERE / "2026-12-16_IDEA-097_做陡动量替代久期_数据探索.html",
        len(page) // 1024,
        "KB",
    )


if __name__ == "__main__":
    main()
