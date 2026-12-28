"""IDEA-103 page in Chinese (G157): 2026-12-17_IDEA-103_久期趋势买保险_数据探索.html from the saved results (no new statistic).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-16_eda_duration-insurance/build_page.py``.
Reads results/rest.json, results/p7_looks.json, results/post_hoc.json, results/regimes.json and the two daily files.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script

HERE = Path(__file__).resolve().parent
R = HERE / "results"
WIN_CN = {
    "1973-74": "1973–74 滞胀熊市",
    "1977-81": "1977–81 利率大熊市",
    "1987": "1987 股灾",
    "2000-02": "2000–02 科网泡沫",
    "2008": "2008 金融危机",
    "2020-03": "2020-03 疫情",
}


def pc(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def nm(x, k=2):
    return "—" if x is None else f"{x:+.{k}f}"


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


NOTATION_HEAD = ["符号", "读法", "意思（白话）", "单位", "例子（真实数据）"]


def notation(rows) -> str:
    """符号说明 table right under a formula (owner, 2026-12-16): one row per symbol, examples from saved values."""
    h = "".join(f"<th>{x}</th>" for x in NOTATION_HEAD)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<section class='notation'><h3>符号说明</h3><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></section>"


def stat_row(name, m):
    return [name, f"{m['sharpe']:.2f}", f"{m['t']:.2f}", pc(m["ann_return"]), pc(m["max_dd"]), f"{m['calmar']:.3f}",
            pc(m["worst_month"]), nm(m["skew_monthly"]), pc(m["worst_1pct_day_mean"], 2)]  # fmt: skip


STAT_HEAD = ["", "夏普", "t", "年化", "最大回撤", "卡玛", "最差月", "月度偏度", "最差 1% 天均值"]


def main() -> None:
    r = json.loads((R / "rest.json").read_text())
    lk = json.loads((R / "p7_looks.json").read_text())
    ph = json.loads((R / "post_hoc.json").read_text())
    reg = json.loads((R / "regimes.json").read_text())
    sd = pd.read_csv(R / "sleeve_daily.csv.gz", index_col=0, parse_dates=True)
    px = pd.read_csv(R / "proxy_daily.csv.gz", index_col=0, parse_dates=True)
    sl, pp, p6, w = (
        r["sleeve"],
        r["premium_payout"],
        r["proxy_6040"],
        r["proxy_windows"],
    )
    nb, g = r["neighbourhood"], r["grid"]
    lu = nb["luck"]
    p6_ = r["proxy_6040"]["plain"]
    pass_a = [
        L
        for L in g
        if g[L]["proxy"]["A"]["max_dd"] > p6_["max_dd"]
        and g[L]["proxy"]["A"]["calmar"] > p6_["calmar"]
    ]
    pass_b = [
        L
        for L in g
        if g[L]["proxy"]["B"]["max_dd"] > p6_["max_dd"]
        and g[L]["proxy"]["B"]["calmar"] > p6_["calmar"]
    ]

    s_specs = {
        "L": BookSpec(
            "M-100 十年期国债一直做多", "FRED 十年期常数久期，超额收益，事前 10% 波动", "#7f7f7f", dash="dash"
        ),
        "A": BookSpec("M-101 保险 A：趋势向下就空仓", "趋势分 > 0 持有，否则清零", "#1f77b4"),
        "B": BookSpec(
            "M-102 保险 B：趋势向下就做空", "趋势分 −1 做空（年费 0.50%），0 空仓，+1 做多", "#d62728", main=True
        ),
    }
    for s in s_specs.values():
        s.excess = True  # returns above cash already
    c1 = book_chart(
        sd[["L", "A", "B"]],
        s_specs,
        presets=[
            ("全程", "1963-02-01"),
            ("1982 起（去掉长熊市）", "1982-01-04"),
            ("2000 起", "2000-01-03"),
        ],
        element_id="c1",
        fig_label="图 1",
        table_label="表 3",
        caption="1963-02 至 2021-12（训练期）。单只十年期国债，日度超额收益（相对三个月国库券），事前 10% 波动，每次调仓按名义的 2 个基点扣成本。",
    )
    p_specs = {
        "plain": BookSpec(
            "M-103 60/40 代理",
            "60% 股票（Ken French 市场超额收益）+ 40% 十年期（不加杠杆），每月初再平衡",
            "#7f7f7f",
            dash="dash",
        ),
        "A": BookSpec("M-104 60/40 + 债券一侧保险 A", "40% 债券乘以 A 的仓位（0 或 1）", "#1f77b4"),
        "B": BookSpec(
            "M-105 60/40 + 债券一侧保险 B", "40% 债券乘以 B 的仓位（−1、0 或 1）", "#d62728", main=True
        ),
    }
    for s in p_specs.values():
        s.excess = True
    c2 = book_chart(
        px[["plain", "A", "B"]],
        p_specs,
        presets=[
            ("全程", "1963-02-01"),
            ("1982 起", "1982-01-04"),
            ("2000 起", "2000-01-03"),
        ],
        element_id="c2",
        fig_label="图 2",
        table_label="表 7",
        caption="1963-02 至 2021-12。股票和债券各来自一个数据源，同一时期，不是拼接。都是相对国库券的超额收益，不重新加杠杆。",
    )

    # 2026-12-24: the ledger's t of these looks counted trading days as rows. t and one-sided p with the right count are
    # copied from alpha_research/research/framework_audit/2026-12-22_g238_look_lag.md; the ledger is not rewritten.
    fixed = {
        "P7-1": ("3.13", "0.001"),
        "P7-2": ("2.65", "0.004"),
        "P7-3": ("2.29", "0.011"),
    }
    look_rows = [[{"P7-1": "第一次", "P7-2": "第二次", "P7-3": "第三次"}[k], {"P7-1": "下 1 个月", "P7-2": "下 3 个月", "P7-3": "下 6 个月"}[k], f"{v['ic_mean']:.3f}", f"{fixed[k][0]}（账本记 {v['t']:.2f}）",
                  fixed[k][1], f"{v['bh_adjusted_p']:.4f}", v["n"], v["ledger_id"]] for k, v in lk.items()]  # fmt: skip
    bear_rows = [[x["start"], x["end"], x["months"], f"{x['change_pp']:+.2f}", x["group"].replace("1965-81 secular", "1965–81 长熊市"),
                  pc(pp["A"]["episodes"][x["start"]]["payout"]), pc(pp["B"]["episodes"][x["start"]]["payout"])] for x in reg["bears"]]  # fmt: skip
    nm_cn = {
        "A": "A 空仓",
        "B": "B 做空",
        "B_stress": "B 压力（年费 1.00%）",
        "A0": "A0 分歧时持有",
        "B0": "B0 分歧时持有",
    }
    pp_rows = [[nm_cn[k], pc(v["payout_total"], 0), pc(v["premium_total"], 0), pc(v["premium_per_year_outside_bears"]), f"{v['ratio']:.2f}",
                f"{v['ratio_ex_secular']:.2f}", f"{v['groups_positive']} / {v['n_groups']}"] for k, v in pp.items()]  # fmt: skip
    s_rows = [stat_row(n, sl[k]) for k, n in (("L", "一直做多（M-100）"), ("A", "A（M-101）"), ("B", "B（M-102）"), ("B_stress", "B 压力"), ("A0", "A0"), ("B0", "B0"))]  # fmt: skip
    s82_rows = [
        stat_row(n, r["sleeve_1982_2021"][k])
        for k, n in (("L", "一直做多（M-100）"), ("A", "A（M-101）"), ("B", "B（M-102）"))
    ]
    p_rows = [stat_row("60/40（M-103）", p6["plain"]), stat_row("+ A（M-104）", p6["A"]), stat_row("+ B（M-105）", p6["B"]),
              stat_row("+ A0", ph["proxy_6040"]["A0"]), stat_row("+ B0", ph["proxy_6040"]["B0"])]  # fmt: skip
    w_rows = [[WIN_CN[k], pc(v["plain"]), pc(v["A"]), pc(v["B"]), pc(ph["windows"][k]["A0"]), pc(ph["windows"][k]["B0"])] for k, v in w.items()]  # fmt: skip
    nb_rows = [[f"{L} 个月" + ("（计划值）" if L == "12" else ""), f"{nb['flip_rate'][L]:.2f}", nm(nb["real"][L]["A_gain"], 3), nm(nb["real"][L]["B_gain"], 3),
                pc(g[L]["proxy"]["A"]["max_dd"]), f"{g[L]['proxy']['A']['calmar']:.3f}", pc(g[L]["proxy"]["B"]["max_dd"]),
                f"{g[L]['proxy']['B']['calmar']:.3f}"] for L in nb["real"]]  # fmt: skip

    t_looks = tbl(["哪一次", "看多远", "一致程度（IC）", "t", "碰巧的概率", "碰巧的概率（校正后）", "月数", "账本行"], look_rows, "表 2 · 三次看未来收益的检验：月末趋势分对十年期（10% 波动）之后的超额收益，1963-01 至 2021-11",
                  "2026-12-24 更正：账本那次把交易日数当成了行数。t 一列先写改对后的值，括号里是账本当时记的；碰巧的概率也按改对后的 t；“校正后”一列仍是账本当时记的。结论不变。1977–81 的月份在里面（计划已事先说明，这段不是独立证据）。")  # fmt: skip
    t_bears = tbl(["开始", "结束（收益率高点）", "月数", "收益率上升（百分点）", "独立组", "A 的赔付", "B 的赔付"], bear_rows,
                  "表 1 · 持续熊市：在读任何策略收益之前，只按月末十年期收益率定好",
                  "规则：收益率反转 0.75 个百分点才算一段结束；上升段至少 9 个月、至少上升 1.25 个百分点算持续熊市。1963–66 那段和 1965–81 长熊市重叠，算进同一组（日期先定，归组是后来做的）。赔付 = 保险减一直做多，在这段里的日收益之和。")  # fmt: skip
    t_s = tbl(STAT_HEAD, s_rows[:4], "表 4 · 单只十年期（10% 波动），1963-02 至 2021-12")
    t_s82 = tbl(
        STAT_HEAD,
        s82_rows,
        "表 5 · 同上，1982–2021（去掉 1965–81 长熊市）",
        "长牛市里顺序倒过来：一直做多最好，A 还是把回撤从 −30.8% 压到 −19.4%，这就是保费。这张表和表 10 没有调到同样波动，几行的风险不一样大；比好坏只看夏普。",
    )
    t_pp = tbl(["叠加", "熊市里的赔付（合计）", "熊市以外的保费（合计）", "熊市以外每年的保费", "赔付 ÷ 保费", "去掉 1965–81 后", "赔付为正的组"], pp_rows,
               "表 6 · 保费和赔付（叠加减一直做多，10% 波动，日收益简单相加）")  # fmt: skip
    t_p = tbl([x if x else "60/40 代理" for x in STAT_HEAD], p_rows[:3], "表 8 · 60/40 代理，1963-02 至 2021-12（相对国库券的超额收益）",
              "60/40 已按两次对齐修正重跑（见页尾“改过什么”）。")  # fmt: skip
    t_w = tbl(
        ["时期", "60/40", "+ A", "+ B", "+ A0", "+ B0"],
        w_rows,
        "表 9 · 你点名的六个窗口里，60/40 代理的累计收益",
    )
    t_extra = tbl(
        ["看过结果后加的改法", *STAT_HEAD[1:]],
        [[f"单只十年期，{r[0]}", *r[1:]] for r in s_rows[4:]]
        + [[f"60/40 {r[0]}", *r[1:]] for r in p_rows[3:]],
        "表 10 · 看过结果后加的 A0、B0：两票意见不一时仍然持有",
        "事后挑出来的，不能改变上面的结论。",
    )
    t_nb = tbl(["趋势回看", "翻转频率", "单只债 A 的夏普增益", "单只债 B 的夏普增益", "60/40+A 回撤", "60/40+A 卡玛", "60/40+B 回撤", "60/40+B 卡玛"], nb_rows,
               f"表 11 · 趋势分的长回看换成 3–24 个月（不计入试验次数；一直做多夏普 {nb['always_long_sharpe_fast']:.2f}；60/40 代理回撤 {pc(p6['plain']['max_dd'])}，卡玛 {p6['plain']['calmar']:.3f}）",
               f"运气线：方向换成随机三态序列（每个回看的翻转频率和三态比例都一样），记七个回看里最好的夏普增益，抽 {lu['draws']} 次。"
               f"95% 分位 A {lu['A_q95']:+.3f}、B {lu['B_q95']:+.3f}；中位数 A {lu['A_median']:+.3f}、B {lu['B_median']:+.3f}。"
               "B 在 9 和 12 个月（相邻）高过运气线，各回看都为正，是一个宽的平台；A 哪里都没过。"
               f"60/40 里，回撤和卡玛同时好过不加保险的，A 只有 {'、'.join(pass_a) or '没有'} 个月，B 只有 {'、'.join(pass_b) or '没有'} 个月；其余回看 A 的回撤都更好，但卡玛差 0.001 到 0.013。")  # fmt: skip
    t_src = tbl(["数字", "种类", "生成时间", "来源"], [
        ["熊市日期", "新运行，描述", "2026-12-16 21:58:30", "只读收益率"],
        ["十项检查", "新运行，描述", "2026-12-16 21:59:12；22:11:22 修正 hedge_lost_in_bears 的日期后重跑", "<code>eda run</code> → eda_results.json"],
        ["三次看收益", "新运行，看未来收益的检验", "2026-12-16 22:00:39", "记在信号账本里，p7_looks.json"],
        ["单只债、保费赔付、60/40、邻域、运气线", "新运行，沙盒，不计数", "2026-12-16 22:00:47 首跑；22:01:43、22:10:37 两次修正 60/40 后重跑", "run_rest.py → results/rest.json；单只债和保费赔付三次完全一样"],
        ["A0、B0 放进 60/40", "新运行，事后，不计数", "2026-12-16 22:10:39", "post_hoc_split_vote.py → results/post_hoc.json"],
        ["FRED DGS10、DGS5、DTB3", "数据", "湖内，点时，到 2021-12-31", "fred/macro/global/native（核对过）"],
        ["Ken French 每日市场超额收益", "数据", "湖内，到 2021-12-31", "ken_french/factors/us/native（核对过，有几处小问题，不影响结论）"],
    ], "表 12 · 每个数字从哪来")  # fmt: skip

    a, b = pp["A"], pp["B"]
    n_rule = notation([
        ["$r_t$", "r 下标 t", "第 t 天十年期债券的超额收益：利差收入减去收益率变化造成的涨跌；超额 = 减去国库券收益", "% / 天",
         "1994-02-04（美联储第一次加息）：(5.81% − 3.13%) ÷ 252 − 7.5 × 0.13% ≈ −0.96%"],
        ["$t$、$t-1$", "第 t 天、前一天", "交易日。FRED 的数据按“可得日”记（收盘后第二天），本页在 60/40 里放回市场日", "天", "市场日 1994-02-04 在 FRED 记作 1994-02-05"],
        ["$y_{t-1}$", "y 下标 t−1", "前一天收盘的十年期国债收益率（FRED DGS10）", "%（算式里用小数）", "1994-02-03：5.81%"],
        ["$b_{t-1}$", "b 下标 t−1", "前一天的三个月国库券收益率（FRED DTB3），也就是现金的利率", "%", "1994-02-03：3.13%"],
        ["$\\Delta y_t$", "delta y", "当天十年期收益率的变化 $y_t-y_{t-1}$", "百分点", "1994-02-04：5.81% → 5.94%，+0.13"],
        ["$D(n,y)$", "D，括号里 n 和 y", "平价债券的久期：收益率升 1 个百分点，价格大约跌 D%", "年（也读作 %/百分点）", "$D(10, 5.81\\%) = 7.5$"],
        ["$n$", "n", "债券的年限，这里固定 10 年", "年", "10"],
        ["$252$", "252", "一年的交易日数，把年利率摊到每天", "天", "2.68% ÷ 252 = 0.011% 一天"],
        ["$S_m$", "S 下标 m", "趋势分（和 IDEA-101 的 $S^{\\text{tr}}_m$ 一样）：过去 12 个月和最近 1 个月各投半票", "−1、0、+1", "1994-03：−1；2008-10：0；2019-08：+1"],
        ["$m$", "下标 m", "第 m 个月的月末，分数在这天算好，下个月照着做", "月", "1994-03 指 1994-03-31"],
        ["$R_{m-11:m}$", "R 下标 m−11 到 m", "十年期过去 12 个月（第 m−11 个月到第 m 个月）的超额收益，按月复利", "%", "1994-03：−3.1%；2008-10：+4.4%；2019-08：+13.0%"],
        ["$R_m$", "R 下标 m", "十年期第 m 个月当月的超额收益", "%", "1994-03：−3.9%；2008-10：−3.1%；2019-08：+5.2%"],
        ["$\\operatorname{sign}(\\cdot)$", "取正负号", "正数记 +1，负数记 −1，零记 0", "—", "sign(−3.1%) = −1"],
        ["$\\tfrac12$", "二分之一", "两票各占一半", "—", "2008-10：½ × (+1) + ½ × (−1) = 0"],
    ])  # fmt: skip
    n_pos = notation([
        ["$x^{A}_m$", "x 上标 A", "保险 A 在第 m+1 个月持有的债券比例", "0 或 1", "1994-03 月末 $S=-1$ → 1994-04 持有 0"],
        ["$x^{B}_m$", "x 上标 B", "保险 B 在第 m+1 个月的仓位，−1 是做空", "−1、0、+1", "1994-04：−1（做空）；2008-11：0"],
        ["$\\mathbf{1}[\\cdot]$", "示性函数", "括号里的条件成立记 1，否则 0", "—", "$\\mathbf{1}[S_m>0]$：2019-08 为 1"],
        ["$k_m$", "k 下标 m", "杠杆：把十年期调到事前 10% 年化波动的倍数，按过去 63 个交易日的波动在月末定好", "倍", "1994-02：1.52"],
        ["$c_t$", "c 下标 t", "成本：仓位每变动 1 个单位扣名义的 2 个基点；做空时每年再扣 0.50%（压力 1.00%），按天摊", "% / 天", "从 +1 换到 −1：2 × 2 = 4 个基点 × $k_m$"],
        ["$L$", "L", "一直做多（$x=1$），比较的基准", "—", "—"],
    ])  # fmt: skip
    n_pp = notation([
        ["$\\Delta_t$", "delta 下标 t", "保险比一直做多多赚（或少赚）的那一天的收益", "% / 天", f"A 在 1993-10 至 1994-11 这段熊市里每天的 Δ 加起来是 {pc(a['episodes']['1993-10']['payout'])}"],
        ["熊市", "持续熊市的日子", "表 1 里先定好的 13 段（9 个独立组），只按收益率定", "—", "1993-10 至 1994-11"],
        ["赔付", "payout", "熊市里所有 $\\Delta_t$ 加起来（简单相加）", "%（10% 波动）", f"A：1993-10 至 1994-11 这段 {pc(a['episodes']['1993-10']['payout'])}；全程 {pc(a['payout_total'], 0)}"],
        ["保费", "premium", "熊市以外所有 $\\Delta_t$ 加起来再取负：不在熊市时少赚的钱", "%（10% 波动）", f"A 全程 {pc(-a['premium_total'], 0)}，每年 {pc(-a['premium_per_year_outside_bears'])}"],
        ["比率", "赔付 ÷ 保费", "大于 1 说明赔回来的多于交的保费", "倍", f"A {a['ratio']:.2f}；去掉 1965–81 后 {a['ratio_ex_secular']:.2f}"],
        ["独立组", "independent group", "1965–81 长熊市里的几段算一组，1981 年以后每段各算一组", "组", "9 组"],
    ])  # fmt: skip
    n_6040 = notation([
        ["$V_d$", "V 下标 d", "60/40 代理在第 d 天的净值（每月初重设为 1）；日收益 = $V_d/V_{d-1}-1$", "倍", "2008-10 月底：0.892（当月 −10.8%）"],
        ["$d$、$s$", "第 d 天、第 s 天", "当月的交易日（股票或债券任一个开市的日子），$s\\le d$ 表示从月初到第 d 天", "天", "2008-10 有 23 天（10-13 债市休市、股市开）"],
        ["$0.6$、$0.4$", "六成、四成", "每月初股票和债券的权重；月内随涨跌漂移，不加杠杆", "比例", "—"],
        ["$e_s$", "e 下标 s", "股票当天的超额收益（Ken French 市场减国库券，Mkt−RF）；股市休市那天记 0", "% / 天", "2008-10 当月合计 −17.2%；10-13 当天约 +11%"],
        ["$q_s$", "q 下标 s", "十年期当天的超额收益（上面的 $r_t$，不加杠杆，放回市场日）；债市休市那天记 0", "% / 天", "2008-10 当月合计 −1.2%"],
        ["$x_m$", "x 下标 m", "上个月末定下的保险仓位（A 或 B，见上表）；不加保险时为 1", "−1、0、+1", "2008-10：+1（9 月底的分数）"],
    ])  # fmt: skip

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:24px}h2{font-size:19px;margin-top:32px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 8px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#fff4f0;border-left:4px solid #d62728;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.fix{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    a, b = pp["A"], pp["B"]
    pl, pa, pb = p6["plain"], p6["A"], p6["B"]
    ga, gb = (
        [v for k, v in x["groups"].items() if k != "1965-81 secular"] for x in (a, b)
    )
    body = f"""
<h1>利率一直涨的时候，跟着趋势减掉国债，能当保险吗？1963 到 2021 年（IDEA-103）</h1>
<p class='note'>2026-12-16 · 数据只读到 2021 年底 · 计划写在读数据之前</p>
<div class='verdict'>（主管的决定：不立项，只当后面几页的比较基准；这张卡现在暂存。）<br>
<b>结论：在国债长期下跌的年代，这条规则确实帮你少亏，像保险赔付；放进 60/40，好处小到几乎看不出，股灾时还会把国债这个对冲扔掉。</b>按事先定好的规则它勉强达标，所以研究员当时建议立项。<br>
① <b>单只十年期上，它确实是保险。</b>趋势说涨，之后也多半涨：和之后 1、3、6 个月收益的一致程度（IC，0 是瞎猜，1 是全对）是 {lk['P7-1']['ic_mean']:.3f}（t 值 3.1）、{lk['P7-2']['ic_mean']:.3f}（t 值 2.7）、{lk['P7-3']['ic_mean']:.3f}（t 值 2.3），2 以上才算看得清（2026-12-24 更正：账本记的是 {lk['P7-1']['t']:.1f}、{lk['P7-2']['t']:.1f}、{lk['P7-3']['t']:.1f}，那次把交易日数当成了行数）。
1963–2021 一直做多十年期的夏普只有 {sl['L']['sharpe']:.2f}（10% 波动下最大回撤 {pc(sl['L']['max_dd'], 0)}），A、B 是 {sl['A']['sharpe']:.2f} 和 {sl['B']['sharpe']:.2f}，回撤减半。
9 个熊市组都赔付，但熊市是事后按下跌挑出来的，这几乎是必然的，不算证据。<br>
② <b>但保费很贵，钱主要来自一段。</b>1965–81 长熊市一组赔了 {pc(a['groups']['1965-81 secular'], 0)}（A）和 {pc(b['groups']['1965-81 secular'], 0)}（B），之后每组只有 {pc(min(ga + gb), 0)} 到 {pc(max(ga + gb), 0)}（A 是 {pc(min(ga), 0)} 到 {pc(max(ga), 0)}，B 是 {pc(min(gb), 0)} 到 {pc(max(gb), 0)}）。
去掉 1965–81 后，赔付只收回保费的 {a['ratio_ex_secular']:.0%}（A、B 都是）。1982–2021 的长牛市里，一直做多夏普 {r['sleeve_1982_2021']['L']['sharpe']:.2f}，A {r['sleeve_1982_2021']['A']['sharpe']:.2f}，B {r['sleeve_1982_2021']['B']['sharpe']:.2f}。<br>
③ <b>放进 60/40 的债券一侧，好处几乎看不出。</b>A：回撤 {pc(pa['max_dd'])} 对 {pc(pl['max_dd'])}，卡玛 {pa['calmar']:.3f} 对 {pl['calmar']:.3f}；B：{pc(pb['max_dd'])}，{pb['calmar']:.3f}。
卡玛几乎一样（都是 0.11 左右），这一点点好处靠的是一段回撤（1968-11 至 1974-10，股债一起跌，A 把它缩小了），而且只有计划定的 12 个月回看达标；1982–2021 年加了保险反而更差。<br>
④ <b>代价在股灾里。</b>2007-10 至 2009-03 的 18 个月里趋势分有 7 个月是 0，A 清空了债券，而那时债券正是避险的那一侧：2008 年 60/40 加 A 亏 {pc(w['2008']['A']).lstrip('-−+')}，不加只亏 {pc(w['2008']['plain']).lstrip('-−+')}。<br>
⑤ <b>看过结果后加的一种改法</b>（两票意见不一时仍然持有，叫 A0、B0）在 60/40 里更好（回撤 {pc(ph['proxy_6040']['A0']['max_dd'])}、卡玛 {ph['proxy_6040']['A0']['calmar']:.3f}），但这是事后挑的，要另写新卡才算数（表 10）。</div>
<h2>1. 规则（读数据之前定好）</h2>
<p>每个月末看两件事：过去 12 个月国债是涨还是跌，最近 1 个月是涨还是跌，各投半票。两票都说涨就持有；A 在其余时候空仓；B 在两票都说跌时做空，意见不一时空仓。</p>
<details><summary>公式和符号</summary>
<div class='formula'>$$r_t=\\frac{{y_{{t-1}}-b_{{t-1}}}}{{252}}-D(10,y_{{t-1}})\\,\\Delta y_t,\\qquad D(n,y)=\\frac1y\\left(1-(1+y/2)^{{-2n}}\\right),\\qquad S_m=\\tfrac12\\operatorname{{sign}}(R_{{m-11:m}})+\\tfrac12\\operatorname{{sign}}(R_m)$$</div>
{n_rule}
<p><b>直觉：</b>第一个式子是一只每天都重新买成十年期平价债券的组合：每天赚利差（十年期收益率减国库券利率），收益率每升 1 个百分点亏大约 8%（久期）。$S_m$ 是 IDEA-101 的趋势分：过去 12 个月和最近 1 个月各投半票，所以只有两票都说“跌”时才是 −1，两票分歧时是 0。</p>
<div class='formula'>$$x^{{A}}_m=\\mathbf{{1}}[S_m>0],\\qquad x^{{B}}_m=S_m,\\qquad \\text{{第 }}m+1\\text{{ 个月每天的收益}}=k_m\\,x_m\\,r_t-c_t$$</div>
{n_pos}</details>
<h2>2. 熊市先定好，再看收益</h2>
{t_bears}
<p><b>直觉：</b>熊市里十年期的月度收益确实有趋势：12 个月方差比 1.60（z 2.36，比 1 大说明涨跌会延续），熊市以外是 1.11（z 0.49）。不过熊市是事后按跌得久、跌得深挑出来的，里面有趋势、离场能少亏，几乎是必然的；所有月份放在一起只有 1.12（z 0.67）。但趋势分要 1 到 12 个月才第一次翻成做空，中位数是 6 个月（平均约 6.6 个月），熊市月份里只有 44% 在做空；每段熊市见顶后它还要多空一个月，那个月平均亏掉 0.7% 到 5.8%。</p>
<h2>3. 三次看未来收益的检验</h2>
{t_looks}
<p><b>直觉：</b>一致程度 0.10 很弱，但 59 年、707 个月加起来 t 有 3.1（账本当时记的是 3.2，已更正）。这些数里含 1977–81，那段已经知道是赚钱的。</p>
<h2>4. 单只十年期：保险本身</h2>
{c1}
{t_s}
{t_s82}
<h2>5. 保费和赔付</h2>
<p>赔付是熊市里比一直做多少亏的钱；保费是其余时间比一直做多少赚的钱。两者一除，大于 1 才划算。</p>
<details><summary>公式和符号</summary>
<div class='formula'>$$\\Delta_t=\\text{{收益}}^{{A}}_t-\\text{{收益}}^{{L}}_t,\\qquad \\text{{赔付}}=\\sum_{{t\\in\\text{{熊市}}}}\\Delta_t,\\qquad \\text{{保费}}=-\\sum_{{t\\notin\\text{{熊市}}}}\\Delta_t,\\qquad \\text{{比率}}=\\frac{{\\text{{赔付}}}}{{\\text{{保费}}}}$$</div>
{n_pp}</details>
{t_pp}
<p><b>直觉：</b>“保费”是不在熊市时少赚的钱：熊市以外一直做多每年赚得多，A 每年少赚 {-100 * a['premium_per_year_outside_bears']:.1f} 个百分点，B 少 {-100 * b['premium_per_year_outside_bears']:.1f} 个（10% 波动下）。
全程赔付是保费的 {a['ratio']:.2f} 倍（A）和 {b['ratio']:.2f} 倍（B），这一份划算主要靠 1965–81；去掉那段只有 {a['ratio_ex_secular']:.2f} 倍，也就是在长熊市以外这份保险是净花钱的。</p>
<h2>6. 放进 60/40</h2>
<p>六成股票、四成国债，每月初配回来；加保险就是把国债那四成按 A 或 B 的仓位来拿。</p>
<details><summary>公式和符号</summary>
<div class='formula'>$$V_d=0.6\\prod_{{s\\le d}}(1+e_s)+0.4\\prod_{{s\\le d}}(1+x_m\\,q_s)$$</div>
{n_6040}</details>
{c2}
{t_p}
{t_w}
{t_extra}
<p><b>直觉：</b>60/40 加保险在 1973–74 少亏 {100 * (w['1973-74']['A'] - w['1973-74']['plain']):.1f}（A）到 {100 * (w['1973-74']['B'] - w['1973-74']['plain']):.1f}（B）个百分点，在 1977–81 从 {pc(w['1977-81']['plain'], 0)} 变成 {pc(w['1977-81']['A'], 0)}（A）或 {pc(w['1977-81']['B'], 0)}（B）；但 2000–02 和 2008 都多亏，2020-03 一样（那时趋势分是做多）。
1982–2021 年：60/40 夏普 {r['proxy_6040_1982_2021']['plain']['sharpe']:.2f}，加 A {r['proxy_6040_1982_2021']['A']['sharpe']:.2f}，加 B {r['proxy_6040_1982_2021']['B']['sharpe']:.2f}。
最差的 10% 股票月份里，B 有 35% 的时间在做空久期（其他月份 27%）。</p>
<h2>7. 换回看长度，再和掷硬币比</h2>
{t_nb}
<h2>8. 弱点、原因和接下来</h2>
<p><b>弱在哪：</b>单只债上的环节都成立（三次查看为正；不过所有月份放在一起，12 个月方差比只有 1.12，z 0.67）；60/40 这一条只是刚好达标，靠一段回撤、一个回看，1982 年以后还变差。</p>
<p><b>为什么：</b>能分开有用和有害的是股债相关的状态。通胀型熊市（股债一起跌，1968–74、1977–81）里它有用；通缩型股灾（2000–02、2008，债券在涨）里它把对冲扔了。熊市里股债的 63 天相关是 +0.095，熊市以外 +0.005。趋势分的一个月那一半，只要债券有一个坏月就把分数拉到 0，A 就空仓。</p>
<p><b>接下来（要另写新卡，由主管决定）：</b>① 分歧时仍持有（A0、B0）：只在两票都说跌时才减仓，危机里保留对冲；60/40 的增益是事后看到的，把握低到中等。
② 换一本以债券为主的组合来评（风险平价那样债券占大部分风险）：持续债券熊市才是那种组合要防的回撤；同样两个数据源就能做 1963–2021。
③ 只在股债正相关（通胀型）时才减久期：要先单独看数据。</p>
<h2>9. 改过什么</h2>
<p><b>事先说明：</b>1977–81 在 IDEA-101 的描述表里已经看过，2022 年是人人都知道的债券熊市，所以这两段都不能算独立证据；每个结论都另给 1982–2021 的数字。</p>
<div class='fix'><b>第一次报告之后、主管决定之前的更正：</b>第一版（22:06）建议关闭。加符号说明时发现 60/40 代理有个错：股票和债券按“两边都开市的日子”对齐，债市休市而股市开的日子（哥伦布日、退伍军人日）股票收益被丢掉了，比如 2008-10-13 股票涨了约 11%。
改成每个市场在自己的休市日记 0 之后，60/40 从 58.3 年变成 59.1 年，“都更好”这一条（回撤和卡玛都更好）对 A、B 都变成成立。这是机械的错，不是选择；单只债、三次查看、熊市日期都没变。因为是看过结果之后改的，写在这里。</div>
<h2>10. 出处（给研究员看）</h2>
<details><summary>点开看</summary>
<p class='note'>计划 21:57:13 提交，第一次读数据 21:58:30（先只读收益率给熊市定日期），三次看未来收益 22:00:39（记在信号账本里）；其余只用训练期数据，不计入试验次数；本页数字都是 2026-12-16 的新运行。</p>
{t_src}
<p class='note'>和计划不同的地方：1963–66 那段熊市和长熊市重叠，算进同一组（计划没预料到 1965 年以前会有熊市）；60/40 改了两次对齐（先是把债券放回市场日，再是保留只有一边开市的日子），每次都重跑；A0、B0 放进 60/40 是事后补的。</p></details>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-103 跟着趋势减国债当保险：1963 到 2021 年</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
</body></html>
"""
    (HERE / "2026-12-17_IDEA-103_久期趋势买保险_数据探索.html").write_text(page)
    print(
        "wrote", HERE / "2026-12-17_IDEA-103_久期趋势买保险_数据探索.html", len(page) // 1024, "KB"
    )


if __name__ == "__main__":
    main()
