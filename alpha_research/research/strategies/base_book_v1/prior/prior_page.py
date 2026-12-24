# 2026-12-13: created by researcher ml-lit-basis (owner decisions DX126, DX130, DX131; theme base-book).
"""prior.html, the interactive page in Chinese for the owner, and prior.png, the static figure of the proposal.

    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/prior/prior_page.py

Run prior.py first: every number is read from its prior_read.json and inputs.csv.gz. One file, no network.
"""

from __future__ import annotations

import base64
import gzip
import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

plt.switch_backend("Agg")
HERE = Path(__file__).resolve().parent
INK, MUTED, GRID = "#1f2937", "#6b7280", "#e7e7e7"
DOC, NOVEL, NOW, THEN = "#0f9d8a", "#c026d3", "#b42318", "#94a3b8"
STREAMS = {
    "old_book": ("旧版底仓", "#000000", 2.2),
    "sixty_forty": ("60/40", "#D55E00", 1.6),
    "spy": ("SPY 买入持有", "#0072B2", 1.4),
}
TIER = {"documented": ("文献档", DOC), "novel": ("新想法档", NOVEL)}
TD = 252


def pc(x: float, digits: int = 0) -> str:
    return f"{100 * x:.{digits}f}%".replace("-", "−")


def chance(x: float) -> str:
    """A probability the way a reader says it."""
    if x < 0.001:
        return "不到 0.1%"
    return pc(x, 1) if x < 0.1 else pc(x, 0)


def num(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}".replace("-", "−")


def kind(cell: Any) -> str:
    """The class of a table cell: a number, a date or words."""
    text = re.sub(r"<[^>]+>", "", str(cell))
    if re.fullmatch(r"[−+]?[\d.,]+%?( 倍)?", text):
        return "n"
    return "d" if re.fullmatch(r"\d{4}-\d\d-\d\d", text) else ""


def whole_dates(x: Any) -> str:
    """A date in a cell never breaks over two lines (text only, not inside a tag)."""
    return re.sub(
        r"\d{4}-\d\d(?:-\d\d)?(?![^<]*>)", r'<span class="nb">\g<0></span>', str(x)
    )


def table(
    head: Sequence[str], rows: Sequence[Sequence[Any]], bold: Sequence[int] = ()
) -> str:
    cells = "".join(f"<th>{h}</th>" for h in head)
    body = "".join(
        f"<tr{' class=sum' if i in bold else ''}>"
        + "".join(f'<td class="{kind(c)}">{whole_dates(c)}</td>' for c in r)
        + "</tr>"
        for i, r in enumerate(rows)
    )
    return f'<div class="scroll"><table><thead><tr>{cells}</tr></thead><tbody>{body}</tbody></table></div>'


def base_layout(height: int, **kw: Any) -> Dict[str, Any]:
    return {
        "height": height,
        "font": {
            "family": 'system-ui,-apple-system,"PingFang SC",sans-serif',
            "size": 12,
            "color": INK,
        },
        "paper_bgcolor": "#fff",
        "plot_bgcolor": "#fff",
        "margin": {"l": 112, "r": 14, "t": 30, "b": 44},
        "legend": {"orientation": "h", "x": 0, "y": 1, "yanchor": "bottom"},
        "hoverlabel": {"align": "left"},
    } | kw


def fig_dict(fig: go.Figure) -> Dict[str, Any]:
    return json.loads(fig.to_json())


# ---------------------------------------------------------------------------------------------------------------------
# figures
# ---------------------------------------------------------------------------------------------------------------------


def rows_of(d: Dict[str, Any]) -> List[Tuple[str, Dict[str, float], bool]]:
    now, rec = d["these_years"], d["these_years"]["recorded"]
    lift = now["expected_sharpe"] - now["stand_in"]["sharpe"]["all"]
    book = {k: v + lift for k, v in now["stand_in"]["sharpe"].items()}
    return [
        ("新版底仓（估计）", book, True),
        ("五类资产", rec["core"], False),
        ("趋势", rec["trend"], False),
        ("利差", rec["carry"], False),
        ("旧版底仓", rec["old_book"], False),
        ("16 种组合里最好的", rec["best_of_16"], False),
        ("60/40", rec["sixty_forty"], False),
        ("SPY", rec["spy"], False),
    ]


def landing(d: Dict[str, Any]) -> go.Figure:
    """Where the review would land, against the Sharpe each rule asks for."""
    now, rows = d["these_years"], rows_of(d)
    fig = go.Figure()
    for name, v, estimate in rows:
        fig.add_trace(
            go.Scatter(
                x=[v["all"]],
                y=[name],
                mode="markers+text",
                text=[num(v["all"])],
                textposition="top center",
                marker={
                    "size": 15 if estimate else 10,
                    "color": INK if estimate else "#fff",
                    "symbol": "diamond" if estimate else "circle",
                    "line": {"color": INK, "width": 2},
                },
                error_x={
                    "type": "data",
                    "array": [2 * now["error"]],
                    "color": INK,
                    "thickness": 2,
                    "width": 6,
                }
                if estimate
                else None,
                hovertemplate=f"{name}<br>夏普 %{{x:.2f}}"
                + (
                    f"<br>上下 {num(2 * now['error'], 1)}（两个标准误）"
                    if estimate
                    else "，跑过的记录"
                )
                + "<extra></extra>",
                showlegend=False,
            )
        )
    for r in now["chance"]:
        word, color = TIER[r["tier"]]
        fig.add_vline(
            x=r["sharpe_needed"],
            line={
                "color": color,
                "width": 2,
                "dash": "solid" if r["trials"] == 29 else "dot",
            },
        )
        fig.add_annotation(
            x=r["sharpe_needed"],
            y=1.0,
            yref="paper",
            yanchor="bottom",
            yshift=0
            if r["trials"] == 13
            else 14,  # two levels: side by side they collide on a phone
            text=num(r["sharpe_needed"]),
            showarrow=False,
            font={"color": color, "size": 12},
        )
    for word, color, dash, n in (
        ("文献档，13 次试验", DOC, "dot", 13),
        ("文献档，29 次", DOC, "solid", 29),
        ("新想法档，13 次", NOVEL, "dot", 13),
        ("新想法档，29 次（草案）", NOVEL, "solid", 29),
    ):
        fig.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="lines",
                line={"color": color, "dash": dash, "width": 2},
                name=word,
            )
        )
    fig.update_layout(
        **base_layout(
            430,
            margin={"l": 118, "r": 14, "t": 88, "b": 44},
            legend={
                "orientation": "h",
                "x": -0.3,
                "y": 1.11,
                "yanchor": "bottom",
                "font": {"size": 11},
            },
        )
    )
    fig.update_xaxes(
        range=[0, 1],
        gridcolor=GRID,
        zeroline=False,
        title={"text": "夏普：每冒一份风险，一年比现金多赚几份", "font": {"size": 11}},
    )
    fig.update_yaxes(autorange="reversed", gridcolor="#f1f5f9")
    return fig


def before_after(d: Dict[str, Any]) -> go.Figure:
    rows = [(n, v) for n, v, _ in rows_of(d) if not n.startswith("16")]
    fig = go.Figure()
    for name, v in rows:
        fig.add_trace(
            go.Scatter(
                x=[v["to_2021"], v["from_2022"]],
                y=[name, name],
                mode="lines",
                line={"color": "#cbd5e1", "width": 3},
                hoverinfo="skip",
                showlegend=False,
            )
        )
    for key, word, color, pos in (
        ("to_2021", "2005 到 2021 年", THEN, "top center"),
        ("from_2022", "2022 年以后", NOW, "top center"),
    ):
        fig.add_trace(
            go.Scatter(
                x=[v[key] for _, v in rows],
                y=[n for n, _ in rows],
                mode="markers+text",
                text=[num(v[key]) for _, v in rows],
                textposition=pos,
                textfont={"size": 11, "color": INK},
                name=word,
                marker={"size": 11, "color": color},
                hovertemplate="%{y}<br>" + word + "：夏普 %{x:.2f}<extra></extra>",
            )
        )
    fig.update_layout(**base_layout(400))
    fig.update_xaxes(
        range=[-0.85, 0.95],
        gridcolor=GRID,
        zeroline=True,
        zerolinecolor=INK,
        zerolinewidth=1,
        title={"text": "夏普", "font": {"size": 11}},
    )
    fig.update_yaxes(autorange="reversed", gridcolor="#f1f5f9")
    return fig


def as_if_new(d: Dict[str, Any], checks: str) -> go.Figure:
    fig = go.Figure()
    rows = d["new_years"]["stand_in_days"]
    for tier, (word, color) in TIER.items():
        for n, dash in ((13, "dot"), (29, "solid")):
            mine = [r for r in rows if (r["tier"], r["trials"]) == (tier, n)]
            fig.add_trace(
                go.Scatter(
                    x=[r["true_sharpe"] for r in mine],
                    y=[100 * r[checks] for r in mine],
                    mode="lines+markers",
                    name=f"{word}，{n} 次试验",
                    line={"color": color, "dash": dash, "width": 2},
                    marker={"size": 7},
                    hovertemplate=f"{word}，{n} 次<br>真实夏普 %{{x:.2f}}<br>达标 %{{y:.1f}}%<extra></extra>",
                )
            )
    fig.add_hline(y=10, line={"color": INK, "width": 1.5, "dash": "dash"})
    fig.add_annotation(
        x=0.715,
        y=10,
        text="主人的线 10%",
        showarrow=False,
        xanchor="right",
        yanchor="top",
        font={"size": 11},
    )
    fig.update_layout(**base_layout(360, margin={"l": 52, "r": 14, "t": 58, "b": 44}))
    fig.update_xaxes(
        gridcolor=GRID,
        title={"text": "底仓真实的夏普（没有人知道是多少）", "font": {"size": 11}},
        range=[0.28, 0.72],
    )
    fig.update_yaxes(
        gridcolor=GRID,
        range=[0, 68],
        ticksuffix="%",
        title={"text": "达标的机会（普通刻度）", "font": {"size": 11}},
    )
    return fig


def older(d: Dict[str, Any]) -> go.Figure:
    o = d["untouched_years"]
    fig = go.Figure()
    for key, word, color in (
        ("alone_1", "只看老年份，试验算 1 次", "#0f9d8a"),
        ("pooled_29", "新旧年份合起来，算 29 次", "#64748b"),
        ("alone_29", "只看老年份，算 29 次", "#c026d3"),
    ):
        fig.add_trace(
            go.Bar(
                x=[num(r["true_sharpe"], 1) for r in o["rows"]],
                y=[100 * r[key] for r in o["rows"]],
                name=word,
                marker={"color": color},
                text=[pc(r[key]) for r in o["rows"]],
                textposition="outside",
                cliponaxis=False,
                hovertemplate=f"{word}<br>真实夏普 %{{x}}<br>达标 %{{y:.0f}}%<extra></extra>",
            )
        )
    fig.add_hline(
        y=10, line={"color": "#94a3b8", "width": 1.5, "dash": "dash"}, layer="below"
    )
    fig.update_layout(
        **base_layout(
            340,
            barmode="group",
            bargap=0.28,
            bargroupgap=0.06,
            margin={"l": 52, "r": 14, "t": 76, "b": 44},
        )
    )
    fig.update_xaxes(type="category", title={"text": "底仓真实的夏普", "font": {"size": 11}})
    fig.update_yaxes(
        gridcolor=GRID,
        range=[0, 105],
        ticksuffix="%",
        title={"text": "达标的机会", "font": {"size": 11}},
    )
    return fig


# ---------------------------------------------------------------------------------------------------------------------
# what the book is judged against: the recorded streams on the owner's two scales
# ---------------------------------------------------------------------------------------------------------------------


def deepest(x: np.ndarray) -> float:
    level = np.cumprod(1 + x)
    return float((level / np.maximum.accumulate(np.r_[1.0, level])[1:] - 1).min())


def scales(f: pd.DataFrame) -> Dict[str, Any]:
    cash = f["cash"].to_numpy()
    out: Dict[str, Any] = {}
    for scale in ("maxdd", "vol"):
        k, rows = {}, []
        for key in STREAMS:
            x = f[key].to_numpy()
            if scale == "vol":
                k[key] = 0.10 / (x.std(ddof=1) * np.sqrt(TD))
            else:
                low, high = 0.01, 20.0
                for _ in range(60):
                    mid = (low + high) / 2
                    low, high = (
                        (mid, high) if deepest(cash + mid * x) > -0.10 else (low, mid)
                    )
                k[key] = (low + high) / 2
            y = cash + k[key] * x
            over, fall = k[key] * x.mean() * TD, deepest(y)
            rows.append(
                [
                    STREAMS[key][0],
                    num(x.mean() / x.std(ddof=1) * np.sqrt(TD)),
                    pc(over, 2),
                    pc(k[key] * x.std(ddof=1) * np.sqrt(TD), 1),
                    pc(fall, 1),
                    num(over / -fall),
                    num(k[key]),
                ]
            )
        out[scale] = {
            "k": k,
            "table": table(
                ["", "夏普", "一年比现金多赚", "年化波动率", "最大回撤", "多赚 ÷ 最大回撤", "放大倍数"], rows
            ),
            "note": {
                "maxdd": "三条线都乘一个固定倍数，让历史上最深的一次下跌正好是 10%（主人的线）。这是事后比较，不是定仓办法。",
                "vol": "三条线都调到一年波动 10%。旧版底仓要放大到 4 倍，现实里借不到这么多，只用来比亏损的形状；借钱按国库券利率算，没有另加利差。",
            }[scale],
        }
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the static figure for the proposal
# ---------------------------------------------------------------------------------------------------------------------


def static(d: Dict[str, Any]) -> None:
    now = d["these_years"]
    english = [
        "base_book_v1 (estimate)",
        "five asset-class sleeves",
        "trend",
        "duration carry",
        "old book",
        "best of 16 variants",
        "60/40",
        "SPY",
    ]
    fig, (a, b) = plt.subplots(
        1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1.15, 1]}
    )
    for i, (word, (_, v, estimate)) in enumerate(zip(english, rows_of(d))):
        if estimate:
            a.errorbar(
                v["all"],
                i,
                xerr=2 * now["error"],
                color="black",
                capsize=4,
                lw=1.8,
                zorder=3,
            )
        a.plot(
            v["all"],
            i,
            "D" if estimate else "o",
            ms=9 if estimate else 7,
            mfc="black" if estimate else "white",
            mec="black",
            mew=1.6,
            zorder=4,
        )
        a.annotate(
            f"{v['all']:.2f}",
            (v["all"], i),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            fontsize=8.5,
        )
    for r in now["chance"]:
        color = DOC if r["tier"] == "documented" else NOVEL
        a.axvline(
            r["sharpe_needed"],
            color=color,
            ls="-" if r["trials"] == 29 else ":",
            lw=1.8,
            zorder=1,
        )
        a.annotate(
            f"{r['sharpe_needed']:.2f}",
            (r["sharpe_needed"], -0.95),
            ha="center",
            color=color,
            fontsize=9,
            annotation_clip=False,
        )
    a.set_yticks(range(len(english)), english)
    a.set_ylim(len(english) - 0.5, -0.75)
    a.set_xlim(0, 1)
    a.set_xlabel("Sharpe ratio over cash, 2005-09 to 2025-03")
    a.set_title(
        "What these years already showed, and what the review asks",
        fontsize=10.5,
        loc="left",
        pad=20,
    )
    for tier, color in (("documented", DOC), ("novel", NOVEL)):
        for n, ls in ((13, ":"), (29, "-")):
            mine = [
                r
                for r in d["new_years"]["stand_in_days"]
                if (r["tier"], r["trials"]) == (tier, n)
            ]
            b.plot(
                [r["true_sharpe"] for r in mine],
                [100 * r["all"] for r in mine],
                ls=ls,
                marker="o",
                ms=4,
                color=color,
                lw=1.8,
                label=f"{tier}, {n} trials",
            )
    b.axhline(10, color="black", lw=1.2, ls="--")
    b.annotate(
        "the 10% line (DX130)",
        (0.715, 10),
        xytext=(0, -12),
        textcoords="offset points",
        ha="right",
        fontsize=8.5,
    )
    b.set_xlabel("true Sharpe of the book, assumed")
    b.set_ylabel("chance to pass every check, %")
    b.set_title(
        "As if the years were new (reshuffled days)", fontsize=10.5, loc="left", pad=20
    )
    b.legend(frameon=False, fontsize=8.5, loc="upper left", bbox_to_anchor=(0, 0.95))
    for ax in (a, b):
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(color=GRID, lw=0.7)
        ax.set_axisbelow(True)
    fig.text(
        0.01,
        0.005,
        "Re-read of recorded runs on 2026-12-13; base_book_v1 itself has not been run. Solid lines: 29 trials counted, dotted: 13. Bar on the diamond: two standard errors.",
        fontsize=8,
        color=MUTED,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(HERE / "prior.png", dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------------
# the page
# ---------------------------------------------------------------------------------------------------------------------


def packed(text: str) -> str:
    return base64.b64encode(gzip.compress(text.encode(), 9, mtime=0)).decode()


def build() -> str:
    d = json.loads((HERE / "prior_read.json").read_text())
    f = pd.read_csv(HERE / "inputs.csv.gz", index_col=0, parse_dates=True)
    static(d)
    now, rec = d["these_years"], d["these_years"]["recorded"]
    ask = {(r["tier"], r["trials"]): r for r in now["chance"]}
    one = {(r["tier"], r["trials"]): r for r in now["one_standard"]["rows"]}
    new = {
        (r["tier"], r["trials"]): r for r in d["new_years"]["averaged_stand_in_days"]
    }
    old = {
        (r["true_sharpe"], r["tier"], r["trials"]): r
        for r in d["new_years"]["old_book_days"]
    }
    w, late, months = (
        now["stand_in"]["volatility_weights"],
        now["recorded"],
        now["worst_months"],
    )
    s = {
        k: v + now["expected_sharpe"] - now["stand_in"]["sharpe"]["all"]
        for k, v in now["stand_in"]["sharpe"].items()
    }
    o, wide = d["untouched_years"], d["older_years"]
    data = {
        "figures": {
            "landing": fig_dict(landing(d)),
            "split": fig_dict(before_after(d)),
            "new_all": fig_dict(as_if_new(d, "all")),
            "new_luck": fig_dict(as_if_new(d, "luck")),
            "older": fig_dict(older(d)),
        },
        "streams": {
            "date": [x.strftime("%Y-%m-%d") for x in f.index],
            "cash": [round(x, 7) for x in f["cash"]],
        }
        | {k: [round(x, 6) for x in f[k]] for k in STREAMS},
        "names": {k: list(v) for k, v in STREAMS.items()},
        "scales": scales(f),
    }
    provenance = table(
        ["什么", "种类", "哪天做的", "数据到"],
        [
            ["新版底仓 base_book_v1", "只有设计，没有跑过", "没有跑", "没有跑"],
            [
                "旧版底仓 rp_trend_book_v1（运行 d8cba4eb）",
                "跑过的正式记录，重读每日收益",
                "运行 2026-11-04，重读 2026-12-13",
                "2025-03-25",
            ],
            [
                "五类资产不带闸门、16 种开关组合（目标 G120）",
                "探索回测，重读每日收益",
                "回测和重读 2026-12-13",
                "2025-03-25",
            ],
            [
                "趋势的三个测试、利差的测试",
                "跑过的筛选，重读每日收益",
                "趋势 2026-10-24，利差 2026-11-01（存下的每日收益是 11-30 重跑的），重读 2026-12-13",
                "2025-03-25",
            ],
            ["达标机会", "用上面这些收益算的，没有新回测", "2026-12-13", "2025-03-25"],
        ],
    )
    verdicts = table(
        ["按哪套规则", "要求", "底仓的各部分给出", "达标机会"],
        [
            [
                "现行规则，新想法档，29 次试验（<b>草案就是这一行</b>）",
                f"夏普 {num(ask['novel', 29]['sharpe_needed'])}",
                f"{num(now['expected_sharpe'])}，上下 {num(now['error'], 1)}",
                chance(ask["novel", 29]["p_at_most"]),
            ],
            [
                "按 DX131 改过长度检查（第 4 套复核规则，已合并），文献档，29 次",
                f"夏普 {num(ask['documented', 29]['sharpe_needed'])}",
                "同上",
                "最多 " + chance(ask["documented", 29]["p_at_most"]),
            ],
            [
                "同上，13 次",
                f"夏普 {num(ask['documented', 13]['sharpe_needed'])}",
                "同上",
                "最多 " + chance(ask["documented", 13]["p_at_most"]),
            ],
            [
                "统一标准（G121 提案），文献档，29 次",
                f"独立收益 t 值 {num(one['documented', 29]['alpha_t_needed'], 1)}",
                f"t 值 {num(now['one_standard']['alpha_t_expected'], 1)}",
                chance(one["documented", 29]["p"]),
            ],
            [
                "规则 A（已撤回，DX135）",
                "60/40 最差的那些月里不亏",
                f"每月 {pc(months['book_over_cash'] + months['cash'], 1)}",
                "接近 0",
            ],
        ],
        bold=(0,),
    )
    two = now["two_changes"]
    changes = table(
        ["夏普，2005 到 2025", "仓位顶到上限（旧）", "跟着波动率缩放到 2.1%（新）"],
        [
            [
                "有趋势闸门（旧）",
                num(two["sharpe"]["gate_old_sizing"]),
                num(two["sharpe"]["gate_new_sizing"]),
            ],
            [
                "没有闸门（新）",
                num(two["sharpe"]["no_gate_old_sizing"]),
                f"<b>{num(two['sharpe']['no_gate_new_sizing'])}</b>",
            ],
        ],
    )
    body = f"""
<h1>新版底仓的草案没有跑过：2026-12-13 按旧办法估的达标机会，现在只作历史</h1>
<p class="lead">新版底仓（base_book_v1）只有设计，没有跑过。下面的数字都从已经跑过的旧记录算出来，没有新回测。</p>
<p class="hint">2026-12-13 下午只更新了文字：规则 A 已撤回，1970 到 1992 年的试验从 1 算、只许一次（DX135），长度检查和配仓的修复都已合并。数字没有变。</p>
<h2>结论</h2>
<p>新版底仓的每个部分，在这二十年里都有现成的记录。按它的配比加起来，夏普大约 <b>{num(now["expected_sharpe"])}</b>，上下 {num(now["error"], 1)}。按草案的规则要测出 <b>{num(ask["novel", 29]["sharpe_needed"])}</b> 才达标，拿到“文献档”也要 {num(ask["documented", 29]["sharpe_needed"])}。当时按这个估的达标机会不到 1%，低于当时 10% 的线，所以<b>建议不跑</b>。这是历史：按机会决定跑不跑的办法 2026-12-21 已废除（DX165）。草案没有跑过，结果不知道。</p>
<p>在这二十年上再改设计也救不了它：看过的 16 种开关组合里，最好的是 {num(rec["best_of_16"]["all"])}，也不够。能改变答案的，是我们还没看过的年份。</p>
{provenance}
<h2>底仓是什么</h2>
<p>七个分仓，每个承担七分之一的风险，合起来把一年的波动压在 2.1% 左右，每月调一次，闲钱放短期国债。</p>
<ul>
<li><b>五类资产</b>（股票、国债、通胀债、信用债、商品，共 18 只 ETF）：每只的权重和它的波动率成反比，w<sub>i</sub> ∝ 1/σ<sub>i</sub>。直觉：五种持有人各怕一种坏日子，分开拿，一次危机只伤一部分。</li>
<li><b>趋势</b>：看每只过去 1、3、12 个月是涨是跌，涨的买、跌的卖空，w<sub>i</sub> ∝ s<sub>i</sub>/σ<sub>i</sub>。直觉：新闻是慢慢被消化的，慢跌的熊市里它赚钱，突然的急跌它来不及。</li>
<li><b>利差</b>：国债收益率比短期利率高出越多，拿得越多，倒挂就卖空。直觉：曲线陡的时候，拿长债的补偿多；利率急升时一起亏。</li>
</ul>
<h2>关键证据</h2>
<figure><figcaption>测出来会落在哪里（黑菱形），和要过的线（竖线）</figcaption><div class="plot" data-fig="landing"></div></figure>
<p class="hint">看黑菱形离竖线有多远。竖线是达标要测出的夏普：绿的是“文献档”（有两篇以上独立研究支持的想法，标准松一些），紫的是“新想法档”。试验算得越多，线越靠右，因为试得越多，越容易碰到一个靠运气好看的结果。</p>
{verdicts}
<ul>
<li><b>问题出在主体。</b>五类资产承担七分之五的风险，这二十年夏普只有 {num(rec["core"]["all"])}，比把同样 18 只 ETF 平均拿着（{num(rec["equal_weight"]["all"])}）还低。</li>
<li><b>趋势要好到多少才够？</b>它是唯一一个和旧记录做法不同的分仓。要把整个底仓抬到 {num(ask["documented", 29]["sharpe_needed"])}，它自己的夏普得有 {num(ask["documented", 29]["trend_sleeve_sharpe_needed"], 1)}。我们测过的三种趋势是 {num(min(rec[k]["all"] for k in ("trend_12m", "trend_averages", "trend_breakout")))} 到 {num(max(rec[k]["all"] for k in ("trend_12m", "trend_averages", "trend_breakout")))}，Hurst 等人看了 1880 到 2016 年，是 0.76。</li>
</ul>
<h2>第二道坎：2022 年以后</h2>
<figure><figcaption>2021 年以前和 2022 年以后，各赚多少</figcaption><div class="plot" data-fig="split"></div></figure>
<p class="hint">看红点在不在零线右边。现行规则要求 2022 年以后的夏普至少是之前的一半；底仓是 {num(s["to_2021"])} 变成 {num(s["from_2022"])}。</p>
<p>2022 年利率急升，七个分仓里有四个直接拿着债券：国债、通胀债、信用债、利差。它们一起亏。要把底仓拉回合格，趋势分仓 2022 年以后的夏普得有 {num(now["trend_sleeve_needed_from_2022"], 1)}，指望不上。</p>
<h2>为什么之前算出来是 30.8%</h2>
<p>之前的算法（主管、G121、G124）问的是：如果把这二十年重抽一遍，真实夏普 0.5 的底仓有多大机会达标。我重做了一遍，同样的底仓日子、文献档、13 次试验，我得 {pc(old[0.5, "documented", 13]["luck"], 1)}，主管 30.8%，G124 28.9%，对得上。</p>
<p>这个算法当这些年份从来没人看过。可是评审要跑的正是这二十年，各个部分在里面赚了多少，我们已经知道。知道了还按没看过来算，会高估机会。G121 说“够得上文献档就过 10% 线”，只在年份是新的时候成立。</p>
<div class="tabs" id="checks"><button type="button" data-fig2="new_all">过现行的全部检查</button><button type="button" data-fig2="new_luck">只看是不是运气</button></div>
<figure><figcaption>如果这些年份是新的：达标机会和真实夏普</figcaption><div class="plot" id="new"></div></figure>
<p class="hint">看线什么时候升过 10%。横轴是底仓真实的本事，没人知道是多少；论文里类似的组合大约 0.5。按 0.5 上下 0.1 平均下来，文献档 29 次试验有 {pc(new["documented", 29]["all"])}，新想法档 {pc(new["novel", 29]["all"])}。这是“没看过”时的上限，不是这次该用的数。</p>
<h2>学到什么</h2>
<ol>
<li><b>旧版底仓的成绩靠两样东西，新设计把两样都换掉了。</b>一样是趋势闸门：谁一直跌，就换成现金。另一样是仓位一直顶到上限，不跟着波动率调。换掉任何一样，夏普都少 0.15 左右；两样都换，从 {num(two["sharpe"]["gate_old_sizing"])} 掉到 {num(two["sharpe"]["no_gate_new_sizing"])}（少 {num(-two["change"]["both"]["sharpe"])}，误差 {num(two["change"]["both"]["error"])}，也可能是运气）。
{changes}
换的理由来自论文和主人的 10% 回撤线，不来自这些年份，所以不能指望新版比旧版好。直觉：跟着波动率走的仓位，急跌以后会小上大半年，反弹赚不回来。2020 年 3 月以后，主体从七成仓降到三成，停了十一个月（G114 的仓位记录）。</li>
<li><b>“每个分仓风险一样”，不等于“每种坏日子一样”。</b>四个分仓怕的是同一件事：利率上升。下一版该按怕什么来分，不按资产的名字分。G119 的结论一样：五类资产其实只是两个赌注，股票和实际利率。</li>
<li><b>加进来的两个分仓帮了忙，但不够大。</b>它们和主体不怎么同涨同跌，把夏普从 {num(rec["core"]["all"])} 抬到大约 {num(now["stand_in"]["sharpe"]["all"])}。各占七分之一的风险，只能抬这么多。</li>
</ol>
<h2>下一步</h2>
<p><b>先写计划，去没看过的年份里检验同一个想法：1970 到 1992 年，{o["extra_years"]:.0f} 年。</b>查过信号账本、各次探索分析和研究，没有一次用到 1993 年以前的股票或国债收益。里面有 1970 年代的高通胀和加息，正好是底仓最怕的日子。</p>
<figure><figcaption>用这 {o["extra_years"]:.0f} 年老数据，达标机会有多大（文献档）</figcaption><div class="plot" data-fig="older"></div></figure>
<p class="hint">看试验怎么算数差多少：真实夏普 0.4 时，算 1 次是 {pc(o["rows"][1]["alone_1"])}，算 29 次是 {pc(o["rows"][1]["alone_29"])}。没看过的年份怎么数，主人 12 月 13 日定了：从 1 算，只许跑一次（DX135）。这里只算了“是不是运气”，没有算别的检查。</p>
<ul>
<li><b>1993 到 2005 年不能说没看过。</b>几个测试从 1993 年起读过 SPY，从 1996 年起读过各国股票 ETF，从 2002 年起读过国债 ETF。底仓这种搭法没在那里测过，所以可以摆在旁边看。把它们也算进来是 {wide["extra_years"]:.0f} 年，真实夏普 0.4、算 1 次，机会是 {pc(wide["rows"][1]["alone_1"])}。</li>
<li><b>原油从 1985 年起看过</b>（一次关于期货曲线的复核），简化版里不放它。</li>
<li><b>先后要排好：</b>IDEA-092 也要读 1963 到 2002 年的 10 年期国债。底仓的设计先写死并推上了远端（提交 86e0398e，11:03），它后读（11:05）。</li>
<li><b>数据大多已经在湖里：</b>国债收益率从 1962 年，短期利率从 1954 年，多种农产品期货和白银从 1970 年，黄金从 1975 年，标普期货从 1982 年。1982 年以前的美国股票日收益来自 French 网站的免费文件：已经入湖，主人 12 月 13 日按 WARN 签收（DX135）。</li>
<li><b>限制：</b>信用债、通胀债和新兴市场在那些年份没有干净的数据，只能检验简化版：股票、国债、商品、趋势。论文也是看着这些年份写的，所以它检验的是我们的搭法，不是全新的证据。全新的证据只有以后的实盘年份。</li>
<li><b>原来等的三件事都有了：</b>计划（G127）、试验怎么数、French 的文件。开跑还要独立检查通过、主管给时段、主管说“跑”。</li>
</ul>
<h2>要比的对象，长什么样</h2>
<p>新版底仓还没有自己的收益曲线，跑过才有。下面是它将来要比的三条。</p>
<div class="tabs" id="scales"><button type="button" data-scale="maxdd">最大回撤都是 10%</button><button type="button" data-scale="vol">波动率都是 10%</button></div>
<p class="hint" id="scale-note"></p>
<figure><figcaption>1 元变成多少（对数刻度），下面是离前高跌了多少</figcaption><div class="plot" id="history"></div></figure>
<p class="hint">竖线左边是训练期（到 2021 年底），右边是验证期。</p>
<div id="scale-table"></div>
<h2>观察（都没有检验）</h2>
<ul>
<li><b>2022 年以后，12 个月的趋势还在赚（夏普 {num(late["trend_12m"]["from_2022"])}），短一些的两种在亏（{num(late["trend_averages"]["from_2022"])} 和 {num(late["trend_breakout"]["from_2022"])}）。</b>利率那一轮走得慢，长的看得见，短的被来回打脸。我的猜测，没有检验。来源：三个趋势筛选的每日收益。</li>
<li><b>有闸门的时候，仓位顶到上限比跟着波动率缩放多 {num(-two["change"]["new_sizing"]["sharpe"])}（误差 {num(two["change"]["new_sizing"]["error"])}）。</b>这一对是看过 10 条不同的曲线以后挑出来的，没有检验。照它改定仓办法，要多算一次试验。来源：G120 的每日收益。</li>
<li><b>IEF 二十年的夏普是 {num(rec["ief"]["all"])}，2021 年以前 {num(rec["ief"]["to_2021"])}，以后 {num(rec["ief"]["from_2022"])}。</b>我的理解：把债券拿得多的组合，历史成绩有一大块来自利率一路往下。来源：旧运行存的价格。</li>
<li><b>把 TIPS 并进国债、拿掉利差（G125 按文献提的改法），估计夏普是 {num(now["after_g125_changes"]["all"])}，反而低一点。</b>那样改的理由是证据更扎实，不是数字更好看。来源：同一套算法。</li>
</ul>
<h2>假设和局限</h2>
<ul>
<li><b>成本和成交：</b>旧版底仓扣了 IBKR 阶梯佣金和 5 个基点滑点，收盘定仓、次日开盘成交，每月调仓。五类资产和 16 种组合用同样的成本。三个趋势和利差的测试每边扣 5 个基点。60/40 每月底调回，SPY 一次买入，都含分红、没扣成本（扣的话 60/40 每年少 2 个基点）。</li>
<li><b>估计是怎么加的：</b>三部分按风险份额 5:1:1，换成波动权重是 {num(w["core"])}、{num(w["trend"])}、{num(w["carry"])}，乘各自的夏普再相加；相关性用五日收益算。旧版底仓整数股重放的夏普比向量化的高 {num(now["replay_gap"]["sharpe_gap"])}，也加上了。</li>
<li><b>误差 {num(now["error"], 1)} 从哪来：</b>假设真底仓和这个加总有九成的涨跌是共同的。同一个设计的两种做法，我们有一对记录，共同的部分是 {num(now["replay_gap"]["weekly_correlation"])}。就算只有七成半，每一档的达标机会也不到 {pc(0.05)}。</li>
<li><b>趋势分仓是最不像的一块：</b>旧测试没有按波动率给每只定仓，真底仓会定。</li>
<li><b>看过就是看过：</b>这次重读也用掉了同一段年份。因为它去改设计，每改一版都要多算一次试验。</li>
<li><b>截止日：</b>这里都截到 2025-03-25，和主管、G121、G124 的数一致。现在跑的话数据会到 2025-09-30：线低 0.01，主体的夏普高 0.02，结论不变。G120 页面上“16 种里最好的”是 0.58，就是因为它截到 2025-09-30。</li>
<li><b>跑之前要先修好两处程序错误，都不影响这一页的数字。</b>一处是配仓程序会跳过 21 次月度调仓，修复在 G126，已经合并。另一处在趋势分仓：算“有没有跑赢现金”时，现金利息少算了三成，利率 5% 时一只一年只赚 4% 的 ETF 会被当成在上涨；这次已经改好，加了测试（etf-pairs-rv 发现的）。</li>
<li>老年份的期货数据，签收时限定只用周和月的收益，做月度检验够用。</li>
</ul>
<p class="meta">数字和做法：同一文件夹的 prior.py、prior_read.json。论文：Hurst, Ooi &amp; Pedersen (2017), Journal of Portfolio Management 44(1)；Asness, Frazzini &amp; Pedersen (2012), Financial Analysts Journal 68(1)。研究记录，不是投资建议。</p>
"""
    body = re.sub(r"\n(?=[^<\n])", "", body)
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape('新版底仓：跑之前的达标机会')}</title><style>{CSS}</style></head><body><main>{body}</main>"
        f'<script>const PLOTLY="{packed(get_plotlyjs())}",DATA="{packed(json.dumps(data, ensure_ascii=False))}";{JS}</script>'
        "</body></html>\n"
    )


CSS = """
body{font-family:system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;background:#f8fafc;color:#1f2937}
main{max-width:860px;margin:0 auto;padding:14px 16px 40px}
h1{font-size:23px;margin:8px 0 4px;text-wrap:balance}h2{font-size:19px;margin:34px 0 6px}
p,li{font-size:15px;line-height:1.75;margin:6px 0}ul,ol{padding-left:22px;margin:6px 0}
.lead{font-weight:600}.hint,.meta{color:#4b5563;font-size:13.5px}
figure{background:#fff;border:1px solid #e5e7eb;border-radius:8px;margin:8px 0;padding:8px;min-width:0}
figcaption{font-size:14px;font-weight:600;padding:2px 4px}.plot{width:100%}
.scroll{overflow-x:auto;margin:8px 0}
table{border-collapse:collapse;font-size:13.5px;background:#fff}th,td{border:1px solid #e5e7eb;padding:5px 9px;text-align:left}
th{background:#f1f5f9;font-weight:600;min-width:4.5em}td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td:first-child{min-width:8em}td.d{white-space:nowrap}tr.sum td{background:#fdf4ff}
button{font:inherit;font-size:14px;color:inherit;background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:7px 12px;cursor:pointer}
button[aria-pressed=true]{background:#1f2937;border-color:#1f2937;color:#fff}button:focus-visible{outline:2px solid #2563eb;outline-offset:2px}
.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.nb{white-space:nowrap}
@media(max-width:520px){table{font-size:12.5px}th,td{padding:4px 5px}th{min-width:2.7em}td:first-child{min-width:5.4em}}
"""

JS = """
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const phone = el => el.clientWidth < 520;
async function inflate(packed) {
  const bytes = Uint8Array.from(atob(packed), c => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
}
let D;
// when the window changes size Plotly takes the height of the box, not the layout's: pin the box first
async function draw(el, data, layout) {
  el.style.height = layout.height + 'px';
  await Plotly.react(el, data, {...layout, dragmode: phone(el) ? false : 'zoom'}, {responsive: true, doubleClick: 'reset',
    displaylogo: false, displayModeBar: phone(el) ? false : 'hover', modeBarButtonsToRemove: ['select2d', 'lasso2d', 'autoScale2d']});
}
async function checks(key) {
  const {data, layout} = structuredClone(D.figures[key]);
  await draw($('#new'), data, layout);
  for (const b of $$('#checks button')) b.setAttribute('aria-pressed', b.dataset.fig2 === key);
}
function path(x, cash, k) {
  let v = 1, high = 1;
  const grown = [], under = [];
  for (let i = 0; i < cash.length; i++) {
    v *= 1 + cash[i] + k * x[i]; high = Math.max(high, v);
    grown.push(+v.toFixed(5)); under.push(+((v / high - 1) * 100).toFixed(3));
  }
  return [grown, under];
}
async function history(scale) {
  const s = D.streams, traces = [];
  for (const [key, [name, color, width]] of Object.entries(D.names)) {
    const [grown, under] = path(s[key], s.cash, D.scales[scale].k[key]), line = {color, width};
    traces.push({x: s.date, y: grown, name, legendgroup: key, line, mode: 'lines', hovertemplate: name + ' %{y:.3f}<extra></extra>'});
    traces.push({x: s.date, y: under, name, legendgroup: key, showlegend: false, line, mode: 'lines', yaxis: 'y2', hovertemplate: name + ' %{y:.1f}%<extra></extra>'});
  }
  traces.push({x: s.date, y: path(s.cash, s.cash, 0)[0], name: '现金', line: {color: '#9a9a9a', width: 1.2, dash: 'dot'}, mode: 'lines', hovertemplate: '现金 %{y:.3f}<extra></extra>'});
  await draw($('#history'), traces, {
    height: 540, margin: {l: 56, r: 14, t: 36, b: 34}, hovermode: 'x',
    font: {family: 'system-ui,-apple-system,"PingFang SC",sans-serif', size: 12, color: '#1f2937'}, paper_bgcolor: '#fff', plot_bgcolor: '#fff',
    legend: {orientation: 'h', x: 0, y: 1, yanchor: 'bottom'},
    shapes: [{type: 'line', yref: 'paper', y0: 0, y1: 1, x0: '2022-01-01', x1: '2022-01-01', line: {color: '#6b7280', width: 1, dash: 'dash'}}],
    xaxis: {type: 'date', anchor: 'y2', gridcolor: '#f1f5f9', hoverformat: '%Y-%m-%d'},
    yaxis: {type: 'log', domain: [.4, 1], tickvals: [.5, .6, .8, 1, 1.25, 1.5, 2, 3, 4, 6], gridcolor: '#e7e7e7', title: {text: '1 元变成多少（对数刻度）', font: {size: 11}}},
    yaxis2: {domain: [0, .34], ticksuffix: '%', gridcolor: '#e7e7e7', title: {text: '离前高（普通刻度）', font: {size: 11}}},
  });
  $('#scale-note').textContent = D.scales[scale].note;
  $('#scale-table').innerHTML = D.scales[scale].table;
  for (const b of $$('#scales button')) b.setAttribute('aria-pressed', b.dataset.scale === scale);
}
async function start() {
  const [lib, data] = await Promise.all([inflate(PLOTLY), inflate(DATA)]);
  const script = document.createElement('script');
  script.textContent = lib; document.head.append(script);
  D = JSON.parse(data);
  for (const el of $$('.plot[data-fig]')) { const {data: traces, layout} = D.figures[el.dataset.fig]; await draw(el, traces, layout); }
  await checks('new_all');
  await history('maxdd');
  for (const b of $$('#checks button')) b.onclick = () => checks(b.dataset.fig2);
  for (const b of $$('#scales button')) b.onclick = () => history(b.dataset.scale);
  document.body.dataset.ready = 1;
}
start().catch(err => { for (const el of $$('.plot')) el.textContent = '这张图需要 2023 年以后的浏览器（' + err + '）。同一文件夹里有静态图 prior.png。'; });
"""


if __name__ == "__main__":
    out = HERE / "prior.html"
    out.write_text(build(), encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size / 1024:,.0f} KB, prior.png")
