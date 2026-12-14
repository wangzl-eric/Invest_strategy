# 2026-12-14: created by researcher base-book-components.
"""The page for the owner, ``flat.html``: Chinese, every chart and table numbered, every number read from results/.

    PYTHONPATH=. python <this folder>/build_page.py

Refuses to build when a book in ``sandbox_log.jsonl`` has no curve, or when a verdict in the text no longer holds.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from plotly.offline import get_plotlyjs

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
CLS = {
    "equity": "股票",
    "rates": "国债",
    "inflation": "通胀债",
    "credit": "信用债",
    "commodity": "商品和黄金",
}
REST = {"cash_etf": "现金 ETF 比国库券少赚", "borrow": "融资利差", "cost": "交易成本"}
P = {"p1": "2005-09 到 2013", "p2": "2014 到 2018", "p3": "2019 到 2021"}
BOOK = {
    "60/40": "60/40（SPY 60 / IEF 40）",
    "equal": "18 只等钱",
    "class20": "五类各 20%",
    "rp1": "风险均分，不放大",
    "core": "朴素核心（放大）",
    "shrunk": "核心按比例缩小",
    "timed": "加趋势分",
    "trend": "趋势底仓（再加回撤减仓）",
    "SPY": "SPY 买入持有",
}
LADDER = ["60/40", "equal", "rp1", "core", "shrunk", "timed", "trend"]
STEP = {
    "60/40": "起点：60/40",
    "equal": "换成 18 只等钱",
    "rp1": "改成风险均分",
    "core": "放大到 1.5 倍上限",
    "shrunk": "缩小，多拿现金",
    "timed": "趋势分的择时",
    "trend": "回撤减仓",
}


def table(head, rows, mark=lambda r: "") -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join(
        f'<tr class="{mark(r)}">' + "".join(f"<td>{x}</td>" for x in r) + "</tr>"
        for r in rows
    )
    return f'<div class="wrap"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def s(x: float, d: int = 2) -> str:
    y = round(x, d)
    return f"{0.0 if y == 0 else y:+.{d}f}"


def main() -> None:
    f = pd.read_csv(OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    m = pd.read_csv(OUT / "months.csv.gz", index_col="date", parse_dates=True)
    run = json.loads((OUT / "run.json").read_text())
    r = json.loads((OUT / "score.json").read_text())
    log = [json.loads(x) for x in (HERE / "sandbox_log.jsonl").read_text().splitlines()]
    if {x["run"] for x in log} - set(f.columns):
        raise SystemExit("a logged book has no curve")
    sl, bk, sf = run["sleeves"], r["books"], r["shortfall"]
    claims, hk, un = r["claims"], r["hikes"], r["unusual"]["trend"]
    ct, cc, et = r["class"]["trend"], r["class"]["core"], r["etf"]["trend"]
    # the verdicts written in the template
    assert claims["commodity"]["ok"] and claims["dollar"]["ok"]
    assert not claims["hikes"]["ok"] and not claims["whipsaw"]["ok"]
    assert not run["tier_events"]
    cash_total = {
        p: float(((1 + f.loc[a:b, "cash"]).prod() - 1) * 100)
        for p, (a, b) in r["periods"].items()
    }
    made, gap, by = r["made_on"], sf["gap"], sf["by_class"]
    share = {k: 100 * by[k] / gap for k in by}
    wt = r["weight"]["trend"]
    eq = {p: sum(wt[p][t] for t in sl["equity"]) for p in wt}
    sc = r["scaling"]
    k10 = {b: 10 / bk["all"][b]["vol"] for b in BOOK}

    concl = [
        f"<b>主要是黄金商品和通胀债这两类不赚钱了。</b>趋势底仓 2014 到 2018 年每年只比现金多赚 {sf['p2']:.2f}%，其他年份是 {sf['other']:.2f}%，差 {gap:.2f} 个百分点。"
        f"其中商品和黄金占 {share['commodity']:.0f}%，通胀债占 {share['inflation']:.0f}%，国债占 {share['rates']:.0f}%。股票和信用债没有拖后腿（表 6）。",
        f"<b>SPY 大涨时底仓没跟上，是因为几乎没拿。</b>那五年 SPY 每年比现金多赚 {bk['p2']['SPY']['excess']:.1f}%，底仓平均只放 {wt['p2']['SPY']:.1f}% 在 SPY，五只股票基金合计 {eq['p2']:.1f}%，{100 * sc['p2']['cash']:.0f}% 在现金（表 2、表 3）。",
        f"<b>哪一层：不是趋势分，也不是回撤减仓。</b>回撤减仓到 2021 年一次都没触发。趋势分的择时那五年每年 {s(r['ladder']['p2']['timed'])}，其他年份 {s(r['ladder']['other']['timed'])}，只解释差距的 {100 * claims['whipsaw']['share']:.0f}%。"
        f"最大的一步是把 60/40 换成 18 只各类基金，每年 {s(r['ladder']['p2']['equal'])} 个百分点（表 8）。",
        f"<b>这种横盘不算反常。</b>按底仓自己的夏普 {bk['all']['trend']['sharpe']:.2f} 随机重排历史，十六年里出现一段这么差的五年，机会约 {100 * un['anywhere']:.0f}%。所以“为什么”只能说到“哪里少赚了”，不能说策略坏了（图 4）。",
        "<b>现成的说法对了一半。</b>商品和美元两条过了事先定的线；加息和“趋势被来回打脸”没过。说法里漏了通胀债（表 10）。",
    ]
    origin = table(
        ["数字", "性质", "哪天跑的", "数据到"],
        [
            ["八个账本的每日净收益，以及本页所有拆分", "新的沙盒回测。不是试验，不进账本和策略池", made, run["clock"]],
            [
                "趋势底仓 <code>rp_trend_book_v1</code>",
                "已记录的运行 d8cba4eb。本页重算，和 G134 的每日收益一致",
                "2026-11-04",
                f"本页只读到 {run['clock']}",
            ],
            ["美元指数、十年期国债利率、联邦基金利率", "FRED，按公布日对齐", made, run["clock"]],
            ["真实利率那一行（表 10）", "<b>看完拆分之后才加的</b>，只作描述", made, run["clock"]],
            ["2022 年以后", "没有读，没有跑", "—", "—"],
        ],
    )
    holds = []
    for c, ts in sl.items():
        names = "、".join(ts)
        cw, tw = (sum(r["weight"][b]["all"][t] for t in ts) for b in ("core", "trend"))
        tw2 = sum(wt["p2"][t] for t in ts)
        holds.append(
            [
                f"{CLS[c]}<br><span class=ci>{names}</span>",
                f"{tw:.1f}%",
                f"{tw2:.1f}%",
                f"{r['risk']['trend']['all'][c]:.0f}%",
                f"{r['risk']['trend']['p2'][c]:.0f}%",
                f"{cw:.1f}%",
                f"{r['risk']['core']['all'][c]:.0f}%",
            ]
        )
    holds.append(
        [
            "现金（SGOV，之前 BIL）",
            f"{100 * sc['all']['cash']:.1f}%",
            f"{100 * sc['p2']['cash']:.1f}%",
            "—",
            "—",
            f"{100 * (1 - sc['all']['core_gross']):.1f}%（负 = 借钱）",
            "—",
        ]
    )
    holding = table(
        [
            "类别和基金",
            "趋势底仓：平均权重",
            "其中 2014 到 2018",
            "趋势底仓：风险占比",
            "其中 2014 到 2018",
            "朴素核心：平均权重",
            "朴素核心：风险占比",
        ],
        holds,
    )
    size = table(
        ["", *P.values()],
        [
            ["朴素核心平均总仓位", *[f"{sc[p]['core_gross']:.2f}" for p in P]],
            ["碰到 1.5 倍上限的月份", *[f"{100 * sc[p]['at_gross_cap']:.0f}%" for p in P]],
            ["趋势底仓平均总仓位", *[f"{sc[p]['trend_gross']:.2f}" for p in P]],
            ["趋势底仓平均现金", *[f"{100 * sc[p]['cash']:.0f}%" for p in P]],
            ["其中 SPY 的平均权重", *[f"{wt[p]['SPY']:.1f}%" for p in P]],
            ["五只股票基金合计", *[f"{eq[p]:.1f}%" for p in P]],
        ],
    )

    def books_table():
        rows = []
        for b in ("trend", "core", "60/40", "SPY"):
            for p in P:
                v = bk[p][b]
                rows.append(
                    [
                        f"{BOOK[b]}<br><span class=ci>{P[p]}</span>",
                        f"{v['sharpe']:.2f}",
                        f"{v['excess'] * k10[b]:+.1f}%",
                        f"{v['vol'] * k10[b]:.1f}%",
                        f"{v['excess']:+.2f}%",
                        f"{v['vol']:.1f}%",
                        f"{v['max_dd']:.1f}%",
                        f"{v['total']:+.1f}%",
                        f"{cash_total[p]:+.1f}%",
                    ]
                )
        return table(
            [
                "账本和时期",
                "夏普",
                "每年比现金多赚，同 10% 波动",
                "波动率，同 10% 波动",
                "每年比现金多赚，原始仓位",
                "波动率，原始仓位",
                "最大回撤，原始仓位",
                "这段总收益，原始仓位",
                "同期现金总收益",
            ],
            rows,
            lambda x: "b" if P["p2"] in x[0] else "",
        )

    years = table(
        ["年份", *[BOOK[b] for b in ("trend", "core", "equal", "60/40", "SPY")]],
        [
            [y, *[f"{v[b]:+.1f}%" for b in ("trend", "core", "equal", "60/40", "SPY")]]
            for y, v in r["year_books"].items()
        ],
        lambda x: "b" if "2014" <= x[0] <= "2018" else "",
    )
    err = sf["error"]
    classes = table(
        [
            "趋势底仓，每年百分点",
            *P.values(),
            "其他年份（1、3 段合并）",
            "差距 = 其他 − 2014 到 2018",
            "差距的误差（1 个标准误）",
            "占总差距",
            "朴素核心 2014 到 2018",
        ],
        [
            [
                CLS.get(c) or REST[c],
                *[s(ct[p][c]) for p in P],
                s(ct["other"][c]),
                s(by[c]),
                f"±{err[c]:.2f}" if c in err else "—",
                f"{share[c]:.0f}%",
                s(cc["p2"][c]),
            ]
            for c in by
        ]
        + [
            [
                "合计",
                *[s(sum(ct[p].values())) for p in P],
                s(sf["other"]),
                s(gap),
                f"±{err['book']:.2f}",
                "100%",
                s(sum(cc["p2"].values())),
            ]
        ],
        lambda x: "b" if x[0] == "合计" else "",
    )
    etfs = table(
        [
            "基金",
            *[f"在趋势底仓里赚：{x}" for x in P.values()],
            "差距",
            *[f"基金自己每年比现金多赚：{x}" for x in P.values()],
            "平均权重 2014 到 2018",
            "趋势分为 0 的月份 2014 到 2018",
        ],
        [
            [
                f"{t} <span class=ci>{CLS[c]}</span>",
                *[s(et[p][t]) for p in P],
                s(et["other"][t] - et["p2"][t]),
                *[f"{r['etf_own'][p][t]['excess']:+.1f}%" for p in P],
                f"{wt['p2'][t]:.1f}%",
                f"{100 * r['score']['p2'][t]['out']:.0f}%",
            ]
            for c, ts in sl.items()
            for t in ts
        ],
    )
    why_step = {
        "60/40": "比现金多赚",
        "equal": "分散到国外股票、商品、信用债",
        "rp1": "按风险分钱，波动大的少拿",
        "core": "借钱放大，每只最多 25%",
        "shrunk": f"全部乘 {run['shrink']:.2f}，和底仓的平均仓位一样大",
        "timed": "什么时候拿、拿哪类",
        "trend": "到 2021 年从未触发",
    }
    ladder = table(
        ["这一步", "改了什么", *P.values(), "其他年份", "走到这里的账本，2014 到 2018 每年多赚", "夏普"],
        [
            [
                STEP[b],
                why_step[b],
                *[
                    f"{s(r['ladder'][p][b])}<br><span class=ci>±{r['ladder_se'][p][b]:.2f}</span>"
                    for p in P
                ],
                s(r["ladder"]["other"][b]),
                s(bk["p2"][b]["excess"]),
                f"{bk['p2'][b]['sharpe']:.2f}",
            ]
            for b in LADDER
        ],
    )
    q = r["spells"]
    flips = table(
        ["趋势分", *P.values()],
        [
            ["翻转次数（18 只合计）", *[str(q[p]["flips"]) for p in P]],
            ["每只每年翻转几次", *[f"{q[p]['flips_per_etf_year']:.1f}" for p in P]],
            *[[f"其中 {CLS[c]}", *[str(q[p]["flips_class"][c]) for p in P]] for c in CLS],
            ["三个月以内就翻回来：段数", *[str(q[p]["whipsaw"]["n"]) for p in P]],
            ["三个月以内就翻回来：每年赚亏", *[s(q[p]["whipsaw"]["timing_a_year"]) for p in P]],
            [
                "平均每段赚亏",
                *[
                    s(q[p]["whipsaw"]["timing_a_year"] / q[p]["whipsaw"]["a_year"], 3)
                    for p in P
                ],
            ],
            ["更长的段：每年赚亏", *[s(q[p]["longer"]["timing_a_year"]) for p in P]],
            ["底仓全部交易成本", *[f"{r['cost'][p]['trend']:.2f}" for p in P]],
        ],
    )
    usd, real, y10 = (r["macro"][x] for x in ("dollar", "real", "y10"))
    claim = table(
        ["说法", "事先定的线", "数据", "占差距", "结论"],
        [
            [
                "商品跌",
                "商品这一类至少占差距的四分之一",
                f"底仓的商品和黄金每年 {s(ct['p2']['commodity'])}，其他年份 {s(ct['other']['commodity'])}。差得最多的是黄金：{s(et['other']['GLD'])} 变成 {s(et['p2']['GLD'])}。油（USO）在底仓里没亏，{s(et['p2']['USO'])}",
                f"{share['commodity']:.0f}%",
                "<b>过线，但机制要改。</b>不是商品大跌亏了钱，趋势分躲开了大部分；是黄金不再赚钱",
            ],
            [
                "美元强",
                "底仓对美元的敏感度区间不含 0，而且解释至少四分之一",
                f"那五年美元指数涨 {usd['change']['p2']:.0f}%。美元每涨 1%，底仓当月平均 {s(usd['beta']['book']['beta'][0])}（95% 区间 {s(usd['beta']['book']['beta'][1])} 到 {s(usd['beta']['book']['beta'][2])}）",
                f"{100 * claims['dollar']['share']:.0f}%",
                "<b>过线，但只是同涨同跌</b>，不是因果。和上一行重叠，不能相加",
            ],
            [
                "加息",
                "国债至少占四分之一，而且加息后比加息前差",
                f"国债：加息前每年 {s(hk['rates_before'])}，加息后（2015-12 起）{s(hk['rates_hikes'])}。但整个底仓是加息<b>前</b>更差：{s(hk['book_before'])}，加息后 {s(hk['book_hikes'])}",
                f"{share['rates']:.0f}%",
                "<b>没过线。</b>国债确实少赚，但不是主因",
            ],
            [
                "趋势被来回打脸",
                "趋势分的择时至少占四分之一，而且短进短出亏得比平时多",
                f"短进短出每年 {s(claims['whipsaw']['p2'])}，其他年份 {s(claims['whipsaw']['other'])}，一样多",
                f"{100 * claims['whipsaw']['share']:.0f}%",
                "<b>没过线。</b>这是每年都要付的代价，不是那五年特有的",
            ],
            [
                "漏掉的：通胀债",
                "没有事先定线",
                f"TIP 每年 {s(ct['p2']['inflation'])}，其他年份 {s(ct['other']['inflation'])}。平均权重从 {wt['p3']['TIP']:.0f}%（2019 到 2021）和 {wt['p1']['TIP']:.0f}%（2005 到 2013）降到 {wt['p2']['TIP']:.0f}%",
                f"{share['inflation']:.0f}%",
                "<b>和商品一样大。</b>看到的，不是检验出来的",
            ],
            [
                "真实利率不再下降",
                "没有，<b>看完拆分才加的</b>",
                f"十年期真实利率：2005 到 2013 共 {s(real['change']['p1'])} 个百分点，2014 到 2018 {s(real['change']['p2'])}，2019 到 2021 {s(real['change']['p3'])}。每降 1 个百分点，底仓当月约 {s(-real['beta']['book']['beta'][0])}",
                f"{100 * real['beta']['book']['explains'] / gap:.0f}%",
                "<b>只是线索。</b>黄金、通胀债、国债都靠它赚钱，能把三类串起来",
            ],
        ],
    )
    wins = table(
        ["换一段时间看", "底仓每年多赚", "其余年份", "SPY 每年多赚", *[f"差距：{CLS[c]}" for c in CLS]],
        [
            [
                f"{k.split()[0]} 到 {k.split()[1]}"
                + ("（主人圈的）" if k.startswith("2014-01 2018") else ""),
                s(v["book"]),
                s(v["rest"]),
                s(v["SPY"]),
                *[s(v["gap"][c]) for c in CLS],
            ]
            for k, v in r["windows"].items()
        ],
        lambda x: "b" if "主人" in x[0] else "",
    )
    scope = table(
        ["2014 到 2018，同样那五年", "每年比现金多赚", "夏普", "最大回撤", "其他两段的夏普：前 / 后"],
        [
            [
                BOOK[b],
                f"{bk['p2'][b]['excess']:+.2f}%",
                f"{bk['p2'][b]['sharpe']:.2f}",
                f"{bk['p2'][b]['max_dd']:.1f}%",
                f"{bk['p1'][b]['sharpe']:.2f} / {bk['p3'][b]['sharpe']:.2f}",
            ]
            for b in [
                "60/40",
                "equal",
                "class20",
                "rp1",
                "core",
                "shrunk",
                "trend",
                "SPY",
            ]
        ],
        lambda x: "b" if "趋势底仓" in x[0] else "",
    )
    always = table(
        ["每年百分点", *P.values(), "判断"],
        [
            ["交易成本", *[s(-r["cost"][p]["trend"]) for p in P], "一直要付"],
            ["趋势分短进短出", *[s(q[p]["whipsaw"]["timing_a_year"]) for p in P], "一直要付"],
            [
                "60/40 换成 18 只等钱",
                *[s(r["ladder"][p]["equal"]) for p in P],
                "2014 年以后一直要付：美股独涨",
            ],
            ["黄金（GLD）", *[s(et[p]["GLD"]) for p in P], "那五年特有"],
            ["通胀债（TIP）", *[s(et[p]["TIP"]) for p in P], "那五年特有"],
            ["国债", *[s(ct[p]["rates"]) for p in P], "那五年特有，较小"],
        ],
    )
    dd = json.loads((OUT / "drawdowns.json").read_text())
    four = ("trend", "core", "60/40", "SPY")
    loser = {**CLS, "other": "成本等", "cash": "现金利息"}

    def lost(w):  # the classes that lost, worst first, until 80% of all losses is named
        bad = sorted((v, c) for c, v in w.items() if v < 0)
        out, seen, whole = [], 0.0, sum(v for v, _ in bad)
        for v, c in bad:
            out.append(f"{loser[c]} {v:.1f}")
            seen += v
            if seen <= 0.8 * whole:
                break
        return "，".join(out)

    five = table(
        ["账本", "高点", "低点", "收复", "深度，同 10% 波动", "高点到低点", "低点到收复", "全程", "主要亏在（百分点）"],
        [
            [
                f"{BOOK[b]}<br><span class=ci>第 {i + 1} 深</span>",
                d["high"],
                d["low"],
                d["back"] or "到 2021 年底没收复",
                f"{d['depth']:.1f}%",
                f"{d['down_months']:.1f} 个月",
                f"{d['total_months'] - d['down_months']:.1f} 个月",
                f"{d['total_months']:.1f} 个月",
                lost(d["who"]),
            ]
            for b in four
            for i, d in enumerate(dd["five"][b])
        ],
        lambda x: "b" if "第 1 深" in x[0] else "",
    )
    wo = dd["without"]
    ways = {
        b: [wo["nothing"][b], wo["calendar"][b], wo["dates"][b], wo["own_dates"][b][b]]
        for b in four
    }

    def cell(d, cut=True):
        mark = "<br>跨过刨掉的日子" if d["crosses_down"] else ""
        return f"{d['depth']:.1f}%<br><span class=ci>{d['high'][:7]} 到 {d['low'][:7]}{mark}</span>"

    cuts = table(
        [
            "最大回撤，同 10% 波动",
            "什么都不刨",
            "刨法一：2020 全年，2008 年 9 到 11 月",
            f"刨法二：回撤本身的日子，{dd['spy_dates']['2008'][0]} 到 {dd['spy_dates']['2008'][1]}，{dd['spy_dates']['2020'][0]} 到 {dd['spy_dates']['2020'][1]}",
            "核对：每个账本刨自己的高点到收复",
        ],
        [[BOOK[b], *[cell(d) for d in ways[b]]] for b in four],
    )
    # the reasons written in table 17 belong to these falls
    assert [wo["dates"][b]["high"][:7] for b in four] == [
        "2006-05",
        "2014-06",
        "2018-08",
        "2018-09",
    ]
    assert all(wo["calendar"][b]["crosses_down"] for b in ("60/40", "SPY"))
    assert not any(wo["dates"][b]["crosses_down"] for b in four)
    dt, dc = dd["five"]["trend"], dd["five"]["core"]
    concl.append(
        f"<b>最深的回撤：</b>同样 10% 波动，趋势底仓最深 {dt[0]['depth']:.1f}%（2020 年 3 月，8 个交易日），朴素核心 {dc[0]['depth']:.1f}%（2008 年）。"
        f"把金融危机和 COVID 按回撤本身的日子刨掉，趋势底仓剩 {wo['dates']['trend']['depth']:.1f}%，朴素核心 {wo['dates']['core']['depth']:.1f}%，反而比 60/40 的 {wo['dates']['60/40']['depth']:.1f}% 深（第 8 节）。"
    )
    logs = table(
        ["时间", "账本", "定义", "结果（每年比现金多赚，净成本）"],
        [
            [
                x["time"][:16].replace("T", " "),
                BOOK[x["run"]],
                DEF[x["run"]],
                x["number"].split()[3],
            ]
            for x in log
        ],
    )
    parts = {
        "CONCL": "".join(f"<li>{x}</li>" for x in concl),
        "ORIGIN": origin,
        "HOLD": holding,
        "SIZE": size,
        "BOOKS": books_table(),
        "YEARS": years,
        "CLASSES": classes,
        "ETFS": etfs,
        "LADDER": ladder,
        "FLIPS": flips,
        "CLAIM": claim,
        "FIVE": five,
        "CUTS": cuts,
        "T2": f"{wo['dates']['trend']['depth']:.1f}%",
        "C2": f"{wo['dates']['core']['depth']:.1f}%",
        "M2": f"{wo['dates']['60/40']['depth']:.1f}%",
        "S2": f"{wo['dates']['SPY']['depth']:.1f}%",
        "M1": f"{wo['calendar']['60/40']['depth']:.1f}%",
        "S1": f"{wo['calendar']['SPY']['depth']:.1f}%",
        "T0": f"{dt[0]['depth']:.1f}%",
        "C0": f"{dc[0]['depth']:.1f}%",
        "M0": f"{dd['five']['60/40'][0]['depth']:.1f}%",
        "S0": f"{dd['five']['SPY'][0]['depth']:.1f}%",
        "K2": f"{wo['dates']['trend']['k']:.1f}",
        "CCOM": f"{-dc[2]['who']['commodity']:.1f}",
        "CDEP": f"{-dc[2]['depth']:.1f}",
        "WINS": wins,
        "SCOPE": scope,
        "ALWAYS": always,
        "LOGS": logs,
        "MADE": made,
        "DRAWN": date.today().isoformat(),
        "SEEN": f"{un['sharpe_2014_2018']:.2f}",
        "LOW": f"{un['lowest_five_years']:.2f}",
        "LOWAT": un["lowest_starts"],
        "FIXED": f"{100 * un['fixed_window']:.0f}%",
        "ANY": f"{100 * un['anywhere']:.0f}%",
        "K": f"{k10['trend']:.2f}",
        "SUM79": f"{share['commodity'] + share['inflation']:.0f}%",
        "GLDGAP": f"{et['other']['GLD'] - et['p2']['GLD']:.2f}",
        "GLDOUT": f"{100 * r['score']['p2']['GLD']['out']:.0f}%",
        "GLDOWN2": f"{r['etf_own']['p2']['GLD']['excess']:+.1f}%",
        "GLDOWN1": f"{r['etf_own']['other']['GLD']['excess']:+.1f}%",
        "TIPOWN2": f"{r['etf_own']['p2']['TIP']['excess']:+.1f}%",
        "TIPOWN1": f"{r['etf_own']['other']['TIP']['excess']:+.1f}%",
        "CORECOM": s(cc["p2"]["commodity"]),
        "BOOKCOM": s(ct["p2"]["commodity"]),
        "BIG": f"{bk['p2']['trend']['excess'] * k10['trend']:.2f}%",
        "GAP": f"{gap:.2f}",
        "GAPERR": f"{err['book']:.2f}",
        "Y2017": f"{r['year_books']['2017']['trend']:+.1f}%",
        "Y2013": f"{r['year_books']['2013']['trend']:+.1f}%",
        "EFA2": f"{r['etf_own']['p2']['EFA']['excess']:+.1f}%",
        "EEM2": f"{r['etf_own']['p2']['EEM']['excess']:+.1f}%",
        "SPY2": f"{r['etf_own']['p2']['SPY']['excess']:+.1f}%",
        "SPYSCORE": f"{r['score']['p2']['SPY']['mean']:.2f}",
        "SPYCORE": f"{r['weight']['core']['p2']['SPY']:.1f}%",
        "SPYBOOK": f"{wt['p2']['SPY']:.1f}%",
        "REAL": "；".join(
            f"{n} {s(v[0], 1)}%（95% 区间 {s(v[1], 1)} 到 {s(v[2], 1)}）"
            for n, v in (
                ("黄金", real["funds"]["GLD"]),
                ("通胀债", real["funds"]["TIP"]),
                ("七到十年国债", real["funds"]["IEF"]),
            )
        ),
        "SPYPART": f"{100 * wt['p2']['SPY'] / eq['p2']:.0f}%",
        "COREGROSS": f"{100 * sc['all']['core_gross']:.0f}%",
        "TWO": f"{r['weight']['core']['all']['SHY'] + r['weight']['core']['all']['TIP']:.0f}%",
        "CASH": f"{100 * sc['all']['cash']:.0f}%",
        "BETAUSD": s(usd["beta"]["book"]["beta"][0]),
    }
    html = (HERE / "page_template.html").read_text()
    for k, v in parts.items():
        assert f"[[{k}]]" in html, k
        html = html.replace(f"[[{k}]]", str(v))
    assert not re.search(r"\[\[[A-Z0-9_]+\]\]", html)
    cum = {
        c: f[[f"part|trend|{t}" for t in ts]].sum(axis=1).cumsum() * 100
        for c, ts in sl.items()
    }
    mw = {
        b: {
            c: [
                round(100 * float(x), 2)
                for x in m[[f"{kind}|{t}" for t in ts]].fillna(0).sum(axis=1)
            ]
            for c, ts in sl.items()
        }
        for b, kind in (("trend", "timed"), ("core", "core"))
    }
    yr = m.index.year
    sco = {
        c: [
            round(float(x), 3)
            for x in m[[f"timed|{t}" for t in ts]]
            .fillna(0)
            .groupby(yr)
            .sum()
            .sum(axis=1)
            / m[[f"core|{t}" for t in ts]].fillna(0).groupby(yr).sum().sum(axis=1)
        ]
        for c, ts in sl.items()
    }
    week = f["fred|DTWEXBGS"].ffill()
    data = {
        "cls": CLS,
        "rest": REST,
        "p": P,
        "book": BOOK,
        "ladderOrder": LADDER,
        "step": STEP,
        "dates": [str(x.date()) for x in f.index],
        "cash": [round(float(x) * 1e8) for x in f["cash"]],
        "ret": {
            b: [round(float(x) * 1e7) for x in f[b]]
            for b in ("trend", "core", "60/40", "SPY")
        },
        "k": {b: k10[b] for b in ("trend", "core", "60/40", "SPY")},
        "months": [str(x.date()) for x in m.index],
        "weight": mw,
        "score": sco,
        "year": {b: r["class_year"][b] for b in ("trend", "core")},
        "cls_p": {b: {p: r["class"][b][p] for p in P} for b in ("trend", "core")},
        "ladder": {p: r["ladder"][p] for p in P},
        "cuts": {b: [d["depth"] for d in ways[b][:3]] for b in four},
        "roll": {
            b: {
                "x": r["unusual"][b]["ends"],
                "y": [round(x, 3) for x in r["unusual"][b]["series"]],
            }
            for b in ("trend", "core", "60/40")
        },
        "share": [
            ["商品和黄金", share["commodity"]],
            ["通胀债（没有事先定线）", share["inflation"]],
            ["美元（和上面重叠）", 100 * claims["dollar"]["share"]],
            ["趋势分择时", 100 * claims["whipsaw"]["share"]],
            ["国债（加息）", share["rates"]],
        ],
        "cum": {c: [round(float(x), 3) for x in cum[c]] for c in cum},
        "usd": [None if np.isnan(x) else round(float(x), 2) for x in week],
    }
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    html = html.replace("/*DATA*/null", text.replace("</", "<\\/"))
    html = html.replace("/*PLOTLY*/", get_plotlyjs())
    path = HERE / "flat.html"
    path.write_text("\n".join(x.rstrip() for x in html.splitlines()) + "\n")
    print(path.name, round(path.stat().st_size / 1024), "KB")


DEF = {
    "60/40": "SPY 60%、IEF 40%，每月调回",
    "equal": "当时有交易的基金每只一样多的钱，每月调回，满仓",
    "class20": "五类各 20%，类里平分",
    "rp1": "朴素核心的权重缩放到合计 1",
    "core": "五类风险均分，往 10% 波动放大，总仓位最多 1.5，单只最多 25%",
    "shrunk": "朴素核心乘一个固定数（底仓平均仓位 ÷ 核心平均仓位，事后才知道）",
    "timed": "朴素核心乘趋势分，不做回撤减仓",
    "trend": "已记录的底仓 d8cba4eb：趋势分加回撤减仓",
}

if __name__ == "__main__":
    main()
