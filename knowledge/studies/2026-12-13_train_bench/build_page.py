# 2026-12-14: created by researcher base-book-components (lead goal G134).
"""The page for the owner, ``bench.html``: Chinese, every chart and table numbered, every number read from results/.

    PYTHONPATH=. python <this folder>/build_page.py

Refuses to build when a run in ``sandbox_log.jsonl`` has no curve: every candidate is shown, good or bad.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from plotly.offline import get_plotlyjs
from scipy.stats import norm

from knowledge.shared.book_chart import BookSpec, book_chart

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
BOOK = {"trend": "趋势底仓", "core": "朴素核心"}
ROW = {
    "A": "A 信用债换国债",
    "B": "B 加 1% VIXY",
    "two_steps": "参照：分两步减四只",
    "deep": "参照：1.10 倍才动",
}
CUT = {
    "all": "全部",
    "no_2020": "去掉 2020 年",
    "no_autumn_2008": "去掉 2008 年秋",
    "neither": "两段都去掉",
}
EPISODES = {
    "2008": ("2008-09-02", "2008-11-28"),
    "2020": ("2020-02-19", "2020-05-08"),
}


def pc(x: float, d: int = 1, sign: bool = False) -> str:
    return f"{100 * x:+.{d}f}%" if sign else f"{100 * x:.{d}f}%"


def pt(x: float, d: int = 2) -> str:
    """Percentage points, signed."""
    return f"{100 * x:+.{d}f}"


def label(curve: str) -> str:
    if curve in BOOK:
        return f"{BOOK[curve]}（基准）"
    if "|" in curve:
        return ROW[curve.split("|")[0]]
    return {"60/40": "60/40（SPY 60 / IEF 40）", "SPY": "SPY 买入持有"}[curve]


def table(head: list[str], rows: list[list[str]], mark=lambda r: "") -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join(
        f'<tr class="{mark(r)}">' + "".join(f"<td>{x}</td>" for x in r) + "</tr>"
        for r in rows
    )
    return f'<div class="wrap"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def scale_table(res: dict, run: dict, book: str, s: str) -> str:
    curves = res["samples"]["all"]["curves"]
    rows = []
    for c in [book, *[f"{r}|{book}" for r in ROW], "60/40", "SPY"]:
        v = curves[c][s]
        top = run["books"].get(c, {"gross_max": 1.0})["gross_max"] * v["k"]
        rows.append(
            [
                label(c),
                f"{v['sharpe']:.2f}",
                pc(v["excess"]),
                pc(v["vol"]),
                pc(v["max_dd"]),
                f"{v['calmar']:.2f}",
                pc(v["worst_month"]),
                f"{v['skew_m']:+.2f}",
                f"{v['beta']:.2f}",
                pc(v["crisis"], 2),
                f"{v['k']:.2f} 倍",
                f"{top:.1f}" + ("（超限）" if top > 1.5 else ""),
            ]
        )
    head = [
        "这一行",
        "夏普",
        "每年比现金多赚",
        "波动率",
        "最大回撤",
        "卡玛",
        "最差一个月",
        "月收益偏度",
        "对 SPY 的 beta",
        "危机月平均",
        "放大倍数",
        "最高总仓位",
    ]
    return table(head, rows, lambda r: "b" if "基准" in r[0] else "")


def diff_cell(v: list, scale: float = 100, d: int = 2) -> str:
    return f"{v[0] * scale:+.{d}f}<br><span class=ci>{v[1] * scale:+.{d}f} 到 {v[2] * scale:+.{d}f}</span>"


def better(res: dict, key: str) -> bool:
    """The line of plan.md section 4."""

    def d(sample):
        return res["samples"][sample]["minus_baseline"][key]["vol10"]["excess"]

    return d("all")[1] > 0 and d("no_2020")[0] > 0 and d("no_autumn_2008")[0] > 0


#: the curves of figures 1 to 4 by their id in the lineage registry, and one line on how each is built
CURVES = {
    "trend": ("M-010 旧底仓（本页叫趋势底仓）", "记录在案的趋势底仓（rp_trend_book_v1）", "#111"),
    "core": ("M-020 风险平价核心（本页叫朴素核心）", "同样五袋资产，不做任何择时", "#111"),
    "A|trend": ("M-245 旧底仓＋A 换国债", "警报响了卖信用债、买波动相同的 IEF，20 个交易日", "#2a78d6"),
    "A|core": ("M-246 核心＋A 换国债", "同一个动作，放在朴素核心上", "#2a78d6"),
    "B|trend": ("M-247 旧底仓＋B 加VIXY", "警报期间加净值 1% 的 VIXY，底仓不动", "#eb6834"),
    "B|core": ("M-248 核心＋B 加VIXY", "同一个动作，放在朴素核心上", "#eb6834"),
    "two_steps|trend": ("M-249 旧底仓＋分两步减", "参照：先减一半信用债和通胀债，1.10 倍清掉", "#1baf7a"),
    "two_steps|core": ("M-250 核心＋分两步减", "参照：同一个动作，放在朴素核心上", "#1baf7a"),
    "deep|trend": ("M-251 旧底仓＋1.10才换", "参照：VIX 到 VIX3M 的 1.10 倍才换国债", "#8a63d2"),
    "deep|core": ("M-252 核心＋1.10才换", "参照：同一个动作，放在朴素核心上", "#8a63d2"),
    "60/40": ("M-001 60/40 股债", "SPY 60%、IEF 40%", "#777"),
    "SPY": ("M-002 一直拿标普 500", "只拿 SPY", "#bbb"),
}


def growth_charts(f: pd.DataFrame, res: dict) -> dict:
    """Figures 1 to 4 with the shared book chart, from the saved daily returns. All four open at 10% volatility; 3 and 4 are
    handed in scaled to a 10% deepest fall over the whole period (the k of score.json), cash interest included, which the
    switch 原样 shows."""
    titles = {
        1: (
            "trend",
            "vol10",
            "趋势底仓加动作，同样 10% 波动。打开时画的是扣掉现金利息以后的增长和回撤，所以回撤和表 3（含现金利息）差零点几个百分点",
        ),
        2: (
            "core",
            "vol10",
            "朴素核心加动作，同样 10% 波动。打开时画的是扣掉现金利息以后的增长和回撤，所以回撤和表 4（含现金利息）差零点几个百分点",
        ),
        3: (
            "trend",
            "dd10",
            "趋势底仓加动作，同样 10% 最大回撤。打开时和别的图一样是同样 10% 波动（和图 1 是同样的线）；点“原样”看本节要看的：每条线整段缩放到最大回撤都是 10%，含现金利息，和表 5 是同一批数",
        ),
        4: (
            "core",
            "dd10",
            "朴素核心加动作，同样 10% 最大回撤。打开时和别的图一样是同样 10% 波动（和图 2 是同样的线）；点“原样”看本节要看的：每条线整段缩放到最大回撤都是 10%，含现金利息，和表 6 是同一批数",
        ),
    }
    presets = [
        ("全程", str(f.index[0].date())),
        ("从 2008 年秋起", EPISODES["2008"][0]),
        ("从 2020 年春起", EPISODES["2020"][0]),
    ]
    out = {}
    for n, (book, scale, caption) in titles.items():
        keys = [book, *(f"{r}|{book}" for r in ROW), "60/40", "SPY"]
        r = f[keys]
        if scale == "dd10":
            curves = res["samples"]["all"]["curves"]
            r = pd.DataFrame(
                {
                    c: f["cash"] + curves[c]["dd10"]["k"] * (f[c] - f["cash"])
                    for c in keys
                }
            )
        specs = {
            c: BookSpec(
                CURVES[c][0],
                CURVES[c][1],
                CURVES[c][2],
                dash="dot" if c.split("|")[0] in ("two_steps", "deep") else "solid",
                main=c == book,
            )
            for c in keys
        }
        out[f"F{n}"] = book_chart(
            r,
            specs,
            cash=f["cash"],
            same_vol="open",
            presets=presets,
            element_id=f"bc{n}",
            fig_label=f"图 {n}",
            table_label=f"图 {n} 下面的表",
            caption=caption,
            include_style=n == 1,
        )
    return out


def later_power(v: list, years: float) -> float:
    """Chance that the same effect shows up in 2022-01 to 2025-09 (one-sided 5%, normal, effect as seen)."""
    se = (v[2] - v[1]) / 3.92 * np.sqrt(years / 3.75)
    return float(norm.sf(1.645 - v[0] / se))


def payload(f: pd.DataFrame, run: dict, res: dict) -> dict:
    keep = ["trend", "core", "60/40", "SPY"] + [f"{r}|{b}" for r in ROW for b in BOOK]
    zoom = {}
    for name, (a, b) in EPISODES.items():
        g = f.loc[a:b]
        cal = pd.date_range(g.index[0], g.index[-1])
        lines = {}
        for c in keep:
            level = (1 + g[c].iloc[1:]).cumprod() * 100
            level.loc[g.index[0]] = 100.0
            lines[c] = [
                None if not np.isfinite(x) else round(float(x), 3)
                for x in level.reindex(cal)
            ]
        zoom[name] = {
            "cal": [str(x.date()) for x in cal],
            "lines": lines,
            "sessions": len(g),
        }
    inter = {
        s: {
            k: res["samples"][s]["minus_baseline"][k]["vol10"]["excess"]
            for k in keep
            if "|" in k
        }
        for s in CUT
    }
    return {
        "name": {c: label(c) for c in keep},
        "inter": inter,
        "cut": CUT,
        "alarm": {r: [x for x in res["by_alarm"][r] if x["acted"]] for r in ("A", "B")},
        "zoom": zoom,
    }


def main() -> None:
    f = pd.read_csv(OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    run = json.loads((OUT / "run.json").read_text())
    res = json.loads((OUT / "score.json").read_text())
    log = [json.loads(x) for x in (HERE / "sandbox_log.jsonl").read_text().splitlines()]
    lost = {x["run"] for x in log} - set(f.columns)
    if lost:
        raise SystemExit(f"in the log without a curve: {sorted(lost)}")
    full = res["samples"]["all"]
    mb = {s: v["minus_baseline"] for s, v in res["samples"].items()}
    years = run["sessions"] / 252
    raw = full["curves"]

    def ex(sample, key, j=0):
        return mb[sample][key]["vol10"]["excess"][j]

    def total(row, book, dates=None, skip=()):
        x = [
            a[book]
            for a in res["by_alarm"][row]
            if a["acted"]
            and (dates is None or a["on"] in dates)
            and a["on"] not in skip
        ]
        return sum(x), len(x)

    a20, b20, b11 = "2020-02-27", "2020-02-26", "2011-07-29"
    a08 = ("2008-09-10", "2008-10-09")
    made = run["made_on"]
    keys = [f"{r}|{b}" for b in BOOK for r in ROW]
    any_better = [k for k in keys if better(res, k)]
    assert not any_better, "the text below says that no row is better"
    powers = {k: later_power(mb["all"][k]["vol10"]["excess"], years) for k in keys}

    def t(x):  # sum of alarms in points of NAV
        return f"{x:+.2f}"

    sa, na = total("A", "trend")
    sa_rest, _ = total("A", "trend", skip=(a20,))
    ca, _ = total("A", "core")
    ca_rest, nca = total("A", "core", skip=(a20, *a08))
    sb, nb = total("B", "trend")
    sb_rest, nb_rest = total("B", "trend", skip=(b20, b11))
    concl = [
        f"<b>两个候选都没有显示出比底仓好。</b>调到同样 10% 波动后，A 每年多赚 {pt(ex('all', 'A|trend'))} 个百分点（趋势底仓上）和 "
        f"{pt(ex('all', 'A|core'))}（朴素核心上），B 是 {pt(ex('all', 'B|trend'))} 和 {pt(ex('all', 'B|core'))}。四个差值的 95% 区间都跨过 0，分不清是本事还是运气（表 7、表 8）。",
        f"<b>好处集中在一两次大事件上。</b>去掉 2020 年，A 在趋势底仓上从 {pt(ex('all', 'A|trend'))} 变成 {pt(ex('no_2020', 'A|trend'))}，B 从 {pt(ex('all', 'B|trend'))} 变成 "
        f"{pt(ex('no_2020', 'B|trend'))}。A 在朴素核心上单独去掉一段还是正的，2020 年和 2008 年秋都去掉就是 {pt(ex('neither', 'A|core'))}（表 9）。",
        f"<b>看得见的好处是回撤。</b>同样 10% 波动，趋势底仓的最大回撤是 {pc(raw['trend']['vol10']['max_dd'])}，加 A 是 {pc(raw['A|trend']['vol10']['max_dd'])}，加 B 是 "
        f"{pc(raw['B|trend']['vol10']['max_dd'])}。但这是 2020 年 3 月同一次下跌；去掉 2020 年，两者的最大回撤反而各深 "
        f"{abs(100 * mb['no_2020']['A|trend']['vol10']['max_dd'][0]):.1f} 和 {abs(100 * mb['no_2020']['B|trend']['vol10']['max_dd'][0]):.1f} 个百分点。",
        "<b>我的建议：现在不为 A 或 B 打开 2022 到 2025 年。</b>训练期里没有一个显示出比底仓好；2020 年和 2008 年秋都去掉，A 在两个底仓上都不如底仓，B 大约是零。那段数据只能用一次，不该用在这里。",
    ]

    what = table(
        ["这一行", "什么时候动", "动什么", "必须知道的"],
        [
            [
                "趋势底仓（基准）<br><code>rp_trend_book_v1</code>",
                "每月最后一个交易日",
                "五类资产风险均分：每只权重 = 放大倍数 × 该类的风险均分权重 × 趋势分 g（0 到 1）。趋势向下的就少拿，钱放现金 ETF。回撤 10% 减半",
                f"就是已记录的运行 d8cba4eb。平均总仓位 {run['books']['trend']['gross_mean']:.2f}",
            ],
            [
                "朴素核心（基准）",
                "每月最后一个交易日",
                "同样五类、同样算法，但 g 永远等于 1，也没有回撤减仓",
                f"不择时，所以什么跌都吃满。平均总仓位 {run['books']['core']['gross_mean']:.2f}",
            ],
            [
                "A 信用债换国债",
                f"VIX 高于 VIX3M，而且美元十天涨得快；十天内组合再创 21 天新低才动。共 {na} 次，每次拿 20 天",
                "卖光 LQD、HYG、EMB，买入波动相同的国债 IEF",
                f"作者自己写的线没过（靠运气也能做到的概率 10.2%，线是 10%）。在朴素核心上 IEF 最高到 {pc(run['books']['A|core']['IEF_max'], 0)}、总仓位最高 {run['books']['A|core']['gross_max']:.2f}，超过 1.5 的上限",
            ],
            [
                "B 加 1% VIXY",
                f"VIX 连续两天收在 VIX3M 之上就买，连续五天在下面就卖。共 {len(run['alarms']['B'])} 次",
                "底仓不动，用现金拿净值的 1% 买 VIXY，中途不调",
                f"① 挑选规则是<b>看过收益之后</b>写的。② VIXY 从 2011 年才有，前 {len(run['alarms']['B']) - nb} 次（含 2008 年）没有对冲。③ VIXY 的<b>开盘价不在已签收的核对范围</b>。④ 单边 10 个基点的成本是<b>假设</b>，没有人量过。⑤ <b>晚一天买，2020 年 2 月的赔付从 +1.06% 降到 +0.58%</b>（作者的数）",
            ],
            [
                "参照：分两步减四只",
                "和 B 同一个警报",
                "LQD、HYG、EMB、TIP 先减一半；VIX 到 VIX3M 的 1.10 倍再清掉",
                "不参选，只作对照。也是看过收益后留下来的",
            ],
            [
                "参照：1.10 倍才动",
                f"警报后十天内 VIX 到 VIX3M 的 1.10 倍才动。共 {len(run['alarms']['deep'])} 次，每次 20 天",
                "和 A 一样",
                f"不参选。1.10 这条线来自一个读过 2025 年 3 月以前数据的研究，所以 2022 年以后对它<b>不算没看过</b>。在朴素核心上总仓位最高 {run['books']['deep|core']['gross_max']:.2f}，也超上限",
            ],
        ],
    )
    origin = table(
        ["数字", "性质", "哪天跑的", "数据到"],
        [
            [
                "八行候选和参照、两个基准、60/40、SPY 的每日净收益，以及本页所有图表",
                "新的沙盒回测。不是试验，不进账本和策略池",
                made,
                run["clock"],
            ],
            [
                "趋势底仓 d8cba4eb",
                f"已记录的运行。本页重算了它，{run['checks']['recorded_sessions']} 个交易日逐日一致",
                "2026-11-04",
                f"本页只读到 {run['clock']}",
            ],
            [
                "A 的警报日期",
                "etf-pairs-rv 的沙盒结果（PR 307）；今天用他的代码重算，17 次日期全部一致",
                "2026-12-13",
                "2021-12-31",
            ],
            [
                "B 和两条参照行的警报日期",
                "本页自己算，和作者保存的日期全部一致（PR 309、PR 310）",
                made,
                "2021-12-31",
            ],
            [
                "B 晚一天买的赔付",
                "drawdown-leaders 的沙盒结果（PR 309），本页没有重跑",
                "2026-12-13",
                "2021-12-31",
            ],
            ["2022 年以后", "没有读，没有跑", "—", "—"],
        ],
    )

    def diff_table(book):
        rows = []
        for r in ROW:
            v = mb["all"][f"{r}|{book}"]["vol10"]
            rows.append(
                [
                    ROW[r],
                    diff_cell(v["sharpe"], 1),
                    diff_cell(v["excess"]),
                    diff_cell(v["max_dd"], d=1),
                    diff_cell(v["calmar"], 1),
                    diff_cell(v["worst_month"], d=1),
                    diff_cell(v["skew_m"], 1),
                    diff_cell(v["beta"], 1),
                    diff_cell(v["crisis"]),
                    diff_cell(mb["all"][f"{r}|{book}|3x"]["vol10"]["excess"]),
                ]
            )
        return table(
            [
                f"减去{BOOK[book]}",
                "夏普",
                "每年多赚（百分点）",
                "最大回撤（百分点，正 = 更浅）",
                "卡玛",
                "最差一个月（百分点）",
                "月收益偏度",
                "beta",
                "危机月平均（百分点）",
                "每年多赚，交易日成本 3 倍",
            ],
            rows,
        )

    def cut_table():
        rows = []
        for b in BOOK:
            for r in ROW:
                k = f"{r}|{b}"
                rows.append(
                    [f"{ROW[r]}<br><span class=ci>在{BOOK[b]}上</span>"]
                    + [diff_cell(mb[s][k]["vol10"]["excess"]) for s in CUT]
                    + [f"{mb[s][k]['dd10']['excess'][0] * 100:+.2f}" for s in CUT]
                )
        head = (
            ["每年比基准多赚（百分点）"]
            + [f"同波动：{x}" for x in CUT.values()]
            + [f"同最大回撤：{x}" for x in CUT.values()]
        )
        return table(head, rows)

    def own_table():
        rows = []
        for c in [
            "trend",
            "core",
            *[f"{r}|{b}" for b in BOOK for r in ROW],
            "60/40",
            "SPY",
        ]:
            on = (
                f"<br><span class=ci>在{BOOK[c.split('|')[1]]}上</span>"
                if "|" in c
                else ""
            )
            rows.append(
                [label(c) + on]
                + [
                    f"{res['samples'][s]['curves'][c]['raw']['sharpe']:.2f}"
                    for s in CUT
                ]
                + [pc(res["samples"][s]["curves"][c]["vol10"]["max_dd"]) for s in CUT]
            )
        return table(
            ["这一行"]
            + [f"夏普：{x}" for x in CUT.values()]
            + [f"同波动下最大回撤：{x}" for x in CUT.values()],
            rows,
            lambda r: "b" if "基准" in r[0] else "",
        )

    def alarm_table(r):
        rows = []
        for a in res["by_alarm"][r]:
            cells = (
                [f"{a[x]:+.2f}" for x in ("trend", "trend_3x", "core", "core_3x")]
                if a["acted"]
                else ["没有 VIXY"] * 4
            )
            rows.append([a["on"], a["back"] or "未结束", str(a["sessions"]), *cells])
        return table(
            [
                "警报收盘日",
                "解除收盘日",
                "交易日数",
                "趋势底仓",
                "趋势底仓，3 倍成本",
                "朴素核心",
                "朴素核心，3 倍成本",
            ],
            rows,
        )

    logs = table(
        ["时间", "跑了什么", "结果（原始仓位，净成本）", "身份"],
        [
            [
                x["time"][:16].replace("T", " "),
                f"{ROW[x['run'].split('|')[0]]}，在{BOOK[x['run'].split('|')[1]]}上",
                f"每年比基准 {x['number'].split()[3].rstrip('%')} 个百分点",
                "参照，不参选" if x["reference"] else "候选",
            ]
            for x in log
        ],
    )
    power_rows = table(
        ["候选", "训练期每年多赚（百分点）", "在 2022-01 到 2025-09 看出来的机会"],
        [
            [
                f"{ROW[k.split('|')[0]]}，在{BOOK[k.split('|')[1]]}上",
                f"{100 * ex('all', k):+.2f}",
                pc(powers[k], 0),
            ]
            for k in keys
            if k[0] in "AB"
        ],
    )
    trend_fund, core_fund = (
        run["books"][b]["funds_at_alarm"]["pair_new_low"] for b in BOOK
    )
    html = TEMPLATE
    parts = {
        "CONCL": "".join(f"<li>{x}</li>" for x in concl),
        "ORIGIN": origin,
        "WHAT": what,
        "T_VT": scale_table(res, run, "trend", "vol10"),
        "T_VC": scale_table(res, run, "core", "vol10"),
        "T_DT": scale_table(res, run, "trend", "dd10"),
        "T_DC": scale_table(res, run, "core", "dd10"),
        "DIFF_T": diff_table("trend"),
        "DIFF_C": diff_table("core"),
        "CUTS": cut_table(),
        "OWN": own_table(),
        "AL_A": alarm_table("A"),
        "AL_B": alarm_table("B"),
        "LOGS": logs,
        "POWER": power_rows,
        "WINDOW": f"{run['window'][0]} 到 {run['window'][1]}，{run['sessions']} 个交易日",
        "MADE": made,
        "DRAWN": date.today().isoformat(),
        "NRUNS": str(len(log)),
        "CRISIS": "、".join(res["crisis_months"]),
        "WHERE": (
            f"断在“警报之后信用债会跌”这一环。A 在趋势底仓上动了 {na} 次，合计 {t(sa)} 个百分点，其中 2020 年 2 月一次就 {t(total('A', 'trend', dates=(a20,))[0])}，其余 {na - 1} 次合计 {t(sa_rest)}。"
            f"在朴素核心上合计 {t(ca)}，去掉 2020 年 2 月和 2008 年 9、10 月共三次，其余 {nca} 次合计 {t(ca_rest)}。"
            f"B 买了 {nb} 次，合计 {t(sb)}，2011 年 7 月和 2020 年 2 月两次赚了 {t(total('B', 'trend', dates=(b20, b11))[0])}，其余 {nb_rest} 次合计 {t(sb_rest)}。"
        ),
        "WHY": (
            f"<b>趋势门控已经先减过了。</b>A 的警报响时，四只债券基金在趋势底仓里平均只剩净值的 {pc(trend_fund, 0)}，朴素核心里是 {pc(core_fund, 0)}。能卖的少，能省的也少。"
        ),
        "SCOPE": table(
            ["同一段训练期，同样 10% 波动", "趋势底仓上", "朴素核心上", "两段大事件都去掉：趋势 / 朴素"],
            [
                [
                    ROW[r],
                    f"{100 * ex('all', r + '|trend'):+.2f}",
                    f"{100 * ex('all', r + '|core'):+.2f}",
                    f"{100 * ex('neither', r + '|trend'):+.2f} / {100 * ex('neither', r + '|core'):+.2f}",
                ]
                for r in ROW
            ],
        ),
        "OBS": "".join(
            f"<li>{x}</li>"
            for x in (
                f"“1.10 倍才动”是同样 10% 波动下唯一在两个底仓、四种样本里都为正的一行（趋势底仓上 {pt(ex('all', 'deep|trend'))}，两段都去掉还有 {pt(ex('neither', 'deep|trend'))}），但区间仍碰到 0，而且 1.10 是看过这些年才选的。",
                f"“分两步减四只”在平静年份要付钱：朴素核心上两段都去掉，每年 {pt(ex('neither', 'two_steps|core'))} 个百分点。换手也最高，交易日成本算 3 倍，趋势底仓上的好处从 {pt(ex('all', 'two_steps|trend'))} 降到 {pt(mb['all']['two_steps|trend|3x']['vol10']['excess'][0])}。",
                f"这段训练期里，两个底仓自己的夏普（{raw['trend']['raw']['sharpe']:.2f} 和 {raw['core']['raw']['sharpe']:.2f}）都低于 60/40 的 {raw['60/40']['raw']['sharpe']:.2f}。这个差距比任何一个候选能补的都大。",
            )
        ),
    }
    parts.update(growth_charts(f, res))
    for k, v in parts.items():
        assert f"[[{k}]]" in html, k
        html = html.replace(f"[[{k}]]", v)
    assert not re.search(r"\[\[[A-Z0-9_]+\]\]", html)
    data = json.dumps(
        payload(f, run, res), separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    html = html.replace("/*DATA*/null", data.replace("</", "<\\/"))
    html = html.replace("/*PLOTLY*/", get_plotlyjs())
    path = HERE / "bench.html"
    path.write_text("\n".join(x.rstrip() for x in html.splitlines()) + "\n")
    print(
        path.name,
        round(path.stat().st_size / 1024),
        "KB",
        {k: round(v, 3) for k, v in powers.items()},
    )


TEMPLATE = (HERE / "page_template.html").read_text()

if __name__ == "__main__":
    main()
