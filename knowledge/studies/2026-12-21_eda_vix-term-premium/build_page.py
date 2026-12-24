"""IDEA-108 EDA owner page (G227): 2026-12-21_IDEA-108_做空VIX期货_数据探索.html, Chinese, from the saved results only (no data run).

Reads eda_results.json, p7_looks.json, data/p7_detail.json, data/panels.json, data/events.json. Cboe's terms
(docs/guides/local_file_ingest.md): no series derived from Cboe data is drawn, so the page holds counts, shares, means,
correlations and dates; there is no return curve (and so no book_chart). Every chart and table carries 怎么看 /
说明什么, its number and the time and kind of its numbers. The lead's box (section#lead-note) is carried over word for
word if the page already has one.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_vix-term-premium/build_page.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import plotly.graph_objects as go

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.notation import notation_table
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-21_IDEA-108_做空VIX期货_数据探索.html"
J = lambda p: json.loads((HERE / p).read_text())  # noqa: E731

K_DESC = "2026-12-21 算 · 数据到 2025-09-30"
K_LOOK = "2026-12-21 记录一次 · 2013-07 到 2021-12（102 个月）"
K_POST = "看到结果之后算的 · 2013-07 到 2021-12（102 个月）"
STATUS = {"holds": "成立", "refuted": "<b>不成立</b>", "undecided": "说不清"}
LINK = {"who": "谁付钱", "pressure": "压力", "trace": "痕迹", "returns": "收益"}
CN = {
    "who_positions": "谁在买，谁在卖", "contango_share": "期货大多时候比恐慌指数贵",
    "roll_down_by_tenor": "越快到期，期货往指数滑得越快", "beta_and_convexity": "扣掉股票的部分，剩下的是卖保险",
    "crash_size": "崩盘测算（拿账户的 10%）", "premium_in_high_vol": "恐慌指数高的月份，赚得更少吗",
    "calm_before_shock": "大亏之前市场很平静", "hedge_in_drawdowns": "股市大跌时，卖标普能接住多少",
    "open_interest_around_shocks": "冲击前后的持仓量", "payers_leave": "买保险的人后来变少了吗",
}  # fmt: skip
# table 1 in Chinese: implication, refutation line, what the data show (English original in eda_plan.md / eda_results.json)
T1 = {
    "who_positions": ("买保险的人拿多头，投机者拿空头", "2012 到 2021 年里，超过一半的周投机者是净多头",
                      "只有 7% 的周投机者（杠杆基金）是净多头；买保险的一方（交易商和资产管理人）92% 的周是净多头，14 年年年如此"),
    "contango_share": ("期货大多时候比恐慌指数高", "期货更贵的日子不到 55%", "84% 的交易日期货更贵"),
    "roll_down_by_tenor": ("离到期越近，价格往指数滑得越快，钱就赚在这里", "快到期的一段是平的", "每天滑 0.34%、0.26%、0.17%、0.09%，越近越快"),
    "beta_and_convexity": ("扣掉股票的部分以后，剩下的是“平时收一点、暴跌时大赔”", "只量大小，不判断", "标普最差的 5% 的日子里，它平均亏 11.14%，其中 10.72% 来自股票"),
    "crash_size": ("最坏的情形：按事先定的，拿账户的 10%", "2018 年 2 月或 2020 年 3 月亏掉账户的 10% 以上", "2018 年 2 月最多亏 11.2%，2020 年 3 月最多亏 15.9%"),
    "premium_in_high_vol": ("月初恐慌指数高于 25 的月份，剩下的部分更小或者为负", "只量大小，不判断", "这些月份平均每月 0.27%，其他月份 −0.96%，和事先想的相反"),
    "calm_before_shock": ("大亏都从平静的时候开始（之前 21 天恐慌指数低于 15）", "不到一半的大亏从平静开始", "25 次里有 16 次"),
    "hedge_in_drawdowns": ("股市大跌时，卖标普只能接住股票那部分，剩下的还是亏", "只量大小，不判断", "大跌的日子里它合计亏 260%，扣掉股票以后反而是 +42%"),
    "open_interest_around_shocks": ("持仓量在冲击之前上升，之后下降", "量不了，只看能看到的部分", "3 次里只有 1 次之前上升，3 次之后都下降"),
    "payers_leave": ("2018 和 2021 年以后，买保险的人少了", "只量大小，不判断", "持仓量和期货更贵的日子都在减少（表 6）"),
}  # fmt: skip
FAIL = {
    "vol_spike": "波动突然变大",
    "high_vol": "市场动荡",
    "low_vol": "低波动、拥挤",
    "equity_drawdown": "股市回撤",
    "post_2021": "2021 年之后",
}
BLUE, ORANGE, GRAY, RED, GREEN = "#2a6fdb", "#d9730d", "#555555", "#c0392b", "#1e7d32"


def tbl(head, rows, label, how, means, kind):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (f"<p class='cap'>{label}</p><p class='kind'>{kind}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
            f"</table><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>")  # fmt: skip


def fig_html(fig, label, how, means, kind, height=380):
    fig.update_layout(template="plotly_white", font=dict(family="PingFang SC, sans-serif", size=12),
                      margin=dict(l=60, r=20, t=30, b=40), height=height, legend=dict(orientation="h", y=1.1))  # fmt: skip
    div = fig.to_html(
        full_html=False, include_plotlyjs=False, config={"displaylogo": False}
    )
    return (f"<p class='cap'>{label}</p><p class='kind'>{kind}</p>{div}"
            f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>")  # fmt: skip


def pc(x, k=2):
    return f"{x:+.{k}f}%"


def main() -> None:
    res = {r["check"]: r for r in J("eda_results.json")}
    looks = {r["look_id"]: r for r in J("p7_looks.json")}
    det = J("data/p7_detail.json")["detail"]
    pan = J("data/panels.json")
    ev = J("data/events.json")
    crash = res["crash_size"]["numbers"]
    l1, l2 = looks["P7-1"], looks["P7-2"]
    a1 = det["alpha_net1"]
    s1 = det["short_net1"]
    es_m = pan["P8"]["es_month_mean_train_pct"]
    hd = res["hedge_in_drawdowns"]["numbers"]

    # ---------------------------------------------------------------- tables
    t1 = short(
        tbl(
            ["看什么", "哪一步", "事先的推论", "什么算推翻", "数据显示", "结果"],
            [
                [
                    CN[c],
                    LINK.get(
                        r["link"],
                        "什么时候会失效：" + FAIL.get(r["link"].split(":", 1)[-1], "量不了"),
                    ),
                    *T1[c],
                    STATUS[r["status"]],
                ]
                for c, r in res.items()
            ],
            "表 1　这个想法的每一步，数据怎么说",
            "前几行是这个想法要靠的几步，后面几行看它什么时候会失效。什么算推翻，在看数据之前就写好了。",
            "愿意花钱买暴跌保险的人确实存在，期货也确实贵。崩盘测算没过：两次暴跌里都亏掉账户的 10% 以上，超过了你的回撤上限。",
            K_DESC,
        ),
        [0, 4, 5],
        "点开看当时写的推论和推翻条件",
    )
    t2 = tbl(
        ["检验", "看什么", "结果", "t", "碰巧的概率（单边）"],
        [
            ["第一次", "一直卖恐慌指数期货，减去冒同样股票风险的标普持仓以后，每月还赚钱吗", f"每月 {pc(100 * l1['mean'])}", f"{l1['t']:.2f}", f"{l1['p_value']:.2f}"],
            ["第二次", "月底期货比指数贵得越多，下个月剩下的部分越多吗", "方向对，但看不清", f"{l2['t']:.2f}", f"{l2['p_value']:.2f}"],
            ["第三次", "只在期货更贵的月份卖，会不会更好", "<b>没有做</b>：第一次已经不为正，事先说好就不再看", "—", "—"],
        ],
        "表 2　三次收益检验（扣成本）",
        "t 是平均数相当于平常晃动的几倍，2 以上才算看得清。事先定的线：第一次要为正、t 到 2 才往下做，不为正就关闭。",
        f"第一次是负的（每月 {pc(100 * l1['mean'])}），所以关闭。第二次全靠三个崩盘的月份：去掉 2018-02、2020-02、2020-03，方向就反过来了（t {det['p7_2']['without_crash_months']['t']:.2f}）。",
        K_LOOK,
    )  # fmt: skip
    rows3 = []
    names = {
        "E1": "2018-02-01 到 02-09",
        "E2": "2020-02-24 到 04-30",
        "E3": "2015-08-18 到 08-31",
        "E4": "2024-08-01 到 08-09",
    }
    for k, lab in names.items():
        e = crash[k]
        rows3.append(
            [
                lab,
                pc(e["unhedged"]["trough_pct"], 1),
                f"{e['unhedged']['worst_session']}：{pc(e['unhedged']['worst_session_pct'], 1)}",
                f"{e['unhedged']['months_of_carry']:.0f}",
                pc(e["hedged"]["trough_pct"], 1),
                pc(e["svxy"]["trough_pct"], 1),
            ]
        )
    t3 = tbl(
        ["什么时候", "最多亏多少（占账户）", "最差一天", "要几个月的平均收益才能补回来", "减去股票以后，最多亏", "换成 SVXY，最多亏"],
        rows3,
        "表 3　拿账户的 10% 去卖，最坏会亏多少",
        "10% 是看数据之前定的：期货一天翻倍，账户正好亏 10%，碰到你的回撤上限。跌过 −10% 就是超过上限。SVXY 是做同一件事的基金。",
        f"2018-02-05 那一天期货涨了 {crash['E1_day']['cm30_rise_pct']:.0f}%，账户一天亏 {-crash['E1_day']['unhedged_pct']:.1f}%；2020 年那段最低亏 {-crash['E2']['unhedged']['trough_pct']:.1f}%。两次都超过上限。要不超过，最多只能拿账户的约 {crash['surviving_weight_post_hoc']:.3f}（事后算），减去股票以后每年 {crash['sleeve_return_pct_year']:+.2f}%，不值得做。",
        K_DESC,
    )
    rows4 = []
    for i, s in enumerate(ev["stretches"], 1):
        rows4.append(
            [
                f"第 {i} 段",
                f"{s['peak']} → {s['trough']}（{'还没回到高点' if s['regained'] == 'not yet' else '回到高点 ' + s['regained']}）",
                pc(s["depth_pct_of_book"], 1),
                f"{s['vix_at_peak']} → {s['vix_max_in_window']}",
                f"{s['window'][0]} 到 {s['window'][1]}：{pc(s['window_loss_pct_of_book'], 1)}，最差一天 {s['worst_session']}",
                "是" if s["low_vol_21_before_peak"] else "否",
            ]
        )
    x = ev["extra"][0]
    rows4.append(
        [
            "第 1 段的第一跳",
            "2018-02-05",
            "—",
            f"→ {x['vix_max_in_window']}",
            f"{x['window'][0]} 到 {x['window'][1]}：{pc(x['window_loss_pct_of_book'], 1)}，最差一天 {x['worst_session']}（{pc(x['worst_session_pct_of_book'], 1)}）",
            "是",
        ]
    )
    t4 = tbl(
        [
            "",
            "从哪天跌到哪天",
            "跌了多少（占账户）",
            "恐慌指数（VIX）：开始时 → 最高",
            "最厉害的一段",
            "之前是不是很平静（VIX 低于 15）",
        ],
        rows4,
        "表 4　跌得最深的三段（拿账户的 10%）",
        "先看恐慌指数从多少涨到多少，再看账户亏多少。",
        "三段都从平静的时候开始。2018-02-05 只有恐慌指数的产品出事，公司债几乎没动（利差 1.56 到 1.69），账户一天亏 10%。2020 年 3 月是全面危机，公司债利差从 2.0 涨到 4.3，账户亏 14%，同一段 SPY 亏 26%。第 1 段从 2018 年跌下来，2020 年到最低点，2023 年才回到高点。",
        K_DESC,
    )
    sc = pan["scope"]["rows"]
    cn_scope = {
        "CM30, two-session beta, 252 sessions (the plan)": ("用多久算股票风险", "<b>252 天（原来的）</b>"),
        "CM30, two-session beta, 126 sessions": ("用多久算股票风险", "126 天"), "CM30, two-session beta, 504 sessions": ("用多久算股票风险", "504 天"),
        "CM30, same-day beta, 252 sessions": ("怎么算股票风险", "用当天的涨跌，不用两天合计"), "CM30, no hedge (beta 0)": ("减不减股票", "不减"),
        "CM60, two-session beta, 252 sessions": ("卖多远的期货", "60 天"), "CM90, two-session beta, 252 sessions": ("卖多远的期货", "90 天"),
        "SVXY (ETF), two-session beta, 252 sessions, gross": ("用什么卖", "SVXY 基金（不扣成本）"),
    }  # fmt: skip
    t5 = tbl(
        ["选择", "换成", "减去股票以后，每月", "t", "去掉三个崩盘的月份", "最差一个月", "相当于几倍股票"],
        [
            [
                *cn_scope[k],
                pc(v["mean_pct"]),
                f"{v['t']:.2f}",
                pc(v["without_crash_pct"]),
                pc(v["worst_month_pct"], 1),
                f"{v['mean_beta']:.2f}",
            ]
            for k, v in sc.items()
        ],
        "表 5　换一种做法会怎样",
        "同样的 102 个月，每行只换一个选择。看减去股票以后，有没有哪一行是正的。",
        "只要减去股票，每一行都是负的。唯一为正的是“不减”那一行，而它赚的就是股票的钱。卖得越远，最差的月份亏得越少（−51% 对 −73%），但照样为负。",
        K_POST,
    )
    p1 = pan["P1"]
    t6 = tbl(
        ["项目", "结果"],
        [
            [
                "用哪些合约",
                f"每月到期的 {p1['vx_rows_by_duration_type']['M']:,} 行；每周到期的 {p1['vx_rows_by_duration_type']['W']:,} 行，不用",
            ],
            [
                "第一个交易日",
                f"{p1['first_session_used']}；共 {p1['sessions']:,} 个交易日",
            ],
            [
                "缺标普期货收益的日子",
                f"{p1['sessions_without_es_return']}：{'、'.join(p1['sessions_without_es_return_dates'])}；这些天不算，也不补",
            ],
            [
                "VIX 期货休市、标普期货开市的日子",
                f"{p1['es_sessions_on_cfe_closed_days_folded_into_next']} 天，收益并到下一个交易日",
            ],
            [
                "到期天数",
                f"最近的一张 {p1['T1_days'][0]:.0f}–{p1['T1_days'][1]:.0f} 天，下一张 {p1['T2_days'][0]:.0f}–{p1['T2_days'][1]:.0f} 天；最近的一张平均占 {p1['w1_mean']:.2f}",
            ],
            ["标普期货换月", f"下一季合约的持仓量更大时就换，{p1['es_rolls']} 次"],
            [
                "恐慌指数和 SVXY",
                f"各缺 {p1['vix_missing_on_vx_sessions']} 天、{p1['svxy_missing_on_vx_sessions']} 天；SVXY 2018-02-27 前 −1 倍，之后 −0.5 倍",
            ],
            [
                "能用的月份",
                f"从 {p1['first_month_with_beta']} 起，共 {p1['training_months']} 个月（原来以为有约 110 个月；2012 年的合约没有数据）",
            ],
        ],
        "表 7　数据可靠吗",
        "每一行是一个可能出错的地方。缺得少、也说清了怎么处理，就是好的。",
        "数据完整。标普期货缺 9 天，这几天不算。起点比原来想的晚 8 个月。",
        K_DESC,
    )
    p3 = pan["P3"]
    p8 = pan["P8"]
    t7 = tbl(
        ["项目", "结果"],
        [
            [
                "相当于几倍股票（按两天合计 / 按当天）",
                f"{res['beta_and_convexity']['numbers']['mean_beta_two_session']:.2f} / {res['beta_and_convexity']['numbers']['mean_beta_same_day']:.2f}；2020-10 之前 4.59 / 4.66，之后 3.40 / 3.37",
            ],
            [
                "偏度（负得越多，越是偶尔大亏）",
                f"原样 {p3['skew_daily_short_train']:.2f}，减去股票以后 {p3['skew_daily_alpha_train']:.2f}",
            ],
            [
                "最差 10 天",
                f"{'、'.join(p3['worst10_sessions'])}；平均 {p3['worst10_sessions_mean_short_pct']:.0f}%，合起来差不多等于到 2021 年赚到的全部",
            ],
            [
                "和标普的相关",
                f"全部 {p3['corr_all_train']:.2f}；标普最差的 10% 的日子 {p3['exceedance_corr_es_down10pct']:.2f}，最好 10% 的日子 {p3['exceedance_corr_es_up10pct']:.2f}",
            ],
            [
                "标普最差的 5% 的日子（154 天）",
                f"平均 {res['beta_and_convexity']['numbers']['worst5pct_mean_short_pct']:.2f}%，其中股票的部分 {res['beta_and_convexity']['numbers']['worst5pct_mean_beta_times_es_pct']:.2f}%，剩下的 {res['beta_and_convexity']['numbers']['worst5pct_mean_alpha_pct']:.2f}%",
            ],
        ],
        "表 8　它有多像股票，最坏的日子有多坏",
        "“相当于几倍股票”是说：卖 1 元的恐慌指数期货，涨跌像拿了几元的标普。",
        "卖 1 元，相当于拿了约 4 元的股票。最差的 10 天就吃掉了到 2021 年的全部收益。标普最差的日子里，它的亏损几乎都来自股票，剩下的只有 0.43%。",
        K_DESC,
    )
    t8 = tbl(
        ["和谁比", "相关（月度）"],
        [
            ["标普期货", f"{p8['corr_alpha_with_es_month']:.2f}（已经减掉了，应该接近 0）"],
            ["整个美国股市", f"{p8['corr_alpha_with_french_mkt_rf']:.2f}"],
            [
                "卖标普期权的做法（IDEA-079）",
                f"{p8['corr_alpha_with_idea079_straddle']:.2f}",
            ],
            ["SVXY 基金减去股票以后", f"{p8['corr_alpha_with_svxy_alpha']:.2f}"],
            ["（对照）不减股票时，和标普", f"{p8['corr_short_with_es_month']:.2f}"],
        ],
        "表 9　减去股票以后，和已有的东西像不像",
        "相关越高，越像已有的东西。",
        "和卖标普期权相关 0.48，和 SVXY 相关 0.91：都是在卖暴跌保险。不减股票的话，它和标普的相关是 0.78。",
        K_POST,
    )
    t9 = tbl(
        ["什么时候会失效", "数据显示"],
        [
            ["期货突然翻倍", "见表 3：两次都亏过 10%"],
            [
                "市场动荡",
                f"月初 VIX 高于 25 的月份，减去股票以后每月 {pc(res['premium_in_high_vol']['numbers']['mean_alpha_month_net1_pct']['1.0'])}（20 个月），其他月份 {pc(res['premium_in_high_vol']['numbers']['mean_alpha_month_net1_pct']['0.0'])}（127 个月）：动荡的时候反而不更差",
            ],
            [
                "低波动、拥挤",
                f"25 次冲击里 16 次之前很平静；平静的月底之后 21 天，减去股票以后平均 {pc(res['calm_before_shock']['numbers']['fwd21_alpha_net1_pct_after_low_vol_month_end'])}，其他 {pc(res['calm_before_shock']['numbers']['fwd21_alpha_net1_pct_other_month_ends'])}",
            ],
            [
                "股市大跌",
                f"{hd['sessions']} 个大跌的日子里它合计 {hd['sum_short_net1_pct']:.0f}%，卖标普赚 {hd['hedge_pnl_pct']:.0f}%，合起来反而 {hd['sum_alpha_net1_pct']:+.0f}%；其余 {hd['outside']['sessions']:,} 天合起来 {hd['outside']['sum_alpha_net1_pct']:+.0f}%",
            ],
            [
                "恐慌指数基金换月推高价格（量不了，只看持仓量）",
                "冲击之前持仓量没有上升（−1.1%、+5.3%、−1.9%），之后都下降（−34%、−35%、−8%）",
            ],
            [
                "买保险的人变少",
                "持仓量 42.4 万（2013–17）、37.9 万（2018–21）、35.9 万（2022–25）；期货更贵的日子占 88%、79%、79%",
            ],
        ],
        "表 6　它什么时候会失效",
        "每行是事先写下的一种会失效的情形。",
        "最要紧的是“股市大跌”那一行：减去股票以后，亏钱不在暴跌里，而在平静上涨的日子里。那些日子卖标普亏的，比卖恐慌指数期货赚的多。",
        K_DESC,
    )

    # ---------------------------------------------------------------- charts
    rd = res["roll_down_by_tenor"]["numbers"]
    buckets = ["0-15", "15-30", "30-60", "60-90", "90+"]
    f1 = go.Figure()
    for lab, cn, col in (
        ("contango", "期货更贵的日子", BLUE),
        ("backwardation", "期货更便宜的日子", ORANGE),
    ):
        f1.add_trace(go.Scatter(x=[rd[lab]["mean_days"][b] for b in buckets], y=[100 * rd[lab]["mean"][b] for b in buckets],
                                mode="lines+markers", name=cn, line=dict(color=col, width=2), marker=dict(size=9),
                                hovertemplate="平均到期 %{x:.0f} 天<br>比 VIX 高 %{y:.1f}%<extra>" + cn + "</extra>"))  # fmt: skip
    f1.update_xaxes(title="距离到期的天数（每组的平均）")
    f1.update_yaxes(title="期货比 VIX 高多少（%，各组平均）", zeroline=True)
    g1 = fig_html(
        f1,
        "图 1　恐慌指数期货比指数本身贵多少（2012-12 到 2025-09）",
        "横轴是离到期还有几天。蓝线是期货更贵的日子：越远越贵，左边最陡，快到期时往指数滑得最快。橙线是反过来的日子。",
        "卖最近的期货，赚的就是左边最陡的一段，每天约 0.34%。",
        K_DESC,
    )
    who = res["who_positions"]["numbers"]["share_weeks_net_long_by_year"]
    years = sorted(int(y) for y in who["dealer"])
    f2 = go.Figure()
    for k, cn, col in (
        ("dealer", "交易商", BLUE),
        ("asset_mgr", "资产管理人", GREEN),
        ("lev_money", "杠杆基金", RED),
    ):
        f2.add_trace(go.Bar(x=years, y=[100 * who[k][str(y)] for y in years], name=cn, marker_color=col,
                            hovertemplate="%{x} 年：%{y:.0f}% 的周净多头<extra>" + cn + "</extra>"))  # fmt: skip
    f2.update_layout(barmode="group")
    f2.update_yaxes(title="净多头的周数占比（%）", range=[0, 100])
    g2 = fig_html(
        f2,
        "图 2　谁在买暴跌保险：每年有多少周是净买入",
        "柱子高，就是多数时候在买。蓝和绿（交易商、资产管理人）高，红（杠杆基金）低，说明前两类在买保险，杠杆基金在卖。",
        "愿意花钱买暴跌保险的人确实存在，14 年年年如此。只有 2024 年资产管理人买得少（23% 的周）。",
        K_DESC,
    )
    by = pan["by_year"]["mean_month_pct"]
    yrs = sorted(by["short_net1"], key=int)
    f3 = go.Figure()
    for k, cn, col in (
        ("short_net1", "一直卖恐慌指数期货", GRAY),
        ("alpha_net1", "减去同样股票风险的标普以后", BLUE),
        ("es_ret", "标普（对照）", ORANGE),
    ):
        f3.add_trace(go.Bar(x=yrs, y=[by[k][y] for y in yrs], name=cn, marker_color=col,
                            hovertemplate="%{x} 年：每月平均 %{y:+.2f}%<extra>" + cn + "</extra>"))  # fmt: skip
    f3.update_layout(
        barmode="group",
        shapes=[
            dict(
                type="line",
                x0=8.5,
                x1=8.5,
                y0=0,
                y1=1,
                yref="paper",
                line=dict(color="#999", dash="dot"),
            )
        ],
    )
    f3.update_yaxes(title="每月平均收益（%，扣成本）")
    g3 = fig_html(
        f3,
        "图 3　每年平均每月赚多少（2013-07 到 2025-09）",
        "灰柱高、蓝柱低，说明赚的是股票的钱。虚线右边（2022 年起）不在检验里，只是看看。",
        "到 2021 年的 9 年里，蓝柱有 4 年为负，亏得大（2018 年每月 −8.2%），为正的年份都小。2022 和 2023 年蓝柱大幅为正：股市跌了，恐慌指数却没怎么涨，卖标普赚了钱。",
        K_DESC,
    )
    f4 = go.Figure()
    ek = ["E1", "E2", "E3", "E4"]
    for k, cn, col in (
        ("unhedged", "一直卖", GRAY),
        ("hedged", "减去股票以后", BLUE),
        ("svxy", "换成 SVXY", ORANGE),
    ):
        f4.add_trace(go.Bar(x=[names[e] for e in ek], y=[crash[e][k]["trough_pct"] for e in ek], name=cn, marker_color=col,
                            hovertemplate="%{x}<br>最低点 %{y:.1f}%（占账户）<extra>" + cn + "</extra>"))  # fmt: skip
    f4.update_layout(
        barmode="group",
        shapes=[
            dict(
                type="line",
                x0=-0.5,
                x1=3.5,
                y0=-10,
                y1=-10,
                line=dict(color=RED, dash="dash"),
            )
        ],
    )
    f4.update_yaxes(title="最多亏多少（占账户 %）")
    g4 = fig_html(
        f4,
        "图 4　四次大跌里最多亏多少（拿账户的 10%）",
        "红虚线是 −10%，你定的回撤上限。柱子低过红线，就是超过上限。",
        "2018 年 2 月和 2020 年 3 月都超过了上限。减去股票以后亏得少一些，但还是亏（−7.3%、−4.9%）：2018-02-05 那种只有恐慌指数大涨的日子，卖标普接不住。",
        K_DESC,
    )
    f5 = go.Figure(go.Bar(orientation="h", y=[cn_scope[k][0] + "：" + cn_scope[k][1].replace("<b>", "").replace("</b>", "") for k in sc], x=[v["mean_pct"] for v in sc.values()],
                          marker_color=[BLUE if v["mean_beta"] > 0 else GRAY for v in sc.values()],
                          customdata=[[v["t"], v["without_crash_pct"]] for v in sc.values()],
                          hovertemplate="%{y}<br>每月 %{x:+.2f}%<br>t %{customdata[0]:.2f}<br>去掉三个崩盘的月份 %{customdata[1]:+.2f}%<extra></extra>"))  # fmt: skip
    f5.update_xaxes(title="每月平均（%，扣成本）", zeroline=True)
    f5.update_yaxes(autorange="reversed", automargin=True)
    g5 = fig_html(
        f5,
        "图 5　换一种做法，减去股票以后还是亏吗（表 5 的图）",
        "蓝柱是减去股票以后，灰柱是不减。看蓝柱有没有一根在 0 的右边。",
        "蓝柱全在 0 的左边。只有不减股票的为正，而它赚的就是股票的钱。",
        K_POST,
        height=420,
    )

    notation = notation_table(
        [
            ["F_{i,t}", "F i t", "第 i 个月合约在第 t 天的结算价", "指数点", "只在计算里用，不展示"],
            [
                "T_i",
                "T i",
                "第 t 天距离合约 i 最终结算的日历天数",
                "天",
                f"近月 {p1['T1_days'][0]:.0f}–{p1['T1_days'][1]:.0f}，次月 {p1['T2_days'][0]:.0f}–{p1['T2_days'][1]:.0f}",
            ],
            [
                "w_1=\\min(1,\\max(0,\\tfrac{T_2-30}{T_2-T_1}))",
                "w 一",
                "近月的权重，使两个合约加权后正好 30 天；次月权重 1 − w₁",
                "无",
                f"平均 {p1['w1_mean']:.2f}",
            ],
            [
                "r^{short}_t",
                "r short t",
                "空头当天收益：昨天的权重乘结算价变化，除以昨天的价值，取负号",
                "% 名义本金",
                f"到 2021 年每月平均 {pc(s1['mean'] * 100)}",
            ],
            [
                "\\hat\\beta_{t-1}",
                "beta hat",
                "截至前一天，过去 252 天里两日收益之和的回归斜率：空头对 ES",
                "无",
                f"平均 {res['beta_and_convexity']['numbers']['mean_beta_two_session']:.2f}",
            ],
            [
                "\\alpha_t=r^{short}_t-\\hat\\beta_{t-1}r^{ES}_t",
                "alpha",
                "残差：空头收益减去同贝塔 ES 的收益",
                "% 名义本金",
                f"到 2021 年每月 {pc(a1['mean'] * 100)}",
            ],
            [
                "b_t=\\text{CM30}_t/\\text{VIX}_t-1",
                "b",
                "基差：30 天期货比 VIX 高多少，正数是升水",
                "无",
                f"到 2021 年的中位数 {res['contango_share']['numbers']['median_basis_train']:.3f}",
            ],
            ["w^*", "w star", "压力权重：30 天期货一天翻倍，账户亏 10%", "占账户", "0.10"],
        ],
        delim=("$", "$"),
    )
    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.65}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left;vertical-align:top}th{background:#f4f4f4}.cap{font-weight:600;margin:16px 0 0}
.kind{font-size:12px;color:#7a5c00;margin:0 0 4px}.how,.means{font-size:13.5px;margin:3px 0}.how b{color:#1f5fa8}.means b{color:#1e7d32}
.verdict{background:#f0f6ff;border-left:4px solid #1f77b4;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    body = f"""
<h1>卖恐慌指数期货赚的钱，其实就是多拿了股票（IDEA-108，已关闭）</h1>
<p class='note'>2026-12-21 · 数据从 2012 年底到 2025 年 9 月；收益检验只用到 2021 年底。</p>

<h2>结论</h2>
<div class='verdict'>
<p><b>赚的钱全部来自股票上涨，扣掉以后是亏的。这张卡已关闭。</b></p>
<p>做法是一直卖配成 30 天到期的恐慌指数（VIX）期货。这个 30 天的期货大多时候比指数贵（84% 的交易日），到期前会慢慢跌下来，卖的人就赚这一段，相当于收暴跌保险的保费。</p>
<p>原样看，每月赚 {pc(100 * s1['mean'])}（t {s1['t']:.2f}，2 以上才算看得清）。但它的涨跌像拿了约 4 倍的股票。减去冒同样股票风险的标普持仓以后，每月是 <b>{pc(100 * l1['mean'])}</b>（t {l1['t']:.2f}，102 个月）；去掉三个崩盘的月份，还是 {pc(100 * a1['without_crash_months']['mean'])}。</p>
<p>换算法、换期限、换成基金，都一样是负的（表 5）。只拿账户的 10%，2018 年 2 月和 2020 年 3 月也都亏过 10%，超过了你的回撤上限（表 3）。</p>
</div>
<p class='disc'>这一页没有收益曲线：每天的收益是用交易所的价格算出来的，按交易所的规定不能公开，所以只放汇总数字。</p>

<h2>1. 怎么做的</h2>
<ol>
<li><b>卖什么：</b>用最近两张每月到期的合约，每天配成“还有 30 天到期”的期货，一直卖。每周到期的合约不用。</li>
<li><b>和什么比：</b>冒同样股票风险的标普期货。每天用过去 252 天算它相当于几倍股票，再减掉这么多标普的收益。</li>
<li><b>成本：</b>恐慌指数期货每张 0.03 点，标普期货按交易额的 0.01%。</li>
<li><b>最坏的情形：</b>看数据之前先定好只拿账户的 10%，再看大跌时亏多少（表 3）。</li>
</ol>
<details><summary>公式、符号和一个例子</summary>
<div class='formula'>近月权重 $w_1=\\min\\left(1,\\max\\left(0,\\frac{{T_2-30}}{{T_2-T_1}}\\right)\\right)$<br>空头收益 $r^{{short}}_t=-\\frac{{\\sum_i w_{{i,t-1}}(F_{{i,t}}-F_{{i,t-1}})}}{{\\sum_i w_{{i,t-1}}F_{{i,t-1}}}}$<br>减去股票以后 $\\alpha_t=r^{{short}}_t-\\hat\\beta_{{t-1}}\\,r^{{ES}}_t$<br>期货比指数贵多少 $b_t=\\text{{CM30}}_t/\\text{{VIX}}_t-1$</div>
<section class='notation'>{notation}</section>
<p>算股票风险时用两天合计的收益，因为 2020 年 10 月之前两种期货的结算时间差 15 分钟。</p>
<p><b>算一个例子（到 2021 年的平均）：</b>卖期货每月平均赚 {pc(100 * det['short_ret']['mean'])}（未扣成本），标普每月平均 {pc(es_m)}，平均相当于 {sc['CM30, two-session beta, 252 sessions (the plan)']['mean_beta']:.2f} 倍股票。
粗算：{100 * det['short_ret']['mean']:.2f} − {sc['CM30, two-session beta, 252 sessions (the plan)']['mean_beta']:.2f} × {es_m:.2f} ≈ {100 * det['short_ret']['mean'] - sc['CM30, two-session beta, 252 sessions (the plan)']['mean_beta'] * es_m:+.2f}%。每天按当天的倍数细算是 {pc(100 * det['alpha_gross']['mean'])}，再扣成本是 {pc(100 * l1['mean'])}。</p>
</details>

<h2>2. 钱从哪里来：谁在付保费</h2>
{g1}
{g2}
{t1}

<h2>3. 扣掉股票，还赚钱吗</h2>
{t2}
{g3}
<p>减去股票以后，2016 年底以前每月 {pc(100 * a1['halves']['2013-07..2016-12']['mean'])}，之后 {pc(100 * a1['halves']['2017-01..2021-12']['mean'])}。换成 SVXY 基金：原样每月 {pc(100 * det['svxy_ret']['mean'])}，减去股票以后 {pc(100 * det['svxy_alpha']['mean'])}。</p>

<h2>4. 最坏会亏多少</h2>
{g4}
{t3}
{t4}

<h2>5. 为什么没成</h2>
<p>断在收益这一步：买保险的人确实在付钱，但付的钱不够补偿它带来的股票风险。</p>
<p>亏钱不在崩盘里。352 个股市大跌的日子里，减去股票以后合起来是 +42%；其余 2,725 个平常的日子里合起来是 −159%。为什么会这样还没有查清（2026-12-23 更正：原来的解释和量出来的数对不上）。</p>
{t5}
{g5}
{t9}
<p><b>还能怎么改（只是想法，没有检验）：</b></p>
<ol>
<li><b>反过来，用买恐慌指数期货来减股票风险。</b>减同样多的股票风险，它可能比直接卖标普便宜，暴跌时还能多赚一点。证据很弱，就是同一个 t −1.27 反过来看；2022 和 2023 年方向还相反（图 3）。</li>
<li><b>只在买保险的人特别多的时候卖。</b>那时保费可能给得更高。但第二次检验里，去掉三个崩盘的月份就看不出这种规律，把握不大。</li>
<li><b>照原样一直卖，没有可以再试的了。</b>表 5 里几种换法减去股票以后都是负的。</li>
</ol>

<h2>6. 数据可靠吗，和别的东西像不像</h2>
{t6}
{t7}
{t8}
<p>期货比指数便宜、连续 5 天以上的情形一共 {len(pan['P4']['inversions_5_sessions_or_more'])} 次，最长一次是 2020-02-21 到 04-23（44 天）。</p>

<h2>7. 顺便看到的（没有检验）</h2>
<ul>
<li>2022、2023 年减去股票以后每月 +7.05%、+6.01%：股市跌了，恐慌指数却没怎么涨，卖标普赚了钱。如果恐慌指数对下跌的反应变钝了，上面第一条想法就不成立。</li>
<li>冲击之后持仓量都大幅下降（2018-02 和 2020-03 后约 −34%），但冲击之前没有上升：看不出是基金换月推高了价格。</li>
<li>它相当于几倍股票，从 2020 年 10 月前的 4.6 降到之后的 3.4：对股市的反应在变小。</li>
</ul>

<h2>8. 出处</h2>
<details><summary>数据、代码和记录（给研究员看）</summary>
<p>数据：Cboe VX 期货结算价（每周合约按 duration_type 去掉）、CME ES 期货、VIX 收盘、SVXY 日线、CFTC 金融持仓报告（代码 1170E1），核对过，有几处小问题，不影响结论。英文的推论原文在 <code>eda_plan.md</code>。最差几段的每日图只在本机。</p>
<ul>
<li>计划：<code>eda_plan.md</code>（2026-12-21 首次提交 9f000e0c，任何数据运行之前）。</li>
<li>代码：<code>vxdata.py</code>（序列）、<code>checks.py</code>、<code>run_looks.py</code>、<code>run_panels.py</code>、<code>run_events.py</code>，本页 <code>build_page.py</code>。</li>
<li>结果：<code>eda_results.json</code>、<code>p7_looks.json</code>（信号账本第 83、84 行）、<code>data/p7_detail.json</code>、<code>data/panels.json</code>、<code>data/events.json</code>。每日序列在 git 忽略的 <code>data/signal_runs/_eda/IDEA-108/</code>。</li>
<li>工作记录：<code>eda.md</code>（英文）。</li>
</ul></details>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>卖恐慌指数期货赚的是股票的钱（IDEA-108）</title>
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
