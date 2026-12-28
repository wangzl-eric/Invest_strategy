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
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
R = HERE / "results"
OUT = HERE / "2026-12-21_IDEA-106_问卷动能落后减仓_数据探索.html"

K_DESC = "2026-12-21 算 · 只看经济数据，到 2025-09-30"
K_LOOK = "2026-12-21 记录一次 · 只用到 2021 年的数据"
K_POST = "看到结果之后算的 · 只看每个月末之前的涨跌，到 2021 年"
K_VER = "2026-12-21 核对过，有几处小问题，不影响结论"

STATUS = {"holds": "成立", "refuted": "不成立", "undecided": "说不清"}
LINK = {"who": "谁先知道", "pressure": "为什么会慢一拍", "trace": "看得见的迹象", "returns": "收益"}
CN = {
    "surveys_lead_activity": "调查比实际数据先变", "lead_in_real_time": "只用当时能看到的数据，也先变",
    "release_order": "调查先公布", "state_persistence": "信号能持续几个月", "gap_vs_both_weak": "只有调查弱时，之后经济也变差",
    "p7_1_stocks": "股票：亮灯之后少赚", "p7_2_credit": "信用债：亮灯之后少赚",
    "p7_3_trend_on": "股票，只看趋势向上的月份：亮灯之后少赚", "onset_after_price_fall": "信号不是跟着股价跌才亮",
    "state_in_rebounds": "熊市反弹的月份多半没亮", "state_in_inflation": "通胀高的月份主要靠密歇根调查",
    "state_in_qe": "央行扩表的月份", "false_alarms": "2022–2025 年是不是假警报（只看经济数据）",
    "lead_beyond_mean_reversion": "事后：扣掉“涨多了自己会回落”，还先变", "state_follows_prices": "事后：信号是不是旧的股价消息",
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
        return f"3 个月 t {b['k3']['t']}、6 个月 t {b['k6']['t']}；八种算法方向都一样；反过来（实际数据比调查先变）6 个月 t {b['k6_reverse']['t']}"
    if c == "lead_in_real_time":
        return f"3 个月的系数：当时的数据 {n['k3']['real_time']['b']}，修订后 {n['k3']['revised']['b']}；6 个月：{n['k6']['real_time']['b']} 对 {n['k6']['revised']['b']}"
    if c == "release_order":
        return f"{n['months']} 个月里调查先公布 {n['share_surveys_first']:.0%}；密歇根按我们能拿到的日子算 {n['share_surveys_first_michigan_at_fred_posting']:.0%}"
    if c == "state_persistence":
        b = n["base"]
        return f"亮灯 {b['share_on']:.0%} 的月份，每段中位数 {b['median_spell']:.0f} 个月，每年变 {b['flips_per_year']} 次"
    if c == "gap_vs_both_weak":
        return (
            f"只有调查弱：之后 6 个月实际数据平均变 {n['soft_weak_hard_firm']['mean_dH6']:+.2f}（{n['soft_weak_hard_firm']['n']} 个月）；"
            f"两者都弱 {n['both_weak']['mean_dH6']:+.2f}（{n['both_weak']['n']} 个月）"
        )
    if c.startswith("p7_"):
        return f"不亮灯的月份多赚 {2 * n['slope'] * 100:+.2f} 个百分点，t {n['t']:.2f}，碰巧的概率 {n['p_value']:.3f}，{n['n']} 个月"
    if c == "onset_after_price_fall":
        return f"{n['onsets']} 次亮灯里 {n['after_drawdown']} 次在 SPY 回撤 10% 之后 3 个月内（{n['share']:.0%}）"
    if c == "state_in_rebounds":
        x = n.get("spy_excess_in_rebound_months", {})
        return (
            f"到 2021 年 {n['rebound_months_to_2021']} 个反弹月里亮灯 {n['state_on']} 个；"
            f"这些月 SPY 比现金多赚：亮灯 {x.get('state_on_mean', 0):+.1%}、不亮 {x.get('state_off_mean', 0):+.1%}"
        )
    if c == "state_in_inflation":
        return f"{n['inflation_months']} 个通胀月里亮灯：含密歇根 {n['share_on_with_michigan']:.0%}，只用地区联储 {n['share_on_regional_only']:.0%}"
    if c == "state_in_qe":
        x = n["spy_excess_next_month_in_qe"]
        return (
            f"{n['qe_months_to_2025_09']} 个扩表月里亮灯 {n['share_on']:.0%}；到 2021 年下个月 SPY 比现金多赚：亮灯 {x['state_on_mean']:+.2%}"
            f"（{x['n_on']} 个月）、不亮 {x['state_off_mean']:+.2%}（{x['n_off']} 个月）"
        )
    if c == "false_alarms":
        return (
            f"2022-01 到 2025-09 亮灯 {n['state_months_2022_2025_09']}/{n['of_months']} 个月；有结果的 {n['with_6m_outcome']} 个月里"
            f" {1 - n['share_no_fall']:.0%} 之后实际数据下降（2001–2021 是 {1 - n['for_reference_2001_2021_share_no_fall']:.0%}）"
        )
    if c == "lead_beyond_mean_reversion":
        return f"再扣掉实际数据自己的高低：3 个月系数 {n['k3']['b_G']}（t {n['k3']['t_G']}），6 个月 {n['k6']['b_G']}（t {n['k6']['t_G']}）"
    if c == "state_follows_prices":
        a = n["past_6m"]
        return (
            f"过去 6 个月 SPY 涨跌和差距的相关 {a['corr_G']}，和调查分的相关 {a['corr_S']}；亮灯时过去平均 {a['mean_past_spy_excess_state_on']:+.1%}、"
            f"不亮时 {a['mean_past_spy_excess_state_off']:+.1%}。这一行的判断规则在看到第一次输出后改过"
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
    f1.add_trace(go.Scatter(x=S.index, y=S, name="调查分", line=dict(color=BLUE, width=2)))
    f1.add_trace(go.Scatter(x=H.index, y=H.clip(-4, 6), name="实际数据分",
                            line=dict(color=ORANGE, width=2)))  # fmt: skip
    f1.add_trace(
        go.Scatter(
            x=G.index,
            y=G.clip(-4, 6),
            name="差距（调查 − 实际）",
            line=dict(color=GRAY, width=1.5, dash="dot"),
        )
    )
    f1.add_hline(y=0, line_color="#888", line_width=1)
    f1.update_yaxes(title="标准分（0 是过去 10 年的平均）", range=[-4.2, 6.2])
    fig1 = fig_html(
        f1,
        "图 1　调查和实际数据，谁更弱（每月末，2001-06 到 2025-09）",
        "蓝线是调查，橙线是实际数据，灰色虚线是两者之差。有底色的是亮灯的月份：红色是之后 6 个月经济真的明显变差的，"
        "灰色是没怎么变差的。新冠那段橙线太大，超出了画面（跌了 11.7，又反弹到 5.0）。",
        "一半多的时间都亮着（53%），红色只有几段（2006、2008、2020、2021–23）。更长的灰色段在 2010–12、2015–16、2018–19，"
        "都是牛市中途：调查和实际数据都不差，只是实际数据更强。",
        K_DESC,
    )

    # ---------- figure 2: the lead ----------
    f2 = go.Figure()
    ks = ["1 个月", "3 个月", "6 个月"]
    f2.add_trace(go.Bar(x=ks, y=[lead[f"k{k}"]["b"] for k in (1, 3, 6)], name="当时能看到的数据", marker_color=BLUE,
                        text=[f"t {lead[f'k{k}']['t']}" for k in (1, 3, 6)], textposition="outside"))  # fmt: skip
    f2.add_trace(go.Bar(x=ks, y=[rt[f"k{k}"]["revised"]["b"] for k in (1, 3, 6)], name="后来修订过的数据",
                        marker_color="#9bbcf0"))  # fmt: skip
    f2.add_trace(go.Bar(x=ks[1:], y=[mr[f"k{k}"]["b_G"] for k in (3, 6)], name="扣掉“涨多了自己会回落”",
                        marker_color="#7f8c8d", text=[f"t {mr[f'k{k}']['t_G']}" for k in (3, 6)], textposition="outside"))  # fmt: skip
    f2.update_yaxes(title="调查每弱 1 分，实际数据之后回落多少", range=[0, 0.7])
    fig2 = fig_html(
        f2,
        "图 2　调查比实际数据弱，之后实际数据会回落多少",
        "柱子越高，之后回落越多。深蓝用当时能看到的数据，浅蓝用后来修订过的数据，"
        "灰色扣掉了“涨多了自己会回落”这部分。柱上的 t 是平均数相当于平常晃动的几倍，2 以上才算看得清。",
        f"调查确实先变：它每比实际数据弱 1 个标准分，之后 3 个月实际数据回落约 {lead['k3']['b']:.2f}（t {lead['k3']['t']}），6 个月约 {lead['k6']['b']:.2f}（t {lead['k6']['t']}）。"
        f"换成修订后的数据几乎一样；扣掉自己会回落的部分，还剩约三分之二（t {mr['k3']['t_G']} 和 {mr['k6']['t_G']}）。",
        K_DESC + "；灰柱是看到结果之后加的",
    )

    # ---------- figure 3: the looks ----------
    f3 = go.Figure()
    names = ["股票（SPY）", "信用债（LQD、HYG、EMB）", "股票，只看趋势向上的月份"]
    vals = [2 * lk["slope"] * 100 for lk in (l1, l2, l3)]
    errs = [2 * abs(lk["slope"] / lk["t"]) * 100 * 1.96 for lk in (l1, l2, l3)]
    f3.add_trace(go.Bar(x=names, y=vals, marker_color=[GRAY, ORANGE, BLUE], error_y=dict(type="data", array=errs),
                        text=[f"t {lk['t']:.2f}" for lk in (l1, l2, l3)], textposition="outside", showlegend=False))  # fmt: skip
    f3.add_hline(y=0, line_color="#888")
    f3.update_yaxes(title="不亮灯的月份多赚（百分点，之后 21 个交易日）")
    fig3 = fig_html(
        f3,
        "图 3　亮灯之后，真的赚得少吗",
        "柱子是不亮灯的月份比亮灯的月份平均多赚多少，看之后 21 个交易日，扣掉现金利息。"
        "柱子在 0 以上，减仓才算减对了；竖线碰到 0，就分不清是不是碰巧。",
        f"股票上差 {vals[0]:+.2f} 个百分点（t {l1['t']:.2f}）：亮灯之后并没有少赚。"
        f"信用债方向对，但很小（{vals[1]:+.2f}，t {l2['t']:.2f}）。只看趋势向上的月份，差别大一些"
        f"（{vals[2]:+.2f}，t {l3['t']:.2f}），但这是三次里最好的一次，算上试过的次数，碰巧的概率是 {l3['bh_adjusted_p']:.2f}，不算达标。这是当时记的数；按对的误差，三个 t 是 −0.17、0.33 和 1.64，最后这个概率是 0.23。",
        K_LOOK,
    )

    # ---------- tables ----------
    order = ["surveys_lead_activity", "lead_in_real_time", "release_order", "state_persistence", "gap_vs_both_weak",
             "p7_1_stocks", "p7_2_credit", "p7_3_trend_on", "onset_after_price_fall", "state_in_rebounds",
             "state_in_inflation", "state_in_qe", "false_alarms", "lead_beyond_mean_reversion", "state_follows_prices"]  # fmt: skip
    rows = []
    for c in order:
        r = res[c]
        link = LINK.get(r["link"], "什么时候会失效")
        kind = (
            "看收益"
            if r["tier"] == "predictive"
            else ("事后加的" if r["post_hoc"] else "不看收益")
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
    t1 = short(
        tbl(
            ["看什么", "哪一步", "哪种检验", "结果", "关键数字"],
            rows,
            "表 1　每一步的检验和结果",
            "每行一个问题。什么算成立，在看数据之前就定好了。“事后加的”两行不算证据。",
            "前五行都成立：调查先变、先公布，信号也能持续。股票那一行不成立，亮灯之后并没有少赚。"
            "通胀那一行勉强成立：含密歇根是 95%，不含是 88%，差得不多。",
            "2026-12-21 算",
        ),
        [0, 3, 4],
        "点开看每一行属于哪一步",
    )
    md = ro["median_days_after_month_start"]
    nm = {"UMCSENT": "密歇根消费者信心（它自己发布）", "GACDFNA066MNFRBPHI": "费城联储 总体", "NOCDFNA066MNFRBPHI": "费城联储 新订单",
          "GACDINA066MNFRBNY": "纽约联储 总体", "NOCDINA066MNFRBNY": "纽约联储 新订单", "PAYEMS": "非农就业",
          "INDPRO": "工业生产", "RSAFS": "零售销售", "HOUST": "新屋开工", "DGORDER": "耐用品订单"}  # fmt: skip
    t2 = tbl(
        ["数据", "当月第几天公布（中位数）"],
        [[nm[k], f"{v:.0f}"] for k, v in md.items()]
        + [["密歇根消费者信心（按我们能拿到的日子）", f"{ro['michigan_fred_posting_median_days']:.0f}"]],
        f"表 2　谁先公布（{ro['from'][:7]} 到 {ro['to'][:7]}，{ro['months']} 个月）",
        "数字越小越早。比如纽约联储 14，是当月第 14 天就公布；非农 34，是下个月第 4 天左右。",
        f"调查在 {ro['share_surveys_first']:.0%} 的月份里先于全部实际数据公布（只算费城和纽约是 {ro['share_regional_first']:.0%}）。"
        "但我们拿到密歇根数据要晚一个月（第 61 天），比非农还晚。所以这里的“先知道”，主要靠费城和纽约两个联储的调查。",
        K_DESC,
    )
    t3 = tbl(
        ["检验", "看什么", "月数", "不亮灯的月份多赚（百分点）", "t", "碰巧的概率（单边）", "算上试过的次数"],
        [[a, b, x["n"], f"{2 * x['slope'] * 100:+.2f}", f"{x['t']:+.2f}", f"{x['p_value']:.3f}", f"{x['bh_adjusted_p']:.3f}"]
         for a, b, x in (("第一次", "股票 SPY，2001-06 到 2021-11", l1), ("第二次", "信用债 LQD、HYG、EMB 各三分之一，2008-01 到 2021-11", l2),
                         ("第三次", "股票，只看 SPY 高于 10 个月均线的月份", l3))],
        "表 3　图 3 的数字",
        "“多赚”大于 0 才是减对了。最后一列把同类想法试过的次数也算进去，越小越不像碰巧。",
        "表里是 2026-12-21 记下来的数。当时的误差没有算对：每个月的结果几乎不重叠，却当成 21 个月连在一起来算。按对的算法，三次的 t 是 −0.17、0.33 和 1.64。第三次碰巧的概率是 0.050，算上试过的次数是 0.227。它又是三次里最好的一次，所以不能当成发现，只能当成线索。",
        K_LOOK,
    )  # fmt: skip
    sprows = []
    for s in spells:
        t = pd.Timestamp(s["onset"])
        big = (s["dH6_after_onset"] or 0) <= -0.5
        typ = "<span style='color:#c0392b'>经济之后明显变差</span>" if big else "没怎么变差"
        sprows.append([s["onset"][:7], s["last_month_on"][:7], s["months"], f"{S[t]:+.2f}", f"{H[t]:+.2f}",
                       f"{s['dH6_after_onset']:+.2f}", pct(s["spy_drawdown_at_onset"], 1),
                       pct(s["spy_excess_6m_before_onset"], 1) if s["spy_excess_6m_before_onset"] is not None else "不看（2022 以后）", typ])  # fmt: skip
    t4 = short(tbl(
        ["开始", "最后一个月", "月数", "开始时调查分", "开始时实际数据分", "之后 6 个月实际数据变多少", "开始时 SPY 离一年高点", "开始前 6 个月 SPY 比现金多赚", "之后经济怎样"],
        sprows, "表 4　23 次亮灯，一次一次看",
        "一行是一次亮灯。之后 6 个月实际数据回落 0.5 分以上，才算经济明显变差（红色）。",
        "到 2021 年的 21 次里，只有 6 次（36 个月）之后经济明显变差，其中 5 次开始时调查本身就低于平均。"
        "另外 15 次（109 个月）没怎么变差，其中 8 次开始时调查还高于平均，只是实际数据更强。这个想法要抓前一种，抓到的多半是后一种。",
        K_POST,
    ), [0, 2, 3, 5, 8], "点开看每次亮灯的全部数字")  # fmt: skip
    sc = tbl(
        ["原来选的", "换成", "月数", "不亮灯的月份多赚（百分点）", "t"],
        [["股票，每个月都看", "（就是原来的）", l1["n"], f"{2 * l1['slope'] * 100:+.2f}", f"{l1['t']:+.2f}"],
         ["股票", "信用债，2008 年起", l2["n"], f"{2 * l2['slope'] * 100:+.2f}", f"{l2['t']:+.2f}"],
         ["每个月都看", "只看股票趋势向上的月份", l3["n"], f"{2 * l3['slope'] * 100:+.2f}", f"{l3['t']:+.2f}"]],
        "表 5　换一种做法会怎样",
        "每行只换一个选择，数字就是表 3 那三次（t 也是当时记的，按对的算法是 −0.17、0.33 和 1.64），没有再看一次收益。不用密歇根调查的算法，只看过“调查是不是先变”（t 5.00 和 5.92，一样强），没有看收益。",
        "每个月都看，股票不行；换成信用债，方向对但太小；只看股票趋势向上的月份，才看到一点效果。",
        K_LOOK,
    )  # fmt: skip
    p1c = pan["P1"]["coverage"]
    t6 = tbl(
        ["数据代号", "最早一版", "从哪天起能还原当时的数", "当月第几天公布", "修订有多大（占平常波动）", "从哪个月末开始用"],
        [[k, v["first_vintage"], v["real_time_from"], v["release_day_median"], v["revision_share"], v["first_month_end_with_z"] or "没用"]
         for k, v in p1c.items()],
        "表 6　用到的 16 组经济数据", "“修订有多大”是第一次公布的数和最后的数平均差多少，除以平常每月的波动。0 就是从没改过。",
        f"用到的调查从没修订过；实际数据的修订有 18% 到 41%，所以必须读当时公布的那一版。换成修订后的数据，实际数据分几乎一样（相关 {pan['P1']['first_vs_revised_hard']['H_side']['corr']}）。",
        K_VER,
    )  # fmt: skip
    reg = pan["P4"]["regimes"]
    rn = {"equity_drawdown": "股票回撤超过 10%", "high_inflation": "CPI 同比超过 4%", "qe_expanding": "美联储扩表",
          "curve_inverted": "长期利率低于短期利率", "bear_rebound": "熊市反弹的月份（到 2021-12）"}  # fmt: skip
    t7 = tbl(
        ["市场情形", "月数", "这种情形占多少", "同时亮灯占多少", "相关", "这种情形里亮灯的比例"],
        [[rn[k], v["months"], v["other_share_on"], v["both_on"], v["corr"], v["state_on_given_other_on"]] for k, v in reg.items()],
        "表 7　什么样的市场里更常亮灯", "最后一列和平时的 53% 比，高于 53% 就是更常亮。",
        "通胀高的月份几乎总是亮着（95%），和别的情形基本无关。11 个熊市反弹的月份里只亮了 2 个。",
        K_DESC,
    )  # fmt: skip
    per = pan["P4"]["share_by_period"]
    t8 = tbl(
        ["时期", "月数", "现在的算法", "不用密歇根", "弱 0.5 分以上才亮", "看 6 个月的变化", "加上达拉斯联储"],
        [[k, v["months"], v["w12_t0_mich"], v["w12_t0_regional"], v["w12_tm05_mich"], v["w6_t0_mich"], v["dallas"]] for k, v in per.items()],
        "表 8　每个时期亮灯的月份占多少", "每格是那段时间里亮灯月份的比例，0.5 就是一半。",
        "2008 年以后每个时期都有 50% 到 64% 的月份亮着，2001–07 只有 34%。亮得这么多，它就不是警报，减仓也会一直少赚钱。",
        K_DESC,
    )  # fmt: skip
    p8 = pan["P8"]
    p8n = {"trend_10m_off_spy": "股票跌破 10 个月趋势", "vix_over_vix3m_at_or_above_1_in_month": "短期恐慌高过三个月的恐慌（VIX/VIX3M，2008 起）",
           "curve_inverted": "长期利率低于短期利率", "gap_with_dallas_added": "调查里加上达拉斯联储"}  # fmt: skip
    t9 = tbl(
        ["别的信号", "月数", "同时亮占多少", "相关", "它亮的时候这个也亮的比例"],
        [[p8n[k], p8[k]["months"], p8[k]["both_on"], p8[k]["corr"], p8[k]["state_on_given_other_on"]] for k in p8n],
        "表 9　和别的信号像不像", "相关接近 0，两者各说各的；接近 1，就是一回事。",
        "和趋势、恐慌指数、利率曲线几乎不相关，是另一种信息。加上达拉斯几乎没有变化（相关 0.96），不用加。",
        K_DESC,
    )  # fmt: skip

    lead_formula = nt([
        ["H_{t+k}-H_t", "H 往后 k 个月的变化", "实际数据动能之后变了多少", "标准分", f"2008-06 开始那段：之后 6 个月 H 变了 {spells[8]['dH6_after_onset']:+.2f}"],
        ["G_t", "差距", "调查分减实际数据分", "标准分", f"2018-06-29：G = {ex['G']:+.2f}"],
        ["H_t-H_{t-3}", "H 过去 3 个月的变化", "实际数据自己的惯性，作为控制", "标准分", "—"],
        ["\\beta", "贝塔", "G 每低 1，之后 H 多降多少", "无", f"6 个月：{lead['k6']['b']}"],
        ["t", "t 值", "β 除以 Newey-West 标准误", "无", f"6 个月：{lead['k6']['t']}"],
        ["e_t", "残差", "回归解释不了的部分", "标准分", f"6 个月回归，2008-06-30：{ex['e']:+.2f}"],
    ])  # fmt: skip
    rule_formula = nt([
        ["m_{i,t}", "动能", "序列 i 最新一个月相对 12 个月前的变化（调查用水平差，实际数据用对数差）", "点 / 对数",
         f"费城联储总体（不经季调），2018-06-29 能看到的最新月：m = {ex['m']:+.1f}"],
        ["z_{i,t}", "标准分", "m 减去它过去 120 个月的平均，再除以标准差", "无", f"同上：z = {ex['z']:+.2f}"],
        ["\\bar m_i", "m 的过去平均", "同一个版本里，最新月之前 120 个月的 12 个月变化的平均（至少 36 个）", "同 m", f"费城联储总体，2018-06-29：{ex['mbar']:+.1f}"],
        ["s_i", "m 的过去标准差", "同样 120 个月的标准差", "同 m", f"同上：{ex['s']:.1f}（所以 z = ({ex['m']:+.1f} − {ex['mbar']:+.1f}) ÷ {ex['s']:.1f}）"],
        ["\\overline{z}", "平均标准分", "一边（调查或实际数据）各序列 z 的简单平均，缺的不算", "无", f"2018-06-29 调查一边：{ex['S']:+.2f}"],
        ["S_t, H_t", "调查分、实际数据分", "调查 5 个、实际数据 5 个的 z 的平均", "无", f"2018-06-29：S = {ex['S']:+.2f}，H = {ex['H']:+.2f}"],
        ["G_t", "差距", "S − H；小于 0 就亮灯，下个月只拿一半", "无", f"2018-06-29：G = {ex['G']:+.2f}，亮灯"],
    ])  # fmt: skip
    look_formula = nt([
        ["r_{t\\to t+21}", "之后 21 个交易日超额收益", "月末之后 21 个交易日，相对 3 个月国库券的复合超额收益", "比例", "—"],
        ["x_t", "分数", "不亮灯记 +1，亮灯记 −1", "无", "2018-06-29：−1"],
        ["b", "斜率", "等于（持有月平均 − 减仓月平均）÷ 2", "比例 / 21 个交易日", f"第一次：{l1['slope']:+.5f}"],
        ["\\bar r", "平均超额收益", "持有月或减仓月之后 21 个交易日超额收益的平均", "比例", "只记录了两者的差"],
    ])  # fmt: skip

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.65}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left;vertical-align:top}th{background:#f4f4f4}.cap{font-weight:600;margin:16px 0 0}
.kind{font-size:12px;color:#7a5c00;margin:0 0 4px}.how,.means{font-size:13.5px;margin:3px 0}.how b{color:#1f5fa8}.means b{color:#1e7d32}
.verdict{background:#f0f6ff;border-left:4px solid #1f77b4;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    body = f"""
<h1>企业和消费者调查先变差时，该不该减股票？不该，股票没有因此少赚（IDEA-106）</h1>
<p class='note'>2026-12-21 · 经济数据到 2025 年 9 月；股票和信用债的收益只看到 2021 年底。</p>

<h2>结论</h2>
<div class='verdict'>
<p><b>不该。调查确实比实际数据先变差，但股票之后并没有少赚。</b></p>
<p>我们看的是：费城、纽约两个联储和密歇根的调查，如果比就业、工业、零售、开工、耐用品这些实际数据更弱，就“亮灯”，下个月股票和信用债只拿一半。</p>
<p><b>调查真的先知道。</b>它每比实际数据弱 1 个标准分，之后 3 个月实际数据回落约 {lead['k3']['b']:.2f}，6 个月约 {lead['k6']['b']:.2f}（t {lead['k3']['t']} 和 {lead['k6']['t']}，2 以上才算看得清）。其中约三分之一是实际数据自己“涨多了会回落”；扣掉这部分，t 是 {mr['k3']['t_G']} 和 {mr['k6']['t_G']}，还是看得清。换八种算法（看 6 个月还是 12 个月、门槛高低、用不用密歇根调查），方向都一样。</p>
<p><b>但减仓换不来钱。</b>亮灯之后的 21 个交易日，股票和不亮灯时几乎一样，甚至还多赚 {-2 * l1['slope'] * 100:.2f} 个百分点（t {l1['t']:.2f}，246 个月）。信用债也看不出来（{2 * l2['slope'] * 100:+.2f}，t {l2['t']:.2f}）。</p>
<p><b>为什么：</b>这个信号一半以上的时间都亮着（247 个月里 128 个月）。21 次亮灯里只有 6 次之后经济真的变差，其余多半是牛市中途的小波折。</p>
<p><b>结果：这张卡收窄了。</b>要求调查本身也低于平时、又比实际数据弱才减仓的做法，另立为 IDEA-107，等 2022 年以后的数据检验一次。</p>
<details><summary>细节：亮灯的月份怎么数</summary>
<p>2021 年底以前开始的 21 次亮灯一共 145 个月，最后一次从 2021-05 亮到 2023-05，其中 17 个月在 2022 到 2023 年，所以只算到 2021 年底是 128 个月。145 个月里，36 个月之后经济明显变差（2006、2008、2020、2021–23），其余 109 个月没有（2010–12、2015–16、2018–19）。信号和之前 6 个月的股价涨跌无关（相关 −0.01）。</p>
</details>
</div>
<p class='disc'>这一页没有收益曲线：这一步只看想法有没有道理，还没有做回测。</p>

<h2>1. 数据</h2>
<p>16 组经济数据都来自美联储的数据库，保留了每次公布时的原始版本，所以每个月末只用当时能看到的数。数据核对过，有小问题但不影响结论。</p>
<p>收益用 SPY、LQD、HYG、EMB 的每日含分红收益，减去 3 个月国库券的利息。</p>

<h2>2. 怎么做的</h2>
<ul>
<li>每组数据看 12 个月的变化，再和它自己过去 10 年的平常水平比，得到一个“标准分”：0 是平常，−1 是明显偏弱。</li>
<li>调查的平均分比实际数据的平均分低，就亮灯。</li>
<li>先看亮灯之后经济是不是变差，再看股票和信用债是不是少赚。看收益一共三次，只用到 2021 年的数据。</li>
</ul>
<details><summary>公式和符号</summary>
<p><b>怎么算亮灯</b>（每个月最后一个交易日 $t$）：</p>
<div class='formula'>$$z_{{i,t}}=\\frac{{m_{{i,t}}-\\bar m_i}}{{s_i}}$$
$$S_t=\\overline{{z}}_{{\\text{{调查}}}}$$
$$H_t=\\overline{{z}}_{{\\text{{实际}}}}$$
$$G_t=S_t-H_t,\\quad G_t<0\\ \\text{{就亮灯}}$$</div>
<div class='notation'>{rule_formula}</div>
<p><b>调查是不是先变</b>（图 2）：</p>
<div class='formula'>$$H_{{t+k}}-H_t=a+\\beta\\,G_t+\\gamma\\,(H_t-H_{{t-3}})+e_t$$
$$k=1,3,6$$</div>
<div class='notation'>{lead_formula}</div>
<p><b>亮灯之后是不是少赚</b>（表 3；表里的“多赚”是 $2b$）：</p>
<div class='formula'>$$r_{{t\\to t+21}}=a+b\\,x_t+e_t$$
$$b=\\tfrac12\\big(\\bar r_{{\\text{{持有}}}}-\\bar r_{{\\text{{减仓}}}}\\big)$$</div>
<div class='notation'>{look_formula}</div>
</details>

<h2>3. 调查是不是先知道</h2>
{fig1}
{fig2}
{t1}
{t2}
<p>亮灯的月份占比：到 2025 年 9 月是 {sp['share_on']:.0%}；只算到 2021 年是 52%。每次一般亮 {sp['median_spell']:.0f} 个月，最长 {sp['longest_spell']} 个月。</p>

<h2>4. 亮灯之后，股票和信用债少赚了吗</h2>
{fig3}
{t3}

<h2>5. 为什么没成</h2>
<p>前面几步都成立，断在最后一步：股票没有因为调查变差而少赚。原因在表 4：灯亮得太多，多半是虚惊。</p>
{t4}
<p>还有一个线索：全部 246 个月合起来几乎没有差别，而 183 个趋势向上的月份差别为正，那么剩下 63 个趋势已经向下的月份，方向很可能相反：亮灯以后股票平均反而更高（两组里亮灯的比例几乎一样，所以能这样推）。这是推出来的平均数，没有直接量过，也没有数过有几次反弹。</p>
{sc}
<p><b>还能怎么改（看到结果之后想的，没有检验）：</b></p>
<ol>
<li><b>调查本身也要弱。</b>要求调查低于自己平时的水平，又比实际数据弱。到 2021 年底亮灯的 128 个月里，这会去掉 36 个，留下 92 个。按亮灯开始的那个月看，15 次虚惊里有 8 次调查还高于平时，6 次真变差里有 5 次调查已经低于平时。IDEA-107 采用的就是这一条。到 2021 年只有 6 个例子，还很少。</li>
<li><b>只在股票趋势向上时看。</b>趋势已经向下时，按趋势做的人早就减了仓，再看调查只会错过反弹。这一条看过结果才想到，按对的误差，算上试过的次数是 0.227，不达标，没有采用。</li>
<li><b>早一点拿到密歇根调查。</b>它自己当月第 26 天就公布，我们要到第 61 天才拿到。但不用密歇根，调查也一样先变，估计帮助很小。</li>
</ol>

<h2>6. 数据可靠吗，什么时候亮，和别的信号像不像</h2>
{t6}
{t7}
{t8}
{t9}
<p>几件大事的时候：雷曼倒闭前、2011 年美国降级、2015 年人民币贬值、2018 年 2 月和四季度、新冠大跌前、2022 年首次加息、硅谷银行倒闭、2025 年关税日，灯都亮着。2007 年 10 月危机开始、2009 年 3 月底部、2014 年油价大跌开始、2020 年 3 月底部、2024 年日元套利平仓前，灯没亮。</p>

<h2>7. 顺便看到的（没有检验）</h2>
<ul>
<li>2021-05 到 2023-05 那次亮灯（25 个月）是新冠留下的：2020 年的数太低，一年后的同比就显得特别高，不是经济特别好。</li>
<li>从 2020 年 4 月起，过去 10 年里包含了新冠的大起大落，之后实际数据的标准分会显得很小，灯可能更容易亮。没有检验。</li>
<li>央行扩表的月份里，减仓是亏的：下个月 SPY 比现金多赚，亮灯时 {res['state_in_qe']['numbers']['spy_excess_next_month_in_qe']['state_on_mean']:+.2%}，不亮时 {res['state_in_qe']['numbers']['spy_excess_next_month_in_qe']['state_off_mean']:+.2%}（45 和 47 个月，到 2021 年）。</li>
<li>2022 年到 2025 年 9 月亮了 26 个月；能看到之后 6 个月的 20 个月里，15 个月的实际数据后来下降了（跌多少都算）；按本页“明显转差”的线（降 0.5 以上）是 10 个月。收益没有看。</li>
</ul>

<h2>8. 出处</h2>
<details><summary>数据、代码和记录（给研究员看）</summary>
<p>用到的 10 组：密歇根、费城和纽约联储各两项（不经季调），五组实际数据；达拉斯联储和五组经季调的调查只用来对照。公布日：实际数据用 ALFRED 的公布日；地区调查在 ALFRED 开始前按自己的发布日历；密歇根按 ALFRED 日期加 35 天和下一次发布，取晚的。核对报告：<code>docs/data/history/2026-12-21_alfred_soft_hard_verification.md</code>。</p>
<ul>
<li>计划：<code>eda_plan.md</code>（2026-12-21 06:55 首次提交 1d2edf06，G207 修订到 f83a1aa4，任何数据运行之前）。</li>
<li>代码：<code>state.py</code>、<code>checks.py</code>、<code>p7_looks.py</code>（运行前提交 24b51326），<code>run_panels.py</code>，本页 <code>build_page.py</code>。</li>
<li>结果：<code>eda_results.json</code>（全部检验）、<code>p7_looks.json</code>（三次看收益，信号账本第 80–82 行）、<code>results/panels.json</code>、<code>results/state_monthly.csv.gz</code>、<code>results/series_monthly.csv.gz</code>。</li>
</ul></details>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>调查先变差时，该不该减股票（IDEA-106）</title>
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
