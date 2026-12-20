# 2026-12-15: created by researcher base-book-components (lead goal G136).
"""The page for the owner, ``flow.html``: Chinese, every chart and table numbered, every number read from results/.

    PYTHONPATH=. python <this folder>/build_page.py      # after looks.py, books.py and tables.py

Refuses to build when a verdict written in the text no longer holds. The five falls are drawn with the owner's event-study
format (``alpha_research.backtests.reporting.event_study``, G116).
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from plotly.offline import get_plotlyjs

from alpha_research.backtests.reporting.event_study.book import Window
from alpha_research.backtests.reporting.event_study.panels import (
    Line,
    Mark,
    Panel,
    Phase,
)
from alpha_research.backtests.reporting.event_study.render import figure
from alpha_research.backtests.reporting.raw_sharpe import raw_sharpe_line

HERE = Path(__file__).resolve().parent
YESTERDAY = (
    HERE.parent / "2026-12-14_flat_2014_2018" / "results"
)  # the same book's falls, by class
OUT = HERE / "results"
NAME = {
    "sell5": "净卖出",
    "vpin": "一边倒",
    "hour5": "收盘一小时",
    "rvjump": "盘中波动跳升",
    "day5": "白天多跌",
    "flight5": "避险",
}
COLOR = dict(
    zip(NAME, ("#2a78d6", "#8a63d2", "#eda100", "#d6455d", "#1baf7a", "#111111"))
)
GROUP = {"stocks": "股票（ES）", "treasuries": "国债（ZN）", "gold": "黄金（GC）", "oil": "原油（CL）"}
SHORT = {
    "stocks": "股票",
    "treasuries": "国债",
    "gold": "黄金",
    "oil": "原油",
    "credit": "信用债篮子",
}
BOOK = {
    "trend": "趋势底仓（原来的账本）",
    "return": "更快回来（最好的候选）",
    "leave": "更快离开",
    "gate": "门控换成净卖出",
    "every_fall": "每个急跌日都卖",
    "half_always": "一直留一半",
    "reread": "急跌日重读趋势分",
    "deep": "现在的 1.10 线",
    "known": "偷看未来（天花板）",
    "60/40": "60/40（SPY 60 / IEF 40）",
    "SPY": "SPY 买入持有",
}
FALL = {
    "2011-08": "2011-08",
    "2015-08": "2015-08",
    "2018-02": "2018-02",
    "2018-Q4": "2018 四季度",
    "2020-03": "2020-03",
}


def table(head, rows, mark=lambda r: "") -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join(
        f'<tr class="{mark(r)}">' + "".join(f"<td>{x}</td>" for x in r) + "</tr>"
        for r in rows
    )
    return f'<div class="wrap"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def s(x: float, d: int = 2, unit: str = "") -> str:
    y = round(x, d)
    return f"{0.0 if y == 0 else y:+.{d}f}{unit}".replace("-", "−")


def n(x: float, d: int = 2) -> str:
    y = round(x, d)
    return f"{0.0 if y == 0 else y:.{d}f}".replace("-", "−")


def luck(x: float) -> str:
    return "不到 1%" if x < 0.01 else f"{100 * x:.0f}%"


def small(x: float) -> str:
    return "不到 0.01%" if x < 0.01 else f"{n(x)}%"


def span(a: float, b: float, d: int = 1, unit: str = "") -> str:
    return f"{s(a, d)} 到 {s(b, d)}{unit}"


# ------------------------------------------------------------------------------------------------ pieces
def features_table(x: dict) -> str:
    raw, z, u = x["2018-02-05"]["raw"], x["2018-02-05"]["measured"], x["usual"]
    pct = lambda v, d=1: s(100 * v, d, "%")  # noqa: E731
    rows = [
        [
            "sell5",
            "五天的净卖出量 ÷ 五天的成交量",
            "大卖家一天卖不完，要连着卖几天",
            "减",
            f"{pct(u['sell5'][1])}（{pct(u['sell5'][0])} 到 {pct(u['sell5'][2])}）",
            pct(raw["sell5"]),
            "每 100 张成交里，卖的比买的多 6 张",
        ],
        [
            "vpin",
            "一天成交有多一边倒，0 到 1（VPIN）",
            "做市商被单边打穿就后退，下一张单把价格推得更远",
            "减",
            f"{n(u['vpin'][1])}（{n(u['vpin'][0])} 到 {n(u['vpin'][2])}）",
            n(raw["vpin"]),
            "一半以上的成交挤在同一边",
        ],
        [
            "hour5",
            "五天里，收盘前一小时平均跌多少",
            "必须在收盘前卖完的人不挑价格，第二天常常还回来",
            "加",
            f"{pct(u['hour5'][1], 2)}（{pct(u['hour5'][0], 2)} 到 {pct(u['hour5'][2], 2)}）",
            pct(raw["hour5"], 2),
            "每天最后一小时平均又跌 0.38%",
        ],
        [
            "rvjump",
            "盘中波动 ÷ 它自己最近的平均，取五天平均",
            "按波动定仓位的基金，波动一跳就要减仓",
            "减",
            f"{n(u['rvjump'][1])}（{n(u['rvjump'][0])} 到 {n(u['rvjump'][2])}）",
            n(raw["rvjump"]),
            "盘中波动是平常的两倍多",
        ],
        [
            "day5",
            "五天里，白天比夜里平均多跌多少",
            "白天跌是美国的基金在卖，夜里跌多半是消息",
            "减",
            f"{pct(u['day5'][1], 2)}（{pct(u['day5'][0], 2)} 到 {pct(u['day5'][2], 2)}）",
            pct(raw["day5"], 2),
            "每个白天比夜里多跌 0.70%",
        ],
        [
            "flight5",
            "（股票期货净卖出 − 国债期货净卖出）÷ √2",
            "卖股票、买国债是逃命；两样都卖是利率冲击",
            "减",
            "0 上下",
            f"{n(z['flight5'])} 个标准差",
            "比平常更像逃命，但不算极端",
        ],
    ]
    assert (
        abs(100 * raw["sell5"] - 6) < 0.1
        and raw["vpin"] > 0.5
        and abs(1e4 * raw["hour5"] - 38) < 0.6
    )
    assert raw["rvjump"] > 2 and abs(1e4 * raw["day5"] - 70) < 0.6
    return table(
        [
            "特征",
            "怎么算",
            "为什么可能有用",
            "事先写的方向",
            "平常（中位数，5% 到 95%）",
            "2018-02-05",
            "大白话",
            "比过去一年高几个标准差",
        ],
        [
            [
                f"<b>{NAME[r[0]]}</b><br><span class=ci>{r[0]}</span>",
                *r[1:],
                s(z[r[0]], 1),
            ]
            for r in rows
        ],
    )


def example_table(e: dict, leave: dict) -> str:
    w = e["worlds"]
    first = leave["features"][leave["best"]]
    return table(
        ["步骤", "数字", "怎么读"],
        [
            [
                "1. 是不是急跌日",
                f"{e['date']} 收盘，SPY 三天 {s(e['three_sessions_pct'], 1, '%')}；平常三天的波动 {n(e['normal_three_pct'], 2)}%",
                f"{n(e['depth'], 1)} 倍，超过 1.5 倍，是",
            ],
            [
                "2. 这时知道什么",
                f"期货 {e['row']} 那一行：净卖出 {s(e['reading']['sell5'], 1)}，避险 {s(e['reading']['flight5'], 1)}，白天多跌 {s(e['reading']['day5'], 1)}",
                "单位是标准差。当天的期货数据要到 17:00 才收完，所以用前一天的",
            ],
            [
                "3. 之后怎样",
                f"{e['sold']} 开盘卖，{e['bought']} 开盘买回，中间 SPY 比现金少赚 {n(-e['pct'], 1)}%",
                f"等于 {s(e['y'], 1)} 个平常的十天波动。这一次卖对了",
            ],
            [
                "4. 所有急跌日一起",
                "股票 {}，国债 {}，黄金 {}，原油 {}".format(
                    *[s(first["groups"][g]) for g in SHORT if g != "credit"]
                ),
                f"净卖出的排名和之后收益的排名，四组各算一个相关，平均 {s(first['mean'])}",
            ],
            [
                "5. 六个里挑最大的",
                f"{NAME[leave['best']]} {s(first['mean'], 3)}",
                "挑过，所以运气也要照样挑一遍",
            ],
            [
                "6. 运气（更快离开）",
                f"{leave['worlds']:,} 次错位里，{100 * leave['luck']:.1f}% 挑出来的不比它小",
                "几乎每次都能做到，所以这个相关什么也不说明",
            ],
            [
                "7. 同样的算法（更快回来）",
                f"我们的是 {n(e['ours'], 4)}。错开 126、1,000、2,000 天，最大的分别是 "
                + "、".join(n(abs(v["corr"]), 3) for v in w.values()),
                f"{e['all_worlds']:,} 次里有 {e['as_large']} 次不比我们小，{e['as_large']} ÷ {e['all_worlds']:,} = {100 * e['as_large'] / e['all_worlds']:.2f}%",
            ],
        ],
    )


def look_table(d: dict, groups: list[str]) -> str:
    sign = {1: "加", -1: "减"}
    rows = []
    for f, v in d["features"].items():
        row = [f"{NAME[f]}", s(v["mean"], 3), sign[v["expected_sign"]]]
        if len(groups) > 1:
            row += [s(v["groups"][g]) for g in groups]
        row += [
            luck(v["alone"]),
            s(v["without"]["2020"]),
            *[s(x) for x in v["wide"].values()],
        ]
        rows.append(row)
    rows.append(
        [
            "<b>六个里最大的</b>",
            f"<b>{n(abs(d['features'][d['best']]['mean']), 3)}</b>",
            "",
            *([""] * (len(groups) if len(groups) > 1 else 0)),
            f"<b>{100 * d['luck']:.1f}%</b>",
            f"{100 * d['luck_without_2020']:.0f}%（运气）",
            *([""] * len(d["features"]["sell5"]["wide"])),
        ]
    )
    ref = {"depth": "参考：跌得多深", "daily_vol": "参考：日波动跳升", "vix_curve": "参考：VIX ÷ VIX3M"}
    for f, v in d["references"].items():
        rows.append(
            [
                ref[f],
                s(v["mean"], 3),
                "",
                *([s(v["groups"][g]) for g in groups] if len(groups) > 1 else []),
                luck(v["alone"]),
                "",
                *([""] * len(d["features"]["sell5"]["wide"])),
            ]
        )
    words = {"21 sessions": "换成 21 天", "2 deviations": "只看 2 倍以上的急跌"}
    return table(
        [
            "特征",
            "平均相关" if len(groups) > 1 else "相关",
            "事先写的方向",
            *([SHORT[g] for g in groups] if len(groups) > 1 else []),
            "运气（单看它）",
            "去掉 2020",
            *[words[k] for k in d["features"]["sell5"]["wide"]],
        ],
        rows,
        lambda r: "hi" if r[0] == NAME[d["best"]] else ("b" if "参考" in r[0] else ""),
    )


def sides_table(looks: dict) -> str:
    def line(key, side, right, what, act):
        d = looks[key]
        own, other, band = (
            d["sides"],
            d["other_years"]["sides"],
            d["sides_band"][side]["lost"],
        )
        share = (
            (lambda v: v["lost"]) if right == "fell" else (lambda v: 100 - v["lost"])
        )
        lo, hi = band if right == "fell" else (100 - band[1], 100 - band[0])
        return [
            what,
            act,
            f"{own[side]['cases']:,}",
            f"{share(own[side]):.1f}%",
            f"{share(own['all']):.1f}%",
            f"{lo:.1f}% 到 {hi:.1f}%",
            f"{share(other[side]):.1f}%",
            s(own[side]["mean_pct"], 2, "%"),
            s(own["all"]["mean_pct"], 2, "%"),
        ]

    rows = [
        line("leave", "bad", "fell", "更快离开：净卖出偏低的急跌日", "卖出，之后真的亏"),
        line("return", "good", "rose", "更快回来：避险偏高的空仓日", "买回，之后真的涨"),
        line("gate", "good", "rose", "门控：净卖出偏低的信用债急跌日", "换国债，换得划算"),
    ]
    return table(
        [
            "动手的日子",
            "做对 = ",
            "多少天",
            "做对的比例",
            "平常的比例（不挑日子）",
            "运气的 95% 范围",
            "别的年份定规则",
            "之后平均（动手的日子）",
            "之后平均（全部）",
        ],
        rows,
    )


def alarms_table(a: dict) -> str:
    rows = []
    for k, v in {
        "1.10 线（现在的）": a["1.10 line"],
        **{NAME[f]: v for f, v in a["features"].items()},
        "每次警报都动": a["every alarm"],
    }.items():
        rows.append(
            [
                k,
                v["exits"],
                v["true"],
                f"{100 * v['true'] / v['exits']:.0f}%",
                n(v["F"]),
                s(v["paid"], 1),
                *["在" if x else "丢了" for x in v["kept"]],
                luck(v["as_many_true_by_luck"]) if "as_many_true_by_luck" in v else "—",
            ]
        )
    return table(
        [
            "用什么决定动不动",
            "动了几次",
            "其中真警报",
            "真的比例",
            "F",
            "合计赚（信用债篮子的 %，3 倍成本）",
            "2011-07-28 那次",
            "2020-02-27 那次",
            "运气能抓到一样多",
        ],
        rows,
        lambda r: "b" if "线" in str(r[0]) or "每次" in str(r[0]) else "",
    )


def books_table(b: dict) -> str:
    c = b["samples"]["all"]["curves"]
    rows = []
    for k in [
        "trend",
        "return",
        "return_oy",
        "leave",
        "leave_oy",
        "gate",
        "every_fall",
        "reread",
        "half_always",
        "deep",
        "known",
        "60/40",
        "SPY",
    ]:
        v = c.get(f"{k}|trend", c.get(k))
        name = BOOK.get(k) or BOOK[k[:-3]].split("（")[0] + "（别的年份定规则）"
        rows.append(
            [
                name,
                n(v["raw"]["sharpe"]),
                s(100 * v["vol10"]["excess"], 1, "%"),
                s(100 * v["vol10"]["max_dd"], 1, "%"),
                n(v["vol10"]["calmar"]),
                s(100 * v["vol10"]["worst_month"], 1, "%"),
                s(100 * v["vol10"]["crisis"], 1, "%"),
                n(v["vol10"]["beta"]),
                s(100 * v["dd10"]["excess"], 1, "%"),
                f"{100 * v['dd10']['vol']:.1f}%",
                s(100 * v["raw"]["excess"], 2, "%"),
                f"{100 * v['raw']['vol']:.1f}%",
                s(100 * v["raw"]["max_dd"], 1, "%"),
            ]
        )
    return table(
        [
            "账本",
            "夏普",
            "同 10% 波动：每年多赚",
            "同 10% 波动：最大回撤",
            "同 10% 波动：Calmar",
            "同 10% 波动：最差一个月",
            "同 10% 波动：60/40 最差十分之一月份的平均",
            "同 10% 波动：对 SPY 的贝塔",
            "最深跌 10%：每年多赚",
            "最深跌 10%：波动",
            "原始仓位：每年多赚",
            "原始仓位：波动",
            "原始仓位：最大回撤",
        ],
        rows,
        lambda r: "hi"
        if "原来" in r[0]
        else ("b" if r[0].startswith(("60/40", "SPY", "偷看")) else ""),
    )


def diff_table(b: dict) -> str:
    rows = []

    def cell(v):
        return f"{s(100 * v[0], 1)}<br><span class=ci>（{span(100 * v[1], 100 * v[2])}）</span>"

    for k in [
        "leave|trend",
        "leave_oy|trend",
        "every_fall|trend",
        "reread|trend",
        "return|trend",
        "return_oy|trend",
        "half_always|trend",
        "gate|trend",
        "gate|core",
        "deep|trend",
        "deep|core",
        "known|trend",
    ]:
        key, book = k.split("|")
        name = BOOK.get(key) or BOOK[key[:-3]].split("（")[0] + "（别的年份定规则）"
        name = name + ("，装在朴素核心上" if book == "core" else "")
        full, less = (
            b["samples"][x]["minus_book"][k]["vol10"]["excess"]
            for x in ("all", "no_2020")
        )
        dear = b["samples"]["all"]["minus_book"][k + "|3x"]["vol10"]["excess"]
        fall = b["samples"]["all"]["minus_book"][k]["vol10"]["max_dd"]
        rows.append(
            [
                name,
                cell(full),
                cell(less),
                cell(dear),
                s(100 * fall[0], 1),
                f"{b['turnover'][k]:.1f}（原来 {b['turnover'][book]:.1f}）",
                b["trades"][k],
            ]
        )
    return table(
        [
            "每一行减去原来的账本",
            "全部年份",
            "去掉 2020",
            "它自己的交易按 3 倍成本",
            "最大回撤差（正 = 更浅）",
            "每年换手（倍）",
            "动手的日子",
        ],
        rows,
        lambda r: "b" if "别的年份" in r[0] else "",
    )


def where_table(f: pd.DataFrame, falls: dict, deep: list[tuple]) -> tuple[str, dict]:
    inside = pd.Series(False, index=f.index)
    for v in falls.values():
        inside |= (f.index > v["high"]) & (f.index <= v["low"]["date"])
    rows, got = [], {}
    for k in [
        "leave",
        "leave_oy",
        "every_fall",
        "reread",
        "return",
        "return_oy",
        "half_always",
        "gate",
        "deep",
        "known",
    ]:
        x = 100 * (f[f"{k}|trend"] - f["trend"])
        name = BOOK.get(k) or BOOK[k[:-3]].split("（")[0] + "（别的年份定规则）"
        parts = [x[(f.index > a) & (f.index <= b)].sum() for a, b, _ in deep]
        got[k] = (x[inside].sum(), x[~inside].sum())
        rows.append(
            [
                name,
                s(x.sum(), 1),
                s(x[inside].sum(), 1),
                s(x[~inside].sum(), 1),
                *[s(v, 1) for v in parts],
            ]
        )
    got["days"] = int(inside.sum())
    head = [
        f"账本第{w}深的回撤<br>{a:%Y-%m-%d} 到 {b:%Y-%m-%d}<br>（账本自己 {s(100 * d, 1)}%）"
        for w, (a, b, d) in zip("一二三", deep)
    ]
    return table(["减去原来的账本", "十一年合计", "五次急跌里", "其余的日子", *head], rows), got


def deepest(x: pd.Series, count: int = 3) -> list[tuple]:
    """The deepest separate falls of a return series: (high, low, depth)."""
    level = (1 + x).cumprod()
    top = level.cummax()
    fall, out = level / top - 1, []
    for _ in range(count):
        low = fall.idxmin()
        high = level.loc[:low].index[(level.loc[:low] == top.loc[:low]).to_numpy()][-1]
        back = level.index[(level.index > low) & (level >= level[high])]
        out.append((high, low, float(fall[low])))
        fall = fall.mask(
            (fall.index >= high)
            & (fall.index <= (back[0] if len(back) else level.index[-1])),
            0.0,
        )
    return out


def falls_table(looks: dict, lit: dict) -> tuple[str, list[int]]:
    rows, lead = [], []

    def cell(v):
        return (
            f"{v['date'][5:]}（{s(v['lost'], 1)}%）{'' if v['before_low'] else '，已过低点'}"
        )

    for k, v in looks["falls"].items():
        first = min(
            (x for x in v["features"].values() if x), key=lambda x: x["sessions"]
        )
        one = lit["falls"][k]
        assert first["date"] == one["date"]
        lead.append(v["vix_110"]["sessions"] - first["sessions"])
        rows.append(
            [
                FALL[k],
                f"{v['high'][5:]} 到 {v['low']['date'][5:]}<br>{s(v['low']['lost'], 1)}%",
                cell(v["fall_day"]),
                f"{cell(first)}<br><span class=ci>{'、'.join(NAME[f] for f in one['which'])}</span>",
                cell(v["vix_110"]),
                cell(v["daily_cut"]),
                cell(v["month_end_cut"]),
                n(v["score_at_high"]),
            ]
        )
    return (
        table(
            [
                "急跌",
                "SPY 高点到低点",
                "第一个急跌日",
                "六个特征里第一个到 2",
                "VIX ÷ VIX3M 到 1.10",
                "趋势分每天读：砍掉一半",
                "账本（月末读）：砍掉一半",
                "高点那天账本里的分",
            ],
            rows,
        ),
        lead,
    )


def five_table(f: pd.DataFrame, b: dict, falls: dict) -> str:
    """Figure 12 in numbers: the deepest fall of each curve at 10% volatility and its return in the five named falls."""
    rows = []
    for k, name in BOOK.items():
        c = f"{k}|trend" if f"{k}|trend" in f else k
        v = b["samples"]["all"]["curves"][c]["vol10"]
        x = f["cash"] + v["k"] * (f[c] - f["cash"])
        a, z, depth = deepest(x, 1)[0]
        assert abs(depth - v["max_dd"]) < 1e-5  # daily.csv.gz is rounded
        inside = [
            100
            * (
                (1 + x[(x.index > w["high"]) & (x.index <= w["low"]["date"])]).prod()
                - 1
            )
            for w in falls.values()
        ]
        rows.append(
            [
                name,
                s(100 * depth, 1),
                f"{a:%Y-%m-%d} 到 {z:%Y-%m-%d}",
                *[s(y, 1) for y in inside],
            ]
        )
    return table(
        ["账本", "最大回撤", "从哪天到哪天", *[FALL[k] for k in falls]],
        rows,
        lambda r: "hi"
        if "原来" in r[0]
        else ("b" if r[0].startswith(("60/40", "SPY", "偷看")) else ""),
    )


def before_table(paths: pd.DataFrame, falls: dict) -> tuple[str, list[str]]:
    """The highest reading of each feature from SPY's high to the day before the daily score was cut by half."""
    rows, lit = [], []
    for k, v in falls.items():
        d = paths[
            (paths["fall"] == k)
            & (paths.index >= v["high"])
            & (paths.index < v["daily_cut"]["date"])
        ]
        top = d[list(NAME)].max()
        if (top >= 2).any():
            lit.append(k)
        days = f"{v['high'][5:]} 到 {d.index[-1]:%m-%d}（{len(d)} 天）"
        rows.append(
            [FALL[k], days, *[f"<b>{s(x, 1)}</b>" if x >= 2 else s(x, 1) for x in top]]
        )
    return table(["急跌", "看的日子", *NAME.values()], rows), lit


def episodes(paths: pd.DataFrame, looks: dict, lit: dict, made: str) -> dict:
    """Three panels for each of the five falls, in the owner's event-study format."""
    out = {}
    for k, v in looks["falls"].items():
        d = paths[paths["fall"] == k]
        w = Window(pd.date_range(d.index[0], d.index[-1], freq="D"), d.index)
        at = {
            "①": v["fall_day"]["date"],
            "②": lit["falls"][k]["date"],
            "③": v["month_end_cut"]["date"],
            "④": v["low"]["date"],
        }
        same: dict[str, str] = {}
        for label, day in at.items():
            same[day] = same.get(day, "") + label
        marks = tuple(Mark(pd.Timestamp(day), label) for day, label in same.items())
        study = SimpleNamespace(
            window=w,
            marks=marks,
            phases=(
                Phase(pd.Timestamp(v["high"]), pd.Timestamp(v["low"]["date"]), "red"),
            ),
        )
        panels = (
            Panel(
                "SPY",
                "高点 = 100（线性）",
                [Line("SPY", w.joined(d["spy"]), "#111111")],
                digits=1,
            ),
            Panel(
                "特征",
                "标准差",
                [Line(NAME[f], w.joined(d[f]), COLOR[f]) for f in NAME],
                digits=1,
            ),
            Panel(
                "趋势分",
                "0 到 1",
                [
                    Line("账本用的（月末读）", w.joined(d["month_score"]), "#111111"),
                    Line("每天读一次", w.joined(d["daily_score"]), "#2a78d6"),
                ],
                digits=2,
            ),
        )
        figs = []
        for p, height in zip(panels, (300, 360, 260)):
            fig = figure(p, study, height)
            fig.update_xaxes(hoverformat="%Y-%m-%d")
            figs.append(json.loads(fig.to_json()))
        which = "、".join(NAME[f] for f in lit["falls"][k]["which"])
        gone = int(d[list(NAME)].isna().to_numpy().sum())
        foot = (
            f"① 第一个急跌日 {at['①']} · ② 六个特征里第一个到 2：{at['②']}（{which}） · ③ 账本月末把分砍掉一半以上 {at['③']} · ④ 低点 {at['④']}。浅红 = 高点到低点。"
            f"{len(w.calendar)} 个日历日，{len(w.sessions)} 个交易日，每条线一天一个点；白带是休市日，没有点，线在那里断开。特征缺 {gone} 个值，没有填。"
            f"特征画在能用它的那一天（期货日的下一个交易日收盘）。来源：yfinance 复权收盘；CME 一分钟线日频表（签收，WARN）；FRED 的 VIX；趋势分按记录的公式重算。{made} 跑的，没有新的账本回测。"
        )
        days = [
            [f"{x:%Y-%m-%d}", bool(x in w.sessions), x.weekday() == 0]
            for x in w.calendar
        ]
        out[k] = {"name": FALL[k], "fig": figs, "days": days, "foot": foot}
    return out


def log_row(x: dict) -> list[str]:
    """One line of the sandbox log in Chinese; an unknown run stops the build."""
    run, v = x["run"], x["number"]
    many = re.match(r"[0-9]+", x["read"])
    count = f"{int(many.group()):,}" if many else ""

    def each(f, cut="；"):
        return cut.join(f"{NAME.get(k, k)} {f(y)}" for k, y in v.items())

    if run.startswith("book "):
        key, book = run[5:].split("|")
        name = BOOK.get(key) or BOOK[key[:-3]].split("（")[0] + "（别的年份定规则）"
        what = [
            "账本：" + name,
            "装在" + {"trend": "趋势底仓", "core": "朴素核心"}[book] + "上，规则见表 15",
            "2011 到 2021 年，同样 10% 波动",
        ]
        text = f"每年多赚的差 {s(100 * v['diff'])} 个百分点（{span(100 * v['from'], 100 * v['to'], 2)}），去掉 2020 {s(100 * v['no_2020'])}"
    elif run.startswith(("look 1", "look 2", "look 3")):
        name, days, case = {
            "1": ("检验一：更快离开", 10, "急跌日"),
            "2": ("检验二：更快回来", 10, "空仓日"),
            "3": ("检验三：门控，信用债急跌日", 20, "急跌日"),
        }[run[5]]
        what = [name, f"六个特征和之后 {days} 天收益的排名相关", f"{count} 个{case}"]
        text = (
            f"最大的是{NAME[v['best']]} {s(v['mean'], 4)}，运气 {100 * v['luck']:.1f}%；全部："
            + "，".join(f"{NAME[k]} {s(y, 3)}" for k, y in v["all"].items())
        )
    elif run.startswith("look 4"):
        what = ["检验四：门控，记录的警报", "1.10 线的等待规则和次数不变，换成每个特征", "39 次警报，9 次真的"]
        text = "真警报 / F：" + "；".join(
            f"{NAME.get(k, '1.10 线')} {y[0]} / {n(y[2])}" for k, y in v.items()
        )
    elif run == "named falls":
        fixed = x["changed"].startswith("the first fall day")
        what = [
            "五次有名的急跌",
            "每次的第一个急跌日" + ("（改正上面那一行的说明）" if fixed else "（原来的说明写错，写成了特征到 2 的日子）"),
            "SPY 的五次急跌，只是描述",
        ]
        text = "；".join(v.values())
    elif run.startswith("check, price copy"):
        where = {"return": "更快回来，避险", "gate": "门控，净卖出", "gate_flight": "门控，避险"}[
            run.split("(")[1][:-1]
        ]
        what = ["检查：拿掉价格（" + where + "）", "用期货自己的涨跌代替估计的买卖；看完四次检验后加的", "和检验同样的日子"]
        text = (
            f"原来 {s(v['flow'], 3)}，用价格代替 {s(v['price'], 3)}，拿掉价格 {s(v['flow_left'], 3)}"
        )
    elif run.startswith("picture"):
        what = [
            "图 2、图 3：急跌前后的读数",
            "从前 10 天到后 15 天的平均；看完四次检验后加的",
            f"SPY 的 {count} 次急跌",
        ]
        text = "第一个急跌日：" + each(s)
    elif run.startswith("table (d)"):
        what = ["表 21：方向还是大小", "方向 / 大小 / 拿掉自己过去的波动之后的大小", f"{count} 个交易日，九只基金"]
        text = each(lambda y: " / ".join(s(z, 3) for z in y))
    elif run == "check, the luck shares recomputed":
        side = {"leave": "更快离开", "return": "更快回来"}
        what = ["检查：检验一、二另写代码重算", "把特征表整条往后滚，再用 pandas 算排名相关", "和检验同样的日子"]
        text = (
            "；".join(
                f"{side[k]} {s(r, 4)}，2,518 个错位里 {m:,} 个不比它小" for k, (r, m) in v.items()
            )
            + "，和原来一样"
        )
    elif run == "count, SPY fall days since 1993":
        what = ["数一数：SPY 的急跌", "同样的急跌日规则，往前数到 1993 年；只数次数，不看之后的涨跌", "SPY，1993 到 2021 年"]
        text = (
            "；".join(
                f"{k.replace('-', ' 到 ')} 年 {d} 天，{m} 次" for k, (d, m) in v.items()
            )
            + "。2011 年以来比图 2 多一次：2021-12-20，它的后十天在数据截止以后，图 2 没有算"
        )
    elif run == "expected, what one run from 2022 on can show":
        what = [
            "2022 年以后能证实多少",
            "按 1993 年以来的频率估 2022 到 2025 年 9 月的次数；没有读 2022 年以后",
            "SPY，1993 到 2021 年",
        ]
        text = f"约 {v['falls']} 次急跌；真能分对 56% 时 {100 * v['0.56']:.0f}% 过关，65% 时 {100 * v['0.65']:.0f}%；合起来约 {100 * v['weighted']:.0f}%"
    elif run == "table (b), how good a stop has to be":
        what = ["第三天止损要多准才划算", "拿同样的日子粗算，来回成本 0.10%；看完账本之后加的", f"{count} 个急跌日，五只股票基金"]
        text = "；".join(
            {"all": "全部", "no_2020": "去掉 2020"}[k]
            + "，每个急跌日省 "
            + "，".join(f"{100 * float(a):.0f}% 时 {small(y)}" for a, y in part.items())
            for k, part in v.items()
        )
    elif run.startswith(("table (b)", "check, the stop")):
        own = {"own": "自己的价格", "flow": "压力特征", "both": "两套一起"}
        again = run.startswith("check")
        what = [
            "检查：表 20 另写代码重算" if again else "表 20：第三天止损",
            "样本内：只比同一年 / 不限同一年" if again else "样本内 / 留出的那一年",
            f"{count} 个急跌日，五只股票基金",
        ]
        text = "；".join(
            f"{own[k]} {100 * y[0]:.1f}% / {100 * y[1]:.1f}%" for k, y in v.items()
        )
    else:
        raise SystemExit(f"a run the page does not know: {run}")
    return [x["time"][5:16].replace("T", " "), *what, text]


def scope_table(looks: dict) -> str:
    pick = [("leave", "sell5"), ("return", "flight5"), ("gate", "sell5")]
    d = {k: (looks[k], looks[k]["features"][f]) for k, f in pick}

    def row(name, get):
        return [
            name,
            *[s(x) if x is not None else "—" for x in (get(*d[k]) for k, _ in pick)],
        ]

    rows = [row("全部", lambda a, v: v["mean"])]
    rows += [
        row(f"只看{SHORT[g]}", lambda a, v, g=g: v["groups"].get(g))
        for g in ("stocks", "treasuries", "gold", "oil")
    ]
    rows.append(row("去掉 2020 全年", lambda a, v: v["without"]["2020"]))
    rows += [row(f"去掉 {FALL[k]} 这次急跌", lambda a, v, k=k: v["without"][k]) for k in FALL]
    rows.append(row("看 21 天，不是 10 天", lambda a, v: v["wide"].get("21 sessions")))
    rows.append(row("只看 2 倍以上的急跌", lambda a, v: v["wide"].get("2 deviations")))

    def years(a, v):
        x = [y["mean"] for y in a["by_year"].values() if y["mean"] is not None]
        return f"{sum(np.sign(y) == np.sign(v['mean']) for y in x)} / {len(x)}"

    rows.append(["同方向的年数", *[years(*d[k]) for k, _ in pick]])
    return table(
        ["范围", "更快离开：净卖出", "更快回来：避险", "门控：净卖出"],
        rows,
        lambda r: "hi" if r[0] == "全部" else "",
    )


def dots(d: dict, limits: list[float]) -> dict:
    """What the dot charts need of one look."""
    by = {k: {f: v[k] for f, v in d["features"].items()} for k in ("mean", "band")}
    return {**by, "best": d["best"], "range": limits}


# ------------------------------------------------------------------------------------------------ the page
def main() -> None:
    looks, tabs, books = (
        json.loads((OUT / f"{x}.json").read_text())
        for x in ("looks", "tables", "books")
    )
    f = pd.read_csv(OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    paths = pd.read_csv(OUT / "falls.csv.gz", index_col="date", parse_dates=True)
    log = [json.loads(x) for x in (HERE / "sandbox_log.jsonl").read_text().splitlines()]
    if max(f.index.max(), paths.index.max()) > pd.Timestamp("2021-12-31"):
        raise SystemExit("a row after the training period")
    leave, back, gate, alarms = (
        looks[k] for k in ("leave", "return", "gate", "alarms")
    )
    allr, less = (books["samples"][x]["minus_book"] for x in ("all", "no_2020"))
    # the verdicts written in the template, by the rules of plan.md
    assert leave["luck"] > 0.10 and 0.025 < back["luck"] <= 0.10 and gate["luck"] > 0.10
    assert (leave["best"], back["best"], gate["best"]) == ("sell5", "flight5", "sell5")
    assert leave["sign"] > 0 and back["sign"] > 0 and gate["sign"] < 0
    flight = back["features"]["flight5"]
    assert min(flight["groups"].values()) > 0 and flight["without"]["2020"] > 0
    assert flight["mean"] > max(abs(v["mean"]) for v in back["references"].values())
    line = alarms["1.10 line"]
    assert max(v["true"] for v in alarms["features"].values()) <= line["true"]
    for k in ("leave_oy|trend", "return_oy|trend", "gate|trend"):
        assert allr[k]["vol10"]["excess"][1] < 0
    assert (
        allr["leave|trend"]["vol10"]["excess"][2] < 0
        and allr["every_fall|trend"]["vol10"]["excess"][2] < 0
    )
    assert (
        allr["return_oy|trend"]["vol10"]["excess"][0]
        < allr["half_always|trend"]["vol10"]["excess"][0]
    )
    around = tabs["around"]
    zero = around["steps"].index(0)
    ahead = max(abs(x) for v in around["mean"].values() for x in v[:zero])
    late = {k: int(np.argmax(v)) - zero for k, v in around["mean"].items()}
    assert ahead < 0.4 and all(1 <= late[k] <= 5 for k in NAME), late
    assert min(around["spy"][zero + 1 :]) > around["spy"][zero]
    after, copy, stop = tabs["after_a_fall"], tabs["copy"], tabs["stop"]
    bar, calm = stop["bar"]["all"], stop["bar"]["no_2020"]
    many, few = (tabs["spy_falls"][k] for k in ("1993-2021", "2011-2021"))
    later = tabs["spy_falls"]["new_years"]
    own_out = stop["sets"]["own"]["year_left_out"]
    assert round(own_out, 2) == 0.56 and bar["areas"]["0.56"]["pays"] < 0.01
    assert many["area_seen"] < 0.65 < few["area_seen"]
    size = tabs["size_or_sign"]["features"]
    assert size["rvjump"]["size_left"]["luck"] == 0 and all(
        size[k]["size_left"]["luck"] > 0.05 for k in NAME if k != "rvjump"
    )
    made = looks["made_on"][:10]
    deep = deepest(f["trend"])
    where, got = where_table(f, looks["falls"], deep)
    falls, lead = falls_table(looks, tabs["first_to_two"])
    assert lead == [2, 1, 4, 0, -1], lead
    trend = books["samples"]["all"]["curves"]["trend"]
    vol = lambda k, i=0: 100 * allr[k]["vol10"]["excess"][i]  # noqa: E731
    raw = {
        k: raw_sharpe_line(f[c], f["cash"], f["SPY"], book=BOOK[k])
        for k, c in (("trend", "trend"), ("return", "return|trend"))
    }

    old = json.loads((YESTERDAY / "drawdowns.json").read_text())["five"]["trend"][0]
    assert old["low"] == f"{deep[0][1]:%Y-%m-%d}"
    hidden = 100 * (old["who"]["credit"] + old["who"]["inflation"]) / old["depth"]
    pay = alarms["features"]
    crash = {
        k: next(x["paid"] for x in v["list"] if x["alarm"] == "2020-02-27")
        for k, v in {
            "line": line,
            "rvjump": pay["rvjump"],
            "flight5": pay["flight5"],
        }.items()
    }
    paid = (
        f"盘中波动跳升和避险合计赚得更多（{s(pay['rvjump']['paid'], 1)} 和 {s(pay['flight5']['paid'], 1)}，1.10 线 {s(line['paid'], 1)}），但都来自 2020-02-27 那一次。"
        f"拿掉它，其余八次三个都是亏的：{s(pay['rvjump']['paid'] - crash['rvjump'], 1)}、{s(pay['flight5']['paid'] - crash['flight5'], 1)} 和 {s(line['paid'] - crash['line'], 1)}。"
    )
    concl = [
        f"<b>更快离开：没有信息。</b>急跌日里，六个特征中最强的一个，和之后十天涨跌的平均相关只有 {n(leave['features']['sell5']['mean'])}。把日期错开，{100 * leave['luck']:.1f}% 的情况都能挑出一个不比它小的（图 7）。",
        f"<b>门控更准：没有信息。</b>最强的相关是 {s(gate['features']['sell5']['mean'])}，{100 * gate['luck']:.0f}% 的错位能做到（图 10）。同样动 {line['exits']} 次，没有一个特征比现在的 1.10 线多抓到真警报，最多都是 {line['true']} 次（表 14）。",
        f"<b>更快回来：不清楚，只有“避险”碰到线边。</b>平均相关 {s(flight['mean'])}，运气 {100 * back['luck']:.2f}%，事先定的线是 2.5%；方向和我事先写的相反（图 8）。放进账本没有变好：每年 {s(vol('return_oy|trend'), 1)} 个百分点，95% 区间 {span(vol('return_oy|trend', 1), vol('return_oy|trend', 2))}（表 18）。",
        f"<b>为什么：特征和下跌同一天亮，不提前。</b>SPY 的 {around['falls']} 次急跌，第一天之前六个特征平均都在 0 附近，第一天之后 1 到 5 天才最高，那时 SPY 已经跌完 {n(-around['spy'][zero], 1)}%（图 2、图 3）。",
        f"<b>顺带看清了一件事：急跌第三天一律卖出，在这本账上是亏的。</b>同样 10% 波动，每年少赚 {n(-vol('every_fall|trend'), 1)} 个百分点（区间 {span(vol('every_fall|trend', 1), vol('every_fall|trend', 2))}）。按原始仓位加起来，五次大跌里省了 {n(got['every_fall'][0], 1)} 个百分点，其余的日子少赚 {n(-got['every_fall'][1], 1)} 个（表 19）。急跌日之后十天，SPY 平均还涨 {n(after['SPY']['mean'], 1)}%，和平常的日子一样。所以止损要会挑：随便拿一个会继续跌的急跌日和一个不会的，读数要有 70% 左右的机会分对，才省得出像样的钱（每个急跌日 {n(bar['areas']['0.70']['pays'])}%）；只看价格自己，现在是 {100 * own_out:.0f}%，抛硬币是 50%。这是主人那个“股票多拿一点，加止损”的想法（卡片 IDEA-095）要先过的一关。",
    ]
    origin = table(
        ["数字", "性质", "哪天跑的", "数据到"],
        [
            [
                "六个特征、四次检验（图 1 到图 10）",
                "新的沙盒计算。方案先提交（<code>92b8ffc6</code>，00:24），第一次把特征和收益放在一起是 00:32",
                made,
                "2021-12-31",
            ],
            [
                "期货每日买卖压力表",
                "已验证的数据，主人 2026-12-14 签收（WARN，12 个品种，DX139）。本页读 ES、ZN、GC、CL",
                "2026-12-14",
                "本页只读到 2021-12-31",
            ],
            [
                "账本的每一行（图 11 到图 13）",
                "新的沙盒回测，在 G134 的比较台上，同一套规则和成本。不是试验，不进账本和策略池",
                made,
                "2021-12-31",
            ],
            [
                "趋势底仓 <code>rp_trend_book_v1</code>",
                "已记录的运行 d8cba4eb。本页重算，和 G134 保存的曲线逐日相同",
                "2026-11-04",
                "本页只读到 2021-12-31",
            ],
            ["39 次警报、真假标签、1.10 线", "IDEA-094 保存的结果，直接读", "2026-12-14", "2021-12-31"],
            ["图 2、图 3、“拿掉价格”的检查", "<b>看完四次检验之后才加的</b>，只用来解释，不改结论", made, "2021-12-31"],
            ["2022 年以后", "没有读，没有跑", "—", "—"],
        ],
    )
    t4 = {}
    for g in GROUP:
        t4[g] = table(
            [
                "特征",
                "有读数的日子",
                "全部日子的中位数",
                "急跌日的中位数",
                "到 2 以上：全部日子",
                "到 2 以上：急跌日",
                "和自己五天涨跌的相关",
            ],
            [
                [
                    NAME[k],
                    f"{100 * v['share']:.0f}%",
                    s(v["all"][2]),
                    s(v["fall"][2]),
                    f"{v['stands_out']:.1f}%",
                    f"{v['stands_out_on_fall_days']:.1f}%",
                    s(v["with_own_5_day_return"]),
                ]
                for k, v in looks["alone"][g].items()
            ],
        )
    steps = [-10, -5, -1, 0, 1, 2, 3, 5, 10, 15]
    at = [around["steps"].index(x) for x in steps]
    head = [f"{x:+d}".replace("-", "−") if x else "第一天" for x in steps]
    around_t = table(
        ["特征", *head],
        [[NAME[k], *[s(v[i]) for i in at]] for k, v in around["mean"].items()],
    )
    spy_t = table(["", *head], [["SPY 累计（%）", *[s(around["spy"][i], 1) for i in at]]])
    both = (
        allr["return|trend"]["vol10"]["excess"],
        less["return|trend"]["vol10"]["excess"],
    )
    rows_t = table(
        ["行", "改了什么", "直觉"],
        [
            [
                "更快离开",
                "急跌日，而且净卖出偏低（数据选出来的一边，和我事先写的相反）：那只基金清仓十个交易日",
                "原来想趁大卖家没卖完先走；数据选的却是反的一边，这本身就是没有信息的样子",
            ],
            ["更快回来", "趋势分是 0，但避险读数偏高：按朴素核心权重的一半拿着，读数落回去就放掉", "别人急着逃，接一点回来"],
            [
                "门控换成净卖出",
                "警报之后用净卖出（偏低的一边，也是数据选的）代替 1.10 线，信用债换成同样波动的国债，20 天",
                "同一个动作，换一个扳机",
            ],
            ["……（别的年份定规则）", "同样的规则，但特征、方向、分界线用另外十年定", "看它在没见过的年份还行不行"],
            ["参考：每个急跌日都卖", "不看特征，急跌日一律清仓十天", "特征要胜过它，才算特征有用"],
            ["参考：急跌日重读趋势分", "急跌日用当天的价格再读一次趋势分，只减不加", "不用新数据，只是读得更勤"],
            ["参考：一直留一半", "九只基金的趋势分最低按 0.5 算", "更快回来要胜过“干脆别全走”"],
            ["参考：现在的 1.10 线", "G134 里的门控，从 2011 年起", "门控要胜过它"],
            ["参考：偷看未来", "只在之后十天真的会亏的急跌日卖", "这类止损的天花板，做不到"],
        ],
    )
    luck_t = table(
        ["", "数值", "说明"],
        [
            ["我们的", n(flight["mean"], 4), "避险，四组平均"],
            ["5% 线", n(back["lines"]["95"], 4), "一百次错位里有五次比它大"],
            ["2.5% 线（事先定的）", n(back["lines"]["97.5"], 4), "两个问题各用一半的 5%"],
            [
                "不比我们小的错位",
                f"{tabs['one_case']['as_large']} / {back['worlds']:,}",
                f"= {100 * back['luck']:.2f}%",
            ],
        ],
    )
    stop_t = table(
        ["输入", "样本内（十一年一起拟合）", "运气的中位数（样本内）", "留出的那一年", "运气的 95% 范围", "运气能做到一样好"],
        [
            [
                {"own": "自己的价格（5 个）", "flow": "压力特征（6 个）", "both": "两套一起（11 个）"}[k],
                f"{100 * v['in_sample']:.0f}%",
                f"{100 * v['in_sample_by_luck'][1]:.0f}%",
                f"<b>{100 * v['year_left_out']:.0f}%</b>",
                f"{100 * v['year_left_out_by_luck'][0]:.0f}% 到 {100 * v['year_left_out_by_luck'][2]:.0f}%",
                luck(v["as_good_by_luck"]),
            ]
            for k, v in stop["sets"].items()
        ],
    )
    size_t = table(
        ["特征", "方向（涨还是跌）", "大小（动多少）", "拿掉自己过去的波动之后的大小"],
        [
            [
                NAME[k],
                *[
                    f"{s(v[c]['corr'], 3)}（{luck(v[c]['luck'])}）"
                    for c in ("sign", "size", "size_left")
                ],
            ]
            for k, v in size.items()
        ],
    )
    spyf, oil = after["SPY"], after["USO"]
    why = [
        f"<b>看到的时候，跌幅已经到底了。</b>第一个急跌日收盘，SPY 平均已经跌 {n(-around['spy'][zero], 1)}%，十天后平均是 {s(around['spy'][zero + 10], 1)}%。特征最高的那几天，下跌平均已经停了（图 2、图 3）。",
        f"<b>急跌日本身就不预告继续跌。</b>SPY 急跌日之后十天平均 {s(spyf['mean'], 2)}%，任意一天之后是 {s(spyf['any_day_mean'], 2)}%；继续亏的比例 {spyf['lost']:.0f}%，平常 {spyf['any_day_lost']:.0f}%。没有继续跌，特征就没有东西可以预告。",
        f"<b>“卖压”大半就是价格。</b>买卖方向是按每分钟的涨跌估的，所以净卖出和五天涨跌的相关：标普 {s(looks['alone']['stocks']['sell5']['with_own_5_day_return'])}，黄金 {s(looks['alone']['gold']['sell5']['with_own_5_day_return'])}。门控上，拿掉价格以后从 {s(copy['gate']['corr']['flow'])} 只剩 {s(copy['gate']['corr']['flow_left'])}，{100 * copy['gate']['alone']['flow_left']:.0f}% 的错位能做到。",
        f"<b>止损付的是错过的收益。</b>急跌日都卖的那一行，原始仓位每年少赚 {n(100 * (trend['raw']['excess'] - books['samples']['all']['curves']['every_fall|trend']['raw']['excess']))} 个百分点。多出来的换手一年 {books['turnover']['every_fall|trend'] - books['turnover']['trend']:.1f} 倍，按每次约 6 个基点只占 {0.06 * (books['turnover']['every_fall|trend'] - books['turnover']['trend']):.2f}；其余都是卖掉之后没拿到的收益。",
        f"<b>账本最疼的那次，大半不在能看的范围里。</b>2020 年 3 月账本亏的钱，{hidden:.0f}% 在信用债和通胀债（昨天那页的保存结果），它们没有对应的期货。五次急跌里，就算偷看未来，这类止损也只省 {n(got['known'][0], 1)} 个百分点（表 19）。",
        f"<b>读得更勤也不行。</b>急跌日用当天价格重读趋势分，每年 {s(vol('reread|trend'), 1)} 个百分点（{span(vol('reread|trend', 1), vol('reread|trend', 2))}）。问题不在“月末才读”，在急跌日之后和平常一样，多半是涨的。",
    ]
    next_t = table(
        ["假设", "为什么可能有用", "反面证据和风险", "粗略概率", "要什么"],
        [
            [
                "<b>1. 股票多拿一点，先按波动调仓位；止损只用价格自己的涨跌</b>（IDEA-095）",
                f"底仓股票太少。自己的价格在没见过的年份有一点点信息（{100 * stop['sets']['own']['year_left_out']:.0f}% 对 50%）；SPY 从 1993 年就有，多出 18 年的急跌",
                f"急跌日一律卖，每年 {s(vol('every_fall|trend'), 1)} 个百分点。止损要先胜过“按波动调仓位”，多半胜不过。就算训练期过了，2022 年以后预计只有约 {later['falls']} 次急跌，能证实的机会约 {100 * later['weighted']:.0f}%（线是 10%）",
                "多拿股票本身是风险溢价，不靠预测；止损胜过按波动调仓：约 10%",
                f"EDA 的名额，数据都在湖里。样本够：SPY 从 1993 年有 {many['falls']} 次分开的急跌（2011 年以来 {few['falls']} 次），{100 * many['area_seen']:.0f}% 就能和抛硬币分开，而低于 65% 的读数本来就不值钱",
            ],
            [
                "<b>2. 把时差缩短一天</b>",
                "期货 17:00 收完，第二天开盘就能动。本页按定好的时差多等了一天，所以没有试",
                f"把图 2 整条往左挪一天，急跌前一天最高也只有 {n(max(v[zero] for v in around['mean'].values()))}，离 2 还很远；而 SPY 的跌幅在第一天就到底了",
                "约 5%",
                "不要新数据，但要先写新的方案。我不建议现在做",
            ],
            [
                "<b>3. 反过来用避险：别人逃得最急时，慢慢接回来</b>",
                f"四组同方向，去掉 2020 也在，拿掉价格还剩 {s(copy['return']['corr']['flow_left'])}",
                f"每天看一次，换手从 {books['turnover']['trend']:.1f} 倍到 {books['turnover']['return|trend']:.1f} 倍；3 倍成本下每年 {s(100 * allr['return|trend|3x']['vol10']['excess'][0], 1)}。方向是看完数据才知道的。期货表从 2010 年开始，没有更早的数据能验证",
                "约 5%",
                "换手低的做法，另写卡片，只能用 2022 年以后检验一次",
            ],
        ],
    )
    seen = [
        f"<b>原油不一样。</b>USO 急跌日之后十天平均再跌 {n(-oil['mean'], 1)}%（平常 {s(oil['any_day_mean'], 1)}%），{oil['lost']:.0f}% 的时候继续亏。另外八只急跌之后平均都是涨的。",
        "<b>盘中波动跳升是一把小尺子。</b>它说明之后动得更大，不说明往哪边动（表 21）。",
        f"<b>趋势分别全走到 0，也许不差。</b>“一直留一半”每年 {s(vol('half_always|trend'), 1)} 个百分点（{span(vol('half_always|trend', 1), vol('half_always|trend', 2))}），回撤更深。区间很宽。",
        f"<b>1.10 线的好处几乎都在 2020 年。</b>装在底仓上每年 {s(vol('deep|trend'), 1)}（{span(vol('deep|trend', 1), vol('deep|trend', 2))}），去掉 2020 只有 {s(100 * less['deep|trend']['vol10']['excess'][0], 1)}。",
        f"<b>卖得最凶的时候，逃去国债常常已经晚了。</b>标普净卖出越高，信用债换国债越不划算（{s(gate['features']['sell5']['mean'])}），但运气也能做到。",
    ]
    logs = table(["时间", "跑了什么", "改了什么", "看了多少", "数字"], [log_row(x) for x in log])
    r, h = raw["trend"]["strategy"], raw["trend"]["hold"]
    raw_line = (
        f"原始仓位、对现金的夏普（DX93）：原来的账本 {r['sharpe']:.2f}，年化收益 {100 * r['ann_return']:.1f}%，最大回撤 {s(100 * r['max_drawdown'], 1)}%；同样贝塔（{raw['trend']['beta']:.2f}）的 SPY 加现金是 {h['sharpe']:.2f}、{100 * h['ann_return']:.1f}%、{s(100 * h['max_drawdown'], 1)}%；"
        f"更快回来是 {raw['return']['strategy']['sharpe']:.2f}、{100 * raw['return']['strategy']['ann_return']:.1f}%、{s(100 * raw['return']['strategy']['max_drawdown'], 1)}%。"
    )
    used = {u["feature"] for u in leave["other_years"]["used"]}
    assert {u["feature"] for u in back["other_years"]["used"]} == {"flight5"}
    lit = tabs["first_to_two"]
    fall_text = (
        "账本月末才读一次，五次里有三次是过了低点才砍。六个特征里第一个亮的，有三次比 VIX 曲线早，早 2、1、4 个交易日；2018 年四季度同一天；2020 年晚一天。"
        f"但代价是乱亮：至少一个特征到 2 的日子占全部的 {lit['share_of_days']:.0f}%，十一年里分成 {lit['separate_times']} 段，大跌只有五次。"
    )
    assert [v["month_end_cut"]["before_low"] for v in looks["falls"].values()] == [
        False,
        False,
        False,
        True,
        True,
    ]
    before_t, early = before_table(paths, looks["falls"])
    assert early == ["2011-08", "2018-02"], early
    before_text = (
        "趋势分动手之前，五次里只有两次（2011-08 和 2018-02）有特征到过 2（粗体）。另外三次，六个特征到那天都没有到 2。"
        "所以没有一个特征可以说“急跌之前它总会先动”。"
    )
    centres = [round(0.0025 + 0.005 * i, 4) for i in range(len(back["tops"]))]
    keep = [i for i, y in enumerate(back["tops"]) if y]
    data = {
        "group": GROUP,
        "name": NAME,
        "alone": looks["alone"],
        "t4": t4,
        "around": around,
        "episode": episodes(paths, looks, lit, made),
        "leave": dots(leave, [-0.16, 0.16]),
        "return": dots(back, [-0.12, 0.12]),
        "gate": dots(gate, [-0.32, 0.32]),
        "hist": {
            "x": centres[keep[0] : keep[-1] + 1],
            "y": back["tops"][keep[0] : keep[-1] + 1],
            "ours": flight["mean"],
            "line": back["lines"]["97.5"],
        },
        "dates": [f"{x:%Y-%m-%d}" for x in f.index],
        "cash": [int(round(1e8 * x)) for x in f["cash"]],
        "ret": {
            k: [
                int(round(1e7 * x)) for x in f[f"{k}|trend" if f"{k}|trend" in f else k]
            ]
            for k in BOOK
        },
        "k": {
            k: books["samples"]["all"]["curves"][
                f"{k}|trend" if f"{k}|trend" in f else k
            ]["vol10"]["k"]
            for k in BOOK
        },
        "book": BOOK,
        "spans": [[v["high"], v["low"]["date"]] for v in looks["falls"].values()],
        "size": size,
    }
    cn = looks["alone"]
    fill = {
        "MADE": made,
        "DRAWN": f"{date.today():%Y-%m-%d}",
        "CONCL": "".join(f"<li>{x}</li>" for x in concl),
        "ORIGIN": origin,
        "FIRST": looks["window"][0],
        "LAST": looks["window"][1],
        "N": f"{looks['sessions']:,}",
        "FALLN": f"{leave['cases']:,}",
        "SPYN": spyf["cases"],
        "SPYF": spyf["falls"],
        "OUTN": f"{back['cases']:,}",
        "WORLDS": f"{back['worlds']:,}",
        "FEATS": features_table(tabs["examples"]),
        "EXAMPLE": example_table(tabs["one_case"], leave),
        "S_ALL": s(cn["stocks"]["sell5"]["all"][2]),
        "S_FALL": s(cn["stocks"]["sell5"]["fall"][2]),
        "S_OWN": s(cn["stocks"]["sell5"]["with_own_5_day_return"]),
        "G_OWN": s(cn["gold"]["sell5"]["with_own_5_day_return"]),
        "AROUND": around["falls"],
        "AROUNDT": around_t,
        "SPYT": spy_t,
        "BEFORE": n(ahead),
        "SPY0": s(around["spy"][zero], 1, "%"),
        "SPY5": s(around["spy"][zero + 5], 1, "%"),
        "FALLS": falls,
        "FALLTEXT": fall_text,
        "T_BEFORE": before_t,
        "BEFORETEXT": before_text,
        "T_LEAVE": look_table(leave, ["stocks", "treasuries", "gold", "oil"]),
        "L_BEST": f"平均相关 {s(leave['features']['sell5']['mean'])}",
        "L_LUCK": f"{100 * leave['luck']:.1f}%",
        "L_SEE": n(leave["would_see"]),
        "T_RETURN": look_table(back, ["stocks", "treasuries", "gold", "oil"]),
        "T_LUCK": luck_t,
        "R_LUCK": f"{100 * back['luck']:.2f}%",
        "COPYLEFT": s(copy["return"]["corr"]["flow_left"]),
        "RAREA": f"换成钱很小：读数偏高的一半空仓日，之后十天平均 {s(back['sides']['good']['mean_pct'], 2)}%，偏低的一半 {s(back['sides']['bad']['mean_pct'], 2)}%，差 {n(back['sides']['good']['mean_pct'] - back['sides']['bad']['mean_pct'])} 个百分点，还在错位的范围里（±{n(back['sides_band']['gap']['mean_pct'][1])}）。",
        "T_SIDES": sides_table(looks),
        "L_USED": len(used),
        "T_GATE": look_table(gate, ["credit"]),
        "G_N": gate["cases"],
        "G_F": gate["by_group"]["credit"]["falls"]["credit"],
        "G_BEST": f"相关 {s(gate['features']['sell5']['mean'])}",
        "G_LUCK": f"{100 * gate['luck']:.0f}%",
        "G_LEFT": s(copy["gate"]["corr"]["flow_left"]),
        "A_TRUE": alarms["true"],
        "A_BASE": f"{100 * alarms['true'] / alarms['alarms']:.0f}%",
        "A_EXITS": line["exits"],
        "T_ALARMS": alarms_table(alarms),
        "A_LUCKMEAN": n(alarms["best_of_six"]["mean_by_luck"], 1),
        "A_PAID": paid,
        "A_FREC": n(alarms["recorded_F_same_exits"]),
        "A_FOURS": n(line["F"]),
        "ROWS": rows_t,
        "T_BOOKS": books_table(books),
        "RAW": raw_line,
        "K": n(trend["vol10"]["k"], 1),
        "KGROSS": n(trend["vol10"]["k"] * books["gross"]["trend"], 1),
        "T_FIVE": five_table(f, books, looks["falls"]),
        "T_DIFF": diff_table(books),
        "T_WHERE": where,
        "INN": got["days"],
        "OUTDAYS": f"{len(f) - got['days']:,}",
        "E_IN": n(got["every_fall"][0], 1),
        "E_OUT": n(-got["every_fall"][1], 1),
        "STOPN": stop["cases"],
        "STOPB": f"{100 * stop['lost_share']:.0f}%",
        "T_STOP": stop_t,
        "STOPOWN": f"{100 * stop['sets']['own']['year_left_out']:.0f}%",
        "STOPFLOW": f"{100 * stop['sets']['flow']['year_left_out']:.0f}%",
        "STOPBOTH": f"{100 * stop['sets']['both']['year_left_out']:.0f}%",
        "BAR_L": n(bar["loss"], 1),
        "BAR_G": n(bar["gain"], 1),
        "BAR_X": n(bar["right_to_wrong"], 1),
        "BAR_X0": n(calm["right_to_wrong"], 1),
        **{
            f"BAR{a[-2:]}": small(bar["areas"][a]["pays"])
            for a in ("0.56", "0.65", "0.70")
        },
        "BAR70_0": n(calm["areas"]["0.70"]["pays"]),
        "BARALL": n(bar["areas"]["1.00"]["pays"], 1),
        "FALLS93": many["falls"],
        "LATER": later["falls"],
        "SEEN93": f"{100 * many['area_seen']:.0f}%",
        "T_SIZE": size_t,
        "RV_LEFT": s(size["rvjump"]["size_left"]["corr"], 3),
        "SIZEW": tabs["size_or_sign"]["worlds"],
        "OWN63": n(tabs["size_or_sign"]["own_63_day_volatility_with_size"]),
        "WHY": "".join(f"<li>{x}</li>" for x in why),
        "T_SCOPE": scope_table(looks),
        "T_NEXT": next_t,
        "SEEN": "".join(f"<li>{x}</li>" for x in seen),
        "LOGN": len(log),
        "LOGS": logs,
    }
    assert both[0][0] < 0.01
    html = (HERE / "page_template.html").read_text()
    for k, v in fill.items():
        assert f"[[{k}]]" in html, k
        html = html.replace(f"[[{k}]]", str(v))
    left = re.findall(r"\[\[[A-Z_0-9]+\]\]", html)
    if left:
        raise SystemExit(f"not filled: {left}")
    for word in ("图", "表"):  # numbered in page order, none missing or twice
        got_n = [int(x) for x in re.findall(rf'<p class="cap">{word} (\d+)', html)]
        if got_n != list(range(1, len(got_n) + 1)):
            raise SystemExit(f"{word}: {got_n}")
        used_n = {int(x) for x in re.findall(rf"{word} (\d+)", html)}
        if max(used_n) > len(got_n):
            raise SystemExit(f"{word} {max(used_n)} is named but not on the page")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html = html.replace("/*DATA*/null", text.replace("</", "<\\/"))
    html = html.replace("/*PLOTLY*/", get_plotlyjs())
    path = HERE / "flow.html"
    path.write_text("\n".join(x.rstrip() for x in html.splitlines()) + "\n")
    print(path.name, f"{path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
