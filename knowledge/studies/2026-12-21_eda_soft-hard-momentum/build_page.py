"""IDEA-106 EDA owner page (G208): 2026-12-21_IDEA-106_问卷动能落后减仓_数据探索.html, Chinese, from the saved results only (no data run).

Reads eda_results.json, p7_looks.json, results/panels.json, results/state_monthly.csv.gz, results/series_monthly.csv.gz.
Every chart and table carries 怎么看 / 说明什么; every formula a 符号说明 table; every number its time and kind.
The lead's own box (section#lead-note, tools/lead_note.py) is carried over word for word if the page already has one.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_soft-hard-momentum/build_page.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
R = HERE / "results"
OUT = HERE / "2026-12-21_IDEA-106_问卷动能落后减仓_数据探索.html"

K_DESC = "描述性检验 · 2026-12-21 运行 · 状态和实际数据到 2025-09-30"
K_LOOK = "记录的 P7 看数 · 2026-12-21 09:36 SGT 记录一次 · 训练期到 2021-12-31 · 信号账本第 80–82 行"
K_POST = "事后诊断 · 2026-12-21 看数之后写的 · 只读每个月末之前的收益，到 2021-12 · 不是主要证据"
K_AFTER = "描述性 · 看数之后按计划补的收益描述 · 到 2021-12-31"
K_VER = "数据核验 · 2026-12-21 · WARN，FAIL 0 · 所有者 09:27 口头同意开跑，主管读作签收"

STATUS = {"holds": "成立", "refuted": "被否定", "undecided": "未定（描述）"}
LINK = {"who": "谁先知道", "pressure": "压力", "trace": "痕迹", "returns": "收益"}
CN = {
    "surveys_lead_activity": "问卷领先实际数据", "lead_in_real_time": "用首发数据也领先",
    "release_order": "问卷先公布", "state_persistence": "状态能持续", "gap_vs_both_weak": "差距本身有用",
    "p7_1_stocks": "P7-1 股票：减仓的月份收益更低", "p7_2_credit": "P7-2 信用债：同上",
    "p7_3_trend_on": "P7-3 只看 10 个月趋势仍向上的月份", "onset_after_price_fall": "状态不是跟着股价跌才开",
    "state_in_rebounds": "熊市反弹月里多半没减仓", "state_in_inflation": "通胀月里主要靠密歇根",
    "state_in_qe": "央行扩表月（描述）", "false_alarms": "2022–2025 的“假警报”（只看实际数据）",
    "lead_beyond_mean_reversion": "事后：扣掉均值回归还领先", "state_follows_prices": "事后：状态是不是旧的股价消息",
}  # fmt: skip
BLUE, ORANGE, GRAY, RED = "#2a6fdb", "#d9730d", "#444444", "#c0392b"


def tbl(head, rows, label, how, means, kind):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (f"<p class='cap'>{label}</p><p class='kind'>{kind}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
            f"</table><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>")  # fmt: skip


def fig_html(fig, label, how, means, kind):
    fig.update_layout(template="plotly_white", font=dict(family="PingFang SC, sans-serif", size=12),
                      margin=dict(l=60, r=20, t=40, b=40), height=380, legend=dict(orientation="h", y=1.08))  # fmt: skip
    div = fig.to_html(
        full_html=False, include_plotlyjs=False, config={"displaylogo": False}
    )
    return (f"<p class='cap'>{label}</p><p class='kind'>{kind}</p>{div}"
            f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>")  # fmt: skip


def nt(rows):
    return notation_table(rows, delim=("$", "$"))


def pct(x, k=2):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def cn_note(c: str, n: dict) -> str:
    """The key numbers of one check, in Chinese."""
    if c == "surveys_lead_activity":
        b = n["base"]
        return f"基准格 3 个月 t {b['k3']['t']}、6 个月 t {b['k6']['t']}；8 个格子都为正；反方向（实际数据领先问卷）6 个月 t {b['k6_reverse']['t']}"
    if c == "lead_in_real_time":
        return f"3 个月 β：首发 {n['k3']['real_time']['b']}，修订后 {n['k3']['revised']['b']}；6 个月：{n['k6']['real_time']['b']} 对 {n['k6']['revised']['b']}"
    if c == "release_order":
        return f"{n['months']} 个月里问卷先公布 {n['share_surveys_first']:.0%}；密歇根按 FRED 上架算 {n['share_surveys_first_michigan_at_fred_posting']:.0%}"
    if c == "state_persistence":
        b = n["base"]
        return f"开着 {b['share_on']:.0%} 的月份，每段中位数 {b['median_spell']:.0f} 个月，每年切换 {b['flips_per_year']} 次"
    if c == "gap_vs_both_weak":
        return (
            f"问卷弱、实际强之后 6 个月 H 平均 {n['soft_weak_hard_firm']['mean_dH6']:+.2f}（{n['soft_weak_hard_firm']['n']} 个月）；"
            f"两者都弱 {n['both_weak']['mean_dH6']:+.2f}（{n['both_weak']['n']} 个月）"
        )
    if c.startswith("p7_"):
        return f"斜率 {n['slope']:+.5f}，t {n['t']:.2f}，单边 p {n['p_value']:.3f}，同族 BH {n['bh_adjusted_p']:.3f}，{n['n']} 个月，账本第 {n['ledger_id']} 行"
    if c == "onset_after_price_fall":
        return f"{n['onsets']} 次开启里 {n['after_drawdown']} 次在 SPY 回撤 10% 之后 3 个月内（{n['share']:.0%}）"
    if c == "state_in_rebounds":
        x = n.get("spy_excess_in_rebound_months", {})
        return (
            f"到 2021 年 {n['rebound_months_to_2021']} 个反弹月里状态开 {n['state_on']} 个；"
            f"这些月 SPY 超额：开 {x.get('state_on_mean', 0):+.1%}、关 {x.get('state_off_mean', 0):+.1%}（看数之后的描述）"
        )
    if c == "state_in_inflation":
        return f"{n['inflation_months']} 个通胀月里状态开：含密歇根 {n['share_on_with_michigan']:.0%}，只用地区联储 {n['share_on_regional_only']:.0%}"
    if c == "state_in_qe":
        x = n["spy_excess_next_month_in_qe"]
        return (
            f"{n['qe_months_to_2025_09']} 个扩表月里状态开 {n['share_on']:.0%}；到 2021 年下个月 SPY 超额：开 {x['state_on_mean']:+.2%}"
            f"（{x['n_on']} 个月）、关 {x['state_off_mean']:+.2%}（{x['n_off']} 个月）"
        )
    if c == "false_alarms":
        return (
            f"2022-01 到 2025-09 状态开 {n['state_months_2022_2025_09']}/{n['of_months']} 个月；有结果的 {n['with_6m_outcome']} 个月里"
            f" {1 - n['share_no_fall']:.0%} 之后实际数据下降（2001–2021 是 {1 - n['for_reference_2001_2021_share_no_fall']:.0%}）。不读收益"
        )
    if c == "lead_beyond_mean_reversion":
        return f"再控制 H 的水平：3 个月 β {n['k3']['b_G']}（t {n['k3']['t_G']}），6 个月 {n['k6']['b_G']}（t {n['k6']['t_G']}）"
    if c == "state_follows_prices":
        a = n["past_6m"]
        return (
            f"过去 6 个月 SPY 超额和 G 的相关 {a['corr_G']}，和 S 的相关 {a['corr_S']}；状态开时平均 {a['mean_past_spy_excess_state_on']:+.1%}、"
            f"关时 {a['mean_past_spy_excess_state_off']:+.1%}。规则在看到第一次输出后改过（记在结果里）"
        )
    return ""


def main() -> None:
    res = {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}
    looks = {r["look_id"]: r for r in json.loads((HERE / "p7_looks.json").read_text())}
    pan = json.loads((R / "panels.json").read_text())
    cells = pd.read_csv(R / "state_monthly.csv.gz", index_col=0, parse_dates=True)
    ser = pd.read_csv(R / "series_monthly.csv.gz", index_col=0, parse_dates=True)
    base = "w12_t0_mich"
    S, H, G, st = (cells[f"{k}|{base}"] for k in ("S", "H", "G", "state"))
    lead = res["surveys_lead_activity"]["numbers"]["base"]
    rt = res["lead_in_real_time"]["numbers"]
    mr = res["lead_beyond_mean_reversion"]["numbers"]
    ro = res["release_order"]["numbers"]
    sp = res["state_persistence"]["numbers"]["base"]
    fp = res["state_follows_prices"]["numbers"]
    spells = fp["spells"]
    l1, l2, l3 = looks["P7-1"], looks["P7-2"], looks["P7-3"]
    ex_t = pd.Timestamp("2018-06-29")
    ex = {"m": ser.loc[ex_t, "GACDFNA066MNFRBPHI|m12"], "z": ser.loc[ex_t, "GACDFNA066MNFRBPHI|z12"],
          "S": S[ex_t], "H": H[ex_t], "G": G[ex_t]}  # fmt: skip
    # the mean and s.d. behind that z: the same vintage, read again from the lake's ALFRED rows (no return)
    import importlib.util
    import sys

    import numpy as np

    from knowledge.shared.eda.stats import ols_hac

    spec = importlib.util.spec_from_file_location("idea106_state", HERE / "state.py")
    ST = importlib.util.module_from_spec(spec)
    sys.modules["idea106_state"] = ST
    spec.loader.exec_module(ST)
    sid = "GACDFNA066MNFRBPHI"
    v = ST.as_of(ST.public_rows(sid, ST.load_rows([sid])[sid]), ex_t).dropna()
    mom = ST._momentum(v, 12, False)
    last = v.index.max()
    past = mom.loc[
        (mom.index >= last - pd.DateOffset(months=ST.STD_MONTHS)) & (mom.index < last)
    ].dropna()
    ex["mbar"], ex["s"] = past.mean(), past.std(ddof=1)
    y = H.shift(-6) - H
    d = pd.concat([y, G, H - H.shift(3)], axis=1).dropna()
    fit = ols_hac(
        d.iloc[:, 0].to_numpy(),
        np.column_stack([np.ones(len(d)), d.iloc[:, 1], d.iloc[:, 2]]),
        lags=6,
    )
    ex["e"] = float(
        pd.Series(fit["resid"], index=d.index).get(pd.Timestamp("2008-06-30"))
    )

    # ---------- figure 1: S, H, G with the state shaded by what activity did next ----------
    f1 = go.Figure()
    for s in spells:
        a, b = pd.Timestamp(s["onset"]), pd.Timestamp(
            s["last_month_on"]
        ) + pd.offsets.MonthEnd(0)
        big = (s["dH6_after_onset"] or 0) <= -0.5
        f1.add_vrect(x0=a - pd.offsets.MonthBegin(1), x1=b, fillcolor=RED if big else "#999999",
                     opacity=0.16 if big else 0.12, line_width=0)  # fmt: skip
    f1.add_trace(
        go.Scatter(x=S.index, y=S, name="S 问卷分", line=dict(color=BLUE, width=2))
    )
    f1.add_trace(go.Scatter(x=H.index, y=H.clip(-4, 6), name="H 实际数据分（画面截在 −4 到 6）",
                            line=dict(color=ORANGE, width=2)))  # fmt: skip
    f1.add_trace(
        go.Scatter(
            x=G.index,
            y=G.clip(-4, 6),
            name="G = S − H",
            line=dict(color=GRAY, width=1.5, dash="dot"),
        )
    )
    f1.add_hline(y=0, line_color="#888", line_width=1)
    f1.update_yaxes(title="标准分（自身过去 120 个月的标准差）", range=[-4.2, 6.2])
    fig1 = fig_html(
        f1,
        "图 1 · 问卷分 S、实际数据分 H 和差距 G（月末，2001-06 到 2025-09）",
        "蓝线是问卷，橙线是实际数据，灰色虚线是两者之差。底色是状态开着的月份：红色是之后 6 个月实际数据动能明显下降"
        "（H 下降 0.5 以上）的那几段，灰色是没怎么降的。H 在 2020–21 年超出画面（COVID 跌了 11.7，反弹到 5.0），画面截断了，数值没改。",
        "状态开着的时间有一半多（53%），红色只是少数几段（2006、2008、2020、2021–23）；更长的灰色段落在 2010–12、2015–16、2018–19 "
        "这样的牛市中段：问卷和实际数据都不差，只是实际数据更强。",
        K_DESC,
    )

    # ---------- figure 2: the lead ----------
    f2 = go.Figure()
    ks = ["1 个月", "3 个月", "6 个月"]
    f2.add_trace(go.Bar(x=ks, y=[lead[f"k{k}"]["b"] for k in (1, 3, 6)], name="首发数据（规则用的）", marker_color=BLUE,
                        text=[f"t {lead[f'k{k}']['t']}" for k in (1, 3, 6)], textposition="outside"))  # fmt: skip
    f2.add_trace(go.Bar(x=ks, y=[rt[f"k{k}"]["revised"]["b"] for k in (1, 3, 6)], name="修订后数据（对照）",
                        marker_color="#9bbcf0"))  # fmt: skip
    f2.add_trace(go.Bar(x=ks[1:], y=[mr[f"k{k}"]["b_G"] for k in (3, 6)], name="事后：再控制 H 的水平",
                        marker_color="#7f8c8d", text=[f"t {mr[f'k{k}']['t_G']}" for k in (3, 6)], textposition="outside"))  # fmt: skip
    f2.update_yaxes(title="系数 β（G 每低 1，之后 H 低多少）", range=[0, 0.7])
    fig2 = fig_html(
        f2,
        "图 2 · 今天的差距 G 预测之后实际数据动能的变化（基准格）",
        "柱子越高，说明今天问卷比实际数据弱，之后实际数据越会往下走。深蓝是用当时能看到的首发数据，浅蓝是用今天修订后的数据，"
        "灰色是事后加的检验：把 H 自己会回归均值这件事扣掉之后还剩多少。柱上的 t 是 Newey-West t。",
        f"问卷确实先知道：3 个月 β = {lead['k3']['b']}（t {lead['k3']['t']}），6 个月 β = {lead['k6']['b']}（t {lead['k6']['t']}），"
        f"8 个格子都为正。首发和修订后几乎一样，所以不是修订造成的；扣掉均值回归后剩下约三分之二（t {mr['k3']['t_G']} / {mr['k6']['t_G']}）。"
        "链条前半段成立。",
        K_DESC + "；灰柱为" + K_POST,
    )

    # ---------- figure 3: the looks ----------
    f3 = go.Figure()
    names = ["P7-1 股票 SPY", "P7-2 信用债 LQD/HYG/EMB", "P7-3 SPY，只看趋势向上的月份"]
    vals = [2 * lk["slope"] * 100 for lk in (l1, l2, l3)]
    errs = [2 * abs(lk["slope"] / lk["t"]) * 100 * 1.96 for lk in (l1, l2, l3)]
    f3.add_trace(go.Bar(x=names, y=vals, marker_color=[GRAY, ORANGE, BLUE], error_y=dict(type="data", array=errs),
                        text=[f"t {lk['t']:.2f}" for lk in (l1, l2, l3)], textposition="outside", showlegend=False))  # fmt: skip
    f3.add_hline(y=0, line_color="#888")
    f3.update_yaxes(title="持有月 − 减仓月，之后 21 个交易日超额收益（百分点）")
    fig3 = fig_html(
        f3,
        "图 3 · 三次计数的看数：减仓的月份之后是不是真的赚得少",
        "柱子是“状态关（全仓）的月份”减去“状态开（半仓）的月份”，之后 21 个交易日相对 3 个月国库券的平均超额收益差。"
        "为正才说明减仓减对了。误差线是 ±1.96 个标准误。",
        f"股票上差距是 {vals[0]:+.2f} 个百分点（t {l1['t']:.2f}）：减仓的月份并没有更差，股票这一环不成立。"
        f"信用债方向对但很小（{vals[1]:+.2f}，t {l2['t']:.2f}）。只有在 10 个月趋势仍向上的月份里，减仓的月份明显更差"
        f"（{vals[2]:+.2f}，t {l3['t']:.2f}，单边 p {l3['p_value']:.3f}；同族 BH 调整后 {l3['bh_adjusted_p']:.2f}，不显著）。",
        K_LOOK,
    )

    # ---------- tables ----------
    order = ["surveys_lead_activity", "lead_in_real_time", "release_order", "state_persistence", "gap_vs_both_weak",
             "p7_1_stocks", "p7_2_credit", "p7_3_trend_on", "onset_after_price_fall", "state_in_rebounds",
             "state_in_inflation", "state_in_qe", "false_alarms", "lead_beyond_mean_reversion", "state_follows_prices"]  # fmt: skip
    rows = []
    for c in order:
        r = res[c]
        link = LINK.get(r["link"], "失败条件：" + r["link"].split(":", 1)[-1])
        kind = (
            "P7 看数" if r["tier"] == "predictive" else ("事后" if r["post_hoc"] else "描述")
        )
        rows.append(
            [
                CN[c],
                link,
                kind,
                f"<b>{STATUS[r['status']]}</b>",
                cn_note(c, r["numbers"]),
            ]
        )
    t1 = tbl(
        ["检验", "链条环节", "类型", "结果", "关键数字"],
        rows,
        "表 1 · 计划里的每一项检验和结果（计划 §3，2026-12-21 06:55 提交，之后没改）",
        "一行一个推论。“成立 / 被否定”按计划写死的线判断，线在看数据之前就定了。“P7 看数”是三次计数的收益检验；“事后”两行是看数之后加的诊断，不算证据。",
        "前五行（问卷先知道、首发数据也成立、先公布、能持续、差距本身有用）全部成立；P7-1 被否定；失败条件大多没有出现。"
        "通胀那一行按代码是“成立”（95% 对 88%），但按计划原话“主要靠密歇根”，88% 已经接近“一样多”，我读作偏弱。",
        K_DESC + "；P7 三行为" + K_LOOK,
    )
    md = ro["median_days_after_month_start"]
    nm = {"UMCSENT": "密歇根消费者信心（密歇根自己发布）", "GACDFNA066MNFRBPHI": "费城联储 总体", "NOCDFNA066MNFRBPHI": "费城联储 新订单",
          "GACDINA066MNFRBNY": "纽约联储 总体", "NOCDINA066MNFRBNY": "纽约联储 新订单", "PAYEMS": "非农就业",
          "INDPRO": "工业生产", "RSAFS": "零售销售", "HOUST": "新屋开工", "DGORDER": "耐用品订单"}  # fmt: skip
    t2 = tbl(
        ["序列", "参考月开始后第几天首次公布（中位数）"],
        [[nm[k], f"{v:.0f}"] for k, v in md.items()]
        + [
            ["密歇根，按 FRED 上架算（规则实际用的）", f"{ro['michigan_fred_posting_median_days']:.0f}"]
        ],
        f"表 2 · 谁先公布（{ro['from'][:7]} 到 {ro['to'][:7]}，{ro['months']} 个月）",
        "数字越小越早。比如纽约联储 14 表示参考月的第 14 天就公布了；非农 34 表示下个月第 4 天左右。",
        f"问卷在 {ro['share_surveys_first']:.0%} 的月份里先于全部实际数据公布（只算费城和纽约是 {ro['share_regional_first']:.0%}）。"
        "但规则读密歇根用的是 FRED，FRED 晚一个月上架（第 61 天），按这个算密歇根从来不比非农早。所以规则里的“先知道”主要靠两个地区联储问卷。",
        K_DESC,
    )
    t3 = tbl(
        ["看数", "问题", "月数", "斜率 b", "t", "单边 p", "同族 BH", "账本行"],
        [["P7-1", "SPY，月末 2001-06 到 2021-11", l1["n"], f"{l1['slope']:+.5f}", f"{l1['t']:+.2f}", f"{l1['p_value']:.3f}", f"{l1['bh_adjusted_p']:.3f}", l1["ledger_id"]],
         ["P7-2", "LQD HYG EMB 等权，2008-01 到 2021-11", l2["n"], f"{l2['slope']:+.5f}", f"{l2['t']:+.2f}", f"{l2['p_value']:.3f}", f"{l2['bh_adjusted_p']:.3f}", l2["ledger_id"]],
         ["P7-3", "P7-1，只看 SPY 月末收盘高于 10 个月均线的月份", l3["n"], f"{l3['slope']:+.5f}", f"{l3['t']:+.2f}", f"{l3['p_value']:.3f}", f"{l3['bh_adjusted_p']:.3f}", l3["ledger_id"]]],
        "表 3 · 三次计数的看数（图 3 的数）",
        "斜率 b 是“持有月 − 减仓月”21 个交易日平均超额收益差的一半，b > 0 才是减对了。p 是单边的；BH 是 macro_regime 这一族所有已记录检验一起调整后的 p。",
        "只有 P7-3 的单边 p 小于 0.05，但它是三次里挑出来最好的那个，同族调整后 0.11，不能当成发现，只能当成新卡的线索。",
        K_LOOK,
    )  # fmt: skip
    sprows = []
    for s in spells:
        t = pd.Timestamp(s["onset"])
        big = (s["dH6_after_onset"] or 0) <= -0.5
        typ = "<span style='color:#c0392b'>实际数据随后明显下降</span>" if big else "软着陆式放缓"
        sprows.append([s["onset"][:7], s["last_month_on"][:7], s["months"], f"{S[t]:+.2f}", f"{H[t]:+.2f}",
                       f"{s['dH6_after_onset']:+.2f}", pct(s["spy_drawdown_at_onset"], 1),
                       pct(s["spy_excess_6m_before_onset"], 1) if s["spy_excess_6m_before_onset"] is not None else "不读（2022 以后）", typ])  # fmt: skip
    t4 = tbl(
        ["开始", "最后一个月", "月数", "开始时 S", "开始时 H", "之后 6 个月 H 的变化", "开始时 SPY 离一年高点", "开始前 6 个月 SPY 超额", "类型"],
        sprows, "表 4 · 状态开着的 23 段，逐段看（只看实际数据和开始之前的价格，不看之后的收益）",
        "一行是一段连续开着的状态。“之后 6 个月 H 的变化”不大于 −0.5 记为“实际数据随后明显下降”（红色）。最后一列 2022 年以后不读，那是留出期。",
        "到 2021 年的 21 段里，只有 6 段（36 个月）之后实际数据明显下降，这 6 段里 5 段开始时问卷本身就低于平均（S < 0），第 6 段是 2021-05 的 COVID 基数效应。"
        "另外 15 段（109 个月）是软着陆式放缓，其中 8 段开始时问卷还高于平均（S > 0），只是实际数据更强。卡想抓的是前一种，规则抓到的多半是后一种。",
        K_POST + "；状态和实际数据到 2025-09",
    )  # fmt: skip
    sc = tbl(
        ["假设里固定下来的选择", "可选的另一种", "月数", "斜率 b", "t"],
        [["载体：SPY（选的）", "全部月份", l1["n"], f"{l1['slope']:+.5f}", f"{l1['t']:+.2f}"],
         ["载体：信用债", "LQD/HYG/EMB 等权，2008 起", l2["n"], f"{l2['slope']:+.5f}", f"{l2['t']:+.2f}"],
         ["什么时候动：每个月（选的）", "只在 SPY 10 个月趋势向上时", l3["n"], f"{l3['slope']:+.5f}", f"{l3['t']:+.2f}"],
         ["问卷：含密歇根（选的）", "只用地区联储", "—", "只看前三环：领先 t 5.00 / 5.92（3/6 个月），基准 4.85 / 6.18", "—"],
         ["动作：减半（选的）", "不动 / 对冲", "—", "没比：和同波动率下的固定仓位比，是规格那一次运行的事", "—"]],
        "表 5 · 范围对比（同样的月末、同样的尺子，只用已经记录的三次看数）",
        "每行是假设里事先定死的一个选择和它的替代。收益只能用已经记录的三次看数，不能再加看数。",
        "股票全月不行；信用债方向对但太小；只在趋势向上时动，才看到效果。所以范围要收窄到“趋势向上时的问卷信号”，而不是换载体。",
        K_LOOK,
    )  # fmt: skip
    p1c = pan["P1"]["coverage"]
    t6 = tbl(
        ["序列", "ALFRED 首个版本", "实时起点", "首次公布（第几天，中位数）", "修订占波动的比例", "第一次有标准分的月末"],
        [[k, v["first_vintage"], v["real_time_from"], v["release_day_median"], v["revision_share"], v["first_month_end_with_z"] or "（不进规则）"]
         for k, v in p1c.items()],
        "表 6 · P1 输入审计：16 个序列", "修订比例 = 首发值和最终值之差的平均绝对值 ÷ 月度变化的标准差（核验报告第 1 节）。0 表示从没改过。",
        "规则用的问卷（不经季调）从没修订过；经季调的版本修订 8–32%，所以只用来做对照。实际数据修订 18–41%，所以必须读当时的版本。"
        f"首发和修订后的 H 相关 {pan['P1']['first_vs_revised_hard']['H_side']['corr']}，单看标准分差别不大，但规则仍按首发读。",
        K_VER,
    )  # fmt: skip
    reg = pan["P4"]["regimes"]
    rn = {"equity_drawdown": "股票回撤超过 10%", "high_inflation": "CPI 同比超过 4%", "qe_expanding": "美联储扩表",
          "curve_inverted": "10 年 − 2 年倒挂", "bear_rebound": "熊市反弹月（状态用上月末，到 2021-12）"}  # fmt: skip
    t7 = tbl(
        ["市况", "月数", "市况开着的比例", "两者同时开", "相关", "市况开时状态开的比例"],
        [[rn[k], v["months"], v["other_share_on"], v["both_on"], v["corr"], v["state_on_given_other_on"]] for k, v in reg.items()],
        "表 7 · P4 状态和市况代理（同一个月末）", "相关是两个 0/1 序列的相关系数；最后一列和全样本的 53% 比，高于 53% 说明这种市况里状态更常开。",
        "状态在通胀月里几乎总是开着（95%），和其它市况基本无关。熊市反弹月里只开了 2/11。",
        K_DESC,
    )  # fmt: skip
    per = pan["P4"]["share_by_period"]
    t8 = tbl(
        ["时期", "月数", "基准格", "只用地区联储", "门槛 −0.5", "6 个月动能", "加上达拉斯"],
        [[k, v["months"], v["w12_t0_mich"], v["w12_t0_regional"], v["w12_tm05_mich"], v["w6_t0_mich"], v["dallas"]] for k, v in per.items()],
        "表 8 · P4 各时期状态开着的比例", "每格是该时期里状态开着的月份比例。",
        "2008 年以后每个时期都有 50–64% 的月份开着，2001–07 只有 34%。开得这么多，减仓就会一直付钱；规格要和同波动率下的固定仓位比，正是为这个。",
        K_DESC,
    )  # fmt: skip
    p8 = pan["P8"]
    p8n = {"trend_10m_off_spy": "SPY 10 个月趋势转空（IDEA-086/037）", "vix_over_vix3m_at_or_above_1_in_month": "当月 VIX/VIX3M ≥ 1（IDEA-094 的警报线，2008 起）",
           "curve_inverted": "利率曲线倒挂", "gap_with_dallas_added": "问卷加上达拉斯联储"}  # fmt: skip
    t9 = tbl(
        ["已有条件", "月数", "同时开", "相关", "已有条件开时状态开的比例"],
        [[p8n[k], p8[k]["months"], p8[k]["both_on"], p8[k]["corr"], p8[k]["state_on_given_other_on"]] for k in p8n],
        "表 9 · P8 和已有条件的重叠", "相关接近 0 说明两者各说各的；接近 1 说明是一回事。",
        "和趋势、VIX 曲线、利率曲线几乎不相关，所以如果它有用，是新的信息；加达拉斯几乎不改变状态（相关 0.96），不用加。",
        K_DESC,
    )  # fmt: skip

    lead_formula = nt([
        ["H_{t+k}-H_t", "H 往后 k 个月的变化", "实际数据动能之后变了多少", "标准分", f"2008-06 开始那段：之后 6 个月 H 变了 {spells[8]['dH6_after_onset']:+.2f}"],
        ["G_t", "差距", "问卷分减实际数据分", "标准分", f"2018-06-29：G = {ex['G']:+.2f}"],
        ["H_t-H_{t-3}", "H 过去 3 个月的变化", "实际数据自己的惯性，作为控制", "标准分", "—"],
        ["\\beta", "贝塔", "G 每低 1，之后 H 多降多少", "无", f"6 个月：{lead['k6']['b']}"],
        ["t", "t 值", "β 除以 Newey-West 标准误", "无", f"6 个月：{lead['k6']['t']}"],
        ["e_t", "残差", "回归解释不了的部分", "标准分", f"6 个月回归，2008-06-30：{ex['e']:+.2f}"],
    ])  # fmt: skip
    rule_formula = nt([
        ["m_{i,t}", "动能", "序列 i 最新一个月相对 12 个月前的变化（问卷用水平差，实际数据用对数差）", "点 / 对数",
         f"费城联储总体（不经季调），2018-06-29 能看到的最新月：m = {ex['m']:+.1f}"],
        ["z_{i,t}", "标准分", "m 减去它过去 120 个月的平均，再除以标准差", "无", f"同上：z = {ex['z']:+.2f}"],
        ["\\bar m_i", "m 的过去平均", "同一个版本里，最新月之前 120 个月的 12 个月变化的平均（至少 36 个）", "同 m", f"费城联储总体，2018-06-29：{ex['mbar']:+.1f}"],
        ["s_i", "m 的过去标准差", "同样 120 个月的标准差", "同 m", f"同上：{ex['s']:.1f}（所以 z = ({ex['m']:+.1f} − {ex['mbar']:+.1f}) ÷ {ex['s']:.1f}）"],
        ["\\overline{z}", "平均标准分", "一边（问卷或实际数据）各序列 z 的简单平均，缺的不算", "无", f"2018-06-29 问卷一边：{ex['S']:+.2f}"],
        ["S_t, H_t", "问卷分、实际数据分", "问卷 5 个、实际数据 5 个的 z 的平均", "无", f"2018-06-29：S = {ex['S']:+.2f}，H = {ex['H']:+.2f}"],
        ["G_t", "差距", "S − H；小于 0 时状态开，下个月持有一半", "无", f"2018-06-29：G = {ex['G']:+.2f}，状态开"],
    ])  # fmt: skip
    look_formula = nt([
        ["r_{t\\to t+21}", "之后 21 个交易日超额收益", "月末之后 21 个交易日，相对 3 个月国库券的复合超额收益", "比例", "—"],
        ["x_t", "分数", "状态关记 +1，状态开记 −1", "无", "2018-06-29：−1"],
        ["b", "斜率", "等于（持有月平均 − 减仓月平均）÷ 2", "比例 / 21 个交易日", f"P7-1：{l1['slope']:+.5f}"],
        ["\\bar r", "平均超额收益", "持有月或减仓月之后 21 个交易日超额收益的平均", "比例", "两组各自的平均没有单独记录，只记录了差（等于 2b）；单独算就是再按状态读一次收益"],
    ])  # fmt: skip

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.65}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left;vertical-align:top}th{background:#f4f4f4}.cap{font-weight:600;margin:16px 0 0}
.kind{font-size:12px;color:#7a5c00;margin:0 0 4px}.how,.means{font-size:13.5px;margin:3px 0}.how b{color:#1f5fa8}.means b{color:#1e7d32}
.verdict{background:#f0f6ff;border-left:4px solid #1f77b4;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    body = f"""
<h1>IDEA-106 EDA：问卷动能落后于实际数据时，股票和信用债减半？（G206 / G208）</h1>
<p class='note'>研究员 G206/G208 会话，2026-12-21。数据：ALFRED 当时版本（问卷、实际数据），ETF 日线，FRED。描述性数据到 2025-09-30；任何股票或信用债收益只读到 2021-12-31，2022 年以后是留出期，一个都没读。</p>
<div class='toc'><b>目录：</b>结论 · 1. 数据 · 2. 怎么做的（公式和符号说明）· 3. 前半段：问卷是不是先知道（图 1–2，表 1–2）· 4. 收益：三次看数（图 3，表 3）·
5. 失败复盘（表 4–5）· 6. 标准面板（表 6–9）· 7. 观察 · 8. 接下来 · 9. 数字从哪里来</div>

<h2>结论</h2>
<div class='verdict'>
<p><b>链条前半段成立，最后一环在股票上断了。</b>问卷（费城、纽约联储、密歇根）确实比实际数据（就业、工业生产、零售、开工、耐用品）先知道经济在放缓：
今天的差距 G 预测之后 3 个月和 6 个月实际数据动能的变化，t = {lead['k3']['t']} 和 {lead['k6']['t']}，8 个格子都为正；用当时首发的数据和用修订后的数据几乎一样；
扣掉实际数据自己回归均值之后还剩约三分之二。<span class='kind'>（{K_DESC}）</span></p>
<p><b>但股票没有为减仓付钱。</b>状态开着的下一个月，SPY 相对国库券的收益并不比状态关着时低：持有月减减仓月是 {2 * l1['slope'] * 100:+.2f} 个百分点（t {l1['t']:.2f}，246 个月）。
信用债方向对但很小（{2 * l2['slope'] * 100:+.2f}，t {l2['t']:.2f}）。只有在 SPY 10 个月趋势仍向上的月份里，减仓才减对了（{2 * l3['slope'] * 100:+.2f}，t {l3['t']:.2f}；同族调整后 p {l3['bh_adjusted_p']:.2f}，不显著）。<span class='kind'>（{K_LOOK}）</span></p>
<p><b>为什么：</b>2021 年以前开始的 21 段状态共 145 个月（最后一段从 2021-05 开到 2023-05，其中 17 个月在 2022–23 年；只算训练期 2001-06 到 2021-12，状态开着 247 个月中的 128 个），其中只有 36 个月之后实际数据明显下降（2006、2008、2020、2021–23）；其余 109 个月是牛市中段的软着陆式放缓（2010–12、2015–16、2018–19），
很多时候问卷本身并不差，只是实际数据更强。市场也没有等实际数据才定价：状态和之前 6 个月的股价涨跌无关（相关 −0.01）。<span class='kind'>（{K_POST}）</span></p>
<p><b>建议：narrow（收窄），等主管决定。</b>不按卡写规格。派生一张新卡，同一族 macro_regime：“趋势向上时的问卷信号”，只在 SPY 10 个月趋势向上时按 G 减仓，
和“只用趋势”、和同波动率下的固定仓位比。备选：要求问卷本身也低于平均（S &lt; 0）。这两条都是看到结果之后提出的，要当新试验算。</p>
</div>
<p class='disc'><b>为什么没有回测收益曲线：</b>计划 §0 写明，和“同波动率下一直持有较少仓位”的比较是规格那一次运行的事。EDA 里画减仓账户的收益曲线，等于按状态把收益再看一遍，是第四次看数，计划不允许（上限三次）。</p>

<h2>1. 数据</h2>
<p>16 个 ALFRED 序列（{K_VER}；报告 <code>docs/data/history/2026-12-21_alfred_soft_hard_verification.md</code>）。规则用 10 个：密歇根、费城和纽约联储各两项（不经季调）、五个实际数据序列；达拉斯联储只在 P8 对照；五个经季调问卷只在 P1 看修订。
每个数在它“算公开”的那天之后的第一个月末才用（计划 §2d）：实际数据用 ALFRED 公布日；地区问卷在 ALFRED 开始前按自己的发布日历；密歇根按 FRED 上架（ALFRED 日期 + 35 天和下一次发布，取晚的）。</p>
<p>收益：SPY、LQD、HYG、EMB 日线总收益（yfinance，已签收），减去 3 个月国库券（FRED DTB3）。</p>

<h2>2. 怎么做的</h2>
<p><b>状态（计划 §2b，看数据前写死）：</b>每个月最后一个交易日 $t$，读当天能看到的版本：</p>
<div class='formula'>$$z_{{i,t}}=\\frac{{m_{{i,t}}-\\bar m_i}}{{s_i}},\\qquad S_t=\\overline{{z}}_{{\\text{{问卷}}}},\\quad H_t=\\overline{{z}}_{{\\text{{实际}}}},\\quad G_t=S_t-H_t,\\quad \\text{{状态}}=\\mathbb 1[G_t<0]$$</div>
<div class='notation'>{rule_formula}</div>
<p><b>问卷是不是先知道（表 1 第一行，图 2）：</b></p>
<div class='formula'>$$H_{{t+k}}-H_t=a+\\beta\\,G_t+\\gamma\\,(H_t-H_{{t-3}})+e_t,\\qquad k=1,3,6$$</div>
<div class='notation'>{lead_formula}</div>
<p><b>三次看数（计划 §5）：</b>只用 2021-12-31 以前；一个月一行。</p>
<div class='formula'>$$r_{{t\\to t+21}}=a+b\\,x_t+e_t,\\qquad b=\\tfrac12\\big(\\bar r_{{\\text{{持有}}}}-\\bar r_{{\\text{{减仓}}}}\\big)$$</div>
<div class='notation'>{look_formula}</div>
<p>8 个格子（计划 §2c）：动能窗口 12 / 6 个月 × 门槛 0 / −0.5 × 问卷含 / 不含密歇根。EDA 里 8 个格子只用于前三环；收益只在基准格（12 个月、门槛 0、含密歇根）看。</p>

<h2>3. 前半段：问卷是不是先知道</h2>
{fig1}
{fig2}
{t1}
{t2}
<p>状态持续：开着的月份 {sp['share_on']:.0%}，中位数每段 {sp['median_spell']:.0f} 个月，最长 {sp['longest_spell']} 个月，每年切换 {sp['flips_per_year']} 次。<span class='kind'>（{K_DESC}）</span></p>

<h2>4. 收益：三次看数</h2>
{fig3}
{t3}

<h2>5. 失败复盘</h2>
<p><b>哪里断了：</b>收益这一环，股票上。P7-1 斜率 {l1['slope']:+.5f}（t {l1['t']:.2f}），计划的线是“斜率 &gt; 0”。前面四环都成立。</p>
<p><b>数据里为什么：</b>逐段看状态开着的 23 段（表 4），只看实际数据和开始之前的价格，不看开始之后的收益（那就是第四次看数了）。</p>
{t4}
<p>P7-1 全部 246 个月接近 0，而 P7-3 的 183 个趋势向上的月份明显为正，那么剩下 63 个趋势已经向下的月份，方向一定相反：趋势已经减了仓的熊市里，问卷弱之后股票反而常常反弹。
这是从已记录的两个数推出来的，不是新算的数。事件研究工具（G116）要读正式回测的 run_id，EDA 没有回测，所以没有逐段的价格图。</p>
{sc}
<p><b>该加什么（都是看到结果之后写的，没有检验）：</b></p>
<ol>
<li><b>趋势向上时的问卷信号（排第一）。</b>趋势还说持有时，价格还没反映问卷看到的放缓；趋势已经向下时，趋势规则已经减了仓，问卷只多加了错过反弹的风险。规则：只在 SPY 10 个月趋势向上时按 G 减仓，和“只用趋势”、和同波动率固定仓位比。数据都在湖里。新卡，同族，算新试验。</li>
<li><b>只要“衰退型”差距（排第二）。</b>要求问卷本身低于平均（S &lt; 0）且 G &lt; 0。这会去掉 8 段问卷高于平均的软着陆（71 个月），保留 6 段大跌里的 5 段。到 2021 年只有 6 个案例，太少，先验偏低。</li>
<li><b>密歇根改用它自己的发布（排第三）。</b>它自己第 26 天发布，比非农早；FRED 第 61 天才上架。要第二个数据源和核验；而不含密歇根的格子领先一样强（t 5.00 / 5.92），收益估计很小。</li>
</ol>

<h2>6. 标准面板</h2>
{t6}
{t7}
{t8}
{t9}
<p>事件（P4）：状态在雷曼前（2008-08-29 决定）、2011 降级、缩减恐慌、2015 人民币贬值、2018-02、2018 四季度开始和底部、COVID 高点前（2020-01-31 决定）、2022 首次加息、英国 LDI、SVB、2025 关税日都开着；
在 2007-10 金融危机开始、2009-03 底部、2014 油价暴跌开始、2020-03 COVID 底部、2024 日元套利平仓前是关着的。<span class='kind'>（{K_DESC}；只配对状态和事件日期，不读收益）</span></p>

<h2>7. 观察（看到的，没有检验过）</h2>
<ul>
<li>2021-05 到 2023-05 那段（25 个月）是 COVID 基数效应：开始时实际数据分 H = +4.98，是因为 2020 年的低基数，不是经济特别好。之后 6 个月 H 降了 4.18。</li>
<li>120 个月的标准化窗口从 2020-04 起包含 COVID 的大起大落，之后十年实际数据的标准分会被压小：非农的 |z| 中位数 2024 年 0.10、2025 年 0.02（2005–2019 年在 0.2–0.7）。这会让 2022 年以后更容易出现 G &lt; 0。没检验。</li>
<li>央行扩表的月份里，减仓是亏的：下个月 SPY 超额收益状态开 {res['state_in_qe']['numbers']['spy_excess_next_month_in_qe']['state_on_mean']:+.2%}、关 {res['state_in_qe']['numbers']['spy_excess_next_month_in_qe']['state_off_mean']:+.2%}（45 和 47 个月，到 2021，计划里的描述）。</li>
<li>2022–2025 状态开着 26 个月；有 6 个月结果的 20 个月里，15 个月之后实际数据确实下降了。按实际数据算不是假警报；收益上划不划算，只有留出期能说。</li>
</ul>

<h2>8. 接下来</h2>
<p>等研究主管决定（DX54）：我建议 narrow，并开一张派生卡（第 5 节第 1 条）。不写 IDEA-106 的规格，不花新试验，2022 年以后的数据没读过。PR #389 不合并，等主管。</p>

<h2>9. 数字从哪里来</h2>
<ul>
<li>计划：<code>eda_plan.md</code>（2026-12-21 06:55 首次提交 1d2edf06，G207 修订到 f83a1aa4，任何数据运行之前）。</li>
<li>代码：<code>state.py</code>、<code>checks.py</code>、<code>p7_looks.py</code>（运行前提交 24b51326），<code>run_panels.py</code>，本页 <code>build_page.py</code>。</li>
<li>结果：<code>eda_results.json</code>（全部检验）、<code>p7_looks.json</code>（三次看数，信号账本第 80–82 行）、<code>results/panels.json</code>、<code>results/state_monthly.csv.gz</code>、<code>results/series_monthly.csv.gz</code>。</li>
</ul>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-106 EDA：问卷动能落后于实际数据时减仓（G208）</title>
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
