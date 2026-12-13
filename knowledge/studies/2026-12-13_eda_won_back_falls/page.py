# 2026-12-13: written by researcher ml-lit-basis (IDEA-091 EDA, theme base-book).
"""page.html: the IDEA-091 EDA for the owner, in Chinese, with interactive charts. One file, no network.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_won_back_falls/page.py

Every number is read from eda_results.json and data/ (written by checks.py and baseline.py).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict

import pandas as pd

HERE = Path(__file__).resolve().parent


def sibling(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(
        f"won_back_{name}", HERE / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


charts, shell = sibling("charts"), sibling("page_shell")
pc, num, table = shell.pc, shell.num, shell.table

SLEEVE_ROWS = [
    ["股票", "SPY、IWM、EFA、EEM、EWJ", "不敢在衰退里亏钱的人", "大跌"],
    ["国债", "SHY、IEF、TLT", "不想担利率风险的人", "涨，除非是利率惹的祸"],
    ["通胀债", "TIP", "同上，但怕的是实际利率", "抢现金的时候跌"],
    ["信用债和新兴债", "LQD、HYG、EMB", "怕违约、怕卖不掉的人", "大跌"],
    ["商品", "GLD、SLV、USO、CPER、DBA、GSG", "提前锁价的生产者", "衰退里跌，黄金除外"],
]


def scales(d: Dict[str, Any]) -> Dict[str, Any]:
    stats = d["baseline_stats"]["stats"]["all"]
    out: Dict[str, Any] = {}
    for scale, key, note in (
        (
            "maxdd",
            "at_10_drawdown",
            "三条线都乘一个固定倍数，让历史上最深的一次下跌正好是 10%（主人的线）。这是事后比较，不是定仓办法。",
        ),
        (
            "vol",
            "at_10_vol",
            "三条线都调到一年波动 10%。主体要放大好几倍，现实里借不到这么多，只用来比亏损的形状；借钱按国库券利率算，没有另加利差。",
        ),
    ):
        rows = []
        for s, (name, *_rest) in charts.STREAMS.items():
            x, y = stats[s], stats[s][key]
            fall = -0.10 if scale == "maxdd" else y["max_drawdown"]
            rows.append(
                [
                    name,
                    num(x["sharpe"]),
                    pc(y["over_cash_a_year"], 2),
                    pc(x["volatility"] * y["multiple"], 1),
                    pc(fall, 1),
                    num(y["over_cash_a_year"] / -fall),
                    num(y["multiple"]),
                ]
            )
        out[scale] = {
            "k": {s: stats[s][key]["multiple"] for s in charts.STREAMS},
            "table": table(
                ["", "夏普", "一年比现金多赚", "年化波动率", "最大回撤", "多赚 ÷ 最大回撤", "放大倍数"], rows
            ),
            "note": note,
        }
    return out


def data_for_page(d: Dict[str, Any]) -> Dict[str, Any]:
    f = d["baseline"]
    streams = {
        "date": [x.strftime("%Y-%m-%d") for x in f.index],
        "cash": [round(x, 7) for x in f["cash"]],
    } | {k: [round(x, 6) for x in f[k] - f["cash"]] for k in charts.STREAMS}
    figs = {
        "falls": charts.falls(d),
        "size": charts.size(d),
        "quarter": charts.forecast(d, "quarter"),
        "rest": charts.forecast(d, "rest"),
    }
    return {
        "figures": {k: json.loads(v.to_json()) for k, v in figs.items()},
        "streams": streams,
        "names": {k: [v[0], v[2], v[3]] for k, v in charts.STREAMS.items()},
        "scales": scales(d),
    }


VERDICT = {"holds": "成立", "refuted": "<b>被推翻</b>", "undecided": "说不准"}
STATE = {
    "equity_bear": "股票熊市",
    "rates_rising": "利率在涨",
    "high_vol": "VIX 高于 25",
    "stock_bond_corr_positive": "股债同跌同涨",
    "vol_spike": "VIX 突然跳高",
}


def result(d: Dict[str, Any], name: str) -> Dict[str, Any]:
    return d["checks"][name]["numbers"]


def verdict(d: Dict[str, Any], name: str) -> str:
    return VERDICT[d["checks"][name]["status"]]


def chain_table(d: Dict[str, Any]) -> str:
    who, broad = result(d, "who_trade_in_falls"), result(d, "pressure_falls_are_broad")
    cut, fore = result(d, "trace_cut_lasts"), result(d, "trace_better_forecast")
    stake = result(d, "returns_at_stake")
    ratio = "，".join(f"{k} {num(v, 1)}" for k, v in who["ratio"].items())
    rows = [
        [
            "谁在卖",
            "跌的那几天，成交额是平时的 1.3 倍以上（六只里至少四只）",
            f"{who['falls']} 次下跌平均：{ratio}。{who['funds_at_1.3_or_more']} 只够 1.3 倍",
            verdict(d, "who_trade_in_falls"),
        ],
        [
            "压力",
            "跌这么多，只会是大部分东西一起跌（六只里至少 4.5 只）",
            f"平均 {num(broad['fell_of_six'], 1)} 只在跌；平静月份同样长的几天是 {num(broad['fell_of_six_calm_months'], 1)} 只",
            verdict(d, "pressure_falls_are_broad"),
        ],
        [
            "痕迹一",
            "窗口把仓位砍下来，一年都回不去",
            f"{cut['cases']} 个月里，{pc(cut['lower_all_year_share'])} 一整年都比原来小；平均从 {pc(cut['mean_invested_before'])} 砍到 {pc(cut['mean_invested_after'])}",
            verdict(d, "trace_cut_lasts"),
        ],
        [
            "痕迹二（关键）",
            "赚回一半以后，去掉那个月，波动预测得更准（三分之二以上）；没赚回来的，去掉反而更差",
            f"赚回一半的 {fore['won_back_months']} 个月：{pc(fore['better_without_share'])} 更准。没赚回来的 {fore['other_falls']} 个月：{pc(fore['other_better_without_share'])} 更准",
            verdict(d, "trace_better_forecast"),
        ],
        [
            "收益",
            "多买的那部分，一年至少值 0.05%",
            f"一年 {num(stake['bp_a_year'] / 100, 3)}%（{num(stake['bp_a_year'], 1)} 个基点）",
            verdict(d, "returns_at_stake"),
        ],
    ]
    return table(["环节", "道理说该看到什么", "看到了什么", "结果"], rows)


def failure_table(d: Dict[str, Any]) -> str:
    rows = []
    for name, state, words in (
        ("fail_pause", "equity_bear", "熊市里，反弹只是喘口气"),
        ("fail_rate_shock", "rates_rising", "利率引起的下跌，反弹之后还会接着跌"),
        ("fail_vol_stays", "high_vol", "价格回来了，每天的波动没有小下去"),
        ("fail_no_hedge", "stock_bond_corr_positive", "之后股债还一起跌，没有东西垫着"),
    ):
        n = result(d, name)
        rows.append(
            [
                words,
                STATE[state],
                f"{n['months_inside']} 个月",
                num(n["gain_inside"], 3) if n["gain_inside"] is not None else "没有",
                f"{n['months_outside']} 个月",
                num(n["gain_outside"], 3) if n["gain_outside"] is not None else "没有",
                verdict(d, name),
            ]
        )
    return table(["什么时候会失灵", "用什么认", "里面", "去掉那个月，误差少了多少", "外面", "误差少了多少", "结果"], rows)


def month_table(d: Dict[str, Any], kind: str) -> str:
    m = d["months"]
    rows = []
    for name, x in m[m["kind"] == kind].iterrows():
        states = "、".join(STATE[s] for s in str(x["states"]).split() if s in STATE)
        size = (
            f"{pc(float(x['invested_before']))} → {pc(float(x['invested_after']))}"
            if pd.notna(x["invested_before"])
            else "没有满一年"
            if kind == "won back"
            else ""
        )
        rows.append(
            [
                f"{name}{' *' if x['read_before_the_plan'] else ''}",
                f"{num(float(x['fall_pct']), 2)}%",
                pc(float(x["won_back"])),
                num(float(x["fell_of_six"]), 1) if pd.notna(x["fell_of_six"]) else "没算",
                states or "都不是",
            ]
            + ([size] if kind == "won back" else [])
        )
    head = ["月份", "跌了", "赚回", "六只里几只跌", "当时的状态"]
    return table(head + (["仓位"] if kind == "won back" else []), rows)


def overlap_table(d: Dict[str, Any]) -> str:
    names = {
        "vol_spike": "VIX 突然跳高（IDEA-052 用过）",
        "vix_curve_inverted": "VIX 曲线倒挂（G118）",
        "rv_stress": "已实现波动率的压力状态",
    }
    groups = {"won_back": "赚回一半的月份", "not_won_back": "没赚回来的月份", "all_months": "所有月份"}
    o = d["panels"]["P8"]["overlap"]
    rows = [
        [word]
        + [
            f"{pc(o[k][g]['in_the_month'])} / {pc(o[k][g]['at_the_rebalance'])}"
            for g in groups
        ]
        for k, word in names.items()
    ]
    return table(["已有的状态（月内出现过 / 调仓日还在）", *groups.values()], rows)


WHAT_IT_IS = f"""
<p>这里说的“主体”，是新版底仓里拿资产的那部分：18 只 ETF，分成五类，每月最后一个交易日收盘定仓，下一个交易日起生效。它不含趋势和利差两个分仓。整个底仓还没有跑过。</p>
{table(["类别", "拿什么", "谁在付钱", "大跌时"], SLEEVE_ROWS)}
<ul>
<li><b>一类里面怎么分：</b>w<sub>i</sub> ∝ 1 ÷ σ<sub>i</sub>，σ<sub>i</sub> 是过去 63 个交易日的波动率。直觉：动得多的少拿，让每只冒一样的险。</li>
<li><b>五类之间怎么分：</b>每类承担五分之一的风险，用过去 252 个交易日的协方差算。直觉：五类怕的坏日子不一样，平分风险，一次坏日子只伤一部分。</li>
<li><b>整体买多少：</b>k<sub>t</sub> = 2.1% ÷ σ̂<sub>t</sub>，σ̂<sub>t</sub> 是这一篮子过去 252 个交易日的波动率。总仓位最多 150%，单只最多 25%。直觉：波动翻一倍，就少买一半。2.1% 是从主人的 10% 回撤线倒推出来的。</li>
</ul>
<p><b>毛病在最后一步。</b>一年的窗口记性太长。抢现金的那两三个星期，波动是平时的好几倍，这几天要在窗口里待满一年。风波早过去了，底仓还按那时候的波动买，只敢买一点点。</p>
<h3>要查的规则</h3>
<p class="formula">F<sub>t</sub> ≥ 0.61% 并且 R<sub>t</sub> ≥ ½ &nbsp;→&nbsp; 这个月的交易日不进 252 天的窗口</p>
<p>F<sub>t</sub> 是这个月里主体从高点跌下来最深的一次，0.61% 是它平常一个月的波动（2.1% ÷ √12）。R<sub>t</sub> 是到调仓那天，这一跌赚回了多少。直觉：跌了，但已经赚回一半以上，说明有钱的买家来了，抢现金大概过去了，这个月就不该再吓唬我们一年。没赚回来，就照旧减仓。两条线（一个平常月、赚回一半）都是看数据之前定的，没有挑过。</p>
"""


def build() -> str:
    raise NotImplementedError("the text is written after the checks have run")


if __name__ == "__main__":
    out = HERE / "page.html"
    out.write_text(build(), encoding="utf-8")
    print(
        f"{out.name}: {out.stat().st_size / 1024:,.0f} KB", pd.Timestamp.today().date()
    )
