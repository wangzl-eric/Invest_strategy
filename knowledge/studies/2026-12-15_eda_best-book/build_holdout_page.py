# 2026-12-15: created by researcher base-book-components (lead goal G138).
"""2026-12-16_IDEA-095_多放股票急跌止损_回测.html: the one holdout run of G138, from results/holdout.json and results/holdout_daily.csv.gz only.

    PYTHONPATH=. python <this folder>/build_holdout_page.py
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
OUT, TD = HERE / "results", 252
spec = importlib.util.spec_from_file_location(
    "g136_page", HERE.parent / "2026-12-15_flow_features_exploration" / "build_page.py"
)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
table, s, n = old.table, old.s, old.n

PLAN = "a8b1796d"
FIVE = [
    "10|fixed|all|on",
    "20|fixed|all|on",
    "10|stocks|all|on",
    "10|stocks|rest|on",
    "10|book|all|on",
]
NAME = {
    "candidate": "候选：股票按 10% 配方，带上限",
    "10|fixed|all|on": "去掉上限",
    "20|fixed|all|on": "去掉上限、股票 20%",
    "10|stocks|all|on": "去掉上限、股票看波动",
    "10|stocks|rest|on": "去掉上限、股票看波动、不看趋势",
    "10|book|all|on": "去掉上限、整本看波动",
    "recorded": "原来的底仓",
    "60/40": "60/40 股债（SPY 60% + IEF 40%）",
    "SPY": "一直拿标普 500（SPY）",
}
# (colour, width, dash): the candidate thickest, the three references dashed
COLOR = {
    "candidate": ("#d6455d", 3.2, "solid"),
    "10|fixed|all|on": ("#2a78d6", 1.4, "solid"),
    "20|fixed|all|on": ("#1baf7a", 1.4, "solid"),
    "10|stocks|all|on": ("#8a63d2", 1.4, "solid"),
    "10|stocks|rest|on": ("#eda100", 1.4, "solid"),
    "10|book|all|on": ("#4bb3c4", 1.4, "solid"),
    "recorded": ("#555555", 1.6, "dash"),
    "60/40": ("#111111", 2.0, "dash"),
    "SPY": ("#9aa4af", 1.6, "dash"),
}
MODEL = {
    "candidate": "M-030",
    "10|fixed|all|on": "M-032",
    "20|fixed|all|on": "M-033",
    "10|stocks|all|on": "M-034",
    "10|stocks|rest|on": "M-035",
    "10|book|all|on": "M-036",
    "recorded": "M-010",
    "60/40": "M-001",
    "SPY": "M-002",
}
GRID = "和候选同样的 18 只、同样的趋势分和 VIX 线；没有单只、总仓位和回撤的上限；按训练期定的倍数调到每年 10% 波动"
WHAT = {
    "candidate": (
        "18 只 ETF（股票 5、国债 3、通胀债 1、信用债 3、商品 6）。"
        "股票那一块按 10% 的配方放进去（放大后平均占本金 25%，风险最多占 40%），其余 13 只按各自波动分；每只都乘趋势分（往下走就减仓）；VIX/VIX3M 到 1.10 时信用债换成 IEF 20 天；"
        "每只不超过 25%、总仓位不超过 1.5 倍、回撤 −10% 减半、−20% 清仓，这些上限在趋势分之后量。"
        "<details><summary>18 只的名单</summary>股票 5 只：SPY 美股大盘、IWM 美股小盘、EFA 发达市场（美加以外）、EEM 新兴市场、EWJ 日本；"
        "国债 3 只：SHY 1-3 年、IEF 7-10 年、TLT 20 年以上；通胀债：TIP 通胀保值国债；"
        "信用债 3 只：LQD 投资级、HYG 高收益、EMB 新兴市场美元债；"
        "商品 6 只：GLD 黄金、SLV 白银、CPER 铜、USO 原油、DBA 农产品、GSG 综合商品。</details>",
        "就是事先写定的候选（真实仓位）",
    ),
    "10|fixed|all|on": (GRID, "只差上限：不设单只 25%、总仓位 1.5 倍和回撤减仓，也不把股票的风险压到 40%"),
    "20|fixed|all|on": (GRID, "不设上限；股票那一块按 20% 而不是 10% 的配方"),
    "10|stocks|all|on": (GRID, "不设上限；股票那一块按 5 只股票基金自己的波动调大小（波动大就少拿）"),
    "10|stocks|rest|on": (GRID, "不设上限；股票按自身波动调；趋势分只打在其余 13 只上，股票不打"),
    "10|book|all|on": (GRID, "不设上限；整本账按自己过去的波动调大小"),
    "recorded": (
        "同样的 18 只，按风险平价分再乘趋势分；1.5 倍的上限在趋势分之前量，所以平均只有约一半的钱在场、约 5% 在股票",
        "没有 VIX 线；上限在趋势分之前量；股票少得多",
    ),
    "60/40": ("SPY 60%、IEF 40%，每月调回", "参照"),
    "SPY": ("只拿 SPY，买入持有", "参照"),
}
RANK = {
    "candidate": "1（它的不设上限版排第 1）",
    "10|fixed|all|on": "1",
    "20|fixed|all|on": "2",
    "10|stocks|all|on": "3",
    "10|stocks|rest|on": "4（并列）",
    "10|book|all|on": "4（并列）",
}
PP = lambda x: s(x, 2) + "%"  # noqa: E731  # loss by holding is already in % of capital
SLEEVE = {
    "equity": "股票",
    "rates": "国债",
    "inflation": "通胀债",
    "credit": "信用债",
    "commodity": "商品（黄金、白银、铜、原油、农产品、综合）",
    "cash and costs": "现金和成本",
}

TEMPLATE = """<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>前五本账在没看过的年份上跑一次</title>
<style>
:root{color-scheme:light;--ink:#191919;--mute:#5f5f5f;--line:#dedede;--soft:#f5f5f3}
body{margin:0 auto;max-width:1180px;padding:20px 18px 60px;color:var(--ink);font:15px/1.65 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
h1{font-size:24px;margin:6px 0 4px}h2{font-size:19px;margin:34px 0 8px;border-top:1px solid var(--line);padding-top:18px}
p{margin:8px 0;max-width:900px}.note{color:var(--mute);font-size:13px;max-width:1000px}
.concl{background:var(--soft);padding:12px 18px;border-radius:8px;max-width:1000px}.concl li{margin:6px 0}
.wrap{overflow-x:auto;border:1px solid var(--line);border-radius:6px}
table{border-collapse:collapse;font-size:13px;width:100%}th,td{padding:6px 9px;border-bottom:1px solid #ececec;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;vertical-align:top}
th{background:var(--soft);font-weight:600;vertical-align:bottom;white-space:normal;min-width:70px}
td:first-child,th:first-child{text-align:left;position:sticky;left:0;background:#fff;z-index:1;min-width:150px;white-space:normal}th:first-child{background:var(--soft);z-index:2}
tr.main td{background:#fdf1f3;font-weight:600}tr.main td:first-child{background:#fdf1f3}
.txt td{white-space:normal;text-align:left}.txt th{text-align:left}
button.on{font-weight:700;border:2px solid #333;border-radius:4px}
code{background:#f0f0ee;padding:1px 5px;border-radius:4px;font-size:13px}.cap{font-weight:600;margin:20px 0 6px}
blockquote{margin:8px 0;padding:6px 14px;border-left:3px solid #ccc;color:#333;max-width:900px}
@media(max-width:520px){body{padding:14px 10px 40px}h1{font-size:20px}}
</style>
<script>/*PLOTLY*/</script>
</head>
<body>
<h1>前五本账在没看过的年份上跑一次：2022-01 到 2025-09</h1>
<!-- 这里留给主管的读法 -->
<p class="note">正式检验，只跑一次（[[RUN_AT]]），用掉了这一族账本的 2022 到 2025-09 · 方案写在读任何 2021 年以后的日期之前 · 2025-09-30 以后一天也没读 · 不进策略池，不是持仓，不是投资建议</p>
<p>这次要回答的问题：样本里看着好的五本账，换到没看过的年份还好不好？</p>
<div class="concl"><p><b>[[HEADLINE]]</b></p><ul>[[CONCL]]</ul></div>

<h2>1. 一张图：样本内和样本外</h2>
[[CHART]]
<p class="cap">每本账是什么（下面所有图表都用这些名字和颜色；候选那条线最粗，三条参照是虚线）</p>[[WHO]]
<ul>[[PANELS]]</ul>
<p class="cap">表 1　每本账的数字（倍数在 2021 年以前定死，调到每年 10% 波动；扣了成本）</p>[[T1]]
<p class="note">夏普 = 每年比现金多赚的，除以一年的波动。倍数是训练期 2005-09 到 2021 求出来的，样本外没有重算，所以样本外的波动不一定正好是 10%。</p>

<h2>2. 样本内和样本外，并排</h2>
<p class="cap">表 2　候选（真实仓位）和三条参照，原样不调倍数</p>[[T2]]
<p class="cap">表 3　两把回撤尺子（10% 波动时的最深跌；最深跌调到 10% 时每年比现金多赚的）</p>[[T3]]
<p class="note">第二把尺子“10% 波动、最深跌 20% 到 25%”是你口头说过的，没有书面确认。</p>

<h2>3. 这张图能看出什么，看不出什么</h2>
<ul>[[CAN]]</ul>

<h2>4. 对照方案里写好的三个症状</h2>
<p class="cap">表 4　三个症状（方案第 4 节，跑之前写定）</p><div class="txt">[[T4]]</div>
<p>[[READING]]</p>

<h2>5. 判定</h2>
<p class="cap">表 5　过线的条件：夏普够高（试得越多，要求越高），而且比标普和 18 只等分明显多赚</p>[[T5]]
<p>[[VERDICT]]</p>

<h2>6. 样本外最深的一次下跌</h2>
<p class="cap">表 6　候选在 2022 年以后最深的一段：按类别和按单只基金的盈亏（占本金 %）</p>[[T6]]
<p>[[EPISODE]]</p>

<h2>7. 每个数字从哪里来</h2>
<div class="txt">[[ORIGIN]]</div>
<p class="note">方案在 2026-12-15 21:01 提交。</p>
<details><summary>出处（给研究员看）</summary><p class="note">方案的提交编号 <code>[[PLAN]]</code>；逐日的图 <code>data/event_studies/g138_candidate/[[EP_PAGE]]</code>（不进 git）。</p></details>

</body>
</html>
"""


# what each fund holds, from its issuer's stated index (checked 2026-12-16)
LABEL = {
    "SPY": "美股大盘（标普 500）",
    "IWM": "美股小盘（罗素 2000）",
    "EFA": "发达市场股票（美国、加拿大以外）",
    "EEM": "新兴市场股票",
    "EWJ": "日本股票",
    "SHY": "1-3 年国债",
    "IEF": "7-10 年国债",
    "TLT": "20 年以上国债",
    "TIP": "通胀保值国债",
    "LQD": "投资级公司债",
    "HYG": "高收益公司债",
    "EMB": "新兴市场美元债（主权和准主权）",
    "GLD": "黄金",
    "SLV": "白银",
    "CPER": "铜（期货）",
    "USO": "原油（WTI 期货）",
    "DBA": "农产品（期货）",
    "GSG": "综合商品（S&P GSCI 期货）",
    "SGOV": "短期国库券（现金）",
    "BIL": "短期国库券（现金）",
}
TL = lambda t: f"{t} {LABEL[t]}"  # noqa: E731
# the page's groups: the recorded sleeves, with commodities split so gold and silver show
METALS = ["GLD", "SLV"]
HOLD = {
    "equity": ("股票", "#2a78d6"),
    "rates": ("国债", "#9aa4af"),
    "inflation": ("通胀债", "#8a63d2"),
    "credit": ("信用债", "#1baf7a"),
    "metals": ("贵金属（黄金、白银）", "#b8860b"),
    "othercom": ("其他商品（铜、原油、农产品、综合）", "#f0a830"),
}

SHORT = {k: v[0].split("（")[0] for k, v in HOLD.items()}


def groups(sleeves: dict) -> dict:
    """The recorded sleeves with the commodity sleeve split into precious metals and the rest."""
    com = sleeves["commodity"]
    if not set(METALS) <= set(com):
        raise SystemExit("gold or silver is not in the commodity sleeve")
    g = {k: v for k, v in sleeves.items() if k != "commodity"}
    g["metals"] = [t for t in com if t in METALS]
    g["othercom"] = [t for t in com if t not in METALS]
    return {k: g[k] for k in HOLD}


def holdings(daily: pd.DatetimeIndex, growth: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """The candidate's positions in % of capital, and one sentence per panel with a real number."""
    w = pd.read_csv(OUT / "holdout_weights.csv.gz", index_col=0, parse_dates=True)
    sl = json.loads((OUT / "holdout_sleeves.json").read_text())
    if w.index.max() > pd.Timestamp("2025-09-30"):
        raise SystemExit("a position after 2025-09-30")
    w = w.reindex(daily).ffill().fillna(0.0)
    grp = groups(sl["sleeves"])
    risky = [t for ts in grp.values() for t in ts]
    by = pd.DataFrame({g: 100 * w[ts].sum(axis=1) for g, ts in grp.items()})
    gross = 100 * w[risky].sum(axis=1)
    # the sentences: from 2022 on, as the page draws it (rebased at the last trading day before 2022-01-01)
    i = int((daily < pd.Timestamp("2022-01-01")).sum()) - 1
    base = daily[i]
    y = growth.iloc[i:] / growth.iloc[i]
    cand, mix = y["candidate"], y["60/40"]
    dd_c, dd_m = cand / cand.cummax() - 1, mix / mix.cummax() - 1
    low = dd_c.idxmin()
    peak = cand.loc[:low].idxmax()

    def on(d: pd.Timestamp) -> pd.Timestamp:
        return w.index[w.index <= d][-1]  # the holdings in force that day

    st = (
        lambda d: f"股票 {by.at[on(d), 'equity']:.0f}%、商品 {by.at[on(d), 'metals'] + by.at[on(d), 'othercom']:.0f}%（其中黄金、白银 {by.at[on(d), 'metals']:.0f}%）、信用债 {by.at[on(d), 'credit']:.0f}%，在场 {gross.at[on(d)]:.0f}%"
    )  # noqa: E731
    panels = [
        f"① 看起点放在 2022 年初（{base.date()}，点“从 2022 年初起”）时各条线的终点：候选 1 元到 2025-09 是 {cand.iloc[-1]:.2f}，60/40 {mix.iloc[-1]:.2f}，SPY {y['SPY'].iloc[-1]:.2f}（按图上的“原样”看，也就是表 1 的倍数）。",
        f"② 看 2022 年以后最深的谷：候选在 {low.date()} 离 {peak.date()} 的高点 {100 * dd_c.min():.1f}%，60/40 最深 {100 * dd_m.min():.1f}%（{dd_m.idxmin().date()}）。这也是“原样”下的按日值；真实仓位的最深跌是 −9.6%，见第 6 节。",
        f"③ 看谷底时拿着什么：{peak.date()} 高点时 {st(peak)}；{low.date()} 谷底时 {st(low)}。2022 年初是 {st(base)}。",
    ]
    return 100 * w[risky], "".join(f"<li>{x}</li>" for x in panels)


def swatch(c: str) -> str:
    color, width, dash = COLOR[c]
    dashes = ' stroke-dasharray="5,3"' if dash == "dash" else ""
    return (
        '<svg width="30" height="10" style="vertical-align:middle;margin-right:6px">'
        f'<line x1="0" y1="5" x2="30" y2="5" stroke="{color}" stroke-width="{width}"{dashes}/></svg>'
    )


def phone_legends(chart: str) -> str:
    """Nine curves and six kinds of holdings: on a phone the two legends covered each other, so the figure gets taller,
    a holding goes by its short name (a fund by its ticker) in the legend, and the axis name has room beside the percentages.
    """
    for old_text, new_text in (
        ("NARROW?1000:840", "NARROW?(HV==='sleeve'?1040:1140):840"),
        ("H&&NARROW?-0.24:-0.06", "H&&NARROW?(HV==='sleeve'?-0.17:-0.40):-0.06"),
        ("yanchor:'top',maxheight:0.16", "yanchor:'top',maxheight:0.3"),
        (
            "var base={x:x,name:it.name,",
            "var base={x:x,name:NARROW?it.name.split(HV==='sleeve'?'（':' ')[0]:it.name,",
        ),
        ("l:NARROW?(K?38:46):62", "l:NARROW?58:62"),
    ):
        if chart.count(old_text) != 1:
            raise SystemExit(f"book_chart no longer writes {old_text}")
        chart = chart.replace(old_text, new_text)
    return chart


def pc(x: float, d: int = 1, sign: bool = False) -> str:
    return (s(100 * x, d) if sign else n(100 * x, d)) + "%"


def grow(r: pd.Series, cash: pd.Series, k: float) -> pd.Series:
    return (1 + cash + k * (r - cash)).cumprod()


def main() -> None:
    res = json.loads((OUT / "holdout.json").read_text())
    f = pd.read_csv(OUT / "holdout_daily.csv.gz", index_col=0, parse_dates=True)
    if f.index.max() > pd.Timestamp("2025-09-30"):
        raise SystemExit("a row after 2025-09-30")
    k, num, sym, v = res["factors"], res["numbers"], res["symptoms"], res["verdict"]
    books = ["candidate", *FIVE, "recorded", "60/40", "SPY"]
    I, O = num["in"], num["out"]  # noqa: E741

    daily = f.index  # every trading day in the recorded run, 2005-09-01 to 2025-09-30
    growth = pd.DataFrame({c: grow(f[c], f["cash"], k[c]).round(4) for c in books})
    held, panels = holdings(daily, growth)
    specs = {
        c: BookSpec(
            f"{MODEL[c]} {NAME[c]}",
            WHAT[c][0].split("<details")[0],
            COLOR[c][0],
            dash=COLOR[c][2],
            width=COLOR[c][1],
            main=c == "candidate",
        )
        for c in books
    }
    chart = book_chart(
        pd.DataFrame({c: f["cash"] + k[c] * (f[c] - f["cash"]) for c in books}),
        specs,
        holdings=held,
        holdings_book="candidate",
        marks=[("2022-01-01", "样本外 →")],
        presets=[
            ("全程", "2005-09-01"),
            ("从 2022 年初起（只看样本外）", "2022-01-01"),
            ("从 2020 年初起", "2020-01-01"),
        ],
        cash=f["cash"],
        cash_name="国库券",
        fig_label="图 1",
        table_label="表 1b",
        caption="九条线，2005-09 到 2025-09，竖线右边是没看过的年份。“原样”是表 1 的倍数（训练期定死）；“同样 10% 波动”从你选的起点重新算倍数，只画超过现金的部分，所以和表 1 会有差别",
    )

    head = ["账本", "倍数", "夏普 样本内", "夏普 样本外", "变化", "每年多赚 样本外", "最深跌 样本外", "1 元到 2025-09"]
    rows = []
    for c in books:
        a, b = I[c]["vol10"], O[c]["vol10"]
        end = grow(f[c], f["cash"], k[c]).iloc[-1]
        rows.append(
            [
                NAME[c],
                n(k[c], 2),
                n(a["sharpe"]),
                n(b["sharpe"]),
                s(b["sharpe"] - a["sharpe"]),
                pc(b["excess"], 1, True),
                pc(b["max_dd"]),
                n(end, 2),
            ]
        )
    mark = lambda r: "main" if r[0].endswith(NAME["candidate"]) else ""  # noqa: E731
    t1 = table(head, rows, mark)

    head2 = ["账本"] + [
        f"{m} {side}"
        for m in ("夏普", "每年多赚", "波动", "最深跌", "卡玛", "最差一个月")
        for side in ("内", "外")
    ]
    rows2 = []
    for c in ["candidate", "recorded", "60/40", "SPY"]:
        a, b = I[c]["raw"], O[c]["raw"]
        r = [NAME[c]]
        for m, fmt in (
            ("sharpe", n),
            ("excess", lambda x: pc(x, 1, True)),
            ("vol", pc),
            ("max_dd", pc),
            ("calmar", n),
            ("worst_month", pc),
        ):
            r += [fmt(a[m]), fmt(b[m])]
        rows2.append(r)
    t2 = short(table(head2, rows2, mark), keep=[0, 1, 2, 7, 8])

    head3 = ["账本", "10% 波动时最深跌 内", "外", "最深跌调到 10% 时每年多赚 内", "外"]
    rows3 = [
        [
            NAME[c],
            pc(I[c]["vol10"]["max_dd"]),
            pc(O[c]["vol10"]["max_dd"]),
            pc(I[c]["dd10_excess"], 1, True),
            pc(O[c]["dd10_excess"], 1, True),
        ]
        for c in books
    ]
    t3 = table(head3, rows3, mark)

    se, se_in, yrs = (
        sym["standard_error_out"],
        sym["standard_error_in"],
        sym["years_out"],
    )
    a6, ar = sym["a"]["60/40"], sym["a"]["recorded"]
    yes = lambda b: "<b>有</b>" if b else "没有"  # noqa: E731
    order = sorted(sym["b"]["out_mean_rank"].items(), key=lambda x: x[1])
    t4 = table(
        ["症状", "方案写的", "量到的", "有没有"],
        [
            [
                "(a) 候选比参照掉得多",
                "候选掉的比 60/40 多很多，多到不像运气（差距超过误差的 1.96 倍）",
                f"对 60/40：{s(a6['difference'])}（标准误 {n(a6['standard_error'])}，线 {s(-1.96 * a6['standard_error'])}）；对原来的底仓：{s(ar['difference'])}（标准误 {n(ar['standard_error'])}，线 {s(-1.96 * ar['standard_error'])}）",
                yes(a6["symptom"] or ar["symptom"]),
            ],
            [
                "(b) 名次不延续",
                "五本账样本内名次和样本外名次（同样四个数的平均名次）的秩相关；五个点，只描述",
                f"秩相关 {n(sym['b']['spearman'])}；样本外的顺序："
                + "；".join(NAME[c] for c, _ in order),
                "只描述，不判",
            ],
            [
                "(c) 低于诚实估计",
                f"候选样本外夏普低于盖住一年重挑的 0.58 减一个标准误，即低于 {n(sym['c']['line'])}",
                f"样本外 {n(sym['c']['out'])}",
                yes(sym["c"]["symptom"]),
            ],
        ],
    )
    bars = v["bars"]
    rows5 = []
    for tier in ("novel", "documented"):
        for cnt in (1, 14, 18, 29):
            x = bars[f"{tier}|{cnt}"]
            rec = tier == "novel" and cnt == 18
            rows5.append(
                [
                    ("<b>判定用：</b>" if rec else "")
                    + f"{'新' if tier == 'novel' else '有文献的'}想法，{cnt} 次检验",
                    n(x["bar"]),
                    n(v["sharpe"]),
                    n(v["alpha_t"]),
                    "<b>过</b>" if x["pass"] else "没过",
                ]
            )
    head5 = ["证据等级和检验次数", "夏普要到", "样本外夏普", "alpha 的 t", "结果"]

    def of_record(r: list) -> str:
        return "main" if r[0].startswith("<b>判定") else ""

    t5 = (
        table(head5, [r for r in rows5 if of_record(r)], of_record)
        + "<details><summary>换别的算法会怎样（八种，点开）</summary>"
        + table(head5, rows5, of_record)
        + "</details>"
    )

    ep = res["worst_out"]
    rows6 = [[SLEEVE.get(g, g), PP(x)] for g, x in ep["by_sleeve"].items()]
    rows6 += [[f"单只亏最多：{TL(t)}", PP(x)] for t, x in ep["largest_losses"].items()]
    rows6 += [
        [f"单只{'赚最多' if x > 0 else '亏得最少（没有一只赚钱）'}：{TL(t)}", PP(x)]
        for t, x in ep["largest_gains"].items()
    ]
    t6 = table(["", f"{ep['peak']} 到 {ep['trough']}"], rows6)

    who = table(
        ["名字", "拿着什么", "和候选差在哪", "样本内名次（54 本里）", "夏普 样本内", "夏普 样本外"],
        [
            [
                swatch(c) + f"{MODEL[c]} {NAME[c]}",
                WHAT[c][0],
                WHAT[c][1],
                RANK.get(c, "—"),
                n(I[c]["raw"]["sharpe"]),
                n(O[c]["raw"]["sharpe"]),
            ]
            for c in books
        ],
        mark,
    ).replace('<div class="wrap">', '<div class="wrap txt">', 1)
    fill = {
        "WHO": who,
        "PLAN": PLAN,
        "EP_PAGE": res["worst_out"]["page"],
        "RUN_AT": res["run_at"],
        "T1": t1,
        "T2": t2,
        "T3": t3,
        "T4": t4,
        "T5": t5,
        "T6": t6,
        **texts(res, se, se_in, yrs, f),
        "PANELS": panels,
        "CHART": phone_legends(chart),
    }
    html = TEMPLATE
    for key, val in fill.items():
        assert f"[[{key}]]" in html, key
        html = html.replace(f"[[{key}]]", str(val))
    left = re.findall(r"\[\[[A-Z_0-9]+\]\]", html)
    if left:
        raise SystemExit(f"not filled: {left}")
    html = html.replace("<script>/*PLOTLY*/</script>", plotly_script())
    path = HERE / "2026-12-16_IDEA-095_多放股票急跌止损_回测.html"
    path.write_text("\n".join(x.rstrip() for x in html.splitlines()) + "\n")
    print(path.name, f"{path.stat().st_size / 1e6:.1f} MB")


def texts(res: dict, se: float, se_in: float, yrs: float, f: pd.DataFrame) -> dict:
    """The page's sentences, from the run's numbers only."""
    num, sym, v, ep = res["numbers"], res["symptoms"], res["verdict"], res["worst_out"]
    I, O = num["in"], num["out"]  # noqa: E741
    ci, co = I["candidate"]["raw"]["sharpe"], O["candidate"]["raw"]["sharpe"]
    mi, mo = I["60/40"]["raw"]["sharpe"], O["60/40"]["raw"]["sharpe"]
    ri, ro = I["recorded"]["raw"]["sharpe"], O["recorded"]["raw"]["sharpe"]
    rec = v["of_record"]
    word = {
        "symptom": "看到了过拟合的症状",
        "no symptom": "没有看到过拟合的症状",
        "cannot tell": "看不出有没有过拟合",
    }[sym["reading"]]
    head = (
        f"候选在 2022-01 到 2025-09 的夏普是 {n(co)}（样本内 {n(ci)}，盖住一年重挑 0.58）；60/40 同期 {n(mo)}（样本内 {n(mi)}）。"
        f"按跑之前写好的三个症状：{word}。正式判定：{'过' if rec['pass'] else '没过'}（夏普要到 {n(rec['bar'])}；因为同类已经试过很多次，又只有 {yrs:.1f} 年，要很高才能排除碰巧）。"
    )
    out = f.loc["2022-01-01":]
    ex = out[FIVE].sub(out["cash"], axis=0).corr().to_numpy()
    rho = float(ex[np.triu_indices(5, 1)].mean())
    c10, m10 = O["candidate"]["vol10"], O["60/40"]["vol10"]
    yr = (1 + out).groupby(out.index.year).prod() - 1
    years = (
        "逐年（真实仓位，含现金利息）："
        + "；".join(
            f"{y}{'（到 9 月）' if y == 2025 else ''} 候选 {pc(yr.at[y, 'candidate'], 1, True)}，现金 {pc(yr.at[y, 'cash'], 1, True)}，60/40 {pc(yr.at[y, '60/40'], 1, True)}"
            for y in yr.index
        )
        + "。候选 2022 年躲过了股债一起跌，但 2022、2023 两年都没跑赢现金。"
    )
    dd = (
        f"两把回撤尺子：调到 10% 波动，样本外候选最深跌 {pc(c10['max_dd'])}，60/40 {pc(m10['max_dd'])}，都在你口头说过的 20% 到 25% 以内；"
        f"把最深跌调到 10%，样本外候选每年比现金多赚 {pc(O['candidate']['dd10_excess'], 1, True)}，60/40 {pc(O['60/40']['dd10_excess'], 1, True)}。"
    )
    concl = [
        f"同样调到 10% 波动，样本外候选每年比现金多赚 {pc(c10['excess'], 1, True)}，最深跌 {pc(c10['max_dd'])}；60/40 是 {pc(m10['excess'], 1, True)} 和 {pc(m10['max_dd'])}。",
        f"三条参照自己从样本内到样本外也变了：60/40 {s(mo - mi)}，原来的底仓 {s(ro - ri)}，SPY {s(O['SPY']['raw']['sharpe'] - I['SPY']['raw']['sharpe'])}。参照掉得差不多一样多：这几年对这类账本整体不利，不是只有挑出来的这本变差。",
        years,
        dd,
        f"候选的变化减去 60/40 的变化是 {s(sym['a']['60/40']['difference'])}，减去原来底仓的变化是 {s(sym['a']['recorded']['difference'])}；要低于约 {s(-1.96 * sym['a']['60/40']['standard_error'])} 和 {s(-1.96 * sym['a']['recorded']['standard_error'])} 才算症状 (a)。",
        f"这次一共看了 {len(FIVE)} 本账（加在先前算过的 54 本上），没看过的年份（2022 到 2025-09）对这一族账本已经用掉；2025-09-30 以后没有读，留给以后的正式终跑。",
    ]
    can = [
        f"样本外只有 {yrs:.2f} 年，一个夏普的标准误约 {n(se)}（样本内 16 年约 {n(se_in)}）：真实夏普 0.58 的账，在这么短的时间里量出来落在 {n(0.58 - 1.96 * se)} 到 {n(0.58 + 1.96 * se)} 之间都算正常。",
        f"所以这张图能看出崩塌（样本外比样本内掉 1.1 以上），看不出挑了 54 本带来的温和缩水（通常 0.3 到 0.5）：后者藏在 {n(se)} 的噪音里。",
        f"五本账样本外每天的超额收益平均相关 {n(rho)}，它们一起涨跌说明的是这几年市场本身，五个名次的先后多半是噪音，所以症状 (b) 只描述不判。",
    ]
    reading = {
        "symptom": "读法：症状 (a) 或 (c) 出现，按方案算“有症状”。",
        "no symptom": "读法：(a)、(c) 都没有，样本外夏普也不低于 0.58，按方案算“没有症状”。",
        "cannot tell": f"读法：(a)、(c) 都没有，但样本外夏普 {n(co)} 落在 {n(sym['c']['line'])} 到 0.58 之间，按方案算“看不出”：数字和“没有过拟合”相容，也和“有中等程度的过拟合”相容。",
    }[sym["reading"]]
    verdict = (
        f"判定按事先写好的规则（新想法，18 次检验）：样本外夏普 {n(v['sharpe'])}，要到 {n(rec['bar'])}；对 SPY 和等权的 alpha 每年 {pc(v['alpha_a_year'], 2, True)}，t = {n(v['alpha_t'])}，要到 1.96。"
        f"结果：<b>{'过' if rec['pass'] else '没过'}</b>。三倍成本时样本外夏普 {n(v['cost_3x_sharpe'])}。事先估计过的机会是 1.2%（新想法，14 次）到 4.7%（有文献，14 次）。"
    )
    by = sorted(ep["by_sleeve"].items(), key=lambda x: x[1])
    episode = (
        f"最深的一段从 {ep['peak']} 到 {ep['trough']}，{ep['sessions']} 个交易日，跌 {n(abs(ep['depth']), 1)}%（真实仓位），{'到 2025-09 还没回到高点' if ep['regained'] in ('None', 'nan', '') else '在 ' + ep['regained'] + ' 回到高点'}。"
        f"同期 SPY {pc(ep['spy'], 1, True)}，IEF {pc(ep['ief'], 1, True)}。亏得最多的类别是{SLEEVE.get(by[0][0], by[0][0])}，{PP(by[0][1])}；其次是{SLEEVE.get(by[1][0], by[1][0])}，{PP(by[1][1])}；"
        f"单只亏最多的是 "
        + "、".join(
            f"{TL(t)} {PP(x)}" for t, x in list(ep["largest_losses"].items())[:3]
        )
        + "。"
        f"股票占本金从 {pc(ep['stocks'][0], 0)} 到 {pc(ep['stocks'][1], 0)}，在场的钱从 {pc(ep['gross'][0], 0)} 到 {pc(ep['gross'][1], 0)}。逐日的图另有一页事件研究，只存在本机。"
    )
    origin = table(
        ["数字", "什么时候做的", "性质"],
        [
            [
                "表 1 到表 6、图 1 上、中两格的全部数字",
                res["run_at"],
                "这次的新运行：正式检验，只跑一次；回撤在页面里由同一批曲线算",
            ],
            [
                "图 1 最下一格的持仓",
                "2026-12-15 21:41",
                "对记录运行的重读：同样的代码和数据重建候选，逐日收益和存下的结果在存储精度内一致（5,051 天，最大差 5e-10）；不是一次新的看，不改任何数字",
            ],
            [
                "样本内各列",
                res["run_at"],
                "同一次运行的 2005-09 到 2021 部分；在 2021 年的时钟下先核对过，和前一天存下的曲线一样",
            ],
            ["盖住一年重挑 0.58、五本账的名次、调到 10% 的倍数", "2026-12-15", "训练期沙盒的记录，重读，没有重算"],
            [
                "要过的线",
                res["run_at"],
                "按事先定好的公式当场算",
            ],
            ["先验 1.2% 和 4.7%", "2026-12-15", "跑之前写下的先验，重读"],
        ],
    )
    return {
        "HEADLINE": head,
        "CONCL": "".join(f"<li>{x}</li>" for x in concl),
        "CAN": "".join(f"<li>{x}</li>" for x in can),
        "READING": reading,
        "VERDICT": verdict,
        "EPISODE": episode,
        "ORIGIN": origin,
    }


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
