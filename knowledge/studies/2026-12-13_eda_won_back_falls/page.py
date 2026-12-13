# 2026-12-13: written by researcher ml-lit-basis (IDEA-091 EDA, theme base-book).
"""page.html: the IDEA-091 EDA for the owner, in Chinese, with interactive charts. One file, no network.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_won_back_falls/page.py

Every number is read from eda_results.json and data/ (written by checks.py, clean_prices.py, estimator.py and baseline.py).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict

import numpy as np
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
            "每条线都乘一个固定倍数，让历史上最深的一次下跌正好是 10%（主人的线）。这是事后比较，不是定仓办法。",
        ),
        (
            "vol",
            "at_10_vol",
            "每条线都调到一年波动 10%。主体要放大 4 倍多，现实里借不到这么多，只用来比亏损的形状；借钱按国库券利率算，没有另加利差。",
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
    return table(["什么时候会失灵", "用什么认", "在这种状态里", "误差少了", "不在的时候", "误差少了", "结果"], rows)


def facts(d: Dict[str, Any]) -> Dict[str, Any]:
    """The few numbers of the text that no check holds, from the saved forecasts, months and sizes."""
    f, m = d["forecasts"], d["months"]
    won = f[f["kind"] == "won back"]
    out: Dict[str, Any] = {
        "moved": float((won["without"] / won["usual"]).median() - 1),
        "ratio": float((won["usual"] / won["real_quarter"]).median()),
    }
    for h in ("quarter", "rest"):
        x = won.dropna(subset=[f"real_{h}"])
        out[f"miss_{h}"] = float(np.exp(x[f"err_usual_{h}"].median()) - 1)
        out[f"months_{h}"] = len(x)
        out[f"better_{h}"] = int((x[f"err_without_{h}"] < x[f"err_usual_{h}"]).sum())
        out[f"too_low_{h}"] = int((x["usual"] < x[f"real_{h}"]).sum())
    w = m[(m["kind"] == "won back") & m["invested_before"].notna()]
    cut = w["invested_after"].astype(float) / w["invested_before"].astype(float) - 1
    out |= {
        "cut": float(cut.median()),
        "cuts": len(cut),
        "deep_cuts": int((cut < -0.10).sum()),
    }
    s = d["size"]
    out |= {
        "usual": float(s["invested_usual"].mean()),
        "rule": float(s["invested_with_rule"].mean()),
    }
    with_090 = d["panels"]["P8"]["cut_with_idea_090_sizing"]
    out["cut_now"] = float(np.mean([c["cut"] for c in with_090]))
    out["cut_090"] = float(np.mean([c["cut_with_idea_090"] for c in with_090]))
    stake = result(d, "returns_at_stake")
    out["premium_needed"] = (
        0.0005
        / stake["without_known"]["extra_invested_mean"]
        / stake["core_excess_return_per_unit_invested_a_year"]
    )
    return out


def runs_table(d: Dict[str, Any]) -> str:
    """The three falls read before the plan: what each window said and what came."""
    f = d["forecasts"].set_index("month")
    s = d["size"]
    rows = []
    for t in f.index[[charts.is_known(t) for t in f.index]].sort_values():
        x = f.loc[t]
        rows.append(
            [
                f"{t.year} 年 {t.month} 月",
                f"{pc(s.at[t, 'fall'], 1)} / {pc(s.at[t, 'won_back'])}",
                pc(x["usual"], 1),
                pc(x["without"], 1),
                pc(x["real_quarter"], 1),
                pc(x["real_rest"], 1),
            ]
        )
    head = ["", "跌了 / 赚回", "窗口说一年波动", "去掉那个月会说", "之后一个季度实际", "再往后三个季度实际"]
    return table(head, rows)


def false_price_table(d: Dict[str, Any]) -> str:
    e = d["estimator"]["2014-12-31"]
    rows = []
    for k, name in (
        ("shrunk", "分配器现在的做法"),
        ("plain", "直接用样本协方差"),
        ("own", "各用各的波动，只收相关性"),
    ):
        a, b = e["recorded"], e["clean"]
        rows.append(
            [
                name,
                pc(a[f"size_{k}"]),
                pc(b[f"size_{k}"]),
                pc(a[f"shy_{k}"], 1),
                pc(b[f"shy_{k}"], 1),
            ]
        )
    head = ["怎么估风险", "仓位：混进错误价格", "仓位：去掉以后", "SHY 的波动：混进", "SHY 的波动：去掉"]
    return table(head, rows)


CHECK_NAMES = {
    "trace_better_forecast": "去掉那个月，预测更准的比例",
    "returns_at_stake": "多买的部分一年值多少",
    "trace_cut_lasts": "一整年都比原来小的月份",
    "fail_no_hedge": "股债同跌同涨时更没用",
    "realised_above_target": "主体实际的波动（没有规则 / 有规则）",
    "power_measured": "正式检验能通过的概率",
}


def two_runs_table(d: Dict[str, Any]) -> str:
    """The planned run beside the run on clean prices, for the checks the conclusion rests on."""

    def words(which: str, name: str) -> str:
        n, status = d[which][name]["numbers"], VERDICT[d[which][name]["status"]]
        text = {
            "trace_better_forecast": lambda: f"{n['cases']} 次里 {pc(n['better_without_share'])}",
            "returns_at_stake": lambda: f"{num(n['bp_a_year'] / 100, 3)}%",
            "trace_cut_lasts": lambda: f"{n['cases']} 个月里 {pc(n['lower_all_year_share'])}",
            "fail_no_hedge": lambda: f"里面 {num(n['gain_inside'], 3)}，外面 {num(n['gain_outside'], 3)}",
            "realised_above_target": lambda: f"{pc(n['usual_window'], 2)} / {pc(n['with_the_rule'], 2)}",
            "power_measured": lambda: pc(n["pass_probability"], 1),
        }[name]()
        return f"{text}，{status}"

    rows = [
        [label, words("planned", k), words("checks", k)]
        for k, label in CHECK_NAMES.items()
    ]
    months = [
        "赚回一半 / 没赚回来的月份",
        *(
            f"{d[w]['month_list']['numbers']['won_back']} / {d[w]['month_list']['numbers']['not_won_back']}"
            for w in ("planned", "checks")
        ),
    ]
    return table(["", "按计划跑（原始价格）", "同样的检查，干净价格"], [months, *rows])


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


def when_table(d: Dict[str, Any]) -> str:
    """Panel P4: the share of the months that each state covers at the rebalance."""
    by = d["panels"]["P4"]["by_state"]
    keys = ("share_of_all_months", "share_of_won_back", "share_of_not_won_back")
    rows = [[word] + [pc(by[k][x]) for x in keys] for k, word in STATE.items()]
    return table(["调仓日的状态", "所有月份里占", "赚回一半的里占", "没赚回来的里占"], rows)


def busy_years(d: Dict[str, Any], n: int = 3) -> str:
    years = d["panels"]["P4"]["won_back_by_year"]
    top = sorted(years, key=lambda y: (-years[y], y))[:n]
    return "、".join(f"{y} 年 {years[y]} 个" for y in top)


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
<li><b>一类里面怎么分：</b>w<sub>i</sub> 和 1 ÷ σ<sub>i</sub> 成正比，σ<sub>i</sub> 是过去 63 个交易日的波动率。直觉：动得多的少拿，让每只冒一样的险。</li>
<li><b>五类之间怎么分：</b>每类承担五分之一的风险，用过去 252 个交易日的协方差算。直觉：五类怕的坏日子不一样，平分风险，一次坏日子只伤一部分。</li>
<li><b>整体买多少：</b>k<sub>t</sub> = 2.1% ÷ σ̂<sub>t</sub>，σ̂<sub>t</sub> 是这一篮子过去 252 个交易日的波动率。总仓位最多 150%，单只最多 25%。直觉：波动翻一倍，就少买一半。2.1% 是从主人的 10% 回撤线倒推出来的。</li>
</ul>
<p>卡上的想法是，毛病出在最后一步。抢现金的那两三个星期，波动是平时的好几倍，这几天要在窗口里待满一年。如果风波早过去了，底仓还按那时候的波动买，就只敢买一点点。</p>
<h3>要查的规则</h3>
<p class="formula">F<sub>t</sub> ≥ 0.61% 并且 R<sub>t</sub> ≥ ½ &nbsp;→&nbsp; 这个月的交易日不进 252 天的窗口</p>
<p>F<sub>t</sub> 是这个月里主体从高点跌下来最深的一次，0.61% 是它平常一个月的波动（2.1% ÷ √12）。R<sub>t</sub> 是到调仓那天，这一跌赚回了多少。直觉：跌了，但已经赚回一半以上，说明有钱的买家来了，抢现金大概过去了，这个月就不该再吓唬我们一年。没赚回来，就照旧减仓。两条线（一个平常月、赚回一半）都是看数据之前定的，没有挑过。</p>
"""


def build() -> str:
    d = charts.load()
    x, e = facts(d), d["estimator"]
    fore, stake = result(d, "trace_better_forecast"), result(d, "returns_at_stake")
    broad, who = result(d, "pressure_falls_are_broad"), result(d, "who_trade_in_falls")
    above, power = result(d, "realised_above_target"), result(d, "power_measured")
    pause, limits = result(d, "fail_pause"), result(d, "limits_bind")
    plan = d["planned"]["trace_better_forecast"]["numbers"]
    plan_bp = d["planned"]["returns_at_stake"]["numbers"]["bp_a_year"]
    better = x["better_quarter"] + x["better_rest"]
    wild, months = (
        pause["next_quarter_wilder_than_usual_window"],
        fore["won_back_months"],
    )
    run = fore["known_runs_vol_pct"]["2020-03-31"]
    bad, good = e["2014-12-31"]["recorded"], e["2014-12-31"]["clean"]
    err = e["errors_all_months"]["quarter"]
    share = e["risk_share_by_the_plain_covariance"]
    calm = e["realised_volatility_if_sized_by"]
    base = d["baseline_stats"]
    core, mix = base["stats"]["all"]["core"], base["stats"]["all"]["sixty_forty"]
    same, late = base["stats"]["all"]["matched"], base["stats"]["from_2022"]["core"]
    recorded = base["recorded"]["stats"]["all"]["core"]
    dist, states = d["panels"]["P1"], d["panels"]["P4"]["by_state"]
    spike, busy = d["panels"]["P8"]["overlap"]["vol_spike"], busy_years(d)
    s = d["size"]
    small = (
        pd.Timestamp(e["rebalances_smaller_by_over_5pct"][1]),
        pd.Timestamp(e["rebalances_smaller_by_over_5pct"][2]),
    )
    volume = list(who["ratio"].values())
    evidence = table(
        ["", "看到的", "拿什么比"],
        [
            [
                "去掉那个月，预测更准",
                f"{fore['cases']} 次里 {better} 次，{pc(fore['better_without_share'])}",
                "事先要求 67%，抛硬币是 50%",
            ],
            [
                "去掉以后，预测动了多少",
                f"中间值 {pc(x['moved'], 1)}",
                f"预测本来就差 {pc(x['miss_quarter'])}（之后一个季度）到 {pc(x['miss_rest'])}（再往后）",
            ],
            ["之后一个季度比窗口说的更动荡", f"{months} 个月里 {wild} 个", "风波真过去了，应该远少于一半"],
            ["多买的仓位，一年值多少", f"{num(stake['bp_a_year'] / 100, 3)}%", "事先要求 0.05%"],
            ["正式检验能通过的概率", pc(power["pass_probability"]), "现在的线是 10%"],
        ],
        words=True,
    )
    sources = table(
        ["什么", "性质", "哪天算的", "数据到哪天"],
        [
            ["十五项检查，照计划跑", "新跑的，计划在看数据之前提交", "2026-12-13", "2025-09-30"],
            ["同样十五项，去掉没有成交的收盘价", "看过第一次结果以后加的，规则一条没改", "2026-12-13", "2025-09-30"],
            ["风险怎么估（错误铜价那一节）", "看过结果以后加的", "2026-12-13", "2025-09-30"],
            ["主体、60/40、SPY 的收益线", "新算的对手，不是这条规则的收益", "2026-12-13", "2025-09-30"],
            ["有这条规则的主体，收益多少", "没有跑", "", ""],
        ],
    )
    body = f"""
<h1>跌了又赚回一半的月份，不该从风险窗口里去掉</h1>
<p class="meta">IDEA-091 看数据这一步（EDA）。2026-12-13，研究员 ml-lit-basis。这是研究，不是持仓，也不是建议。</p>

<p class="lead">我建议关掉这张卡。价格赚回来了，不等于风波过去了。</p>
<p>底仓按过去一年的波动决定买多少，波动翻一倍就少买一半。这张卡担心的是：抢现金那两三个星期早过去了，一年的窗口还记着它，仓位一直太小。它的办法是，底仓一个月里跌了一大截、到调仓日又赚回一半以上，就把那个月从窗口里去掉。</p>
<p>数据不支持。赚回一半以上的 {months} 个月里，有 {wild} 个月，之后一个季度比窗口说的还要动荡。去掉那个月，预测没有变准。多买的那点仓位，一年只值 {num(stake['bp_a_year'] / 100, 2)}%。引出这个想法的 2020 年 3 月，它也碰不到：那次到月底只赚回 {pc(s.at[pd.Timestamp('2020-03-31'), 'won_back'])}。</p>
{evidence}
<p>值不值钱这一条我很有把握：资产的溢价要有历史上的 {num(x['premium_needed'], 1)} 倍，才够得到 0.05%。准不准这一条把握一般：这 {months} 个月挤在 {power['independent_groups']} 段时间里，只能说看不到好处，不能说一定没有。</p>
{sources}
<p class="hint">正文和图用的是第二行，干净价格那一次。两次的建议一样，照计划跑的那次是 {plan['cases']} 次里 {pc(plan['better_without_share'])}、一年 {num(plan_bp / 100, 3)}%，对照表在后面。</p>

<h2>底仓的主体是什么，规则改哪里</h2>
{WHAT_IT_IS}

<h2>一环一环查下来</h2>
<p>道理有四环：有人急着要现金，什么都卖；于是篮子里的东西一起跌；窗口把这几天记一年，仓位就小一年；如果风波过去了，小仓位就白白少赚。前两环站得住：跌的时候六只里平均 {num(broad['fell_of_six'], 1)} 只一起跌，成交额是平时的 {num(min(volume), 1)} 到 {num(max(volume), 1)} 倍。断在后两环。</p>
{chain_table(d)}
<p class="hint">六只是 SPY、LQD、EMB、TIP、IEF、GLD。成交额只说明着急，说明不了方向，因为每一笔卖出都有人买。“结果”按计划里写死的线判。</p>

<h2>去掉那个月，为什么没用</h2>
<p>图上一行是一个月份。圆点是平时的窗口给的预测，菱形是去掉那个月以后的预测，离中间那条竖线越近越准。看两件事：圆点和菱形几乎挨在一起；它们离竖线却很远，两边都有。</p>
<div class="tabs" data-for="forecast"><button type="button" data-key="quarter">之后一个季度</button><button type="button" data-key="rest">再往后三个季度</button></div>
<figure><figcaption>预测的波动 ÷ 实际的波动</figcaption><div class="plot" id="forecast"></div></figure>
<p class="hint">绿线表示去掉以后更准，灰线表示更不准。仓位用跌之前那个月的，固定不动，只看波动，不看收益。</p>
<p>一个月只占窗口的十二分之一，去掉它，预测只动 {pc(abs(x['moved']))} 左右。而预测本来就差两到四成，差在后面来了新的事，不在这个月。2008 年 7 月的窗口说得太轻，是因为 9 月的雷曼；2016 年底说得太重，是因为 2017 年特别平静。</p>
<p>还有一层：反弹不等于平静。反弹的那几天本身就是大涨大跌，波动照样会聚在一起。</p>

<h2>最要紧的三次，规则一次也没碰到</h2>
<p>这三次在写计划之前就看过，所以没有算进上面的次数，单独放在这里。价格、持仓和亏损怎么拆，在 12 月 12 日那份事件回看里（G114）。</p>
{runs_table(d)}
<p class="hint">“去掉那个月会说”都是 2.1%，因为跌之前的仓位就是照 2.1% 定的。</p>
<p>2020 年 3 月最说明问题。窗口说一年波动 {num(run['usual'], 1)}%，之后一个季度真的是 {num(run['real_quarter'], 1)}%，几乎正好。要是去掉三月，预测只有 {num(run['without'], 1)}%，少说了一半还多。所以那年 4 月主体从 {pc(s.at[pd.Timestamp('2020-02-28'), 'invested_usual'])} 减到 {pc(s.at[pd.Timestamp('2020-03-31'), 'invested_usual'])}，对接下来的三个月是对的。窗口慢在再往后：后三个季度只有 {num(run['real_rest'], 1)}%，它还在说 {num(run['usual'], 1)}%。</p>
<p>有人会想把“一半”改成 45%，好把 2020 年 3 月圈进来。我不建议。这是照着一次事件改规则，而且那一次去掉以后预测差得更多。</p>
<figure><figcaption>每个月跌了多深，到调仓日赚回多少</figcaption><div class="plot" data-fig="falls"></div></figure>
<p class="hint">一个点是一个月，主体按 2.1% 的波动目标定仓，没扣交易成本。竖虚线是 0.61%，横虚线是一半。一半的月份最深跌不到 {num(dist['fall_pct_quantiles']['0.5'], 1)}%，四分之一跌过 0.61%；跌过的月份里，{pc(dist['won_back_share_of_those'])} 到调仓日赚回了一半以上。</p>

<h2>仓位会差多少</h2>
<p>平均只多买 {num(100 * (x['rule'] - x['usual']), 1)} 个百分点，从 {pc(x['usual'], 1)} 到 {pc(x['rule'], 1)}。普通的下跌，窗口本来就砍得不多：{x['cuts']} 次里中间值是砍 {pc(abs(x['cut']), 1)}，只有 {x['deep_cuts']} 次超过 10%。真正一下子砍掉一半的，是 2008 年秋天和 2020 年春天。2020 年那段规则没有动手，两条线重在一起。2008 年那段规则反而让仓位更小：去掉的月份要用更早的日子补，可 EMB 那时刚上市不到一年，没有更早的日子，九月那些天占的比重就从 11% 变成了 17%。</p>
<figure><figcaption>主体买了多少</figcaption><div class="plot" data-fig="size"></div></figure>
<p class="hint">每个调仓日收盘定的仓位。橙色虚线是一个错误价格造成的，下面单说。这里只画仓位：有这条规则的收益要等正式检验才能算，现在没有跑。</p>

<h2>学到了什么</h2>
<ul>
<li>“赚回多少”不能当解除警报的信号。方向倒是对的：没赚回来的 {fore['other_falls']} 个月，去掉以后只有 {pc(fore['other_better_without_share'])} 的时候更准，赚回来的有 {pc(fore['better_without_share'])}。可 {pc(fore['better_without_share'])} 也就是抛硬币，不值得为它改窗口。窗口记着大跌，大多数时候是有用的。</li>
<li>一年的窗口平均起来没有说得太重。赚回来的那些月份，预测除以实际的中间值是 {num(x['ratio'])}。主体实际的波动是一年 {pc(above['usual_window'], 2)}，比定的 2.1% 还高；照规则去掉那些月份，会到 {pc(above['with_the_rule'], 2)}。所以仓位并不是太小了。</li>
<li>这条路上先别再花检验次数。快慢两个速度的波动估计（IDEA-048）用在每只基金的权重上正式检验过，没有通过。这一次换一个办法，让整个底仓的窗口忘得快一点，也看不到用处。</li>
</ul>

<h2>顺带看到的，都没有检验</h2>
<h3>一个错误的铜价，让整个主体小了一年多</h3>
<p>第一次跑完，2015 年整年的仓位只有该有的一半。查下去，那年没有哪个市场出事，是铜 ETF（CPER）在 2014-12-04 有一个收盘价比前一天低 33%，当天没有成交，第二天又回来了。CPER 那时只占底仓 {pc(e['weight_of_CPER_before_it'], 1)}，却让主体在 {e['rebalances_smaller_by_over_5pct'][0]} 个调仓日上平均少买了 {pc(e['average_size_lost_in_them'])}，从 {small[0]:%Y-%m} 一直到 {small[1]:%Y-%m}。</p>
<p>毛病出在估风险的办法上。分配器会把 18 只基金的波动往它们的平均值拉一把，数据越乱拉得越狠，好处是不被样本里的巧合骗。可铜假跌 33%、又假涨 50%，平均值一下子抬高，拉的力度也从 {pc(good['pull'])} 变成 {pc(bad['pull'])}。短期国债基金 SHY 自己一年只动 {pc(good['shy_plain'], 1)}，被当成了 {pc(bad['shy_shrunk'])}。它是占得最多的一只，于是整个篮子看上去突然很危险。</p>
{false_price_table(d)}
<p class="hint">2014-12-31 这一个调仓日。后两种办法里，错误价格只影响铜自己，仓位几乎不动。</p>
<p>只看成绩单发现不了它：主体的夏普在原始价格上是 {num(recorded['sharpe'])}，去掉以后是 {num(core['sharpe'])}，错的那次反而好看一点，因为 2015 年主体在跌，少买碰巧少亏。把仓位画出来才看得见。</p>
<p>数据记录里 10 月就写下了规则：没有成交的收盘价不算价格。但新底仓的代码里还没有这一步。正式评审的数据检查会因为它报错，上一本底仓是人工放行的，价格并没有改。这条问题后来还从待办清单里掉了：它和另一个问题用了同一个编号，11 月那个解决，这个也跟着被划掉。我已经重新登记（ETF-KI-7），并建议在新底仓第一次跑之前补上；以后每个月用新价格定仓，同样会碰到。</p>
<h3>五类平分风险，国债其实分得少</h3>
<p>还是那一把“往平均值拉”。平时它也在把国债的波动说大，所以国债该承担 20% 的风险，按它自己的波动算平均只有 {pc(share['mean']['rates'])}，2020 年 3 月底只有 {pc(share['2020-03-31']['rates'])}。最能垫着的那一类，在最需要它的时候分得最少。</p>
<p>换一种估法，让每只基金用自己的波动，只把相关性往中间收，之后一个季度的预测误差从 {num(err['shrunk']['mean_error'], 2)} 降到 {num(err['own']['mean_error'], 2)}，{err['own']['months']} 个月里 {pc(err['own']['closer_than_shrunk'])} 更准，前一半和后一半年份差不多；再往后三个季度没有差别。代价是平均仓位从 {pc(e['mean_size']['shrunk'])} 升到 {pc(e['mean_size']['own'])}，实际波动从一年 {pc(calm['shrunk']['all_days'], 1)} 升到 {pc(calm['own']['all_days'], 1)}，离 2.1% 的目标更远。换句话说，把安静的基金看得太吵，现在等于一层没写出来的安全垫。这里只看了波动，没有看收益，是设计时可以考虑的一项，不是结论。</p>
<h3>主体的软肋更多在利率</h3>
<p>利率在涨的时候只占全部月份的 {pc(states['rates_rising']['share_of_all_months'])}，却占了跌得够深的月份的 {pc(states['rates_rising']['share_of_won_back'])} 到 {pc(states['rates_rising']['share_of_not_won_back'])}。五类资产里，怕利率涨的不止国债，通胀债、信用债和新兴债也怕。</p>
<h3>五类分散，没有比一点点股票多赚</h3>
<p>主体扣掉成本，一年比现金多赚 {pc(core['over_cash_a_year'], 2)}，波动 {pc(core['volatility'], 1)}。它对股票的敏感度是 {num(base['beta_of_the_core'])}。要是只拿 6% 的 SPY、其余放现金，一年也多赚 {pc(same['over_cash_a_year'], 2)}，波动只有 {pc(same['volatility'], 1)}。所以新底仓要比这好，得靠还没加进来的趋势和利差两个分仓。</p>

<h2>什么时候会失灵</h2>
<p>卡上写了四种失灵。“误差少了”是去掉那个月以后预测误差减少多少，越大越好，负数表示更不准。有两种看得到：利率在涨、VIX 还高的时候更没用。差别都很小，每格只有几个月，只能当描述。</p>
{failure_table(d)}

<h2>这些月份出现在什么时候</h2>
<p>赚回一半的 {months} 个月里，最多的是 {busy}。VIX 高、利率在涨的时候，跌得够深的月份更多。赚没赚回来，分别主要在 VIX 有没有落下来。</p>
{when_table(d)}
<p class="hint">这张表里没赚回来的是 {d['checks']['month_list']['numbers']['not_won_back']} 个月，包括事先看过的三个。下一张不算那三个，所以 VIX 突然跳高那一行差几个百分点。</p>

<h2>和已有的信号重不重</h2>
<p>规则挑出来的月份，和已经试过的几种“紧张状态”只重一部分。每格两个数，前一个是月内出现过，后一个是调仓日还在。VIX 还在高处跳着的，赚回来的里面只有 {pc(spike['won_back']['at_the_rebalance'])}，没赚回来的里面有 {pc(spike['not_won_back']['at_the_rebalance'])}。所以拿“VIX 回落”当第二个条件，多半是把同一件事说两遍。</p>
{overlap_table(d)}
<p class="hint">IDEA-090 的办法是少买四只慢的债券基金。照它买，这 {months} 个月平均砍仓 {pc(x['cut_090'], 1)}，不照它是 {pc(x['cut_now'], 1)}，两张卡想省的是同一笔里的一部分。只看仓位。</p>

<h2>主体自己走过的路</h2>
<p>这是规则要打败的对手，不是规则的收益。主体 2005 到 2025 年扣掉成本，夏普 {num(core['sharpe'])}，60/40 是 {num(mix['sharpe'])}。2022 年以后它是 {num(late['sharpe'])}，那一年股和债一起跌。它还没有加趋势和利差两个分仓。</p>
<div class="tabs" id="scales"><button type="button" data-scale="maxdd">最大回撤都是 10%</button><button type="button" data-scale="vol">波动率都是 10%</button></div>
<figure><figcaption>主体、60/40 和 SPY，同一把尺子</figcaption><div class="plot" id="history"></div></figure>
<p class="hint" id="scale-note"></p>
<div id="scale-table"></div>
<p class="hint">假设：每月最后一个交易日收盘定仓，下一个交易日起生效；每次交易扣 0.05%，佣金没算；60/40 每月调回，SPY 一直拿着，扣同样的成本；闲钱放国库券 ETF；夏普是比国库券多赚的部分除以波动。竖虚线是 2022 年，训练期到那里为止。</p>

<h2>两次跑的对照</h2>
<p>照计划跑的那一次，价格里混着那个错误的铜价。2015 年仓位假得太小，够得上“一个平常月”的下跌也就少算了几个月。去掉以后，准不准那一条从“说不准”变成“被推翻”；建议没有变，因为值不值钱那一条两次都差得远。</p>
{two_runs_table(d)}

<h2>每一个月</h2>
<details><summary>赚回一半以上的 {months} 个月</summary>{month_table(d, "won back")}</details>
<details><summary>跌得够深、没赚回一半的 {fore['other_falls'] + 3} 个月</summary>{month_table(d, "not won back")}</details>
<p class="hint">带 * 的三个月在写计划之前就看过，不算进次数。“六只里几只跌”按当时已经上市的算。“仓位”是前一个调仓日到这个调仓日。有规则时，单只 25% 的上限多碰到 {limits['cap_binds_only_with_rule']} 次，总仓位的上限没有碰到过。</p>

<h2>下一步</h2>
<ol>
<li>主管决定要不要关掉 IDEA-091。我建议关，不占检验次数。</li>
<li>底仓第一次跑之前，把“没有成交的收盘价不算价格”补进代码。这一步要动大家共用的部分，需要主管派活。</li>
<li>风险怎么估，是底仓第一次跑之前可以定的设计。要换就一次换好，算一次新的设计，不要等看了收益再换。</li>
</ol>
"""
    return shell.document("赚回一半的月份 · IDEA-091", body, data_for_page(d))


if __name__ == "__main__":
    out = HERE / "page.html"
    out.write_text(build(), encoding="utf-8")
    print(
        f"{out.name}: {out.stat().st_size / 1024:,.0f} KB", pd.Timestamp.today().date()
    )
