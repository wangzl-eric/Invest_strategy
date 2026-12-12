"""The charts of the one-standard proposal (G121), drawn from the saved evidence.

    PYTHONPATH=. python scripts/g121_one_standard_page.py figures            # two PNGs in docs/calibration/
    PYTHONPATH=. python scripts/g121_one_standard_page.py page --out <file>  # the interactive page (Chinese)

``scripts/g121_one_standard.py evidence`` writes the numbers first. The page holds the Plotly
library, about 4.6 MB, so it stays out of git. Its last chart re-reads the recorded base book.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g121_one_standard as g  # noqa: E402

TRIALS = ("1", "4", "13", "30")
LEVER_ZH = {
    "now": "原样：20 年，13 次试验",
    "trials_4": "只算 4 次试验",
    "trials_1": "只算 1 次试验",
    "history_2x": "历史加倍，或者多一个独立的市场",
    "history_43y": "43 年历史",
    "forward_1y": "再加 1 年纸上交易",
    "forward_5y": "再加 5 年纸上交易",
    "tier": "文献档：运气上限放到 20%",
    "better": "账本更好：真实夏普 0.6",
}
COLOR = {"signal": "#257de0", "gate": "#f47230", "book": "#00b894"}
RULE_COLOR = {
    "today": "#f2a600",
    "tier": "#ee7fac",
    "rule_a": "#8a8f98",
    "one": "#6a4ce2",
}
INK, MUTED, GRID = "#191919", "#666666", "#e8e8e8"
EDGES = (-0.2, 0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.70, 0.90, 1.4)


def load() -> Dict[str, Any]:
    return json.loads(g.OUT.with_suffix(".json").read_text())


def pooled(cells: List[Dict[str, Any]], rule: str, trials: str) -> List[List[float]]:
    """Simulated ideas of about the same skill in one dot: [own-part Sharpe, pass rate, ideas]."""
    out = []
    for lo, hi in zip(EDGES, EDGES[1:]):
        c = [x for x in cells if lo <= x["own"] < hi]
        if c:
            n = sum(x["n"] for x in c)
            out.append(
                [
                    sum(x["own"] * x["n"] for x in c) / n,
                    sum(x[rule][trials] * x["n"] for x in c) / n,
                    n,
                ]
            )
    return out


# ---------------------------------------------------------------------------
# PNG for the repo pages
# ---------------------------------------------------------------------------


def figures(ev: Dict[str, Any]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
            "font.size": 11,
            "axes.edgecolor": GRID,
            "axes.labelcolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
        }
    )
    cells = ev["operating"]["cells"]

    def style(ax: Any) -> None:
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)

    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), sharey=True)
    for ax, rule, title in (
        (axes[0], "today", "Today: the same skill, three different chances"),
        (axes[1], "one", "Proposed: one line for all three"),
    ):
        style(ax)
        for key, name in (
            ("gate", "switch (on/off)"),
            ("signal", "signal"),
            ("book", "book"),
        ):
            p = np.array(pooled(cells[key], rule, "1"))
            p = p[p[:, 0] <= 0.95]
            ax.plot(p[:, 0], 100 * p[:, 1], color=COLOR[key], lw=2, label=name)
            ax.scatter(
                p[:, 0],
                100 * p[:, 1],
                s=64,
                color=COLOR[key],
                edgecolor="white",
                lw=1.5,
                zorder=3,
            )
        if rule == "one":
            x = np.linspace(-0.05, 0.95, 60)
            years = ev["operating"]["years"]["book"]
            ax.plot(
                x,
                [100 * g.pass_probability(v, years, 1) for v in x],
                color=INK,
                lw=1.5,
                ls=(0, (6, 4)),
                label="the one formula",
                zorder=2,
            )
        ax.set_title(title, loc="left", fontsize=12.5, color=INK, pad=12)
        ax.set_xlabel(
            "skill of the idea: yearly return per unit of risk\nthat the simple alternative does not explain"
        )
        ax.set_ylim(0, 102)
        ax.set_yticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
        ax.axvline(0, color="#bbbbbb", lw=1)
        ax.legend(frameon=False, loc="lower right", labelcolor=INK)
    axes[0].set_ylabel("chance to pass, one trial counted")
    coin = ev["operating"]["cells"]["gate"][0]["today"]["1"]
    axes[0].annotate(
        f"a coin-flip switch\npasses {100 * ev['operating']['gate_today']['1']['coin|0.75|0.0'][0]:.0f}% to {100 * coin:.0f}%",
        (-0.035, 47),
        (-0.085, 62),
        color=INK,
        fontsize=10.5,
        arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8},
    )
    fig.text(
        0.01,
        0.005,
        "Simulated markets (UP-26, UP-29 and new gates). Each dot pools simulated ideas of about the same skill.",
        fontsize=9.5,
        color=MUTED,
    )
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    _save(fig, "skill")

    rows = [r for r in ev["base_book"]["table"] if r["trials"] == 13]
    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    style(ax)
    names = {
        "tier": "documented tier, length check follows",
        "one": "one standard",
        "today": "today",
        "rule_a": "rule A",
    }
    for k, name in names.items():
        x, y = [r["true_sharpe"] for r in rows], [100 * r[k] for r in rows]
        ax.plot(x, y, color=RULE_COLOR[k], lw=2.6 if k == "one" else 2, label=name)
        ax.scatter(x, y, s=46, color=RULE_COLOR[k], edgecolor="white", lw=1.2, zorder=3)
    for line, text in (
        (20, "20%, the pre-trial line until 2026-12-13"),
        (10, "10%, the line since then"),
    ):
        ax.axhline(line, color=MUTED, lw=1.5, ls=(0, (6, 4)), zorder=1)
        ax.text(1.005, line + 1.2, text, ha="right", color=MUTED, fontsize=10)
    ax.set_ylim(0, 92)
    ax.set_yticks(range(0, 91, 10), [f"{v}%" for v in range(0, 91, 10)])
    ax.set_xlabel(
        "true Sharpe over cash of the base book (unknown; the old book measured 0.52)"
    )
    ax.set_ylabel("chance to pass, 13 trials counted")
    ax.set_title(
        "What true Sharpe does a base book need to clear the pre-trial line?",
        loc="left",
        fontsize=12.5,
        color=INK,
        pad=12,
    )
    ax.legend(frameon=False, loc="upper left", labelcolor=INK)
    fig.text(
        0.01,
        0.005,
        f"Re-read of run {ev['base_book']['recorded']['run']}: {ev['base_book']['paths']:,} block-bootstrap paths of its "
        "recorded days. The new base book is not run.",
        fontsize=9.5,
        color=MUTED,
    )
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    _save(fig, "base_book")


def _save(fig: Any, name: str) -> None:
    path = g.OUT.with_name(f"{g.OUT.name}_{name}.png")
    fig.savefig(path, dpi=150, metadata={"Software": None})
    print(f"wrote {path.relative_to(g.repo_root())}")


# ---------------------------------------------------------------------------
# The interactive page
# ---------------------------------------------------------------------------

IDEA_ZH = {
    20: "美元走弱就买非美股票和新兴市场债",
    21: "VIX 跳升之后买股票",
    22: "持有期货贴水最深的商品",
    23: "油价下跌就买股票",
    24: "信用债和股票谁便宜就买谁",
    25: "股市对油价反应慢",
    26: "同一个月份的涨跌会重复",
    27: "买过去五年跌得多的国家股市",
    46: "国债拍卖前后的国债 ETF",
    48: "60/40 里股票那一半按趋势开关",
}


def _pct(x: float, d: int = 0) -> str:
    return f"{100 * x:.{d}f}%"


def table(
    head: Sequence[str], rows: Iterable[Sequence[Any]], wide: bool = False
) -> str:
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f'<div class="scroll"><table{" class=wide" if wide else ""}><thead><tr>'
        + "".join(f"<th>{h}</th>" for h in head)
        + f"</tr></thead><tbody>{body}</tbody></table></div>"
    )


def curves() -> Dict[str, Any]:
    """The recorded base book, SPY and the 60/40 on the two common scales, weekly points."""
    f = g._book_frame(g.OLD_BOOK)
    streams = {"book": f["book"], "mix": g.mix_monthly_reset(f), "spy": f["spy"]}
    out: Dict[str, Any] = {"vol": {}, "dd": {}, "table": []}
    week = f.index.to_period("W-FRI")
    last = ~week.duplicated(keep="last")
    out["dates"] = [str(d.date()) for d in f.index[last]]
    for key, x in streams.items():
        vol = float(x.std(ddof=1) * np.sqrt(g.TD))
        k_vol = 0.10 / vol
        lo, hi = 0.01, 20.0
        for _ in range(60):
            mid = (lo + hi) / 2
            deep = g.max_drawdown((f["cash"] + mid * x).to_numpy()) < -0.10
            lo, hi = (lo, mid) if deep else (mid, hi)
        for scale, k in (("vol", k_vol), ("dd", lo)):
            level = (1 + f["cash"] + k * x).cumprod()
            peak = level.cummax().clip(lower=1.0)
            under = (level / peak - 1).groupby(week).min()
            out[scale][key] = {
                "level": [round(float(v), 4) for v in level[last]],
                "under": [round(100 * float(v), 2) for v in under],
            }
        at10 = g.max_drawdown((f["cash"] + k_vol * x).to_numpy())
        excess = float(k_vol * x.mean() * g.TD)
        out["table"].append(
            {
                "key": key,
                "sharpe": float(x.mean() / x.std(ddof=1) * np.sqrt(g.TD)),
                "vol": vol,
                "k_vol": k_vol,
                "excess_vol": excess,
                "dd_vol": at10,
                "calmar": excess / abs(at10),
                "k_dd": lo,
                "excess_dd": float(lo * x.mean() * g.TD),
            }
        )
    return out


def page(ev: Dict[str, Any], out: Path) -> None:
    from plotly.offline import get_plotlyjs

    o, b = ev["operating"], ev["base_book"]
    r0 = b["recorded"]
    cur = curves()
    rows13 = {r["true_sharpe"]: r for r in b["table"] if r["trials"] == 13}
    at = {round(s, 2): r for s, r in rows13.items()}
    coin_lo = o["gate_today"]["1"]["coin|0.75|0.0"][0]
    coin_hi = o["gate_today"]["1"]["coin|0.5|0.0"][0]
    need = b["needed"]
    luck = next(x for x in ev["luck"] if x["trials"] == 13)
    z = b["noise"]
    seen, won, now = z["measured"], z["measured"]["when_passed"], z["levers"][0]

    skill = {
        rule: {k: {n: pooled(o["cells"][k], rule, n) for n in TRIALS} for k in COLOR}
        for rule in ("today", "one")
    }
    xs = [round(-0.1 + 0.02 * i, 2) for i in range(71)]
    formula = {
        n: [round(g.pass_probability(x, o["years"]["book"], int(n)), 4) for x in xs]
        for n in TRIALS
    }
    last = []
    for t in ev["trials_reread"]:
        if t["row"] in IDEA_ZH:
            p = t["written"] if t["written"] is not None else t["computed"]["0.03"]
            last.append(
                {
                    "name": IDEA_ZH[t["row"]],
                    "date": t["date"],
                    "p": p,
                    "lo": t["computed"]["0.02"] if t["written"] is None else p,
                    "hi": t["computed"]["0.05"] if t["written"] is None else p,
                    "written": t["written"] is not None,
                    "verdict": t["verdict"],
                    "reading": t["reading"],
                    "why": f"{t['claim_p']:.3f} × {t['count']} = {min(1, t['p_times_trials']):.2f}",
                    "t": t["t"],
                }
            )
    book = {
        str(n): {
            k: [
                [round(r["true_sharpe"], 3), r[k]]
                for r in b["table"]
                if r["trials"] == n
            ]
            for k in ("tier", "one", "one_doc", "today", "rule_a")
        }
        for n in g.BOOK_TRIALS
    }
    data = {
        "skill": skill,
        "xs": xs,
        "formula": formula,
        "last": last,
        "book": book,
        "curves": {k: cur[k] for k in ("dates", "vol", "dd")},
        "noise": [dict(x, name=LEVER_ZH[x["lever"]]) for x in z["levers"]],
    }

    shield = next(t for t in ev["trials_reread"] if t["row"] == 48)
    stop20 = sum(x["p"] < 0.20 for x in last)
    stop10 = sum(x["p"] < 0.10 for x in last)
    same = sum(t["verdict"] == t["reading"] for t in ev["trials_reread"])
    half = at[0.5]
    name = {"book": "老底仓（2026-11-04 那次回测）", "mix": "60/40", "spy": "SPY 买入持有"}

    def skill_rows() -> List[List[str]]:
        out_ = []
        for label, kind, key in (
            ("瞎猜的开关，一半时间开着", "gate", "coin|0.5|0.0"),
            ("瞎猜的开关，四分之三时间开着", "gate", "coin|0.75|0.0"),
        ):
            for rule, w in (("gate_today", "现在"), ("gate_one", "新标准")):
                out_.append([label, w] + [_pct(o[rule][n][key][0], 1) for n in TRIALS])
        for label, a in (("没本事的信号", "signal"), ("没本事的账本", "book")):
            for rule, w in (("today", "现在"), ("one", "新标准")):
                out_.append(
                    [label, w]
                    + [_pct(o[f"{a}_{rule}"][n]["0.0"][0], 1) for n in TRIALS]
                )
        for label, a in (("真信号（IC 0.03）", "signal"), ("真账本（IC 0.05）", "book")):
            ic = "0.03" if a == "signal" else "0.05"
            for rule, w in (("today", "现在"), ("one", "新标准")):
                out_.append(
                    [label, w] + [_pct(o[f"{a}_{rule}"][n][ic][0], 1) for n in TRIALS]
                )
        return out_

    rule_names = (
        ("today", "现在的规则（新想法档）"),
        ("tier", "文献档，长度检查也跟着放松"),
        ("rule_a", "规则 A（未生效）"),
        ("one", "新标准"),
        ("one_doc", "新标准，文献支持的想法运气上限放到 20%"),
    )
    parts = [
        f"""<h1>一个标准：信号、开关、底仓用同一把尺</h1>
<p class="sub">提案，等你决定。G121 · {ev['made']} · 没有改任何门槛，没有跑任何正式试验</p>
<section><h2>结论</h2>
<p><b>现在确实是双标，而且不止一个方向。</b>开关太松：完全瞎猜的开关，只试一次就有 {_pct(coin_lo)} 到 {_pct(coin_hi)} 的机会过关。底仓在“是不是运气”这一问上太严：算 13 次试验时，没本事的账本混过这一问的机会，比没本事的信号低大约 {luck['any_signal_or_gate'] / luck['any_book_novel']:.0f} 倍。</p>
<p><b>建议：所有想法只问同样的四个问题。</b>同样的本事，过关机会就一样。在模拟市场里，算 13 次试验时，没本事的账本混过去的机会和现在差不多（{_pct(o['book_one']['13']['0.0'][0], 1)} 对 {_pct(o['book_today']['13']['0.0'][0], 1)}），真有本事的账本过关机会翻倍（{_pct(o['book_one']['13']['0.05'][0])} 对 {_pct(o['book_today']['13']['0.05'][0])}）。只算 1 次试验时，新标准对没本事的账本更松（{_pct(o['book_one']['1']['0.0'][0], 1)} 对 {_pct(o['book_today']['1']['0.0'][0], 1)}）。</p>
<p><b>它救不了老底仓。</b>老底仓在现在的规则、文献档、规则 A 和新标准下都过不了。一本表现像它的新底仓，如果真实夏普是 0.5，新标准下的过关机会是 {_pct(half['one'])}：低于原来的 20% 线，高于 12 月 13 日起的 10% 线。现在的规则下是 {_pct(half['today'])}，两条线都不到。</p>
<p><b>你说得对，噪音太大。</b>真实夏普 0.5 的账本，二十年量出来从 {seen['low']:.2f} 到 {seen['high']:.2f} 都正常。降低事前线只是让更多想法去试，不会让真的更容易过关。真正有用的是更长或更宽的数据、少试几个版本、把账本本身做得更好（图 4）。</p>
<p class="ask"><b>要你定的一件事：</b>用不用这一个标准？可以回“采用”（我的建议）、“采用，保留文献档”，或者“维持现状”。你点头之后才会改配置，由你批准合并。</p>
"""
        + table(
            ["数字从哪来", "性质", "什么时候做的", "数据到"],
            [
                [
                    "图 1",
                    "模拟市场，不是真数据",
                    f"旧模拟 11-17 到 12-07，开关是 {ev['made'][5:]} 新做的",
                    "不适用",
                ],
                ["图 2", "重读已记录试验的保存结果，没有新回测", ev["made"], "2025-03 到 2025-09"],
                [
                    "图 3",
                    f"重读老底仓 {r0['run']}，把它的交易日打乱重排 {b['paths']:,} 次",
                    f"回测 2026-11-04，重读 {ev['made']}",
                    r0["to"],
                ],
                [
                    "图 4",
                    "同图 3 的重排，再把历史加长或改试验次数",
                    f"回测 2026-11-04，重读 {ev['made']}",
                    r0["to"],
                ],
                ["图 5", "重读老底仓保存的日收益", f"回测 2026-11-04，重读 {ev['made']}", r0["to"]],
                ["新底仓", "只有设计，没有跑", "没跑", "没跑"],
            ],
        )
        + "</section>",
        """<section><h2>图 1　同样的本事，过关机会差多少</h2>
<p>横轴是这个想法真正的本事：扣掉“简单替代品”之后，每承担一份风险一年能多赚多少。纵轴是过关机会。看左图三条线离得多远，再看右图它们是不是合成一条。</p>
<div class="btns" data-chart="skill"></div><div id="skill" class="plot tall"></div>
<p class="note">每个点把本事差不多的模拟想法合在一起。虚线是事前估计过关机会的公式。</p>"""
        + table(["想法", "标准"] + [f"算 {n} 次试验" for n in TRIALS], skill_rows())
        + """<p>为什么瞎猜的开关能过：现在比的是最差的那些月份，并且把两本账调到同样的波动。开关一半时间空仓，平均仓位低，最差的月份自然亏得少，这不是本事。把对照组也放到同样的平均仓位，这个好处就消失了。</p></section>""",
        f"""<section><h2>图 2　最近十次试验：20% 线和 10% 线各会挡下几个</h2>
<p>20% 线（12 月 13 日以前）会挡下 {stop20} 个，10% 线（12 月 13 日起，只管新想法）挡下 {stop10} 个。十个最后都没过，所以在这十次里，20% 线能省下 {stop20} 次试验，没有错过任何东西。</p>
<div id="last" class="plot"></div>
<p class="note">实心点是事前写下的概率，空心点是现在按 IC 0.03 补算的。灰线是假设 IC 从 0.02 到 0.05 时概率的范围：这个数很依赖你假设它有多强。</p>"""
        + table(
            [
                "日期",
                "想法",
                "事前过关机会",
                "20% 线",
                "10% 线",
                "当时结果",
                "新标准会怎么说",
                "运气：p × 试验次数（要 ≤ 0.067）",
            ],
            [
                [
                    x["date"][5:],
                    x["name"],
                    _pct(x["p"]) + ("（写下的）" if x["written"] else "（补算）"),
                    "跑" if x["p"] >= 0.2 else "<b>挡下</b>",
                    "跑" if x["p"] >= 0.1 else "<b>挡下</b>",
                    "没过" if x["verdict"] == "FAIL" else "过",
                    "没过" if x["reading"] == "FAIL" else "过",
                    x["why"],
                ]
                for x in last
            ],
            wide=True,
        )
        + f"""<p>把全部 {len(ev['trials_reread'])} 次有结论的试验都这样重读，{same} 次和当时的结论一样。不一样的是久期利差信号：当时过了，新标准下差一点（阿尔法 t 1.55，要 1.645）。它在 12 月 1 日起生效的规则下也一样过不了。已记录的结论不改。</p>
<p>要说清楚的一点：60/40 的趋势开关（最后一行）按它申报的 4 次试验算，运气这一问能过（{shield['claim_p']:.3f} × {shield['declared']} = {shield['claim_p'] * shield['declared']:.3f}）；按“计数只升不降”的 {shield['count']} 次算就过不了。所以“计数不降”这一条对它是决定性的。</p></section>""",
        """<section><h2>图 3　底仓要有多高的真实夏普才过线</h2>
<p>真实夏普没人知道；老底仓在历史上量出来是 0.52。看每条线在哪里穿过 20% 和 10%。</p>
<div class="btns" data-chart="book"></div><div id="book" class="plot"></div>
<p class="note">一本表现像老底仓的账本：21 天一段，打乱重排它的历史，再把平均收益调到横轴的夏普。所有检查都算进去。</p>"""
        + table(
            ["标准", "真实夏普 0.4", "0.5", "0.6", "0.7", "过 20% 线要", "过 10% 线要"],
            [
                [w]
                + [_pct(at[s][k], 1) for s in (0.4, 0.5, 0.6, 0.7)]
                + [
                    "到不了"
                    if need[f"{k}|13|{line}"] is None
                    else f"{need[f'{k}|13|{line}']:.2f}"
                    for line in ("0.20", "0.10")
                ]
                for k, w in rule_names
            ],
            wide=True,
        )
        + f"""<p>规则 A 有一条要求：60/40 最差的那些月份里，底仓平均不能亏。老底仓在那些月份平均每月亏 {abs(100 * r0['rule_a']['worst_months']):.2f}%（扣掉现金利息）。这是它的脾气，夏普再高也改不了，所以像它的账本几乎过不了规则 A。</p></section>""",
        f"""<section><h2>图 4　噪音大的时候，什么管用</h2>
<p>同一本账本（真实夏普 {z['true_sharpe']}，算 13 次试验），每次只改一样东西。实心点是它的过关机会，空心点是一本什么都不多赚的账本。看实心点往右走多远，同时空心点有没有跟着走。</p>
<div class="btns" data-chart="noise"></div><div id="noise" class="plot"></div>
<p class="note">空心点往右走，说明门槛变松了，运气也更容易进来。</p>"""
        + table(
            ["改什么", "交易日", "试验次数", "新标准：真的", "没本事的", "现在的规则：真的", "没本事的"],
            [
                [LEVER_ZH[x["lever"]], f"{x['sessions']:,}", x["trials"]]
                + [
                    _pct(x[k], 1)
                    for k in ("one", "one_worthless", "today", "today_worthless")
                ]
                for x in z["levers"]
            ],
            wide=True,
        )
        + f"""<p>想要五成把握，新标准下这样一本账本要 {z['years_for_even_chance']['13']:.0f} 年数据（算 13 次试验），只算 1 次要 {z['years_for_even_chance']['1']:.0f} 年。</p>
<h3>噪音在每一步做了什么</h3>"""
        + table(
            ["步骤", "噪音在这里做什么", "这本账本的数字"],
            [
                [
                    "EDA 预看",
                    "真的效应，在训练期里常常看不出来",
                    f"{z['look_years']:.0f} 年训练期，{_pct(z['look'])} 的机会看得出",
                ],
                [
                    "事前线",
                    "它读的是“跑了能过的机会”；噪音让真账本的这个数也很低",
                    f"新标准 {_pct(now['one'])}，现在的规则 {_pct(now['today'])}",
                ],
                [
                    "只跑一次",
                    "量出来的夏普 = 真实夏普 ± 运气",
                    f"20 次里 19 次落在 {seen['low']:.2f} 到 {seen['high']:.2f}",
                ],
                [
                    "过关检查",
                    "门槛高，真的进不来；门槛低，运气混进来",
                    f"真的 {_pct(now['one'], 1)}，没本事的 {_pct(now['one_worthless'], 1)}",
                ],
                [
                    "过关之后",
                    "能过的都是运气好的那几次，数字会虚高",
                    f"过关时平均量到 {won['one']:.2f}，真实只有 {z['true_sharpe']}",
                ],
            ],
        )
        + """<h3>纸上交易能帮多少</h3>
<p>新数据没有被挑选过，所以最干净，但是很慢。</p>"""
        + table(
            ["单看纸上交易", "真账本（夏普 0.5）过关", "真账本到头来是亏的", "没收益的账本到头来是赚的"],
            [
                [
                    f"{x['years']} 年",
                    _pct(x["real_passes"]),
                    _pct(x["real_loses"]),
                    _pct(x["worthless_gains"]),
                ]
                for x in z["forward_alone"]
            ],
        )
        + """</section>""",
        """<section><h2>图 5　被判的是什么：老底仓的收益曲线</h2>
<p>老底仓持有 18 只 ETF，分五类（股票、国债、抗通胀债、信用债、商品）。每只的权重 = 让五类风险相等的权重 × 趋势系数（0 到 1）× 杠杆（目标波动 10%，总仓位不超过 1.5 倍）；被趋势系数减掉的部分放现金。直觉是：五类资产各有各的坏日子，所以不押一类；趋势负责在长跌里减仓。</p>
<div class="btns" data-chart="curves"></div><div id="curves" class="plot tall"></div>
<p class="note">纵轴：1 元的增长，对数刻度；下图是从高点回落多少。每周一个点，回落取当周最深。老底仓已扣佣金（IBKR 阶梯价）和每笔 5 个基点滑点，每月调仓，次日开盘成交，只用前一天收盘以前的数据。SPY 和 60/40（SPY 60%、IEF 40%，月末调回）不扣费用。</p>"""
        + table(
            [
                "",
                "夏普",
                "原本的波动",
                "都调到 10% 波动：年超额",
                "最大回撤",
                "超额 ÷ 回撤",
                "倍数",
                "都调到最大回撤 10%：年超额",
                "倍数",
            ],
            [
                [
                    name[x["key"]],
                    f"{x['sharpe']:.2f}",
                    _pct(x["vol"], 1),
                    _pct(x["excess_vol"], 1),
                    _pct(x["dd_vol"], 1),
                    f"{x['calmar']:.2f}",
                    f"{x['k_vol']:.2f}",
                    _pct(x["excess_dd"], 1),
                    f"{x['k_dd']:.2f}",
                ]
                for x in cur["table"]
            ],
            wide=True,
        )
        + """<p>超额是比现金多赚的部分。老底仓调到 10% 波动要放大 4 倍，平均总仓位约 1.9 倍，超过 1.5 倍的上限，做不到；这里只用来比较。</p></section>""",
        """<section><h2>新标准是什么</h2>
<p>步骤对谁都一样：先写清楚为什么赚钱，再看数据（EDA），再写下过关机会，只跑一次，然后问四个问题。</p>"""
        + table(
            ["问题", "过关线（大家一样）", "信号", "开关", "账本（含底仓）"],
            [
                ["1 是不是运气？", "p × 已试次数 ≤ 6.7%", "预测力（IC）", "开关带来的好处", "简单替代品解释不了的收益"],
                [
                    "2 比我本来就能拿的多什么？",
                    "扣成本后阿尔法 t ≥ 1.645",
                    "比同一批 ETF 的等权、反波动、动量",
                    "比不装开关的同一本账",
                    "比 SPY、IEF、自己那些 ETF 的等权（60/40 包含在内）",
                ],
                ["3 成本翻倍还领先吗？", "是", "是", "是", "是"],
                [
                    "4 亏得受得了吗？",
                    "同样波动下，最大回撤不超过替代品的 1.25 倍",
                    "只展示",
                    "比不装开关的同一本账",
                    "比 60/40",
                ],
            ],
            wide=True,
        )
        + """<p>开关和账本可以事先声明“我是来少亏的”，而不是“我是来多赚的”。那第 1 问看最差的月份，对照组放在同样的平均仓位；第 2 问只要求没有明显把收益让掉。每次试验和每次数据预看都至少加一次计数，计数只升不降。</p></section>""",
        f"""<section><h2>观察（看到了，没有检验）</h2><ul>
<li>“数据预看”反而会降低门槛。国债拍卖那个信号，记录的调整后 p 是 0.035；如果把六次预看都当普通试验算，是 0.212。当时它因为别的检查没过，结论不受影响。</li>
<li>两个趋势开关在最差月份里确实择时择对了：把开关的时间路径整体挪开，400 次里几乎没有一次比原来的好。但它们不多赚钱，只是少亏。</li>
<li>老底仓的好坏取决于拿什么比。只和 SPY、等权比，它过运气这一关（0.040）；加上 IEF 就不过（{r0['p_times']['10']:.2f}）。它的长处里有不少就是持有国债。</li>
<li>DSR 用的“N 次里最好的一次”公式比精确值高，等于多要 0.05 的夏普。</li>
</ul></section>""",
    ]
    js = """
const D = JSON.parse(document.getElementById('data').textContent);
const INK='#191919', MUTED='#666666', GRID='#e8e8e8';
const C={signal:'#257de0',gate:'#f47230',book:'#00b894'};
const N={signal:'信号',gate:'开关',book:'账本'};
const R={tier:['文献档，长度检查跟着放松','#ee7fac','solid'],one:['新标准','#6a4ce2','solid'],one_doc:['新标准，文献档上限 20%','#6a4ce2','dot'],today:['现在的规则','#f2a600','solid'],rule_a:['规则 A（未生效）','#8a8f98','solid']};
const phone=()=>window.innerWidth<640;
const base=(h)=>({height:h,dragmode:phone()?false:'zoom',margin:{l:48,r:14,t:30,b:60},paper_bgcolor:'#fff',plot_bgcolor:'#fff',font:{family:'-apple-system,"PingFang SC","Microsoft YaHei",sans-serif',size:13,color:INK},hoverlabel:{bgcolor:'#fff',bordercolor:'#ccc',font:{color:INK}},legend:{orientation:'h',y:-0.2,x:0}});
const ax=(t,e)=>Object.assign({title:{text:t,font:{color:MUTED,size:12}},gridcolor:GRID,zeroline:false,tickfont:{color:MUTED}},e||{});
const cfg={responsive:true,displaylogo:false,displayModeBar:phone()?false:'hover',modeBarButtonsToRemove:['lasso2d','select2d','autoScale2d']};
function skill(n){
  const T=[], p=phone();
  ['today','one'].forEach((rule,i)=>{
    const a=i?{xaxis:'x2',yaxis:'y2'}:{};
    ['gate','signal','book'].forEach(k=>{const d=D.skill[rule][k][n];
      T.push(Object.assign({x:d.map(v=>v[0]),y:d.map(v=>v[1]),customdata:d.map(v=>v[2]),mode:'lines+markers',name:N[k],legendgroup:k,showlegend:!i,line:{color:C[k],width:2},marker:{size:9,color:C[k],line:{color:'#fff',width:1.5}},hovertemplate:N[k]+'<br>本事 %{x:.2f}<br>过关机会 %{y:.0%}<br>模拟了 %{customdata} 个<extra></extra>'},a));});
    if(i)T.push(Object.assign({x:D.xs,y:D.formula[n],mode:'lines',name:'事前公式',line:{color:INK,width:1.5,dash:'dash'},hovertemplate:'公式<br>本事 %{x:.2f}<br>过关机会 %{y:.0%}<extra></extra>'},a));
  });
  const L=base(p?760:470), yr={range:[0,1.02],tickformat:'.0%'}, xr={range:[-0.12,1.3]}, xt='本事：替代品解释不了的年夏普';
  L.xaxis=ax(p?'':xt,Object.assign({domain:p?[0,1]:[0,.47],anchor:'y'},xr)); L.yaxis=ax('过关机会',Object.assign({domain:p?[.57,1]:[0,1]},yr));
  L.xaxis2=ax(xt,Object.assign({domain:p?[0,1]:[.53,1],anchor:'y2'},xr)); L.yaxis2=ax(p?'过关机会':'',Object.assign({domain:p?[0,.43]:[0,1],anchor:'x2'},yr));
  const tt=(t,x,y)=>({text:t,xref:'paper',yref:'paper',x:x,y:y,xanchor:'left',yanchor:'bottom',showarrow:false,font:{size:14,color:INK}});
  L.annotations=[tt('现在：三条线',0,1.01),tt('新标准：一条线',p?0:.53,p?.44:1.01)]; if(p)L.legend.y=-0.1;
  Plotly.react('skill',T,L,cfg);
}
function book(n){
  const T=Object.keys(R).map(k=>{const d=D.book[n][k];return {x:d.map(v=>v[0]),y:d.map(v=>v[1]),mode:'lines+markers',name:R[k][0],line:{color:R[k][1],width:k==='one'?3:2,dash:R[k][2]},marker:{size:8,color:R[k][1],line:{color:'#fff',width:1.5}},hovertemplate:R[k][0]+'<br>真实夏普 %{x:.2f}<br>过关机会 %{y:.1%}<extra></extra>'};});
  const L=base(phone()?520:470); L.xaxis=ax('底仓的真实夏普（比现金）',{range:[.18,1.03]}); L.yaxis=ax('过关机会',{range:[0,.95],tickformat:'.0%'});
  L.shapes=[.2,.1].map(y=>({type:'line',xref:'paper',x0:0,x1:1,y0:y,y1:y,layer:'below',line:{color:MUTED,width:1.5,dash:'dash'}}));
  L.annotations=[[.2,'20% 线，以前'],[.1,'10% 线，现在']].map(a=>({text:a[1],xref:'paper',x:1,xanchor:'right',y:a[0],yanchor:'bottom',showarrow:false,font:{size:12,color:MUTED}}));
  if(phone())L.legend.y=-0.2;
  Plotly.react('book',T,L,cfg);
}
function last(){
  const d=D.last.slice().reverse(), y=d.map(v=>v.date.slice(5)+'  '+v.name), T=[];
  d.forEach((v,i)=>T.push({x:[v.lo,v.hi],y:[y[i],y[i]],mode:'lines',line:{color:'#c9c9c9',width:5},hoverinfo:'skip',showlegend:false}));
  T.push({x:d.map(v=>v.p),y:y,mode:'markers+text',text:d.map(v=>Math.round(v.p*100)+'%'),textposition:'top center',textfont:{size:11,color:INK},cliponaxis:false,showlegend:false,marker:{size:12,color:d.map(v=>v.written?'#257de0':'#fff'),line:{color:'#257de0',width:2.5}},customdata:d.map(v=>[v.written?'事前写下的':'现在补算，假设 IC 0.03',v.verdict==='FAIL'?'没过':'过',v.why]),hovertemplate:'%{y}<br>过关机会 %{x:.1%}（%{customdata[0]}）<br>当时结果：%{customdata[1]}<br>运气 %{customdata[2]}<extra></extra>'});
  const L=base(560); L.margin.l=phone()?150:270; L.margin.t=40; L.xaxis=ax('事前过关机会',{range:[0,.72],tickformat:'.0%'}); L.yaxis={tickfont:{size:phone()?10:12.5,color:INK},gridcolor:'#f3f3f3',automargin:false,ticklabelposition:'outside'};
  if(phone()){L.yaxis.tickvals=y;L.yaxis.ticktext=d.map(v=>v.name.length>10?v.name.slice(0,10)+'<br>'+v.name.slice(10):v.name);}
  L.shapes=[.2,.1].map(x=>({type:'line',yref:'paper',y0:0,y1:1,x0:x,x1:x,layer:'below',line:{color:MUTED,width:1.5,dash:'dash'}}));
  L.annotations=[[.2,phone()?'20%':'20% 线，以前','left'],[.1,phone()?'10%':'10% 线，现在','right']].map(a=>({text:a[1],yref:'paper',y:1.01,yanchor:'bottom',x:a[0],xanchor:a[2],showarrow:false,font:{size:12,color:MUTED}}));
  Plotly.react('last',T,L,cfg);
}
function noise(k){
  const d=D.noise.slice().reverse(), y=d.map(v=>v.name), T=[];
  d.forEach((v,i)=>T.push({x:[v[k+'_worthless'],v[k]],y:[y[i],y[i]],mode:'lines',line:{color:'#d5d5d5',width:4},hoverinfo:'skip',showlegend:false}));
  T.push({x:d.map(v=>v[k+'_worthless']),y:y,mode:'markers',name:'没本事的账本',marker:{size:11,color:'#fff',line:{color:MUTED,width:2}},hovertemplate:'%{y}<br>没本事的账本 %{x:.1%}<extra></extra>'});
  T.push({x:d.map(v=>v[k]),y:y,mode:'markers+text',name:'真账本（夏普 0.5）',text:d.map(v=>Math.round(v[k]*100)+'%'),textposition:'middle right',textfont:{size:12,color:INK},cliponaxis:false,marker:{size:13,color:'#00b894',line:{color:'#fff',width:1.5}},hovertemplate:'%{y}<br>真账本 %{x:.1%}<extra></extra>'});
  const L=base(500); L.margin.l=phone()?132:250; L.xaxis=ax('过关机会',{range:[-0.01,.62],tickformat:'.0%'}); L.yaxis={tickfont:{size:phone()?11:13,color:INK},gridcolor:'#f3f3f3'};
  if(phone()){L.yaxis.tickvals=y;L.yaxis.ticktext=d.map(v=>v.name.length>9?v.name.slice(0,9)+'<br>'+v.name.slice(9):v.name);}
  Plotly.react('noise',T,L,cfg);
}
function curves(s){
  const W={book:['老底仓','#00b894',2.5],mix:['60/40',INK,2],spy:['SPY 买入持有','#8a8f98',2]}, T=[];
  Object.keys(W).forEach(k=>{const d=D.curves[s][k];
    T.push({x:D.curves.dates,y:d.level,name:W[k][0],mode:'lines',line:{color:W[k][1],width:W[k][2]},hovertemplate:W[k][0]+' %{y:.2f}<extra></extra>'});
    T.push({x:D.curves.dates,y:d.under,yaxis:'y2',name:W[k][0],showlegend:false,mode:'lines',line:{color:W[k][1],width:1.3},hovertemplate:W[k][0]+' %{y:.1f}%<extra></extra>'});});
  const L=base(phone()?600:560); L.hovermode='x unified';
  L.xaxis={anchor:'y2',gridcolor:GRID,tickfont:{color:MUTED}}; L.yaxis=ax('1 元的增长（对数刻度）',{domain:[.36,1],type:'log',dtick:'D2'}); L.yaxis2=ax('从高点回落 %',{domain:[0,.28]});
  L.legend.y=-0.1; Plotly.react('curves',T,L,cfg);
}
const B={skill:[skill,[['1','算 1 次试验'],['4','4 次'],['13','13 次'],['30','30 次']],'1'],book:[book,[['10','算 10 次试验'],['13','13 次'],['21','21 次']],'13'],noise:[noise,[['one','新标准'],['today','现在的规则']],'one'],curves:[curves,[['vol','都调到 10% 波动'],['dd','都调到最大回撤 10%']],'vol']};
document.querySelectorAll('.btns').forEach(el=>{const c=B[el.dataset.chart];
  c[1].forEach(v=>{const b=document.createElement('button');b.type='button';b.textContent=v[1];b.setAttribute('aria-pressed',v[0]===c[2]);b.onclick=()=>{c[2]=v[0];el.querySelectorAll('button').forEach(q=>q.setAttribute('aria-pressed',q===b));c[0](v[0]);};el.appendChild(b);});});
const all=()=>{Object.values(B).forEach(c=>c[0](c[2]));last();}; all();
let was=phone(); window.addEventListener('resize',()=>{if(phone()!==was){was=phone();all();}});
"""
    css = """
:root{color-scheme:light}*{box-sizing:border-box}
body{margin:0;background:#f6f6f4;color:#191919;font:16px/1.65 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
main{max-width:980px;margin:0 auto;padding:20px 16px 60px}
h1{font-size:26px;line-height:1.3;margin:8px 0 4px}h2{font-size:19px;margin:0 0 8px}
.sub,.note{color:#666;font-size:13.5px}.ask{border-left:4px solid #6a4ce2;padding:2px 0 2px 12px;margin-top:14px}h3{font-size:16px;margin:16px 0 4px}section{background:#fff;border-radius:10px;padding:18px 18px 14px;margin:16px 0}
p{margin:0 0 10px}ul{margin:0;padding-left:20px}li{margin:0 0 8px}
.scroll{overflow-x:auto;margin:10px 0}table{border-collapse:collapse;font-size:13.5px;line-height:1.45;width:100%}
table.wide{min-width:760px}th,td{text-align:left;vertical-align:top;padding:7px 9px;border-bottom:1px solid #e8e8e8;font-variant-numeric:tabular-nums}
th{color:#666;font-weight:600}td:first-child,th:first-child{min-width:4.6em}.plot{width:100%;min-height:440px}
.btns{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.btns button{font:inherit;font-size:13.5px;padding:6px 12px;border:1px solid #ccc;border-radius:8px;background:#fff;color:#191919;cursor:pointer}
.btns button[aria-pressed=true]{background:#191919;color:#fff;border-color:#191919}
"""
    doc = (
        '<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape('一个标准：信号、开关、底仓用同一把尺（G121 提案）')}</title><style>{css}</style>"
        f"<script>{get_plotlyjs()}</script></head><body><main>{''.join(parts)}</main>"
        f'<script type="application/json" id="data">{json.dumps(data, ensure_ascii=False)}</script>'
        f"<script>{js}</script></body></html>"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc)
    print(f"wrote the page, {out.stat().st_size / 1e6:.1f} MB")


def main(argv: Optional[Sequence[str]] = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("figures", help="the two PNGs")
    p = sub.add_parser("page", help="the interactive page")
    p.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    if args.cmd == "figures":
        figures(load())
    else:
        page(load(), args.out)


if __name__ == "__main__":
    main()
