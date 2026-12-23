"""IDEA-111 EDA owner page (G226): 2026-12-22_IDEA-111_信用周期定信用仓位_数据探索.html (credit_cycle.html until 2026-12-22, G245), Chinese, the card's one report (DX173).

Reads saved results only: results/monthly.csv, results/fits.json, eda_results.json, p7_looks.json. Writes
results/panels.json (P1, P2, P3, P4, P8 of eda_plan.md §4). The card-and-plan page of 2026-12-21 (commit
0524b08c, read from git) becomes the appendix, its tables renumbered A1 to A5. No growth curve is drawn (no
book is held here), so no book_chart and no lineage model. The lead's box (section#lead-note) is carried over.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_credit-cycle/build_page.py
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.eda.stats import mean_nw

HERE = Path(__file__).resolve().parent
R = HERE / "results"
OUT = HERE / "2026-12-22_IDEA-111_信用周期定信用仓位_数据探索.html"
PLAN_PAGE = (
    "0524b08c",
    "knowledge/studies/2026-12-21_eda_credit-cycle/credit_cycle.html",
)

K_DESC = "描述性检验 · 2026-12-22 运行 · 月度数据到 2025-09-30"
K_TRAIN = "描述性检验 · 2026-12-22 运行 · 只读训练期到 2021-12（在两次看数记录之后）"
K_LOOK = "记录的 P7 看数 · 2026-12-22 各记录一次 · 只读训练期到 2021-12-31 · 信号账本第 95–96 行"
STATUS = {"holds": "成立", "refuted": "被否定", "undecided": "未定"}


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


ST = _load("idea111_state", HERE / "state.py")
CK = _load("idea111_checks", HERE / "checks.py")


def pct(x, k=2):
    return "—" if x is None or not np.isfinite(x) else f"{x * 100:.{k}f}%"


def num(x, k=2):
    return "—" if x is None or not np.isfinite(x) else f"{x:.{k}f}"


def tbl(head, rows, label, how, means, kind):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>{label}</p><p class='kind'>{kind}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
        f"</table><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def fig_html(fig, label, how, means, kind, height=360, cover=""):
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=12),
        margin=dict(l=60, r=20, t=40, b=40),
        height=height,
        legend=dict(orientation="h", y=1.12),
    )
    div = fig.to_html(
        full_html=False, include_plotlyjs=False, config={"displaylogo": False}
    )
    if cover:  # the picture the card shows on the home page, with its caption
        div = div.replace('<div id="', f'<div data-cover="{cover}" id="', 1)
    return (
        f"<p class='cap'>{label}</p><p class='kind'>{kind}</p>{div}"
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def fifth(p):
    return np.where(p >= ST.WIDE, "宽", np.where(p <= ST.TIGHT, "窄", "中间"))


def panels(m: pd.DataFrame) -> dict:
    P = {}
    m = m[m.index <= pd.Period("2025-09", "M")]
    tr = m[m.index <= pd.Period("2021-12", "M")]
    # P4: next-quarter hedged return by fifth, the two halves of the training period
    halves = {}
    for k, start in (("LQD", "2002-08"), ("HYG", "2007-05")):
        d = pd.DataFrame({"p": tr["p"], "f": CK.fwd3(tr[f"h_{k}"])})
        d = d[d.index >= pd.Period(start, "M")].dropna()
        for lab, sel in (
            ("to 2011", d.index <= pd.Period("2011-12", "M")),
            ("2012 on", d.index > pd.Period("2011-12", "M")),
        ):
            x = d[sel]
            for fl in ("宽", "中间", "窄"):
                y = x[fifth(x["p"]) == fl]["f"]
                r = mean_nw(y, lags=3) if len(y) >= 3 else {"mean": np.nan, "t": np.nan}
                halves[f"{k}|{lab}|{fl}"] = {
                    "mean": float(r["mean"]),
                    "t": float(r["t"]),
                    "n": int(len(y)),
                }
    P["P4_halves"] = halves
    # P4: episodes
    ep = {}
    for name, (a, b) in ST.EPISODES.items():
        x = m[(m.index >= pd.Period(a, "M")) & (m.index <= pd.Period(b, "M"))]
        before = m["p"].get(pd.Period(a, "M") - 1, np.nan)
        ep[name] = {
            "months": f"{a} to {b}",
            "p_before": float(before),
            "p_max": float(x["p"].max()),
            "h_LQD": float(x["h_LQD"].sum()),
            "h_HYG": float(x["h_HYG"].sum()),
            "regimes": {r: int(x[r].sum()) for r in ST.REGIMES},
        }
    P["P4_episodes"] = ep
    # P4: regime months by fifth (whole sample with a state)
    reg = {}
    d = m.dropna(subset=["p"])
    for fl in ("宽", "中间", "窄"):
        x = d[fifth(d["p"]) == fl]
        reg[fl] = {"n": int(len(x)), **{r: float(x[r].mean()) for r in ST.REGIMES}}
    P["P4_regimes"] = reg
    # P2: beta of the month's hedged return to SPY's excess, by the previous month-end fifth
    b2 = {}
    pl = m["p"].shift(1)
    for k in ("LQD", "HYG"):
        for fl in ("宽", "中间", "窄"):
            sel = (fifth(pl) == fl) & pl.notna()
            x = m.loc[sel, [f"h_{k}", "x_SPY"]].dropna()
            b = (
                float(np.polyfit(x["x_SPY"], x[f"h_{k}"], 1)[0])
                if len(x) > 6
                else np.nan
            )
            b2[f"{k}|{fl}"] = {"beta": b, "n": int(len(x))}
    P["P2_beta_spy"] = b2
    # P3: where the worst 5% of hedged-credit months fall, by the previous month-end fifth
    p3 = {}
    for k in ("LQD", "HYG"):
        x = pd.DataFrame({"h": m[f"h_{k}"], "pl": pl}).dropna()
        cut = x["h"].quantile(0.05)
        w = x[x["h"] <= cut]
        p3[k] = {
            "cut": float(cut),
            "n": int(len(w)),
            "months": [str(i) for i in w.index],
            "by_fifth": {
                fl: int((fifth(w["pl"]) == fl).sum()) for fl in ("宽", "中间", "窄")
            },
            "share_months_by_fifth": {
                fl: float((fifth(x["pl"]) == fl).mean()) for fl in ("宽", "中间", "窄")
            },
        }
    P["P3_worst5"] = p3
    # P8: correlation of p_t with the rival states
    c = {
        "vix_alarm": "IDEA-094 VIX 曲线倒挂（当月任一天）",
        "stress_ratio_LQD": "IDEA-090 LQD 波动 / 历史最高",
        "stress_ratio_HYG": "IDEA-090 HYG 波动 / 历史最高",
        "vol63_LQD": "LQD 63 日波动",
        "vol63_HYG": "HYG 63 日波动",
    }
    d = m.dropna(subset=["p"])
    P["P8_corr"] = {
        k: {
            "label": v,
            "corr": float(d["p"].corr(d[k])),
            "n": int(d[["p", k]].dropna().shape[0]),
            "first": str(d[k].first_valid_index()),
        }
        for k, v in c.items()
    }
    return P


def appendix() -> str:
    import subprocess

    s = subprocess.run(
        ["git", "show", f"{PLAN_PAGE[0]}:{PLAN_PAGE[1]}"],
        cwd=HERE,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    i = s.index("<h2>2.")
    j = s.index("</body>")
    body = s[i:j]
    body = re.sub(r"表 (\d)", r"附表 A\1", body)
    body = re.sub(
        r"<h2>(\d)\.", lambda x: f"<h3>A{int(x.group(1)) - 1}.", body
    ).replace("</h2>", "</h3>")
    return body


def main():
    m, fits = ST.read()
    res = {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}
    looks = {q["look_id"]: q for q in json.loads((HERE / "p7_looks.json").read_text())}
    P = panels(m)
    (R / "panels.json").write_text(json.dumps(P, indent=1, ensure_ascii=False) + "\n")
    N = {k: v["numbers"] for k, v in res.items()}
    au, ws, tw, sr, dw, ts, so = (
        N[k]
        for k in (
            "spread_state_audit",
            "wide_spreads_pay",
            "tight_spreads_widen",
            "safe_rungs_at_tight",
            "failure_default_wave",
            "failure_treasuries_sold",
            "failure_slow_outflows",
        )
    )
    l1, l2 = looks["P7-1"], looks["P7-2"]
    RL = json.loads((R / "right_lag.json").read_text())
    r1, r2 = RL["looks"]["P7-1"], RL["looks"]["P7-2"]
    fm, sw = RL["few_months"], RL["short_window"]

    # Table 1: the thesis' failure conditions against the plan's rows, one by one
    fail_rows = [
        [
            "利差继续变宽、进入违约潮：宽的时候买，先亏后赚",
            "<code>equity_bear</code>",
            "<code>failure_default_wave</code>",
            "未定（按计划的分组）；2008 年确实发生",
            f"2008-06 到 08 利差已经“宽”（分位 0.87–0.93），这三个月末之后一个季度对冲后 LQD 跌 11%–13%、HYG 跌 10%–27%。但 equity_bear 到 2008-09 才亮，按计划的分组这三个月落在“熊市外”，所以检验结果是未定：指标亮得太晚。熊市里的 11 个“宽”月份（2008-09 到 2009-06、2020-03）之后反而平均 LQD {pct(dw['LQD']['wide_in_bear_mean'], 1)}、HYG {pct(dw['HYG']['wide_in_bear_mean'], 1)}。",
        ],
        [
            "央行托底让挤兑提前结束，等资金流转正再回去就晚了",
            "<code>qe_expanding</code>",
            "<code>failure_backstop</code>",
            "未检验（缺数据）",
            "要用资金流或净值折价的“痕迹”何时熄灭来判断，ICI 资金流和 iShares 净值都不在库里。能看到的：2020-03 对冲后 LQD −8.0%，2020-04 就 +4.7%（图 3）。",
        ],
        [
            "挤兑时国债也被卖，从信用换到国债不是避险",
            "<code>vol_spike</code>",
            "<code>failure_treasuries_sold</code>",
            STATUS[res["failure_treasuries_sold"]["status"]],
            f"波动跳升当天，IEF 多半是涨的：{ts['spike_days']} 天里 {pct(ts['IEF_share_up_on_spike'], 1)} 上涨（平时 {pct(ts['IEF_share_up_other'], 1)}），平均 {num(ts['IEF_mean_bp_on_spike'], 1)} 个基点。到 2021 年是 {pct(ts['to_2021']['spike']['share_up'], 1)}，2022 年以后只有 {pct(ts['2022_to_2025-09']['spike']['share_up'], 1)}，不再避险。例外是抢现金：2020-03-09 到 18 日 IEF 跌 {pct(-ts['2020-03-09_to_18']['IEF'], 1)}。2026-12-23 更正：原先写“成立”，是因为把 VIX 晚读了一天，看成了跳升的第二天。退出仍去国库券，理由换成：这个检验只问信用，换成长一点的国债就多押了一个利率方向。",
        ],
        [
            "资金流出缓慢、由利率驱动、没有抛售（2022）：痕迹亮了，退出白付成本",
            "<code>rates_rising</code>",
            "<code>failure_slow_outflows</code>",
            "未检验（缺数据）",
            f"痕迹需要资金流数据。能看到的：2022 年对冲后 LQD {pct(so['2022_hedged_LQD'], 1)}、HYG {pct(so['2022_hedged_HYG'], 1)}，而利差分位只在 {num(so['2022_p_range'][0])} 到 {num(so['2022_p_range'][1])} 之间，从没到“宽”。利差规则在 2022 年不会减仓，也不会加仓。",
        ],
        [
            "利差宽但新发行质量差，任何利差下信用收益都低",
            "量不了",
            "<code>failure_issuer_quality</code>",
            "量不了",
            "库里没有免费的发行人质量或高收益发行占比序列。",
        ],
    ]
    t1 = tbl(
        ["卡片论点里的失效条件", "状态指标", "计划里的检验行", "结果", "数字"],
        fail_rows,
        "表 1　论点的五条失效条件，逐条对照计划和结果",
        "左列逐字对应卡片“When it fails”的五条，中间是计划 §3 里对应的检验行。五条都有一行，没有漏。",
        "五条里没有一条按计划成立：国债这条被否定（跳升当天国债多半在涨，2022 年以后不再是）；违约潮这条在 2008 年确实发生，只是计划用的熊市指标晚了一个季度；两条缺数据没跑；一条量不了。",
        "卡片 2026-12-21 · 计划 2026-12-21 · 结果 2026-12-22",
    )

    CN = {
        "spread_state_audit": "谁：利差状态按月可算、无前视",
        "wide_after_selloffs": "压力：利差变宽前有过抛售",
        "run_trace_flows": "痕迹：基金资金流标出挤兑",
        "run_trace_discount": "痕迹：LQD 净值折价标出挤兑",
        "wide_spreads_pay": "收益：利差宽之后对冲后信用多赚（P7-1、P7-2）",
        "run_exit_then_reentry": "收益：痕迹亮时退出、熄灭时回来（P7-3）",
        "tight_spreads_widen": "收益：利差窄之后会变宽",
        "safe_rungs_at_tight": "收益：利差窄时短端和 BB 档每单位风险赚得多",
        "failure_default_wave": "失效：违约潮（equity_bear）",
        "failure_backstop": "失效：央行托底（qe_expanding）",
        "failure_treasuries_sold": "失效：国债也被卖（vol_spike）",
        "failure_slow_outflows": "失效：缓慢、利率驱动的流出（rates_rising）",
        "failure_issuer_quality": "失效：发行质量差（量不了）",
    }
    wa = N["wide_after_selloffs"]
    how = {
        "spread_state_audit": f"BAA10Y 1993-01 起，393 个月末无缺失；分位 1998-01 起可算；“宽”月份占 {pct(au['share_wide'], 0)}，“窄”占 {pct(au['share_tight'], 0)}。",
        "wide_after_selloffs": f"47 个“宽”月份里，{pct(wa['share_after_loss'], 0)} 在一次 5% 以上的三个月对冲后亏损之后 12 个月内；不到判读线 2/3，也不低于 1/2。没有亏损在先的“宽”月份：2002-08 到 2003-06（库里 LQD 从 2002-07 才有，之前的抛售看不到）、2008-08、2010-10、2011-08、2015-09 到 12。",
        "run_trace_flows": "没跑：ICI 每周资金流不在库里。",
        "run_trace_discount": "没跑：iShares 每日净值不在库里。",
        "wide_spreads_pay": f"P7-1 对冲后 LQD 斜率每季 {pct(l1['slope'], 2)}（分位从 0 到 1），记录的 t {num(l1['t'])}，正确滞后 {num(r1['right_t'])}；P7-2 对冲后 HYG {pct(l2['slope'], 2)}，记录的 t {num(l2['t'])}，正确滞后 {num(r2['right_t'])}。按事先的判读线（较大的 t ≥ 2）记录为成立；按正确滞后两次都不到 2，会是“未定”（结果之后的第二种读法）。结果靠少数几个月：表 3b。",
        "run_exit_then_reentry": "没跑，P7-3 不计数：缺资金流和净值。",
        "tight_spreads_widen": f"“窄”月份之后 24 个月 BAA10Y 平均变宽 {num(tw['tight_mean_change_pp'])} 个百分点（t {num(tw['tight_t_calendar24'])}，38 个月；原先写的 {num(tw['tight_t_nw24'])} 把隔了几年的月份当成相邻，2026-12-23 更正，结果改为未定），所有月份平均 {num(tw['all_mean_change_pp'])}；{pct(tw['tight_share_widened'], 0)} 的“窄”月份之后变宽。",
        "safe_rungs_at_tight": "“窄”月份里短端和 BB 档的风险回报都没有比平时更好，三对都是反的（表 4）。",
        "failure_default_wave": "见表 1。",
        "failure_backstop": "见表 1。",
        "failure_treasuries_sold": "见表 1。",
        "failure_slow_outflows": "见表 1。",
        "failure_issuer_quality": "见表 1。",
    }
    t2 = tbl(
        ["环节", "结果", "怎么量的"],
        [[CN[k], STATUS[res[k]["status"]], how[k]] for k in CN],
        "表 2　推论表的结果（全部 13 行）",
        "每行在读数据之前写好推翻条件（计划 §3）。“未定”是落在判读线之间，或者缺数据没跑。",
        "收益一环有一行记录为成立（利差宽之后多赚，但按正确滞后已不到 2），一行未定（利差窄之后会变宽），一行被否定（安全档）。挤兑痕迹那一半（4 行）因缺数据全部没跑，所以“挤兑时退出”这一部分完全没有检验。",
        K_DESC,
    )
    t3 = tbl(
        [
            "看数",
            "问题",
            "斜率（每季）",
            "记录的 t（滞后 63 行）",
            "单边 p",
            "BH 调整后 p",
            "t（正确滞后 3 个月）",
            "单边 p",
            "月数",
            "账本行",
        ],
        [
            [
                "P7-1",
                "利差分位预测下季度对冲后 LQD",
                pct(l1["slope"], 2),
                num(l1["t"]),
                num(l1["p_value"], 4),
                num(l1["bh_adjusted_p"], 3),
                num(r1["right_t"]),
                num(r1["right_p_one_sided"], 3),
                l1["n"],
                95,
            ],
            [
                "P7-2",
                "利差分位预测下季度对冲后 HYG",
                pct(l2["slope"], 2),
                num(l2["t"]),
                num(l2["p_value"], 4),
                num(l2["bh_adjusted_p"], 3),
                num(r2["right_t"]),
                num(r2["right_p_one_sided"], 3),
                l2["n"],
                96,
            ],
            ["P7-3", "挤兑痕迹", "—", "—", "—", "—", "—", "—", "—", "没跑，不计数"],
        ],
        "表 3　计数看数（信用族，训练期到 2021-12）",
        "斜率是分位从 0（最窄）到 1（最宽）时，下一季度对冲后超额收益的差。记录的 t 是工具算的：它把 63 个交易日的期限当成 Newey-West 滞后 63 行，可是每行是一个月末，63 个交易日的收益只和后面两三行重叠，正确的滞后是 3 个月；记录的行不改，工具由 G238 修。",
        f"两次斜率都为正，但按正确的滞后 LQD t {num(r1['right_t'])}、HYG t {num(r2['right_t'])}，都不到 2。只有两次大的宽利差时期（1998–2003 和 2008–09）和一次短的（2020），独立的情形不多。",
        K_LOOK,
    )
    fm_rows = []
    for lab, key in (
        ("全部训练月份", "all"),
        ("去掉 2009-01 到 06 和 2020-03（反弹月份）", "without_2009-01..06_and_2020-03"),
        (
            "去掉 2008-07 到 2009-06 和 2020-03（整段危机）",
            "without_2008-07..2009-06_and_2020-03",
        ),
        ("全部月份，同一季度的 SPY 收益固定", "same_quarter_SPY_held_fixed"),
    ):
        a, b = fm["LQD"][key], fm["HYG"][key]
        fm_rows.append(
            [
                lab,
                f"{pct(a['slope'], 2)}（t {num(a['t'])}，{a['n']}）",
                f"{pct(b['slope'], 2)}（t {num(b['t'])}，{b['n']}）",
            ]
        )
    t3b = tbl(
        ["样本", "对冲后 LQD：斜率（t，月数）", "对冲后 HYG：斜率（t，月数）"],
        fm_rows,
        "表 3b　结果靠几个月：按信号月份去掉一些月份后的斜率（月度，训练期，滞后 3 个月）",
        "每格是下一季度对冲后收益对分位的斜率。这是对两次记录的看数的描述，不是新的看数，不计数。",
        f"只去掉 2009 年上半年和 2020-03 这 7 个信号月，LQD 的斜率减半、t 降到 {num(fm['LQD']['without_2009-01..06_and_2020-03']['t'])}，HYG 几乎归零（t {num(fm['HYG']['without_2009-01..06_and_2020-03']['t'])}）：结果主要来自危机后的反弹。连 2008 下半年一起去掉，t 又回到 1.9 左右，因为 2008 下半年是“宽了还亏”的月份，它们和反弹月份互相抵消。股票之外的部分：同一季度 SPY 固定后斜率几乎不变（t {num(fm['LQD']['same_quarter_SPY_held_fixed']['t'])}、{num(fm['HYG']['same_quarter_SPY_held_fixed']['t'])}），所以不只是股票暴露。熊市之外的“宽”月份之后一季度平均只有 LQD {pct(dw['LQD']['wide_outside_mean'], 2)}、HYG {pct(dw['HYG']['wide_outside_mean'], 2)}。",
        "描述性 · 2026-12-22 运行 · 主管复核后加，在看数记录之后 · 只读训练期",
    )
    sr_rows = []
    for key, lab in (
        ("VCSH_vs_LQD", "VCSH 对 LQD"),
        ("IGSB_vs_LQD", "IGSB 对 LQD"),
        ("HYBB_vs_HYG", "HYBB 对 HYG"),
    ):
        v = sr[key]
        sr_rows.append(
            [
                lab,
                v["first"],
                v["tight_months"],
                num(v["rung_tight"]),
                num(v["base_tight"]),
                num(v["rung_other"]),
                num(v["base_other"]),
            ]
        )
    t4 = tbl(
        ["一对", "起始月", "“窄”月份数", "安全档·窄", "对照·窄", "安全档·其他", "对照·其他"],
        sr_rows,
        "表 4　安全档：每单位风险的收益（年化超额收益 / 波动）",
        "同月的收益按月末利差状态分组（同期，不是预测）。论点要求“窄”时安全档比对照好得更多。",
        "反过来：VCSH、IGSB 在“窄”月份比 LQD 好的幅度反而小于其他月份；HYBB 在“窄”月份不如 HYG。安全档的倾斜在这段数据里找不到。",
        K_DESC,
    )
    h = P["P4_halves"]
    t5_rows = []
    for k in ("LQD", "HYG"):
        for lab, cn in (("to 2011", "到 2011"), ("2012 on", "2012–2021")):
            r = [f"对冲后 {k}", cn]
            for fl in ("宽", "中间", "窄"):
                v = h[f"{k}|{lab}|{fl}"]
                r.append(f"{pct(v['mean'], 2)}（t {num(v['t'])}，{v['n']}）")
            t5_rows.append(r)
    t5 = tbl(
        ["", "时期", "宽", "中间", "窄"],
        t5_rows,
        "表 5　下季度对冲后收益，按月末利差状态分，训练期前后两半",
        "每格是平均下季度对冲后超额收益，括号里是 t 和月数。两半各自看，判断是不是只靠 2008 一次。",
        "两半方向一致。2012–2021 年“宽”只有 13 个月，但更清楚（LQD t 2.2，HYG t 2.1）；到 2011 年的“宽”里包括 2008 年先亏的月份，所以 LQD t 只有 0.9。“窄”在两半都接近零。",
        K_TRAIN,
    )
    ep_rows = [
        [
            n,
            v["months"],
            num(v["p_before"]),
            num(v["p_max"]),
            pct(v["h_LQD"], 1),
            pct(v["h_HYG"], 1),
        ]
        for n, v in P["P4_episodes"].items()
    ]
    t6 = tbl(
        ["事件", "月份", "前一月分位", "期间最高分位", "对冲后 LQD 合计", "对冲后 HYG 合计"],
        ep_rows,
        "表 6　计划里事先点名的五次事件",
        "分位在事件开始前一个月是多少、期间最高到多少；收益是事件月份的对冲后超额收益相加。",
        "2008 年和 2015 年事件前利差已经“宽”（分位 0.93、0.83），之后还在跌：雷曼期间对冲后 LQD −8.6%、HYG −18.6%。2011 年和 2020 年事件前不宽（0.54、0.13），分位在下跌中才冲上去。利差宽说的是“之后多赚”，不是“下跌已经结束”；宽了还会更宽。挡下跌是挤兑痕迹那一半的事，而那一半没有数据。",
        K_DESC,
    )
    b2 = P["P2_beta_spy"]
    p3 = P["P3_worst5"]
    t7_rows = []
    for k in ("LQD", "HYG"):
        t7_rows.append(
            [f"对冲后 {k}"]
            + [
                f"{num(b2[f'{k}|{fl}']['beta'])}（{b2[f'{k}|{fl}']['n']}）"
                for fl in ("宽", "中间", "窄")
            ]
            + [
                " / ".join(f"{fl} {p3[k]['by_fifth'][fl]}" for fl in ("宽", "中间", "窄"))
                + f"（共 {p3[k]['n']}）"
            ]
        )
    t7 = tbl(
        ["", "对 SPY 的 β：宽", "中间", "窄", "最差 5% 月份落在哪一档（按上月末状态）"],
        t7_rows,
        "表 7　尾部（P3）和对股票的敏感度（P2）",
        "β 是当月对冲后收益对 SPY 超额收益的斜率，按上个月末的状态分组。右列：最差 5% 的月份里，上个月末是宽、中间、窄的各有几个。",
        "HYG 在“宽”之后对股票的 β 是 0.68，中间 0.43、窄 0.35；LQD 差别小（0.28、0.21、0.25）。最差 5% 的月份里，“宽”之后的占 LQD 4/14、HYG 5/12，而“宽”只占所有月份的 17%、16%。按利差加仓，就是在信用和股票一起跌的风险最高时加仓。",
        K_DESC,
    )
    t8 = tbl(
        ["对手状态", "相关系数", "月数", "起始月"],
        [
            [v["label"], num(v["corr"]), v["n"], v["first"]]
            for v in P["P8_corr"].values()
        ]
        + [["基础组合的信用权重", "—", "—", "没算：没有存下按月的权重序列可读"]],
        "表 8　冗余（P8）：利差分位和其他状态的相关",
        "计划规定，相关系数超过 0.7 就算“同一个状态”。",
        "都低于 0.7（最高是 HYG 63 日波动 0.59），利差分位不是波动规则换了个名字。",
        K_DESC,
    )

    # figures
    d = m[m.index <= pd.Period("2025-09", "M")].dropna(subset=["p"])
    x = d.index.to_timestamp()
    f1 = go.Figure()
    for name, (a, b) in ST.EPISODES.items():
        f1.add_vrect(
            x0=pd.Period(a, "M").to_timestamp(),
            x1=(pd.Period(b, "M") + 1).to_timestamp(),
            fillcolor="#cf222e",
            opacity=0.12,
            line_width=0,
        )
    f1.add_hrect(y0=ST.WIDE, y1=1, fillcolor="#bf8700", opacity=0.08, line_width=0)
    f1.add_hrect(y0=0, y1=ST.TIGHT, fillcolor="#0969da", opacity=0.08, line_width=0)
    f1.add_trace(
        go.Scatter(
            x=x, y=d["p"], name="BAA10Y 10 年分位", line=dict(color="#24292f", width=2)
        )
    )
    f1.add_vline(x=pd.Timestamp("2022-01-01"), line_dash="dash", line_color="#57606a")
    f1.update_yaxes(title="分位（0 = 10 年最窄，1 = 最宽）", range=[0, 1.02])
    fig1 = fig_html(
        f1,
        "图 1　利差状态 p<sub>t</sub>（月末），红色 = 计划点名的事件，黄带 = 宽，蓝带 = 窄，虚线 = 训练期结束",
        "线越高，利差在它自己过去 10 年里越宽。",
        "“宽”集中在 1998–2003、2008–09、2011–12、2015–16、2020 几段。2008 和 2015 年事件前利差已宽，之后还在跌；2011 和 2020 年事件前不宽，分位在下跌中才冲上去。",
        K_DESC,
        cover="信用利差（穆迪 Baa 公司债减 10 年期国债）在它自己过去 10 年里排在哪：0 是最窄，1 是最宽",
    )
    f2 = go.Figure()
    for k, col in (("LQD", "#0969da"), ("HYG", "#bf8700")):
        ys = [ws[k][fl]["mean_next_quarter"] for fl in ("tight", "middle", "wide")]
        f2.add_trace(
            go.Bar(
                x=["窄", "中间", "宽"],
                y=[v * 100 for v in ys],
                name=f"对冲后 {k}",
                marker_color=col,
                text=[f"{v * 100:.1f}%" for v in ys],
                textposition="outside",
            )
        )
    f2.update_yaxes(title="下季度对冲后超额收益（%）")
    fig2 = fig_html(
        f2,
        "图 2　下季度对冲后收益，按月末利差状态分（训练期）",
        "每根柱是该状态下的月末之后三个月的平均对冲后超额收益。",
        f"从窄到宽单调上升：LQD 窄 {pct(ws['LQD']['tight']['mean_next_quarter'], 1)}、宽 {pct(ws['LQD']['wide']['mean_next_quarter'], 1)}。这是看数 P7-1、P7-2 的分组描述，不另外计数。",
        K_TRAIN,
    )
    y20 = m[
        (m.index >= pd.Period("2020-01", "M")) & (m.index <= pd.Period("2020-12", "M"))
    ]
    f3 = go.Figure()
    for k, col in (("LQD", "#0969da"), ("HYG", "#bf8700")):
        f3.add_trace(
            go.Bar(
                x=[str(i) for i in y20.index],
                y=y20[f"h_{k}"] * 100,
                name=f"对冲后 {k}",
                marker_color=col,
            )
        )
    f3.update_yaxes(title="当月对冲后超额收益（%）")
    fig3 = fig_html(
        f3,
        "图 3　2020 年每月对冲后收益（美联储 2020-03-23 宣布托底）",
        "每根柱是一个月。",
        "3 月跌、4 月就涨回大半。要等资金流出停止再回去，很可能错过 4 月；这条失效条件要有资金流数据才能检验。",
        K_DESC,
    )

    notation = """<section class="notation"><h3>符号说明</h3><table><thead><tr><th>符号</th><th>读法</th><th>意思（白话）</th><th>单位</th><th>例子（真实数据）</th></tr></thead><tbody>
<tr><td>s<sub>t</sub></td><td>BAA10Y</td><td>穆迪 Baa 级公司债收益率减 10 年期国债收益率，月末</td><td>百分点</td><td>2008-11：6.06（最高）</td></tr>
<tr><td>p<sub>t</sub></td><td>利差分位</td><td>过去 120 个月末里比 s<sub>t</sub> 低的比例；≥ 0.8 叫“宽”，≤ 0.2 叫“窄”</td><td>0 到 1</td><td>2020-03：1.00；2020-12：0.22</td></tr>
<tr><td>x<sup>k</sup><sub>t</sub></td><td>超额收益</td><td>基金 k 当月每天总收益减国库券收益后相加</td><td>每月</td><td>—</td></tr>
<tr><td>β<sup>k</sup><sub>I</sub></td><td>对 IEF 的贝塔</td><td>基金对 7–10 年国债的敏感度，只用到 2021-12 拟合一次</td><td>无</td><td>LQD 0.66，HYG −0.18</td></tr>
<tr><td>h<sup>k</sup><sub>t</sub></td><td>对冲后收益</td><td>x<sup>k</sup><sub>t</sub> − β<sup>k</sup><sub>I</sub> x<sup>IEF</sup><sub>t</sub>，扣掉利率那部分，只剩信用</td><td>每月</td><td>2020-03 LQD：−7.96%</td></tr>
</tbody></table></section>"""
    old = OUT.read_text() if OUT.exists() else ""
    lead = re.search(r"<section id=\"lead-note\"[\s\S]*?</section>", old)
    lead_html = lead.group(0) if lead else ""
    css = (
        "body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:1040px;margin:24px auto;padding:0 16px;color:#1f2328;line-height:1.65}"
        "h1{font-size:1.45em}h2{font-size:1.18em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}h3{font-size:1.05em;margin-top:1.4em}"
        "table{border-collapse:collapse;width:100%;margin:6px 0;font-size:.92em}th,td{border:1px solid #d0d7de;padding:4px 8px;text-align:left;vertical-align:top}"
        "th{background:#f6f8fa}caption{text-align:left;font-weight:600;padding:6px 0}.cap{font-weight:600;margin:16px 0 2px}.kind{color:#57606a;font-size:.85em;margin:0 0 4px}"
        ".how,.means{font-size:.92em;margin:3px 0}.box{border-left:4px solid #0969da;background:#f0f6ff;padding:8px 14px;margin:12px 0}"
        ".toc{background:#f6f8fa;border:1px solid #d0d7de;padding:6px 16px;border-radius:6px}.warn{border-left:4px solid #bf8700;background:#fff8c5;padding:8px 14px}"
    )
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>IDEA-111 一条信用周期规则：数据探索</title>
<style>{css}</style>{plotly_script()}</head><body>
<h1>IDEA-111 一条信用周期规则：利差水平、挤兑痕迹和安全档（数据探索）</h1>{lead_html}
<p class="kind">研究员会话 rf-team-g162-credit-hedge，任务 G226，2026-12-22。计划 2026-12-21 在读任何数据之前提交；BAA10Y 只从 1993 年读（主管 2026-12-22 决定，计划已先改）。2026-12-23 更正两处：国债避险那一条（表 1）和“利差窄之后会变宽”的 t 值（表 2）；收窄的决定不变。</p>
<div class="box"><p><b>先读数据探索（G245，2026-12-22）。</b>美国高收益信用和 Baa 利差的数据探索放在 IDEA-110 和 IDEA-111 共用的一页里：<a href="../2026-12-21_eda_fallen-angels/2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html">2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html</a>。和这张卡直接有关的是第 5、6 节。</p><ol><li><a href="../2026-12-21_eda_fallen-angels/2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html#s1">1. 产品：堕落天使是什么、指数规则、谁被迫卖、五只 ETF</a></li><li><a href="../2026-12-21_eda_fallen-angels/2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html#s2">2. 数据：序列、起点、缺口、零成交日</a></li><li><a href="../2026-12-21_eda_fallen-angels/2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html#s3">3. 分布：肥尾、偏度、同波动下的尾部损失、最差的日子和月份、回撤</a></li><li><a href="../2026-12-21_eda_fallen-angels/2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html#s4">4. 和股票、利率的关系：贝塔、平静和压力月份</a></li><li><a href="../2026-12-21_eda_fallen-angels/2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html#s5">5. 利差和经济周期：NBER 衰退、对齐、宣布日期、没有衰退的变宽、领先</a></li><li><a href="../2026-12-21_eda_fallen-angels/2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html#s6">6. 通胀和政策：CPI、失业、政策利率、曲线、VIX，2022 年</a></li></ol></div>
<div class="toc"><b>目录</b><ol><li>结论（研究员）</li><li>怎么做的</li><li>失效条件逐条对照：表 1</li><li>推论表：表 2</li><li>计数看数：表 3，图 1、图 2</li><li>安全档：表 4</li><li>标准面板：表 5–8，图 3</li><li>建议和失败复盘</li><li>附录：卡片、文献核对和计划（2026-12-21，读数据之前）</li></ol></div>
<h2>1. 结论（研究员）</h2>
<div class="box">
<p><b>利差宽的时候多拿信用、窄的时候少拿：方向对，但证据弱，而且靠几个危机后的反弹月份。安全档那一半被否定；挤兑退出那一半完全没检验。</b>利差分位对下一季度扣掉利率后的信用收益，两次看数的斜率都为正，但按正确的 Newey-West 滞后 LQD t {num(r1['right_t'])}、HYG t {num(r2['right_t'])}（表 3；记录的 3.09、1.90 用错了滞后）。只去掉 2009 年上半年和 2020-03 这 7 个信号月，LQD t 降到 {num(fm['LQD']['without_2009-01..06_and_2020-03']['t'])}，HYG 几乎归零（表 3b）。同季度 SPY 固定后斜率不变，所以那几个月赚的是信用自己的反弹，不只是股票。利差窄之后 24 个月平均变宽 {num(tw['tight_mean_change_pp'])} 个百分点，但 t 只有 {num(tw['tight_t_calendar24'])}，还不能算站得住（2026-12-23 更正，原先写的是 {num(tw['tight_t_nw24'])}）。</p>
<p><b>但这只是“之后多赚”，不是“躲开下跌”。</b>2008-06 到 08 利差已经“宽”，之后一个季度对冲后 HYG 还跌了 10%–27%：宽了还会更宽，卡片的第一条失效条件在 2008 年确实发生（表 1、表 6）。2020 年则相反，事件前利差很窄，是在下跌中才变宽。按利差加仓，是在信用和股票一起跌的风险最高时加仓（表 7）。规则要躲开下跌，得靠挤兑痕迹（资金流、净值折价），而 ICI 资金流和 iShares 净值都不在库里，所以“压力→痕迹→退出”这条链和第 3 次看数都没跑。2022 年利差从没到“宽”，利差规则那一年不加不减，对冲后 LQD 仍亏 {pct(-so['2022_hedged_LQD'], 1)}。</p>
<p><b>建议：收窄到利差水平这一部分</b>，作为基础组合信用仓位的调节器再写规格，但要说清它实际上是“危机后利差还很宽时加信用”，独立的情形只有 2009 和 2020 两次，2008 下半年那样“宽了还更宽”的月份要事先写好加仓节奏；放弃安全档倾斜；挤兑退出部分等负责人决定是否手工下载 ICI 资金流和 iShares 净值，没有数据之前不算检验过。</p>
</div>
<h2>2. 怎么做的</h2>
<ol><li><b>利差状态：</b>BAA10Y 月末值在它自己过去 120 个月末里的分位 p<sub>t</sub>，至少要 60 个，1993-01 起读，所以 1998-01 起可算。按发布时间读，无前视。</li>
<li><b>对冲后信用收益：</b>LQD（2002-08 起）和 HYG（2007-05 起）的月度超额收益，减去 β × IEF 的超额收益；β 只用到 2021-12 拟合一次（LQD 0.66，t 7.7；HYG −0.18，t −1.1）。</li>
<li><b>检验：</b>推论表 13 行，推翻条件事先写好；两次计数看数（信用族），只读训练期到 2021-12，t 同时给记录值和正确滞后的值；按状态分组的收益描述只读训练期，在看数记录之后跑。</li>
<li><b>没做的：</b>挤兑痕迹（4 行和第 3 次看数）缺数据；发行质量量不了；不读 2025-09-30 以后的数据，不做筛选。</li></ol>
{notation}
<h2>3. 失效条件逐条对照</h2>
{t1}
<h2>4. 推论表</h2>
<div class="warn"><b>没检验的部分：</b>挤兑痕迹（基金资金流、LQD 净值折价）、痕迹亮时退出再回来（第 3 次看数）、央行托底和缓慢流出两条失效条件。原因：ICI 每周资金流和 iShares 每日净值不在库里（ici.org 拒绝脚本，iShares 下载链接只给网页）。这一半的结论现在是“不知道”，不是“不成立”。</div>
{t2}
<h2>5. 计数看数</h2>
{t3}
{t3b}
<p class="kind">短窗口：1998-01 到 2002-12 的分位只用了 {sw['previous_month_ends_range'][0]} 到 {sw['previous_month_ends_range'][1]} 个月末（不到 10 年）。这段时间的“宽”月份有 {len(sw['wide_months_on_short_window'])} 个，其中进入 P7-1 样本的是 2002-08 到 12 这 {len(sw['wide_on_short_window_in_P7-1_sample'])} 个（LQD 训练期“宽”月份共 47 个）；2003-01 到 06 的 6 个“宽”月份已是满 10 年。</p>
{fig1}
{fig2}
<h2>6. 安全档</h2>
{t4}
<h2>7. 标准面板</h2>
<p>P1 输入审计在表 2 第一行：BAA10Y 393 个月末无缺失，最低 {num(au['level_min'])}、最高 {num(au['level_max'])}（{au['level_max_month']}）。</p>
{t5}
{t6}
{t7}
{t8}
{fig3}
<h2>8. 建议和失败复盘</h2>
<p><b>建议：收窄。</b>保留“利差宽多拿、窄少拿”，作为基础组合信用仓位的调节器，但按正确滞后证据弱（t 1.6、1.2），且主要来自 2009 年上半年和 2020-03 的反弹；放弃安全档；挤兑退出待数据。</p>
<h3>哪里失败</h3>
<p>违约潮这条失效条件在 2008 年发生了：2008-06 到 08 利差已宽，之后一个季度对冲后 HYG 跌 10%–27%；计划用的 equity_bear 到 2008-09 才亮，所以这一行的结果是未定，问题出在指标上。安全档一行（<code>safe_rungs_at_tight</code>）被否定：三对里“窄”月份的风险回报差都比其他月份小（VCSH −0.22、IGSB −0.08、HYBB −0.17，表 4）。压力一行未定：62% 的“宽”月份之前有抛售，在 1/2 和 2/3 之间。</p>
<h3>为什么，在数据里</h3>
<p>83 个“窄”月份里 9 个在 2005–07 年，其余都在 2016 年以后（2017–19 年 28 个，2021 年 12 个，2023–25 年 29 个）。这些月份里 VCSH、IGSB 的风险回报接近零（−0.03、−0.01），对照 LQD 也接近零（−0.08、−0.10）：大家都不赚钱，短端的优势不比平时大，它的好处出在其他月份。HYBB 只有 2020-11 以后的数据，“窄”月份里 0.46，不如 HYG 的 0.58。压力未定，是因为 2002-08 到 2003-06 的“宽”来自 2002 年的抛售，而库里 LQD 从 2002-07 才有，看不到那次抛售。</p>
<h3>范围比较</h3>
<table><thead><tr><th>卡片定死的选择</th><th>其他做法</th><th>数据怎么说</th></tr></thead><tbody>
<tr><td>按利差水平调信用</td><td>按波动调（IDEA-090）；按 VIX 曲线（IDEA-094）</td><td>相关 0.26–0.59，不是同一个状态（表 8）；收益比较留给规格</td></tr>
<tr><td>窄时换到短端和 BB 档</td><td>窄时减信用、加国库券</td><td>安全档被否定；“窄”之后下季度对冲后收益接近零（图 2），减仓更直接</td></tr>
<tr><td>挤兑时退到国库券</td><td>退到国债</td><td>2026-12-23 更正：到 2021 年，波动跳升当天国债多半在涨，能避险；2022 年以后不行，2020 年 3 月抢现金时也跌（表 1 第三行）。选国库券，是为了只检验信用这一件事</td></tr>
</tbody></table>
<h3>还要补什么</h3>
<ol><li>规格（等主管）：月末按 p<sub>t</sub> 调基础组合的信用权重，宽多窄少，对冲利率，和基础组合比同等波动、同等回撤。“宽了还会更宽”（2008-06 到 08）和“加仓时正是股票风险最高时”这两点，要在规格里事先写清加仓的节奏或上限，不能看了 2008 再定。</li>
<li>挤兑痕迹：手工下载 ICI 每周资金流和 iShares LQD、HYG 每日净值（免费），入库验证、所有者签收后再跑 B 部分和第 3 次看数。</li>
<li>2002 年之前的抛售：用 LQD 以外、从 1990 年代就有的信用总收益数据（如果免费）补上压力一行；目前没有。</li></ol>
<h2>9. 附录：卡片、文献核对和计划（2026-12-21，读数据之前）</h2>
<p class="kind">原样保留读数据之前的页面内容，表格重编为附表 A1–A5；第一节“结论”已被本页第 1 节取代，未保留。</p>
{appendix()}
</body></html>"""
    OUT.write_text(html)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
