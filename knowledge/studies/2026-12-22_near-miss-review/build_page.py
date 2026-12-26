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
from knowledge.shared.table_fold import fold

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
    fig.update_yaxes(title_text="多赚（%）")
    return fig


def r(run: str, key: str, fmt: str = ".1f") -> str:
    return N(f"runs/{run}/{key}", fmt)


def old_verdict(run: str) -> str:
    need(value(f"runs/{run}/verdict") == "FAIL", f"{run} did not pass")
    return f"没过（碰巧的机会约 {r(run, 'p_one_sided', '.0%')}）"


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
    return f"""<div class='box'><ol>
<li><b>先更正我们自己的错：IDEA-086 看起来“明显更强”，主要是因为我们把对照画低了。</b>这个做法波动小，要公平比较，就得把 60/40 缩到 {r(R086, 'k', '.2f')} 倍，剩下 {N('gate/idle_share', '.0f')}% 的钱放国库券，有利息。封面漏了这份利息，{r(R086, 'years', '.1f')} 年下来看着多赚约 {N('gate/cover_lead_drawn', '.0f')}%；补上以后只多赚约 {r(R086, 'adv', '.1f')}%。封面已经改正，IDEA-001、036、047、048 有同样的错，一起改了；047 和 001 的封面还画成了别的检验，也改了。</li>
<li><b>剩下的这一点，全靠 2008 年那一次。</b>2007-10 到 2009-03 是 {r(R086, 'periods/1/adv', '+.1f')}%，其余时间合起来 {r(R086, 'without_best', '+.1f')}%。</li>
<li><b>跌的时候有用，回来得太慢。</b>SPY {N('gate/n_falls', 'd')} 次跌一成以上，有 {N('gate/n_down_up', 'd')} 次它亏得少（合起来 {N('gate/down_total', '+.1f')}%）；但见底以后重新买回股票的那一段，{N('gate/n_back_down', 'd')} 次落后（合起来 {N('gate/back_total', '+.1f')}%）。</li>
<li><b>其他的卡，没有一张判错。</b>{N('n_near', 'd')} 本有记录的账里，除了 086 都落后于自己的简单对照：IDEA-001 是 {N('runs/cond_sbcorr_gate_6040_bond_leg/adv', '+.1f')}%，几乎打平；其余都差 20% 以上。当时想再试一次的只有 <b>IDEA-075，只做美联储议息日</b>。但这个做法是看过三次之后才挑出来的，你 2026-12-22 定了不跑，维持关闭。名单以外，IDEA-047 也多赚（{N('outside/adv', '+.1f')}%），但大头是 2020 年 3 月一个月（{N('outside/best_adv', '+.1f')}%），结论不改，见第 4 节末尾。</li>
</ol></div>
<p class='note'>“多赚约百分之几”怎么算：先把两边调到同样的波动，再比最后的钱，按对数算，所以不同时段可以直接相加。数小的时候就是百分之几；数大的时候不是，比如 −95 是说最后的钱只有对照的四成左右。</p>"""


# --------------------------------------------------------------------------- 2 all cards


def all_cards() -> str:
    advice = {
        R086: ("维持没过，不再试", "它像一份只在长熊市里赔付的保险；要改结论，得再来一次一年以上的熊市，而且净赚"),
        "tsmom_12_1_track_a": ("维持没过", "赚的钱主要来自一直拿着股票和债券，不是会挑时候；趋势在底仓里另有研究"),
        "ewmac_multi_track_a": ("同上", "同上"),
        "breakout_multi_track_a": ("同上", "同上"),
        "reserve_drain_idea016": ("维持没过", "冒一样大的险，比平均买一篮子差很多；除非换一个道理不同的信号，否则不用再试"),
        "auction_cycle_ts_idea074_rs3": ("维持没过", "挑时候能赚一点，但换手太多，成本吃掉大半"),
        "rebalance_flow_6040_idea006": ("维持没过", "落后最多的几张之一"),
        "cond_sbcorr_gate_6040_bond_leg": ("维持没过", "几乎什么都没改变"),
        "vol_spike_idea052": ("维持没过", "冒一样大的险，落后很多"),
        "seasonality_xs_idea056": ("维持没过", "扣掉成本，跑不过现金"),
        "oil_shock_idea054": ("维持没过", "冒一样大的险，落后很多"),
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
            "当时没跑（被旧规矩拦下，那条规矩后来作废了）",
            "—",
            "—",
            "<b>维持关闭</b><br><span class='note'>只做美联储议息日也不跑，你 2026-12-22 定的，见第 4 节</span>",
        ],
        [
            "IDEA-066<br><span class='note'>熊市里动量停手</span>",
            "当时没跑（同上）",
            "—",
            "—",
            "<b>维持关闭</b><br><span class='note'>把重叠的月份算对以后，主要的证据看不清了</span>",
        ],
        [
            "IDEA-061<br><span class='note'>套保的人付钱</span>",
            "当时没跑（同上）",
            "—",
            "—",
            "<b>先放着</b><br><span class='note'>要用交易所的结算价，使用条款没弄清以前不做新东西</span>",
        ],
        [
            "IDEA-065<br><span class='note'>基差动量</span>",
            "当时没跑（同上）",
            "—",
            "—",
            "<b>先放着</b><br><span class='note'>同上</span>",
        ],
    ]
    return "<h2>2　每张卡：当时怎么说，现在怎么看</h2>" + table(
        1,
        "每张卡和它的简单对照比，冒一样大的险，多赚多少",
        ["卡", "当时", "一共多赚（%）", "去掉最好一段（%）", "建议"],
        rows,
        "“一共多赚”为正，才算比简单做法好；“去掉最好一段”看是不是只靠一段行情。简单对照：086 和 001 是不增不减的 60/40，其他是平均买同一批基金（056 有买有卖，对照是现金）。碰巧的机会要低于 5% 才可能过；有几张低于 5% 还是没过，原因在第 4 节。",
        "只有 086 是正的，去掉 2007 到 2009 年那段就明显为负。001 几乎和对照一样；其余差得很远。",
        "left",
    )


def yardstick() -> str:
    def cell(k, key, fmt=".2f"):
        return f"{r(k, 'book/' + key, fmt)} / {r(k, 'alt/' + key, fmt)}"

    rows, more = [], []
    for k, v in J["runs"].items():
        name = f"{v['card']}<br><span class='note'>{v['name']}</span>"
        rows.append(
            [
                name,
                r(k, "book/sharpe", ".2f"),
                r(k, "alt/sharpe", ".2f"),
                r(k, "book/maxdd", ".1f"),
                r(k, "alt/maxdd", ".1f"),
                f"{r(k, 'years_up', 'd')} / {r(k, 'n_years', 'd')}",
            ]
        )
        more.append(
            [
                name,
                f"{r(k, 'start', 's')}<br>{r(k, 'end', 's')}",
                cell(k, "calmar"),
                cell(k, "worst5", ".1f"),
                cell(k, "beta"),
            ]
        )
    head = ["卡", "从 / 到", "每年收益 ÷ 最大回撤（卡玛）", "最差 5% 的月份平均 %", "跟着 SPY 走的程度（贝塔）"]
    rest = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in x) + "</tr>" for x in more)
    rest = (
        "<div class='wide'><table class='small'><thead><tr>"
        + "".join(f"<th>{x}</th>" for x in head)
        + f"</tr></thead><tbody>{rest}</tbody></table></div>"
    )
    return table(
        2,
        "冒一样大的险，两边比三样东西",
        ["卡", "夏普", "对照的夏普", "最大回撤 %", "对照的最大回撤 %", "赢了几年 / 共几年"],
        rows,
        "每一行里，卡和它的简单对照调到了同样波动；不同行是不同的东西，行与行之间不比高低。夏普是每冒一份险赚多少，越高越好；最大回撤是从高点最多跌了多少，越接近 0 越好。每行停在当时记录的那一天，末尾从 2025-03-25 到 2025-09-30 不等。",
        "086 的夏普和回撤都略好。三条趋势做法回撤有时更小，但赚得少太多。",
        "small",
    ) + fold(rest, "点开看另外三样（斜杠前是这个做法，后是对照）")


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
        "<p class='how'><b>怎么看：</b>把起点改到 2009-04，两条线的前后关系会反过来。2007 年以前还没有现金基金，拿掉的钱按国库券利率计息。</p>"
        f"""<p class='means'><b>说明什么：</b>1 元变成 {N('gate/growth_book', '.2f')} 元，对照变成 {N('gate/growth_matched', '.2f')} 元（封面原来漏了利息，对照只画到 {N('gate/cover_growth_drawn', '.2f')} 元）。减仓版有 {N('gate/share_days_ahead', '.0f')}% 的日子在上面，但那是 2008 年拉开的距离在慢慢缩小：最多时多赚约 {N('gate/cum_peak', '.1f')}%（{N('gate/cum_peak_date', 's')}）。从 2009-04 起反而更差：夏普 {r(R086, 'since_2009_04/book/sharpe', '.2f')} 对 {r(R086, 'since_2009_04/alt/sharpe', '.2f')}，最大回撤 {r(R086, 'since_2009_04/book/maxdd', '.1f')}% 对 {r(R086, 'since_2009_04/alt/maxdd', '.1f')}%。</p>"""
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
    f2.update_yaxes(title_text="多赚（%）")
    f3 = year_bars([(R086, "当年多赚", BLUE)])
    g = J["gate"]
    need(g["years_above_5"] == ["2008"], "only 2008 is above +5")
    f4 = go.Figure()
    x = [f["high"][:7] for f in g["falls"]]
    f4.add_bar(
        x=x,
        y=[f["adv_down"] for f in g["falls"]],
        name="跌的时候（高点到低点）",
        marker_color=GREEN,
    )
    f4.add_bar(
        x=x,
        y=[f["adv_back"] for f in g["falls"]],
        name="买回之前（低点到股票回到平时的数量）",
        marker_color=RED,
    )
    f4.update_layout(barmode="group")
    f4.update_yaxes(title_text="多赚（%）")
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
    return (
        f"""<h2>3　IDEA-086：趋势弱就少拿股票，到底帮了什么</h2>
<p>做法：60/40 里股票那 60%，趋势弱就少拿，最少拿零；债券那 40% 不动，拿掉的钱放现金。下面叫“减仓版”。平均下来，股票只拿到原来的 {N('gate/mean_gate', '.2f')} 倍。当时问的是“60/40 最差的那些月份有没有帮上忙”，结论没过（碰巧的机会约 {r(R086, 'p_one_sided', '.0%')}，要求低于 5%），记录不变。</p>
<details><summary>点开看公式</summary><p class='formula'>多赚<sub>t</sub> = 100 × [ ln(1 + 账<sub>t</sub>) − ln(1 + 对照<sub>t</sub>) ]；对照<sub>t</sub> = k × 60/40<sub>t</sub> + (1 − k) × 现金<sub>t</sub></p>
<p class='note'>t 是交易日，都是当天收益；k = 减仓版的波动 ÷ 60/40 的波动，这里是 {r(R086, 'k', '.3f')}。</p></details>"""
        + growth_086()
        + "<h3>3.1　平时每年付了多少“保费”</h3>"
        + chart(2, "一天天累计，多赚多少（%）", f2, "往上走是在赚，往下走是在付保费。", "只有 2008 年往上跳了一大步，之后慢慢往下。")
        + chart(
            3,
            "每一年多赚多少",
            f3,
            "每根柱子是一年；零以上是那一年比同样波动的 60/40 好。",
            f"{N('runs/' + R086 + '/years_up', 'd')} / {N('runs/' + R086 + '/n_years', 'd')} 年为正，但多赚超过 5% 的只有 2008 年；"
            f"除掉 2007-10 到 2009-03，平均每年付出约 {N('gate/premium_a_year', '.2f')}%。",
        )
        + "<h3>3.2　为什么别的下跌里它赚不到钱</h3>"
        + chart(
            4,
            "每次下跌分两段看",
            f4,
            "绿柱是从高点跌到低点，棕柱是见底以后到股票买回平时的数量。都是减仓版比对照多赚多少。",
            f"跌的时候大多帮上忙。但要等反弹走出来才肯买回股票，那时已经涨回一大截，省下的又还了回去。"
            f"下跌段合起来 {N('gate/down_total', '+.1f')}%，回来的那段 {N('gate/back_total', '+.1f')}%，其余时间 {N('gate/rest_total', '+.1f')}%。",
        )
        + table(
            4,
            "2003 年以来 SPY 每次跌一成以上，减仓版怎么样",
            [
                "高点→低点",
                "SPY %",
                "减仓版 %",
                "同样波动的 60/40 %",
                "跌的时候多赚 %",
                "见底后几天买回",
                "买回时 SPY 已涨回 %",
                "买回之前多赚 %",
            ],
            falls,
            "“买回”是股票第一次回到平时的数量。“已涨回”是那一天 SPY 涨回了这次跌幅的百分之几。",
            "跌得快涨得也快（2018-02、2020、2025），或者来回磨（2022），都不划算；只有 2007 到 2009 年那种又深又长的熊市，省下的远多于错过的。",
            "small",
        )
        + table(
            5,
            "多赚的部分从哪来：一直拿着的，还是会挑时候",
            ["时段", "一共多赚 %", "一直拿着的部分 %", "挑时候的部分 %"],
            split,
            f"“一直拿着”是按减仓版的<b>平均</b>数量拿，从不增减（股票 {N('gate/mean_weight_spy', '.2f')}、债券 {N('gate/mean_weight_ief', '.2f')}）"
            f"，缩到 {N('gate/static_k', '.2f')} 倍让波动一样，再和同样波动的 60/40（股票 {N('gate/matched_weight_spy', '.2f')}、"
            f"债券 {N('gate/matched_weight_ief', '.2f')}）比；剩下的就是挑时候的部分。",
            "多赚的那一点来自债券拿得比对照多。什么时候减、什么时候加，合起来是亏的，只有 2007 到 2009 年那一段是赚的。"
            f"一直按平均数量拿着、从不增减，夏普是 {N('gate/static/sharpe', '.2f')}，这条规则是 {r(R086, 'book/sharpe', '.2f')}，"
            f"60/40 是 {r(R086, 'alt/sharpe', '.2f')}。",
        )
        + f"""<h3>3.3　这份保险，底仓是不是已经有了</h3>
<p>大半有了。在 60/40 最差的 {N('quoted/reads_086/months', 'd')} 个月里，都调到同样波动，底仓平均每月 {N('quoted/reads_086/crisis_base_scaled', '+.2f')}%，减仓版 {N('quoted/reads_086/crisis_gated', '+.2f')}%，60/40 {N('quoted/reads_086/crisis_matched', '+.2f')}%：底仓本来就亏得少得多。</p>
<h3>3.4　用今天的眼光重看，有没有不一样</h3>
<p>没有。全期的夏普、最大回撤都略好，最差的月份略差；但只看 2009-04 以后，样样都更差（每年收益 ÷ 最大回撤 {r(R086, 'since_2009_04/book/calmar', '.2f')} 对 {r(R086, 'since_2009_04/alt/calmar', '.2f')}，最差 5% 的月份平均 {r(R086, 'since_2009_04/book/worst5', '.1f')}% 对 {r(R086, 'since_2009_04/alt/worst5', '.1f')}%）。后来作废的那条旧规矩和它无关。换成现在的成本算法要重新做一次检验，这里没有做。</p>"""
    )


# --------------------------------------------------------------------------- 4 other cards


def block(title: str, lines: list[str]) -> str:
    return f"<h3>{title}</h3><ul>" + "".join(f"<li>{x}</li>" for x in lines) + "</ul>"


def split_words(run: str) -> str:
    return (
        f"一直拿着的部分一年 {r(run, 'g250/fixed_pct', '+.2f')}%，"
        f"换仓的部分 {r(run, 'g250/change_pct', '+.2f')}%（扣成本前）。"
    )


def section_others() -> str:
    out = ["<h2>4　其余的卡</h2>"]
    out.append(
        block(
            "IDEA-037　三种追趋势的做法",
            [
                f"""当时：都没过。碰巧的机会分别约 {N('runs/tsmom_12_1_track_a/p_one_sided', '.0%')}、{N('runs/ewmac_multi_track_a/p_one_sided', '.0%')}、{N('runs/breakout_multi_track_a/p_one_sided', '.0%')}，但都没胜过平均买一篮子。""",
                f"""现在：冒一样大的险，三种做法比平均买一篮子分别 {N('runs/tsmom_12_1_track_a/adv', '+.0f')}%、{N('runs/ewmac_multi_track_a/adv', '+.0f')}%、{N('runs/breakout_multi_track_a/adv', '+.0f')}%。2007 到 2009 年赢，2009-04 到 2012 年输很多。""",
                f"""赚的钱主要来自一直拿着股票和债券，不是会挑时候：换仓的部分一年只有 {N('runs/tsmom_12_1_track_a/g250/change_pct', '+.2f')}%、{N('runs/ewmac_multi_track_a/g250/change_pct', '+.2f')}%、{N('runs/breakout_multi_track_a/g250/change_pct', '+.2f')}%。""",
                """建议：维持没过。趋势在底仓里的用处另外研究。""",
            ],
        )
    )
    out.append(
        chart(
            5,
            "三种追趋势的做法，每年比平均买一篮子多赚多少",
            year_bars(
                [
                    (TREND[0], "12 个月", BLUE),
                    (TREND[1], "均线差", GREEN),
                    (TREND[2], "突破", RED),
                ]
            ),
            "零以上是那一年比平均买一篮子好。三根柱子同向，说明其实是同一件事。",
            "危机的年份赢，恢复的年份输得更多，合起来是亏的。",
        )
    )
    cards = [
        (
            "reserve_drain_idea016",
            "IDEA-016　准备金收缩",
            6,
            "2013 到 2019 年落后最多。",
            "维持没过。除非换一个道理不同的信号，否则不用再试。",
        ),
        (
            "auction_cycle_ts_idea074_rs3",
            "IDEA-074　国债拍卖前后",
            7,
            "挑时候确实能赚一点，但成本吃掉大半，而且前后两段方向相反。",
            "维持没过。除非交易便宜得多。",
        ),
        (
            "rebalance_flow_6040_idea006",
            "IDEA-006　月末调仓带来的买卖",
            8,
            "它每个月只有几天持仓，对照天天拿着股债，所以上涨的年份落后很多。",
            "维持没过。这样比对它偏严，但就算和现金比，夏普也接近零。",
        ),
        (
            "cond_sbcorr_gate_6040_bond_leg",
            "IDEA-001　股债一起跌时撤掉债券",
            9,
            "绝大多数时间和对照一样。",
            "维持没过，只当作看市场状态的一个指标。",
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
        drain: "多数年份比对照差，没有一段说明它值得单独拿着。2009、2010、2021 年没有柱子，是因为那三年它买的和对照一模一样。",
    }
    for run, title, num, seen, say in cards:
        g250 = J["runs"][run]["g250"]
        out.append(
            block(
                title,
                [
                    f"当时：{old_verdict(run)}。",
                    f"现在：一共 {r(run, 'adv', '+.1f')}%，去掉最好一段 {r(run, 'without_best', '+.1f')}%。{seen}",
                    *([split_words(run)] if g250 else []),
                    f"建议：{say}",
                ],
            )
        )
        out.append(
            chart(
                num,
                title.split("　")[0] + "，每一年比对照多赚多少",
                year_bars([(run, "当年多赚", BLUE)]),
                "零以上是那一年比同样波动的简单对照好。",
                means.get(run, "多数年份比对照差，没有一段说明它值得单独拿着。"),
                240,
            )
        )
    k = "rebalance_flow_6040_idea006"
    need(value(f"runs/{k}/book/sharpe") < 0.2, "006 is near zero against cash")
    extra = ["vol_spike_idea052", "seasonality_xs_idea056", "oil_shock_idea054"]
    out.append(
        block(
            "离达标更远的三张（碰巧的机会 10% 到 25%）",
            [
                f"{J['runs'][k]['card']} {J['runs'][k]['name']}：{old_verdict(k)}，一共 {r(k, 'adv', '+.0f')}%。维持没过。"
                for k in extra
            ],
        )
    )
    out.append(
        block(
            "IDEA-075　宏观数据公布的日子（当时没跑，被旧规矩拦下）",
            [
                f"""当时：到 2021 年的数据里看了三次，都是赚的。全部公布日 t {N('quoted/idea_075/t_all', '.2f')}，只看美联储议息日 t {N('quoted/idea_075/t_fomc', '.2f')}，2 以上才算看得清；2015 到 2021 年那次差一点（t {N('quoted/idea_075/t_2015', '.2f')}）。""",
                f"""现在：全部公布日每次约赚 {N('quoted/idea_075/recorded_bp', '.1f')} 个基点（万分之一），一买一卖要 {N('quoted/idea_075/round_trip_bp', '.1f')} 个（中位数的股票基金、小额买卖），不够付成本；只拿一只大的标普基金、每笔 1 万美元以上，来回约 4 个，所以光凭成本不能定。只做议息日约 {N('quoted/idea_075/fomc_bp', '.1f')} 个，够付。一年八次，扣掉成本，全仓做大约一年 {N('quoted/idea_075/fomc_year_pct', '.1f')} 个百分点。""",
                f"""要小心：只做议息日，是看过三次以后才挑的。有公开研究说 2015 年以后就变弱了（Kurov、Wolfe、Gilbert 2021）。{N('quoted/idea_075/month_end_share', '.1f')}% 的议息日落在月末前后，要和月末的效应分开。""",
                """结论：维持关闭。只做议息日这个版本也不跑，你 2026-12-22 定的。""",
            ],
        )
    )
    out.append(
        block(
            "IDEA-066　熊市里动量停手（当时没跑）",
            [
                """当时：方向和想法一致，但只有两段熊市（2002-03、2008-10）。""",
                f"""现在：把重叠的月份算对以后，熊市月份的 t 从 {N('quoted/looks_066/t_bear', '.2f')} 变成 {N('quoted/looks_066/t_bear_right', '.2f')}，其他月份从 {N('quoted/looks_066/t_other', '.2f')} 变成 {N('quoted/looks_066/t_other_right', '.2f')}，都看不清了。""",
                """建议：维持关闭，等有更多独立的熊市再说。""",
            ],
        )
    )
    out.append(
        block(
            "IDEA-061 和 IDEA-065　商品里套保的人付钱、基差动量（当时没跑）",
            [
                """当时：关闭的理由里，有一条是能独立下注的机会太少。这条旧规矩后来作废了。""",
                """现在：剩下的问题还在。061 的排名大半是固定的，换仓能赚的少；商品种类和年份也不够。两张都要用交易所的结算价。""",
                """建议：先放着。使用条款弄清以后如果要做，两张合成一次，看能不能帮底仓的商品部分挑时候。""",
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
        "IDEA-047　恐慌指数短期比长期高时，股票清仓（离达标很远，列出来是因为它的图也多赚）",
        [
            f"""当时：没过（碰巧的机会约 {N(o + 'p_one_sided', '.0%')}）。规则是短期的恐慌指数比三个月的高出一成以上，就把五只股票基金全换成国库券。""",
            f"""现在：冒一样大的险，一共多赚约 {N(o + 'adv', '.1f')}%，夏普 {N(o + 'book/sharpe', '.2f')} 对 {N(o + 'alt/sharpe', '.2f')}，最大回撤 {N(o + 'book/maxdd', '.1f')}% 对 {N(o + 'alt/maxdd', '.1f')}%。名单外的 {N(o + 'n_rest', 'd')} 本账里，只有它明显更好。""",
            f"""钱从哪来：它只在月末看一次警报，{N(o + 'month_ends', 'd')} 个月末里清仓 {N(o + 'n_out', 'd')} 次。2020 年 3 月一个月 {N(o + 'best_adv', '+.1f')}%；另外四次互相抵消（合起来 {N(o + 'other_out', '+.1f')}%）；其余月份 {N(o + 'months_in', '+.1f')}%，是因为平时多拿了一点股票。""",
            f"""要小心：警报响过 {N(o + 'alarms', 'd')} 次、共 {N(o + 'alarm_days', 'd')} 个交易日，平均六天就过去，月末看一次大多看不到，所以这次检验其实没有回答卡片的问题。每天看警报，后来只在四只债券基金上试过（IDEA-089，已关闭）：2020 年 3 月有用，其余 33 次平均每次亏 0.32%。""",
            """建议：结论不改，也不重跑。用同样的年份再检验一遍，学不到新东西。""",
        ],
    )


def follows() -> str:
    return """<h2>5　从这次复核学到什么（都没有检验）</h2><ol>
<li><b>“跌了就减仓”的规则，要把跌的那段和买回的那段分开看。</b>086 就是跌的时候赢，买回的时候输得更多。我们也没找到当天就能看出见底的信号。</li>
<li><b>几天就过去的警报，不能用月末才看一次的做法去检验。</b>IDEA-047 就是这样。</li></ol>"""


def data_limits() -> str:
    return f"""<h2>6　出处</h2>
<details><summary>数据和局限（给研究员看）</summary><ul>
<li>只读已经记录的结果（共 {N('n_runs', 'd')} 个，其中 {N('n_pass', 'd')} 个达标）。没有新的检验，没有改任何卡的结论。</li>
<li>“差一点”是指没过，而且 t 高于 1.3 或碰巧的机会低于 25%。IDEA-050 和 053 用的是交易所结算价，不写新算的数。</li>
<li>086 的好年份只有一个，“慢熊保险”的说法只有一个例子。</li>
<li>简单对照是当时记录的“平均买一篮子”，扣了成本。研究主页封面上的灰线用的是另一种（只在有信号的日子拿着），对 006 和 074 差得很远，封面下面写清楚了。</li>
<li>第 3.3 节和第 4 节后半的数是抄记录里的，没有重算。</li></ul></details>"""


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
        "<h1>没过的卡里有没有判错的？没有；IDEA-086 看着强，是因为我们把对照画低了</h1>"
        "<p class='note'>起因：IDEA-086 的曲线看起来比 60/40 好，所以把没过的卡都重看了一遍。2026-12-22 · 只用已经记录的结果。</p>"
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
        f"<title>没过的卡里有没有判错的（复核）</title><style>{CSS}</style>{plotly_script()}</head><body>{body}</body></html>"
    )
    OUT.write_text(html.rstrip("\n") + "\n")
    COPY.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(OUT, COPY)
    print(OUT, len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
