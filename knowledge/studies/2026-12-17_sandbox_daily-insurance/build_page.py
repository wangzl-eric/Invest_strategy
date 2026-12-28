"""G164 page in Chinese: 2026-12-17_IDEA-103_久期趋势买保险_回测.html from the saved results of run_daily.py (no new statistic).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-17_sandbox_daily-insurance/build_page.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script
from knowledge.shared.notation import notation_table
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
R = HERE / "results"
EP = ("2008-09-01", "2009-03-31")
ORDER = [
    "M",
    "Md",
    "W",
    "D",
    "D_c3",
    "D_c5",
    "D_c10",
    "D_z25",
    "D_z50",
    "D_z100",
    "D_ma",
    "D_6_1",
    "D_12_2w",
    "D_12",
]
GROUP_CN = {"1965-81 secular": "1965–81 长熊市"}


def pc(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def nt(rows):
    return notation_table(rows, delim=("$", "$"))


def episode_figure(px: pd.DataFrame, pos: pd.DataFrame, y: pd.Series, made: str) -> str:
    """图 2 in the owner's event-study format: calendar axis, closed days blank, lines broken, nothing filled."""
    cal = pd.date_range(*EP, freq="D")
    sess = px.loc[EP[0] : EP[1]].index
    closed = [d for d in cal if d not in sess]
    base = pd.Timestamp("2008-08-29")
    books = [("plain", "M-103 60/40 代理（不加保险）", "#7f7f7f"), ("M_A", "M-104 + 月度 A", "#1f77b4"),
             ("D_A", "M-110 + 每日 A", "#2ca02c"), ("D_B", "M-111 + 每日 B", "#d62728"),
             ("D_c5_A", "每日 A，连续 5 天确认（表 6 的一行）", "#9467bd")]  # fmt: skip
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.28, 0.42, 0.30],
                        subplot_titles=["十年期国债收益率（FRED DGS10，市场日，%）",
                                        "60/40 代理的净值（2008-08-29 收盘 = 100，线性刻度，扣成本）",
                                        "债券一侧的仓位 x（蓝 = 持有 +1，灰 = 空仓 0，橙 = 做空 −1）"])  # fmt: skip
    ys = y.reindex(sess).reindex(cal)
    fig.add_trace(go.Scatter(x=cal, y=ys, mode="lines+markers", marker={"size": 4}, line={"color": "#444"},
                             name="DGS10", connectgaps=False, hovertemplate="%{x|%Y-%m-%d %a}：%{y:.2f}%"), 1, 1)  # fmt: skip
    for c, n, col in books:
        g = (1 + px[c].loc[base : EP[1]]).cumprod()
        g = g / g.loc[base] * 100
        fig.add_trace(go.Scatter(x=cal, y=g.reindex(sess).reindex(cal), mode="lines+markers", marker={"size": 4},
                                 line={"color": col}, name=n, connectgaps=False,
                                 hovertemplate=n + "<br>%{x|%Y-%m-%d %a}：%{y:.1f}"), 2, 1)  # fmt: skip
    rows = [
        ("M_A", "月度 A"),
        ("M_B", "月度 B"),
        ("W_A", "每周 A"),
        ("D_A", "每日 A"),
        ("D_B", "每日 B"),
        ("D_c5_A", "每日 A 5 天确认"),
    ]
    z = np.array([pos[c].reindex(sess).reindex(cal).to_numpy() for c, _ in rows])
    fig.add_trace(go.Heatmap(x=cal, y=[n for _, n in rows], z=z, zmin=-1, zmax=1, showscale=False, xgap=1, ygap=2,
                             colorscale=[[0, "#e8892b"], [0.5, "#cfcfcf"], [1, "#2f6fd0"]],
                             hovertemplate="%{y}<br>%{x|%Y-%m-%d %a}：x = %{z}<extra></extra>"), 3, 1)  # fmt: skip
    shapes = [dict(type="rect", xref="x", yref="paper", x0=d - pd.Timedelta(hours=12), x1=d + pd.Timedelta(hours=12),
                   y0=0, y1=1, fillcolor="white", line={"width": 0}, layer="above", opacity=0.55) for d in closed]  # fmt: skip
    marks = [("2008-09-15", "雷曼破产"), ("2008-11-25", "QE1 宣布"), ("2008-12-16", "联邦基金利率降到 0–0.25%"),
             ("2009-03-09", "美股低点"), ("2009-03-18", "美联储宣布买国债")]  # fmt: skip
    for d, t in marks:
        shapes.append(
            dict(
                type="line",
                xref="x",
                yref="paper",
                x0=d,
                x1=d,
                y0=0,
                y1=1,
                line={"color": "#666", "dash": "dot", "width": 1},
            )
        )
    ann = [dict(x=d, y=1.0, xref="x", yref="paper", text=t, showarrow=False, textangle=-90, xanchor="left", yanchor="top",
                font={"size": 10, "color": "#555"}) for d, t in marks]  # fmt: skip
    fig.update_layout(height=820, shapes=shapes, annotations=list(fig.layout.annotations) + ann, plot_bgcolor="#f7f7f7",
                      legend={"orientation": "h", "y": -0.08}, margin={"t": 70, "l": 60, "r": 20, "b": 90},
                      title={"text": f"图 2 · 2008-09-01 至 2009-03-31：日历日 {len(cal)} 天，交易日 {len(sess)} 天（股票或债券任一开市），"
                             f"每条线 {len(sess)} 个点；休市日留白、线断开", "font": {"size": 13}})  # fmt: skip
    fig.update_xaxes(
        tickformat="%m-%d<br>%a", dtick=7 * 24 * 3600 * 1000, tick0="2008-09-01"
    )
    js = pio.to_json(fig)
    miss = int(y.reindex(sess).isna().sum())
    foot = (f"DGS10 在 {miss} 个交易日没有值（债市休市、股市开，如 2008-10-13、2008-11-11），那几天收益率线断开，不补。"
            f"来源：FRED DGS10（按市场日放回，原记在发布日）、美国全市场股票减去现金的每日收益（Ken French 数据）；本研究的计算，{made}。"
            "成本：仓位每变 1 个单位扣债券名义的 2 个基点，做空每年 0.50%。仓位在分数可得后的下一个交易日生效。画图日期 2026-12-17。")  # fmt: skip
    return (
        f"<div id='ep' style='width:100%'></div><script>(function(){{var f={js};Plotly.newPlot('ep',f.data,f.layout,"
        f"{{responsive:true}});}})();</script><p class='note'>{foot}</p>"
    )


def main() -> None:
    r = json.loads(
        json.dumps(
            json.loads((R / "daily.json").read_text()), ensure_ascii=False
        ).replace("G157 原样", "和上一轮一样")
    )
    px = pd.read_csv(R / "proxy_daily.csv.gz", index_col=0, parse_dates=True)
    pos = pd.read_csv(R / "positions_2007_2009.csv", index_col=0, parse_dates=True)
    y = pd.read_csv(R / "dgs10_2008_2009.csv", index_col=0, parse_dates=True).iloc[:, 0]
    log = [json.loads(x) for x in (HERE / "sandbox_log.jsonl").read_text().splitlines()]
    made = [x["time"] for x in log if x["event"] == "sandbox_run"][-1][:19].replace(
        "T", " "
    )
    V, pl, lk, ex = r["variants"], r["plain"], r["luck"], r["examples"]
    n = lambda k, rule: V[k][rule]["net"]  # noqa: E731
    dA, dB, mA, mB = n("D", "A"), n("D", "B"), n("M", "A"), n("M", "B")
    daily_keys = [k for k in ORDER if k.startswith("D")]
    calA = [n(k, "A")["calmar"] for k in daily_keys]
    calB = [n(k, "B")["calmar"] for k in daily_keys]
    bestA = max(ORDER, key=lambda k: n(k, "A")["calmar"])
    bestB = max(ORDER, key=lambda k: n(k, "B")["calmar"])
    tmax = max(abs(n(k, rr)["diff_t_nw10"]) for k in ORDER for rr in "AB")
    c82max = max(n(k, rr)["1982-2021"]["calmar"] for k in ORDER for rr in "AB")
    above = [
        k
        for k in ORDER
        for rr in "AB"
        if n(k, rr)["calmar"] - pl["calmar"] > lk[rr]["q95"]
    ]

    specs = {
        "plain": BookSpec("M-103 60/40 代理（不加保险）", "60% 股票（美国全市场股票减去现金的收益，Ken French 数据）+ 40% 十年期（FRED 构造，不加杠杆），每月初回到 60/40",
                          "#7f7f7f", dash="dash", excess=True, holds="股票、十年期国债", differs="基准"),
        "M_A": BookSpec("M-104 60/40 + 月度保险 A", "40% 债券乘以 A 的仓位，月末定、下个月照做", "#1f77b4", excess=True,
                        holds="股票、十年期国债", differs="债券趋势向下的月份清空债券"),
        "M_B": BookSpec("M-105 60/40 + 月度保险 B", "同上，趋势分 −1 的月份做空债券", "#ff7f0e", dash="dot", excess=True,
                        holds="股票、十年期国债", differs="可以做空债券"),
        "D_A": BookSpec("M-110 60/40 + 每日保险 A", "同一个趋势分，每天收盘后重算，下一个交易日照做；0 或 1", "#2ca02c", main=True,
                        excess=True, holds="股票、十年期国债", differs="每天决定，不是每月"),
        "D_B": BookSpec("M-111 60/40 + 每日保险 B", "每天决定，趋势分 −1 时做空债券", "#d62728", excess=True,
                        holds="股票、十年期国债", differs="每天决定，可以做空"),
    }  # fmt: skip
    hold = pd.DataFrame({"EQ": 60.0, "UST10": 40.0 * pos_full(px)}, index=px.index)
    c1 = book_chart(px[list(specs)], specs, holdings=hold, holdings_book="D_A",
                    labels={"EQ": "美股市场（Ken French）", "UST10": "十年期国债（FRED 构造）"},
                    sleeves={"EQ": "equity", "UST10": "rates"},
                    marks=[("1982-01-04", "1982 起")], presets=[("全程", "1963-02-01"), ("1982 起", "1982-01-04"), ("2000 起", "2000-01-03")],
                    element_id="c1", fig_label="图 1", table_label="表 4",
                    caption="1963-02 至 2021-12（训练期）。都是相对三个月国库券的超额收益，扣成本（2 个基点一次换仓，做空每年 0.50%）；"
                            "持仓面板画的是 M-110 的目标权重：股票 60%，债券 40% × x（每月初回到 60/40，月内随涨跌的漂移不画）。")  # fmt: skip

    t_src = tbl(["数字", "种类", "生成时间", "数据到"], [
        ["上一轮的月度数字（表 3 左列）", "重跑上一轮自己的程序，和它 2026-12-16 存下的 rest.json 逐位对比", "2026-12-17 11:58:08", "2021-12-31"],
        ["本页所有日度、每周、邻域、成本、赔付、运气线、图 1、图 2", "新运行，沙盒，不计数，不是试验", f"2026-12-17 {made[11:]}（同样的数字 11:58:24、11:59:41 先跑过两次，后两次只多存了画图用的文件，数字没变）", "2021-12-31"],
        ["FRED DGS10、DGS5、DTB3", "数据，点时", "湖内", "2021-12-31"],
        ["美国全市场股票减去现金的每日收益（Ken French 数据）", "数据（核对过，有几处小问题，不影响结论）", "湖内", "2021-12-31"],
    ], "表 1 · 每个数字从哪来、什么时候做的")  # fmt: skip

    rp = r["reproduce_g157"]
    t_rep = tbl(["", "最大回撤 本次 / 上一轮", "卡玛本次 / 上一轮", "1982–2021 卡玛本次 / 上一轮", "2008 年 本次 / 上一轮", "1963–81 卡玛（新算）"],
                [[{"plain": "M-103 60/40", "A": "M-104 + 月度 A", "B": "M-105 + 月度 B"}[c], f"{pc(v['max_dd'][0])} / {pc(v['max_dd'][1])}",
                  f"{v['calmar'][0]:.3f} / {v['calmar'][1]:.3f}", f"{v['calmar_1982_2021'][0]:.3f} / {v['calmar_1982_2021'][1]:.3f}",
                  f"{pc(v['ret_2008'][0])} / {pc(v['ret_2008'][1])}", f"{v['calmar_1963_81_new']:.3f}"] for c, v in rp.items()],
                "表 3 · 第一步：重算上一轮的每月版")  # fmt: skip

    def freq_row(k, rr):
        v = V[k][rr]
        t = v["trading"]
        return [V[k]["label"] + f" · {rr}", f"{v['gross']['calmar']:.3f}", f"{v['net']['calmar']:.3f}", f"{v['net2x']['calmar']:.3f}",
                pc(v["net"]["max_dd"]), f"{v['net']['sharpe']:.3f}", f"{t['switches_per_year']:.1f}", f"{t['turnover_per_year']:.1f}",
                f"{t['share_long']:.0%} / {t['share_flat']:.0%} / {t['share_short']:.0%}"]  # fmt: skip

    t_freq = tbl(["决策频率 · 规则", "卡玛毛", "卡玛净", "卡玛 2 倍成本", "最大回撤（净）", "夏普（净）", "每年换仓次数", "每年换手（单位）", "多 / 空仓 / 空头时间"],
                 [freq_row(k, rr) for k in ("M", "Md", "W", "D") for rr in "AB"],
                 f"表 5 · 只换决策频率：月度、每周、每日（60/40 代理，1963-02 至 2021-12；不加保险的 60/40：最大回撤 {pc(pl['max_dd'])}，卡玛 {pl['calmar']:.3f}，夏普 {pl['sharpe']:.3f}）",
                 "“月度，用日度分数”= 每日的 252 / 21 天分数只在月末取一次：它和上一轮的差别只来自窗口按交易日还是按日历月算。换手的单位是债券一侧名义的 1 倍（占整本账 40%）。"
                 "2 倍成本 = 每次 4 个基点、做空每年 1.00%。")  # fmt: skip

    def nb_row(k):
        out = [V[k]["label"]]
        for rr in "AB":
            v = n(k, rr)
            g = v["calmar"] - pl["calmar"]
            flag = " ▲" if g > lk[rr]["q95"] else ""
            out += [
                f"{v['calmar']:.3f}{flag}",
                f"{g:+.3f}",
                pc(v["max_dd"]),
                f"{v['diff_t_nw10']:+.2f}",
            ]
        a = n(k, "A")
        out += [
            f"{a['1963-81']['calmar']:.3f}",
            f"{a['1982-2021']['calmar']:.3f}",
            pc(a["windows"]["2008"]["ret"]),
            f"{V[k]['A']['trading']['switches_per_year']:.1f}",
        ]
        return out

    t_nb = short(tbl(["变体", "A 卡玛", "A 比不加", "A 回撤", "A 收益差 t", "B 卡玛", "B 比不加", "B 回撤", "B 收益差 t",
                      "A 1963–81 卡玛", "A 1982–2021 卡玛", "A 2008 年", "A 每年换仓"],
                     [nb_row(k) for k in ORDER],
                     f"表 6 · 换别的写法：频率、过滤和算分办法，共 {len(ORDER)} 个变体 × A、B（净成本；不加保险：卡玛 {pl['calmar']:.3f}，1963–81 {pl['1963-81']['calmar']:.3f}，"
                 f"1982–2021 {pl['1982-2021']['calmar']:.3f}，2008 年 {pc(pl['windows']['2008']['ret'])}）",
                     f"运气线：把每个变体的仓位换成随机序列（换仓频率和多、空仓、空头的时间比例都和它一样），记 {lk['n_variants']} 个变体里卡玛比不加保险高出最多的那个，抽 {lk['draws']} 次（种子 {lk['seed']}）。"
                     f"95% 分位：A {lk['A']['q95']:+.3f}，B {lk['B']['q95']:+.3f}；中位数 A {lk['A']['median']:+.3f}，B {lk['B']['median']:+.3f}。▲ = 高过 95% 分位。"
                     "收益差 t = 每天比不加保险多赚的收益的平均值除以它的标准误（Newey–West，10 天滞后）。"), [0, 1, 5, 3, 11], "点开看全部各列")  # fmt: skip

    groups = list(V["M"]["A"]["payouts"]["groups"])
    pk = ["M", "W", "D", "D_c5", "D_z50", "D_12"]
    t_pay = tbl(["独立熊市组"] + [V[k]["label"] for k in pk],
                [[GROUP_CN.get(g, g)] + [pc(V[k]["A"]["payouts"]["groups"][g]) for k in pk] for g in groups]
                + [["赔付为正的组"] + [f"{V[k]['A']['payouts']['groups_positive']} / {len(groups)}" for k in pk],
                   ["赔付 ÷ 保费"] + [f"{V[k]['A']['payouts']['ratio']:.2f}" for k in pk]],
                "表 7 · 保险 A 在上一轮的 9 个独立熊市组里赔了多少（单只十年期、10% 波动，保险减一直做多，日收益相加，净成本）",
                "熊市日期和分组是上一轮读收益之前只按收益率定好的，这里原样用。本页的单只债和 60/40 用同一个时间对齐（债券放回市场日），"
                f"所以月度一列和上一轮的表 2 差一点（1965–81 组 {pc(r['payout_timing_note']['M_A_groups_here']['1965-81 secular'])} 对上一轮 {pc(r['payout_timing_note']['M_A_groups_g157']['1965-81 secular'])}）。")  # fmt: skip

    wk = [
        ("1973-74", "1973–74 滞胀熊市"),
        ("1977-81", "1977–81 利率大熊市"),
        ("2000-02", "2000–02 科网泡沫"),
        ("2008", "2008 全年"),
        ("2008-09..2009-03", "2008-09 至 2009-03（图 2）"),
        ("2020-03", "2020-03 疫情"),
    ]
    wb = [
        ("plain", None),
        ("M", "A"),
        ("M", "B"),
        ("W", "A"),
        ("D", "A"),
        ("D", "B"),
        ("D_c10", "A"),
        ("D_12", "A"),
    ]

    def wv(k, rr, w):
        return pl["windows"][w] if k == "plain" else n(k, rr)["windows"][w]

    t_win = tbl(["时期"] + ["不加保险" if k == "plain" else f"{V[k]['label']} · {rr}" for k, rr in wb],
                [[c] + [f"{pc(wv(k, rr, w)['ret'])}（{pc(wv(k, rr, w)['dd'])}）" for k, rr in wb] for w, c in wk],
                "表 8 · 窗口里的累计收益（括号里是窗口内最大回撤），60/40 代理，净成本")  # fmt: skip

    e1, e2 = ex["2008-10-10"], ex["2008-11-04"]
    n_score = nt([
        ["S_t", "S 下标 t", "第 t 天收盘后（按 FRED 发布日）算好的趋势分：长票和短票各投半票", "−1、0、+1", f"2008-10-10：{e1['S']:+.0f}（长票 +1，短票 −1）"],
        ["R_{t-251:t}", "R 下标 t−251 到 t", "十年期过去 252 个交易日（约 12 个月）的超额收益，按日复利", "%", f"2008-10-10：{pc(e1['R252'])}"],
        ["R_{t-20:t}", "R 下标 t−20 到 t", "十年期过去 21 个交易日（约 1 个月）的超额收益", "%", f"2008-10-10：{pc(e1['R21'])}；2008-11-04：{pc(e2['R21'])}"],
        ["r_s", "r 下标 s", "第 s 天十年期的超额收益（上一轮的构造：利差收入减久期乘收益率变化）", "% / 天", "见上一轮那页"],
        ["\\operatorname{sign}(\\cdot)", "取正负号", "正数记 +1，负数记 −1，零记 0", "—", "sign(−1.5%) = −1"],
        ["t", "第 t 天", "FRED 的发布日（收盘后第二天），和上一轮一样", "交易日", "市场日 2008-10-09 的收盘在 FRED 记作 2008-10-10"],
    ])  # fmt: skip
    n_pos = nt([
        ["x^{A}_{t+1}", "x 上标 A、下标 t+1", "保险 A 第 t+1 天持有的债券比例（只有两票都说涨才持有）", "0 或 1", "2008-10-10 的分数 0 → 下一个交易日起 0"],
        ["x^{B}_{t+1}", "x 上标 B、下标 t+1", "保险 B 第 t+1 天的债券仓位，−1 是做空", "−1、0、+1", "同上：0"],
        ["\\mathbf{1}[\\cdot]", "示性函数", "括号里的条件成立记 1，否则 0", "—", "$\\mathbf{1}[S_t>0]$"],
        ["c_t", "c 下标 t", "第 t 天的成本，从债券一侧的收益里扣", "% / 天", "从 1 换到 0：0.02%"],
        ["x_t", "x 下标 t", "第 t 天的仓位（A 或 B）", "−1、0、+1", "—"],
        ["x_{t-1}", "x 下标 t−1", "前一天的仓位", "−1、0、+1", "—"],
        ["0.0002", "2 个基点", "仓位每变 1 个单位，扣债券名义的 0.02%。来源：上一轮计划，ZN 期货一手手续费 2.25 美元加 1/64 跳动价差约 1.4 个基点，取整到 2", "比例", "2 倍成本：0.0004"],
        ["0.005", "千分之五", "做空时每年的费用（上一轮的假设），按天摊", "每年", "2 倍成本：0.010"],
    ])  # fmt: skip
    n_filt = nt([
        ["v_t", "v 下标 t", "死区版的短票：短期收益超过 +θ 记 +1，低于 −θ 记 −1，在中间就沿用前一天的票", "−1 或 +1", "θ = 0.5%：2008-11-04 的 −2.3% 记 −1"],
        ["v_{t-1}", "v 下标 t−1", "前一天的短票", "−1 或 +1", "—"],
        ["\\theta", "theta", "死区宽度（三个值：0.25%、0.50%、1.00%）", "%", "21 天收益的标准差约 2%"],
        ["k", "k", "确认天数：规则要换的仓位要连续 k 个交易日一样才换（3、5、10）", "天", "k = 5"],
        ["P_t", "P 下标 t", "十年期的超额收益指数（每天乘 1 + r）", "指数", f"2008-10-10：比 200 日均线高 {pc(e1['P_over_MA200'], 2)}，比 20 日均线低 {pc(-e1['P_over_MA20'], 2)}"],
        ["\\bar P^{200}_t", "P 拔、上标 200", "P 过去 200 个交易日的简单平均", "指数", "—"],
        ["\\bar P^{20}_t", "P 拔、上标 20", "P 过去 20 个交易日的简单平均", "指数", "—"],
        ["S^{\\mathrm{MA}}_t", "S 上标 MA", "均线版的趋势分", "−1、0、+1", "2008-10-10：½(+1) + ½(−1) = 0"],
    ])  # fmt: skip
    n_6040 = nt([
        ["V_d", "V 下标 d", "60/40 代理在第 d 天的净值（每月初重设为 1）", "倍", "—"],
        ["e_s", "e 下标 s", "股票当天的超额收益（美国全市场股票减去现金的收益，Ken French 数据）；股市休市记 0", "% / 天", "2008-10-13：约 +11%（债市休市）"],
        ["q_s", "q 下标 s", "十年期当天的超额收益（$r$ 放回市场日，不加杠杆）；债市休市记 0", "% / 天", "—"],
        ["x_s", "x 下标 s", "第 s 天的保险仓位（上表）；不加保险时为 1", "−1、0、+1", "—"],
        ["c_s", "c 下标 s", "第 s 天的成本（上表）", "% / 天", "—"],
        ["\\text{卡玛}", "卡玛", "年化收益 ÷ |最大回撤|，越大越好", "—", f"不加保险：{pc(pl['ann_return'])} ÷ {pc(-pl['max_dd'])} = {pl['calmar']:.3f}"],
    ])  # fmt: skip

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#fff4f0;border-left:4px solid #d62728;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    body = f"""
<h1>减国债的规则，改成每天看一次会更好吗？好一点点，但股灾那次还是没帮上（IDEA-103）</h1>
<p class='note'>2026-12-17 · 你要求先看每天决策的版本 · 数据到 2021 年底 · 用过去行情算的，不是持仓</p>
<div class='verdict'><b>好一点点。换不同的天数和写法都差不多好，不是某一个数撞出来的。但老毛病还在：1968–74 年那次大跌里省下的钱，在 2000–09 年又多亏了回去，2008 年也没补上。</b><br>
规则很简单：长期国债过去一年和过去一个月都在涨才拿着，不然就空出来（A）；B 还会反过来做空。<br>
① <b>扣成本后，每日比月度略好。</b>60/40 加每日 A：卡玛 {dA['calmar']:.3f}（月度 {mA['calmar']:.3f}，不加 {pl['calmar']:.3f}），最大回撤 {pc(dA['max_dd'])}（月度 {pc(mA['max_dd'])}，不加 {pc(pl['max_dd'])}）；
每日 B：{dB['calmar']:.3f}（月度 {mB['calmar']:.3f}）。每天决策让 A 每年换仓 {V['D']['A']['trading']['switches_per_year']:.0f} 次（月度 {V['M']['A']['trading']['switches_per_year']:.1f} 次），成本吃掉卡玛约 {V['D']['A']['gross']['calmar'] - dA['calmar']:.3f}，2 倍成本再吃 {dA['calmar'] - V['D']['A']['net2x']['calmar']:.3f}（表 5）。<br>
② <b>不是碰巧挑中的。</b>{len(daily_keys)} 个每日变体里，A 的卡玛在 {min(calA):.3f} 到 {max(calA):.3f} 之间，B 在 {min(calB):.3f} 到 {max(calB):.3f}；只有 6 个月 / 1 个月那一组比不加保险差。
最好的是 A“{V[bestA]['label']}” {n(bestA, 'A')['calmar']:.3f}、B“{V[bestB]['label']}” {n(bestB, 'B')['calmar']:.3f}，也高过运气线（换成随机仓位，{lk['n_variants']} 个里挑最好的，多半也只比不加高 {lk['A']['q95']:.3f} 以内）（表 6）。<br>
③ <b>但收益本身没变好。</b>每个变体每天比不加保险多赚的收益，都分不清是不是碰巧（t 都在 ±{tmax:.2f} 以内，要超过 2 才算清楚）；卡玛变好全靠最大回撤落在哪一段：
不加保险时最深的是 1968-11 至 1974-10（{pc(pl['max_dd'])}），每日 A 把它压到 −37.0%（就是 1973–74 只剩股票的那一截），可 2000-03 至 2009-03 那段从 −33.6% 加深到 −37.3%，成了新的最深回撤。
1982–2021 年 28 个版本全都比不加保险差（最好 {c82max:.3f}，不加 {pl['1982-2021']['calmar']:.3f}）。<br>
④ <b>2008：每日没有补上。</b>2008 年 60/40 加每日 A 亏 {pc(dA['windows']['2008']['ret']).lstrip('-−+')}，月度亏 {pc(mA['windows']['2008']['ret']).lstrip('-−+')}，不加保险亏 {pc(pl['windows']['2008']['ret']).lstrip('-−+')}。
图 2 看得出原因：一个月那一票在危机里债券的几次短暂下跌（2008-10 初、11 月初、2009-01 至 02）就翻成“跌”，每日版本跟着清空债券，然后债券再涨。
2008 年不比不加保险差的有两种写法：只用 12 个月（亏 {pc(n('D_12', 'A')['windows']['2008']['ret']).lstrip('-−+')}，和不加一样，因为它整段都在持有），和连续 10 天确认才换（亏 {pc(n('D_c10', 'A')['windows']['2008']['ret']).lstrip('-−+')}）。<br>
<b>一句话：</b>决策频率不是问题的根子，根子是“股灾里国债该不该拿着”。下一步就是加一条判断这件事的规则。<br>
这些做法是看过上一轮结果后才想的，而且 {len(ORDER)} 种写法都在同一段数据上比，只能当线索。</div>
{books_table({k: specs[k] for k in specs}, "表 2")}
<h2>1. 怎么做的</h2>
<p>① 只改一件事：分数和仓位从“每月末定一次”改成“每天收盘后定一次”，下一个交易日照做。60/40 本身仍是每月初配回 60/40，数据、债券的算法和成本都和上一轮一样。
② 同一个分数，月末看一次、每周五看一次、每天看，三种并排比（表 5）。③ 每天看的版本再试两种防止来回折腾的办法（连续几天都这么说才动；涨跌太小不算数）和四种算分数的写法（表 6）。
④ 每个版本都算三档成本、两段时期、9 段国债熊市和 2008 年。⑤ 再换成随机的仓位，看 {lk['n_variants']} 个里挑最好的能有多好，这就是运气线。</p>
<p>先重算了上一轮的每月版，数字完全一样。</p>
<p><b>为什么这样做：</b>每天重新数，熊市一开始就能更快减仓；坏处是“过去一个月”那一票在国债的短暂回调里会来回翻。“太小不算数”是说一个月只跌了 0.2% 就不改票；“连续几天”是说要清仓得连着几天都这么说才动。</p>
<details><summary>公式和符号（给想细看的人）</summary>
<p class='cap'>公式 1 · 每日趋势分</p>
<div class='formula'>$$S_t=\\tfrac12\\operatorname{{sign}}\\left(R_{{t-251:t}}\\right)+\\tfrac12\\operatorname{{sign}}\\left(R_{{t-20:t}}\\right),\\qquad R_{{t-251:t}}=\\prod_{{s=t-251}}^{{t}}(1+r_s)-1$$</div>
{n_score}
<p><b>直觉：</b>和上一轮一样的两票（过去一年、过去一个月），只是每天都重新数。好处是熊市一开始就能更快减仓；坏处是一个月那一票在债券的短暂回调里会来回翻。</p>
<p class='cap'>公式 2 · 仓位和成本</p>
<div class='formula'>$$x^{{A}}_{{t+1}}=\\mathbf{{1}}[S_t>0],\\qquad x^{{B}}_{{t+1}}=S_t,\\qquad c_t=0.0002\\,|x_t-x_{{t-1}}|+\\frac{{0.005}}{{252}}\\,\\mathbf{{1}}[x_t<0]$$</div>
{n_pos}
<p class='cap'>公式 3 · 过滤和均线版本</p>
<div class='formula'>$$v_t=\\begin{{cases}}+1 & R_{{t-20:t}}>\\theta\\\\ -1 & R_{{t-20:t}}<-\\theta\\\\ v_{{t-1}} & \\text{{其他}}\\end{{cases}},\\qquad S^{{\\mathrm{{MA}}}}_t=\\tfrac12\\operatorname{{sign}}\\left(P_t-\\bar P^{{200}}_t\\right)+\\tfrac12\\operatorname{{sign}}\\left(P_t-\\bar P^{{20}}_t\\right)$$</div>
{n_filt}
<p><b>直觉：</b>死区是“小波动不算数”：一个月收益只跌了 0.2%，不改票。确认是“说了 k 天才算”：今天要清仓，得连续 k 天都这么说才动。均线版用价格在均线上还是下代替“过去收益是正是负”，200 日和 20 日大致对应 12 个月和 1 个月。</p>
<p class='cap'>公式 4 · 60/40 代理（上一轮原样）</p>
<div class='formula'>$$V_d=0.6\\prod_{{s\\le d}}(1+e_s)+0.4\\prod_{{s\\le d}}\\left(1+x_s\\,q_s-c_s\\right),\\qquad \\text{{卡玛}}=\\frac{{\\text{{年化收益}}}}{{|\\text{{最大回撤}}|}}$$</div>
{n_6040}
</details>
<details><summary>重算上一轮的核对表</summary>
{t_rep}
<p>完全一致。1963–81 的卡玛是新算的：那段 60/40 比现金几乎没多赚，所以卡玛很小。</p>
</details>
<h2>2. 收益曲线</h2>
{c1}
<h2>3. 每月、每周、每天看，差多少</h2>
{t_freq}
<p><b>读法：</b>从月度到每周，A 的卡玛从 {mA['calmar']:.3f} 到 {n('W', 'A')['calmar']:.3f}，B 从 {mB['calmar']:.3f} 到 {n('W', 'B')['calmar']:.3f}；每周到每日不再变好（每日 A {dA['calmar']:.3f}），因为换仓次数翻倍，多出来的主要是来回打脸。
月度用日度分数（{n('Md', 'A')['calmar']:.3f}）和上一轮原样（{mA['calmar']:.3f}）差不多，说明差别来自“多久决策一次”，不是窗口怎么数。</p>
<h2>4. 换别的写法还好吗</h2>
{t_nb}
<p><b>读法：</b>高过运气线的有 {len(set(above))} 个变体（▲）。几乎所有每日变体都落在同一个高度（A 0.12–0.13），所以是平台；但平台的高度是靠“最深回撤换了一段”撑起来的（第 ③ 条），收益差的 t 全部小于 1。
最好的 A 是“只用 12 个月”：它在 2008 整段持有债券，1982–2021 卡玛 {n('D_12', 'A')['1982-2021']['calmar']:.3f}，最接近不加保险（{pl['1982-2021']['calmar']:.3f}）；其次是“连续 10 天确认”（{n('D_c10', 'A')['1982-2021']['calmar']:.3f}）。它换仓很少（每年 {V['D_12']['A']['trading']['switches_per_year']:.1f} 次），最少的是“连续 10 天确认”（{V['D_c10']['A']['trading']['switches_per_year']:.1f} 次）。这是看过数据后的观察，不是结论。</p>
<h2>5. 国债熊市里赔了多少</h2>
{t_pay}
<p><b>读法：</b>每日决策在熊市组里仍然赔付（表 7 的 6 列里 5 列是 9 / 9 组为正），比月度略多，赔付 ÷ 保费从 {V['M']['A']['payouts']['ratio']:.2f} 升到 {V['D']['A']['payouts']['ratio']:.2f}。保险本身在单只债上没变坏；问题仍在放进 60/40 之后。</p>
<h2>6. 2008 年为什么没补上</h2>
{episode_figure(px, pos, y, made)}
{t_win}
<p><b>读法（图 2）：</b>雷曼之后债券是避险的一侧，十年期收益率从 10 月的 3.5%–4.1% 跌到 12 月的最低 2.08%。月度 A 在 11 月整月清空（10 月底分数为 0），正好错过 11 月的大涨；12 月它已经拿回来，和一直拿着赚得差不多一样多。
每日 A 在 11 月 12 日就回到持有，接住了 11 月大涨的一部分；12 月两者都拿着。但每日 A 在 9 月底、10 月中、2009-01 下旬起又几次清空，每次都是十年期短暂回调让一个月那一票翻了。
到 2009-03 底，每日 A 比月度少亏约 2 个百分点，仍比不加保险多亏（表 8）。只要一个月那一票在，股灾里就会有几天到几周没有债券对冲。</p>
<h2>7. 看到的其他现象（没有检验）</h2>
<ul>
<li>保险把 60/40 的最深回撤从“通胀型”那段（1968–74，股债一起跌）换到“通缩型”那段（2000–09，债券在涨）：每日 A 前者 −37.0%，后者 −37.3%；不加保险是 −41.1% 和 −33.6%。两段同时变好的版本一个都没有。</li>
<li>只用 12 个月的那一票（不要一个月那一票）在 2008 全程持有，1982–2021 的损失也最小。对 A（只空仓、不做空），1977–81 有没有一个月那一票都一样；它帮上忙主要是对会做空的 B，而且不只在 1977–81。对 A，它的代价主要在 1982–89、2008–09 和 2010–21。下一步可以只在股债一起涨跌的时候才用“一个月那一票”。</li>
<li>6 个月 / 1 个月是唯一明显变差的形式（A 卡玛 {n('D_6_1', 'A')['calmar']:.3f}）：长票太短时，熊市里也会跟着短暂反弹翻多。</li>
<li>B（做空）在 1963–81 比 A 强得多（每日 B {dB['1963-81']['calmar']:.3f} 对 A {dA['1963-81']['calmar']:.3f}），在 1982–2021 更差；做空那一半只在长熊市里赚钱。</li>
</ul>
<h2>8. 当时写的下一步</h2>
<p>用文献里事先定下的“国债熊市”判断去开关这条规则，用本页的每日 A 和每日 B 当底子，每月的两本也一起比。
最该看的是：能不能把 2000–09 多亏的那 4 个百分点拿回来，同时保住 1968–74 省下的。</p>
<h2>出处（给研究员看）</h2>
<details><summary>点开看</summary>
{t_src}
<p class='note'>沙盒运行，不计入试验次数，每次都记在 sandbox_log.jsonl。</p>
</details>
<p class='note'>回测，不是持仓，也不是投资建议。所有数字是超额收益（相对三个月国库券），60/40 代理不加杠杆。</p>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-103 减国债的规则改成每天看</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
</body></html>
"""
    (HERE / "2026-12-17_IDEA-103_久期趋势买保险_回测.html").write_text(page)
    print(
        "wrote", HERE / "2026-12-17_IDEA-103_久期趋势买保险_回测.html", len(page) // 1024, "KB"
    )


def pos_full(px: pd.DataFrame) -> pd.Series:
    """M-110's bond position x on every day (saved on its change days by run_daily.py)."""
    p = pd.read_csv(R / "positions_daily_A.csv", index_col=0, parse_dates=True).iloc[
        :, 0
    ]
    return p.reindex(px.index.union(p.index)).ffill().reindex(px.index).fillna(1.0)


if __name__ == "__main__":
    main()
