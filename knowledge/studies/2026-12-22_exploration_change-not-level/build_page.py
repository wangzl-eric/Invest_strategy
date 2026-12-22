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
    "rp_trend_book_v1": "风险平价+趋势（池）",
    "sector_rotation_v1": "行业轮动（池，已退役）",
    "vol_conditioned_reversal_v1": "波动条件反转（池）",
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
    need(sorted(t2) == ["auction_cycle_ts_idea074_rs3", "dollar_trend_idea051"], "t>=2")
    need(BY["tsmom_12_1_track_a"]["sell_offs"]["positive"] == 2, "tsmom 2 of 5")
    need(
        all(BY[n]["sell_offs"]["positive"] == 5 for n in TRIO[1:]),
        "other trend books positive in all five",
    )
    d, x = "by.dollar_trend_idea051", "by.tsmom_12_1_track_a"
    return (
        "<div class='box'><b>结论（先看这里）</b><ol>"
        f"<li>{N('d.n_books', '.0f')} 本账本里，变化部分为正的有 {N('d.n_change_positive', '.0f')} 本，变化部分的 t 到 1.96 以上的只有 "
        f"{N('d.n_change_t2', '.0f')} 本：国债拍卖周期 074 和美元趋势 051。</li>"
        f"<li>三本趋势账本平均赚的钱几乎全是固定偏向：固定 {S('d.trio_fixed_min')} 到 {S('d.trio_fixed_max')}（夏普单位），"
        f"变化 {S('d.trio_change_min')} 到 {S('d.trio_change_max')}。</li>"
        "<li><b>最重要的发现：</b>趋势账本的变化部分在股市最差 10% 的月份平均每月赚 "
        f"{M('d.trio_bad_change_min')} 到 {M('d.trio_bad_change_max')}，其余月份每月 {M('d.trio_other_change_min')} 到 "
        f"{M('d.trio_other_change_max')}。平时付一点，出事时赚。整本账在那些月份是 {M('d.trio_bad_total_min')} 到 "
        f"{M('d.trio_bad_total_max')}。拿掉 2008 和 2020 两段危机后，变化部分在最差月份仍是 {M('d.trio_exc_change_min')} 到 "
        f"{M('d.trio_exc_change_max')}。扣交易成本后，变化部分全期每年 {N(x + '.left_pct', '+.2f', unit='%')}（12-1 动量）到 "
        f"{N('by.breakout_multi_track_a.left_pct', '+.2f', unit='%')}（突破），所以这份“保险”并不免费。</li>"
        "<li><b>这条的弱处：</b>五次大跌逐次看，12-1 动量的变化部分只有 2 次为正，合计 "
        f"{N(x + '.sell_offs.sum', '+.1f', unit='%')}，去掉最大那次变成 {N(x + '.sell_offs.without_best', '+.1f', unit='%')}；"
        "另外两本五次全正。急反弹时还要还回去：2009 年三本的变化部分亏 "
        f"{M('d.trio_y2009_max')} 到 {M('d.trio_y2009_min')}。固定偏向换一种算法（见第 4 节），整段的变化部分变成负的（"
        f"{S('d.trio_full_change_min')} 到 {S('d.trio_full_change_max')}），但最差月份里仍然为正（"
        f"{M('d.trio_full_bad_change_min')} 到 {M('d.trio_full_bad_change_max')}）。</li>"
        f"<li>美元趋势 051 收益为正（夏普 {S(d + '.sharpe')}）却判了失败（记录的 IC {N(d + '.recorded.ic', '+.3f')}，t "
        f"{S(d + '.recorded.ic_t')}）。最好的 5 个月给了变化部分总和的 {N('d.dollar_best5_share', '.0f', 100, '%')}，去掉后变化部分从 "
        f"{S(d + '.big.change_sharpe')} 降到 {S(d + '.big.without_best5')}；但最好和最差各去掉 5 个月还有 "
        f"{S(d + '.big.without_best_worst5')}。“钱只来自几个大月份”只说对了一部分。</li>"
        "<li>这是对已记录结果的拆分：没有新筛选、没有新试验，任何结论不变。全部数据都看过了，只能当线索。</li>"
        "</ol></div>"
    )


def section_how() -> str:
    b = BY["tsmom_12_1_track_a"]
    top = b["top"][0]
    rows = [
        ["w<sub>i,t</sub>", "第 t 天资产 i 的持仓", "账本当天实际持有的仓位（总仓位约 1）", "倍本金", "—"],
        ["r<sub>i,t</sub>", "第 t 天资产 i 的收益", "时序账本和池账本用超过现金利率的部分，截面账本用原收益", "%/天", "—"],
        [
            "w̄<sub>i</sub>",
            "w 加横线",
            "资产 i 在能持有它的那些天里的平均仓位：固定偏向",
            "倍本金",
            f"{ASSETS[top['asset']]} {top['weight']:+.3f}（多资产 12-1 动量）",
        ],
        [
            "固定",
            "",
            "w̄ 一直拿着能赚到的钱",
            "%/年 ÷ 账本波动",
            f"{b['fixed']:+.2f}",
        ],
        [
            "变化",
            "",
            "总收益减固定：仓位高低和之后收益配得好不好",
            "%/年 ÷ 账本波动",
            f"{b['change']:+.2f}",
        ],
        ["总夏普", "", "固定 + 变化（未扣交易成本）", "年化", f"{b['sharpe']:+.2f}"],
    ]
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    example = [
        ["第 1 天", "+1", "+2%", "+1", "+1%", "+3%"],
        ["第 2 天", "+1", "−1%", "0", "−1%", "−1%"],
        ["第 3 天", "+1", "+3%", "−1", "−1%", "+4%"],
        ["平均", "+1", "+1.33%", "0", "−0.33%", "+2%"],
    ]
    eb = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in example
    )
    return (
        "<h2 id='s1'>1　怎么拆</h2>"
        "<p>问题：一本账赚的钱，是因为它长期偏着拿某些东西（比如一直多一点债券），还是因为它在对的时候换了仓位？"
        "前者不需要信号，买了放着就行；后者才是信号的本事。</p>"
        "<div class='formula'>平均收益 = Σ<sub>i</sub> (T<sub>i</sub>/T) · w̄<sub>i</sub> · r̄<sub>i</sub>　（固定）"
        "　+　Σ<sub>i</sub> (T<sub>i</sub>/T) · cov<sub>i</sub>(w, r)　（变化）<br>"
        "T<sub>i</sub> 是能持有资产 i 的天数，T 是账本总天数。两项都除以账本自己的年化波动，所以加起来正好是总夏普。</div>"
        "<p class='cap'>符号说明</p><div class='wide'><table><thead><tr><th>符号</th><th>读法</th><th>意思</th><th>单位</th>"
        f"<th>例子（真实数据）</th></tr></thead><tbody>{body}</tbody></table></div>"
        "<p class='cap'>手算例子（示意数字，不是真实数据）：两个资产，三天</p><div class='wide'><table><thead><tr><th></th>"
        "<th>A 仓位</th><th>A 收益</th><th>B 仓位</th><th>B 收益</th><th>当天总收益</th></tr></thead>"
        f"<tbody>{eb}</tbody></table></div>"
        "<p>固定 = A 的平均仓位 1 × A 的平均收益 1.33% + B 的平均仓位 0 × (−0.33%) = 1.33%。变化 = 总平均 2% − 1.33% = 0.67%。"
        "这 0.67% 全来自 B：第 1 天多（B 涨 1%），第 3 天空（B 跌 1%）。A 从头拿到尾，没有变化部分。</p>"
    )


def section_main() -> str:
    order = books_sorted(lambda b: b["change"])
    names = [BOOKS[b["name"]] for b in order]
    fig = go.Figure()
    for key, label, color in (("fixed", "固定偏向", BLUE), ("change", "变化", ORANGE)):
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
        name="总夏普",
        marker=dict(color=INK, size=8, line=dict(color="#fff", width=1.5)),
        hovertemplate="%{y}<br>总夏普 %{x:+.2f}<extra></extra>",
    )
    fig.update_layout(barmode="relative")
    fig.update_xaxes(
        title_text="夏普单位（年化收益 ÷ 账本波动）", zeroline=True, zerolinecolor="#57606a"
    )
    main = chart(
        1,
        "22 本账本：固定偏向和变化各贡献多少（按变化部分排序）",
        fig,
        "蓝条是固定偏向，橙条是变化，正的向右、负的向左；黑点是两者之和（总夏普）。越靠上变化部分越大。",
        "最上面五本的钱主要来自换仓（其中只有 074、051 两本 t 到 1.96 以上）；趋势账本和久期利差·时序主要靠一直拿着。变化部分为负的账本，换仓本身在亏钱。",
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
        "22 本账本的拆分（按变化部分从大到小）",
        [
            "账本",
            "总夏普",
            "固定",
            "变化",
            "t 固定",
            "t 变化",
            "交易成本/年",
            "变化扣成本/年",
            "同左（夏普单位）",
            "仓位半衰期（天）",
            "固定 前半/后半",
            "变化 前半/后半",
            "账本波动",
            "区间",
        ],
        rows,
        "t 用月度收益加总、Newey-West。t 超过 2 左右才算和 0 有区别。半衰期是仓位偏离平均后衰减到一半要几天，越短换得越勤。"
        "带 * 的账本固定偏向接近于零（固定部分很小），它的 t 固定不要看。固定偏向用的是整段平均，当时并不知道。",
        f"{N('d.n_books', '.0f')} 本里只有 {N('d.n_change_t2', '.0f')} 本的变化部分 t 到 1.96 以上，试过的账本有这么多，单看 t=2 并不稀奇。"
        f"拍卖周期扣成本后变化部分只剩每年 {N('by.auction_cycle_ts_idea074_rs3.left_pct', '+.2f', unit='%')}。",
    )
    return "<h2 id='s2'>2　22 本账本的结果</h2>" + main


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
        "固定偏向长什么样：平均仓位最大的四个资产，各自赚了多少",
        ["账本", "固定", "固定偏向占总仓位", "第 1", "第 2", "第 3", "第 4"],
        rows,
        "“固定偏向占总仓位”是平均仓位绝对值之和除以平均总仓位：接近 100% 说明几乎一直那样拿着，接近 0 说明多空换来换去、平均下来什么都不拿。"
        "贡献 = 平均仓位 × 该资产的平均收益（按能持有的天数折算）。",
        "固定部分大的账本，可以直接问一句：把这几个资产按这个比例买了放着，不要信号，行不行？",
    )
    six = books_sorted(lambda b: -abs(b["fixed"]))[:6]
    fig = make_subplots(
        rows=len(six),
        cols=1,
        vertical_spacing=0.06,
        subplot_titles=[f"{BOOKS[b['name']]}（固定 {b['fixed']:+.2f}）" for b in six],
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
        "固定偏向最大的六本账：平均仓位（每本最多画 8 个资产）",
        fig,
        "柱子向上是长期做多，向下是长期做空，高度是平均占本金的倍数。每格自己一个纵轴。",
        "趋势账本的固定偏向大体是长期做多股票、债券和信用，这些资产这二十年本来就涨。",
        1250,
    )
    return "<h2 id='s3'>3　固定偏向是什么</h2>" + out


def section_robust() -> str:
    rows = []
    for b in J["books"]:
        k, s = b["known"], b["slot"]
        flips = []
        for kind, label in (("share", "份额法"), ("full", "放大法")):
            if s[f"{kind}_sign_flip"]:
                flips.append(f"{label}变化变号")
            if s[f"{kind}_lead_flip"]:
                flips.append(f"{label}大小关系反过来")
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
    return "<h2 id='s4'>4　换一种“固定偏向”的算法，答案变不变</h2>" + table(
        3,
        "当时就知道的固定偏向，和另外两种算法",
        [
            "账本",
            "主算法 固定/变化",
            "当时可知（同一段日子）：总 ： 整段平均的固定 → 到前一天平均的固定",
            "份额法 固定/变化",
            "放大法 固定/变化",
            "翻不翻",
        ],
        rows,
        "当时可知：固定偏向改用到前一天为止的平均仓位（至少 252 天后才开始算，所以总数和主算法的区间不同）。"
        "份额法：固定偏向按当天可买的资产均分，规模跟着账本当天的总仓位走。放大法：同一个方向，但放大到固定偏向的总仓位等于账本当天的总仓位；"
        "固定偏向接近零的账本被放大很多倍，这一列对它们没有意义。",
        f"趋势账本“当时可知”的固定部分是 {S('d.trio_known_min')} 到 {S('d.trio_known_max')}，比整段平均的 "
        f"{S('d.trio_known_full_min')} 到 {S('d.trio_known_full_max')} 小一些。份额法下它们的变化部分仍约等于零（"
        f"{S('d.trio_share_change_min')} 到 {S('d.trio_share_change_max')}），放大法下变成负的。所以“趋势账本靠固定偏向赚钱”三种算法都成立，"
        "“变化部分正好是零”这一点依赖算法。",
    )


def section_worst() -> str:
    order = books_sorted(lambda b: b["worst"]["change"]["bad"])
    names = [BOOKS[b["name"]] for b in order]
    fig = go.Figure()
    for key, label, color in (
        ("other", "其余月份", GREY),
        ("bad", "股市最差 10% 的月份", VIOLET),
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
        title_text="变化部分的平均月收益（% 本金）", zeroline=True, zerolinecolor="#57606a"
    )
    out = chart(
        3,
        "变化部分：股市最差 10% 的月份 和 其余月份",
        fig,
        "紫条是标普 500 当月收益排在最差 10% 的那些月里，账本变化部分平均每月赚多少；灰条是其余月份。各账本波动不同（表 1），条长不能直接当风险比较。",
        "趋势账本和美元趋势的变化部分在股市最差的月份赚得最多；油价冲击、趋势饱和、波动飙升后买股正好相反，出事时亏。",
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
        "股市最差 10% 的月份（平均每月 % 本金）",
        [
            "账本",
            "最差月数",
            "整本账",
            "固定",
            "变化",
            "变化：去掉最大那个月",
            "变化为正的月份占比",
            "变化：其余月份",
            "拿掉两段危机后 变化",
            "拿掉两段危机后 整本账",
        ],
        rows,
        "两段危机指 2008-06 至 2009-02 和 2020-02-20 至 04-30，拿掉后重新挑最差 10% 的月份。",
        f"三本趋势账本去掉各自最大的那个月，变化部分在最差月份仍有 {M('d.trio_bad_wo1_min')} 到 {M('d.trio_bad_wo1_max')}。"
        "这不是一个月撑起来的。",
    )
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
            ("fixed", "固定偏向", BLUE),
            ("change", "变化", ORANGE),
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
        "三本趋势账本在五次大跌里（整段合计，% 本金）",
        fig,
        "每次大跌两根柱：蓝是固定偏向那部分在这段时间赚亏多少，橙是变化部分。三格同一纵轴。",
        "固定偏向五次里大多在亏，变化部分在 2008 和 2022 这两段长下跌里赚得多；短而急的下跌（2011、2018、2020）赚得少，"
        "12-1 动量还会亏。它换仓慢，来不及。",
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
                else f"<b>{f1(e['change'])}</b><br><span class='kind'>固定 {f1(e['fixed'])}，合计 {f1(e['total'])}"
                f"{'' if e['full'] else '（不完整）'}</span>"
            )
        cells += [f1(b["sell_offs"]["sum"]), f1(b["sell_offs"]["without_best"])]
        rows.append(cells)
    out += table(
        5,
        "五次大跌逐次（粗体是变化部分，% 本金）",
        ["账本"] + [EPISODE[k] for k in keys] + ["变化合计", "去掉最大那次"],
        rows,
        "只有五次，样本很小。“去掉最大那次”看结论是不是靠某一次。",
        f"12-1 动量的变化合计 {N('by.tsmom_12_1_track_a.sell_offs.sum', '+.1f', unit='%')} 基本来自 2022 一段；均线趋势和突破去掉最大那次仍有 "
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
            hovertemplate="%{x}：变化 %{y:+.1f}%（%{customdata} 天）<extra></extra>",
            row=i,
            col=1,
        )
    return "<h2 id='s7'>7　变化部分逐年</h2>" + chart(
        5,
        "变化部分逐年合计（% 本金）",
        fig,
        "一根柱是一年里变化部分赚亏的合计；颜色淡的年份不满一年。每格自己一个纵轴。",
        (
            f"均线趋势和突破的变化部分在 2008 年赚 {M('by.ewmac_multi_track_a.yearly.2008.change')}、"
            f"{M('by.breakout_multi_track_a.yearly.2008.change')}，2009 年反弹时又吐回 "
            f"{M('by.ewmac_multi_track_a.yearly.2009.change')}、{M('by.breakout_multi_track_a.yearly.2009.change')}；12-1 动量 2008 年只赚 "
            f"{M('by.tsmom_12_1_track_a.yearly.2008.change')}，2009 年亏 {M('by.tsmom_12_1_track_a.yearly.2009.change')}。"
            "下跌时赚的，急反弹时要还一部分。美元趋势和拍卖周期大多数年份为正。"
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
    d = "by.dollar_trend_idea051"
    failed = "、".join(BY["dollar_trend_idea051"]["recorded"]["failed"])
    return (
        "<h2 id='s8'>8　美元趋势 051 为什么收益为正却失败</h2>"
        f"<p>记录的判定是 FAIL，没过的检查：{failed}。IC 是每天信号排序和之后收益排序的相关，每天分量一样；收益则让大波动的日子分量更重。"
        "两个数可以同时成立。</p>"
        + table(
            6,
            "变化部分靠不靠少数大月份",
            [
                "账本",
                "变化（夏普单位）",
                "去掉最好 5 个月",
                "最好最差各去 5 个月",
                "正收益月份占比",
                "资产波动最大 10% 的月 / 其余月（%/月）",
                "最好的 5 个月",
            ],
            rows,
            "“资产波动最大的月份”按账本自己那些资产当月涨跌幅的大小来分，是同一个月里看的，不能用来事先挑月份。",
            f"051 在波动最大的 10% 月份变化部分平均每月 {N(d + '.loud.loud_mean', '+.2f', unit='%')}，其余月份 "
            f"{N(d + '.loud.quiet_mean', '+.2f', unit='%')}；大月份占变化总和 {N(d + '.loud.loud_share', '.0f', 100, '%')}。"
            "安静月份也在赚，只是少。",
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
                f"{b['run_id']}，{b['start'][:7]} 至 {b['end'][:7]}",
            ]
        )
    left = "；".join(f"{a}（{b}）" for a, b in J["left_out"])
    return (
        "<h2 id='s9'>9　策略池里的账本</h2>"
        + table(
            7,
            "有保存每日仓位的三本池账本，同样拆法",
            [
                "账本",
                "总夏普",
                "固定",
                "变化",
                "t 变化",
                "成本/年",
                "变化扣成本（夏普单位）",
                "当时可知的固定",
                "最差月份 整本账 %",
                "最差月份 变化 %",
                "其余月份 变化 %",
                "用的运行",
            ],
            rows,
            "总夏普是超过现金利率、未扣成本的部分。行业轮动几乎满仓做多板块，最差月份整本账大亏是股票本身。",
            f"风险平价+趋势的固定偏向占 {S('by.rp_trend_book_v1.fixed')}、变化 {S('by.rp_trend_book_v1.change')}；行业轮动基本全是固定偏向（变化 "
            f"{S('by.sector_rotation_v1.change')}）；波动条件反转的钱在变化部分（{S('by.vol_conditioned_reversal_v1.change')}），扣成本后 "
            f"{S('by.vol_conditioned_reversal_v1.left')}。",
        )
        + f"<p>没有放进来的：{left}。没有重跑任何东西。</p>"
    )


def section_next() -> str:
    mop = "https://econpapers.repec.org/article/eeejfinec/v_3a104_3ay_3a2012_3ai_3a2_3ap_3a228-250.htm"
    kmpv = "https://research-api.cbs.dk/ws/files/57294842/lasse_heje_pedersen_et_al_carry_acceptedmanuscript.pdf"
    hm = "https://econpapers.repec.org/RePEc:oup:qjecon:v:134:y:2019:i:1:p:397-450"
    return (
        "<h2 id='s10'>10　一个想法，和一条建议（要不要做由研究主管定）</h2>"
        "<p><b>想法（角色：风险控制）：</b>只把趋势账本的变化部分当一条保险腿（仓位 = 当天仓位 − 它自己到前一天的平均仓位），叠在基础账本上，"
        "和同样波动、同样股票敞口的对照比最大回撤和 Calmar。经济上：趋势在长下跌里跟着减仓和做空，付钱的是平时来回震荡的月份。"
        f"趋势跟踪在极端行情里表现好，文献里早有（<a href='{mop}'>Moskowitz、Ooi、Pedersen 2012</a>），新的只是把固定偏向拿掉以后再看。"
        "<b>没看过的数据：</b>2025-09-30 之后的留出期（只能用一次）；以及 ETF 出现以前的期货数据（保留窗口和签字范围内能不能用，由研究主管定）。"
        "风险：扣成本后这条腿平时是亏的，12-1 动量版本尤其明显。</p>"
        "<p><b>建议（只是显示，不改门槛）：</b>以后筛选报告里加一行“固定 / 变化”，一眼看出收益是不是买了放着就有。</p>"
        f"<p>相关做法：<a href='{kmpv}'>Koijen、Moskowitz、Pedersen、Vrugt《Carry》</a>比较了按长期平均 carry 排序的静态策略，并分开讨论收益预测里的"
        f"被动和动态部分，还提到 Hassan 和 Mano 把外汇套息拆成静态和动态两部分（<a href='{hm}'>Hassan、Mano 2019</a>，全文我没有打开，只看了摘要）。"
        "本页的协方差拆法是同一类思路，不是照搬哪一篇的公式。</p>"
    )


def section_method() -> str:
    return (
        "<h2 id='s11'>11　怎么做的、局限</h2><ol>"
        "<li><b>仓位：</b>22 本的每日仓位从各自保存的步骤重建（含不交易带和两天滞后），和记录的毛收益逐日相差不超过 "
        f"{J['d']['largest_gross_error']:.0e}。</li>"
        "<li><b>第二种算法：</b>按资产用平均仓位×平均收益、协方差重算固定和变化，和主算法相差不超过 "
        f"{J['d']['largest_method_diff']:.0e}。</li>"
        "<li><b>池账本：</b>用保存的实际仓位和价格重算（次日开盘执行的账本分成隔夜和日内两段）；和记录净收益的差只剩成本和现金利息。</li>"
        "<li><b>最差 10% 月份：</b>每本账在自己的区间里挑标普 500 最差的月份，约二三十个月，是小样本。</li>"
        "<li><b>局限：</b>固定偏向用了整段平均（第 4 节给了当时可知的版本）；这些数据全部看过，本页任何发现都要在没看过的数据上才算数；"
        "没有按事先可知的任何变量去分之后的收益。</li>"
        "<li><b>数据截止：</b>各次运行自己的截止日，全部不晚于 2025-09-30。</li></ol>"
    )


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
    title = "固定偏向还是变化：22 本账本的钱从哪来"
    html = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{title}</title><style>{css}</style>{plotly_script()}</head><body><h1>{title}</h1>"
        f"{lead.group(0) if lead else ''}<p class='kind'>探索分析报告 · 研究员会话 rf-team-g160-bond-state，任务 G250 · 生成于 "
        f"{J['made']} · 只留在本机（含读 CME 期货曲线的两本账）。</p>"
        + "\n".join(parts)
        + "</body></html>"
    )
    for path in (OUT, COPY):
        path.parent.mkdir(exist_ok=True)
        path.write_text(html + "\n")
        print("wrote", path, f"{len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
