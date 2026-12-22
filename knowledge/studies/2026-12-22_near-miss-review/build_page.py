"""The Chinese page of G233. Every number is read from data/results.json and tagged with its path.

Run from the repo root: python knowledge/studies/2026-12-22_near-miss-review/build_page.py
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import near_miss as M
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script

HERE = Path(__file__).resolve().parent
NAME = "2026-12-22_差一点没过的卡_复核.html"
OUT = HERE / NAME
COPY = Path.home() / "PA Investment" / "研究报告" / NAME
J = json.loads((HERE / "data/results.json").read_text())
R086 = "cond_trend_gate_6040_equity_leg"
TREND = ["tsmom_12_1_track_a", "ewmac_multi_track_a", "breakout_multi_track_a"]
INK, BLUE, RED, GREY, GREEN = "#1f2328", "#1f5fbf", "#c2410c", "#9aa4ae", "#2e7d32"


def value(path: str):
    x = J
    for k in path.split("/"):
        x = x[int(k)] if isinstance(x, list) else x[k]
    return x


def N(path: str, fmt: str = "d") -> str:
    v = value(path)
    shown = (
        "—"
        if v is None
        else (str(v) if fmt == "s" else format(v, fmt).replace("-", "−"))
    )
    return f'<span data-src="{path}" data-fmt="{fmt}">{shown}</span>'


def need(cond: bool, words: str) -> None:
    if not cond:
        raise SystemExit(f"a sentence on the page no longer holds: {words}")


def table(num, title, head, rows, how, means, klass="") -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>表 {num}　{title}</p><div class='wide'><table class='{klass}'><thead><tr>{h}</tr></thead>"
        f"<tbody>{b}</tbody></table></div><p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def chart(num, title, fig, how, means, height=300) -> str:
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        height=height,
        margin=dict(l=44, r=10, t=10, b=30),
        legend=dict(orientation="h", y=1.14, x=0),
    )
    body = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"displayModeBar": False, "responsive": True},
    )
    return (
        f"<p class='cap'>图 {num}　{title}</p>{body}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def year_bars(runs: list[tuple[str, str, str]]) -> go.Figure:
    fig = go.Figure()
    for run, label, colour in runs:
        y = J["runs"][run]["by_year"]
        fig.add_bar(x=list(y), y=list(y.values()), name=label, marker_color=colour)
    fig.update_layout(barmode="group", showlegend=len(runs) > 1)
    fig.update_xaxes(type="category", categoryorder="category ascending")
    fig.update_yaxes(title_text="对数点")
    return fig


def r(run: str, key: str, fmt: str = ".1f") -> str:
    return N(f"runs/{run}/{key}", fmt)


def old_verdict(run: str) -> str:
    return f"{r(run, 'verdict', 's')}（t {r(run, 't', '.2f')}，单边 p {r(run, 'p_one_sided', '.3f')}）"


# --------------------------------------------------------------------------- 1 answer


def answer() -> str:
    g, x = J["gate"], J["runs"][R086]
    others = [k for k in J["runs"] if k != R086]
    need(
        all(J["runs"][k]["adv"] < 0 for k in others),
        "every other book is behind its plain alternative",
    )
    need(x["adv"] > 0 and x["without_best"] < -10, "086 leads only because of 2007-09")
    near = "cond_sbcorr_gate_6040_bond_leg"
    need(
        all(J["runs"][k]["adv"] < -20 for k in others if k != near),
        "all but IDEA-001 trail by more than 20 points",
    )
    need(
        g["n_down_up"] == 7 and g["n_back_down"] == 8 and g["n_falls"] == 9,
        "fall and re-entry counts",
    )
    return (
        "<div class='box'><ol>"
        "<li><b>先更正我们自己的错：卡片封面上的灰线画低了，IDEA-086 看起来“明显更强”，主要是因为这个。</b>"
        f"这本账波动小，要公平比较，得把 60/40 缩到 {r(R086, 'k', '.2f')} 倍，让两边波动一样；剩下 {N('gate/idle_share', '.0f')}% "
        f"的钱放在国库券里，是有利息的。封面漏了这份利息，{r(R086, 'years')} 年下来看着领先 {N('gate/cover_lead_drawn', '.0f')} 个对数点，"
        f"补上利息后只有 {r(R086, 'adv', '+.1f')}。研究主页已改正；IDEA-001、036、047、048 的封面有同样的错，一起改了。另外 047 和 001 的封面画的不是报告里的那次检验：047 画成了它的对照（已实现波动开关），001 画成了后来加做的债券门控；现在都改成和报告同一次。</li>"
        f"<li><b>剩下的这点领先，全靠 2008 年那一次。</b>2007-10 到 2009-03 一段给了 "
        f"{r(R086, 'periods/1/adv', '+.1f')}，其余时间合计 {r(R086, 'without_best', '+.1f')}。</li>"
        f"<li><b>它不是“跌的时候没用”，而是回场太慢。</b>SPY 的 {N('gate/n_falls')} 次一成以上下跌里，有 "
        f"{N('gate/n_down_up')} 次下跌段减仓版少亏（合计 {N('gate/down_total', '+.1f')}），但见底后重新加仓的那一段 "
        f"{N('gate/n_back_down')} 次落后（合计 {N('gate/back_total', '+.1f')}）。</li>"
        f"<li><b>其余卡按今天的看法结论不变。</b>{N('n_near')} 本有记录的账里，除 086 外都落后于自己的朴素对照："
        f"IDEA-001 是 {r(near, 'adv', '+.1f')}，几乎打平；其余都差 20 个点以上。"
        "值得再花一次检验的只有 <b>IDEA-075，收窄到只做美联储议息日（FOMC）</b>，本页没有做。"
        f"名单以外，IDEA-047 的 VIX 开关也领先（{N('outside/adv', '+.1f')}），大头是 2020 年 3 月一个月（"
        f"{N('outside/best_adv', '+.1f')}），结论同样不改，见第 4 节末尾。</li>"
        "</ol></div>"
    )


# --------------------------------------------------------------------------- 2 all cards


def all_cards() -> str:
    advice = {
        R086: ("记录的 FAIL 不变；不立新设定", "作为“慢熊保险”记下；要改结论需要再来一次一年以上的熊市且净赚"),
        TREND[0]: ("保持关闭（作收益来源）", "固定偏向为主（见 4 节）；趋势层底仓里已经在研究"),
        TREND[1]: ("同上", "同上"),
        TREND[2]: ("同上", "同上"),
        "reserve_drain_idea016": ("保持关闭", "同波动下大幅落后等权；要改需要换一个经济上不同的量"),
        "auction_cycle_ts_idea074_rs3": ("保持关闭", "变化部分为正，但换手太多，成本吃掉大半"),
        "rebalance_flow_6040_idea006": ("保持关闭", "同波动下落后最多之一"),
        "cond_sbcorr_gate_6040_bond_leg": ("保持关闭", "几乎什么都没改变"),
        "vol_spike_idea052": ("保持关闭", "同波动下大幅落后"),
        "seasonality_xs_idea056": ("保持关闭", "多空账，扣成本后跑不过现金"),
        "oil_shock_idea054": ("保持关闭", "同波动下大幅落后"),
    }
    rows = [
        [
            f"{v['card']}<br><span class='note'>{v['name']}</span>",
            old_verdict(k),
            r(k, "adv", "+.0f"),
            r(k, "without_best", "+.0f"),
            f"<b>{advice[k][0]}</b><br><span class='note'>{advice[k][1]}</span>",
        ]
        for k, v in J["runs"].items()
    ]
    rows += [
        [
            "IDEA-075<br><span class='note'>宏观公告日</span>",
            "没跑筛选（过关概率线）",
            "—",
            "—",
            "<b>可写一个只做 FOMC 日的新设定</b><br><span class='note'>见第 4 节；要不要做由主管 / 你定</span>",
        ],
        [
            "IDEA-066<br><span class='note'>熊市里动量停手</span>",
            "没跑（同上）",
            "—",
            "—",
            "<b>保持关闭</b><br><span class='note'>滞后改对后主要证据不再显著</span>",
        ],
        [
            "IDEA-061<br><span class='note'>套保者付费</span>",
            "没跑（同上）",
            "—",
            "—",
            "<b>暂缓</b><br><span class='note'>依赖 CME 结算价，条款归档前不做新东西</span>",
        ],
        [
            "IDEA-065<br><span class='note'>基差动量</span>",
            "没跑（同上）",
            "—",
            "—",
            "<b>暂缓</b><br><span class='note'>同上</span>",
        ],
    ]
    return "<h2>2　全部的卡：当时的结论，现在看到什么，建议</h2>" + table(
        1,
        "领先 = 账和朴素对照调到同样波动后的累计对数收益差（1 个对数点约等于 1%）",
        ["卡", "当时结论", "总领先", "去掉最好一段", "建议"],
        rows,
        "“总领先”为正才算比朴素做法好；“去掉最好一段”看领先是不是只靠一段行情。朴素对照：086 和 001 是不做增减的 60/40，"
        "信号账是同一批 ETF 等权（056 是多空账，对照是现金）。起点各账不同，见表 2。",
        "只有 086 总数为正，而且去掉 2007 到 2009 年那段就变成明显为负。001 几乎和对照一样；其余的账差得很远，用今天的尺子看更不该放行。",
        "left",
    )


def yardstick() -> str:
    def cell(k, key, fmt=".2f"):
        return f"{r(k, 'book/' + key, fmt)} / {r(k, 'alt/' + key, fmt)}"

    rows = [
        [
            f"{v['card']} {v['name']}",
            f"{r(k, 'start', 's')}<br>{r(k, 'end', 's')}",
            cell(k, "sharpe"),
            cell(k, "maxdd", ".1f"),
            cell(k, "calmar"),
            cell(k, "worst5", ".1f"),
            cell(k, "beta"),
            f"{r(k, 'years_up', 'd')} / {r(k, 'n_years', 'd')}",
        ]
        for k, v in J["runs"].items()
    ]
    return table(
        2,
        "同样波动下：账 / 朴素对照",
        ["账", "起 / 止", "夏普", "最大回撤 %", "Calmar", "最差 5% 月均 %", "对 SPY 的 beta", "领先的年数"],
        rows,
        "每格斜杠前是这本账，后是对照。夏普、Calmar 越高越好；回撤和最差月越接近 0 越好。每本账停在当时记录的研究时钟，"
        "所以末尾从 2025-03-25 到 2025-09-30 不等。",
        "086 全期夏普、回撤、Calmar 略好，最差月略差。三条趋势账回撤有时更小、beta 约为零，但收益差得太多；它们的用处只在"
        "“和股票不相关”上，那是组合层面的问题，不是这张表能回答的。",
        "small",
    )


# --------------------------------------------------------------------------- 3 IDEA-086


def growth_086() -> str:
    d = M.series(R086)
    frame = pd.DataFrame({"gated": d["book"], "matched": d["alt"]})
    w = pd.read_parquet(M.stages(R086) / "03_scores/weights_gated.parquet")
    w.index = pd.to_datetime(w.index)
    w = w.reindex(frame.index).ffill().fillna(0.0) * 100
    # before 2007-05 no cash ETF exists and the engine credits the bill rate to idle money: draw it as cash
    w["BIL"] += (100 - w.sum(axis=1)).clip(lower=0.0)
    specs = {
        "gated": BookSpec(
            "M-190 股票按趋势增减的 60/40",
            "60/40，股票那一份按两个价格趋势信号缩放，拿掉的部分放现金；扣记录的成本",
            BLUE,
            main=True,
            holds="SPY、IEF、SGOV/BIL",
            differs="主账",
        ),
        "matched": BookSpec(
            "M-191 同样波动的 60/40（不做增减）",
            f"同一本 60/40 乘 {J['runs'][R086]['k']:.3f}，其余放现金，让两本账波动一样",
            GREY,
            dash="dash",
            holds="SPY、IEF、现金",
            differs="不做增减",
        ),
    }
    return book_chart(
        frame,
        specs,
        holdings=w,
        holdings_book="gated",
        cash=d["rf"],
        marks=[("2007-10-09", "高点"), ("2009-03-09", "低点")],
        freq="W",
        fig_label="图 1",
        table_label="表 3",
        caption="IDEA-086：增长、回撤、持仓（可改起点）",
    ) + (
        "<p class='how'><b>怎么看：</b>把起点改到 2009-04，两条线的前后关系会反过来。2007 年以前还没有现金基金，拿掉的钱按国库券利率计息，图上画成现金。</p>"
        f"<p class='means'><b>说明什么：</b>这里的灰线把闲着的钱按国库券利率计了息，末尾是 {N('gate/growth_matched', '.2f')} 元，"
        f"蓝线是 {N('gate/growth_book', '.2f')} 元；卡片封面原来漏了利息，灰线末尾画成了 {N('gate/cover_growth_drawn', '.2f')} 元。"
        f"全期蓝线在上面的日子占 {N('gate/share_days_ahead', '.0f')}%，"
        f"但那是 2008 年拉开的距离在慢慢缩小（领先最多时 {N('gate/cum_peak', '.1f')} 个对数点，{N('gate/cum_peak_date', 's')}）。"
        f"从 2009-04 起：夏普 {r(R086, 'since_2009_04/book/sharpe', '.2f')} 对 {r(R086, 'since_2009_04/alt/sharpe', '.2f')}，"
        f"最大回撤 {r(R086, 'since_2009_04/book/maxdd')}% 对 {r(R086, 'since_2009_04/alt/maxdd')}%。</p>"
    )


def section_086() -> str:
    d = M.series(R086)
    cum = d["adv"].cumsum()
    f2 = go.Figure(
        go.Scatter(
            x=[str(i.date()) for i in cum.index],
            y=[round(v, 2) for v in cum],
            line=dict(color=BLUE),
        )
    )
    f2.update_yaxes(title_text="对数点")
    f3 = year_bars([(R086, "当年领先", BLUE)])
    g = J["gate"]
    need(g["years_above_5"] == ["2008"], "only 2008 is above +5")
    f4 = go.Figure()
    x = [f["high"][:7] for f in g["falls"]]
    f4.add_bar(
        x=x,
        y=[f["adv_down"] for f in g["falls"]],
        name="下跌段（高点到低点）",
        marker_color=GREEN,
    )
    f4.add_bar(
        x=x,
        y=[f["adv_back"] for f in g["falls"]],
        name="回场段（低点到股票仓位回到平时水平）",
        marker_color=RED,
    )
    f4.update_layout(barmode="group")
    f4.update_yaxes(title_text="对数点")
    f4.update_xaxes(type="category")

    falls = [
        [
            f"{f['high'][:7]}→{f['low'][:7]}",
            N(f"gate/falls/{i}/depth", ".1f"),
            N(f"gate/falls/{i}/book", "+.1f"),
            N(f"gate/falls/{i}/alt", "+.1f"),
            N(f"gate/falls/{i}/adv_down", "+.1f"),
            N(f"gate/falls/{i}/sessions_to_back", "d"),
            N(f"gate/falls/{i}/won_back", ".0f"),
            N(f"gate/falls/{i}/adv_back", "+.1f"),
        ]
        for i, f in enumerate(g["falls"])
    ]
    split = [
        [
            p["label"],
            N(f"runs/{R086}/periods/{i}/adv", "+.1f"),
            N(f"gate/fixed_periods/{i}/adv", "+.1f"),
            N(f"gate/timed_periods/{i}/adv", "+.1f"),
        ]
        for i, p in enumerate(J["runs"][R086]["periods"])
    ]
    split.append(
        [
            "全期",
            r(R086, "adv", "+.1f"),
            N("gate/fixed_total", "+.1f"),
            N("gate/timed_total", "+.1f"),
        ]
    )
    need(g["timed_total"] < 0 < g["fixed_total"], "the timing part is negative overall")
    need(
        [p["adv"] > 0 for p in g["timed_periods"]]
        == [False, True, False, False, False, False],
        "timing only in 2007-09",
    )
    q = "quoted/reads_086/"
    return (
        "<h2>3　IDEA-086：按趋势减股票这条规则到底做了什么</h2>"
        "<p>做法：60/40 里股票那 60% 按两个价格趋势信号缩放（趋势弱就少拿股票，最少拿零），债券那 40% 不动，拿掉的钱放现金。"
        f"下面把这本账叫“减仓版”。全期股票平均只拿到原来的 {N('gate/mean_gate', '.2f')} 倍。当时的检验问的是“60/40 最差的那些月份有没有帮忙”，"
        f"结论 {old_verdict(R086)}，记录不变。</p>"
        + "<p class='formula'>领先<sub>t</sub> = 100 × [ ln(1 + 账<sub>t</sub>) − ln(1 + 对照<sub>t</sub>) ]；"
        "对照<sub>t</sub> = k × 朴素<sub>t</sub> + (1 − k) × 现金<sub>t</sub></p>"
        "<p class='note'><b>符号说明：</b>t 是交易日；账、朴素、现金都是当天收益；k = 账的波动 ÷ 朴素对照的波动"
        f"（086 是 {r(R086, 'k', '.3f')}）。“对数点”可以跨时间直接相加。</p>"
        + growth_086()
        + "<h3>3.1　每年付了多少“保费”</h3>"
        + chart(2, "累计领先（对数点）", f2, "往上走是在赚，往下走是在付保费。", "只有 2008 年一次大的上台阶，之后整体缓慢往下。")
        + chart(
            3,
            "逐年领先",
            f3,
            "每根柱子是一年；零以上是那一年比同波动 60/40 好。",
            f"{N('runs/' + R086 + '/years_up', 'd')} / {N('runs/' + R086 + '/n_years', 'd')} 年为正，但超过 +5 的只有 2008 年；"
            f"除掉 2007-10 到 2009-03，平均每年付出 {N('gate/premium_a_year', '.2f')} 个对数点。",
        )
        + "<h3>3.2　为什么别的下跌里它赚不到钱</h3>"
        + chart(
            4,
            "每次下跌分两段看",
            f4,
            "绿柱是从高点跌到低点这段减仓版比对照多赚多少，棕柱是见底之后到股票仓位回到平时水平这段。按下跌的起始月排列。",
            f"跌的时候大多帮上忙，但价格趋势要等反弹走出来才肯加回股票，那时指数已经收复了一大截，下跌时省下的又还了回去。"
            f"下跌段合计 {N('gate/down_total', '+.1f')}，回场段 {N('gate/back_total', '+.1f')}，其余时间 {N('gate/rest_total', '+.1f')}。",
        )
        + table(
            4,
            "SPY 自 2003 年以来一成以上的下跌（日期沿用 G248）",
            [
                "高点→低点",
                "SPY %",
                "减仓版 %",
                "同波动 60/40 %",
                "下跌段领先",
                "低点后几天回场",
                "回场时 SPY 已收复 %",
                "回场段领先",
            ],
            falls,
            "“回场” = 股票仓位的缩放倍数第一次回到它的全期平均水平。“已收复”是那一天 SPY 涨回了这次跌幅的百分之几。",
            "快跌快涨（2018-02、2020、2025）和反复磨的行情（2022）都要付这个钱；只有 2007 到 2009 年那种又深又长的熊市，"
            "省下的远多于错过的。",
            "small",
        )
        + table(
            5,
            "领先拆成两部分：固定持仓的差别，和减加仓的时机（三本账都调到同样波动）",
            ["时段", "总领先", "固定部分", "时机部分"],
            split,
            f"固定部分 = 一直拿减仓版的<b>平均</b>仓位（股票 {N('gate/mean_weight_spy', '.2f')}、债券 {N('gate/mean_weight_ief', '.2f')}）"
            f"，从不增减，再缩到 {N('gate/static_k', '.2f')} 倍让波动一样，对比同波动 60/40（股票 {N('gate/matched_weight_spy', '.2f')}、"
            f"债券 {N('gate/matched_weight_ief', '.2f')}）；时机部分 = 减仓版减固定账。固定账不计成本。",
            "全期的小幅领先来自固定持仓（债券拿得比对照多），什么时候减、什么时候加合计是负的；时机只在 2007 到 2009 年那一段是正的。"
            f"换句话说，一直按平均仓位拿着、从不增减，夏普是 {N('gate/static/sharpe', '.2f')}，这条规则是 {r(R086, 'book/sharpe', '.2f')}，"
            f"60/40 是 {r(R086, 'alt/sharpe', '.2f')}。"
            "当时记录里“对静态账的时机贡献为正”看的是 60/40 最差的那些月份，和这里的全期不矛盾。",
        )
        + "<h3>3.3　这份保险我们是不是已经有了</h3>"
        f"<p>有记录的对照（条件检验的补充阅读，沿用原数）：和当时记录的底仓账（含趋势层）相比，日相关 {N(q + 'daily_corr', '.2f')}。"
        f"在 {N(q + 'months', 'd')} 个 60/40 最差月份里，底仓账调到同样波动后月均 {N(q + 'crisis_base_scaled', '+.2f')}%，"
        f"而减仓版 {N(q + 'crisis_gated', '+.2f')}%、同波动 60/40 {N(q + 'crisis_matched', '+.2f')}%（同一张记录表）。也就是说那些月份里底仓账本来就亏得少得多。</p>"
        "<h3>3.4　按今天的五个变化重看</h3><ul>"
        "<li>过关概率线作废（DX165）：与它无关，它当时是按门槛判的。</li>"
        f"<li>t 值滞后（G238）：筛选的 t 不变；它 EDA 里的一次看数从 {N(q + 'look_t', '.2f')} 改为 {N(q + 'look_t_right', '.2f')}。</li>"
        "<li>固定还是变化（G250 的问法）：总领先来自固定持仓，时机为负（表 5）。</li>"
        "<li>夏普、回撤、Calmar、尾部一起看（DX162）：全期前三项略好、尾部略差；只看 2009-04 以后，四项都更差"
        f"（Calmar {r(R086, 'since_2009_04/book/calmar', '.2f')} 对 {r(R086, 'since_2009_04/alt/calmar', '.2f')}，最差 5% 的月份平均 "
        f"{r(R086, 'since_2009_04/book/worst5', '.1f')}% 对 {r(R086, 'since_2009_04/alt/worst5', '.1f')}%）。</li>"
        "<li>成本与可持有（规则 3、DX163、DX174）：新的不交易区间和实测费率会改变换手带来的成本，杠杆 ETF 能把两本账放到同一波动但不改变夏普。要算清楚等于做一次新检验，本页不做。</li></ul>"
    )


# --------------------------------------------------------------------------- 4 other cards


def block(title: str, lines: list[str]) -> str:
    return f"<h3>{title}</h3><ul>" + "".join(f"<li>{x}</li>" for x in lines) + "</ul>"


def split_words(run: str) -> str:
    return (
        f"固定 / 变化（G250，扣成本前，年化 %）：固定偏向 {r(run, 'g250/fixed_pct', '+.2f')}，"
        f"换仓部分 {r(run, 'g250/change_pct', '+.2f')}。"
    )


def section_others() -> str:
    lag = "筛选的 t 不受滞后问题影响（G238）；过关概率线与它无关。"
    out = ["<h2>4　其余的卡</h2>"]
    out.append(
        block(
            "IDEA-037　三条趋势信号",
            [
                "当时：三条的 t 分别够或接近够，但都输给等权和按波动倒数配权。"
                + "；".join(f"{J['runs'][k]['name']} {old_verdict(k)}" for k in TREND)
                + "。",
                "现在：同波动下对等权的总领先 "
                + "、".join(r(k, "adv", "+.0f") for k in TREND)
                + " 个对数点；"
                "2007 到 2009 年那段都是正的，2009-04 到 2012 一段都大幅为负。",
                "固定偏向占了大部分（换仓部分年化 "
                + "、".join(r(k, "g250/change_pct", "+.2f") for k in TREND)
                + "）。",
                lag + " 杠杆 ETF 可以放大但不改变夏普。",
                "建议：作为收益来源保持关闭；它作趋势层（条件变量）的用处在底仓工作里继续。要改结论需要换仓部分自己能赚钱。",
            ],
        )
    )
    out.append(
        chart(
            5,
            "三条趋势账逐年领先等权",
            year_bars(
                [
                    (TREND[0], "12 个月", BLUE),
                    (TREND[1], "均线差", GREEN),
                    (TREND[2], "突破", RED),
                ]
            ),
            "三根柱子同向说明是同一件事。零以上是当年跑赢等权。",
            "危机年份赢、复苏年份输得更多；合起来为负。",
        )
    )
    cards = [
        (
            "reserve_drain_idea016",
            "IDEA-016　准备金收缩",
            6,
            "2013 到 2019 一段落后最多；固定偏向几乎没有，换仓部分为正但很小，远不够弥补不拿股债的落后。",
            "保持关闭。要改需要换一个量（不是调参数）。卡上这次筛选当时记为数据待签字。",
        ),
        (
            "auction_cycle_ts_idea074_rs3",
            "IDEA-074　国债拍卖周期",
            7,
            "换仓部分为正（这类事件信号本该如此），但成本吃掉大半，且训练期和验证期符号相反（记录里的红旗）。",
            "保持关闭。要改需要便宜得多的执行方式。它本来就在筛选规则 3 下跑的。",
        ),
        (
            "rebalance_flow_6040_idea006",
            "IDEA-006　月末再平衡资金流",
            8,
            "每个月只有几天持仓，对照（两只 ETF 天天等权）一直拿着股债，所以在上涨年份落后很多。",
            "保持关闭。这个尺子对“只在少数日子持仓”的账偏严；就算对现金比，记录的夏普也接近零或为负。",
        ),
        (
            "cond_sbcorr_gate_6040_bond_leg",
            "IDEA-001　股债正相关时撤掉债券（按 t 高于 1.3 补进来的）",
            9,
            "绝大多数时间和对照一样，逐年差别很小。",
            "保持关闭；卡上已记它只作为状态变量。",
        ),
    ]
    drain = "reserve_drain_idea016"
    lead = M.series(drain)["adv"]
    same = lead.groupby(lead.index.year).sum().abs()
    need(
        list(same.index[same < 0.02]) == [2009, 2010, 2021],
        "016 equals its comparison in 2009, 2010 and 2021 only",
    )
    means = {
        "cond_sbcorr_gate_6040_bond_leg": "很多年份几乎和对照一样，合起来略差。",
        drain: "柱子多数在零下面，没有一段能说明它值得单独持有。2009、2010、2021 年没有柱子不是缺数据："
        "那三年信号一直做多同一批 ETF，账和对照一样。",
    }
    for run, title, num, seen, say in cards:
        g250 = J["runs"][run]["g250"]
        out.append(
            block(
                title,
                [
                    f"当时：{old_verdict(run)}。",
                    f"现在：总领先 {r(run, 'adv', '+.1f')}，去掉最好一段 {r(run, 'without_best', '+.1f')}；{seen}",
                    split_words(run) if g250 else "这是条件检验，G250 没有拆它。",
                    lag if g250 else "与过关概率线、滞后问题都无关。",
                    f"建议：{say}",
                ],
            )
        )
        out.append(
            chart(
                num,
                title.split("　")[0] + " 逐年领先对照",
                year_bars([(run, "当年领先", BLUE)]),
                "每根柱子一年，零以上是当年比同波动的朴素对照好。",
                means.get(run, "柱子多数在零下面，没有一段能说明它值得单独持有。"),
                240,
            )
        )
    k = "rebalance_flow_6040_idea006"
    need(value(f"runs/{k}/book/sharpe") < 0.2, "006 is near zero against cash")
    extra = ["vol_spike_idea052", "seasonality_xs_idea056", "oil_shock_idea054"]
    out.append(
        block(
            "按原始单边 p 低于 0.25 还会多出三张（t 低于 1.3）",
            [
                f"{J['runs'][k]['card']} {J['runs'][k]['name']}：{old_verdict(k)}，同波动总领先 {r(k, 'adv', '+.0f')}。保持关闭。"
                for k in extra
            ]
            + ["卡片筛选行上印的是多重检验校正后的 p（都远高于 0.25）；按那一栏它们不算差一点。"],
        )
    )
    q = "quoted/"
    out.append(
        block(
            "IDEA-075　宏观公告日（当时没跑筛选）",
            [
                f"当时：训练年里三次看数都为正，两次够显著（全部公告日 t {N(q + 'idea_075/t_all', '.2f')}，只看 FOMC 日 t "
                f"{N(q + 'idea_075/t_fomc', '.2f')}），2015 到 2021 那次差一点（t {N(q + 'idea_075/t_2015', '.2f')}）；但算上成本过关概率是 0，所以没跑。",
                f"现在：概率线作废。记录里的数：全部公告日版本每次约 {N(q + 'idea_075/recorded_bp', '.1f')} bp，一买一卖成本 "
                f"{N(q + 'idea_075/round_trip_bp', '.1f')} bp，盖不住；只做 FOMC 日约 {N(q + 'idea_075/fomc_bp', '.1f')} bp，盖得住。"
                f"一年八次会议，满仓做、扣掉成本，大约一年 {N(q + 'idea_075/fomc_year_pct', '.1f')} 个百分点。",
                f"要留意：FOMC 这个收窄是看过三次之后挑的；公开研究说 2015 年以后这份溢价变弱了（Kurov、Wolfe、Gilbert 2021）；"
                f"{N(q + 'idea_075/month_end_share', '.1f')}% 的 FOMC 日落在月末前后，要和月末效应分开。",
                "建议：值得写一个只做 FOMC 日的新设定（一次计数试验），月末标记一起放进去作控制。如果 2015 年以后那段为零，就关掉。",
            ],
        )
    )
    out.append(
        block(
            "IDEA-066　熊市里横截面动量停手（当时没跑）",
            [
                "当时：方向和想法一致，但只有两段熊市（2002-03、2008-10），关闭时引用的是过关概率线。",
                f"现在：概率线作废，但滞后改对后，熊市月份的反转 t 从 {N(q + 'looks_066/t_bear', '.2f')} 变成 "
                f"{N(q + 'looks_066/t_bear_right', '.2f')}，其他月份从 {N(q + 'looks_066/t_other', '.2f')} 变成 "
                f"{N(q + 'looks_066/t_other_right', '.2f')}。",
                "建议：保持关闭（卡片审计 G234 曾列为可重开；这里的不同在于主要证据已不显著）。要改需要更多独立的熊市。",
            ],
        )
    )
    out.append(
        block(
            "IDEA-061 与 IDEA-065　商品套保压力、基差动量（当时没跑）",
            [
                f"当时：关闭理由里有“有效独立下注只有 {N(q + 'idea_061/bets', '.2f')} 个”（061）和“{N(q + 'idea_065/roots', 'd')} 个品种只有 "
                f"{N(q + 'idea_065/scored', 'd')} 个能打分”（065），都是用来算检出概率的。",
                "现在：按 DX165，这类理由和过关概率线一起作废。剩下的是：061 的排名大半是品种间的固定次序（换仓能贡献的少），"
                "卡上还写着缺更长、更多品种的数据；两张卡都建立在 CME 结算价上。",
                "建议：暂缓。结算价使用条款归档之前不提交任何新算的东西；之后如果做，两张合成一次，作底仓商品部分的条件变量。",
            ],
        )
    )
    out.append(ahead_block())
    return "".join(out)


def ahead_block() -> str:
    """IDEA-047's VIX gate: far from the line, so not on the list, but its curve is ahead."""
    o, v = "outside/", J["outside"]
    need(v["best_month"] == "2020-03", "047: March 2020 is the month that paid most")
    need(
        list(v["out"]) == ["2008-10", "2008-11", "2019-01", "2020-03", "2020-04"],
        "047: the five months in cash",
    )
    need(abs(v["other_out"]) < 0.5, "047: the other four exits cancel out")
    need(v["next_lead"] < 4, "047: no other fail outside the list leads by 4 points")
    days = v["alarm_days"] / v["alarms"]
    need(5.5 < days < 6.5, "047: an alarm lasts six sessions on average")
    return block(
        "IDEA-047　VIX 曲线倒挂时股票清仓（离线很远，不在名单里；列出来是因为它的图也领先）",
        [
            f"当时：没过（t {N(o + 't', '.2f')}，单边 p {N(o + 'p_one_sided', '.2f')}）。规则是 VIX 比三个月 VIX 高出一成以上，"
            "就把五只股票 ETF 全部换成国库券。",
            f"现在：同波动总领先 {N(o + 'adv', '+.1f')}，夏普 {N(o + 'book/sharpe', '.2f')} 对 {N(o + 'alt/sharpe', '.2f')}，"
            f"最大回撤 {N(o + 'book/maxdd', '.1f')}% 对 {N(o + 'alt/maxdd', '.1f')}%。名单外的 {N(o + 'n_rest')} 本账里，"
            f"只有它明显领先（第二名 {N(o + 'next_lead', '+.1f')}，是它自己的对照）。",
            f"领先从哪来：这本账只在月末看一次警报，{N(o + 'month_ends')} 个月末里离场 {N(o + 'n_out')} 次。2020 年 3 月一个月给了 "
            f"{N(o + 'best_adv', '+.1f')}；另外四次（2008 年 10 月、11 月，2019 年 1 月，2020 年 4 月）合计 "
            f"{N(o + 'other_out', '+.1f')}，互相抵消；其余月份 {N(o + 'months_in', '+.1f')}，是同样波动下平时多拿了一点股票。",
            f"要留意：警报响过 {N(o + 'alarms')} 次、共 {N(o + 'alarm_days')} 个交易日，平均六天就过去，月末看一次大多看不到，"
            "所以这次检验没有真正回答卡片的问题（G123 和 IDEA-089 的卡片已记下这一点）。每天看警报的做法后来只在四只债券基金上看过"
            "（IDEA-089，探索，已关）：2020 年 3 月有效，其余 33 次警报平均每次亏 0.32%。股票上还没有每天看的正式检验。",
            "建议：结论不改，也不重跑。1.10 这条线来自一份样本重叠的研究（检验前就写在设定里），再用同样的年份检验一遍学不到新东西。",
        ],
    )


def follows() -> str:
    return (
        "<h2>5　接下来可以想什么（都没有检验）</h2><ol>"
        "<li><b>任何“跌了就减仓”的规则，都应当把下跌段和回场段分开报告。</b>本页 086 是：下跌段赢、回场段输更多。"
        "G248 没有找到当天能看出见底的信号，所以靠改回场去救它，目前没有依据。</li>"
        "<li><b>只做 FOMC 日的公告溢价</b>是清单里唯一一个因为规则变了而值得重新花一次试验的想法。</li>"
        "<li><b>几天就过去的警报，不能用月末才看一次的账去检验。</b>IDEA-047 就是这样；以后写条件检验，先对一下信号多久变一次、账多久看一次。</li></ol>"
    )


def data_limits() -> str:
    return (
        "<h2>6　数据与局限</h2><ul>"
        f"<li>只读已记录的运行（共 {N('n_runs')} 个，其中 {N('n_pass')} 个 PASS）：每日收益、权重、检验文件。没有新筛选、新设定、计数看数，没有改任何卡或结论。</li>"
        "<li>“差一点” = 没过且 t 高于 1.3 或单边 p 低于 0.25。IDEA-050 和 053 用的是 CME 结算价，条款归档前不写它们新算的数。</li>"
        "<li>把记录好的账按日历切段是描述，不是检验；086 的好年份只有一个，任何关于“慢熊保险”的说法样本量都是一次。</li>"
        "<li>信号账的朴素对照是记录里的等权基准（扣成本，现金之上的超额收益加回现金）。研究主页卡片封面的灰线用的是另一个文件"
        "（只在信号有打分的日子持有），对 006 和 074 这类稀疏信号两者差得很远；封面下的说明已写清楚。</li>"
        "<li>SPY 下跌日期沿用 G248。第 3.3 节和第 4 节后半的数是抄记录里的原数，没有重算。</li></ul>"
    )


CSS = """
body{font-family:-apple-system,"PingFang SC",sans-serif;color:#1f2328;max-width:1100px;margin:0 auto;padding:16px;line-height:1.7}
h1{font-size:22px}h2{font-size:17px;margin-top:34px;border-bottom:1px solid #d0d7de;padding-bottom:4px}h3{font-size:15px}
.box{background:#f6f8fa;border:1px solid #d0d7de;border-radius:8px;padding:10px 16px}
.note,.how{color:#57606a;font-size:13px}.means{font-size:14px}.cap{font-weight:600;margin:18px 0 6px}
.formula{text-align:center;background:#f6f8fa;padding:6px;border-radius:6px}
.wide{overflow-x:auto}table{border-collapse:collapse;font-size:12.5px;width:100%}
th,td{border:1px solid #d8dee4;padding:3px 7px;text-align:left;vertical-align:top;white-space:nowrap}
th{background:#f6f8fa;white-space:normal;min-width:44px}table.left td:last-child{white-space:normal;min-width:260px}table.small{font-size:11.5px}
"""


def main() -> None:
    body = (
        "<h1>差一点没过的卡，按今天的看法再看一遍</h1>"
        "<p class='note'>2026-12-22 做。只用已记录的运行结果。应你 12-22 凌晨的要求：IDEA-086 的曲线看着比基准好。</p>"
        "<h2>1　答案</h2>"
        + answer()
        + all_cards()
        + yardstick()
        + section_086()
        + section_others()
        + follows()
        + data_limits()
    )
    html = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>差一点没过的卡：复核</title><style>{CSS}</style>{plotly_script()}</head><body>{body}</body></html>"
    )
    OUT.write_text(html.rstrip("\n") + "\n")
    COPY.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(OUT, COPY)
    print(OUT, len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
