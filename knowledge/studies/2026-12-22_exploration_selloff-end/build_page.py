"""Build the G248 page from data/results.json. It draws the VIX day by day, so the page stays on this Mac.

Every number is written by ``N(path)``, which tags it with its place in results.json; ``check_page.py`` reads it back.
Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_selloff-end/build_page.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script  # noqa: E402
from knowledge.shared.table_fold import short  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import selloff_end as S  # noqa: E402

DATA = HERE / "data"
NAME = "2026-12-22_抛售何时结束_数据探索.html"
OUT = DATA / NAME
COPY = Path.home() / "PA Investment" / "研究报告" / NAME
J = json.loads((DATA / "results.json").read_text())
FALLS = J["falls"]
INK = "#1f2328"
SIGN = {
    **S.SIGNS,
    "vix": "恐慌指数过顶",
    "term": "一个月的恐慌指数跌回到三个月的下面",
}
MARK = {
    "vix": ("circle", "#2a78d6"),
    "term": ("diamond", "#4a3aa7"),
    "rv": ("square", "#eb6834"),
    "sector": ("triangle-up", "#008300"),
    "volume": ("x", "#8c959f"),
    "spread": ("triangle-down", "#bf8700"),
    "cut": ("star", "#cf222e"),
    "facility": ("hexagon", "#e87ba4"),
    "insider": ("cross", "#1baf7a"),
}


def value(path: str):
    x = J
    for k in path.split("/"):
        x = x[int(k)] if isinstance(x, list) else x[k]
    return x


def N(path: str, fmt: str = "d") -> str:
    """A number (or date) of results.json, tagged with where it came from."""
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
    b = "".join(
        "<tr>"
        + "".join(c if c.startswith("<td") else f"<td>{c}</td>" for c in r)
        + "</tr>"
        for r in rows
    )
    return (
        f"<p class='cap'>表 {num}　{title}</p><div class='wide'><table class='{klass}'><thead><tr>{h}</tr></thead>"
        f"<tbody>{b}</tbody></table></div><p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def fig_html(fig, height) -> str:
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        height=height,
        hovermode="closest",
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    return fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"displaylogo": False, "responsive": True},
    )


def chart(num, title, body, how, means) -> str:
    return (
        f"<p class='cap'>图 {num}　{title}</p>{body}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def folded(html: str) -> str:
    """A whole table with its notes, closed until it is asked for."""
    return f"<details><summary>点开看全表</summary>{html}</details>"


def label(i: int) -> str:
    f = FALLS[i]
    return f"{f['high'][:7]} 起（低点 {f['low'][:7]}）"


# ------------------------------------------------------------------------------------------------------------ parts
def head_box() -> str:
    s, p = J["summary"]["signs"], J["summary"]["pairs"]
    need(
        s["vix"]["early_falls"] >= 10 and s["rv"]["early_falls"] >= 10,
        "past-peak signs fire early",
    )
    need(
        p["sector"]["true"][0] == p["sector"]["true"][1]
        and p["sector"]["false"][0] == 0,
        "sector divergence",
    )
    need(
        s["cut"]["within10"] == 0 and s["rv"]["within10"] == 0,
        "cut and rv never right after the low",
    )
    P = "summary/signs/"
    return f"""<div class='box'><b>先看这里</b><ol><li><b>没有一个标志能在当天分出真底和假底。</b>真底是这次大跌的最低点；假底是看着像底、反弹过一成、后来又跌到更低。最常用的一类是“过顶”：恐慌指数（VIX）、每天的波动或成交额，从最高点回落了三分之一。它们多半响得太早：{N(P + 'vix/falls')} 次大跌里，恐慌指数过顶有 {N(P + 'vix/early_falls')} 次在见底以前就响了，一共响错 {N(P + 'vix/early_firings')} 回。</li><li><b>有一处差别值得留意：到真底时，还在创新低的行业变少了。</b>有过假底的 {N('summary/counts/falls_with_false')} 次大跌，次次如此。可是只有 {N('summary/counts/falls_with_false')} 次，而且是事后才比出来的。放回当天看，{N('clue/seen/false/1')} 段假底里也有 {N('clue/seen/false/0')} 段出现过它，最早的一次之后股市还跌了四成多（表 8）。</li><li>第一次降息和第一个应急措施更不行：没有一次落在真底之后十天内。联储宣布大规模买债离低点近，但六次里有三次以后又创了新低（表 4）。</li><li>下一次大跌时可以拿这页对照：哪些响了，它以前响错过多少回。</li></ol><p class='note'>这一页只看过去，没有检验买卖规则。</p></div>"""


def section_falls() -> str:
    rows = []
    p18 = f"falls/{next(i for i, f in enumerate(FALLS) if f['high'].startswith('2018-09'))}/cause/"
    need(0.45 < value(p18 + "dff_over") < 0.5, "2018-09 just misses the line")
    for i, f in enumerate(FALLS):
        p = f"falls/{i}/"
        words, url = f["trigger"]
        rows.append(
            [
                N(p + "high", "s"),
                N(p + "low", "s"),
                N(p + "end", "s") if f["end"] else "未收复",
                f"{N(p + 'depth', '.1%')}",
                N(p + "length"),
                f["cause"]["name"],
                f"<a href='{url}'>{words}</a>",
                N(p + "IEF", "+.1f") if f["IEF"] is not None else "—",
                N(p + "TLT", "+.1f") if f["TLT"] is not None else "—",
                N(p + "USD", "+.1f") if f["USD"] is not None else "—",
                str(len(f["false_lows"]))
                if not f["false_lows"]
                else N(f"summary/counts/per_fall/{i}"),
            ]
        )
    return "<h2>2　十四次大跌</h2>" + short(
        table(
            1,
            "从一年高点跌超过一成的每一次",
            [
                "高点",
                "低点",
                "收复高点",
                "跌幅",
                "交易日",
                "起因类别",
                "导火索",
                "IEF %",
                "TLT %",
                "美元 %",
                "假底",
            ],
            rows,
            "一行是一次大跌。大表里 IEF、TLT 是中期和长期国债基金，都是从高点到低点涨跌多少。"
            "起因按固定规则分：中间有经济衰退算“衰退”；利率半年里升了半个百分点以上算“紧缩”；都不是算“冲击”。导火索是事后的说法，两者可以不一样："
            f"2018 年 9 月那次只差一点（高点前半年 {N(p18 + 'dff_into', '+.2f')}，高点到低点 {N(p18 + 'dff_over', '+.2f')} 个百分点），"
            "算成紧缩，后面的结论也不变。"
            "“—”是那时还没有这个数据。",
            f"{N('summary/counts/shock')} 次是纯冲击，{N('summary/counts/recession')} 次带衰退，{N('summary/counts/tightening')} 次带紧缩"
            "（一次可以两样都占）。有假底的全是跌得久的那几次。",
        ),
        keep=[0, 1, 3, 5, 6, 10],
    )


def section_panels(d: dict) -> str:
    close = d["close"]
    n = len(FALLS)
    fig = make_subplots(
        rows=n,
        cols=1,
        subplot_titles=[label(i) for i in range(n)],
        vertical_spacing=0.026,
    )
    for i, f in enumerate(FALLS):
        start, end = pd.Timestamp(f["high"]), pd.Timestamp(f["end"] or S.CUT)
        low = pd.Timestamp(f["low"])
        stop = min(
            end, close.index[min(close.index.get_loc(low) + 126, len(close) - 1)]
        )
        seg = (close[start:stop] / close[start] - 1) * 100
        fig.add_scatter(x=seg.index, y=seg.round(2), line=dict(color=INK, width=1.2), showlegend=False,
                        hovertemplate="%{x|%Y-%m-%d} %{y:.1f}%<extra>SPY</extra>", row=i + 1, col=1)  # fmt: skip
        for x in f["false_lows"]:
            fig.add_vline(
                x=x["date"],
                line=dict(color="#cf222e", width=1, dash="dot"),
                row=i + 1,
                col=1,
            )
        fig.add_vline(x=f["low"], line=dict(color="#008300", width=1), row=i + 1, col=1)
        for k, v in f["signs"].items():
            shown = [x for x in (v or []) if pd.Timestamp(x["date"]) <= stop]
            symbol, colour = MARK[k]
            fig.add_scatter(
                x=[x["date"] for x in shown] or [None],
                y=[round(float(seg.asof(pd.Timestamp(x["date"]))), 2) for x in shown]
                or [None],
                mode="markers",
                marker=dict(symbol=symbol, color=colour, size=8),
                name=SIGN[k],
                legendgroup=k,
                showlegend=i == 0,
                visible=True if k == "vix" else "legendonly",
                hovertemplate="%{x|%Y-%m-%d}<extra>" + SIGN[k] + "</extra>",
                row=i + 1,
                col=1,
            )
    fig.update_layout(
        margin=dict(l=8, r=10, t=130, b=30),
        legend=dict(orientation="h", y=1 + 24 / (230 * n - 160), x=0, yanchor="bottom"),
    )
    fig.update_yaxes(ticksuffix="%")
    fig.update_xaxes(tickformat="%Y-%m", nticks=6)
    return "<h2>3　每次大跌一张小图</h2>" + chart(
        1,
        "股市离高点跌了多少，标志在哪天响（先只画恐慌指数过顶）",
        fig_html(fig, 230 * n),
        "黑线是标普 500 离高点跌了多少。绿线是真底，红色虚线是假底，记号是标志响的那天。点图例可以打开别的标志。",
        "记号大多在绿线左边很远：响得太早是常态。",
    )


def section_side(d: dict) -> str:
    cards = []
    for k, words in SIGN.items():
        xs, ys, colors, symbols, text = [], [], [], [], []
        for i, f in enumerate(FALLS):
            for x in f["signs"][k] or []:
                xs.append(max(x["from_low"], -300))
                ys.append(i)
                colors.append("#cf222e" if x["lower_followed"] else "#2a78d6")
                symbols.append("triangle-left" if x["from_low"] < -300 else "circle")
                text.append(
                    f"{x['date']}　离低点 {x['from_low']} 个交易日，比低点高 {x['above_pct']:.1f}%"
                )
        fig = go.Figure(
            go.Scatter(x=xs, y=ys, mode="markers", marker=dict(color=colors, symbol=symbols, size=8),
                       text=text, hovertemplate="%{text}<extra></extra>")  # fmt: skip
        )
        fig.add_vline(x=0, line=dict(color="#008300", width=1))
        fig.update_layout(
            title=dict(text=words, font=dict(size=12)),
            margin=dict(l=8, r=8, t=30, b=30),
            showlegend=False,
        )
        fig.update_yaxes(
            tickvals=list(range(len(FALLS))),
            ticktext=[f["high"][:7] for f in FALLS],
            range=[len(FALLS) - 0.5, -0.5],
        )
        fig.update_xaxes(range=[-315, 130], title=None)
        cards.append(f"<div>{fig_html(fig, 300)}</div>")
    dots = chart(
        2,
        "每个标志响在低点之前还是之后",
        "<div class='grid'>" + "".join(cards) + "</div>",
        "一个小图一个标志，一行一次大跌。零是真底那天，左边是提前。红点是响错了（以后又跌到更低），蓝点是以后没有更低。三角形是早了三百个交易日以上。",
        "红点远多于蓝点。",
    )
    P = "summary/signs/"
    rows = [
        [
            words,
            N(P + k + "/falls"),
            N(P + k + "/early_falls"),
            N(P + k + "/early_firings"),
            N(P + k + "/early_before_10"),
            N(P + k + "/within10"),
            N(P + k + "/standing"),
            N(P + k + "/later"),
            N(P + k + "/never"),
        ]
        for k, words in SIGN.items()
    ]
    scores = table(
        2,
        "九个标志放在一起比",
        [
            "标志",
            "有数据",
            "提前响过",
            "响错回数",
            "其中跌不到一成时",
            "低点后 10 天内响",
            "早响、低点时还挂着",
            "更晚才响",
            "低点后没响",
        ],
        rows,
        "“有数据”是能看的大跌有几次；“提前响过”是其中几次在见底前就响了；“响错回数”是见底前一共响了几回。",
        "响错最多的是“过顶”这一类。真底之后十天内及时响的，最多的也只有一部分。",
    )
    frac_rows = []
    for k in S.PEAK_SIGNS:
        row = [SIGN[k]]
        for q in ("0.2", "0.333", "0.5"):
            p = f"summary/fracs/{q}/{k}/"
            row += [N(p + "early_firings"), N(p + "within10")]
        frac_rows.append(row)
    fr = table(
        3,
        "“回落多少算过顶”换两个值",
        ["标志", "五分之一：响错", "十天内", "三分之一：响错", "十天内", "二分之一：响错", "十天内"],
        frac_rows,
        "响错是见底前响的总回数；十天内是低点后十个交易日里新响过的下跌数。事先定的是三分之一。",
        "换成别的数也一样：响错少一些，及时响的次数几乎不变。",
    )
    buys = J["purchases"]
    near = sum(
        abs(x["from_low"]) <= 10
        or (x["sessions_after"] is not None and x["sessions_after"] <= 10)
        for x in buys
    )
    lower = sum(x["lower_followed"] for x in buys)
    need((len(buys), near, lower) == (6, 5, 3), "purchases near a low")
    finals = {f["low"] for f in FALLS}
    buy_rows = []
    for i, x in enumerate(buys):
        p = f"purchases/{i}/"
        if x["after_low"] is None:
            where = "之前还没有反弹过一成"
        elif x["sessions_after"] == 0:
            where = "就是真底当天"
        else:
            kind = "真底" if x["after_low"] in finals else "假底"
            where = f"{N(p + 'after_low', 's')} 那个{kind}之后第 {N(p + 'sessions_after')} 个"
        buy_rows.append(
            [
                N(p + "announced", "s"),
                f"<a href='{x['url']}'>{x['words']}</a>",
                where,
                N(p + "from_low", "+d"),
                "是" if x["lower_followed"] else "否",
            ]
        )
    buy = table(
        4,
        "联储宣布大规模买债的日子",
        ["宣布日", "买什么", "离前一个低点几个交易日", "离真底几个交易日", "之后又创新低"],
        buy_rows,
        "负数是在真底之前几个交易日。2020-03-15 是星期天，按下一个交易日算。",
        "六次里有五次离某个低点不超过十个交易日，2020-03-23 就是真底当天。可是有三次以后又跌到更低，所以当天看也分不出真假。",
    )
    return (
        "<h2>4　九个标志放在一起看</h2>"
        + dots
        + short(scores, keep=[0, 1, 2, 3, 5])
        + folded(fr)
        + buy
    )


def section_false() -> str:
    mark = {
        "fired": "<td style='background:#cdeccd'>新响</td>",
        "standing": "<td style='background:#fbe7b5'>早响</td>",
        "none": "<td style='background:#f3f4f6'>没响</td>",
        None: "<td>没数据</td>",
    }
    rows = []
    for i, f in enumerate(FALLS):
        for j, x in enumerate(f["false_lows"]):
            rows.append(
                [N(f"falls/{i}/false_lows/{j}/date", "s"), "假底"]
                + [mark[x["state"][k]] for k in SIGN]
            )
    for i, f in enumerate(FALLS):
        cls = "真底（前面有假底）" if f["false_lows"] else "真底"
        rows.append(
            [N(f"falls/{i}/true_low/date", "s"), cls]
            + [mark[f["true_low"]["state"][k]] for k in SIGN]
        )
    for label_, key in (("假底：新响", "false"), ("真底：新响", "true")):
        rows.append(
            [f"<b>{label_}</b>", "个数 / 有数据"]
            + [
                f"{N(f'summary/signs/{k}/{key}/fired')}/{N(f'summary/signs/{k}/{key}/n')}"
                for k in SIGN
            ]
        )
    states = table(
        5,
        "十一个假底和十四个真底上，每个标志是什么状态",
        ["低点", "哪种"] + list(SIGN.values()),
        rows,
        "新响是低点以后十个交易日内响的；早响是以前就响了，一直没撤；最后两行数新响的个数。",
        "假底下面一样有很多新响：当天看这些标志，分不出真假。",
        "small",
    )
    levels = []
    names = {
        "vix": "VIX",
        "rv": "实际波动",
        "sector": "创新低行业数",
        "volume": "成交额倍数",
        "spread": "信用利差",
    }
    fmts = {
        "vix": ".1f",
        "rv": ".1f",
        "sector": ".0f",
        "volume": ".1f",
        "spread": ".2f",
    }
    for i, f in enumerate(FALLS):
        if not f["false_lows"]:
            continue
        seq = [(f"falls/{i}/false_lows/{j}", "假底") for j in range(len(f["false_lows"]))]
        seq.append((f"falls/{i}/true_low", "<b>真底</b>"))
        prev = None
        for path, kind in seq:
            x = value(path)
            row = [N(path + "/date", "s"), kind, N(path + "/down_pct", ".0f")]
            for k in names:
                v = x["level"][k]
                if v is None:
                    row.append("—")
                    continue
                arrow = ""
                if prev is not None and prev["level"][k] is not None:
                    arrow = (
                        " ↓"
                        if v < prev["level"][k]
                        else (" ↑" if v > prev["level"][k] else " =")
                    )
                row.append(N(f"{path}/level/{k}", fmts[k]) + arrow)
            levels.append(row)
            prev = x
    all_up = all(
        x["level"]["sector"] > w["level"]["sector"]
        for f in FALLS
        for w, x in zip(f["false_lows"], f["false_lows"][1:])
    )
    lv = table(
        6,
        "有假底的四次大跌：每个低点当天的读数",
        ["低点", "哪种", "离高点 %"] + list(names.values()),
        levels,
        "箭头是和同一次大跌里上一个低点比。创新低行业数是九个行业里当天跌到近三个月最低的有几个。成交额倍数是最近五天的成交额，是过去一年通常水平的几倍。",
        "到真底时，创新低的行业数和成交额都往下；一个假底接一个假底时，行业数每次都往上。VIX 在真底比上一个低点低的有 "
        f"{N('summary/pairs/vix/true/0')} 次（共 {N('summary/pairs/vix/true/1')} 次），假底接假底的 "
        f"{N('summary/pairs/vix/false/1')} 回里只有 {N('summary/pairs/vix/false/0')} 回更低。信用利差和实际波动分不出来。",
    )
    need(all_up, "sector count rises from every false low to the next")
    C = J["clue"]
    full = [w["true"][0] == w["true"][1] and w["false"][0] == 0 for w in C["ways"]]
    need(
        full == [True, True, True, True, False, False, False, True],
        "which ways of measuring keep the clue",
    )
    ways = table(
        7,
        "创新低的行业变少，换个量法还在不在",
        ["低点那天量什么", "真底比上一个低点小", "假底比上一个假底小"],
        [
            [
                w["name"],
                f"{N(f'clue/ways/{i}/true/0')}/{N(f'clue/ways/{i}/true/1')}",
                f"{N(f'clue/ways/{i}/false/0')}/{N(f'clue/ways/{i}/false/1')}",
            ]
            for i, w in enumerate(C["ways"])
        ],
        "这张表是看过表 6 以后加的。每一行换一种量法。说得通的话，左边应当满，右边应当是零。",
        "多数量法结果一样；有三种就没那么整齐了。",
    )
    leg_rows = []
    for i, g in enumerate(C["legs"]):
        p = f"clue/legs/{i}/"
        leg_rows.append(
            [
                N(p + "from", "s"),
                N(p + "to", "s"),
                "<b>真底</b>" if g["final"] else "假底",
                N(p + "new_lows"),
                str(len(g["seen"])),
                "；".join(
                    f"<span class='nb'>{N(f'{p}seen/{j}/date', 's')}（{N(f'{p}seen/{j}/to_final')} 天，"
                    f"{N(f'{p}seen/{j}/still_to_fall', '.0f')}%）</span>"
                    for j in range(len(g["seen"]))
                )
                or "没有",
            ]
        )
    flat = [
        (g["final"], x["to_final"], x["still_to_fall"], f"clue/legs/{i}/seen/{j}/")
        for i, g in enumerate(C["legs"])
        for j, x in enumerate(g["seen"])
    ]
    first = max((x for x in flat if x[0]), key=lambda x: x[1])
    worst = max((x for x in flat if not x[0]), key=lambda x: x[2])
    need(worst[3].startswith("clue/legs/4/"), "the worst early reading is July 2008")
    seen_days = table(
        8,
        "放回当天：什么时候能看到“指数更低，创新低的行业更少”",
        [
            "上一个低点",
            "下一个低点",
            "后来知道是",
            "期间收盘创新低的天数",
            "其中行业更少的",
            "哪几天（离真底还有几个交易日，还要再跌多少）",
        ],
        leg_rows,
        "这张也是后加的。它写的是当时的人能看到什么：股市每次再创新低的那天，创新低的行业是不是比上一个低点少。",
        f"{N('clue/seen/true/1')} 次真底以前都看得到它，最早在真底前 {N(first[3] + 'to_final')} 个交易日；"
        f"可是 {N('clue/seen/false/1')} 段假底里有 {N('clue/seen/false/0')} 段也看得到，"
        f"{N(worst[3] + 'date', 's')} 那天之后指数还要再跌 {N(worst[3] + 'still_to_fall', '.0f')}%。看到它，不等于见底。",
        "left",
    )
    return (
        "<h2>5　假底和真底有什么不同</h2><p>真底和假底亮的灯差不多，当天分不出来。</p>"
        + folded(states)
        + lv
        + folded(ways)
        + seen_days
    )


def section_cause() -> str:
    groups = {"recession": "衰退", "tightening": "紧缩", "shock": "冲击"}
    rows = []
    for k, words in SIGN.items():
        row = [words]
        for g in groups:
            p = f"summary/causes/{g}/{k}/"
            row += [f"{N(p + 'within10')}/{N(p + 'n')}", N(p + "early_falls")]
        rows.append(row)
    return "<h2>6　按起因分开看</h2>" + folded(
        table(
            9,
            "每类大跌里：真底后十天内响了几次，提前响过几次",
            ["标志"] + [f"{w}：{c}" for w in groups.values() for c in ("及时/有数据", "提前")],
            rows,
            "“及时”是真底以后十个交易日内新响；“提前”是见底前就响过。",
            "每一类里都有提前响的。次数太少，说不出哪个标志更准。",
        )
    )


def section_widenings() -> str:
    rows = []
    for i, w in enumerate(J["widenings"]):
        for k in SIGN:
            v = w["signs"][k]
            if v is None:
                continue
            after = [j for j, x in enumerate(v) if x["from_peak"] >= 0]
            rows.append(
                [
                    N(f"widenings/{i}/peak_day", "s"),
                    SIGN[k],
                    N(f"widenings/{i}/signs/{k}/{after[0]}/from_peak", "+d")
                    if after
                    else "没再响",
                    N(f"widenings/{i}/false_count/{k}"),
                ]
            )
    return (
        "<h2>7　公司债的大跌也一样吗</h2><p>五次公司债大跌里也一样：见顶以前响错是常态，没有一个标志总在顶附近才响。这里的顶，是公司债利息比国债高出最多的那天。</p>"
        + folded(
            table(
                10,
                "五次公司债大跌，标志响在见顶以后第几天",
                ["哪天见顶", "标志", "见顶后第几天响", "见顶前响错几回"],
                rows,
                "一行是一次大跌里的一个标志。第三列是见顶以后第几个交易日响（+0 是当天），“没再响”是见顶以后没响过。没有数据的不列。",
                "见顶以前响错是常态。",
                "small",
            )
        )
    )


def section_trend() -> str:
    rows = [
        [t["name"], N(f"trend/{k}/2009", "+.1f"), N(f"trend/{k}/2023", "+.1f")]
        for k, t in J["trend"].items()
    ]
    a = table(
        11,
        "三个趋势策略在两段时间里赚亏多少（没扣成本，%）",
        ["策略", "2009-03-09 到 2009 年底", "2023 年初到 2025-04"],
        rows,
        "从头加到尾，没扣交易成本。",
        "2009 年三个一起亏；2023 年以后亏了两个，12-1 动量没有。",
    )
    sig_rows = []
    for title, i, lo, hi in (
        (
            "2009-03 见底前后",
            next(i for i, f in enumerate(FALLS) if f["high"].startswith("2007")),
            "2008-12-01",
            "2009-12-31",
        ),
        (
            "2022-10 见底前后",
            next(i for i, f in enumerate(FALLS) if f["high"].startswith("2022")),
            "2022-07-01",
            "2023-12-31",
        ),
        (
            "2025-02 这一次",
            next(i for i, f in enumerate(FALLS) if f["high"].startswith("2025")),
            "2025-02-01",
            "2025-09-30",
        ),
    ):
        for k in SIGN:
            shown = [
                j
                for j, x in enumerate(FALLS[i]["signs"][k] or [])
                if lo <= x["date"] <= hi
            ]
            if shown:
                sig_rows.append(
                    [
                        title,
                        SIGN[k],
                        "、".join(
                            N(f"falls/{i}/signs/{k}/{j}/date", "s") for j in shown
                        ),
                    ]
                )
    b = table(
        12,
        "那两段前后，标志响在哪天",
        ["时段", "标志", "响的日期"],
        sig_rows,
        "真底是 2009-03-09、2022-10-12、2025-04-08。没列出的标志在这段里没有新响。",
        "标志要么在低点前响了好几回，当时分不出哪回算数；要么低点以后几天到几周才响。不能拿它们决定趋势策略什么时候该停。",
    )
    return (
        "<h2>8　趋势策略把赚的钱吐回去时，这些标志说了什么</h2><p>标志要么在低点前响了好几回，当时分不出哪回算数；要么低点以后几天到几周才响。不能拿它们决定趋势策略什么时候该停。</p>"
        + a
        + folded(b)
    )


def section_next() -> str:
    return (
        "<h2>9　两个想法（还没有检验）</h2><ol>"
        "<li><b>还在创新低的行业变少，说明被迫卖的人快卖完了。</b>可以换成各国股票再看一次：到真底时，还在创新低的国家是不是也变少。这组数据还没看过。</li>"
        "<li><b>恐慌回落，只说明最坏的一段过了，不说明结束了。</b>可以在公司债基金自己的大跌里，数同样的标志响错几回。这组数据也还没看过。</li>"
        "</ol>"
    )


def section_data() -> str:
    return (
        "<h2>10　要小心什么</h2><ul>"
        f"<li>只有 {N('summary/counts/falls')} 次大跌，有假底的只有 {N('summary/counts/falls_with_false')} 次。规则在看标志以前就定好，没有调过。</li>"
        "<li>哪个低点是真底，事后才知道。当天只能和上一个低点比。</li>"
        "</ul><details><summary>数据从哪来</summary><ul>"
        f"<li>SPY 含股息指数和成交额（1993-01-29 到 2025-09-30）；九只行业基金（标志从 {N('available/sector', 's')} 起）；"
        f"VIX（1993 起）；VIX3M 用 FRED 的 VXVCLS（{N('available/term', 's')} 起）；信用利差 BAA10Y，晚一天用；政策利率 DFF；"
        "降息日期按联储公开市场页面的宣布日，应急措施和买债计划按 federalreserve.gov 的公告；"
        f"内部人买入用的是另一张卡（IDEA-112）的月末数（按申报日，{N('available/insider', 's')} 起能比“一年最高”）。</li>"
        "<li>降息日期用的是联储公布的目标利率变动，不是从每日的实际利率里猜。</li>"
        "<li>没有用 1993 年以前的股票和利率数据（留给最后的检验）。Baa 减 Aaa 的利差和 1993 年以前要等几组数据核对完，以后再做。"
        "没有基金资金流数据。</li>"
        "</ul></details>"
    )


CSS = """
body{font-family:-apple-system,"PingFang SC",sans-serif;color:#1f2328;max-width:1100px;margin:0 auto;padding:16px;line-height:1.7}
h1{font-size:22px}h2{font-size:17px;margin-top:34px;border-bottom:1px solid #d0d7de;padding-bottom:4px}
.box{background:#f6f8fa;border:1px solid #d0d7de;border-radius:8px;padding:10px 16px}
.note,.how{color:#57606a;font-size:13px}.means{font-size:14px}.cap{font-weight:600;margin:18px 0 6px}
.wide{overflow-x:auto}table{border-collapse:collapse;font-size:12.5px;width:100%}
th,td{border:1px solid #d8dee4;padding:3px 7px;text-align:left;vertical-align:top;white-space:nowrap}
th{background:#f6f8fa;white-space:normal;min-width:44px}table.left td:last-child{white-space:normal;min-width:300px}.nb{white-space:nowrap}table.small{font-size:11.5px}table.small td{text-align:center}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:6px}.grid>div{min-width:0}
a{color:#0969da}
"""


def main() -> None:
    d = S.load()
    per_fall = {str(i): len(f["false_lows"]) for i, f in enumerate(FALLS)}
    J["summary"]["counts"]["per_fall"] = per_fall
    for w in J["widenings"]:
        w["false_count"] = {
            k: sum(x["wider_followed"] for x in v)
            for k, v in w["signs"].items()
            if v is not None
        }
    (DATA / "results.json").write_text(json.dumps(J, ensure_ascii=False, indent=1))
    body = (
        "<h1>大跌什么时候算结束？没有哪个标志能在当天告诉你</h1>"
        "<p class='note'>探索 · 2026-12-22 · 数据到 2025-09-30 · 只在本机看</p>"
        "<h2>1　答案</h2>"
        + head_box()
        + section_falls()
        + section_panels(d)
        + section_side(d)
        + section_false()
        + section_cause()
        + section_widenings()
        + section_trend()
        + section_next()
        + section_data()
    )
    html = (
        "<!doctype html><html lang='zh'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>大跌什么时候算结束？没有哪个标志能在当天告诉你</title><style>{CSS}</style>{plotly_script()}</head><body>{body}</body></html>"
    )
    OUT.write_text(html)
    COPY.parent.mkdir(parents=True, exist_ok=True)
    COPY.write_text(html)
    print(OUT, len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
