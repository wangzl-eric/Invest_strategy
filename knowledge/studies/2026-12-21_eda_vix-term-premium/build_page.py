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

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-21_IDEA-108_做空VIX期货_数据探索.html"
J = lambda p: json.loads((HERE / p).read_text())  # noqa: E731

K_DESC = "描述性检验 · 2026-12-21 运行 · 数据到 2025-09-30"
K_LOOK = "记录的 P7 看数 · 2026-12-21 记录一次 · 训练期 2013-07 到 2021-12（102 个月）· 信号账本第 83、84 行"
K_POST = "事后描述 · 看数之后算的 · 训练期 102 个月 · 不加看数，不决定任何事"
K_EVT = "事件研究 · 2026-12-21 · 每日数据到 2025-09-30 · 页面只在本机（git 忽略）"
STATUS = {"holds": "成立", "refuted": "<b>被否定</b>", "undecided": "未定（描述）"}
LINK = {"who": "谁付钱", "pressure": "压力", "trace": "痕迹", "returns": "收益"}
CN = {
    "who_positions": "对冲方做多、投机方做空（CFTC 持仓）", "contango_share": "期货大多时候高于 VIX（升水）",
    "roll_down_by_tenor": "越近到期，期货往 VIX 滑得越快", "beta_and_convexity": "对冲掉线性部分后，剩下的是卖凸性",
    "crash_size": "崩盘测算（固定权重 10%）", "premium_in_high_vol": "VIX 高于 25 的月份，溢价更小",
    "calm_before_shock": "大亏之前市场平静（VIX 低于 15）", "hedge_in_drawdowns": "股市回撤时 ES 对冲接住多少",
    "open_interest_around_shocks": "冲击前后的持仓量（ETP 规模不可测，只看能看到的）", "payers_leave": "付钱的人在 2018、2021 后变少了吗",
}  # fmt: skip
FAIL = {
    "vol_spike": "波动骤升",
    "high_vol": "高波动",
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
    t1 = tbl(
        ["检验", "环节", "推论", "被否定的条件", "结果", "要点"],
        [
            [
                CN[c],
                (
                    LINK[r["link"]]
                    if r["link"] in LINK
                    else "失效条件：" + FAIL.get(r["link"].split(":", 1)[1], "不可测")
                ),
                r["implication"],
                r["refuted_if"],
                STATUS[r["status"]],
                r["note"],
            ]
            for c, r in res.items()
        ],
        "表 1　经济链条逐环检验（计划第 3 节的每一行）",
        "前四类（谁付钱、压力、痕迹、收益）是这张卡成立要靠的链条：成立越多越好；“失效条件”几行只是测算卡片自己写的失败情形有多大。",
        "谁付钱、压力、痕迹都成立：对冲方确实在做多，期货确实贵。崩盘测算被否定：按计划固定的 10% 权重，2018-02 和 2020-03 都亏超过账户的 10%。推论和条件的原文是英文，照计划抄录。",
        K_DESC,
    )
    t2 = tbl(
        ["看数", "问题", "统计量（训练期，扣 1 倍成本）", "单边 p / 族内 BH 调整", "账本"],
        [
            [
                "P7-1",
                "一直持有空 30 天 VIX 期货，扣掉同贝塔的 ES 之后（残差），平均每月赚钱吗",
                f"均值 {pc(100 * l1['mean'])}/月，NW t {l1['t']:.2f}，{l1['n']} 个月",
                f"{l1['p_value']:.2f} / {l1['bh_adjusted_p']:.2f}",
                "第 83 行",
            ],
            [
                "P7-2",
                "月底的基差（30 天期货 / VIX − 1）能不能预测下个月的残差",
                f"斜率 {l2['slope']:+.3f}，NW t {l2['t']:.2f}，{l2['n']} 个月",
                f"{l2['p_value']:.2f} / {l2['bh_adjusted_p']:.2f}",
                "第 84 行",
            ],
            [
                "P7-3",
                "只在升水月份做空，是否胜过同样平均仓位的一直做空",
                "<b>没有跑</b>：P7-1 的均值不为正，按计划第 5 节不花这次看数",
                "—",
                "—",
            ],
        ],
        "表 2　三次计数的预测看数（族 carry，证据 novel）",
        "P7-1 要求均值为正且 t ≥ 2.0 才写规格；t &lt; 1.0 或均值 ≤ 0 就建议关闭。P7-2 要斜率为正。",
        f"P7-1 的残差是负的（{pc(100 * l1['mean'])}/月），触发关闭。P7-2 斜率为正但不显著，而且全靠崩盘月份：去掉 2018-02、2020-02、2020-03 后斜率变成 {det['p7_2']['without_crash_months']['slope']:+.3f}（t {det['p7_2']['without_crash_months']['t']:.2f}）。",
        K_LOOK,
    )
    rows3 = []
    names = {
        "E1": "E1 2018-02-01 到 02-09",
        "E2": "E2 2020-02-24 到 04-30",
        "E3": "E3 2015-08-18 到 08-31",
        "E4": "E4 2024-08-01 到 08-09（训练期后）",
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
        ["事件", "不对冲：最低点（占账户）", "最差一天", "等于几个月的平均收益", "对冲后：最低点", "SVXY 同样敞口：最低点"],
        rows3,
        "表 3　崩盘测算：空头占账户 10%（计划第 4 节，在任何数据之前定的）",
        "10% 的权重是这样定的：30 天期货一天翻倍，账户亏 10%，正好碰到所有者的回撤线（DX160）。最低点超过 −10% 就是“按这个权重活不下来”。",
        f"2018-02-05 那一天 30 天期货涨了 {crash['E1_day']['cm30_rise_pct']:.0f}%，账户一天亏 {-crash['E1_day']['unhedged_pct']:.1f}%；2020 年那段最低亏 {-crash['E2']['unhedged']['trough_pct']:.1f}%。两次都过线。能活下来的权重约 {crash['surviving_weight_post_hoc']:.3f}（事后算），在这个权重上残差每年 {crash['sleeve_return_pct_year']:+.2f}%，低于计划的 0.5%/年，所以也“不值得做一个仓位”。",
        K_DESC
        + " · 2018-02-05 的两天合计（ES 结算早 15 分钟）对冲后 "
        + pc(crash["E1_day"]["hedged_two_session_pct"], 1),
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
                f"<code>{s['page']}</code>",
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
            f"<code>{x['page']}</code>",
        ]
    )
    t4 = tbl(
        [
            "",
            "高点 → 低点",
            "回撤（占账户）",
            "VIX：高点时 → 窗口内最高",
            "放大的窗口",
            "之前 21 天 VIX 低于 15",
            "事件研究页面（本机）",
        ],
        rows4,
        "表 4　空头仓位（占账户 10%）最深的三段回撤，用事件研究工具放大",
        "每一段先看 VIX 和信用利差谁先动、动多少，再看仓位亏多少。页面是交互的日线图（宏观、流动性两组面板），因为 Cboe 的条款只放在本机，不进 git。",
        "三段都是从平静（VIX 低于 15）开始。2018-02-05 是只发生在波动率产品里的冲击：信用利差几乎没动（Baa 利差 1.56 到 1.69），仓位一天亏 10%。2020-03 是全面危机：信用利差从 2.0 涨到 4.3，失业金申请到 600 万，仓位在 2 月 10 日到 4 月 1 日亏 14%，和 60/40 差不多，SPY 亏 26%。第 1 段从 2018 年起一直没回来，2020 年把它带到最低点。",
        K_EVT,
    )
    sc = pan["scope"]["rows"]
    cn_scope = {
        "CM30, two-session beta, 252 sessions (the plan)": ("对冲窗口", "<b>252 天、两日 β（计划）</b>"),
        "CM30, two-session beta, 126 sessions": ("对冲窗口", "126 天"), "CM30, two-session beta, 504 sessions": ("对冲窗口", "504 天"),
        "CM30, same-day beta, 252 sessions": ("β 怎么量", "当天 β，252 天"), "CM30, no hedge (beta 0)": ("对冲", "不对冲（β = 0）"),
        "CM60, two-session beta, 252 sessions": ("期限", "60 天恒定期限"), "CM90, two-session beta, 252 sessions": ("期限", "90 天恒定期限"),
        "SVXY (ETF), two-session beta, 252 sessions, gross": ("工具", "SVXY 反向 VIX ETF（不扣 VX 成本）"),
    }  # fmt: skip
    t5 = tbl(
        ["选择", "替代", "残差均值/月", "NW t", "去掉崩盘月", "最差一个月", "平均 β"],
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
        "表 5　范围比较：计划靠假设定下的每个选择，换成邻近的做法",
        "同样 102 个训练月、同样 1 倍成本，只换一个选择。要找的是：有没有哪一行的残差是正的。这不是挑最好的一行，也不算看数。",
        "每一行对冲过的残差都是负的：换窗口、换 β 的量法、换期限、换成 ETF，都一样。唯一为正的是“不对冲”那一行，而它赚的就是股票的 β。期限越长，最差月份亏得越少（−51% 对 −73%），但残差照样为负。",
        K_POST,
    )
    p1 = pan["P1"]
    t6 = tbl(
        ["项目", "结果"],
        [
            [
                "周合约怎么分开",
                f"按 duration_type：月合约 {p1['vx_rows_by_duration_type']['M']:,} 行，周合约 {p1['vx_rows_by_duration_type']['W']:,} 行，只用月合约",
            ],
            [
                "第一个交易日",
                f"{p1['first_session_used']}（湖里没有 2012 年到期的合约，之前最近的合约不是近月）；共 {p1['sessions']:,} 个交易日",
            ],
            ["没有空头收益的交易日", f"{p1['sessions_without_short_return']}（第一天）"],
            [
                "没有 ES 收益的交易日",
                f"{p1['sessions_without_es_return']}：{'、'.join(p1['sessions_without_es_return_dates'])}；这些天没有残差，不补值",
            ],
            [
                "CFE 休市但 ES 交易的日子",
                f"{p1['es_sessions_on_cfe_closed_days_folded_into_next']} 天，收益并到下一个 CFE 交易日",
            ],
            [
                "到期天数",
                f"近月 {p1['T1_days'][0]:.0f}–{p1['T1_days'][1]:.0f} 天，次月 {p1['T2_days'][0]:.0f}–{p1['T2_days'][1]:.0f} 天；近月平均权重 {p1['w1_mean']:.2f}",
            ],
            ["ES 换月", f"按连续合约模块的规则（下一季合约持仓量超过时换，不在最后交易日持有），{p1['es_rolls']} 次"],
            [
                "VIX、SVXY",
                f"缺 {p1['vix_missing_on_vx_sessions']} 天、{p1['svxy_missing_on_vx_sessions']} 天；SVXY 2018-02-27 前 −1 倍，之后 −0.5 倍",
            ],
            ["CFTC", f"VIX 期货代码 {p1['cftc_code']} 在湖里的金融持仓报告里"],
            [
                "训练月份",
                f"第一个有 β 的月份 {p1['first_month_with_beta']}，共 {p1['training_months']} 个月（计划写约 110 个月，从 2012-11；湖里没有 2012 合约，事后说明）",
            ],
        ],
        "表 7　P1 输入核对",
        "每一行是一个可能出错的地方：缺数据、日历不对齐、换月规则。数字小、并且说明了怎么处理，就是好的。",
        "数据完整：VIX、SVXY 不缺；ES 缺 9 天，这几天不算残差。唯一和计划不同的是起点晚了 8 个月。",
        K_DESC,
    )
    p3 = pan["P3"]
    p8 = pan["P8"]
    t7 = tbl(
        ["项目", "结果"],
        [
            [
                "β（两日 / 当天），平均",
                f"{res['beta_and_convexity']['numbers']['mean_beta_two_session']:.2f} / {res['beta_and_convexity']['numbers']['mean_beta_same_day']:.2f}；2020-10 之前 4.59 / 4.66，之后 3.40 / 3.37",
            ],
            [
                "日收益偏度（空头 / 残差）",
                f"{p3['skew_daily_short_train']:.2f} / {p3['skew_daily_alpha_train']:.2f}；峰度 {p3['kurt_daily_short_train']:.0f}",
            ],
            [
                "最差 10 天",
                f"{'、'.join(p3['worst10_sessions'])}；平均 {p3['worst10_sessions_mean_short_pct']:.0f}%（名义本金），合起来约等于整个训练期空头收益的总和",
            ],
            [
                "和 ES 的相关",
                f"全部 {p3['corr_all_train']:.2f}；ES 最差 10% 的日子 {p3['exceedance_corr_es_down10pct']:.2f}，最好 10% 的日子 {p3['exceedance_corr_es_up10pct']:.2f}",
            ],
            [
                "ES 最差 5% 的日子（154 天）",
                f"空头平均 {res['beta_and_convexity']['numbers']['worst5pct_mean_short_pct']:.2f}%，β × ES {res['beta_and_convexity']['numbers']['worst5pct_mean_beta_times_es_pct']:.2f}%，残差 {res['beta_and_convexity']['numbers']['worst5pct_mean_alpha_pct']:.2f}%",
            ],
        ],
        "表 8　P2、P3：β 和尾部（训练期）",
        "偏度越负、最差几天占得越多，这个仓位就越像“平时捡硬币、偶尔被压路机碾”。β 是对冲比例：每 1 元空头配多少 ES。",
        "β 大约是 4：VIX 期货在大跌日的波动约是 ES 的 4 倍。最差 10 天就吃掉了整个训练期的收益。在 ES 最差的日子里，对冲后只多亏 0.43%：凸性那一块比线性那一块小得多。",
        K_DESC,
    )
    t8 = tbl(
        ["和谁比", "月度相关"],
        [
            ["ES 月度超额收益", f"{p8['corr_alpha_with_es_month']:.2f}（按构造应接近 0）"],
            ["Ken French 市场因子", f"{p8['corr_alpha_with_french_mkt_rf']:.2f}"],
            [
                "IDEA-079 卖 ES 跨式（扣 1 倍成本）",
                f"{p8['corr_alpha_with_idea079_straddle']:.2f}",
            ],
            ["SVXY 的残差", f"{p8['corr_alpha_with_svxy_alpha']:.2f}"],
            ["（对照）不对冲的空头和 ES", f"{p8['corr_short_with_es_month']:.2f}"],
        ],
        "表 9　P8 重复度：残差（扣 1 倍成本）和已有东西的月度相关，102 个训练月",
        "相关越高，这张卡越是已有东西的翻版。",
        "残差和 IDEA-079（卖 ES 跨式，也是全是 β）相关 0.48，和 SVXY 相关 0.91：是同一个卖波动率的东西。不对冲的空头和 ES 相关 0.78。",
        K_POST,
    )
    t9 = tbl(
        ["失效条件", "代理", "数据显示"],
        [
            ["波动骤升，30 天期货翻倍", "vol_spike", "见表 3：两次都超过 10% 线"],
            [
                "高波动",
                "high_vol",
                f"VIX 高于 25 开始的月份残差 {pc(res['premium_in_high_vol']['numbers']['mean_alpha_month_net1_pct']['1.0'])}（20 个月），其他月份 {pc(res['premium_in_high_vol']['numbers']['mean_alpha_month_net1_pct']['0.0'])}（127 个月）：高波动时反而不更差",
            ],
            [
                "低波动、拥挤",
                "low_vol",
                f"25 次冲击里 16 次之前 21 天 VIX 低于 15；低波动月底之后 21 天残差平均 {pc(res['calm_before_shock']['numbers']['fwd21_alpha_net1_pct_after_low_vol_month_end'])}，其他 {pc(res['calm_before_shock']['numbers']['fwd21_alpha_net1_pct_other_month_ends'])}",
            ],
            [
                "股市回撤",
                "equity_drawdown",
                f"{hd['sessions']} 个回撤日里空头合计 {hd['sum_short_net1_pct']:.0f}%，ES 对冲赚 {hd['hedge_pnl_pct']:.0f}%，残差反而 {hd['sum_alpha_net1_pct']:+.0f}%；其余 {hd['outside']['sessions']:,} 天残差合计 {hd['outside']['sum_alpha_net1_pct']:+.0f}%",
            ],
            [
                "ETP 换月相对持仓量的规模",
                "不可测",
                "冲击之前持仓量没有上升（−1.1%、+5.3%、−1.9%），之后都下降（−34%、−35%、−8%）",
            ],
            [
                "付钱的人变少",
                "post_2021",
                "CFTC 持仓量 42.4 万（2013–17）、37.9 万（2018–21）、35.9 万（2022–25）；升水比例 88%、79%、79%",
            ],
        ],
        "表 6　卡片写下的每个失效条件",
        "这些行不决定结论，只测算卡片自己说的失败情形有多大。",
        "最关键的一行是“股市回撤”：亏钱不在暴跌里（暴跌时对冲接住了），而在平静上涨的日子里：对冲的空 ES 在上涨日亏得比空 VIX 期货赚得多。",
        K_DESC,
    )

    # ---------------------------------------------------------------- charts
    rd = res["roll_down_by_tenor"]["numbers"]
    buckets = ["0-15", "15-30", "30-60", "60-90", "90+"]
    f1 = go.Figure()
    for lab, cn, col in (
        ("contango", "升水的交易日", BLUE),
        ("backwardation", "贴水的交易日", ORANGE),
    ):
        f1.add_trace(go.Scatter(x=[rd[lab]["mean_days"][b] for b in buckets], y=[100 * rd[lab]["mean"][b] for b in buckets],
                                mode="lines+markers", name=cn, line=dict(color=col, width=2), marker=dict(size=9),
                                hovertemplate="平均到期 %{x:.0f} 天<br>比 VIX 高 %{y:.1f}%<extra>" + cn + "</extra>"))  # fmt: skip
    f1.update_xaxes(title="距离到期的天数（每组的平均）")
    f1.update_yaxes(title="期货比 VIX 高多少（%，各组平均）", zeroline=True)
    g1 = fig_html(
        f1,
        "图 1　VIX 期货比 VIX 高多少，按距离到期天数分组（2012-12 到 2025-09）",
        "蓝线：升水时，越远的合约越贵，而且越靠近到期，每天往 VIX 滑得越快（曲线在左边最陡）。橙线：贴水时反过来。",
        "做空近月吃的就是这条曲线左边最陡的一段：每天约 0.34%。这一环（痕迹）成立。",
        K_DESC + " · 每个点是一组合约-日期的平均，不是单个结算价",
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
        "图 2　VIX 期货：每年有多少周是净多头（CFTC 金融持仓报告，代码 1170E1）",
        "蓝、绿高（交易商、资产管理人多数周净多），红低（杠杆基金多数周净空），就是卡片说的“对冲方买、投机方卖”。",
        "14 年里每一年都是这样：付钱买凸性的人确实存在（谁付钱这一环成立）。2024 年资产管理人只有 23% 的周净多，是例外。",
        K_DESC + " · 每周一个观察，按年平均",
    )
    by = pan["by_year"]["mean_month_pct"]
    yrs = sorted(by["short_net1"], key=int)
    f3 = go.Figure()
    for k, cn, col in (
        ("short_net1", "空 30 天 VIX 期货（不对冲）", GRAY),
        ("alpha_net1", "残差：扣掉同贝塔 ES 之后", BLUE),
        ("es_ret", "ES 超额收益（对照）", ORANGE),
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
    f3.update_yaxes(title="每月平均收益（%，名义本金，扣 1 倍成本）")
    g3 = fig_html(
        f3,
        "图 3　每年的月平均收益：不对冲的空头、残差、ES（2013-07 到 2025-09）",
        "灰柱高、蓝柱低：赚的钱来自股票的 β，不是额外溢价。虚线右边（2022 年起）是训练期之后的探索年份，只描述。",
        "训练期 9 年里残差有 4 年为负、亏得大（2018 年 −8.2%/月），为正的年份小。2022–2023 残差大幅为正：股市跌了但 VIX 没怎么涨，空 ES 的对冲赚钱，这是另一个方向的提示（第 5 节第 1 条），没有检验。",
        K_DESC + " · 每年一个均值（统计量），不是收益序列",
    )
    f4 = go.Figure()
    ek = ["E1", "E2", "E3", "E4"]
    for k, cn, col in (
        ("unhedged", "不对冲", GRAY),
        ("hedged", "对冲后（残差）", BLUE),
        ("svxy", "SVXY 同样敞口", ORANGE),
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
    f4.update_yaxes(title="事件内的最低点（占账户 %，权重 10%）")
    g4 = fig_html(
        f4,
        "图 4　四次冲击里，占账户 10% 的空头最多亏多少",
        "红虚线是 −10%（所有者的回撤线）。柱子低过红线，就是按计划的权重活不下来。",
        "不对冲的空头在 E1（2018-02）和 E2（2020-03）都过线；对冲后亏得少，但仍是亏（−7.3%、−4.9%），说明对冲接不住 2018-02-05 那种只在波动率里的冲击。",
        K_DESC,
    )
    f5 = go.Figure(go.Bar(x=[cn_scope[k][1].replace("<b>", "").replace("</b>", "") for k in sc], y=[v["mean_pct"] for v in sc.values()],
                          marker_color=[BLUE if v["mean_beta"] > 0 else GRAY for v in sc.values()],
                          customdata=[[v["t"], v["without_crash_pct"]] for v in sc.values()],
                          hovertemplate="%{x}<br>残差每月 %{y:+.2f}%<br>t %{customdata[0]:.2f}<br>去掉崩盘月 %{customdata[1]:+.2f}%<extra></extra>"))  # fmt: skip
    f5.update_yaxes(title="残差每月均值（%，扣 1 倍成本）", zeroline=True)
    g5 = fig_html(
        f5,
        "图 5　范围比较（表 5 的图）：换一个选择，残差还为负吗",
        "蓝柱是对冲过的做法，灰柱是不对冲。蓝柱只要有一根在 0 以上，就说明计划的某个选择错过了正的东西。",
        "所有蓝柱都在 0 以下。只有不对冲为正，而它就是股票的 β。",
        K_POST,
        height=360,
    )

    notation = notation_table(
        [
            ["F_{i,t}", "F i t", "第 i 个月合约在第 t 天的结算价", "指数点", "只在计算里用，按 Cboe 条款不展示"],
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
                f"训练期每月平均 {pc(s1['mean'] * 100)}",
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
                f"训练期每月 {pc(a1['mean'] * 100)}",
            ],
            [
                "b_t=\\text{CM30}_t/\\text{VIX}_t-1",
                "b",
                "基差：30 天期货比 VIX 高多少，正数是升水",
                "无",
                f"训练期中位数 {res['contango_share']['numbers']['median_basis_train']:.3f}",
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
<h1>IDEA-108 EDA：做空近月 VIX 期货，赚的是额外溢价还是股票的 β？（G227）</h1>
<p class='note'>研究员 bond-state，2026-12-21。数据：Cboe VX 期货结算价（湖里，签收 WARN）、CME ES 期货、VIX 收盘、SVXY 日线、CFTC 持仓。描述性数据到 2025-09-30；三次看数只读训练期到 2021-12-31；2025-10 以后是留出期，一个都没读。</p>
<div class='disc'><b>前提：</b>收益都按名义本金、扣 1 倍成本（VX 每张 0.03 指数点，ES 交易额的 1 bp），每天按结算价再平衡，权重只用前一天的信息。按 Cboe 的条款（只许个人使用，不许再分发，包括由它算出来的序列），本页只放统计量：比例、均值、相关、日期，<b>没有收益曲线</b>，所以也没有 SPY、60/40 的对比曲线；每日曲线和事件研究页面只在本机（表 4）。</div>
<div class='toc'><b>目录：</b>结论 · 1. 怎么做的（公式和符号说明）· 2. 链条逐环（图 1–2，表 1）· 3. 收益：看数和每年（图 3，表 2）· 4. 崩盘测算和最差三段（图 4，表 3–4）·
5. 失败复盘（图 5，表 5–6）· 6. 标准面板（表 7–9）· 7. 观察 · 8. 接下来 · 9. 数字从哪里来</div>

<h2>结论</h2>
<div class='verdict'>
<p><b>建议关闭（close）。</b>付钱的人和期货曲线都和卡片说的一样：对冲方在 92% 的周里净多，30 天期货在 84% 的交易日高于 VIX。
但空头赚的钱就是股票的 β：不对冲每月 {pc(100 * s1['mean'])}（t {s1['t']:.2f}），扣掉同贝塔的 ES 之后残差每月 <b>{pc(100 * l1['mean'])}</b>（t {l1['t']:.2f}，102 个月），去掉崩盘月仍是 {pc(100 * a1['without_crash_months']['mean'])}。
换对冲窗口、换期限、换成 SVXY，残差都是负的（表 5）。按计划固定的 10% 权重，2018-02 和 2020-03 都亏超过账户的 10%（表 3）。</p>
<p>反过来读：同样的股票 β，拿多头 VIX 期货来减，比卖 ES 便宜。这是第 5 节的第一条新假设，没有检验。</p>
</div>

<h2>1. 怎么做的</h2>
<ol>
<li><b>样本：</b>Cboe VX 月合约（周合约按 duration_type 去掉），2012-12-19 到 2025-09-30，共 {p1['sessions']:,} 个交易日；训练期 2013-07 到 2021-12，102 个月。</li>
<li><b>空头：</b>每天用近月和次月合成一个“30 天恒定期限”的期货（CM30），做空，按结算价算当天收益。</li>
<li><b>对照（卡片的标尺）：</b>同贝塔的 ES 多头。β 用过去 252 天、两日收益之和回归（两日是因为 2020-10 之前 VX 比 ES 晚 15 分钟结算），只用前一天之前的数据。残差 = 空头 − β × ES。</li>
<li><b>检验：</b>链条每一环一个描述性检验（表 1）；三次计数的看数（表 2），只读训练期；崩盘测算用在任何数据之前定好的 10% 权重（表 3）。</li>
<li><b>看数之后：</b>范围比较（表 5）、标准面板（表 6–8）、最差三段的事件研究（表 4），都只描述，不加看数。</li>
</ol>
<div class='formula'>近月权重 $w_1=\\min\\left(1,\\max\\left(0,\\frac{{T_2-30}}{{T_2-T_1}}\\right)\\right)$；空头收益 $r^{{short}}_t=-\\frac{{\\sum_i w_{{i,t-1}}(F_{{i,t}}-F_{{i,t-1}})}}{{\\sum_i w_{{i,t-1}}F_{{i,t-1}}}}$；残差 $\\alpha_t=r^{{short}}_t-\\hat\\beta_{{t-1}}\\,r^{{ES}}_t$；基差 $b_t=\\text{{CM30}}_t/\\text{{VIX}}_t-1$。</div>
<section class='notation'>{notation}</section>
<p><b>算一个例子（训练期平均，真实数字）：</b>空头每月平均赚 {pc(100 * det['short_ret']['mean'])}（未扣成本），ES 每月平均 {pc(es_m)}，平均 β 是 {sc['CM30, two-session beta, 252 sessions (the plan)']['mean_beta']:.2f}。
粗算残差 ≈ {100 * det['short_ret']['mean']:.2f} − {sc['CM30, two-session beta, 252 sessions (the plan)']['mean_beta']:.2f} × {es_m:.2f} ≈ {100 * det['short_ret']['mean'] - sc['CM30, two-session beta, 252 sessions (the plan)']['mean_beta'] * es_m:+.2f}%。
逐日按当天的 β 精确算是 {pc(100 * det['alpha_gross']['mean'])}（未扣成本）：β 高的时候（例如 2018 年平均 6.8）恰好是 ES 收益低的年份（2018 年每月 −0.47%），两者负相关，所以精确值没有粗算那么负。再扣成本，得到 {pc(100 * l1['mean'])}。意思是：每 1 元空头名义本金，换成同样 β 的 ES，每月多赚 1.7% 左右。</p>

<h2>2. 链条逐环：谁付钱、压力、痕迹</h2>
{g1}
{g2}
{t1}

<h2>3. 收益：三次看数和每年</h2>
<p class='disc'><b>账户曲线不画（2026-12-22 复查，G234）：</b>这本账的每日收益由 Cboe VX 结算价算出，Cboe 的条款不许再分发（包括由它算出来的序列），所以本页只放汇总数字，不画曲线，序列也不进 git。</p>
{t2}
{g3}
<p>细节（训练期，表 2 之外）：P7-1 不扣成本 {pc(100 * det['alpha_gross']['mean'])}，扣 2 倍成本 {pc(100 * det['alpha_net2']['mean'])}；前半段（到 2016-12）{pc(100 * a1['halves']['2013-07..2016-12']['mean'])}，后半段 {pc(100 * a1['halves']['2017-01..2021-12']['mean'])}。
P7-2 按基差分五组，下个月残差五组全为负（{', '.join(pc(v) for v in det['p7_2']['quintiles_next_month_alpha_net1_pct']['mean'].values())}）。SVXY：不对冲每月 {pc(100 * det['svxy_ret']['mean'])}，残差 {pc(100 * det['svxy_alpha']['mean'])}。<span class='kind'>（{K_LOOK}；细节只展示，不判断）</span></p>

<h2>4. 崩盘测算和最差三段</h2>
{g4}
{t3}
{t4}

<h2>5. 失败复盘</h2>
<p><b>哪里断了：</b>收益这一环。P7-1 的残差每月 {pc(100 * l1['mean'])}（t {l1['t']:.2f}），计划写规格的线是“均值为正且 t ≥ 2.0”。第 4 节的两条线也没过：10% 权重活不下来；能活下来的 6.1% 权重每年 {crash['sleeve_return_pct_year']:+.2f}%，低于 0.5%。决定结果的是残差：残差为负，任何权重都不值得拿。</p>
<p><b>数据里为什么：</b>好月份和坏月份的区别在对冲，不在崩盘（表 6 的“股市回撤”一行）。352 个回撤日里，ES 对冲赚的比空头亏的还多，残差合计 +42%；其余 2,725 个平常日子里，残差合计 −159%。
β 大约 4 是大跌日定下来的：那几天 VIX 期货的波动是 ES 的 4 倍；平常上涨的日子里它跌得没那么多，于是对冲（空 4 倍 ES）在上涨里亏的，比空 VIX 期货赚的多。崩盘只占 102 个月里的 3 个（2018-02、2020-02、2020-03），去掉它们残差仍是 {pc(100 * a1['without_crash_months']['mean'])}。
三段最深的回撤（表 4）都从平静开始；2018-02-05 是只在波动率产品里的冲击，2020-03 是全面危机，两种都过了 10% 线。</p>
{t5}
{g5}
{t9}
<p><b>该加什么（都是看到结果之后写的，没有检验）：</b></p>
<ol>
<li><b>用多头 VIX 期货来减股票 β，比卖 ES 便宜（排第一，角色 risk，族 defensive_vol，新卡）。</b>残差为负，反过来就是：同样的 β，拿多头 30 天 VIX 期货付出的，比少拿相同 β 的 ES 少，还白得一条崩盘腿。谁付钱：卖波动率的杠杆基金，他们为卖凸性收的钱少于股票溢价。数据都在湖里。证据就是同一个 t −1.27 反过来看，很弱；2022–2023（探索年份）方向相反（图 3）。要在它自己的窗口和事件上检验，不能再用这 102 个月。</li>
<li><b>只在对冲方压力极端时做空（排第二，角色 conditioner）。</b>交易商加资产管理人的净多头占持仓量处在最高的五分之一时，才算对冲方多付了钱。数据：CFTC 每周，在湖里。先验低：压力的价格（基差）在 P7-2 里去掉崩盘月就没有择时能力了。</li>
<li><b>一直做空这件事，没有可以再试的参数了。</b>表 5 里邻近的对冲窗口、期限和 ETF 形式残差都为负。</li>
</ol>

<h2>6. 标准面板</h2>
{t6}
{t7}
{t8}
<p>P4 状态天数（到 2025-09）：vol_spike {pan['P4']['sessions_per_state']['vol_spike']['in']}、high_vol {pan['P4']['sessions_per_state']['high_vol']['in']}、low_vol {pan['P4']['sessions_per_state']['low_vol']['in']}、equity_drawdown {pan['P4']['sessions_per_state']['equity_drawdown']['in']}、post_2021 {pan['P4']['sessions_per_state']['post_2021']['in']}。贴水连续 5 天以上共 {len(pan['P4']['inversions_5_sessions_or_more'])} 次，最长 2020-02-21 到 04-23（44 天）。
P6：近月到第四个月合约平均比 VIX 高 {', '.join(f"{100 * v['mean_over_vix']:.1f}%" for v in pan['P6']['mean_premium_over_vix_by_contract'].values())}。<span class='kind'>（{K_DESC}）</span></p>

<h2>7. 观察（看到的，没有检验过）</h2>
<ul>
<li>2022、2023 年残差每月 +7.05%、+6.01%：2022 年股市下跌，VIX 却没怎么涨（0DTE 期权时代？），空 ES 的对冲赚钱。如果 VIX 对股市下跌的反应变钝了，β 会被高估，多头 VIX 当对冲就变贵。这和第 5 节第 1 条方向相反，要一起检验。</li>
<li>持仓量在冲击之后都大幅下降（2018-02 和 2020-03 后约 −34%），但冲击之前没有上升：卡片说的“ETP 换月推高价格”在持仓量里看不出来。</li>
<li>β 从 2020-10 前的 4.6 降到之后的 3.4：VIX 期货对股市的敏感度在变小。</li>
</ul>

<h2>8. 接下来</h2>
<p>等研究主管决定（DX54）。我建议 close；第 5 节第 1 条可以开一张派生卡（同族要求另说：它是 risk 角色，族 defensive_vol）。没有写规格，没有花新试验，2025-10 以后的数据没读过。PR 不合并，等主管。</p>

<h2>9. 数字从哪里来</h2>
<ul>
<li>计划：<code>eda_plan.md</code>（2026-12-21 首次提交 9f000e0c，任何数据运行之前）。</li>
<li>代码：<code>vxdata.py</code>（序列）、<code>checks.py</code>、<code>run_looks.py</code>、<code>run_panels.py</code>、<code>run_events.py</code>，本页 <code>build_page.py</code>。</li>
<li>结果：<code>eda_results.json</code>、<code>p7_looks.json</code>（信号账本第 83、84 行）、<code>data/p7_detail.json</code>、<code>data/panels.json</code>、<code>data/events.json</code>。每日序列在 git 忽略的 <code>data/signal_runs/_eda/IDEA-108/</code>。</li>
<li>工作记录：<code>eda.md</code>（英文，和本页同样的内容）。</li>
</ul>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-108 EDA：做空近月 VIX 期货对照同贝塔 ES（G227）</title>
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
