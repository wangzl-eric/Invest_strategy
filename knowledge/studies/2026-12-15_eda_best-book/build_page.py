# 2026-12-15: created by researcher base-book-components (lead goal G137).
"""The page for the owner, ``2026-12-15_IDEA-095_多放股票急跌止损_数据探索.html``: Chinese, every chart and table numbered, every number read from results/.

    PYTHONPATH=. python <this folder>/build_page.py      # after race.py, books.py, reads.py, eda run and checks.py

Refuses to build when a verdict written in the text no longer holds. Training years only.
"""

from __future__ import annotations

import importlib.util
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from plotly.offline import get_plotlyjs

HERE = Path(__file__).resolve().parent
OUT, TD = HERE / "results", 252
spec = importlib.util.spec_from_file_location("g136_page", HERE.parent / "2026-12-15_flow_features_exploration" / "build_page.py")  # fmt: skip
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
table, s, n = old.table, old.s, old.n

GROUP = {"stocks": "股票（ES）", "treasuries": "国债（ZN）", "gold": "黄金（GC）", "oil": "原油（CL）"}
MODEL = {
    "std63": "63 天标准差（原来账本用的）",
    "ewma20": "越近越重，半衰期 20 天",
    "closes": "收盘价，5、21、63 天",
    "table": "只用期货表",
    "both": "收盘价 + 期货表",
}
SAYS = {"yes": "有用", "in part": "部分有用", "no": "没用"}
CLASS = {
    "equity": ("股票", "#2a78d6"),
    "rates": ("国债", "#9aa4af"),
    "inflation": ("通胀债", "#8a63d2"),
    "credit": ("信用债", "#1baf7a"),
    "commodity": ("商品", "#eda100"),
    "cash and costs": ("现金和成本", "#bbb"),
}
BOOK = {
    "candidate": "候选（样本内）",
    "candidate_out_of_year": "候选（盖住一年重挑）",
    "recorded": "原来的账本",
    "60/40": "60/40（SPY 60 / IEF 40）",
    "SPY": "SPY 买入持有",
}
PERIOD = {
    "2008-09 to 2008-11": "2008 年 9 到 11 月",
    "2011-08": "2011 年 8 月",
    "2015-08": "2015 年 8 月",
    "2018 Q4": "2018 四季度",
    "2020-03": "2020 年 3 月",
}
STATE = {
    "equity_bear": "股票熊市（SPY 低于高点 20%）",
    "bear_rebound": "熊市里的急反弹",
    "qe_expanding": "央行在扩表",
    "low_vol": "平静（VIX 低于 15）",
    "high_vol": "动荡（VIX 高于 25）",
    "stock_bond_corr_positive": "股债一起跌一起涨",
}
MAIN = ["0|fixed|rest|off", "10|fixed|rest|off", "20|fixed|rest|off", "40|fixed|rest|off"]  # fmt: skip


def pc(x: float, d: int = 1, sign: bool = False) -> str:
    return (s if sign else n)(100 * x, d) + "%"


def rng(v: list, d: int = 2, k: float = 1.0) -> str:
    """A change with its 95% range."""
    return f'{s(k * v[0], d)} <span class="ci">（{s(k * v[1], d)} 到 {s(k * v[2], d)}）</span>'


def numbers_row(label: str, x: dict, at10: dict | None = None) -> list[str]:
    row = [label, n(x["sharpe"]), pc(x["excess"]), pc(x["vol"]), pc(x["max_dd"]), n(x["calmar"]), pc(x["worst_month"]), n(x["beta"])]  # fmt: skip
    return row + [pc(at10["max_dd"])] if at10 else row


# ------------------------------------------------------------------------------------------------ log in Chinese
SIZING = {"fixed": "固定仓位", "stocks": "股票部分按波动", "book": "全书按波动"}
TREND = {"rest": "趋势分只管其余", "all": "趋势分全管", "none": "不用趋势分"}
KIND = {
    "race": "波动预报",
    "book": "账本",
    "sized": "按预报调仓位",
    "candidate:": "候选，真实仓位",
    "step:": "从原来的账本到候选",
    "SPY": "SPY 一只的对照",
    "stock": "股票部分按状态",
    "ES": "标普期货夜和白天",
    "USO": "原油急跌急涨之后",
}


def zh_run(run: str) -> tuple[str, str]:
    kind, rest = run.split(" ", 1)
    if kind == "book":
        size, sizing, trend, line = rest.split("|")
        rest = f"股票 {size}% · {SIZING[sizing]} · {TREND[trend]} · VIX 线{'开' if line == 'on' else '关'}"
    elif kind == "sized" and "|" in rest:
        what, pace, model = rest.split("|")
        rest = f"{SIZING[what]} · {'每月' if pace == 'month' else '每周'} · {MODEL[model]}"
    elif kind == "race":
        parts = rest.split()
        rest = " · ".join([GROUP.get(parts[0], parts[0]), f"{parts[1]} 天" if len(parts) > 1 and parts[1].isdigit() else "", *parts[2:]])  # fmt: skip
    return KIND[kind], rest


def zh_number(x) -> str:
    names = {
        "sharpe": "夏普",
        "max_dd": "最深跌",
        "calmar": "卡玛",
        "worst_month": "最差一月",
        "vol": "波动",
        "r2": "R²",
        "qlike": "误差",
        "twice": "来了两倍以上",
        "night": "夜里",
        "day": "白天",
    }
    if isinstance(x, dict):
        return "，".join(f"{names.get(k, k)} {zh_number(v)}" for k, v in x.items())
    if isinstance(x, list):
        return " → ".join(zh_number(v) for v in x)
    return f"{x:.3f}".replace("-", "−") if isinstance(x, float) else str(x)


# ------------------------------------------------------------------------------------------------ tables
def head_table(cand: dict) -> str:
    rows = [numbers_row(BOOK[c], cand["numbers"][c]["raw"], cand["numbers"][c]["vol10"]) for c in BOOK]  # fmt: skip
    return table(
        ["账本", "夏普", "每年比现金多", "波动", "最深跌", "卡玛", "最差一月", "贝塔", "同样 10% 波动时，最深跌"],
        rows,
        lambda r: "main" if r[0].startswith("候选") else "",
    )


def example_table(p: dict) -> str:
    x = p["p4_events"][2]["at_high_21"]
    assert p["p4_events"][2]["high"] == "2018-01-26"
    rows = []
    for m in ("std63", "closes", "both"):
        v = (x["came"] / x[m]) ** 2
        rows.append([MODEL[m], pc(x[m] / 100), pc(x["came"] / 100), f"{n(x['came'] / x[m], 1)} 倍", n(v - np.log(v) - 1)])  # fmt: skip
    return table(["预报", "猜的波动", "真来的波动", "真来的是猜的几倍", "误差（越小越好）"], rows)


def params_table(grid: dict, cand: dict) -> str:
    left = Counter(r["picked"] for r in grid["years_left_out"])

    def stay(i: int, v: str) -> int:
        """In how many rounds the pick had ``v`` at switch ``i``."""
        return sum(c for k, c in left.items() if k.split("|")[i] == v)

    ks = [v for k, v in cand["k"].items() if k.startswith("without")]
    assert (stay(0, "10"), stay(1, "fixed"), stay(2, "all"), stay(3, "on")) == (16, 15, 9, 16)  # fmt: skip
    rows = [
        ["18 只 ETF、五类、63 天和 252 天、趋势分的快慢档", "原来账本的登记（2026-11-04），不动", "看过，那次回测读的就是这些年"],
        ["一只最多 25%、合计 1.5 倍、股票最多 40% 风险、低 10% 减半、低 20% 清仓", "工厂配置，主人定的", "没有拟合"],
        ["目标波动 10%", "工厂配置，主人定的", "没有拟合"],
        ["股票 10%", "<b>拟合</b>：从 10、20、40% 里按规则挑", "盖住一年重挑，16 次里 16 次还是它"],
        ["不按波动调仓位", "方案的默认值，没有被推翻", "16 次里 15 次"],
        ["趋势分也管股票", "<b>拟合</b>：全部年份、去掉两次危机以后都更好", "16 次里只有 9 次；另外 7 次说“只管其余”。这一条最不稳"],
        [
            "VIX 线：1.10、10 天、20 天",
            "开或关是<b>拟合</b>；线本身来自同一段年份的旧研究（2026-10-18 和 PR 310）",
            "16 次里 16 次开。但盖住哪一年，线都已经见过它，<b>所以它的数字始终是样本内的</b>",
        ],
        [
            f"放大 {n(cand['k']['and half at -10%, out at -20%'])} 倍",
            "<b>拟合</b>：一个数，让训练期波动是 10%",
            f"盖住一年时在 {n(min(ks))} 到 {n(max(ks))} 之间",
        ],
    ]
    return table(["数字", "从哪里来", "换一段年份还站得住吗"], rows)


def two_rulers(cand: dict) -> str:
    rows = []
    for c in BOOK:
        a, b = cand["numbers"][c]["vol10"], cand["numbers"][c]["dd10"]
        rows.append([BOOK[c], n(a["sharpe"]), pc(a["excess"]), pc(a["max_dd"]), n(a["calmar"]), pc(a["worst_month"]), pc(b["excess"]), pc(b["vol"]), f"{n(b['k'], 2)} 倍"])  # fmt: skip
    return table(
        [
            "账本",
            "夏普",
            "10% 波动：每年比现金多",
            "最深跌",
            "卡玛",
            "最差一月",
            "最深跌 10%（DX107）：每年比现金多",
            "这时的波动",
            "真实仓位要乘",
        ],
        rows,
        lambda r: "main" if r[0].startswith("候选") else "",
    )


def period_table(books: dict, numbers: dict, names: dict) -> str:
    rows = []
    for c, label in names.items():
        p = books[c]["periods"]
        rows.append([label, s(100 * numbers[c]["vol10"]["max_dd"], 1), *[s(100 * p[k], 1) for k in PERIOD]])  # fmt: skip
    return table(["账本", "最深跌", *PERIOD.values()], rows, lambda r: "main" if r[0].startswith("候选") else "")  # fmt: skip


def ladder_table(cand: dict) -> str:
    label = {
        "no limit": "没有上限",
        "stocks at most 40% of the risk": "股票最多 40% 风险",
        "and 25% per ETF": "再加：一只最多 25%",
        "and 1.5 times the capital": "再加：合计最多 1.5 倍",
        "and half at -10%, out at -20%": "再加：低 10% 减半、低 20% 清仓 = 候选",
        "20% without the 40% rule": "对照：股票 20%，不管 40% 那条",
        "40% without the 40% rule": "对照：股票 40%，不管 40% 那条",
        "cost x2": "候选，成本 2 倍",
        "cost x3": "候选，成本 3 倍",
    }
    rows = []
    for k, v in label.items():
        x, b = cand["numbers"][k]["raw"], cand["books"][k]
        rows.append([v, n(x["sharpe"]), pc(x["excess"]), pc(x["vol"]), pc(x["max_dd"]), n(x["calmar"]), pc(x["worst_month"]), f"{100 * b['gross_mean']:.0f}%", n(b["turnover"], 1)])  # fmt: skip
    return table(["", "夏普", "每年比现金多", "波动", "最深跌", "卡玛", "最差一月", "平均占本金", "换手（倍/年）"], rows, lambda r: "main" if "= 候选" in r[0] else "")  # fmt: skip


def steps_table(st: dict) -> str:
    label = {
        "recorded": "原来的账本（上限在趋势分之前量）",
        "recorded, capital used": "1. 上限改到趋势分之后量",
        "and the VIX line": "2. 再加 VIX 线",
        "candidate": "3. 再把股票加到 10% = 候选",
        "and 10% in stocks, no line": "（候选，但不要 VIX 线）",
    }
    rows = []
    for k, v in label.items():
        x, z = st["rows"][k], st["rows"][k]["raw"]
        rows.append([v, n(z["sharpe"]), pc(z["excess"]), pc(z["vol"]), pc(z["max_dd"]), n(z["calmar"]), pc(z["worst_month"]), f"{100 * x['gross']:.0f}%", f"{100 * x['stocks']:.0f}%", pc(x["vol10"]["max_dd"])])  # fmt: skip
    return table(["", "夏普", "每年比现金多", "波动", "最深跌", "卡玛", "最差一月", "平均占本金", "其中股票", "同样 10% 波动时，最深跌"], rows, lambda r: "main" if "= 候选" in r[0] else "")  # fmt: skip


def worst_table(ep: dict) -> str:
    rows = []
    for e in ep["worst"]:
        who = "，".join(f"{CLASS[k][0]} {s(v, 1)}" for k, v in sorted(e["by_sleeve"].items(), key=lambda kv: kv[1]))  # fmt: skip
        names = "，".join(f"{k} {s(v, 1)}" for k, v in e["largest_losses"].items())
        rows.append([f"{e['peak']} 到 {e['trough']}", f"{s(e['depth'], 1)}%，{e['sessions']} 个交易日", who, names, f"{100 * e['gross'][0]:.0f}% → {100 * e['gross'][1]:.0f}%", f"{100 * e['stocks'][0]:.0f}% → {100 * e['stocks'][1]:.0f}%", f"SPY {s(100 * e['spy'], 1)}%，IEF {s(100 * e['ief'], 1)}%", e["regained"]])  # fmt: skip
    return table(
        ["从高点到低点", "最深跌", "亏在哪一类（% 本金）", "亏得最多的三只", "总仓位", "股票仓位", "同一段的市场", "哪天回到高点"],
        rows,
    )


def sizes_table(grid: dict) -> str:
    names = {"recorded": "原来的账本（股票 5%）", **{c: f"股票 {c.split('|')[0]}%" for c in MAIN}, "60/40": BOOK["60/40"], "SPY": BOOK["SPY"]}  # fmt: skip
    rows = []
    for c, label in names.items():
        x, b = grid["numbers"][c], grid["books"][c]
        r = grid["risk"].get(c.split("|")[0], {}).get("after_score", {})
        share = f"{100 * r['stock_share']:.0f}%" if r and c in MAIN else "—"
        twin = f"{pc(b['twin']['excess'])} / {pc(b['twin']['max_dd'])}" if c in MAIN[1:] else "—"  # fmt: skip
        h = grid["halves"]
        rows.append([label, n(x["vol10"]["sharpe"]), f"{n(h['2005-2010'][c]['sharpe'])} / {n(h['2011-2021'][c]['sharpe'])}", pc(x["vol10"]["excess"]), pc(x["vol10"]["max_dd"]), n(x["vol10"]["calmar"]), pc(x["vol10"]["worst_month"]), pc(x["dd10"]["excess"]), share, n(b["beta"]), twin])  # fmt: skip
    return table(["账本", "夏普", "2005–10 / 2011–21", "每年比现金多", "最深跌", "卡玛", "最差一月", "最深跌 10% 时，每年比现金多", "股票占风险", "贝塔", "同贝塔的 SPY + 现金：每年多 / 最深跌"], rows)  # fmt: skip


def shape_table(p: dict) -> str:
    rows = []
    for k, label in (
        ("ES", "标普 ES"),
        ("ZN", "十年国债 ZN"),
        ("GC", "黄金 GC"),
        ("CL", "原油 CL"),
    ):
        x = p["p1"][k]
        rows.append([label, pc(x["median"] / 100), pc(x["p99"] / 100), f"{pc(x['largest'] / 100)}（{x['largest_on']}）", f"{100 * x['overnight_share']:.0f}%", pc(x["missing"])])  # fmt: skip
    return table(["期货", "平常一天（中位数）", "最动荡的 1% 的日子超过", "最大的一天", "夜里占多少", "缺几行"], rows)


def race_table(race: dict) -> str:
    rows = []
    for m, label in MODEL.items():
        row = [label]
        for h in (5, 10, 21):
            x = race["scores"][f"stocks|{h}"]["all"][m]
            row += [f"{n(x['in']['r2'])} / <b>{n(x['out']['r2'])}</b>", f"{n(x['in']['qlike'], 3)} / <b>{n(x['out']['qlike'], 3)}</b>"]  # fmt: skip
        rows.append(row)
    head = ["预报（斜线左边样本内，右边盖住的那一年）"]
    for h in (5, 10, 21):
        head += [f"{h} 天：R²", f"{h} 天：误差"]
    return table(head, rows)


def gains_table(race: dict) -> str:
    rows = []
    for g, label in GROUP.items():
        for h in (5, 10, 21):
            x, y = (race["gains"][f"{g}|{h}"][k] for k in ("both - closes", "both - std63"))  # fmt: skip
            rows.append([f"{label}，{h} 天", s(100 * x["lower_by"], 1) + "%", n(x["t"], 1), f"{x['years_won']}/11", s(100 * x["lower_by_no_2020"], 1) + "%", SAYS[x["verdict"]], s(100 * y["lower_by"], 1) + "%"])  # fmt: skip
    return table(["", "误差少多少（对收盘价）", "t 值（≥1.645 才算）", "赢了几年（≥7 才算）", "去掉 2020 年", "判定（三条全过 = 有用）", "对原来的 63 天标准差"], rows, lambda r: "main" if r[0] == f"{GROUP['stocks']}，21 天" else "")  # fmt: skip


def vix_table(race: dict) -> str:
    rows = []
    for h in (5, 10, 21):
        v, f = race["vix"][str(h)], race["faster"][f"stocks|{h}"]
        a, b = v["vix_on_top"], v["table_on_top"]
        rows.append([f"{h} 天", f"{s(100 * a['lower_by'], 1)}%（t {n(a['t'], 1)}）", f"{s(100 * b['lower_by'], 1)}%（t {n(b['t'], 1)}）", f"{s(100 * f['as_used']['lower_by'], 1)}%（t {n(f['as_used']['t'], 1)}）", f"{s(100 * f['fresher']['lower_by'], 1)}%（t {n(f['fresher']['t'], 1)}）"])  # fmt: skip
    return table(
        [
            "往后看",
            "SPY：收盘价之上加 VIX，误差少",
            "SPY：再加期货表，误差又少",
            "股票五只：现在的时差，误差少",
            "股票五只：早一天拿到，误差少",
        ],
        rows,
    )


def falls_table(p: dict) -> str:
    rows = []
    for e in p["p4_events"]:
        row = [f"{e['fall']}（高点 {e['high']}）"]
        for t in ("at_high_5", "day_5_5", "day_10_5"):
            x = e[t]
            row += [f"<b>{n(x['came'], 0)}</b>", f"{n(x['std63'], 0)} / {n(x['closes'], 0)} / {n(x['both'], 0)}"]  # fmt: skip
        rows.append(row)
    three = "63 天 / 收盘价 / 加期货表"
    return table(["急跌", "高点那天：真来", three, "5 天后：真来", three, "10 天后：真来", three], rows)


def sized_table(z: dict) -> str:
    rows = []

    def add(label, c):
        x, m = z["numbers"][c]["vol10"], z["no_2020"][c]
        b = z["books"].get(c, {})
        rows.append([label, n(x["sharpe"]), pc(x["max_dd"]), n(x["calmar"]), pc(x["worst_month"]), n(b["turnover"], 1) if b else "—", n(m["sharpe"]), pc(m["max_dd"])])  # fmt: skip

    add("<b>固定仓位</b>", "fixed")
    for what in ("stocks", "book"):
        for pace in ("month", "week"):
            for m in MODEL:
                add(f"{SIZING[what]}，{'每月' if pace == 'month' else '每周'}：{MODEL[m]}", f"{what}|{pace}|{m}")  # fmt: skip
    add(BOOK["60/40"], "60/40")
    return table(["做法", "夏普", "最深跌", "卡玛", "最差一月", "换手（倍/年）", "去掉 2020：夏普", "去掉 2020：最深跌"], rows, lambda r: "main" if "固定仓位" in r[0] else "")  # fmt: skip


def state_table(z: dict) -> str:
    rows = []
    for span in ("2005-2010", "2011-2021", "2005-2021"):
        v = z["by_state"][span]
        rows.append([span.replace("-", " 到 ") + " 年", *[f"{n(v[g]['sharpe'])}（每年 {s(100 * v[g]['mean'], 1)}%，{v[g]['days']:,} 天）" for g in ("quiet", "middle", "loud", "all")]])  # fmt: skip
    return table(["股票部分比现金多赚，夏普", "平静的月份之后", "中等", "动荡的月份之后", "全部"], rows)


def worth_table(w: dict) -> str:
    label = {
        "size: 20 for 10": "股票 20% 换掉 10%",
        "size: 40 for 10": "股票 40% 换掉 10%",
        "sizing: stocks for fixed": "股票部分按波动调",
        "sizing: book for fixed": "全书按波动调",
        "trend: all for rest": "趋势分也管股票",
        "trend: none for rest": "趋势分全部拿掉",
        "line: on for off": "打开 VIX 线",
    }
    rows = []
    for k, v in label.items():
        x = w[k]
        rows.append([v, x["pairs"], rng(x["sharpe"]), rng(x["max_dd"], 1, 100), rng(x["calmar"]), rng(x["worst_month"], 1, 100), f"{100 * x['sharpe'][3]:.0f}%"])  # fmt: skip
    return table(["换什么", "几对", "夏普", "最深跌浅了几个点", "卡玛", "最差一月好几个点", "夏普更高的对子"], rows)


def states_table(p: dict) -> str:
    rows = []
    for k, label in STATE.items():
        x = p["candidate_by_state"][k]
        two = lambda c: f"{s(100 * x[c][0], 1)} / {s(100 * x[c][1], 1)}"  # noqa: E731
        rows.append([label, f"{x['days']:,}（{100 * x['share']:.0f}%）", two("candidate"), two("candidate_out_of_year"), two("recorded"), two("60/40")])  # fmt: skip
    return table(["状态", "天数", "候选：在里面 / 其余", "候选（重挑）：在里面 / 其余", "原来的账本", "60/40"], rows)


def odds_table(h: dict) -> str:
    c = h["candidate_out_of_year"]
    rows = []
    pick = ["beats_6040", "documented|1", "documented|14", "documented|29", "novel|1", "novel|14"]  # fmt: skip
    f = lambda x: "不到 1%" if x < 0.01 else f"{100 * x:.0f}%"  # noqa: E731
    for t in ("0.0", "0.4", "0.6", "0.8", "1.0", "1.2"):
        rows.append([f"真实夏普 {t}", *[f(c["by_true_sharpe"][t][k]) for k in pick]])
    rows.append([f"<b>按我们的把握平均</b>（{n(c['assumed']['mean'])} ± {n(c['assumed']['sd'])}）", *[f"<b>{f(c['averaged'][k])}</b>" for k in pick]])  # fmt: skip
    bar = lambda k: f"要测到 {n(c['bars'][k])}"  # noqa: E731
    return table(["", "胜过 60/40", f"过关，算 1 次试验（{bar('documented|1')}）", f"过关，算 14 次（{bar('documented|14')}）", f"过关，算 29 次（{bar('documented|29')}）", f"按“新想法”的线，1 次（{bar('novel|1')}）", f"按“新想法”的线，14 次（{bar('novel|14')}）"], rows, lambda r: "main" if "平均" in r[0] else "")  # fmt: skip


def scope_table(grid: dict, reads: dict) -> str:
    g = grid["numbers"]
    spy = reads["sizing"]["spy_sleeve"]
    rows = [
        ("股票 10%，五只，趋势分只管其余", g["10|fixed|rest|off"]["vol10"]),
        ("股票 20%", g["20|fixed|rest|off"]["vol10"]),
        ("股票 40%", g["40|fixed|rest|off"]["vol10"]),
        ("股票 0%", g["0|fixed|rest|off"]["vol10"]),
        ("股票 10%，只用 SPY（事后聪明）", spy["10"]),
        ("股票 20%，只用 SPY（事后聪明）", spy["20"]),
        ("股票 10%，趋势分也管股票", g["10|fixed|all|off"]["vol10"]),
        ("股票 10%，趋势分也管股票，VIX 线开（挑中的）", g["10|fixed|all|on"]["vol10"]),
        ("股票 10%，按自己的波动调", g["10|stocks|rest|off"]["vol10"]),
        ("原来的账本（股票 5%）", g["recorded"]["vol10"]),
    ]
    return table(["选择", "夏普", "最深跌", "卡玛", "最差一月"], [[k, n(x["sharpe"]), pc(x["max_dd"]), n(x["calmar"]), pc(x["worst_month"])] for k, x in rows], lambda r: "main" if "挑中" in r[0] else "")  # fmt: skip


def nights_table(e: dict) -> str:
    label = {"all days": "全部日子", "VIX under 15": "VIX 低于 15", "VIX 15 to 25": "VIX 15 到 25", "VIX over 25": "VIX 高于 25", "SPY over 20% down": "SPY 低于高点 20% 以上"}  # fmt: skip
    rows = []
    for k, v in label.items():
        x = e["cases"][k]
        if x["days"] < 63:  # under three months of days: no yearly number
            rows.append([v, f"{x['days']:,}", "天数太少", "天数太少", "—"])
            continue
        rows.append([v, f"{x['days']:,}", *[f"{s(100 * x[c]['mean'], 1)}%（t {n(x[c]['t'], 1)}）" for c in ("night", "day")], f"{n(100 * x['night']['vol'], 0)}% / {n(100 * x['day']['vol'], 0)}%"])  # fmt: skip
    return table(["前一天收盘已知的状态", "天数", "夜里（前一天收盘到开盘）", "白天（开盘到收盘）", "波动：夜里 / 白天"], rows)


def uso_table(u: dict) -> str:
    rows = []
    for x in u["rows"]:
        if x["years"] == "2007-2021" and x["side"] == "rise" and x["sessions"] != 10:
            continue
        if x["side"] == "rise" and x["years"] != "2007-2021":
            continue
        luck = "不到 1%" if x["shifted_worlds_as_far"] < 0.01 else f"{100 * x['shifted_worlds_as_far']:.0f}%"  # fmt: skip
        rows.append([f"急{'跌' if x['side'] == 'fall' else '涨'}，{x['sessions']} 天，{x['years'].replace('-', ' 到 ')}", f"{x['days']}（{x['separate']} 次）", s(100 * x["after"], 1) + "%", s(100 * x["any_day"], 1) + "%", s(100 * x["over_same_year"], 1) + "%", f"{100 * x['lost']:.0f}% / {100 * x['lost_any_day']:.0f}%", luck])  # fmt: skip
    return table(
        [
            "",
            "几天（分开几次）",
            "之后平均",
            "任意一天之后",
            "减去同一年的平均",
            "亏钱的比例：之后 / 任意一天",
            "日期随便错开，也会顺着走这么多的比例",
        ],
        rows,
    )


def random_falls(sharpe: float, vol: float, days: int, paths: int = 4000) -> np.ndarray:
    """The deepest fall of each made-up history: independent normal days at this Sharpe ratio and volatility."""
    rng, out = np.random.default_rng(137), []
    for _ in range(paths // 500):
        level = np.cumprod(1 + rng.normal(sharpe * vol / TD, vol / TD**0.5, (500, days)), axis=1)  # fmt: skip
        peak = np.maximum.accumulate(np.maximum(level, 1), axis=1)
        out.append((level / peak - 1).min(axis=1))
    return np.concatenate(out)


# ------------------------------------------------------------------------------------------------ the page
def main() -> None:
    race, grid, z, cand, reads, p, eda = (
        json.loads((OUT / f"{x}.json").read_text())
        if x != "eda_results"
        else json.loads((HERE / "eda_results.json").read_text())
        for x in (
            "race",
            "grid",
            "sized",
            "candidate",
            "reads",
            "panels",
            "eda_results",
        )
    )
    f, sizes, steps = (
        pd.read_csv(OUT / f"{x}.csv.gz", index_col="date", parse_dates=True)
        for x in ("candidate", "daily", "steps")
    )
    log = [json.loads(x) for x in (HERE / "sandbox_log.jsonl").read_text().splitlines()]
    if max(f.index.max(), sizes.index.max()) > pd.Timestamp("2021-12-31"):
        raise SystemExit("a row after the training period")
    num, at = cand["numbers"], cand["against"]["60/40"]
    c, o, rec, mix = (num[k] for k in ("candidate", "candidate_out_of_year", "recorded", "60/40"))  # fmt: skip
    gain = lambda g, h, k="both - closes": race["gains"][f"{g}|{h}"][k]  # noqa: E731
    st, hold = reads["steps"], reads["holdout"]
    simple = st["rows"]["and the VIX line"]["raw"]
    change = st["change"]
    last = change["candidate - and the VIX line"]["raw"]
    odds = hold["candidate_out_of_year"]["averaged"]
    sizing = reads["sizing"]
    state, spy1 = sizing["by_state"], sizing["spy_alone"]

    # the verdicts written in the text
    assert grid["picked"] == "10|fixed|all|on" == cand["picked"]
    main10 = [grid["numbers"][k]["vol10"] for k in MAIN]
    base10 = grid["numbers"]["recorded"]["vol10"]
    assert not any(x["sharpe"] > base10["sharpe"] and x["calmar"] > base10["calmar"] for x in main10)  # fmt: skip
    assert at["candidate"]["vol10"]["sharpe"][1] < 0 < at["candidate"]["vol10"]["sharpe"][2]  # fmt: skip
    assert at["candidate_out_of_year"]["vol10"]["sharpe"][1] < 0 < at["candidate_out_of_year"]["vol10"]["sharpe"][2]  # fmt: skip
    assert [gain("stocks", h)["verdict"] for h in (5, 10, 21)] == ["yes", "yes", "no"]
    fixed = z["numbers"]["fixed"]["vol10"]
    rows = {k: v["vol10"] for k, v in z["numbers"].items() if "|" in k}
    assert len(rows) == 20 and max(v["sharpe"] for v in rows.values()) < fixed["sharpe"]
    assert all(z["against_fixed"][k]["vol10"]["max_dd"][1] < 0 for k in rows)
    assert race["vix"]["5"]["table_on_top"]["verdict"] != "yes"
    for h in (
        5,
        10,
        21,
    ):  # the note under table 14: the loss is larger in the year left out
        assert all(x["out"]["qlike"] > x["in"]["qlike"] for x in race["scores"][f"stocks|{h}"]["all"].values())  # fmt: skip
    assert state["2011-2021"]["loud"]["sharpe"] > 1 > state["2011-2021"]["middle"]["sharpe"] > state["2011-2021"]["quiet"]["sharpe"]  # fmt: skip
    line = grid["worth"]["line: on for off"]
    assert line["sharpe"][1] > 0 and all(v["sharpe"][1] < 0 for k, v in grid["worth"].items() if not k.startswith("line"))  # fmt: skip
    assert (
        simple["sharpe"] > c["raw"]["sharpe"]
        and last["sharpe"][2] < 0 < last["max_dd"][2]
    )
    assert odds["documented|14"] < 0.10 and odds["novel|14"] < 0.10
    checks = {k["check"]: k for k in eda}

    best_dd = max(rows, key=lambda k: rows[k]["max_dd"])
    concl = [
        f"<b>你问的第一件事：“看用我们现在已有的结果怎么能够 build 一个最好的 strategy”。</b>按事先写好的规则，54 本账里挑出来的是：原来的账本，股票从平均 5% 加到 10%，趋势分管全部 18 只，加上 VIX 线，上限放在趋势分之后量。夏普 {n(c['raw']['sharpe'])}，每年比现金多 {pc(c['raw']['excess'])}，最深跌 {pc(-c['raw']['max_dd'])}；把挑选每次盖住一年重做，是 {n(o['raw']['sharpe'])} 和 {pc(-o['raw']['max_dd'])}；60/40 是 {n(mix['raw']['sharpe'])} 和 {pc(-mix['raw']['max_dd'])}。放到同样 10% 波动，最深跌 {pc(-c['vol10']['max_dd'])}（重挑 {pc(-o['vol10']['max_dd'])}）对 {pc(-mix['vol10']['max_dd'])}。重挑的夏普减去 60/40 的是 {s(at['candidate_out_of_year']['vol10']['sharpe'][0])}，95% 区间 {s(at['candidate_out_of_year']['vol10']['sharpe'][1])} 到 {s(at['candidate_out_of_year']['vol10']['sharpe'][2])}，分不出高低（表 1、表 5）。",
        f"<b>原来的账本缺的不是股票，是没把钱用上。</b>1.5 倍的上限是在趋势分砍仓之前量的，砍完平均只剩 {100 * st['rows']['recorded']['gross']:.0f}% 的钱在场，波动 {pc(rec['raw']['vol'])}。同样的上限改到砍完之后量，能用 {100 * st['rows']['recorded, capital used']['gross']:.0f}%，波动 {pc(st['rows']['recorded, capital used']['raw']['vol'])}，夏普不变，每年比现金多从 {pc(rec['raw']['excess'])} 变成 {pc(st['rows']['recorded, capital used']['raw']['excess'])}（表 9）。",
        f"<b>多拿股票没有帮上忙。</b>同样 10% 波动，股票 10%、20%、40% 的夏普是 {n(main10[1]['sharpe'])}、{n(main10[2]['sharpe'])}、{n(main10[3]['sharpe'])}，原来的账本 {n(base10['sharpe'])}；最深跌没有一档更浅（表 11）。看完结果再看一眼：不加股票、只用足上限加 VIX 线，夏普反而是 {n(simple['sharpe'])}，最深跌 {pc(-simple['max_dd'])}。它没有参加事先写好的挑选，所以不算候选。",
        f"<b>你问的第二件事：“这些信息不可能说一点儿用没有，对吧？这是 extra information”。对，它有用，用在“会动多大”，不在“往哪边动”。</b>股票未来 5 天的波动，加上期货表，误差比只用收盘价少 {n(100 * gain('stocks', 5)['lower_by'], 1)}%，十一年全部更好。可是到 21 天就没有了（{s(100 * gain('stocks', 21)['lower_by'], 1)}%），而我们每月才调一次仓；SPY 这边，VIX 已经知道的情况下，它只再加 {n(100 * race['vix']['5']['table_on_top']['lower_by'], 1)}%，分不清是不是运气（表 15、表 16）。",
        f"<b>按预报的波动调仓位，在这本账里没有用。</b>2011 到 2021 年试了 20 种，没有一种的夏普高过固定仓位（{n(fixed['sharpe'])}）。原因是那些年里，股票在动荡的月份之后赚得最多，调仓位正好在那时候少拿（图 7）。",
        f"<b>我的建议：不用 2022 到 2025 那一次，IDEA-095 关掉。</b>按现在的计数，候选过关的机会是 {100 * odds['novel|14']:.0f}% 到 {100 * odds['documented|14']:.0f}%，低于 10% 的线；45 个月也分不出它和 60/40（表 25）。“上限在趋势分之后量”留给底仓的下一版。",
    ]
    r, h = st["raw_line"]["candidate"], st["raw_line"]["recorded"]
    raw_line = (
        f"原始夏普对现金（DX93）：候选 {n(r['book']['sharpe'])}，年化 {pc(r['book']['ann_return'])}，最大回撤 {pc(r['book']['max_drawdown'])}；同样贝塔（{n(r['beta'])}）的 SPY 加现金 {n(r['same_beta_spy']['sharpe'])}、{pc(r['same_beta_spy']['ann_return'])}、{pc(r['same_beta_spy']['max_drawdown'])}。"
        f"原来的账本 {n(h['book']['sharpe'])}、{pc(h['book']['ann_return'])}、{pc(h['book']['max_drawdown'])}。"
    )
    made = max(x["time"] for x in log)[:10]
    origin = table(
        ["数字", "性质", "哪天跑的", "数据到"],
        [
            [
                "波动预报的比赛（图 5、图 6，表 14 到表 17）",
                "新的沙盒计算。方案先提交（<code>5942d9b0</code>，01:56），第一次计算在它之后",
                made,
                "2021-12-31",
            ],
            [
                "54 本账、20 种调法、候选（图 1 到图 4，表 1 到表 21）",
                "新的沙盒回测，在 G134 的比较台上，同一套规则和成本。不是试验，不进策略池",
                made,
                "2021-12-31",
            ],
            [
                "原来的账本 <code>rp_trend_book_v1</code>",
                f"已记录的运行 d8cba4eb。本页重算，和保存的曲线每天最多差 {grid['recorded_again']:.0e}",
                "2026-11-04",
                "本页只读到 2021-12-31",
            ],
            [
                "期货每日表（ES、ZN、GC、CL）",
                "已验证的数据，主人 2026-12-14 签收（WARN，12 个品种，DX139），从 2010-06 起",
                "2026-12-14",
                "本页只读到 2021-12-31",
            ],
            ["第三天止损、六个方向特征（表 22）", "昨天 G136 的沙盒结果，直接读", "2026-12-15", "2021-12-31"],
            [
                "IDEA-093、IDEA-094 的警报（表 22）",
                "两张卡片的保存结果，直接读",
                "2026-12-13、2026-12-14",
                "2021-12-31",
            ],
            ["随机数造的历史（表 5 下面那段）", "算术，不是市场数据，不是回测", "2026-12-15", "—"],
            ["2022 年以后的候选", "没有读，没有跑。第 9 节的机会是用训练期的月份算出来的", "—", "—"],
        ],
    )
    a_dd = cand["numbers"]["candidate"]["dd10"]
    luck, seven, calmer = (random_falls(0.6, v, len(f)) for v in (0.10, 0.07, 0.04))
    assert abs(calmer.mean() + 0.10) < 0.005 and (luck > -0.10).mean() < 0.005
    none_under = "没有一段" if luck.max() < -0.10 else f"只有 {(luck > -0.10).sum()} 段"
    spoken = (
        f"<b>两条回撤线都摆出来。</b>DX107 的线是最深跌 10%：候选的真实仓位已经跌过 {pc(-c['raw']['max_dd'])}，超了；压到 10% 以内，波动只能有 {pc(a_dd['vol'])}，每年比现金多 {pc(a_dd['excess'])}。"
        f"你口头说过“10% 波动，最大回撤 20% 到 25%，越低越好”（2026-12-14，<b>还没有书面确认</b>）：同样 10% 波动，候选是 {pc(-c['vol10']['max_dd'])}，盖住一年重挑是 {pc(-o['vol10']['max_dd'])}，60/40 是 {pc(-mix['vol10']['max_dd'])}。"
        "另外，现在的规则是“低 20% 清仓”，和“允许 20% 到 25%”不能同时成立。"
        f"</p><p><b>10% 波动和 10% 最深跌，不能两个都要。</b>用随机数造 {len(luck):,} 段 {len(f) / TD:.0f} 年的历史，夏普都是 0.6（候选的水平），没有一点市场数据。波动 10% 时，最深跌平均 {pc(-luck.mean(), 0)}，{none_under}在 10% 以内，{pc((luck > -0.25).mean(), 0)} 在 25% 以内。波动 7%（现在的上限只让候选走到这里），平均 {pc(-seven.mean(), 0)}，{pc((seven > -0.25).mean(), 0)} 在 25% 以内。平均要守住 10%，波动得降到 4% 左右，每年大约只比现金多 2.4%。真实市场的大跌会连着来，多半比这还深。"
    )
    periods = {k: cand["books"][k]["periods"]["2008-09 to 2008-11"] for k in ("candidate", "candidate_out_of_year")}  # fmt: skip
    y08 = next(x for x in grid["years_left_out"] if x["left_out"] == 2008)["picked"]
    assert y08 == "10|fixed|rest|on"
    gap_text = (
        f"<b>样本内和重挑差在哪：2008 年秋天。</b>盖住 2008 年再挑，选出来的是“趋势分只管其余、不管股票”，那三个月亏 {pc(-periods['candidate_out_of_year'])}；看过 2008 年的候选只亏 {pc(-periods['candidate'])}。"
        f"去掉 2008 年秋天和 2020 年，两种做法的平均名次几乎一样（{n(grid['positions']['neither']['trend']['all'], 1)} 对 {n(grid['positions']['neither']['trend']['rest'], 1)}）。所以“趋势分也管股票”这一条，主要是两次危机教出来的。"
    )
    by = pd.read_csv(OUT / "candidate_weights.csv.gz", index_col="date", parse_dates=True)  # fmt: skip
    total = cand["books"]["and half at -10%, out at -20%"]
    weights_t = table(
        ["平均占本金", *[CLASS[k][0] for k in by], "合计", "最多时", "超过本金的日子"],
        [
            [
                "候选",
                *[pc(cand["weights"][k]) for k in by],
                pc(total["gross_mean"]),
                pc(total["gross_max"]),
                f"{100 * total['over_capital']:.0f}%",
            ]
        ],
    )
    lad = {k: num[k]["raw"] for k in cand["books"] if k in num}
    no, per, cap, end = (lad[k] for k in ("no limit", "and 25% per ETF", "and 1.5 times the capital", "and half at -10%, out at -20%"))  # fmt: skip
    ladder_text = (
        f"<b>现在的上限让它到不了 10% 波动，停在 {pc(end['vol'])}。</b>最起作用的是“一只最多 25%”：它砍掉的是借钱拿 SHY 和 TIP 的部分，那部分本来就赚得少，所以夏普从 {n(no['sharpe'])} 到 {n(per['sharpe'])} 没有变差。"
        f"“低 10% 减半”这一条，每年付 {n(100 * (cap['excess'] - end['excess']), 1)} 个百分点，最深跌只省 {n(100 * (end['max_dd'] - cap['max_dd']), 1)} 个点。要更大的波动，只能改上限，那是主人的决定。"
    )
    one, two = change["recorded, capital used - recorded"], change["and the VIX line - recorded, capital used"]  # fmt: skip
    step_text = (
        f"第 1 步夏普几乎不动（{rng(one['raw']['sharpe'])}），只是把空着的钱用上。第 2 步夏普 {rng(two['raw']['sharpe'])}，但这条线是在同一段年份里找到的。"
        f"第 3 步，也就是多拿股票，夏普 {rng(last['sharpe'], 3)}，区间刚好在 0 以下：<b>在这些年里，加股票是把它变差了</b>；最深跌 {rng(last['max_dd'], 1, 100)} 个点，碰到 0。"
    )
    w = reads["episodes"]["worst"]
    assert [e["peak"][:4] for e in w] == ["2008", "2006", "2018"]
    worst_text = (
        f"<b>三段疼法不一样。</b>2008 年那次是慢磨：股票几乎已经放掉，亏的是白银、黄金和农产品从 3 月高点一起掉头，趋势分跟着追了好几个月。2006 年和 2018 年是仓位最大的时候被急跌打中：2018 年 1 月底总仓位 {100 * w[2]['gross'][0]:.0f}%，其中股票 {100 * w[2]['stocks'][0]:.0f}%，1 月 31 日那次调仓还加到 {100 * w[2]['stocks'][1]:.0f}%，第二天急跌就开始，{w[2]['sessions']} 个交易日亏掉 {n(-w[2]['depth'], 1)}%。"
        "每月末才调一次仓，趋势分来不及。三段的逐日图用统一的事件复盘模块画好了，单独给主管，没有放进这一页。"
    )
    share = [grid["risk"][k]["after_score"]["stock_share"] for k in ("10", "20", "40")]
    etf = sizing["stock_etfs"]
    size_text = (
        f"<b>为什么多拿没有用？</b>第一，股票动得比债大得多：放 10% 的钱，已经占了全书风险的 {100 * share[0]:.0f}%，20% 占 {100 * share[1]:.0f}%，40% 占 {100 * share[2]:.0f}%。10% 刚好各占一半，再加就是把分散丢掉。"
        f"第二，五只股票基金里，2011 到 2021 年只有 SPY 给得多（夏普 {n(etf['SPY']['2011-2021'])}），EEM {n(etf['EEM']['2011-2021'])}、EWJ {n(etf['EWJ']['2011-2021'])}、EFA {n(etf['EFA']['2011-2021'])}。只拿 SPY 会好看很多（10% 时夏普 {n(sizing['spy_sleeve']['10']['sharpe'])}），但现在挑它就是事后聪明。"
        f"和同样贝塔的 SPY 加现金比，10% 这一档每年多 {n(100 * (main10[1]['excess'] - grid['books'][MAIN[1]]['twin']['excess']), 1)} 个百分点，最深跌也更深（{pc(-main10[1]['max_dd'])} 对 {pc(-grid['books'][MAIN[1]]['twin']['max_dd'])}）。"
        f"原来的账本股票少，是因为每一类按风险分；真正空着的是现金。"
    )
    b5, b21, g21, o21 = gain("stocks", 5), gain("stocks", 21), gain("gold", 21), gain("oil", 21)  # fmt: skip
    reg = p["p4_regimes"]
    race_text = (
        f"<b>一两周有用，一个月没用。</b>股票 5 天、10 天，误差少 {n(100 * b5['lower_by'], 1)}% 和 {n(100 * gain('stocks', 10)['lower_by'], 1)}%，十一年全部更好。21 天是 {s(100 * b21['lower_by'], 1)}%，而对每月调一次的账本，算数的是 21 天。黄金和原油到 21 天还有用（少 {n(100 * g21['lower_by'], 1)}% 和 {n(100 * o21['lower_by'], 1)}%），可是商品在书里平均只有 {pc(cand['weights']['commodity'], 0)}。国债被 2020 年 3 月拖垮。"
        f"有用的地方集中在动荡的日子：VIX 高于 25 的 {reg['high_vol|5']['days']} 天里，5 天的误差少 {100 * reg['high_vol|5']['lower_by']:.0f}%；VIX 低于 15 时只少 {100 * reg['low_vol|5']['lower_by']:.0f}%。"
    )
    es, cl = p["p1"]["ES"], p["p1"]["CL"]
    shape_text = (
        f"<b>看什么：尾巴很长。</b>标普期货平常一天 {n(es['median'], 0)}%，最动荡的百分之一的日子超过 {n(es['p99'], 0)}%，2020 年 3 月 17 日是 {n(es['largest'], 0)}%；原油在 2020 年 4 月负油价那几天到过 {n(cl['largest'], 0)}%。所以预报都用对数，免得几天就定了整个方程。夜里动得也不少，黄金有一半在夜里，只看白天会漏掉。"
        f"加了期货表的预报，和 63 天标准差的相关是 {n(p['p8']['std63'])}，和只用收盘价的是 {n(p['p8']['closes'])}，和 VIX 是 {n(p['p8']['vix'])}：它不是全新的信息，是同一件事看得更快。"
    )
    assert es["largest_on"] == "2020-03-17" and cl["largest_on"].startswith("2020-04")
    v5 = race["vix"]["5"]
    vix_text = (
        f"<b>VIX 已经装着期货表知道的大部分。</b>两个预报的相关是 {n(p['p8']['vix'])}。在收盘价之上加 VIX，SPY 5 天的误差少 {n(100 * v5['vix_on_top']['lower_by'], 1)}%；VIX 有了再加期货表，只少 {n(100 * v5['table_on_top']['lower_by'], 1)}%，21 天反而变差。直觉：期权的价格就是一群人对未来波动的报价，他们早就在看盘中怎么动。"
        f"早一天拿到表（17:00 收完，第二天开盘前来得及）能多出四个百分点上下，21 天也从没用变成少 {n(100 * race['faster']['stocks|21']['fresher']['lower_by'], 1)}%，但 t 只有 {n(race['faster']['stocks|21']['fresher']['t'], 1)}。没有 VIX 的资产才值得用这张表：黄金和原油各有自己的波动指数（GVZ、OVX），数据湖里没有，没法比。"
    )
    e20 = p["p4_events"][4]
    fall_text = f"<b>跟得上，但追不到前面。</b>高点那天，三个预报说的是 {n(min(x['at_high_5'][m] for x in p['p4_events'] for m in ('std63', 'closes', 'both')), 0)}% 到 {n(max(x['at_high_5'][m] for x in p['p4_events'] for m in ('std63', 'closes', 'both')), 0)}%，真来的是 {n(min(x['at_high_5']['came'] for x in p['p4_events']), 0)}% 到 {n(max(x['at_high_5']['came'] for x in p['p4_events']), 0)}%。开始跌以后，加了期货表的升得更快：2020 年十天后它说 {n(e20['day_10_5']['both'], 0)}%，只用收盘价是 {n(e20['day_10_5']['closes'], 0)}%，真来的是 {n(e20['day_10_5']['came'], 0)}%。"
    papers = table(
        ["论文", "它说什么", "我们看到什么", "一致吗"],
        [
            [
                "Harvey 等（2018），读了 Exhibit 8",
                "标普期货 1988 到 2017 年，同样 10% 波动：固定仓位夏普 0.50；按收盘价的波动调 0.59（半衰期 20 天）；按 5 分钟数据调 0.62",
                f"SPY 一只，1993 到 2021 年：固定 {n(spy1['half-life 20, daily']['1993-2021'][0])}，每天调 {n(spy1['half-life 20, daily']['1993-2021'][1])}（不扣成本）。但 2011 到 2021 年是 {n(spy1['half-life 20, daily']['2011-2021'][0])} 和 {n(spy1['half-life 20, daily']['2011-2021'][1])}",
                "长样本一致；最近十一年没有",
            ],
            [
                "Bollerslev 等（2018），读了第 2732 页",
                "盘中数据的最好模型，比固定的风险估计每年值 0.48%，比只用日线的简单模型值 0.19%",
                f"股票 21 天：对 63 天标准差误差少 {n(100 * gain('stocks', 21, 'both - std63')['lower_by'], 1)}%，对收盘价模型 {s(100 * b21['lower_by'], 1)}%",
                "方向一致：大头来自“别用太慢的估计”，盘中数据只加一点",
            ],
            [
                "Andersen 等（2003）、Corsi（2009），只读摘要",
                "用盘中数据算出来的波动，预报得比日线好；近、中、远三段相加就够",
                f"5 天：R² 从 {n(race['scores']['stocks|5']['all']['closes']['out']['r2'])} 到 {n(race['scores']['stocks|5']['all']['both']['out']['r2'])}",
                "5 到 10 天一致，21 天不一致",
            ],
            [
                "Cederburg 等（2020），只读摘要",
                "103 种股票策略，按波动调仓位在样本外没有系统地更好",
                "20 种做法没有一种夏普更高",
                "一致",
            ],
        ],
    )
    lo, hi = p["sleeve_size"]["lowest"], p["sleeve_size"]["highest"]
    tc = z["table_against_closes"]["book|week|both - closes"]
    sized_text = (
        f"<b>没有一种的夏普高过固定仓位。</b>跌得最浅的是“{SIZING[best_dd.split('|')[0]]}、每周、只用期货表”，{pc(rows[best_dd]['max_dd'])} 对 {pc(fixed['max_dd'])}，换手从 {n(z['books']['fixed']['turnover'], 1)} 倍到 {n(z['books'][best_dd]['turnover'], 1)} 倍；但去掉 2020 年反而更深，差的区间是 {s(100 * z['against_fixed'][best_dd]['vol10']['max_dd'][1], 1)} 到 {s(100 * z['against_fixed'][best_dd]['vol10']['max_dd'][2], 1)} 个点，碰到 0。"
        f"期货表比收盘价多出来的（全书、每周）：夏普 {rng(tc['sharpe'])}，最深跌 {rng(tc['max_dd'], 1, 100)} 个点。所以按事先写好的规则，期货表不进候选；真要按波动调，用普通的收盘价就够了。"
    )
    assert best_dd == "book|week|table"
    q, l11 = state["2011-2021"]["quiet"], state["2011-2021"]["loud"]
    m1 = spy1["63 sessions, equal weights, daily"]
    state_text = (
        f"按波动调仓位，就是动荡之后少拿、平静之后多拿。2011 到 2021 年正好反过来：动荡的月份之后夏普 {n(l11['sharpe'])}，平静的月份之后只有 {n(q['sharpe'])}。央行接得快，跌完就反弹，少拿的人错过了。2005 到 2010 年动荡之后是 {n(state['2005-2010']['loud']['sharpe'])}，少拿才有一点道理。"
        f"做法本身没有写错：同样的规则放在 SPY 一只上，1993 到 2021 年夏普从 {n(m1['1993-2021'][0])} 到 {n(m1['1993-2021'][1])}，和论文一样；2011 到 2021 年从 {n(m1['2011-2021'][0])} 到 {n(m1['2011-2021'][1])}。"
    )
    wt = grid["worth"]["trend: all for rest"]
    worth_text = (
        f"<b>七个开关里，只有 VIX 线的夏普区间全部在 0 以上</b>（{rng(line['sharpe'])}），27 对里 27 对都更好。但它是在同一段年份里找到的，装在原来的账本上，2011 年以来每年多 1.3%，去掉 2020 年只剩 0.4%。"
        f"趋势分也管股票，最深跌浅 {n(100 * wt['max_dd'][0], 1)} 个点，区间碰到 0，大半来自 2008 和 2020 两次。"
    )
    out_t = table(
        ["没放进来的", "为什么", "数字"],
        [
            [
                "急跌第三天止损（G136）",
                "分不清哪次会继续跌",
                "随便拿一对，分对的机会 56%（用期货特征只有 37%），要 65% 到 70% 才值钱；每次都卖，每年少赚 2.2 个百分点（区间 1.0 到 3.7）",
            ],
            [
                "期货表的六个方向特征（G136）",
                "说不出往哪边动",
                "最强的也和运气分不开：离开 98.6%，回来 2.54%（线 2.5%），门控 27%；放进账本每年 −0.1 到 0.0",
            ],
            [
                "假警报模型（IDEA-094）",
                "没见过的年份等于抛硬币",
                "样本内 0.63，盖住一年 0.50；53 次警报只有 13 次是真的；赚的是亏的 0.45 倍，固定的 1.10 线是 1.60 倍",
            ],
            [
                "配对警报（IDEA-093）",
                "乱响",
                "到 2021 年响 28 次，3 次及时、1 次晚、24 次假；19 种改法里最好的，10.2% 的错位能做到（线 10%）",
            ],
            [
                "按波动调仓位",
                "在这本账里没有用",
                "20 种做法，夏普 "
                + n(min(v["sharpe"] for v in rows.values()))
                + " 到 "
                + n(max(v["sharpe"] for v in rows.values()))
                + f"，固定 {n(fixed['sharpe'])}",
            ],
            [
                "股票只拿 SPY",
                "事后聪明",
                f"10% 时夏普 {n(sizing['spy_sleeve']['10']['sharpe'])}，好看是因为已经知道这些年美国赢",
            ],
        ],
    )
    chain_t = chain_table(checks, race, grid, z, p)
    inside = p["candidate_by_state"]
    same, sharp = inside["stock_bond_corr_positive"], inside["bear_rebound"]
    weakest = sorted(inside, key=lambda k: inside[k]["candidate"][0])[:2]
    assert weakest == ["stock_bond_corr_positive", "bear_rebound"]
    states_text = (
        f"<b>最弱的两种状态：股债一起跌一起涨</b>（每年 {s(100 * same['candidate'][0], 1)}%，其余 {s(100 * same['candidate'][1], 1)}%），<b>和熊市里的急反弹</b>（{s(100 * sharp['candidate'][0], 1)}%，60/40 那时 {s(100 * sharp['60/40'][0], 1)}%）。"
        f"前一种一共 {same['days']} 天，两年，误差就有 7 个点上下，只能当提醒：它在训练期只占 {100 * same['share']:.0f}% 的日子，以后要是更多，第 9 节的机会就算高了。"
    )
    avg = hold["candidate_out_of_year"]["averaged"]
    dsr = cand["books"]["candidate"]["deflated"]
    odds_text = (
        f"按我们现在的把握（真实夏普 {n(hold['candidate_out_of_year']['assumed']['mean'])}，误差 {n(hold['standard_error'])}），底仓这一族已经算了 13 次试验，这会是第 14 次：过关机会 {100 * avg['documented|14']:.0f}%（有文献的想法）或 {100 * avg['novel|14']:.0f}%（新想法）。线是 10%。就算从 1 重新数，也只有 {100 * avg['documented|1']:.0f}%。"
        f"<b>问题不在书，在年头太短：</b>真实夏普 {n(hold['candidate_out_of_year']['assumed']['mean'])} 的书，要 {float(hold['years_for']['0.58']):.0f} 年才有八成机会看得清，我们只有 3.7 年；45 个月里两本账的夏普光凭运气就能差 {n(hold['gap_error'])}。"
        f"而且这些年不是全新的：原来账本的那次回测读到了 2025-03-25，团队看过。看过结果再挑的那一本（不加股票，夏普 {n(simple['sharpe'])}），就算信它的数字，机会也只刚到 {100 * hold['if_075']['documented|14']:.0f}%（有文献）或 {100 * hold['if_075']['novel|14']:.0f}%（新想法）。"
        f"样本内的 {n(c['raw']['sharpe'])} 自己，算上试过 54 本，是真本事的把握为 {100 * dsr['54']:.0f}%（只算一本时 {100 * dsr['1']:.0f}%；线是 95%）。"
    )
    where = (
        f"断在最后一环。卡片说：多拿股票，每冒一份险赚得更多，跌得不更深；靠第三天止损管住大跌。三档股票没有一档在夏普和卡玛上都胜过原来的账本（最好的一档 {n(main10[1]['sharpe'])} 和 {n(main10[1]['calmar'])}，原来 {n(base10['sharpe'])} 和 {n(base10['calmar'])}）。止损在昨天已经没过。"
        f"期货表那一支断在“一个月”：5 天的预报更准，21 天没有（{s(100 * b21['lower_by'], 1)}%，线是大于 0 且 t 到 1.645）。"
    )
    why = [
        f"<b>股票 10% 已经是一半的风险。</b>股票部分和其余部分几乎不相关（{s(grid['risk']['10']['after_score']['correlation'])}），这时候各占一半风险最划算，再多就是丢掉分散。",
        f"<b>股票赚的钱，主要是 SPY 一只的。</b>2011 到 2021 年，SPY 的夏普 {n(etf['SPY']['2011-2021'])}，其余四只 {n(min(etf[t]['2011-2021'] for t in ('IWM', 'EFA', 'EEM', 'EWJ')))} 到 {n(max(etf[t]['2011-2021'] for t in ('IWM', 'EFA', 'EEM', 'EWJ')))}。",
        f"<b>真正闲着的是仓位。</b>原来的账本平均只用了 {100 * st['rows']['recorded']['gross']:.0f}% 的钱。把上限挪到趋势分之后量，每年比现金多 {n(100 * (st['rows']['recorded, capital used']['raw']['excess'] - rec['raw']['excess']), 1)} 个百分点，夏普不变；这一步比加股票大得多。",
        f"<b>动荡之后赚得最多。</b>所以按波动调仓位在 2011 年以后帮的是倒忙（图 7）。2018 年 1 月那次相反：最平静的时候仓位最大，SPY 最差的十个平静日之前，按波动调的股票仓位平均是平常的 {n(checks['fail_calm']['numbers']['mean_size'])} 倍。",
        f"<b>期货表有用的日子太少、太短。</b>好处集中在 VIX 高于 25 的 {reg['high_vol|5']['days']} 天和未来一两周；每月才动一次的账本用不上，VIX 又已经知道。",
    ]
    next_t = table(
        ["假设", "机制，改什么", "反面和风险", "粗略概率", "要什么"],
        [
            [
                "<b>1. 底仓下一版：上限在趋势分之后量，不加股票</b>",
                "不预测任何东西，同样的风险溢价，只是把空着的钱用上。真实波动从 2.6% 到约 7%",
                f"最深跌也跟着放大（样本内 {pc(-st['rows']['recorded, capital used']['raw']['max_dd'])}），平均要开到 {100 * st['rows']['recorded, capital used']['gross']:.0f}% 的仓位，得借钱；超过 DX107 的 10%",
                "夏普和原来一样：约 80%；在 2022 到 2025 过关：不到 10%",
                "主人定回撤线；不要新数据",
            ],
            [
                "<b>2. VIX 线装在这本上</b>",
                "先卖的是信用债：融资紧的时候它最先被卖",
                "线是在这些年里找到的，去掉 2020 年只剩三分之一",
                "在新的年份里还有用：约 35%",
                "更多次信用收紧。2022 年以后太少",
            ],
            [
                "<b>3. 期货表只管黄金和原油的波动估计</b>",
                f"21 天误差少 {n(100 * g21['lower_by'], 1)}% 和 {n(100 * o21['lower_by'], 1)}%，这两个没有 VIX 可用",
                f"商品平均只占 {pc(cand['weights']['commodity'], 0)}，对全书几乎没有影响；GVZ、OVX 可能已经知道",
                "对账本有看得见的影响：约 5%",
                "GVZ 和 OVX（免费，湖里没有），先比一次",
            ],
        ],
    )
    advice = (
        "IDEA-095 关掉，三句话：多拿股票没有让每份险赚得更多；第三天止损分不清真假；期货表把短期波动报得更准，但每月一调的账本用不上。候选写成了可以冻结的规格（candidate.md），<b>不建议现在拿 2022 到 2025 那一次去跑</b>。"
        "要主人定的有一件：回撤的线到底是 10%（DX107）还是口头说的 20% 到 25%。定了线，才知道底仓能开多大；10% 波动配 10% 的线，随机数造的历史里几乎没有一段守得住（表 5 下面）。"
    )
    night, nloud = (reads["es_nights"]["cases"][k] for k in ("all days", "VIX over 25"))
    night_text = (
        f"2010 年 6 月到 2021 年，标普期货涨的大半在夜里：夜里每年 {s(100 * night['night']['mean'], 1)}%，白天 {s(100 * night['day']['mean'], 1)}%；VIX 高于 25 时更明显，{s(100 * nloud['night']['mean'], 0)}% 对 {s(100 * nloud['day']['mean'], 0)}%，但只有 {nloud['days']} 天，t {n(nloud['night']['t'], 1)}。"
        "要赚它得每天进出两次，是日内交易，我们不做。不写卡片。"
    )
    uso = {(x["side"], x["sessions"], x["years"]): x for x in reads["uso_after"]["rows"]}  # fmt: skip
    a, b_ = uso[("fall", 10, "2007-2010")], uso[("fall", 10, "2011-2021")]
    all10, up10 = uso[("fall", 10, "2007-2021")], uso[("rise", 10, "2007-2021")]
    uso_text = (
        f"昨天看到的“原油急跌之后还会跌”，在昨天没看过的 2007 到 2010 年也在：十天平均 {s(100 * a['after'], 1)}%，和 2011 到 2021 年的 {s(100 * b_['after'], 1)}% 差不多；减去同一年的平均，还剩 {s(100 * all10['over_same_year'], 1)}%。"
        f"<b>但急涨之后也一样弱</b>（十天平均 {s(100 * up10['after'], 1)}%，随便错开日期，{100 * up10['shifted_worlds_as_far']:.0f}% 的时候都比这高；减去同一年的平均 {s(100 * up10['over_same_year'], 1)}%）。所以更像“原油一动荡，之后十天 USO 就弱”，不是“跌了还会跌”。"
        f"它用的是 USO 自己的价格，不是期货表；书里 USO 平均只有 {pc(cand['weights_by_etf']['USO'])}；十五年才 {all10['separate']} 次。不写卡片，记在这里。"
    )
    assert up10["over_same_year"] < 0 and all10["over_same_year"] < 0
    style = {
        "candidate": ({"color": "#111", "width": 2.4}, True),
        "candidate_out_of_year": ({"color": "#2a78d6", "width": 2}, True),
        "recorded": ({"color": "#1baf7a", "width": 1.8}, True),
        "60/40": ({"color": "#eb6834", "width": 1.8}, True),
        "SPY": ({"color": "#999", "width": 1.5}, True),
    }
    whole = lambda x: [int(round(1e7 * v)) for v in x]  # noqa: E731
    curves = [{"name": BOOK[k], "line": style[k][0], "show": style[k][1], "r": whole(f[k]), "k": num[k]["vol10"]["k"]} for k in BOOK]  # fmt: skip
    sim = "recorded_at_size_with_line"
    curves.append({"name": "原来的账本，用足上限 + VIX 线（看完结果才看的）", "line": {"color": "#8a63d2", "width": 1.6, "dash": "dot"}, "show": False, "r": whole(steps[sim]), "k": st["rows"]["and the VIX line"]["vol10"]["k"]})  # fmt: skip
    color = dict(zip(MAIN, ("#c9c9c9", "#2a78d6", "#eda100", "#d6455d")))
    size_curves = [{"name": f"股票 {k.split('|')[0]}%", "line": {"color": color[k], "width": 2}, "show": k != MAIN[0], "r": whole(sizes[k]), "k": grid["numbers"][k]["vol10"]["k"]} for k in MAIN]  # fmt: skip
    size_curves += [{"name": BOOK[k], "line": style[k][0], "show": True, "r": whole(sizes[k]), "k": grid["numbers"][k]["vol10"]["k"]} for k in ("recorded", "60/40", "SPY")]  # fmt: skip
    vol = pd.read_csv(OUT / "spy_vol.csv.gz", index_col="date", parse_dates=True).iloc[::5]  # fmt: skip
    vline = {"came": ("真来的（之后 21 天）", {"color": "#111", "width": 2}, True), "both": ("收盘价 + 期货表", {"color": "#d6455d", "width": 1.6}, True), "closes": ("只用收盘价", {"color": "#2a78d6", "width": 1.6}, True), "std63": ("63 天标准差", {"color": "#999", "width": 1.4}, True)}  # fmt: skip
    wk = by.iloc[::5]
    tone = {5: "#2a78d6", 10: "#8fb8ea", 21: "#d6455d"}
    grid_x = [float(x) for x in hold["candidate_out_of_year"]["by_true_sharpe"]]
    by_true = hold["candidate_out_of_year"]["by_true_sharpe"]
    odds_lines = [
        ("胜过 60/40", "beats_6040", {"color": "#eb6834", "width": 2}),
        ("过关，只算 1 次试验", "documented|1", {"color": "#8fb8ea", "width": 2}),
        ("过关，算 14 次（有文献的想法）", "documented|14", {"color": "#111", "width": 2.4}),
        ("过关，算 14 次（新想法）", "novel|14", {"color": "#999", "width": 1.8}),
    ]
    data = {
        "dates": [f"{x:%Y-%m-%d}" for x in f.index],
        "cash": [int(round(1e8 * x)) for x in f["cash"]],
        "curves": curves,
        "sizes": size_curves,
        "weeks": [f"{x:%Y-%m-%d}" for x in wk.index],
        "weights": [
            {
                "name": CLASS[k][0],
                "color": CLASS[k][1],
                "y": [round(100 * v, 1) for v in wk[k]],
            }
            for k in wk
        ],
        "vol": {
            "x": [f"{x:%Y-%m-%d}" for x in vol.index],
            "lines": [
                {
                    "name": v[0],
                    "line": v[1],
                    "show": v[2],
                    "y": [None if pd.isna(y) else round(float(y), 2) for y in vol[k]],
                }
                for k, v in vline.items()
            ],
        },
        "gain": {
            "x": list(GROUP.values()),
            "bars": [
                {
                    "name": f"往后 {h} 天",
                    "color": tone[h],
                    "y": [round(100 * gain(g, h)["lower_by"], 1) for g in GROUP],
                    "text": [SAYS[gain(g, h)["verdict"]] for g in GROUP],
                }
                for h in (5, 10, 21)
            ],
        },
        "state": [
            {
                "name": label,
                "color": col,
                "y": [
                    round(state[k][g]["sharpe"], 2) for g in ("quiet", "middle", "loud")
                ],
            }
            for k, label, col in (
                ("2005-2010", "2005 到 2010 年", "#9aa4af"),
                ("2011-2021", "2011 到 2021 年", "#2a78d6"),
            )
        ],
        "odds": {
            "x": grid_x,
            "ours": hold["candidate_out_of_year"]["assumed"]["mean"],
            "lines": [
                {
                    "name": a,
                    "line": st_,
                    "y": [round(100 * by_true[x][k], 1) for x in by_true],
                }
                for a, k, st_ in odds_lines
            ],
        },
    }
    said = [zh_run(x["run"]) for x in log]
    kinds = Counter(k for k, _ in said)
    logs = table(["时间", "哪一类", "跑了什么", "数字"], [[x["time"][11:16], k, v, zh_number(x["number"])] for x, (k, v) in zip(log, said)])  # fmt: skip
    coef = race["coefficients"]["SPY|5"]
    six = {**{k: BOOK[k] for k in BOOK}}
    who = checks["who_bad_times"]["numbers"]
    fill = {
        "MADE": made, "DRAWN": f"{date.today():%Y-%m-%d}", "CONCL": "".join(f"<li>{x}</li>" for x in concl),
        "T_HEAD": head_table(cand), "RAW": raw_line, "ORIGIN": origin, "G_OLD": f"{100 * st['rows']['recorded']['gross']:.0f}%", "S_OLD": f"{100 * st['rows']['recorded']['stocks']:.0f}%",
        "B1": n(coef["t1"][0]), "B5": n(coef["t5"][0]), "EXAMPLE": example_table(p),
        "BAD": f"{n(-who['mean_month_pct'], 1)}%", "ANY": f"{n(who['any_month_pct'], 1)}%",
        "T_PARAMS": params_table(grid, cand), "T_TWO": two_rulers(cand), "SPOKEN": spoken,
        "T_PERIODS": period_table(cand["books"], num, six), "GAPTEXT": gap_text, "T_WEIGHTS": weights_t,
        "T_LADDER": ladder_table(cand), "LADDERTEXT": ladder_text, "T_STEPS": steps_table(st), "STEPTEXT": step_text,
        "T_WORST": worst_table(reads["episodes"]), "WORSTTEXT": worst_text, "T_SIZES": sizes_table(grid),
        "T_SIZES2": period_table(grid["books"], grid["numbers"], {"recorded": "原来的账本（股票 5%）", **{k: f"股票 {k.split('|')[0]}%" for k in MAIN}, "60/40": BOOK["60/40"], "SPY": BOOK["SPY"]}),
        "SIZETEXT": size_text, "T_P1": shape_table(p), "P1TEXT": shape_text, "T_RACE": race_table(race), "T_GAINS": gains_table(race), "RACETEXT": race_text,
        "T_VIX": vix_table(race), "VIXTEXT": vix_text, "T_FALLS": falls_table(p), "FALLTEXT": fall_text, "T_PAPERS": papers,
        "HI_D": hi[0], "HI": n(hi[1], 1), "LO_D": lo[0], "LO": n(lo[1], 2), "T_SIZED": sized_table(z), "SIZEDTEXT": sized_text,
        "T_STATE": state_table(sizing), "STATETEXT": state_text, "T_WORTH": worth_table(grid["worth"]), "WORTHTEXT": worth_text,
        "T_OUT": out_t, "T_CHAIN": chain_t, "T_STATES": states_table(p), "STATESTEXT": states_text, "T_ODDS": odds_table(hold), "ODDSTEXT": odds_text,
        "WHERE": where, "WHY": "".join(f"<li>{x}</li>" for x in why), "T_SCOPE": scope_table(grid, reads), "T_NEXT": next_t,
        "ADVICE": advice, "T_NIGHTS": nights_table(reads["es_nights"]), "NIGHTTEXT": night_text,
        "T_USO": uso_table(reads["uso_after"]), "USOTEXT": uso_text, "LOGN": len(log),
        "LOGKINDS": "，".join(f"{k} {v}" for k, v in kinds.items()), "LOGS": logs,
    }  # fmt: skip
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
    path = HERE / "2026-12-15_IDEA-095_多放股票急跌止损_数据探索.html"
    path.write_text("\n".join(x.rstrip() for x in html.splitlines()) + "\n")
    print(path.name, f"{path.stat().st_size / 1e6:.1f} MB")


def chain_table(c: dict, race: dict, grid: dict, z: dict, p: dict) -> str:
    """The sixteen checks of eda_results.json in plain Chinese; the result is read, never retyped."""
    num = {k: v["numbers"] for k, v in c.items()}
    bear, calm, qe, nh = (num[k] for k in ("fail_bear", "fail_calm", "fail_qe", "fail_no_hedge"))  # fmt: skip
    rb, pw, li = num["fail_rebound"], num["power"], num["limits_at_size"]
    last = li["and half at -10%, out at -20%"]
    g = (
        lambda k, h: s(100 * race["gains"][f"{k}|{h}"]["both - closes"]["lower_by"], 1)
        + "%"
    )  # noqa: E731
    rows = {
        "who_bad_times": ("谁付钱", "信用收紧的月份，股票一起亏；受不了的人付钱让别人拿着", "那些月份平均高于 −1%", f"平均 {s(num['who_bad_times']['mean_month_pct'], 1)}%，{num['who_bad_times']['months']} 个月里 {num['who_bad_times']['negative']} 个是亏的"),
        "pressure_clusters": ("压力", "动荡的月份后面，还是动荡的月份", "排名相关低于 0.3", f"期货盘中波动 {n(num['pressure_clusters']['rank_corr_es'])}，收盘价 {n(num['pressure_clusters']['own_closes'])}，VIX {n(num['pressure_clusters']['vix'])}"),
        "trace_stocks": ("痕迹", "期货表让股票的波动报得更准", "5 天和 21 天都没有更准", f"5 天 {g('stocks', 5)}，10 天 {g('stocks', 10)}，21 天 {g('stocks', 21)}"),
        "trace_others": ("痕迹", "国债、黄金、原油也是", "三组都没有更准", f"21 天：国债 {g('treasuries', 21)}，黄金 {g('gold', 21)}，原油 {g('oil', 21)}"),
        "known_vix": ("痕迹", "VIX 已知以后，期货表还能再加", "5 天和 21 天都没有过线", f"5 天 {s(num['known_vix']['5_sessions']['table_adds_pct'], 1)}%，21 天 {s(num['known_vix']['21_sessions']['table_adds_pct'], 1)}%"),
        "faster_lag": ("痕迹", "早一天拿到表，值多少", "只报告，没有线", f"股票 5 天从 {s(num['faster_lag']['stocks_5'][0], 1)}% 到 {s(num['faster_lag']['stocks_5'][1], 1)}%"),
        "returns_size": ("收益", "多拿股票，每份险赚得更多，也不跌得更深", "没有一档在夏普和卡玛上都胜过原来的账本", "原来 0.60 / 0.23；10%、20%、40%：" + "，".join(f"{n(num['returns_size'][k][0])} / {n(num['returns_size'][k][1])}" for k in ("10_pct", "20_pct", "40_pct"))),
        "returns_sizing": ("收益", "按预报调仓位，同样的波动跌得更浅", "没有一种跌得更浅", f"20 种里 {num['returns_sizing']['fall_smaller']} 种更浅，但区间离开 0 的 {num['returns_sizing']['range_clear_of_zero']} 种，夏普更高的 {num['returns_sizing']['sharpe_higher']} 种"),
        "fail_bear": ("失灵：长熊市", "比原来的账本亏得多，比 60/40 亏得少", "只报告", f"2007-10 到 2009-03：候选 {s(bear['candidate'], 1)}%，原来 {s(bear['recorded'], 1)}%，60/40 {s(bear['60/40'], 1)}%"),
        "fail_rebound": ("失灵：急反弹", "按波动调的股票仓位错过反弹", "只报告", f"{rb['days']} 天里平均只有平常的 {n(rb['mean_size'])} 倍，少赚 {n(rb['missed_pct'], 1)} 个点"),
        "fail_qe": ("失灵：央行出手", "央行扩表时，预报偏高好几周", "只报告", f"真来的 ÷ 预报：扩表时 {n(qe['inside'])}，其余 {n(qe['outside'])}，没有更高估"),
        "fail_calm": ("失灵：平静里的一击", "最平静的时候仓位最大，正好挨打", "只报告", f"SPY 最差的十个平静日之前，仓位平均是平常的 {n(calm['mean_size'])} 倍"),
        "fail_no_hedge": ("失灵：股债同向", "债托不住股票", "只报告", f"股票和其余部分的相关：同向时 {s(nh['inside'])}，其余 {s(nh['outside'])}"),
        "coverage": ("先弄清：数据", "期货表盖得住这些年", "缺的行超过四分之一", f"黄金缺 {n(num['coverage']['GC']['missing_pct'], 1)}%，其余不到 1%，不填补"),
        "limits_at_size": ("先弄清：上限", "上限之内到得了 10% 波动", "全部上限下低于 9%", f"只有 {n(last[0], 1)}%"),
        "power": ("先弄清：把握", "2022 到 2025 看得清", "过关机会低于 10%", f"{100 * pw['novel_14_tests']:.0f}% 到 {100 * pw['documented_14_tests']:.0f}%"),
    }  # fmt: skip
    assert set(rows) == set(c), set(rows) ^ set(c)
    word = {"holds": "成立", "refuted": "<b>不成立</b>", "undecided": "说不准"}
    return table(["环节", "说法", "怎样算错", "看到的", "结果"], [[a, b, w, x, word[c[k]["status"]]] for k, (a, b, w, x) in rows.items()])  # fmt: skip


if __name__ == "__main__":
    main()
