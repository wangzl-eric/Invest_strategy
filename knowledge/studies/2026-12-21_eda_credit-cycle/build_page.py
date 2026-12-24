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
from knowledge.shared.table_fold import short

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
STATUS = {"holds": "成立", "refuted": "不成立", "undecided": "说不清"}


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
        f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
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
        f"<p class='cap'>{label}</p>{div}"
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
            "说不清；2008 年确实发生过",
            f"2008-06 到 08 利差已经“宽”（分位 0.87–0.93），这三个月末之后一个季度 LQD（扣掉利率）跌 11%–13%、HYG 跌 10%–27%。但事先选的熊市指标到 2008-09 才亮，把这三个月算在熊市外，所以只能记说不清。熊市里的 11 个“宽”月份（2008-09 到 2009-06、2020-03）之后反而平均 LQD {pct(dw['LQD']['wide_in_bear_mean'], 1)}、HYG {pct(dw['HYG']['wide_in_bear_mean'], 1)}。",
        ],
        [
            "央行托底让挤兑提前结束，等资金流转正再回去就晚了",
            "没测（缺数据）",
            "要用资金流或净值折价的“痕迹”何时熄灭来判断，ICI 资金流和 iShares 净值都不在库里。能看到的：2020-03 LQD（扣掉利率）−8.0%，2020-04 就 +4.7%（图 3）。",
        ],
        [
            "挤兑时国债也被卖，从信用换到国债不是避险",
            STATUS[res["failure_treasuries_sold"]["status"]],
            f"波动跳升当天，IEF 多半是涨的：{ts['spike_days']} 天里 {pct(ts['IEF_share_up_on_spike'], 1)} 上涨（平时 {pct(ts['IEF_share_up_other'], 1)}），平均 {num(ts['IEF_mean_bp_on_spike'], 1)} 个基点。到 2021 年是 {pct(ts['to_2021']['spike']['share_up'], 1)}，2022 年以后只有 {pct(ts['2022_to_2025-09']['spike']['share_up'], 1)}，不再避险。例外是抢现金：2020-03-09 到 18 日 IEF 跌 {pct(-ts['2020-03-09_to_18']['IEF'], 1)}。2026-12-23 更正：原先写“成立”，是因为把 VIX 晚读了一天，看成了跳升的第二天。退出仍去国库券，理由换成：这个检验只问信用，换成长一点的国债就多押了一个利率方向。",
        ],
        [
            "资金流出缓慢、由利率驱动、没有抛售（2022）：痕迹亮了，退出白付成本",
            "没测（缺数据）",
            f"痕迹需要资金流数据。能看到的：2022 年 LQD（扣掉利率） {pct(so['2022_hedged_LQD'], 1)}、HYG {pct(so['2022_hedged_HYG'], 1)}，而利差分位只在 {num(so['2022_p_range'][0])} 到 {num(so['2022_p_range'][1])} 之间，从没到“宽”。利差规则在 2022 年不会减仓，也不会加仓。",
        ],
        [
            "利差宽但新发行质量差，任何利差下信用收益都低",
            "量不了",
            "库里没有免费的发行人质量或高收益发行占比序列。",
        ],
    ]
    t1 = tbl(
        ["什么时候会失效", "结果", "数字"],
        fail_rows,
        "表 1　五种会失效的情形，逐条看",
        "第一列是卡片上写的五种会失效的情形，后面是数据里看到的。",
        "2008 年的违约潮那次，利差宽了之后真的先亏；国债多半能避险，但 2022 年以后不再可靠；两条缺数据没测，一条量不了。",
        "卡片 2026-12-21 · 计划 2026-12-21 · 结果 2026-12-22",
    )

    CN = {
        "spread_state_audit": "利差的位置每月都算得出",
        "wide_after_selloffs": "利差变宽前先有抛售",
        "run_trace_flows": "基金资金流能看出有人被迫卖",
        "run_trace_discount": "LQD 比净值便宜能看出有人被迫卖",
        "wide_spreads_pay": "利差宽之后扣掉利率的公司债多赚（第一次看收益、第二次看收益）",
        "run_exit_then_reentry": "被迫卖出时退出，卖完再回来（第三次看收益）",
        "tight_spreads_widen": "利差窄之后会变宽",
        "safe_rungs_at_tight": "利差窄时，短期债和 BB 档更划算",
        "failure_default_wave": "会失效：违约潮",
        "failure_backstop": "会失效：央行托底",
        "failure_treasuries_sold": "会失效：国债也被卖",
        "failure_slow_outflows": "会失效：利率上升引起的缓慢流出",
        "failure_issuer_quality": "会失效：新债质量差",
    }
    wa = N["wide_after_selloffs"]
    how = {
        "spread_state_audit": f"BAA10Y 1993-01 起，393 个月末无缺失；分位 1998-01 起可算；“宽”月份占 {pct(au['share_wide'], 0)}，“窄”占 {pct(au['share_tight'], 0)}。",
        "wide_after_selloffs": f"47 个“宽”月份里，{pct(wa['share_after_loss'], 0)} 在一次 5% 以上的三个月对冲后亏损之后 12 个月内；不到判读线 2/3，也不低于 1/2。没有亏损在先的“宽”月份：2002-08 到 2003-06（库里 LQD 从 2002-07 才有，之前的抛售看不到）、2008-08、2010-10、2011-08、2015-09 到 12。",
        "run_trace_flows": "没跑：ICI 每周资金流不在库里。",
        "run_trace_discount": "没跑：iShares 每日净值不在库里。",
        "wide_spreads_pay": f"第一次看收益 LQD（扣掉利率）斜率每季 {pct(l1['slope'], 2)}（分位从 0 到 1），记录的 t {num(l1['t'])}，正确滞后 {num(r1['right_t'])}；第二次看收益 HYG（扣掉利率） {pct(l2['slope'], 2)}，记录的 t {num(l2['t'])}，正确滞后 {num(r2['right_t'])}。按事先的判读线（较大的 t ≥ 2）记录为成立；按正确滞后两次都不到 2，会是“说不清”（结果之后的第二种读法）。结果靠少数几个月：表 4。",
        "run_exit_then_reentry": "没跑，第三次看收益不算：缺资金流和净值。",
        "tight_spreads_widen": f"“窄”月份之后 24 个月 BAA10Y 平均变宽 {num(tw['tight_mean_change_pp'])} 个百分点（t {num(tw['tight_t_calendar24'])}，38 个月；原先写的 {num(tw['tight_t_nw24'])} 把隔了几年的月份当成相邻，2026-12-23 更正，结果改为说不清），所有月份平均 {num(tw['all_mean_change_pp'])}；{pct(tw['tight_share_widened'], 0)} 的“窄”月份之后变宽。",
        "safe_rungs_at_tight": "“窄”月份里短端和 BB 档的风险回报都没有比平时更好，三对都是反的（表 5）。",
        "failure_default_wave": "见表 1。",
        "failure_backstop": "见表 1。",
        "failure_treasuries_sold": "见表 1。",
        "failure_slow_outflows": "见表 1。",
        "failure_issuer_quality": "见表 1。",
    }
    t2 = tbl(
        ["环节", "结果", "怎么量的"],
        [[CN[k], STATUS[res[k]["status"]], how[k]] for k in CN],
        "表 2　13 条推论的结果",
        "什么算推翻，都在读数据之前写好。“说不清”是落在中间，或者缺数据没测。",
        "关于收益的几条里，“利差宽之后多赚”记录为成立，但算法改正后 t 不到 2；“利差窄之后会变宽”说不清；“换到更安全的债”不成立。“被迫卖出时退出”的 4 条缺数据，都没有测。",
        K_DESC,
    )
    t3 = short(
        tbl(
            [
                "",
                "问题",
                "多赚多少（每季）",
                "当时记录的 t",
                "单边 p",
                "碰巧的概率（同类校正后）",
                "t（改正后）",
                "单边 p",
                "月数",
                "账本行",
            ],
            [
                [
                    "P7-1",
                    "利差宽，下一季度 LQD 多赚吗",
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
                    "利差宽，下一季度 HYG 多赚吗",
                    pct(l2["slope"], 2),
                    num(l2["t"]),
                    num(l2["p_value"], 4),
                    num(l2["bh_adjusted_p"], 3),
                    num(r2["right_t"]),
                    num(r2["right_p_one_sided"], 3),
                    l2["n"],
                    96,
                ],
                [
                    "P7-3",
                    "别人被迫卖之后，下个月 LQD 多赚吗",
                    "—",
                    "—",
                    "—",
                    "—",
                    "—",
                    "—",
                    "—",
                    "没跑，不算",
                ],
            ],
            "表 3　利差的位置能不能预测下一季度的收益（到 2021-12）",
            "“多赚多少”是利差从最窄到最宽，下一季度（已扣掉利率）的差别。当时记录的 t 是 3.09 和 1.90，算法把重叠的月份算错了，改正后的在表里。",
            f"两次都是利差越宽赚得越多，但 LQD 的 t {num(r1['right_t'])}、HYG t {num(r2['right_t'])}，都不到 2。利差宽的时期有五段：1998–2003（LQD 只赶上最后 11 个月）、2008–09、2010–12（断断续续 9 个月）、2015–16（6 个月）和 2020（3 个月）。多赚的部分主要靠 2009 年上半年和 2020 年 3 月的反弹（表 4），独立的情形还是不多。",
            K_LOOK,
        ),
        [0, 1, 2, 6, 8],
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
        ["样本", "LQD（扣掉利率）：斜率（t，月数）", "HYG（扣掉利率）：斜率（t，月数）"],
        fm_rows,
        "表 4　去掉几个月以后还剩多少",
        "每格是利差从最窄到最宽，下一季度多赚多少，括号里是 t 和月数。",
        f"只去掉 2009 年上半年和 2020-03 这 7 个信号月，LQD 的斜率减半、t 降到 {num(fm['LQD']['without_2009-01..06_and_2020-03']['t'])}，HYG 几乎归零（t {num(fm['HYG']['without_2009-01..06_and_2020-03']['t'])}）：结果主要来自危机后的反弹。连 2008 下半年一起去掉，t 又回到 1.9 左右，因为 2008 下半年是“宽了还亏”的月份，它们和反弹月份互相抵消。股票之外的部分：把同一季度的股票涨跌算进去，差别几乎不变（t {num(fm['LQD']['same_quarter_SPY_held_fixed']['t'])}、{num(fm['HYG']['same_quarter_SPY_held_fixed']['t'])}），所以不只是跟着股票涨。熊市之外的“宽”月份之后一季度平均只有 LQD {pct(dw['LQD']['wide_outside_mean'], 2)}、HYG {pct(dw['HYG']['wide_outside_mean'], 2)}。",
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
        ["一对", "起始月", "“窄”月份数", "更安全的债·窄", "对照·窄", "更安全的债·其他", "对照·其他"],
        sr_rows,
        "表 5　更安全的债，每一份波动赚多少（年化多赚 / 波动）",
        "按同一个月末的利差分组。如果想法对，利差窄时，更安全的债应该比对照好得更多。",
        "反过来：VCSH、IGSB 在“窄”月份比 LQD 好的幅度反而小于其他月份；HYBB 在“窄”月份不如 HYG。这段数据里看不到换过去的好处。",
        K_DESC,
    )
    h = P["P4_halves"]
    t5_rows = []
    for k in ("LQD", "HYG"):
        for lab, cn in (("to 2011", "到 2011"), ("2012 on", "2012–2021")):
            r = [f"{k}（扣掉利率）", cn]
            for fl in ("宽", "中间", "窄"):
                v = h[f"{k}|{lab}|{fl}"]
                r.append(f"{pct(v['mean'], 2)}（t {num(v['t'])}，{v['n']}）")
            t5_rows.append(r)
    t5 = tbl(
        ["", "时期", "宽", "中间", "窄"],
        t5_rows,
        "表 6　下一季度的收益，按利差宽窄分，前后两半",
        "括号里是 t 和月数。分两半看，是不是只靠 2008 年那一次。",
        "两半方向一致。2012–2021 年“宽”只有 13 个月，但更清楚（LQD t 2.2，HYG t 2.1）；到 2011 年的“宽”里包括 2008 年先亏的月份，所以 LQD t 只有 0.9。“窄”在两半都接近零。",
        K_TRAIN,
    )
    ep_rows = [
        [
            {"Lehman": "雷曼倒闭"}.get(n, n),
            v["months"].replace(" to ", " 到 "),
            num(v["p_before"]),
            num(v["p_max"]),
            pct(v["h_LQD"], 1),
            pct(v["h_HYG"], 1),
        ]
        for n, v in P["P4_episodes"].items()
    ]
    t6 = tbl(
        ["事件", "月份", "前一月利差的位置", "期间最宽", "LQD（扣掉利率）合计", "HYG（扣掉利率）合计"],
        ep_rows,
        "表 7　事先点名的五次事件",
        "利差的位置：0 最窄，1 最宽。收益是事件各月扣掉利率后相加。",
        "2008 年和 2015 年事件前利差已经“宽”（分位 0.93、0.83），之后还在跌：雷曼期间 LQD（扣掉利率）−8.6%、HYG −18.6%。2011 年和 2020 年事件前不宽（0.54、0.13），分位在下跌中才冲上去。利差宽说的是“之后多赚”，不是“下跌已经结束”；宽了还会更宽。想躲开下跌，要靠“被迫卖出”那一半，而那一半没有数据。",
        K_DESC,
    )
    b2 = P["P2_beta_spy"]
    p3 = P["P3_worst5"]
    t7_rows = []
    for k in ("LQD", "HYG"):
        t7_rows.append(
            [f"{k}（扣掉利率）"]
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
        ["", "跟股票跌多少：宽", "中间", "窄", "最差 5% 的月份落在哪一档"],
        t7_rows,
        "表 8　利差宽的时候，公司债跟着股票跌得更多吗",
        "每格是股票跌 1% 时它大约跟着跌多少，括号里是月数，按上个月末的利差分组。最后一列：最差的 5% 的月份，前一个月末利差是宽、中间还是窄。",
        "HYG 在“宽”之后对股票的 β 是 0.68，中间 0.43、窄 0.35；LQD 差别小（0.28、0.21、0.25）。最差 5% 的月份里，“宽”之后的占 LQD 4/14、HYG 5/12，而“宽”只占所有月份的 17%、16%。按利差加仓，就是在信用和股票一起跌的风险最高时加仓。",
        K_DESC,
    )
    t8 = tbl(
        ["别的指标", "相关系数", "月数", "起始月"],
        [
            [v["label"], num(v["corr"]), v["n"], v["first"]]
            for v in P["P8_corr"].values()
        ]
        + [["基础组合的信用权重", "—", "—", "没算：没有存下每月的权重"]],
        "表 9　利差的位置和别的指标是不是同一回事",
        "相关系数超过 0.7 就算同一回事。",
        "都低于 0.7（最高是 HYG 63 日波动 0.59），利差的位置不是波动规则换了个名字。",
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
        "图 1　利差排在自己过去十年的什么位置（0 最窄，1 最宽）；红色是事先点名的事件，黄带是宽，蓝带是窄。数据：穆迪 Baa 收益率，经 FRED（圣路易斯联储）；版权归穆迪",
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
                name=f"{k}（扣掉利率）",
                marker_color=col,
                text=[f"{v * 100:.1f}%" for v in ys],
                textposition="outside",
            )
        )
    f2.update_yaxes(title="下季度对冲后超额收益（%）")
    fig2 = fig_html(
        f2,
        "图 2　下一季度的收益，按月末利差的宽窄分（到 2021-12）。数据：穆迪 Baa 收益率，经 FRED（圣路易斯联储）；版权归穆迪",
        "每根柱是之后三个月平均多赚多少（已扣掉利率）。",
        f"从窄到宽单调上升：LQD 窄 {pct(ws['LQD']['tight']['mean_next_quarter'], 1)}、宽 {pct(ws['LQD']['wide']['mean_next_quarter'], 1)}。",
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
                name=f"{k}（扣掉利率）",
                marker_color=col,
            )
        )
    f3.update_yaxes(title="当月对冲后超额收益（%）")
    fig3 = fig_html(
        f3,
        "图 3　2020 年每个月的收益，已扣掉利率（美联储 2020-03-23 宣布托底）",
        "每根柱是一个月。",
        "3 月跌、4 月就涨回大半。要等资金流出停止再回去，很可能错过 4 月；这条失效条件要有资金流数据才能检验。",
        K_DESC,
    )

    notation = """<section class="notation"><table><thead><tr><th>符号</th><th>读法</th><th>意思（白话）</th><th>单位</th><th>例子（真实数据）</th></tr></thead><tbody>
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
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>IDEA-111 公司债利差变宽时多买，行不行</title>
<style>{css}</style>{plotly_script()}</head><body>
<h1>公司债的利差变宽时多买、变窄时少买，行不行？方向对，证据弱（IDEA-111）</h1>{lead_html}
<p class="kind">2026-12-22 · 美国公司债，1998 年到 2025 年 9 月 · 2026-12-23 更正过两处，见“出处”。</p>
<h2>1. 结论</h2>
<div class="box">
<p><b>方向对，证据弱，而且主要靠几个危机后的反弹月份。</b>“利差”是公司债比国债多给的利息。利差排在过去十年偏宽的位置时，下一季度的公司债（扣掉利率那部分）确实多赚一些，但差别还看不清：投资级 LQD 的 t 是 {num(r1['right_t'])}，高收益 HYG 是 {num(r2['right_t'])}（t 是平均差别相当于平常晃动的几倍，2 以上才算看得清）。去掉 2009 年上半年和 2020 年 3 月这 7 个月，LQD 降到 {num(fm['LQD']['without_2009-01..06_and_2020-03']['t'])}，HYG 几乎归零（表 4）。</p>
<p><b>它说的是“之后多赚”，不是“能躲开下跌”。</b>2008 年 6 到 8 月利差已经宽了，之后一个季度 HYG 还跌了 10%–27%。利差宽的时候，HYG 跟着股票跌得也更多（表 8）。</p>
<p>利差窄时换到短期债和 BB 档，不成立（表 5）。“别人被迫卖的时候先退出”这一半没有检验，因为缺基金资金流和基金净值的数据。2022 年利差从没到过“宽”，这条规则那一年什么都不会做，LQD 扣掉利率后仍亏 {pct(-so['2022_hedged_LQD'], 1)}。</p>
<p><b>当时的建议：</b>只留下“按利差宽窄调公司债仓位”这一部分。</p>
<p>等你：要不要手工下载美国基金业协会（ICI）的每周资金流和 iShares 的基金净值（免费）。没有它们，“被迫卖出”那一半就没法检验。</p>
</div>
<p class="kind">先看背景：<a href="../2026-12-21_eda_fallen-angels/2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html">高收益债和堕落天使：数据探索</a>，和这一页有关的是第 5、6 节。</p>
<h2>2. 怎么做的</h2>
<ol><li><b>利差状态：</b>每个月末，看 Baa 级公司债比十年期国债多给的利息，排在它自己过去十年里的什么位置：0 是最窄，1 是最宽。至少要有五年历史，所以从 1998-01 算起。只用当时能看到的数。</li>
<li><b>扣掉利率的公司债收益：</b>LQD（投资级，2002-08 起）和 HYG（高收益，2007-05 起）每月比国库券多赚的部分，再减去跟着国债走的那部分。跟多少只用 2021-12 以前的数据估一次：LQD 是 IEF（7–10 年国债）的 0.66 倍，HYG 是 −0.18 倍。</li>
<li><b>检验：</b>13 条推论，什么算推翻事先写好；其中两次看未来的收益，只用到 2021-12。</li>
<li><b>没做的：</b>“被迫卖出”的 4 条推论缺数据；新债质量量不了；不读 2025-09-30 以后的数据。这一步只看想法有没有道理，还没有做回测，所以没有收益曲线。</li></ol>
<details><summary>符号说明</summary>{notation}</details>
<h2>3. 什么时候会失效，逐条看</h2>
{t1}
<h2>4. 13 条推论，逐条看</h2>
<div class="warn">“别人被迫卖的时候先退出，卖完再回来”这一半没有检验：缺基金每周资金流和基金每日净值，两家网站都不让程序下载。这一半现在是“不知道”，不是“不成立”。</div>
{t2}
<h2>5. 看未来收益的两次检验</h2>
{t3}
{t3b}
<p class="kind">1998-01 到 2002-12 的位置只用了 {sw['previous_month_ends_range'][0]} 到 {sw['previous_month_ends_range'][1]} 个月的历史，不到十年。这段时间有 {len(sw['wide_months_on_short_window'])} 个“宽”月份，进入 LQD 检验的只有 {len(sw['wide_on_short_window_in_P7-1_sample'])} 个（一共 47 个）。</p>
{fig1}
{fig2}
<h2>6. 利差窄时换到更安全的债，有没有用</h2>
{t4}
<h2>7. 分时期、分事件看</h2>
<p>利差的月末数据 393 个月没有缺失，最低 {num(au['level_min'])} 个百分点，最高 {num(au['level_max'])}（{au['level_max_month']}）。</p>
{t5}
{t6}
{t7}
{t8}
{fig3}
<h2>8. 哪里没成，还要补什么</h2>
<h3>哪里失败</h3>
<p>2008 年真的发生了“宽了还更宽”：6 到 8 月利差已宽，之后一个季度 HYG 跌 10%–27%。事先选的熊市指标到 2008-09 才亮，晚了一个季度，所以这一条只能记“说不清”。换到更安全的债不成立：三对里，利差窄的月份优势都比其他月份小（VCSH −0.22、IGSB −0.08、HYBB −0.17，表 5）。“利差变宽前先有抛售”说不清：62% 的“宽”月份之前有抛售，落在事先定的一半和三分之二之间。</p>
<h3>为什么，在数据里</h3>
<p>83 个“窄”月份里 9 个在 2005–07 年，其余都在 2016 年以后（2017–19 年 28 个，2021 年 12 个，2023–25 年 29 个）。这些月份里 VCSH、IGSB 的风险回报接近零（−0.03、−0.01），对照 LQD 也接近零（−0.08、−0.10）：大家都不赚钱，短端的优势不比平时大，它的好处出在其他月份。HYBB 只有 2020-11 以后的数据，“窄”月份里 0.46，不如 HYG 的 0.58。压力说不清，是因为 2002-08 到 2003-06 的“宽”来自 2002 年的抛售，而库里 LQD 从 2002-07 才有，看不到那次抛售。</p>
<h3>当时定死的选择，换一种会怎样</h3>
<table><thead><tr><th>卡片定死的选择</th><th>其他做法</th><th>数据怎么说</th></tr></thead><tbody>
<tr><td>按利差水平调信用</td><td>按波动调（IDEA-090）；按 VIX 曲线（IDEA-094）</td><td>相关 0.26–0.59，不是同一个状态（表 9）；收益比较留给规格</td></tr>
<tr><td>窄时换到短端和 BB 档</td><td>窄时减信用、加国库券</td><td>安全档不成立；“窄”之后下季度对冲后收益接近零（图 2），减仓更直接</td></tr>
<tr><td>挤兑时退到国库券</td><td>退到国债</td><td>2026-12-23 更正：到 2021 年，波动跳升当天国债多半在涨，能避险；2022 年以后不行，2020 年 3 月抢现金时也跌（表 1 第三行）。选国库券，是为了只检验信用这一件事</td></tr>
</tbody></table>
<h3>还要补什么</h3>
<ol><li>写清规则：每月末按利差的位置调公司债的仓位，宽多窄少，对冲利率，和底仓比同样的波动、同样的回撤。“宽了还会更宽”和“加仓时正是股票风险最高时”这两点，要事先写清加仓的节奏或上限，不能看了 2008 年再定。</li>
<li>“被迫卖出”的痕迹：手工下载 ICI 每周资金流和 iShares 的 LQD、HYG 每日净值（免费），核对过再检验。</li>
<li>2002 年之前的抛售：用 LQD 以外、从 1990 年代就有的信用总收益数据（如果免费）补上“之前有没有抛售”这一条；目前没有。</li></ol>
<h2>9. 读数据之前写的计划</h2>
<details><summary>点开看：卡片、文献核对和计划（2026-12-21，原样保留）</summary>
{appendix()}
</details>
<h2>10. 出处</h2>
<details><summary>数据、更正和记录（给研究员看）</summary><p>计划 2026-12-21 在读任何数据之前提交。利差是 FRED 的 BAA10Y（穆迪 Baa 收益率减十年期国债），只从 1993 年读。结果 2026-12-22 生成；描述用的月度数据到 2025-09-30，看未来收益的检验只到 2021-12。</p><p>2026-12-23 更正两处：国债能不能避险那一条（表 1）；“利差窄之后会变宽”的 t 从 {num(tw['tight_t_nw24'])} 改为 {num(tw['tight_t_calendar24'])}（表 2），因为原来把隔了几年的月份当成相邻。两次看收益的检验记在信号账本第 95、96 行；记录的 t 是 3.09 和 1.90，算法把重叠的月份算多了，正确的是 1.64 和 1.15，记录本身不改。</p></details>
</body></html>"""
    OUT.write_text(html)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
