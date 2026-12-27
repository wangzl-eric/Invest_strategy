"""Build the G250 data-exploration page from data/results.json.

2026-12-22, researcher bond-state (Claude). The page is Chinese and stays on this Mac: two of its 22 books read CME
futures curves. It is written to data/ beside this file (git-ignored) and copied to ``~/PA Investment/研究报告``.
Every number in the conclusion box and in a "说明什么" line is written with ``N()``, which tags it with the saved value
it came from; ``check_page.py`` reads the JSON again and compares.

Usage (repo root): PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_change-not-level/build_page.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
NAME = "2026-12-22_固定偏向还是变化_数据探索.html"
OUT = DATA / NAME
COPY = Path.home() / "PA Investment" / "研究报告" / NAME
J = json.loads((DATA / "results.json").read_text())
BY = J["by"]

BLUE, ORANGE, VIOLET, GREY, INK = "#2a78d6", "#eb6834", "#4a3aa7", "#b1b8c0", "#1f2328"
TRIO = ["tsmom_12_1_track_a", "ewmac_multi_track_a", "breakout_multi_track_a"]
BOOKS = {
    "auction_cycle_ts_idea074_rs3": "国债拍卖周期 074",
    "bab_equity_xs_idea008": "股票低贝塔 008",
    "breakout_multi_track_a": "多资产突破趋势",
    "commodity_carry_xs_idea053": "商品展期收益 053",
    "credit_equity_wedge_idea017": "信用与股票背离 017",
    "dollar_trend_idea051": "美元趋势 051",
    "duration_carry_ts_idea049": "久期利差·时序 049",
    "duration_carry_xs_idea049": "久期利差·截面 049",
    "ewmac_multi_track_a": "多资产均线趋势",
    "issuance_mix_xs_idea005": "国债发行结构 005",
    "lt_reversal_country_idea062": "国家股市长期反转 062",
    "oil_beta_diffusion_idea055": "油价贝塔扩散 055",
    "oil_shock_idea054": "油价冲击 054",
    "policy_path_zq_idea050": "政策利率路径 050",
    "rebalance_flow_6040_idea006": "60/40 再平衡资金流 006",
    "reserve_drain_idea016": "准备金抽水 016",
    "seasonality_xs_idea056": "季节性 056",
    "stock_bond_corr_regime_idea001": "股债相关状态 001",
    "stock_bond_hmm_regime_idea001": "股债隐状态模型 001",
    "trend_saturation_track_a_idea040": "趋势饱和 040",
    "tsmom_12_1_track_a": "多资产 12-1 动量",
    "vol_spike_idea052": "波动飙升后买股 052",
    "rp_trend_book_v1": "风险平价+趋势（策略池）",
    "sector_rotation_v1": "行业轮动（策略池，已退役）",
    "vol_conditioned_reversal_v1": "波动条件反转（策略池）",
}
ASSETS = dict(
    SPY="标普500",
    IWM="美国小盘股",
    EFA="发达市场股票",
    EEM="新兴市场股票",
    EWJ="日本股票",
    VGK="欧洲股票",
    INDA="印度股票",
    SHY="1-3年美债",
    IEI="3-7年美债",
    IEF="7-10年美债",
    TLT="20年以上美债",
    ZROZ="超长零息美债",
    TIP="通胀保值债",
    LQD="投资级公司债",
    HYG="高收益债",
    EMB="新兴市场美元债",
    GLD="黄金",
    SLV="白银",
    USO="原油",
    DBO="原油DBO",
    CPER="铜",
    DBA="农产品",
    GSG="商品指数",
    UNG="天然气",
    IWD="大盘价值股",
    IWN="小盘价值股",
    IWO="小盘成长股",
    QUAL="质量股",
    USMV="低波动股",
    EWA="澳大利亚股",
    EWC="加拿大股",
    EWG="德国股",
    EWH="香港股",
    EWI="意大利股",
    EWL="瑞士股",
    EWP="西班牙股",
    EWQ="法国股",
    EWS="新加坡股",
    EWT="台湾股",
    EWU="英国股",
    EWW="墨西哥股",
    EWY="韩国股",
    EWZ="巴西股",
    EZA="南非股",
    FXI="中国大盘股",
    EIDO="印尼股",
    KSA="沙特股",
    VNM="越南股",
    BIL="1-3月国库券",
    SGOV="0-3月国库券",
    XLB="原材料板块",
    XLC="通信板块",
    XLE="能源板块",
    XLF="金融板块",
    XLI="工业板块",
    XLK="科技板块",
    XLP="必需消费板块",
    XLRE="房地产板块",
    XLU="公用事业板块",
    XLV="医疗板块",
    XLY="可选消费板块",
)
EPISODE = {
    "2008-06..2009-02": "2008-06 至 2009-02 金融危机",
    "2011-07..09": "2011-07 至 09 欧债",
    "2018-10..12": "2018-10 至 12 抛售",
    "2020-02-20..04": "2020-02-20 至 04 疫情",
    "2022-01..10": "2022-01 至 10 加息",
}


# ----------------------------------------------------------------------------------------------- numbers and formatting
def value(path: str):
    """``by.<book>.change`` -> the saved value."""
    x, parts, i = J, path.split("."), 0
    while i < len(parts):
        if isinstance(x, list):
            x, i = x[int(parts[i])], i + 1
            continue
        for j in range(len(parts), i, -1):
            key = ".".join(parts[i:j])
            if key in x:
                x, i = x[key], j
                break
        else:
            raise KeyError(path)
    return x


def N(path: str, fmt: str = ".2f", scale: float = 1.0, unit: str = "") -> str:
    shown = format(value(path) * scale, fmt) + unit
    return f'<span data-src="{path}" data-fmt="{fmt}" data-scale="{scale}" data-unit="{unit}">{shown}</span>'


def S(path: str) -> str:
    return N(path, "+.2f")


def M(path: str) -> str:
    """A saved value already in percent, signed."""
    return N(path, "+.2f", unit="%")


def need(condition: bool, words: str) -> None:
    if not condition:
        raise AssertionError(
            f"the page's words do not match the saved results: {words}"
        )


def f2(x) -> str:
    return "—" if x is None or x != x else f"{x:+.2f}"


def f1(x) -> str:
    return "—" if x is None or x != x else f"{x:+.1f}"


def table(num, title, head, rows, how, means) -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>表 {num}　{title}</p><div class='wide'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody>"
        f"</table></div><p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def chart(num, title, fig, how, means, height, hover="closest") -> str:
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11, color=INK),
        margin=dict(l=8, r=10, t=30, b=50),
        height=height,
        legend=dict(orientation="h", y=1.0, x=0, yanchor="bottom"),
        hovermode=hover,
        bargap=0.25,
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"displaylogo": False, "responsive": True},
    )
    return (
        f"<p class='cap'>图 {num}　{title}</p>{div}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def books_sorted(key):
    return sorted(J["books"], key=key)


# --------------------------------------------------------------------------------------------------------------- parts
def head_box() -> str:
    for n in TRIO:
        b = BY[n]
        need(b["worst"]["change"]["bad"] > 0 > b["worst"]["change"]["other"], "trend")
        need(abs(b["fixed"]) > abs(b["change"]), "trend fixed larger")
        need(b["worst_slot"]["full"]["change"]["bad"] > 0, "trend under full tilt")
        need(b["slot"]["full_change"] < 0, "full tilt flips trend")
    t2 = [b["name"] for b in J["books"] if b["t_change"] >= 1.96]
    need(t2 == ["auction_cycle_ts_idea074_rs3"], "t>=2")
    need(BY["tsmom_12_1_track_a"]["sell_offs"]["positive"] == 2, "tsmom 2 of 5")
    need(
        all(BY[n]["sell_offs"]["positive"] == 5 for n in TRIO[1:]),
        "other trend books positive in all five",
    )
    need(J["d"]["n_change_positive"] - J["d"]["n_change_t2"] == 9, "nine more gain")
    need(0.9 < J["d"]["trio_share_fixed"] < 1, "nine tenths and more from the tilt")
    need(0.75 < J["d"]["trio_share_stock_bond"] < 0.85, "about eight tenths")
    need(0.05 < J["d"]["trio_share_metal_commodity"] < 0.15, "about one tenth")
    need(-25.5 < J["d"]["trio_y2009_min"] and J["d"]["trio_y2009_max"] < -13.5, "2009")
    d, x = "by.dollar_trend_idea051", "by.tsmom_12_1_track_a"
    return f"""<div class='box'><b>先看这里</b><ol><li><b>{N('d.n_books', '.0f')} 个策略里，靠换仓赚到钱、而且不太像碰巧的只有一个：国债拍卖周期。</b>另外 9 个换仓也赚了，但可能只是运气；其余的换仓是亏的。</li><li>三个趋势策略（跟着涨跌走的）夏普约 0.2。三个合起来，平均赚的钱九成多来自一直偏着拿的仓位，其中股票和债券约八成，黄金、白银和商品约一成；换仓的贡献接近零（{S('d.trio_change_min')} 到 {S('d.trio_change_max')}）。</li><li><b>但趋势策略的换仓像一份保险。</b>股市最差的那些月份（最差的一成），换仓每月赚 {M('d.trio_bad_change_min')} 到 {M('d.trio_bad_change_max')}；平时每月付出 0.2% 到 0.3%。扣掉交易成本，全部时间加起来大致打平（每年 {N(x + '.left_pct', '+.2f', unit='%')} 到 {N('by.breakout_multi_track_a.left_pct', '+.2f', unit='%')}）。去掉 2008 和 2020 两次危机，最差的月份里换仓仍然赚。这里只看最差的月份，和看整段时间的数不能直接比。</li><li><b>这份保险靠不住的地方：</b>五次大跌里，其中一个（12-1 动量）只有 2 次赚到；市场急反弹时还要还回去，2009 年全年三个的换仓部分各亏 14% 到 25%：年初大跌时还赚，3 月起急反弹时亏得更多。</li><li>美元趋势赚了钱（夏普 {S(d + '.sharpe')}），当初却没过：每天的排序对不对，平均下来接近没有本事。它的钱有 {N('d.dollar_best5_share', '.0f', 100, '%')} 来自最好的 5 个月。12 月 27 日更正：旧账把美元指数看早了几天，改正以前它也算“不太像碰巧”，现在不算了。</li><li>这一页只是把记录过的结果拆开看，没有新的检验，任何结论不变。</li></ol></div>"""


def section_how() -> str:
    top = next(a for a in BY["tsmom_12_1_track_a"]["top"] if a["asset"] == "SPY")
    return (
        f"""<h2 id='s1'>1　怎么拆</h2><p>一个策略赚的钱，有两种来法。一种是它长期多拿了某些东西，买了放着就行。另一种是它在对的时候换了仓位，这才是本事。</p><p>真实的例子：多资产 12-1 动量平均拿着占本金 {top['weight']:.1%} 的标普 500，标普每年涨 {top['asset_return']:.1f}%，光这一样每年就给它 {top['contribution']:.2f}%。这就是“一直拿着”赚的。总收益减掉所有这样的钱，剩下的就是“换仓”赚的。</p>"""
        + """<details><summary>公式和符号</summary><div class='formula'>平均收益 = Σ<sub>i</sub> (T<sub>i</sub>/T) · w̄<sub>i</sub> · r̄<sub>i</sub>　（固定）　+　Σ<sub>i</sub> (T<sub>i</sub>/T) · cov<sub>i</sub>(w, r)　（变化）<br>T<sub>i</sub> 是能持有资产 i 的天数，T 是总天数。两项都除以策略自己每年的波动，所以加起来正好是它总的夏普。</div><p class='cap'>符号说明</p><div class='wide'><table><thead><tr><th>符号</th><th>意思</th><th>单位</th></tr></thead><tbody><tr><td>w<sub>i,t</sub></td><td>第 t 天资产 i 占本金多少</td><td>倍本金</td></tr><tr><td>r<sub>i,t</sub></td><td>第 t 天资产 i 的收益（择时的策略减去现金利率，横向比较的策略不减）</td><td>%/天</td></tr><tr><td>w̄<sub>i</sub></td><td>资产 i 的平均仓位，只算能持有它的日子</td><td>倍本金</td></tr><tr><td>r̄<sub>i</sub></td><td>资产 i 的平均收益，只算能持有它的日子</td><td>%/年</td></tr><tr><td>cov<sub>i</sub>(w, r)</td><td>仓位高的日子收益是不是也高；正数就是换得对</td><td>%/年</td></tr></tbody></table></div></details>"""
    )


def section_main() -> str:
    order = books_sorted(lambda b: b["change"])
    names = [BOOKS[b["name"]] for b in order]
    fig = go.Figure()
    for key, label, color in (("fixed", "一直拿着", BLUE), ("change", "换仓", ORANGE)):
        fig.add_bar(
            y=names,
            x=[b[key] for b in order],
            orientation="h",
            name=label,
            marker=dict(color=color, line=dict(color="#fff", width=1)),
            hovertemplate="%{y}<br>" + label + " %{x:+.2f}<extra></extra>",
        )
    fig.add_scatter(
        y=names,
        x=[b["sharpe"] for b in order],
        mode="markers",
        name="一共",
        marker=dict(color=INK, size=8, line=dict(color="#fff", width=1.5)),
        hovertemplate="%{y}<br>一共 %{x:+.2f}<extra></extra>",
    )
    fig.update_layout(barmode="relative")
    fig.update_xaxes(
        title_text="夏普（每冒一份险每年赚多少）", zeroline=True, zerolinecolor="#57606a"
    )
    main = chart(
        1,
        "22 个策略：一直拿着赚了多少，换仓赚了多少",
        fig,
        "蓝条是一直拿着赚的，橙条是换仓赚的；向右是赚，向左是亏。黑点是两者加起来。越靠上，换仓赚得越多。",
        "最上面五个的钱主要来自换仓，其中只有一个不太像碰巧。趋势策略主要靠一直拿着。",
        680,
    )
    rows = []
    for b in reversed(order):
        h = b["halves"]
        rows.append(
            [
                BOOKS[b["name"]],
                f2(b["sharpe"]),
                f2(b["fixed"]),
                f"<b>{f2(b['change'])}</b>",
                f1(b["t_fixed"]) + ("*" if b["tilt_size"] < 0.2 else ""),
                f1(b["t_change"]),
                f"{b['cost_pct']:.2f}%",
                f2(b["left_pct"]) + "%",
                f2(b["left"]),
                b["half_life"],
                f"{f2(h['fixed'][0])} / {f2(h['fixed'][1])}",
                f"{f2(h['change'][0])} / {f2(h['change'][1])}",
                f"{b['vol']:.1f}%",
                f"{b['start'][:7]} 至 {b['end'][:7]}",
            ]
        )
    main += table(
        1,
        "22 个策略，一直拿着赚的和换仓赚的（夏普单位，换仓赚得多的在前）",
        [
            "策略",
            "一共",
            "一直拿着赚的",
            "换仓赚的",
            "t（一直拿着）",
            "t（换仓）",
            "交易成本/年",
            "换仓，扣成本后/年",
            "同左（夏普单位）",
            "仓位半衰期（天）",
            "一直拿着 前半/后半",
            "换仓 前半/后半",
            "波动",
            "时间",
        ],
        rows,
        "看第三列：换仓赚了多少。最后一列是扣掉交易成本以后还剩多少，每年百分之几。展开的大表里，t 超过 2 左右才算和零有区别；半衰期越短，换得越勤；带 * 的 t 不要看。",
        f"{N('d.n_books', '.0f')} 个里只有 {N('d.n_change_t2', '.0f')} 个的换仓看得清是赚的；试了这么多个，碰巧出一两个也不稀奇。拍卖周期扣掉成本，换仓每年只剩 {N('by.auction_cycle_ts_idea074_rs3.left_pct', '+.2f', unit='%')}。",
    )
    main = short(main, keep=[0, 2, 3, 7])
    return "<h2 id='s2'>2　22 个策略的结果</h2>" + main


def section_tilt() -> str:
    rows = []
    for b in books_sorted(lambda b: -abs(b["fixed"])):
        cells = [BOOKS[b["name"]], f2(b["fixed"]), f"{b['tilt_size']:.0%}"]
        for t in b["top"]:
            side = "多" if t["weight"] >= 0 else "空"
            cells.append(
                f"{side}{ASSETS[t['asset']]} {abs(t['weight']):.3f}<br><span class='kind'>它每年 "
                f"{t['asset_return']:+.1f}% → 贡献 {t['contribution']:+.2f}%</span>"
            )
        cells += [""] * (7 - len(cells))
        rows.append(cells)
    out = table(
        2,
        "每个策略平均拿得最多的四样，各赚了多少",
        ["策略", "一直拿着赚的", "一直拿着的占总仓位", "第 1", "第 2", "第 3", "第 4"],
        rows,
        "第三列接近 100%，说明几乎一直那样拿着；接近 0，说明换来换去，平均下来什么都不拿。",
        "一直拿着就能赚到的部分，不用策略，买了放着也行。",
    )
    out = f"<details><summary>点开看每个策略拿的是什么</summary>{out}</details>"
    six = books_sorted(lambda b: -abs(b["fixed"]))[:6]
    fig = make_subplots(
        rows=len(six),
        cols=1,
        vertical_spacing=0.06,
        subplot_titles=[f"{BOOKS[b['name']]}（一直拿着 {b['fixed']:+.2f}）" for b in six],
    )
    for i, b in enumerate(six, start=1):
        w = sorted(b["wbar"].items(), key=lambda kv: -abs(kv[1]))[:8]
        w = sorted(w, key=lambda kv: -kv[1])
        fig.add_bar(
            x=[ASSETS[a] for a, _ in w],
            y=[v for _, v in w],
            marker_color=BLUE,
            showlegend=False,
            hovertemplate="%{x}<br>平均仓位 %{y:+.3f}<extra></extra>",
            row=i,
            col=1,
        )
    out += chart(
        2,
        "最靠一直拿着的六个策略，平均都拿着什么",
        fig,
        "柱子向上是长期买着，向下是长期卖空，高度是占本金的几倍。每格的刻度不一样。",
        "趋势策略长期多拿的是股票、国债和公司债，这些东西这二十年本来就涨。",
        1250,
    )
    return "<h2 id='s3'>3　一直拿着的是什么</h2><p>大多数策略长期多拿的是短期国债、标普和高收益债。</p>" + out


def section_robust() -> str:
    rows = []
    for b in J["books"]:
        k, s = b["known"], b["slot"]
        flips = []
        for kind, label in (("share", "份额法"), ("full", "放大法")):
            if s[f"{kind}_sign_flip"]:
                flips.append(f"{label}：换仓变了正负")
            if s[f"{kind}_lead_flip"]:
                flips.append(f"{label}：谁大谁小反过来")
        rows.append(
            [
                BOOKS[b["name"]],
                f"{f2(b['fixed'])} / {f2(b['change'])}",
                f"{f2(k['total'])}：{f2(k['fixed_full'])} → {f2(k['fixed_known'])}",
                f"{f2(s['share_fixed'])} / {f2(s['share_change'])}",
                f"{f2(s['full_fixed'])} / {f2(s['full_change'])}",
                "；".join(flips) or "—",
            ]
        )
    return (
        "<h2 id='s4'>4　换一种算法，答案变不变</h2><p>三种算法都说趋势策略靠一直拿着赚钱。换仓的贡献是零还是负，要看用哪种算法。</p><details><summary>点开看三种算法的大表</summary>"
        + table(
            3,
            "“一直拿着”换三种算法（每格：一直拿着 / 换仓，夏普单位）",
            [
                "策略",
                "本页的算法",
                "当时可知：一共 ： 一直拿着（整段平均 → 到前一天）",
                "份额法",
                "放大法",
                "答案变没变",
            ],
            rows,
            "“当时可知”只用到前一天为止的平均仓位。“份额法”和“放大法”让一直拿着的那部分跟着当天的总仓位变大变小。最后一列写答案变没变。",
            "三种算法都说趋势策略靠一直拿着赚钱。换仓的贡献是零还是负，要看用哪种算法。",
        )
        + "</details>"
    )


def section_worst() -> str:
    order = books_sorted(lambda b: b["worst"]["change"]["bad"])
    names = [BOOKS[b["name"]] for b in order]
    fig = go.Figure()
    for key, label, color in (
        ("other", "其余月份", GREY),
        ("bad", "股市最差的一成月份", VIOLET),
    ):
        fig.add_bar(
            y=names,
            x=[b["worst"]["change"][key] for b in order],
            orientation="h",
            name=label,
            marker_color=color,
            hovertemplate="%{y}<br>" + label + " %{x:+.2f}%/月<extra></extra>",
        )
    fig.update_layout(barmode="group")
    fig.update_xaxes(
        title_text="换仓的平均月收益（% 本金）", zeroline=True, zerolinecolor="#57606a"
    )
    out = chart(
        3,
        "换仓在股市最差的月份赚多少，平时赚多少",
        fig,
        "紫条是标普 500 最差的一成月份里，换仓平均每月赚多少；灰条是其余月份。各策略冒的险不同，条的长短不能直接比。",
        "趋势策略的换仓在股市最差的月份赚得最多；油价冲击、趋势饱和、波动飙升后买股正好相反，出事时亏。",
        900,
    )
    rows = []
    for b in books_sorted(lambda b: -b["worst"]["change"]["bad"]):
        w, x = b["worst"], b["worst_ex_crisis"]
        rows.append(
            [
                BOOKS[b["name"]],
                w["n_bad"],
                f2(w["total"]["bad"]),
                f2(w["fixed"]["bad"]),
                f"<b>{f2(w['change']['bad'])}</b>",
                f"{f2(w['change']['bad_without_largest'])}（去掉 {w['change']['largest_month']}）",
                f"{w['change']['positive_share']:.0%}",
                f2(w["change"]["other"]),
                f2(x["change"]["bad"]),
                f2(x["total"]["bad"]),
            ]
        )
    out += table(
        4,
        "股市最差的一成月份，每个策略平均每月赚多少（占本金 %）",
        [
            "策略",
            "最差的有几个月",
            "整个策略",
            "一直拿着",
            "换仓",
            "换仓：去掉最大那个月",
            "换仓赚钱的月份占比",
            "换仓：其余月份",
            "去掉两段危机后 换仓",
            "去掉两段危机后 整个策略",
        ],
        rows,
        "看第三列。大表里的“两段危机”是 2008-06 到 2009-02 和 2020-02-20 到 04-30。",
        f"三个趋势策略各去掉赚得最多的那个月，换仓在最差的月份仍赚 {M('d.trio_bad_wo1_min')} 到 {M('d.trio_bad_wo1_max')}，不是靠一个月撑起来的。",
    )
    out = short(out, keep=[0, 3, 4, 7])
    return "<h2 id='s5'>5　出事的时候</h2>" + out


def section_selloffs() -> str:
    keys = list(EPISODE)
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        shared_yaxes="all",
        vertical_spacing=0.07,
        subplot_titles=[BOOKS[n] for n in TRIO],
    )
    for i, n in enumerate(TRIO, start=1):
        ep = BY[n]["episodes"]
        labels = [EPISODE[k] for k in keys]
        for key, label, color in (
            ("fixed", "一直拿着", BLUE),
            ("change", "换仓", ORANGE),
        ):
            fig.add_bar(
                x=labels,
                y=[ep[k][key] for k in keys],
                name=label,
                marker_color=color,
                legendgroup=key,
                showlegend=i == 1,
                hovertemplate="%{x}<br>" + label + " %{y:+.1f}%<extra></extra>",
                row=i,
                col=1,
            )
    fig.update_layout(barmode="group")
    out = chart(
        4,
        "三个趋势策略在五次大跌里各赚亏多少（占本金 %）",
        fig,
        "蓝是一直拿着的那部分，橙是换仓。三格刻度一样。",
        "2008 和 2022 这两次跌得久，换仓赚得多；2011、2018、2020 跌得快，换仓来不及，赚得少，12-1 动量还亏。",
        760,
    )
    shown = TRIO + [
        "dollar_trend_idea051",
        "auction_cycle_ts_idea074_rs3",
        "rp_trend_book_v1",
    ]
    rows = []
    for n in shown:
        b = BY[n]
        cells = [BOOKS[n]]
        for k in keys:
            e = b["episodes"].get(k)
            cells.append(
                "—"
                if e is None
                else f"<b>{f1(e['change'])}</b><br><span class='kind'>一直拿着 {f1(e['fixed'])}，合计 {f1(e['total'])}"
                f"{'' if e['full'] else '（不完整）'}</span>"
            )
        cells += [f1(b["sell_offs"]["sum"]), f1(b["sell_offs"]["without_best"])]
        rows.append(cells)
    out += table(
        5,
        "五次大跌，一次一次看（粗体是换仓，占本金 %）",
        ["策略"] + [EPISODE[k] for k in keys] + ["换仓合计", "去掉最大那次"],
        rows,
        "只有五次，很少。最后一列看是不是只靠某一次。",
        f"12-1 动量的换仓合计 {N('by.tsmom_12_1_track_a.sell_offs.sum', '+.1f', unit='%')} 基本来自 2022 一段；均线趋势和突破去掉最大那次仍有 "
        f"{N('by.ewmac_multi_track_a.sell_offs.without_best', '+.1f', unit='%')} 和 "
        f"{N('by.breakout_multi_track_a.sell_offs.without_best', '+.1f', unit='%')}。",
    )
    return "<h2 id='s6'>6　五次大跌逐次看</h2>" + out


def section_years() -> str:
    for n in ("dollar_trend_idea051", "auction_cycle_ts_idea074_rs3"):
        y = [v["change"] for v in BY[n]["yearly"].values()]
        need(sum(v > 0 for v in y) > 0.65 * len(y), "positive in most years")
    shown = TRIO + ["dollar_trend_idea051", "auction_cycle_ts_idea074_rs3"]
    fig = make_subplots(
        rows=len(shown),
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.045,
        subplot_titles=[BOOKS[n] for n in shown],
    )
    for i, n in enumerate(shown, start=1):
        y = BY[n]["yearly"]
        years = sorted(y)
        fig.add_bar(
            x=[int(k) for k in years],
            y=[y[k]["change"] for k in years],
            marker=dict(
                color=ORANGE,
                opacity=[1.0 if y[k]["days"] > 230 else 0.45 for k in years],
            ),
            customdata=[y[k]["days"] for k in years],
            showlegend=False,
            hovertemplate="%{x}：换仓 %{y:+.1f}%（%{customdata} 天）<extra></extra>",
            row=i,
            col=1,
        )
    return "<h2 id='s7'>7　换仓每年赚多少</h2>" + chart(
        5,
        "换仓每年赚亏多少（占本金 %）",
        fig,
        "一根柱是一年；颜色淡的不满一年。每格的刻度不一样。",
        (
            f"均线趋势和突破的换仓在 2008 年赚 {M('by.ewmac_multi_track_a.yearly.2008.change')}、"
            f"{M('by.breakout_multi_track_a.yearly.2008.change')}，2009 年全年又吐回 "
            f"{M('by.ewmac_multi_track_a.yearly.2009.change')}、{M('by.breakout_multi_track_a.yearly.2009.change')}；12-1 动量 2008 年只赚 "
            f"{M('by.tsmom_12_1_track_a.yearly.2008.change')}，2009 年亏 {M('by.tsmom_12_1_track_a.yearly.2009.change')}。"
            "2009 年年初股市还在跌，换仓还在赚；亏的是 3 月起的急反弹。下跌时赚的，急反弹时要还一部分。美元趋势和拍卖周期大多数年份为正。"
        ),
        1000,
    )


def section_loud() -> str:
    shown = ["dollar_trend_idea051", "auction_cycle_ts_idea074_rs3"] + TRIO
    rows = []
    for n in shown:
        big, loud = BY[n]["big"], BY[n]["loud"]
        rows.append(
            [
                BOOKS[n],
                f2(big["change_sharpe"]),
                f2(big["without_best5"]),
                f2(big["without_best_worst5"]),
                f"{big['positive_share']:.0%}",
                f"{loud['loud_mean']:+.2f} / {loud['quiet_mean']:+.2f}",
                "、".join(f"{m} {v:+.1f}%" for m, v in big["best5"]),
            ]
        )
    need(
        BY["dollar_trend_idea051"]["recorded"]["failed"]
        == ["fdr", "baselines", "half_life"],
        "the three checks that 051 did not meet",
    )
    return (
        "<h2 id='s8'>8　美元趋势赚了钱，为什么还是没过</h2>"
        "<p>当初没过，三项不合格：试过太多次以后不够显著、没赢过简单做法、信号消失太快。检验看的是每天排序对不对，每天分量一样；"
        "赚的钱主要来自波动大的日子。所以赚了钱和没过，可以同时发生。</p>"
        + short(
            table(
                6,
                "换仓的钱是不是只来自几个大月份（夏普单位）",
                [
                    "策略",
                    "换仓赚的",
                    "去掉最好 5 个月",
                    "最好最差各去 5 个月",
                    "赚钱的月份占比",
                    "波动最大的一成月份 / 其余月份（%/月）",
                    "最好的 5 个月",
                ],
                rows,
                "去掉最好的 5 个月，还剩多少。",
                "美元趋势去掉最好的 5 个月，就几乎不剩了；好坏各去掉 5 个月，还剩大半。平静的月份也在赚，只是少。",
            ),
            keep=[0, 1, 2, 3],
        )
    )


def section_pool() -> str:
    rows = []
    for b in J["pool"]:
        rows.append(
            [
                BOOKS[b["name"]],
                f2(b["sharpe"]),
                f2(b["fixed"]),
                f"<b>{f2(b['change'])}</b>",
                f1(b["t_change"]),
                f"{b['cost_pct']:.2f}%",
                f2(b["left"]),
                f2(b["known"]["fixed_known"]),
                f2(b["worst"]["total"]["bad"]),
                f2(b["worst"]["change"]["bad"]),
                f2(b["worst"]["change"]["other"]),
                f"{b['start'][:7]} 至 {b['end'][:7]}",
            ]
        )
    runs = "；".join(f"{BOOKS[b['name']]} {b['run_id']}" for b in J["pool"])
    return (
        "<h2 id='s9'>9　策略池里的三个</h2>"
        + short(
            table(
                7,
                "策略池里的三个，同样拆开（夏普单位）",
                [
                    "策略",
                    "一共",
                    "一直拿着赚的",
                    "换仓赚的",
                    "t（换仓）",
                    "成本/年",
                    "换仓，扣成本后",
                    "当时可知的一直拿着",
                    "最差月份 整个策略 %",
                    "最差月份 换仓 %",
                    "其余月份 换仓 %",
                    "时间",
                ],
                rows,
                "前四列和表 1 一样。行业轮动几乎满仓买股票，所以股市大跌时它也大跌。",
                f"风险平价加趋势，一直拿着 {S('by.rp_trend_book_v1.fixed')}，换仓 {S('by.rp_trend_book_v1.change')}。行业轮动几乎全靠一直拿着。波动条件反转靠换仓（{S('by.vol_conditioned_reversal_v1.change')}），扣掉成本就亏了（{S('by.vol_conditioned_reversal_v1.left')}）。",
            ),
            keep=[0, 2, 3, 6],
        )
        + "<p>底仓没有保存每天的仓位，所以没放进来。</p>"
        f"<details><summary>用的是哪几次运行</summary><p>{runs}</p></details>"
    )


def section_next() -> str:
    kmpv = "https://research-api.cbs.dk/ws/files/57294842/lasse_heje_pedersen_et_al_carry_acceptedmanuscript.pdf"
    hm = "https://econpapers.repec.org/RePEc:oup:qjecon:v:134:y:2019:i:1:p:397-450"
    return (
        "<h2 id='s10'>10　一个想法（还没有做）</h2>"
        "<p>只要趋势策略的换仓那部分，当作一份保险加在底仓上，看最深跌多少有没有变浅。道理是：市场跌得久，趋势策略会跟着减仓；代价是平时来回震荡的月份要付一点钱。趋势跟踪在极端行情里表现好，文献里早有（<a href='{mop}'>Moskowitz、Ooi、Pedersen 2012</a>）。担心的是：扣掉成本，这份保险平时是亏的。</p>"
        f"<details><summary>别人做过的类似拆法</summary><p>相关做法：<a href='{kmpv}'>Koijen、Moskowitz、Pedersen、Vrugt《Carry》</a>比较了按长期平均利差排序、一直不变的策略，并分开讨论收益预测里的"
        f"被动和动态部分，还提到 Hassan 和 Mano 把外汇套息拆成静态和动态两部分（<a href='{hm}'>Hassan、Mano 2019</a>，只看了摘要）。"
        "本页的协方差拆法是同一类思路，不是照搬哪一篇的公式。</p></details>"
    )


def section_method() -> str:
    need(J["d"]["largest_gross_error"] < 1e-12, "positions rebuild the record")
    need(J["d"]["largest_method_diff"] < 1e-12, "the second method agrees")
    return "<h2 id='s11'>11　要小心什么</h2><ol><li>这些数据全部看过了，这一页的发现要在没看过的数据上才算数。</li><li>最差的一成月份只有二三十个，样本小。</li><li>“一直拿着”用的是整段时间的平均仓位，当时并不知道；第 4 节给了当时就知道的算法。</li></ol><details><summary>怎么算的，出处</summary><p>研究编号 G250。22 个策略每天的仓位从保存的步骤重建，重算和记录完全一致；用第二种算法再算一遍，结果一样。策略池里的三个用保存的实际仓位和价格重算，和记录的差只剩成本和现金利息。有两个策略用到交易所期货价格，所以整页只在本机看。各次运行都不晚于 2025-09-30。</p></details>"


def main() -> None:
    old = OUT.read_text() if OUT.exists() else ""
    lead = re.search(r"<section id=\"lead-note\"[\s\S]*?</section>", old)
    css = (
        "body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:1080px;margin:16px auto;padding:0 14px;color:#1f2328;line-height:1.65;overflow-wrap:anywhere;background:#fff}"
        "h1{font-size:1.35em}h2{font-size:1.18em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}"
        ".wide{overflow-x:auto;-webkit-overflow-scrolling:touch}table{border-collapse:collapse;width:100%;margin:6px 0;font-size:.85em}"
        "th,td{border:1px solid #d0d7de;padding:4px 7px;text-align:left;vertical-align:top;overflow-wrap:normal;min-width:4em}th{background:#f6f8fa}"
        "td:first-child,th:first-child{position:sticky;left:0;background:#f6f8fa;min-width:7em}"
        ".cap{font-weight:600;margin:16px 0 2px}.kind{color:#57606a;font-size:.85em}.how,.means{font-size:.92em;margin:3px 0}"
        ".box{border-left:4px solid #0969da;background:#f0f6ff;padding:8px 14px;margin:12px 0}.formula{background:#f6f8fa;padding:8px 12px;margin:8px 0;overflow-x:auto}"
        ".plotly-graph-div{max-width:100%}"
    )
    parts = [
        head_box(),
        section_how(),
        section_main(),
        section_tilt(),
        section_robust(),
        section_worst(),
        section_selloffs(),
        section_years(),
        section_loud(),
        section_pool(),
        section_next(),
        section_method(),
    ]
    title = "22 个旧策略赚的钱，是靠会换仓，还是只靠一直拿着？多半是一直拿着"
    html = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{title}</title><style>{css}</style>{plotly_script()}</head><body><h1>{title}</h1>"
        f"{lead.group(0) if lead else ''}<p class='kind'>探索 · "
        f"{J['made']} · 只在本机看</p>" + "\n".join(parts) + "</body></html>"
    )
    for path in (OUT, COPY):
        path.parent.mkdir(exist_ok=True)
        path.write_text(html + "\n")
        print("wrote", path, f"{len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
