# 2026-12-13: created by researcher ml-lit-basis (lead goal G107, theme tail-hedge).
"""share_report.html: the interactive page, in Chinese, that goes with share_report.md.

    PYTHONPATH=. python alpha_research/research/themes/tail-hedge/share_page.py

Run share_data.py first: every series is read from its share_data.json.gz, every other number from the files the theme
saved (the three studies' eda_results.json and the recorded test's reads.json). One file, no network.
"""

from __future__ import annotations

import base64
import gzip
import html
import json
import re
from pathlib import Path
from typing import Any, Dict, Sequence

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
STUDIES = ROOT / "knowledge" / "studies"
READS = (
    ROOT
    / "alpha_research/research/conditions/cond_trend_gate_6040_equity_leg/reads/reads.json"
)
INK, GRID = "#1f2937", "#e7e7e7"
STOCKS, BONDS = "#0072B2", "#C27A00"
SPEED = {
    "fast": ("急跌", "#b42318"),
    "middle": ("中速", "#C27A00"),
    "slow": ("慢熊", "#64748b"),
}
STREAMS = {
    "gated": ("加闸门的 60/40", "#000000", 2.2),
    "sixty_forty": ("60/40", "#D55E00", 1.6),
    "spy": ("SPY 买入持有", "#0072B2", 1.4),
}
GREAT_BEAR = ("2008-06", "2009-02")
TD = 252


def pc(x: float, digits: int = 1, sign: bool = False) -> str:
    return f"{100 * x:{'+' if sign else ''}.{digits}f}%".replace("-", "−")


def num(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}".replace("-", "−")


def saved(study: str, check: str) -> Dict[str, Any]:
    path = STUDIES / f"2026-12-11_eda_{study}" / "eda_results.json"
    return next(r for r in json.loads(path.read_text()) if r["check"] == check)[
        "numbers"
    ]


def kind(cell: Any) -> str:
    text = re.sub(r"<[^>]+>", "", str(cell))
    if re.fullmatch(r"[−+]?[\d.,]+%?( 倍)?", text):
        return "n"
    return "d" if re.fullmatch(r"\d{4}-\d\d(-\d\d)?", text) else ""


def whole_dates(x: Any) -> str:
    """A date in a cell never breaks over two lines (text only, not inside a tag)."""
    return re.sub(
        r"\d{4}-\d\d(?:-\d\d)?(?![^<]*>)", r'<span class="nb">\g<0></span>', str(x)
    )


def table(
    head: Sequence[str], rows: Sequence[Sequence[Any]], bold: Sequence[int] = ()
) -> str:
    cells = "".join(f"<th>{h}</th>" for h in head)
    body = "".join(
        f"<tr{' class=sum' if i in bold else ''}>"
        + "".join(f'<td class="{kind(c)}">{whole_dates(c)}</td>' for c in r)
        + "</tr>"
        for i, r in enumerate(rows)
    )
    return f'<div class="scroll"><table><thead><tr>{cells}</tr></thead><tbody>{body}</tbody></table></div>'


def layout(height: int, **kw: Any) -> Dict[str, Any]:
    return {
        "height": height,
        "font": {
            "family": 'system-ui,-apple-system,"PingFang SC",sans-serif',
            "size": 12,
            "color": INK,
        },
        "paper_bgcolor": "#fff",
        "plot_bgcolor": "#fff",
        "margin": {"l": 50, "r": 14, "t": 40, "b": 58},
        "legend": {"orientation": "h", "x": 0, "y": 1, "yanchor": "bottom"},
        "hoverlabel": {"align": "left"},
    } | kw


def words(text: str) -> Dict[str, Any]:
    return {"text": text, "font": {"size": 11}}


# ---------------------------------------------------------------------------------------------------------------------
# figures
# ---------------------------------------------------------------------------------------------------------------------


def worst_months(m: pd.DataFrame) -> go.Figure:
    """Which leg lost in each of the 27 worst months."""
    fig = go.Figure()
    for col, word, color in (("stocks", "股票", STOCKS), ("bonds", "债券", BONDS)):
        fig.add_trace(
            go.Bar(
                x=list(m.index),
                y=list(100 * m[col]),
                name=word,
                marker={"color": color, "line": {"color": "#fff", "width": 1}},
                hovertemplate="%{x}<br>" + word + " %{y:.2f}%<extra></extra>",
            )
        )
    fig.update_layout(**layout(340, barmode="relative", bargap=0.18))
    fig.update_xaxes(type="category", tickangle=-60, nticks=14, tickfont={"size": 11})
    fig.update_yaxes(
        gridcolor=GRID,
        zerolinecolor=INK,
        ticksuffix="%",
        title=words("给整个组合带来多少（普通刻度）"),
    )
    return fig


def put_cost(puts: Dict[str, Any], crashes: Sequence[Dict[str, Any]]) -> go.Figure:
    """What a year after year of monthly puts cost, with SPY's falls shaded by speed."""
    paid, got = np.array(puts["paid"]), np.array(puts["got"])
    total = 100 * np.cumsum(got - paid)
    fig = go.Figure()
    for c in crashes:
        if c["trough"] < puts["expiry"][0]:
            continue
        fig.add_vrect(
            x0=c["peak"],
            x1=c["trough"],
            fillcolor=SPEED[c["bucket"]][1],
            opacity=0.22,
            line_width=0,
        )
    fig.add_trace(
        go.Scatter(
            x=puts["expiry"],
            y=total.round(2).tolist(),
            mode="lines",
            line={"color": INK, "width": 2, "shape": "hv"},
            customdata=np.c_[100 * paid, 100 * got, puts["vix"]].round(2).tolist(),
            hovertemplate="%{x|%Y-%m}<br>累计 %{y:.1f}%<br>这个月付 %{customdata[0]:.2f}%，收 %{customdata[1]:.2f}%"
            "<br>买的时候 VIX %{customdata[2]:.0f}<extra></extra>",
            showlegend=False,
        )
    )
    for word, color in SPEED.values():
        fig.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                marker={"symbol": "square", "size": 12, "color": color, "opacity": 0.4},
                name=word,
            )
        )
    fig.update_layout(**layout(330, margin={"l": 56, "r": 14, "t": 40, "b": 34}))
    fig.update_xaxes(type="date", gridcolor="#f1f5f9")
    fig.update_yaxes(gridcolor=GRID, ticksuffix="%", title=words("累计净收益，占本金（普通刻度）"))
    return fig


def month_gaps(m: pd.DataFrame) -> go.Figure:
    """The recorded test month by month: the gated book minus the 60/40 at its volatility."""
    gap = 100 * (m["gated"] - m["same_vol"])
    bear = [GREAT_BEAR[0] <= x <= GREAT_BEAR[1] for x in m.index]
    fig = go.Figure()
    for flag, word, color in (
        (True, "2008–09 那一次", INK),
        (False, "其他 22 个月", "#94a3b8"),
    ):
        fig.add_trace(
            go.Bar(
                x=[x for x, b in zip(m.index, bear) if b is flag],
                y=[round(float(v), 3) for v, b in zip(gap, bear) if b is flag],
                name=word,
                marker={"color": color},
                customdata=[
                    [round(100 * g, 2), round(100 * s, 2)]
                    for g, s, b in zip(m["gated"], m["same_vol"], bear)
                    if b is flag
                ],
                hovertemplate="%{x}<br>加闸门 %{customdata[0]:.2f}%<br>同样波动的 60/40 %{customdata[1]:.2f}%"
                "<br>差 %{y:+.2f}%<extra></extra>",
            )
        )
    fig.update_layout(**layout(340, bargap=0.22, barmode="overlay"))
    fig.update_xaxes(
        type="category",
        categoryorder="array",
        categoryarray=list(m.index),
        tickangle=-60,
        nticks=14,
        tickfont={"size": 11},
    )
    fig.update_yaxes(
        gridcolor=GRID,
        zerolinecolor=INK,
        ticksuffix="%",
        title=words("少亏（正）或多亏（负）多少"),
    )
    return fig


# ---------------------------------------------------------------------------------------------------------------------
# the recorded test on the owner's two scales
# ---------------------------------------------------------------------------------------------------------------------


def deepest(x: np.ndarray) -> float:
    level = np.cumprod(1 + x)
    return float((level / np.maximum.accumulate(np.r_[1.0, level])[1:] - 1).min())


def scales(f: pd.DataFrame) -> Dict[str, Any]:
    cash, out = f["cash"].to_numpy(), {}
    for scale in ("maxdd", "vol"):
        k, rows = {}, []
        for key, (name, _, _) in STREAMS.items():
            x = (f[key] - f["cash"]).to_numpy()
            if scale == "vol":
                k[key] = 0.10 / (x.std(ddof=1) * np.sqrt(TD))
            else:
                low, high = 0.01, 20.0
                for _ in range(60):
                    mid = (low + high) / 2
                    low, high = (
                        (mid, high) if deepest(cash + mid * x) > -0.10 else (low, mid)
                    )
                k[key] = (low + high) / 2
            over, fall = k[key] * x.mean() * TD, deepest(cash + k[key] * x)
            rows.append(
                [
                    name,
                    num(x.mean() / x.std(ddof=1) * np.sqrt(TD)),
                    pc(over, 2),
                    pc(k[key] * x.std(ddof=1) * np.sqrt(TD)),
                    pc(fall),
                    num(over / -fall),
                    num(k[key]),
                ]
            )
        out[scale] = {
            "k": k,
            "table": table(
                ["", "夏普", "一年比现金多赚", "年化波动率", "最大回撤", "多赚 ÷ 最大回撤", "放大倍数"], rows
            ),
            "note": {
                "maxdd": "三条线各乘一个固定倍数，让最深的一次下跌正好是 10%（主人的线）。这是事后比较，不是定仓办法。",
                "vol": "三条线都调到一年波动 10%。加闸门的 60/40 要借钱放大到两倍左右；借钱按国库券利率算，没有另加利差。",
            }[scale],
        }
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the page
# ---------------------------------------------------------------------------------------------------------------------


def packed(text: str) -> str:
    return base64.b64encode(gzip.compress(text.encode(), 9, mtime=0)).decode()


def build() -> str:
    d = json.loads(gzip.decompress((HERE / "share_data.json.gz").read_bytes()))
    reads = json.loads(READS.read_text())
    f = pd.DataFrame(d["daily"]).set_index("date")
    m = pd.DataFrame(d["months"]).set_index("month")
    gap = m["gated"] - m["same_vol"]
    rest = gap[~((gap.index >= GREAT_BEAR[0]) & (gap.index <= GREAT_BEAR[1]))]
    effect = gap.mean() / gap.std(ddof=1)
    bar = 2.245  # the one-sided t the test asked for: eda.md of IDEA-086, section 6
    needed = (bar / effect) ** 2
    paid, got = sum(d["puts"]["paid"]), sum(d["puts"]["got"])
    pair, books = reads["paired_crisis_months"], reads["books"]
    cost, yard, mix = (
        saved("tail-hedge", c)
        for c in ("who_put_premium", "book_yardstick", "trace_crash_mix")
    )
    share, base = mix["crisis_month_share_by_bucket"], reads["base_book"]
    fast = [c for c in d["crashes"] if c["bucket"] == "fast"]
    speed = saved("tail-hedge", "returns_put_by_speed")["pooled_ratio_by_bucket"]
    early, late = m[m.index <= "2021-12"], m[m.index > "2021-12"]
    data = {
        "figures": {
            "months": json.loads(worst_months(m).to_json()),
            "puts": json.loads(put_cost(d["puts"], d["crashes"]).to_json()),
            "gaps": json.loads(month_gaps(m).to_json()),
        },
        "streams": {"date": list(f.index), "cash": list(f["cash"])}
        | {k: (f[k] - f["cash"]).round(7).tolist() for k in STREAMS},
        "names": {k: list(v) for k, v in STREAMS.items()},
        "scales": scales(f),
    }
    provenance = table(
        ["什么", "种类", "哪天做的", "数据到"],
        [
            ["趋势闸门（IDEA-086）", "正式测试，跑过一次", "2026-12-12", "2025-09-30"],
            ["这一页的收益图和逐月对比", "重读那次测试存下的每日收益，没有新回测", "2026-12-13", "2025-09-30"],
            ["看跌期权（IDEA-085）", "数据探索，只描述，没有检验", "2026-12-11", "2025-09-30"],
            ["波动率缩放（IDEA-087）", "数据探索，只描述，没有检验", "2026-12-11", "2025-09-30"],
        ],
    )
    verdict = table(
        ["加闸门的 60/40，和谁比", "最惨的月里，每月差", "t 值", "这一行问什么"],
        [
            [
                "<b>同样波动的 60/40</b>（正式测试）",
                pc(pair["gated_vs_vol_matched"]["delta"], 2, True),
                num(pair["gated_vs_vol_matched"]["tstat"]),
                f"比少拿一点更好吗？要 {num(bar)} 才算",
            ],
            [
                "同样股票敞口的 60/40",
                pc(pair["gated_vs_beta_matched"]["delta"], 2, True),
                num(pair["gated_vs_beta_matched"]["tstat"]),
                "敞口一样时还更好吗？反而更差",
            ],
            [
                f"股票固定拿 {pc(reads['static_spy_weight'], 0)}，不择时",
                pc(pair["gated_vs_static_vol_matched"]["delta"], 2, True),
                num(pair["gated_vs_static_vol_matched"]["tstat"]),
                "光看择时那一部分（观察，没有检验）",
            ],
        ],
        bold=(0,),
    )
    legs = table(
        ["SPY 从高点到低点", "加闸门", "同样波动的 60/40", "60/40", "SPY"],
        [
            [
                f"{x['spy_peak'][:7]} 到 {x['spy_trough'][:7]}",
                pc(x["gated"], 1, True),
                pc(x["ungated_vol_matched"]),
                pc(x["ungated_6040"]),
                pc(x["spy"]),
            ]
            for x in d["legs"]
        ],
    )
    quick = table(
        ["急跌的起点", "见底时闸门还留着", "见底时缩放还留着", "几个交易日见底", "跌了多少"],
        [
            [
                c["peak"][:7],
                pc(c["gate_at_trough"], 0),
                pc(c["scale_at_trough"], 0),
                str(c["sessions"]),
                pc(c["depth"]),
            ]
            for c in fast
        ],
    )
    body = f"""
<h1>股票大跌的三种便宜保险，都没通过，这条线关掉</h1>
<p class="lead">主题 tail-hedge，三张卡，一次正式测试，结果是没通过。这一页没有新回测。</p>
<h2>结论</h2>
<p>我想知道：60/40 最惨的那些月份，有没有便宜、按规则走的办法，比“干脆少拿一点 60/40”更好？试了三种，都不行。</p>
<ul>
<li><b>看跌期权</b>在急跌时确实会赔付，但太贵：平均下来，付出去 1 元保费，只收回 {num(cost["payoff_over_premium"])} 元。</li>
<li><b>趋势闸门</b>（股票跌久了就退出）在最惨的 27 个月里，平均每月比同样波动的 60/40 少亏 {pc(gap.mean(), 2)}。可能只是运气：t 值 {num(pair["gated_vs_vol_matched"]["tstat"])}，要 {num(bar)} 才算。</li>
<li><b>波动率缩放</b>（股票一乱就减仓）漏掉的，正好是闸门漏掉的那几次。</li>
</ul>
<p><b>最有用的一条是事后看到的：闸门的好处全部来自 2008–09 那一次。</b>去掉那五个月，剩下 22 个月平均每月只差 {pc(rest.mean(), 2, True)}，等于没有。</p>
{provenance}
<h2>三种办法是什么</h2>
<ul>
<li><b>看跌期权：</b>每个月买一张标普期货的看跌期权，行权价定在现价的 95%，拿到到期，再买下一张。直觉：这是保险，平时交保费，大跌时赔付。</li>
<li><b>趋势闸门：</b>只管股票那一半，债券不动。每月看一次，w = 0.6 × min(max(z, 0), 2) / 2，z 是九种快慢的趋势分数合在一起。跌久了 z 变成负的，股票就全部换成短期国债。直觉：大熊市要走好几个月，大家卖得慢，跟着退还来得及。</li>
<li><b>波动率缩放：</b>股票仓位乘上 min(1, σ* / σ)，σ 是最近 21 天的波动率，σ* 是它过去的中位数，每周调一次。直觉：乱的时候多半还会再乱一阵，先减仓。</li>
</ul>
<p><b>怎么比才公平。</b>闸门平均只留一半股票，跌得少是应该的。所以先把 60/40 也减到同样的波动，再比谁在最惨的月里亏得少。少拿一点不花钱，任何保险都得先赢过它。</p>
<h2>60/40 最惨的月份，亏在哪</h2>
<figure><figcaption>最惨的 27 个月（每十个月里最差的一个），2003 到 2025</figcaption><div class="plot" data-fig="months"></div></figure>
<p class="hint">看蓝色有多长。27 个月里有 {int((~m["bond_led"]).sum())} 个是股票带着跌，债券带着跌的只有 {int(m["bond_led"].sum())} 个。2022 年以前的 {len(early)} 个月里，债券有 {int((early["bonds"] > 0).sum())} 个在往上托；之后 {len(late)} 个月里只有 {int((late["bonds"] > 0).sum())} 个。</p>
<h2>看跌期权：挡得住急跌，养不起</h2>
<figure><figcaption>每月买一张，一共花掉多少</figcaption><div class="plot" data-fig="puts"></div></figure>
<p class="hint">线往下走是在交保费，往上跳是赔付。底色是标普跌 10% 以上的那几段。</p>
<ul>
<li>{cost["rolls"]} 张，一共付了本金的 {pc(paid, 0)}，收回 {pc(got, 0)}，一年净花 {pc(-cost["net_per_year_pct"])}。十张里只有一张有赔付。</li>
<li>放进 60/40 以后，最惨的月里比同样波动的 60/40 每月还多亏 {pc(-yard["crisis_delta_vs_vol_matched"], 2)}（t 值 {num(yard["crisis_t_vs_vol_matched"])}，19 个月），最大回撤 {pc(yard["hedged"]["max_dd"])}，对照是 {pc(yard["book_vol_matched"]["max_dd"])}。</li>
<li>它保错了东西：60/40 最惨的月份只有 {pc(share["fast"], 0)} 落在急跌里（算上漏记的 2010 年那次是 18%），{pc(share["slow"], 0)} 落在慢熊里。慢熊里收回来的只有保费的 {pc(speed["slow"], 0)}。</li>
</ul>
<h2>趋势闸门：正式测试没通过</h2>
{verdict}
<figure><figcaption>27 个月，一个一个看：闸门比同样波动的 60/40 少亏多少</figcaption><div class="plot" data-fig="gaps"></div></figure>
<p class="hint">看黑色和灰色的差别。黑色五根是 2008–09，根根都在上面。灰色有正有负：{int((rest > 0).sum())} 个月赢，{int((rest <= 0).sum())} 个月输。</p>
{legs}
<p>慢的跌它躲得开，2007 到 2009 年还赚了 {pc(d["legs"][0]["gated"])}。2018 年 1 月那次九天就跌完，它几乎没动。2022 年股票和债券一起跌，它只管股票，也帮不上。</p>
<div class="tabs" id="scales"><button type="button" data-scale="maxdd">最大回撤都是 10%</button><button type="button" data-scale="vol">波动率都是 10%</button></div>
<p class="hint" id="scale-note"></p>
<figure><figcaption>1 元变成多少（对数刻度），下面是离前高跌了多少</figcaption><div class="plot" id="history"></div></figure>
<p class="hint">竖线左边是训练期（到 2021 年底），右边是之后。夏普差不多（{num(books["gated"]["sharpe"])} 和 {num(books["ungated_6040"]["sharpe"])}，都先扣掉现金利息），闸门的好处只在回撤上。</p>
<div id="scale-table"></div>
<h2>波动率缩放：该来的时候没来</h2>
{quick}
<p class="hint">看中间两列：见底那天，股票仓位还剩几成。0% 是已经全退了。</p>
<p>闸门没来得及全退的有三次：1997 年两次，2018 年一次。缩放在这三次里留得更多，2018 年那次一成都没减。它们的共同点是又短又浅，只跌了 9 到 37 个交易日、10% 到 11%：波动率要先跌一段才升得起来，等它升，已经到底了。（2026-12-23 更正：原先写“从平静开始跌”，1997 年那两次并不平静，当时波动率已经是中位数的 1.5 倍左右。）</p>
<h2>学到什么</h2>
<ol>
<li><b>先和“少拿一点”比。</b>按原来的 60/40 比，闸门每月少亏 {pc(pair["gated_vs_ungated"]["delta"], 2)}，看着很厉害。换成同样波动的 60/40，只剩 {pc(gap.mean(), 2)}。六分之五来自少拿股票，不来自会躲。</li>
<li><b>一次大熊市撑起了整个结果。</b>趋势保的是慢熊。测试从 2003 年开始，SPY 跌两成以上的慢熊只有两次：2007–09 年，和 2022 年，后一次债券也跌，闸门没帮上忙。换一段年份看，可能什么也看不到。</li>
<li><b>又短又浅的急跌，往回看的规则来不及。</b>要挡住它，得看市场已经在怕什么，比如期权的价格，可那又贵。</li>
<li><b>最惨的月份太少。</b>照这次看到的大小，要 {needed:.0f} 个这样的月份，大约 {needed / 0.1 / 12:.0f} 年数据，才有一半机会看清。我们只有 27 个。</li>
</ol>
<h2>给底仓留下什么</h2>
<ul>
<li><b>不给底仓加保险。</b>期权、闸门、缩放都不加。趋势只放在趋势分仓里，在那里它是一份收益，不当保险用。</li>
<li><b>回撤靠仓位大小来管，不靠躲。</b>底仓按主人的 10% 回撤线倒推出波动率（大约 2.1%），这条路不需要猜哪天会跌。</li>
<li><b>分散好像比躲更有用。</b>在共同的 {base["n_crisis_months"]} 个最惨的月里，调到同样的波动，旧版底仓每月亏 {pc(-base["crisis_month_mean_book_at_gated_vol"], 2)}，加闸门的 60/40 亏 {pc(-base["crisis_month_mean_gated"], 2)}，60/40 亏 {pc(-base["crisis_month_mean_ungated_vol_matched"], 2)}。这是观察，没有检验。</li>
</ul>
<h2>下一步</h2>
<p>主题关闭，三张卡都关，手上没有要跑的。什么情况下值得重开：</p>
<ul>
<li><b>有了更长的历史。</b>1970 到 2002 年大约还有 40 个最惨的月份，里面有 1973–74 那样的慢熊。其中约 28 个在 1970 到 1992 年，那些年我们的研究一次都没用过；1993 年以后，闸门在 SPY 上的状态已经看过。</li>
<li><b>换一种往前看的价格。</b>VIX 期货、期权价差、期限更长的期权，这次都没有试，不能说不行。要做就开新卡，先写计划。</li>
</ul>
<p>接着往下做的在底仓主题里：按压力时期的波动率给债券定仓（IDEA-090），跌完又涨回来以后不减仓（IDEA-091）。</p>
<h2>观察（都没有检验）</h2>
<ul>
<li><b>2022 年以后闸门的好处没有了。</b>10 个最惨的月平均每月 {pc(reads["paired_from_2022"]["delta"], 2)}，之前 17 个是 {pc(reads["paired_to_2021"]["delta"], 2, True)}。我的理解：债券不再往上托，光躲股票不够。来源：正式测试的每日收益。</li>
<li><b>保险在最该买的时候最贵。</b>保费和 VIX 几乎同升同降（秩相关 {num(saved("tail-hedge", "pressure_put_cost_normal")["rank_corr_premium_vix"])}）。花得最狠的是 2020 年以后那三年半，不是平静的年份。来源：IDEA-085。</li>
<li><b>急跌之后，缩放比闸门更晚回来。</b>见底以后，缩放要 64 个交易日才把股票加回九成，闸门 40 天左右回到一半以上。来源：IDEA-087。</li>
</ul>
<h2>假设和局限</h2>
<ul>
<li><b>成本和成交：</b>闸门和 60/40 都扣了 IBKR 阶梯佣金和 5 个基点滑点，收盘定仓、次日开盘成交，每月调一次，闲钱放 SGOV 或 BIL。SPY 一次买入，含分红，没扣成本。</li>
<li><b>期权按交易所结算价算</b>，没有算买卖价差，真做只会更贵。只有 2010 年以后的数据，急跌只有三次。</li>
<li><b>“去掉 2008–09”是看完结果以后才算的</b>，用来理解结果，不能当成另一个检验。</li>
<li><b>判定用的线：</b>三张卡当时按事先通过概率 20% 判断，{saved("tail-hedge", "power_measured")["power_months"]:.0%} 和 {saved("vol_scale_6040", "power_measured")["power_months"]:.0%} 的两张没有开测试。12 月 13 日起新想法的线降到 10%。这两张不因此重开：期权保错了月份，缩放漏掉的和闸门一样，都是数据里看到的，和线无关。</li>
<li><b>现金利息有个小洞：</b>IDEA-085 的代码漏算了 {105} 天的利息，一年大约 5 个基点，每个对照都一样，夏普最多差 0.005，不改任何判断。</li>
</ul>
<p class="meta">数字和做法：同一文件夹的 share_data.py、share_page.py，三份 EDA 和正式测试的 reads.json。研究记录，不是投资建议。</p>
"""
    body = re.sub(r"\n(?=[^<\n])", "", body)
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape('股票大跌的三种便宜保险')}</title><style>{CSS}</style></head><body><main>{body}</main>"
        f'<script>const PLOTLY="{packed(get_plotlyjs())}",DATA="{packed(json.dumps(data, ensure_ascii=False))}";{JS}</script>'
        "</body></html>\n"
    )


CSS = """
body{font-family:system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;background:#f8fafc;color:#1f2937}
main{max-width:860px;margin:0 auto;padding:14px 16px 40px}
h1{font-size:23px;margin:8px 0 4px;text-wrap:balance}h2{font-size:19px;margin:34px 0 6px}
p,li{font-size:15px;line-height:1.75;margin:6px 0}ul,ol{padding-left:22px;margin:6px 0}
.lead{font-weight:600}.hint,.meta{color:#4b5563;font-size:13.5px}
figure{background:#fff;border:1px solid #e5e7eb;border-radius:8px;margin:8px 0;padding:8px;min-width:0}
figcaption{font-size:14px;font-weight:600;padding:2px 4px}.plot{width:100%}
.scroll{overflow-x:auto;margin:8px 0}
table{border-collapse:collapse;font-size:13.5px;background:#fff}th,td{border:1px solid #e5e7eb;padding:5px 9px;text-align:left}
th{background:#f1f5f9;font-weight:600;min-width:4em}td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td:first-child{min-width:7em}td.d{white-space:nowrap}tr.sum td{background:#fdf4ff}
button{font:inherit;font-size:14px;color:inherit;background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:7px 12px;cursor:pointer}
button[aria-pressed=true]{background:#1f2937;border-color:#1f2937;color:#fff}button:focus-visible{outline:2px solid #2563eb;outline-offset:2px}
.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.nb{white-space:nowrap}
@media(max-width:520px){table{font-size:12.5px}th,td{padding:4px 5px}th{min-width:2.7em}td:first-child{min-width:5.4em}}
"""

JS = """
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const phone = el => el.clientWidth < 520;
async function inflate(packed) {
  const bytes = Uint8Array.from(atob(packed), c => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
}
let D;
// when the window changes size Plotly takes the height of the box, not the layout's: pin the box first
async function draw(el, data, layout) {
  el.style.height = layout.height + 'px';
  await Plotly.react(el, data, {...layout, dragmode: phone(el) ? false : 'zoom'}, {responsive: true, doubleClick: 'reset',
    displaylogo: false, displayModeBar: phone(el) ? false : 'hover', modeBarButtonsToRemove: ['select2d', 'lasso2d', 'autoScale2d']});
}
function path(x, cash, k) {
  let v = 1, high = 1;
  const grown = [], under = [];
  for (let i = 0; i < cash.length; i++) {
    v *= 1 + cash[i] + k * x[i]; high = Math.max(high, v);
    grown.push(+v.toFixed(5)); under.push(+((v / high - 1) * 100).toFixed(3));
  }
  return [grown, under];
}
async function history(scale) {
  const s = D.streams, traces = [];
  for (const [key, [name, color, width]] of Object.entries(D.names)) {
    const [grown, under] = path(s[key], s.cash, D.scales[scale].k[key]), line = {color, width};
    traces.push({x: s.date, y: grown, name, legendgroup: key, line, mode: 'lines', hovertemplate: name + ' %{y:.3f}<extra></extra>'});
    traces.push({x: s.date, y: under, name, legendgroup: key, showlegend: false, line, mode: 'lines', yaxis: 'y2', hovertemplate: name + ' %{y:.1f}%<extra></extra>'});
  }
  traces.push({x: s.date, y: path(s.cash, s.cash, 0)[0], name: '现金', line: {color: '#9a9a9a', width: 1.2, dash: 'dot'}, mode: 'lines', hovertemplate: '现金 %{y:.3f}<extra></extra>'});
  await draw($('#history'), traces, {
    height: 540, margin: {l: 56, r: 14, t: 36, b: 34}, hovermode: 'x',
    font: {family: 'system-ui,-apple-system,"PingFang SC",sans-serif', size: 12, color: '#1f2937'}, paper_bgcolor: '#fff', plot_bgcolor: '#fff',
    legend: {orientation: 'h', x: 0, y: 1, yanchor: 'bottom'},
    shapes: [{type: 'line', yref: 'paper', y0: 0, y1: 1, x0: '2022-01-01', x1: '2022-01-01', line: {color: '#6b7280', width: 1, dash: 'dash'}}],
    xaxis: {type: 'date', anchor: 'y2', gridcolor: '#f1f5f9', hoverformat: '%Y-%m-%d'},
    yaxis: {type: 'log', domain: [.4, 1], tickvals: [.5, .6, .8, 1, 1.25, 1.5, 2, 3, 4, 6, 8], gridcolor: '#e7e7e7', title: {text: '1 元变成多少（对数刻度）', font: {size: 11}}},
    yaxis2: {domain: [0, .34], ticksuffix: '%', gridcolor: '#e7e7e7', title: {text: '离前高（普通刻度）', font: {size: 11}}},
  });
  $('#scale-note').textContent = D.scales[scale].note;
  $('#scale-table').innerHTML = D.scales[scale].table;
  for (const b of $$('#scales button')) b.setAttribute('aria-pressed', b.dataset.scale === scale);
}
async function start() {
  const [lib, data] = await Promise.all([inflate(PLOTLY), inflate(DATA)]);
  const script = document.createElement('script');
  script.textContent = lib; document.head.append(script);
  D = JSON.parse(data);
  for (const el of $$('.plot[data-fig]')) { const {data: traces, layout} = D.figures[el.dataset.fig]; await draw(el, traces, layout); }
  await history('maxdd');
  for (const b of $$('#scales button')) b.onclick = () => history(b.dataset.scale);
  document.body.dataset.ready = 1;
}
start().catch(err => { for (const el of $$('.plot')) el.textContent = '这张图需要 2023 年以后的浏览器（' + err + '）。同一文件夹的 share_report.md 里有静态图。'; });
"""


if __name__ == "__main__":
    out = HERE / "share_report.html"
    out.write_text(build(), encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size / 1024:,.0f} KB")
