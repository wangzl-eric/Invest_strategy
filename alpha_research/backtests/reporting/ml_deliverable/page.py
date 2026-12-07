"""Build ``deliverable.html`` from a deliverable folder of saved outputs (DX69 pack, DX79 ML results page).

Reads the folder through :mod:`.schema`, computes the statistics (:mod:`.stats`), case studies (:mod:`.events`) and,
for an ML page, model quality (:mod:`.ml_metrics`), then writes one self-contained page: one gzip copy of plotly.js,
no network call, at most 10,000 KB. The curves go in packed (:mod:`.pack`: each value rounded to a step the page states,
gzipped, base-85); the statistics are computed from the unrounded saved outputs. Nothing is refitted and no market data
is read.
"""

from __future__ import annotations

import html
import io
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import numpy as np
import pandas as pd

from . import events as ev
from . import intuition as it
from . import ml_metrics as mm
from . import pack as pk
from . import stats as st
from .schema import BASES, BASIS_LABEL
from .schema import FORMATS as FORMAT_NAMES
from .schema import (
    LOOKS_DEFAULT,
    SCHEMA,
    SYNTHETIC_MARK,
    Deliverable,
    Run,
    load_deliverable,
    verify_inputs,
    write_manifest,
)

MAX_KB = 10_000
STATIC = Path(__file__).resolve().parent / "static"
BACKTEST = "回测，不是持仓，不是建议"
DISCLAIMER = f"{BACKTEST}（backtest, not holdings, not advice）"
PALETTE = [
    "#111827",
    "#1b9e77",
    "#7570b3",
    "#66c2a5",
    "#b3a9e0",
    "#e7298a",
    "#a6761d",
    "#1f78b4",
]
BENCH_COLOR = {"spy": "#d62728", "equal_weight": "#8c8c8c"}
CROSSCHECK = (
    "sharpe",
    "sortino",
    "annual_return",
    "volatility",
    "max_drawdown",
    "hit_rate_days",
)
QS_TOL = 1e-9
PACK_PANELS = ["stacked", "stats", "baselines", "tail", "normal", "cases"]
# per run, inflated by the page script when the run is shown
PACKED_TEXT = ("html", "ml", "cases")
ML_PANELS = [
    "auc",
    "f1",
    "calibration",
    "importance",
    "derivation",
    "underlying",
    "under_prob",
    "under_direction",
    "under_vol",
]


class BuildError(RuntimeError):
    """The page cannot be built as the standards require (a package, a size, a cross-check)."""


@dataclass
class Built:
    path: Path
    size_kb: float
    numbers: Dict[str, Dict[str, pd.DataFrame]]
    inputs_sha256: str


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------


def pct(x, digits: int = 1, sign: bool = False) -> str:
    if x is None or not np.isfinite(x):
        return "—"
    return f"{x:+.{digits}%}" if sign else f"{x:.{digits}%}"


def num(x, digits: int = 2) -> str:
    return "—" if x is None or not np.isfinite(x) else f"{x:.{digits}f}"


FORMATS = {
    "num": num,
    "num3": lambda x: num(x, 3),
    "pct": pct,
    "pct2": lambda x: pct(x, 2),
    "int": lambda x: "—" if x is None or not np.isfinite(x) else f"{x:,.0f}",
}
assert set(FORMATS) == set(FORMAT_NAMES), "page.FORMATS must match schema.FORMATS"


#: the label of a section, table or chart that holds both: the real run, with simulated rulers in gray (G51e)
MIXED_LABEL = "灰色：" + BASIS_LABEL["control"]
FAKE_LABEL = '<span class="basis fake">假数据</span>'


def marks(basis: str) -> str:
    """The label beside a title (G51e): 真实运行, 模拟对照（尺子，不是结果）, or both for ``mixed``."""
    if basis == "mixed":
        return f'<span class="basis real">{BASIS_LABEL["real"]}</span><span class="basis control">{MIXED_LABEL}</span>'
    return f'<span class="basis {basis}">{BASIS_LABEL[basis]}</span>'


def heading(tag: str, text: str, basis: str) -> str:
    """A section or table title with its basis label; ``text`` is HTML."""
    return f'<{tag} data-basis="{basis}">{text}{marks(basis)}</{tag}>'


def chart(div_id: str, basis: str) -> str:
    """A chart's panel: its basis label above the plot."""
    return (
        f'<div class="panel"><p class="cap">{marks(basis)}</p>'
        f'<div id="{div_id}" class="chart" data-basis="{basis}"></div></div>'
    )


def ctl(text: str) -> str:
    """A simulated number inside a cell that also holds a real one (G51e: control numbers are gray)."""
    return f'<span class="ctl">{text}</span>'


def table(
    head: List[str],
    rows: List[List[str]],
    basis: Union[str, List[str]],
    control_rows=(),
    title: Optional[str] = None,
) -> str:
    """A table whose every column declares its basis (G51e): ``real``, ``control``, or one per column; rows in
    ``control_rows`` are simulated rulers. Control cells are gray. The label goes beside the title (HTML) when the
    table has one, else in its caption."""
    cols = [basis] * len(head) if isinstance(basis, str) else list(basis)
    if len(cols) != len(head) or any(b not in BASES for b in cols):
        raise BuildError(
            f"table '{head[0] if head else '?'}': basis must be one of {', '.join(BASES)}, or one per column"
        )
    rows_ctl = set(control_rows)
    kinds = set(cols) | ({"control"} if rows_ctl else set())
    whole = kinds.pop() if len(kinds) == 1 else "mixed"
    gray = ' class="ctl"'
    cls = [gray if b == "control" else "" for b in cols]
    h = "".join(f"<th{k}>{html.escape(c)}</th>" for c, k in zip(head, cls))
    body = "".join(
        "<tr>"
        + "".join(f"<td{gray if i in rows_ctl else k}>{c}</td>" for c, k in zip(r, cls))
        + "</tr>"
        for i, r in enumerate(rows)
    )
    top = heading("h3", title, whole) if title is not None else ""
    cap = "" if title is not None else f"<caption>{marks(whole)}</caption>"
    return (
        f'{top}<div class="scroll"><table data-basis="{whole}">{cap}'
        f"<thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>"
    )


def fake_labels(obj):
    """On a synthetic page every label reads 假数据 (G51e): no number on it is a result."""
    if isinstance(obj, str):  # a mixed title's two labels become one
        return re.sub(
            r'(?:<span class="basis (?:real|control)">[^<]*</span>)+', FAKE_LABEL, obj
        )
    if isinstance(obj, dict):
        return {k: fake_labels(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [fake_labels(v) for v in obj]
    return obj


def why(text: str) -> str:
    return f'<p class="why">{html.escape(text)}</p>'


# ---------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------


def run_numbers(
    run: Run, events: List[dict], normal_paths: int = st.NORMAL_PATHS
) -> Dict[str, Any]:
    """Every table of the DX69 sections for one run, from its daily series alone."""
    d = run.daily
    rf = d["rf"].to_numpy(float)
    spy = d["spy__total"].to_numpy(float)
    closes, dates = run.closes, list(d["date"])
    rows, base, normal = [], [], []
    for sid in run.series:
        total = d[f"{sid}__total"].to_numpy(float)
        row = st.full_row(
            total, rf, d[f"{sid}__gross"], d[f"{sid}__net"], spy, closes, dates, events
        )
        rows.append({"book": sid, **row})
        normal.append(
            {
                "book": sid,
                **st.normal_drawdown(total, paths=normal_paths),
                **st.tail_ratios(total),
            }
        )
    stats = pd.DataFrame(rows)
    for b in run.books:
        total = d[f"{b.id}__total"].to_numpy(float)
        k_exp = st.exposure_ratio(d[f"{b.id}__gross"], d[f"{b.reference}__gross"])
        exp = st.matched_book(d[f"{b.reference}__total"], rf, k_exp)
        beta = float(stats.set_index("book").loc[b.id, "beta"])
        bet = st.matched_book(spy, rf, beta)
        row = {
            "book": b.id,
            "reference": b.reference,
            "k_exposure": k_exp,
            "beta": beta,
        }
        for tag, series in (("exposure", exp), ("beta", bet)):
            x = st.excess_returns(series, rf)
            row[f"{tag}_sharpe"] = st.sharpe(x)
            row[f"{tag}_annual_return"] = st.annual_return(series)
            mdd = st.max_drawdown(series, closes)
            row[f"{tag}_max_drawdown"] = mdd["max_drawdown"]
            row[f"{tag}_mdd_peak"], row[f"{tag}_mdd_trough"] = (
                mdd["mdd_peak"],
                mdd["mdd_trough"],
            )
            row[f"{tag}_calmar"] = st.calmar(series)
        base.append(row)
    cases = ev.case_table(d, closes, events, run.series)
    return {
        "stats": stats,
        "baselines": pd.DataFrame(base),
        "normal": pd.DataFrame(normal),
        "cases": cases,
    }


def crosscheck_quantstats(run: Run, stats: pd.DataFrame) -> Dict[str, Any]:
    """The DX69 statistics against quantstats on the same series (G50 plan s.20.6): gap at most 1e-9."""
    try:
        import quantstats as qs
    except ImportError as exc:  # DX79: install nothing; stop and say which
        raise BuildError(
            "quantstats is not in this env (DX79: install nothing, say which package)"
        ) from exc
    d = run.daily
    index = pd.DatetimeIndex(d["date"])
    worst = 0.0
    for sid in run.series:
        total = pd.Series(d[f"{sid}__total"].to_numpy(float), index=index)
        excess = pd.Series(
            st.excess_returns(total.to_numpy(), d["rf"].to_numpy(float)), index=index
        )
        got = {
            "sharpe": qs.stats.sharpe(excess),
            "sortino": qs.stats.sortino(excess),
            "annual_return": qs.stats.cagr(total),
            "volatility": qs.stats.volatility(total),
            "max_drawdown": qs.stats.max_drawdown(total),
            "hit_rate_days": qs.stats.win_rate(excess),
        }
        mine = stats.set_index("book").loc[sid]
        for key in CROSSCHECK:
            gap = abs(float(got[key]) - float(mine[key]))
            if gap > QS_TOL:
                raise BuildError(
                    f"{run.run_id}/{sid}: {key} {mine[key]} differs from quantstats {got[key]}"
                )
            worst = max(worst, gap)
    return {"version": getattr(qs, "__version__", "?"), "max_gap": worst}


def extra_stats(run: Run) -> Optional[pd.DataFrame]:
    spec = run.meta.get("extra_stats")
    if not spec:
        return None
    frame = pd.read_csv(run.find(spec["file"]))
    return frame.set_index("book")


# ---------------------------------------------------------------------------
# HTML of the statistics sections
# ---------------------------------------------------------------------------


def stats_html(run: Run, numbers: Dict[str, Any], text: Dict[str, str]) -> str:
    names = run.names
    s = numbers["stats"].set_index("book")
    extra = extra_stats(run)
    cols = (run.meta.get("extra_stats") or {}).get("columns", {})
    head = [
        "组合",
        "夏普（超额）",
        "最大回撤",
        "回撤起止",
        "Calmar",
        "平均总敞口",
        "年化收益",
        "波动率",
        "Sortino",
        "日胜率",
        "平均净敞口",
    ] + [c["label"] for c in cols.values()]
    rows = []
    for sid in run.series:
        r = s.loc[sid]
        row = [
            html.escape(names[sid]),
            f"<b>{num(r['sharpe'])}</b>",
            f"<b>{pct(r['max_drawdown'])}</b>",
            f"{r['mdd_peak']} → {r['mdd_trough']}",
            f"<b>{num(r['calmar'])}</b>",
            f"<b>{pct(r['avg_gross'])}</b>",
            pct(r["annual_return"]),
            pct(r["volatility"]),
            num(r["sortino"]),
            pct(r["hit_rate_days"]),
            pct(r["avg_net"], sign=True),
        ]
        for key, c in cols.items():
            value = (
                extra.loc[sid, key]
                if extra is not None and sid in extra.index and key in extra.columns
                else np.nan
            )
            row.append(
                FORMATS[c.get("format", "num")](float(value))
                if pd.notna(value)
                else "—"
            )
        rows.append(row)
    basis = ["real"] * (len(head) - len(cols)) + [c["basis"] for c in cols.values()]
    out = [why(text["stats"]), table(head, rows, basis)]
    out.append(
        "<p>夏普、Sortino 用超额收益（减去当天 T-bill）；年化、波动、回撤、Calmar 用总收益；回撤从起点算，起点也算一个高点。"
        "按实际仓位，不加杠杆、不缩放。</p>"
    )
    b = numbers["baselines"]
    head = [
        "组合",
        "夏普",
        "最大回撤",
        "Calmar",
        "平均总敞口",
        "同敞口基准：参照 × k",
        "夏普",
        "最大回撤",
        "Calmar",
        "同 β 基准：SPY × β",
        "夏普",
        "最大回撤",
        "Calmar",
    ]
    rows = []
    for r in b.to_dict("records"):
        me = s.loc[r["book"]]
        rows.append(
            [
                html.escape(names[r["book"]]),
                num(me["sharpe"]),
                pct(me["max_drawdown"]),
                num(me["calmar"]),
                pct(me["avg_gross"]),
                f"{html.escape(names[r['reference']])} × {r['k_exposure']:.3f}",
                num(r["exposure_sharpe"]),
                pct(r["exposure_max_drawdown"]),
                num(r["exposure_calmar"]),
                f"β = {r['beta']:+.3f}",
                num(r["beta_sharpe"]),
                pct(r["beta_max_drawdown"]),
                num(r["beta_calmar"]),
            ]
        )
    out += [
        why(text["baselines"]),
        table(head, rows, "real"),
        "<p>同敞口基准：参照组合按 k = 本组合平均总敞口 ÷ 参照平均总敞口 缩放；同 β 基准：SPY 按本组合对 SPY 的 β 缩放（同一时段，事后匹配）。"
        "两者省下的资金都放现金、赚当天 T-bill（只缩放超过现金的那部分收益），不计成本和融券费。</p>",
    ]
    legs = [e for e in numbers["events"]]
    head = [
        "组合",
        "β（标准误）",
        "α 年化（标准误）",
        "下跌日 β",
        "上涨日 β",
        "SPY 最差 5% 日的日均收益",
        "月度偏度",
        "最差月份",
    ] + [f"事件 {e['id']}" for e in legs]
    rows = []
    for sid in run.series:
        r = s.loc[sid]
        rows.append(
            [
                html.escape(names[sid]),
                f"{r['beta']:+.2f}（{r['beta_se']:.2f}）",
                f"{pct(r['alpha'], sign=True)}（{pct(r['alpha_se'])}）",
                f"{r['beta_down']:+.2f}",
                f"{r['beta_up']:+.2f}",
                pct(r["spy_worst5_mean"], 2, sign=True),
                num(r["monthly_skew"]),
                f"{pct(r['worst_month'], sign=True)}（{r['worst_month_when']}）",
            ]
            + [pct(r["legs"][int(e["id"])], sign=True) for e in legs]
        )
    out += [
        why(text["tail"]),
        table(head, rows, "real"),
        "<p>β、α：组合日超额收益对 SPY 日超额收益回归，α 乘 252，标准误用 Newey-West（21 日）。下跌日 / 上涨日 β 分别回归，各带截距。"
        "事件 n：从 SPY 高点收盘到低点收盘的累计收益。</p>",
    ]
    nrm = numbers["normal"].set_index("book")
    head = [
        "组合",
        "实际最大回撤",
        "正态模型：中位数",
        "正态模型：95% 分位",
        "实际回撤在正态模型里的分位",
        "99% VaR：实际 / 正态",
        "99% ES：实际 / 正态",
    ]
    rows = []
    for sid in run.series:
        r = nrm.loc[sid]
        rows.append(
            [
                html.escape(names[sid]),
                pct(r["mdd_actual"]),
                pct(r["mdd_normal_p50"]),
                pct(r["mdd_normal_p95"]),
                f"<b>{pct(r['mdd_percentile'], 0)}</b>",
                f"{pct(r['var99_real'], 2)} / {ctl(pct(r['var99_normal'], 2))}（×{r['var99_ratio']:.2f}）",
                f"{pct(r['es99_real'], 2)} / {ctl(pct(r['es99_normal'], 2))}（×{r['es99_ratio']:.2f}）",
            ]
        )
    paths = int(nrm["normal_paths"].iloc[0])
    out += [
        why(text["normal"]),
        # the normal model is a simulated ruler; where the real drawdown falls on it, and the ratios, are real
        table(
            head, rows, ["real", "real", "control", "control", "real", "real", "real"]
        ),
        f"<p>正态模型：日对数收益独立同分布、均值和波动取本组合自己的，长度相同，模拟 {paths:,} 条路径。VaR、ES 用日对数收益，"
        "正态值 = 2.326σ − μ 和 2.665σ − μ。</p>",
    ]
    return "".join(out)


def window_note(e: dict, sessions_after: int) -> str:
    text = f"窗口 {e['window_start']} → {e['window_end']}；高点 {e['peak']}，低点 {e['trough']}（{e['sessions']} 个交易日）。"
    if e["clipped_end"]:
        text += f"<b>窗口在数据末尾被截断：低点后只有 {sessions_after} 个交易日。</b>"
    if e["clipped_start"]:
        text += "<b>窗口在数据起点被截断。</b>"
    if e["open"]:
        text += "这一段到数据末尾还没有确认见底。"
    return text


def case_blocks(run: Run, numbers: Dict[str, Any], events: List[dict]) -> List[dict]:
    names = run.names
    cases = numbers["cases"]
    closes = run.closes
    where = {c: k for k, c in enumerate(closes)}
    own = {}
    path = run.find("case_sentences.json")
    if path.exists():
        own = {
            int(k): v for k, v in json.loads(path.read_text(encoding="utf-8")).items()
        }
    focus = run.meta.get("case_books") or [b.id for b in run.books[:2]]
    blocks = []
    head = ["组合", "事件前 收益", "事件前 最大回撤", "期间 收益", "期间 最大回撤", "事件后 收益", "事件后 最大回撤"]
    for e in events:
        t = cases[cases["event"] == e["id"]].set_index("book")
        rows = [
            [html.escape(names[sid])]
            + [
                pct(t.loc[sid, f"{s}_{k}"], sign=k == "return")
                for s in ("before", "during", "after")
                for k in ("return", "max_drawdown")
            ]
            for sid in run.series
        ]
        if int(e["id"]) in own:
            sentences = own[int(e["id"])]
        else:
            during = {
                sid: float(t.loc[sid, "during_return"])
                for sid in focus + ["spy", "equal_weight"]
            }
            sentences = []
            for k, b in enumerate(focus):
                said = ev.case_sentences(
                    ev.case_facts(run.daily, closes, e, b), names[b], during, names
                )
                sentences += said[:2] if k == 0 else said[:1]
            sentences.append(said[2])
        lo, i, j, hi = (
            where[e[k]] for k in ("window_start", "peak", "trough", "window_end")
        )
        blocks.append(
            {
                "id": e["id"],
                "title": f"{e['id']}. {html.escape(e['name'])}（SPY {e['spy_return']:+.1%}）"
                + marks("real"),
                "note": window_note(e, hi - j),
                "sentences": [html.escape(s) for s in sentences],
                "table": table(head, rows, "real"),
                "basis": "real",
                "lo": lo,
                "peak": i,
                "trough": j,
                "hi": hi,
            }
        )
    return blocks


# ---------------------------------------------------------------------------
# The ML sections (DX79 sections 1 and 2)
# ---------------------------------------------------------------------------


def render_math(latex: str) -> str:
    """Formula pre-rendered to inline SVG with matplotlib's mathtext (no network call, no MathJax)."""
    import matplotlib
    from matplotlib.figure import Figure

    with matplotlib.rc_context(
        {"svg.hashsalt": "ml_deliverable", "svg.fonttype": "path"}
    ):
        fig = Figure(figsize=(0.01, 0.01))
        fig.text(0, 0, f"${latex}$", fontsize=15)
        buf = io.BytesIO()
        fig.savefig(
            buf,
            format="svg",
            bbox_inches="tight",
            pad_inches=0.04,
            transparent=True,
            metadata={"Date": None},
        )
    svg = buf.getvalue().decode("utf-8")
    return svg[svg.index("<svg") :]


SHOWN_METRICS = ("auc_within", "auc_pooled", "macro_f1", "m2_auc", "m2_f1")


def _ref_text(x: dict) -> str:
    """One reference of references.csv: name, value, ± sd, draws and its note beside it."""
    sd = f" ± {x['sd']:.3f}" if pd.notna(x.get("sd")) else ""
    n = f"，{int(x['n_draws'])} 次" if pd.notna(x.get("n_draws")) else ""
    note = str(x.get("note")) if pd.notna(x.get("note")) else ""
    note = f'<span class="note">（{html.escape(note)}）</span>' if note.strip() else ""
    return f"{html.escape(str(x['reference']))} {x['value']:.3f}{sd}{n}{note}"


def _refs(run: Run, model: str, metric: str) -> str:
    r = run.ml["references"]
    rows = r[(r["model"] == model) & (r["metric"] == metric)]
    parts = [_ref_text(x) for x in rows.to_dict("records")]
    return "；".join(parts) if parts else "—"


def _base_rate_row(frame: pd.DataFrame, classes: list) -> Optional[Dict[str, float]]:
    cols = [f"ref_base__{c}" for c in classes]
    if not all(c in frame.columns for c in cols):
        return None
    within = mm.auc_within(frame, classes, prefix="ref_base__")
    return {
        "auc_within": within["auc"],
        "auc_pooled": mm.auc_pooled(frame, classes, prefix="ref_base__"),
        "macro_f1": mm.f1_block(frame, classes, prefix="ref_base__")["macro_f1"],
    }


def _figure(data: list, layout: dict) -> Dict[str, Any]:
    return {"data": data, "layout": layout}


def ml_html(run: Run, text: Dict[str, str]) -> tuple:
    """Section 1 (model quality) as HTML plus its Plotly figures, and section 2 (derivation) as HTML."""
    meta, ml = run.meta, run.ml
    classes = list(meta["classes"])
    threshold = float(meta.get("f1_threshold", 0.5))
    models = {m["id"]: m["name"] for m in meta["models"]}
    out, figures = [why(text["auc"])], {}
    for mid, name in models.items():
        frame = ml["m1"][mid]
        t = mm.model_one_table(frame, classes)
        head = [
            "测试年",
            "事件",
            "ETF × 年 AUC（主读数）",
            "层数（跳过）",
            "合并 AUC（不作主读数）",
            "一对其余宏 AUC",
            "宏 F1",
        ]
        rows = [
            [
                r["test_year"],
                f"{r['events']:,}",
                f"<b>{num(r['auc_within'], 3)}</b>",
                f"{r['strata']}（{r['strata_skipped']}）",
                num(r["auc_pooled"], 3),
                num(r["macro_auc"], 3),
                num(r["macro_f1"], 3),
            ]
            for r in t.to_dict("records")
        ]
        base = _base_rate_row(frame, classes)
        if base:
            rows.append(
                [
                    "参照：各 ETF 测试年开始前已结束标签的类别份额（一年内不变）",
                    "",
                    num(base["auc_within"], 3)
                    + '<span class="note">（按构造读 0.5：一层之内分数相同）</span>',
                    "",
                    num(base["auc_pooled"], 3),
                    "",
                    num(base["macro_f1"], 3),
                ]
            )
        rows.append(
            [
                "参照：打乱标签（负对照）",
                "",
                _refs(run, mid, "auc_within"),
                "",
                _refs(run, mid, "auc_pooled"),
                "",
                _refs(run, mid, "macro_f1"),
            ]
        )
        what = (
            "P(+1) − P(−1)，只比 +1 和 −1 的事件" if len(classes) == 3 else f"P({classes[-1]})"
        )
        out.append(
            table(
                head,
                rows,
                "real",
                control_rows=[len(rows) - 1],
                title=f"模型一：{html.escape(name)}（AUC 的打分 = {what}）",
            )
        )
        if mid == list(models)[0]:
            out.append(why(text["f1"]))
        f1 = mm.f1_block(frame, classes)
        head = ["类别", "F1", "精确率", "召回率", "事件"]
        rows = [
            [
                c,
                num(v["f1"], 3),
                num(v["precision"], 3),
                num(v["recall"], 3),
                f"{v['n']:,}",
            ]
            for c, v in f1["per_class"].items()
        ]
        conf = table(
            ["真实 \\ 预测"] + [str(c) for c in classes],
            [
                [str(c)] + [f"{v:,}" for v in row]
                for c, row in zip(classes, f1["confusion"])
            ],
            "real",
        )
        out.append(
            f"<p>合并的各类 F1（取概率最大的类别）：宏 F1 {num(f1['macro_f1'], 3)}；F1 没有天然的零点，参照见上表最后两行。</p>"
            + table(head, rows, "real")
            + "<p>混淆矩阵（行 = 真实，列 = 预测）：</p>"
            + conf
        )
        if mid in ml["m2"]:
            t2 = mm.model_two_table(ml["m2"][mid], threshold)
            head = [
                "测试年",
                "信号",
                "AUC（q）",
                f"F1（q > {threshold:g}）",
                "精确率",
                "召回率",
                "Brier",
                "对数损失",
                "元标签为 1 的比例",
            ]
            rows = [
                [
                    r["test_year"],
                    f"{r['signals']:,}",
                    num(r["auc"], 3),
                    f"<b>{num(r['f1'], 3)}</b>",
                    num(r["precision"], 3),
                    num(r["recall"], 3),
                    num(r["brier"], 4),
                    num(r["log_loss"], 4),
                    pct(r["base_rate"]),
                ]
                for r in t2.to_dict("records")
            ]
            rows.append(
                [
                    "参照：打乱标签",
                    "",
                    _refs(run, mid, "m2_auc"),
                    _refs(run, mid, "m2_f1"),
                    "",
                    "",
                    "",
                    "",
                    "",
                ]
            )
            out.append(
                table(
                    head,
                    rows,
                    "real",
                    control_rows=[len(rows) - 1],
                    title=f"模型二（元标签）：{html.escape(name)}",
                )
            )
    refs = ml["references"]
    other = refs[~refs["metric"].isin(SHOWN_METRICS)]
    if not other.empty:  # nothing in references.csv is left off the page
        out.append(  # references.csv holds simulated rulers only (shuffled labels, random-price worlds, a coin)
            table(
                ["模型", "读数", "参照"],
                [
                    [
                        html.escape(str(x["model"])),
                        html.escape(str(x["metric"])),
                        _ref_text(x),
                    ]
                    for x in other.to_dict("records")
                ],
                "control",
                title="其他参照（references.csv）",
            )
        )
    # calibration of the probability that sets the size
    out.append(why(text["calibration"]))
    curves = []
    source = meta.get("bet_probability", "m2")
    for mid, name in models.items():
        if source == "m2" and mid in ml["m2"]:
            f = ml["m2"][mid]
            cal = mm.calibration(f["q"], f["y"])
        else:
            f = ml["m1"][mid]
            cal = mm.calibration(
                f[f"p__{classes[-1]}"], (f["y"] == classes[-1]).astype(int)
            )
        curves.append(
            {
                "type": "scatter",
                "mode": "lines+markers",
                "name": f"{name}（Brier {cal['brier']:.4f}，对数损失 {cal['log_loss']:.4f}）",
                "x": [c["mean_p"] for c in cal["curve"]],
                "y": [c["hit"] for c in cal["curve"]],
            }
        )
    lo = min([min(c["x"] + c["y"]) for c in curves] + [0.3])
    hi = max([max(c["x"] + c["y"]) for c in curves] + [0.7])
    curves.append(
        {
            "type": "scatter",
            "mode": "lines",
            "name": "完全校准",
            "x": [lo, hi],
            "y": [lo, hi],
            "line": {"dash": "dot", "color": "#9ca3af"},
        }
    )
    figures[f"cal_{run.run_id}"] = _figure(
        curves,
        {
            "height": 380,
            "margin": {"l": 50, "r": 20, "t": 10, "b": 40},
            "xaxis": {"title": {"text": "预测概率（10 个等频箱的均值）"}},
            "yaxis": {"title": {"text": "实际命中率"}},
            "legend": {"orientation": "h", "y": -0.25},
        },
    )
    out.append(chart(f"cal_{run.run_id}", "real"))
    # importance
    out.append(why(text["importance"]))
    imp = ml["importance"]
    noise = ml.get("noise")
    for level, label in (("family", "按特征族"), ("feature", "逐个特征")):
        part = imp[imp["level"] == level]
        if part.empty:
            continue
        order = list(dict.fromkeys(part.sort_values("value")["name"]))
        traces = []
        for k, (mid, name) in enumerate(models.items()):
            g = part[part["model"] == mid].set_index("name").reindex(order)
            below = g["below_power"].fillna(False).astype(bool)
            colors = ["#9ca3af" if b else PALETTE[1 + k] for b in below]
            # scatter marks sit on their model's bar: scattermode "group" with the bar's offsetgroup, horizontal
            group = {"offsetgroup": str(mid), "alignmentgroup": "imp", "y": order}
            traces.append(
                {
                    "type": "bar",
                    "orientation": "h",
                    "name": html.escape(name),
                    **group,
                    "x": g["value"].tolist(),
                    "marker": {"color": colors},
                    "error_x": {
                        "type": "data",
                        "symmetric": False,
                        "array": (g["hi"] - g["value"]).tolist(),
                        "arrayminus": (g["value"] - g["lo"]).tolist(),
                    },
                    "text": ["低于检出能力" if b else "" for b in below],
                    "textposition": "outside",
                    "hovertemplate": "%{y}<br>%{x:.4f}<extra>"
                    + html.escape(name)
                    + "</extra>",
                }
            )
            marks = (
                (
                    "noise_p95",
                    "噪声带 95% 分位",
                    {"symbol": "line-ns-open", "size": 14, "color": "#111827"},
                ),
                (
                    "noise_median",
                    "噪声中位数",
                    {"symbol": "diamond-open", "size": 9, "color": "#374151"},
                ),
            )
            for col, what, marker in marks:
                if col in g.columns and g[col].notna().any():
                    traces.append(
                        {
                            "type": "scatter",
                            "mode": "markers",
                            "name": f"{html.escape(name)} {what}（模拟对照）",
                            "orientation": "h",
                            **group,
                            "x": g[col].tolist(),
                            "marker": marker,
                            "hovertemplate": "%{y}<br>%{x:.4f}<extra>"
                            + what
                            + "</extra>",
                        }
                    )
            if noise is not None:
                d = noise[(noise["model"] == str(mid)) & (noise["level"] == level)]
                d = d[d["name"].isin(order)]
                if not d.empty:
                    traces.append(
                        {
                            "type": "scatter",
                            "mode": "markers",
                            "name": f"{html.escape(name)} 打乱标签的原值（模拟对照）",
                            "offsetgroup": str(mid),
                            "alignmentgroup": "imp",
                            "orientation": "h",
                            "y": d["name"].tolist(),
                            "x": d["value"].astype(float).tolist(),
                            "marker": {
                                "symbol": "circle",
                                "size": 5,
                                "color": "rgba(55,65,81,0.45)",
                            },
                            "hovertemplate": "%{y}<br>%{x:.4f}<extra>打乱标签的一次</extra>",
                        }
                    )
        fid = f"imp_{level}_{run.run_id}"
        figures[fid] = _figure(
            traces,
            {
                "height": max(260, 26 * len(order) * len(models)) + 70,
                "barmode": "group",
                "scattermode": "group",
                "margin": {"l": 140, "r": 40, "t": 80, "b": 45},
                "xaxis": {"title": {"text": "样本外置换重要性（成绩下降）"}},
                "legend": {"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom"},
            },
        )
        # bars are the real run; the noise band and the shuffled-label draws are simulated rulers
        ruler = noise is not None or any(
            c in part.columns and part[c].notna().any()
            for c in ("noise_p95", "noise_median")
        )
        out.append(f"<h3>{label}</h3>" + chart(fid, "mixed" if ruler else "real"))
    if (
        noise is not None
    ):  # the raw draws beside the band (B5): median, 95% point, then every value
        rows = []
        for (mid, level, name), d in noise.groupby(
            ["model", "level", "name"], sort=False
        ):
            r = imp[
                (imp["model"].astype(str) == mid)
                & (imp["level"].astype(str) == level)
                & (imp["name"].astype(str) == name)
            ]
            r = r.iloc[0]
            values = sorted(d["value"].astype(float))
            rows.append(
                [
                    html.escape(models.get(mid, mid)),
                    html.escape(name),
                    num(float(r["value"]), 4),
                    num(float(r["noise_median"]), 4),
                    num(float(r["noise_p95"]), 4),
                    f"{len(values)}",
                    '<span class="draws">'
                    + "，".join(f"{v:.4f}" for v in values)
                    + "</span>",
                ]
            )
        out.append(
            table(
                ["模型", "特征族 / 特征", "重要性", "噪声中位数", "噪声 95% 分位", "次数", "打乱标签的原值（从小到大）"],
                rows,
                ["real", "real", "real", "control", "control", "control", "control"],
                title="噪声带背后的原值（打乱标签）",
            )
        )
    notes = imp[imp["below_power"].fillna(False).astype(bool)]
    if not notes.empty:
        out.append(
            '<p class="below">灰色 = 对照标为“低于检出能力”（below detection power）：'
            + "；".join(
                html.escape(f"{r['model']} · {r['name']}")
                for r in notes.to_dict("records")
            )
            + "。</p>"
        )
    note = (
        imp["note"].fillna("").astype(str)
        if "note" in imp.columns
        else pd.Series("", index=imp.index)
    )
    for r in imp[note.str.len() > 0].to_dict("records"):
        out.append(
            f"<p>{html.escape(r['model'])} · {html.escape(r['name'])}：{html.escape(str(r['note']))}</p>"
        )
    for extra in meta.get("extra_tables", []):
        frame = pd.read_csv(run.find(extra["file"]))
        head = [str(c) for c in frame.columns]
        basis = extra["basis"]  # declared in run.json, checked by the schema (G51e)
        out.append(
            table(
                head,
                [[html.escape(str(v)) for v in r] for r in frame.values.tolist()],
                basis if isinstance(basis, str) else [basis[c] for c in head],
                title=html.escape(extra["title"]),
            )
        )
        if extra.get("note"):
            out.append(f"<p>{html.escape(extra['note'])}</p>")
    below = meta.get("below_detection_power") or []
    if below:
        out.append(
            '<p class="below">对照标为“低于检出能力”的读数：'
            + "；".join(html.escape(f"{b['what']}（{b.get('where', '')}）") for b in below)
            + "。</p>"
        )
    deriv = ml["derivation"]
    d_out = [
        why(text["derivation"]),
        f"<p><b>时点：</b>{html.escape(deriv['timing'])}</p>",
    ]
    for k, step in enumerate(deriv["steps"], 1):
        d_out.append(
            f"<h3>第 {k} 步：{html.escape(step['name'])}</h3><div class=\"math\">{render_math(step['latex'])}</div>"
        )
        if step.get("numbers"):
            d_out.append(f"<p><b>固定的数：</b>{html.escape(step['numbers'])}</p>")
        if step.get("plain"):
            d_out.append(f"<p>{html.escape(step['plain'])}</p>")
    ex = deriv["example"]
    d_out.append(
        table(
            ["这一步", "数值"],
            [[html.escape(str(a)), html.escape(str(b))] for a, b in ex["rows"]],
            "real",
            title=f"一个真实算例：{html.escape(str(ex.get('asset', '')))}，{html.escape(str(ex.get('date', '')))}",
        )
    )
    if deriv.get("exposure"):
        d_out.append(
            "<p>每一步平均改变多少总敞口：</p>"
            + table(
                ["这一步", "平均总敞口"],
                [
                    [html.escape(e["step"]), pct(float(e["avg_gross"]))]
                    for e in deriv["exposure"]
                ],
                "real",
            )
        )
    return "".join(out), figures, "".join(d_out)


def controls_html(run: Run) -> str:
    """Portfolio-level control values (controls.csv): value, the line and which side passes, the builder's verdict."""
    c = run.controls
    if c is None:
        return "<p>这次运行没有组合层面的对照。</p>"
    rows = []
    for r in c.to_dict("records"):
        fmt = FORMATS[r["format"]] if pd.notna(r["format"]) else FORMATS["num3"]
        if pd.isna(r["passed"]):
            line, verdict = "—", '<span class="gray">不设线（只作参照）</span>'
        else:
            side = "低于" if r["pass_if"] == "below" else "高于"
            line = f"{side} {fmt(float(r['line']))} 算过"
            verdict = "<b>过</b>" if r["passed"] else '<b class="bad">没过</b>'
        rows.append(
            [
                html.escape(str(r["name"])),
                fmt(float(r["value"])),
                line,
                verdict,
                f"{int(r['draws'])}" if pd.notna(r["draws"]) else "—",
                html.escape(str(r["note"])) if pd.notna(r["note"]) else "",
            ]
        )
    # controls.csv holds the portfolio-level rulers: values from shuffled labels or simulated worlds (G51e)
    return table(["对照", "读数", "线", "结果", "抽样次数", "说明"], rows, "control")


def compare_html(dlv: Deliverable, numbers: Dict[str, Dict[str, pd.DataFrame]]) -> str:
    """The cross-run table (compare.csv): one column per run; a ``book`` + ``stat`` row is filled from the
    builder's own statistics table of that run (marked †), so it cannot drift from the run's own section.
    """
    cmp = dlv.compare
    runs = [r for r in dlv.runs if r.run_id in set(cmp["run"])]
    rows, filled, ruler = [], False, []
    basis = dlv.config["compare_basis"]  # one for the table, or one per section (G51e)
    for (section, metric), g in cmp.groupby(["section", "metric"], sort=False):
        if (basis if isinstance(basis, str) else basis[str(section)]) == "control":
            ruler.append(len(rows))
        fmts = g["format"].dropna()
        fmt = FORMATS[fmts.iloc[0]] if len(fmts) else FORMATS["num3"]
        cells = []
        for run in runs:
            x = g[g["run"] == run.run_id]
            if x.empty:
                cells.append("—")
                continue
            x = x.iloc[0]
            if pd.notna(x["stat"]):
                stats = numbers[run.run_id]["stats"].set_index("book")
                if x["stat"] not in stats.columns:
                    raise BuildError(
                        f"compare.csv: '{x['stat']}' is not a statistic the builder computes "
                        f"({', '.join(c for c in stats.columns if c != 'legs')})"
                    )
                value = stats.loc[x["book"], x["stat"]]
                if not isinstance(value, (int, float, np.floating, np.integer)):
                    raise BuildError(
                        f"compare.csv: '{x['stat']}' is not a number ({value})"
                    )
                cells.append(fmt(float(value)) + "†")
                filled = True
            else:
                cells.append(fmt(float(x["value"])))
        notes = "；".join(
            dict.fromkeys(str(v) for v in g["note"].dropna() if str(v).strip())
        )
        rows.append(
            [html.escape(str(section)), html.escape(str(metric))]
            + cells
            + [html.escape(notes)]
        )
    head = ["部分", "读数"] + [r.meta["title"] for r in runs] + ["说明"]
    foot = (
        '<p class="gray">† 由构造器从这次运行自己的每日序列算出（和下面各运行的统计表是同一个数）。</p>' if filled else ""
    )
    return table(head, rows, "real", control_rows=ruler) + foot


# ---------------------------------------------------------------------------
# Positions, per-underlying series and the payload
# ---------------------------------------------------------------------------


def asset_order(run: Run) -> tuple:
    a = run.assets.sort_values(["class_order", "class", "asset"])
    groups = [
        [c, int(n)]
        for c, n in a.groupby(["class_order", "class"], sort=True)
        .size()
        .reset_index()[["class", 0]]
        .values
    ]
    return list(a["asset"]), groups


def dense(
    frame: pd.DataFrame,
    rows: List[str],
    cols: List[str],
    value: str = "weight",
    fill: float = 0.0,
) -> np.ndarray:
    m = frame.pivot(index="date", columns="asset", values=value)
    return m.reindex(index=rows, columns=cols).fillna(fill).to_numpy(float)


def heat_payload(run: Run, tickers: List[str]) -> tuple:
    pos = list(run.daily["position_date"])
    scale = run.meta.get("heat_scale", "max")
    heat, maxw = {}, {}
    for b in run.books:
        w = dense(run.weights[b.id], pos, tickers)
        if scale == "slot":
            share = w * run.daily["n_eligible"].to_numpy(float)[:, None]
            maxw[b.id] = None
        else:
            top = float(np.abs(w).max()) or 1.0
            share, maxw[b.id] = w / top, top / 100
        z = np.clip(np.round(100 * share), -100, 100).astype(np.int8)
        heat[b.id] = pk.heat_blob(z)
    return heat, maxw, scale


UNDER_LABELS = {
    "price": "价格（起点 = 1）",
    "contrib": "累计贡献",
    "weight": "持有权重",
    "p_m1": "模型一概率",
    "q": "模型二概率 q",
    "size": "下注大小 m",
    "target_weight": "目标权重",
    "direction": "方向",
    "sigma": "年化波动",
    "trade": "成交",
}
# where a model output is drawn in the per-underlying view (G51d, PP-127): one sub-panel per scale below the
# weights, so a probability (0 to 1), a direction (-1, 0, +1) and an annual volatility each read on their own axis;
# a weight-like field shares the held weight's axis
UNDER_PANEL = {
    "target_weight": "weight",
    "trade": "weight",
    "p_m1": "prob",
    "q": "prob",
    "size": "prob",
    "direction": "direction",
    "sigma": "vol",
}
# sub-panel -> (its intuition panel, its name on the page)
UNDER_SUBPANELS = {
    "prob": ("under_prob", "概率与下注大小"),
    "direction": ("under_direction", "方向"),
    "vol": ("under_vol", "年化波动"),
}


def sample_points(closes: List[str], every: Any = 5) -> List[int]:
    """The closes the per-underlying view keeps: every ``every`` sessions, ``"week"`` for the last close of each
    calendar week (the close a weekly book trades at) or ``"day"`` for all; the first and the last close always.
    """
    n = len(closes) - 1
    if every == "week":
        week = pd.DatetimeIndex(closes).to_period("W")
        last = np.flatnonzero(np.append(week[1:] != week[:-1], True))
        return sorted(set(last.tolist()) | {0, n})
    if every == "day":
        return list(range(n + 1))
    if isinstance(every, bool) or not isinstance(every, int) or every < 1:
        raise BuildError(
            f"sample_every must be a whole number of sessions, 'week' or 'day', not {every!r}"
        )
    return sorted(set(range(0, n + 1, every)) | {n})


def hidden_changes(held: np.ndarray, idx: List[int]) -> int:
    """Position changes at closes the view leaves out (row k is the weight set at close k): trades the chart cannot
    show, though every statistic counts them."""
    change = np.diff(held, axis=0, prepend=np.zeros((1, held.shape[1]))) != 0
    kept = np.zeros(len(held), dtype=bool)
    kept[idx] = True
    return int(change[~kept].sum())


def under_payload(
    run: Run,
    tickers: List[str],
    packers: Optional[Dict[str, pk.Underlying]] = None,
    at: int = 0,
) -> Dict[str, Any]:
    """Per underlying, at the sampled closes: rebased price, then per book the cumulative contribution, the held weight
    and the model outputs that book has. The values go into ``packers`` (one :class:`.pack.Underlying` per underlying
    for the whole page; this run is the ``at``-th); what is returned tells the page script how to read them.
    """
    packers = {} if packers is None else packers
    d = run.daily
    every = run.meta.get("sample_every", 5)
    idx = sample_points(run.closes, every)
    rets = dense(
        run.asset_returns.rename(columns={"ret": "weight"}), list(d["date"]), tickers
    )
    price = np.vstack([np.ones(len(tickers)), np.cumprod(1 + rets, axis=0)])[idx]
    listed = list(run.meta.get("position_fields") or [])
    # a model output is shown for the books whose weights file has it and left blank for the others (G51b)
    extra = {
        b.id: [f for f in listed if f in run.weights[b.id].columns] for b in run.books
    }
    pos = list(d["position_date"])
    rf = d["rf"].to_numpy(float)[:, None]
    # (field, values, basis): a contribution is coded against its book's weight and the price (pack mode 2)
    names, columns, hidden = [["", "price"]], [("price", price, None)], {}
    for b in run.books:
        w = dense(run.weights[b.id], pos, tickers)
        if b.id in run.contrib:
            c = dense(
                run.contrib[b.id].rename(columns={"contribution": "weight"}),
                list(d["date"]),
                tickers,
            )
        else:
            c = w * (rets - rf)
        held = np.vstack([w, w[-1:]])
        hidden[b.id] = hidden_changes(held, idx)
        cum = np.vstack([np.zeros(len(tickers)), np.cumsum(c, axis=0)])
        columns += [
            ("weight", held[idx], None),
            ("contrib", cum[idx], (len(columns), 0)),
        ]
        names += [[b.id, "weight"], [b.id, "contrib"]]
        for f in extra[b.id]:
            # blank (NaN) where the book holds no row for that date and asset
            v = dense(run.weights[b.id], pos, tickers, f, fill=np.nan)
            columns.append((f, np.vstack([v, v[-1:]])[idx], None))
            names.append([b.id, f])
    for k, t in enumerate(tickers):
        u = packers.setdefault(t, pk.Underlying(list(pk.KINDS)))
        while len(u.slots) < at:
            u.run()  # an earlier run without this underlying
        u.run()
        for kind, values, basis in columns:
            u.add(values[:, k], kind, basis)
    shown = ["price", "contrib", "weight"] + [
        f for f in listed if any(f in e for e in extra.values())
    ]
    return {
        "run": at,
        "idx": idx,
        "every": every,
        "names": names,
        "extra": extra,
        "listed": shown[3:],
        "labels": {f: UNDER_LABELS.get(f, f) for f in shown},
        "panel": {f: UNDER_PANEL[f] for f in shown[3:]},
        "hover": {f: pk.KINDS[f].hover for f in shown},
        "steps": {f: pk.KINDS[f].step for f in shown},
        "hidden": hidden,
    }


def packed_note(run: Run, under: Optional[Dict[str, Any]]) -> str:
    """What the page rounds and how far, and for an ML page how the per-underlying view is sampled (G51c)."""
    eq = pk.KINDS["equity"].step
    rounding = f"<p>页面里的曲线按固定步长取整后存放（页面不超过 {MAX_KB:,} KB）：组合净值{eq}，仓位热图是整数百分比"
    if under is None:
        return rounding + "。统计量和案例表都用没取整的保存输出算。</p>"
    every = under["every"]
    when = {"week": "每周最后一个收盘（周度调仓的组合就在这个收盘调仓）", "day": "每个收盘"}.get(
        every, f"每 {every} 个交易日"
    )
    names = run.names
    moved = {b: n for b, n in under["hidden"].items() if n}
    trades = (
        "取样点之间的调仓（图上看不到，统计量照算）："
        + "；".join(f"{html.escape(names.get(b, b))} {n:,} 次" for b, n in moved.items())
        + "。"
        if moved
        else "每次调仓都落在取样点上，图上的进场、离场、反手一个不漏。"
    )
    steps = "；".join(
        f"{under['labels'][f]} {under['steps'][f]}" for f in under["steps"]
    )
    return (
        f"<p>逐只标的的曲线取{when}的点，共 {len(under['idx']):,} 个（组合层面的曲线是每日的）。{trades}</p>"
        f"{rounding}；逐只标的：{steps}。悬停显示的位数与步长相同；统计量和案例表都用没取整的保存输出算。</p>"
    )


def run_payload(
    run: Run,
    numbers: Dict[str, Any],
    events: List[dict],
    text: Dict[str, str],
    kind: str,
    packers: Optional[Dict[str, pk.Underlying]] = None,
    at: int = 0,
) -> tuple:
    tickers, groups = asset_order(run)
    heat, maxw, scale = heat_payload(run, tickers)
    eq = {}
    for sid in run.series:
        # the page draws the drawdown from this curve the way stats.equity does (peak at least the start, 1)
        e, _ = st.equity(run.daily[f"{sid}__total"].to_numpy(float))
        eq[sid] = pk.series_blob(np.concatenate([[1.0], e]), "equity")
    pos = list(run.daily["position_date"])
    colors = {}
    for k, b in enumerate(run.books):
        colors[b.id] = b.color or PALETTE[k % len(PALETTE)]
    for b in run.benchmarks:
        colors[b["id"]] = BENCH_COLOR[b["id"]]
    s = numbers["stats"].set_index("book")
    names = run.names
    payload = {
        "title": run.meta["title"],
        "books": [{"id": b.id, "name": b.name} for b in run.books],
        "series": run.series,
        "names": names,
        "colors": colors,
        "visible": {
            **{b.id: b.visible for b in run.books},
            "spy": True,
            "equal_weight": True,
        },
        "bold": [run.books[0].id, "spy"],
        # the position dates are the closes but the last, unless a run says otherwise
        "pos": None if pos == run.closes[:-1] else pk.dates(pos),
        "closes": pk.dates(run.closes),
        "tickers": tickers,
        "groups": groups,
        "assetNames": dict(zip(run.assets["asset"], run.assets["name"].astype(str))),
        "assetClass": dict(zip(run.assets["asset"], run.assets["class"].astype(str))),
        "scale": scale,
        "heatText": "占 1/N 一份的" if scale == "slot" else "占本组合最大单只仓位的",
        "neligible": pk.series_blob(run.daily["n_eligible"].to_numpy(float), "count")
        if scale == "slot"
        else None,
        "maxw": maxw,
        "eq": eq,
        "heat": heat,
        "avg": {sid: float(s.loc[sid, "avg_gross"]) for sid in run.series},
        "events": [
            {k: e[k] for k in ("id", "name", "peak", "trough", "spy_return")}
            for e in events
        ],
        "cases": case_blocks(run, numbers, events),
        "html": {
            "stats": stats_html(run, numbers, text),
            "controls": controls_html(run),
        },
        "under": None,
        "ml": None,
    }
    if kind == "ml":
        section, figures, deriv = ml_html(run, text)
        payload["html"]["ml"] = section
        payload["html"]["derivation"] = deriv
        payload["ml"] = {"figures": figures}
        payload["under"] = under_payload(run, tickers, packers, at)
    payload["html"]["sampled"] = packed_note(run, payload["under"])
    return payload, tickers


# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------


def inputs_sha256(dlv: Deliverable) -> str:
    """Hash of every saved output the page reads (staleness check for the lead's deliverable check): sha256 over
    each input's key and content hash, so it can be recomputed from ``inputs_manifest.json`` when the large inputs
    are not on the machine (:func:`.schema.verify_inputs`)."""
    return verify_inputs(dlv.folder).stamp


def page_panels(kind: str, compare: bool = False, controls: bool = False) -> List[str]:
    """Every panel that needs its intuition line (DX85): the pack's, the ML page's, and the optional tables."""
    return (
        PACK_PANELS
        + (ML_PANELS if kind == "ml" else [])
        + (["compare"] if compare else [])
        + (["controls"] if controls else [])
    )


def under_why(text: Dict[str, str]) -> str:
    """The intuition line of each model-output sub-panel; the page script shows those it draws (G51d)."""
    lines = "".join(
        f'<p class="why" data-panel="{p}"><b>{html.escape(name)}：</b>{html.escape(text[panel])}</p>'
        for p, (panel, name) in UNDER_SUBPANELS.items()
    )
    return f'<div id="under-why" hidden>{lines}</div>'


def banner_html(dlv: Deliverable) -> str:
    """The strip that stays at the top while the page scrolls (G51e): made-up data, or a real run with the rows of
    the look log it read, their commits and data cutoffs."""
    if dlv.source == "synthetic":
        text = f"{SYNTHETIC_MARK} 这一页的数都是编造的，只用来检查页面，不是任何研究的读数"
        where = ""
    else:
        looks = dlv.looks
        rows = "、".join(str(look.row) for look in looks)
        commits = "、".join(dict.fromkeys(look.commit[:7] for look in looks))
        cutoffs = "、".join(sorted({look.data_to for look in looks}))
        text = f"真实运行 · 查看记录第 {rows} 行 · 提交 {commits} · 数据截止 {cutoffs} · {BACKTEST}"
        where = f' title="查看记录：{html.escape(str(dlv.config.get("looks") or LOOKS_DEFAULT))}"'
    return (
        f'<div id="source-banner" class="banner {dlv.source}" data-source="{dlv.source}"{where}>'
        f"{html.escape(text)}</div>"
    )


def raw_html(dlv: Deliverable) -> str:
    """DX93: each strategy book against cash, beside a simple SPY hold with the same beta,
    first on the page. Cash is the run's own ``rf`` column, as in the statistics below.
    """
    from alpha_research.backtests.reporting import raw_sharpe as rs

    many = len(dlv.runs) > 1
    body: List[List[str]] = []
    notes: List[str] = []
    for r in dlv.runs:
        d = r.daily.set_index(pd.DatetimeIndex(pd.to_datetime(r.daily["date"])))
        for b in r.books:
            name = f"{r.meta['title']} · {b.name}" if many else b.name
            line = rs.raw_sharpe_line(
                d[f"{b.id}__total"], d["rf"], d["spy__total"], book=name
            )
            line["cash"] = "本次运行自己的现金列（rf），和下面的统计量相同"
            body += [[html.escape(c) for c in row] for row in rs.rows(line, "zh")]
            notes.append(rs.note(line, "zh"))
    if not body:
        return ""
    return table(rs.WORDS["zh"]["head"], body, "real") + "".join(
        f'<p class="gray">{html.escape(n)}</p>' for n in dict.fromkeys(notes)
    )


def body_html(
    dlv: Deliverable, text: Dict[str, str], stamp: Dict[str, Any], compare: str = ""
) -> str:
    cfg, ml = dlv.config, dlv.kind == "ml"
    notes = "".join(f"<p>{html.escape(n)}</p>" for n in cfg.get("notes", []))
    seen = (
        f"<p><b>看过的数据：</b>{html.escape(cfg['seen_from'])} 起的数据已经看过，那一段的读数是描述性的。</p>"
        if cfg.get("seen_from")
        else ""
    )
    runs = dlv.runs
    caption = "；".join(
        f"{html.escape(r.meta['title'])}：标签 {html.escape(str(r.meta.get('label', '—')))} · 模型 {html.escape(str(r.meta.get('model', '—')))}"
        f" · 窗口 {r.daily['date'].iloc[0]} → {r.daily['date'].iloc[-1]}"
        for r in runs
    )
    sel = (
        '<label style="font-size:13px">逐只看：<select id="aclass"></select><select id="asset"></select></label>'
        if ml
        else ""
    )
    n = 2 if ml else 0
    parts = [
        banner_html(dlv),
        f"<main><h1>{html.escape(cfg['title'])}（{DISCLAIMER}）</h1>",
        raw_html(dlv),  # DX93: raw Sharpe against cash, first on the page
        f'<div class="warn"><p><b>{DISCLAIMER}。</b>按实际仓位，不加杠杆、不缩放；现金赚 T-bill；成本按各次运行自己的设定。</p>{notes}{seen}</div>',
        '<div class="bar"><span id="runs"></span>',
        '<label style="font-size:13px">组合 <select id="book"></select></label>',
        sel,
        '<span style="font-size:12px"><span class="sw" style="background:#2166ac"></span>做多'
        '<span class="sw" style="background:#e66101"></span>做空<span class="sw" style="background:#e6e6e6"></span>空仓</span></div>',
        f'<p class="gray">{caption}</p><p id="loading">正在解压数据和画图（几秒钟）……</p>',
    ]
    if compare:
        basis = cfg["compare_basis"]
        kinds = {basis} if isinstance(basis, str) else set(basis.values())
        whole = kinds.pop() if len(kinds) == 1 else "mixed"
        parts.append(heading("h2", "各次运行并排", whole) + why(text["compare"]) + compare)
    controls = "controls" in text
    if ml:
        parts += (
            [  # section 1 always shows shuffled-label rows beside the real readings
                heading("h2", "1. 模型质量（只看样本外）", "mixed") + '<div id="ml"></div>',
                heading("h2", "2. 从模型到目标仓位", "real") + '<div id="derivation"></div>',
            ]
        )
    parts += [
        heading("h2", f"{n + 1}. 叠放图", "real") + why(text["stacked"]),
        why(text["underlying"]) if ml else "",
        "<p><b>看什么：</b>上面板是起点为 1 的累计总收益（对数坐标），中间是每只资产的仓位，下面是回撤。灰色竖带（带编号）是 SPY 从高点跌超 15% 的每一段。"
        "框选放大，各面板一起动；底部滑块选时间段；双击还原。</p>",
        '<div id="sampled"></div>' + chart("stack", "real"),
        under_why(text) if ml else "",
        '<p id="eventlist"></p>',
        # the statistics always hold the normal-model ruler beside the real drawdowns
        heading("h2", f"{n + 2}. 统计量", "mixed") + '<div id="stats"></div>',
        (
            heading("h2", f"{n + 3}. 组合层面的对照", "control")
            + why(text["controls"])
            + '<div id="controls"></div>'
            if controls
            else ""
        ),
        heading("h2", f"{n + 3 + controls}. 关键事件案例", "real") + why(text["cases"]),
        "<p>每个事件窗口 = 高点前 63 个交易日到低点后 126 个交易日（被数据截断处会写明）。曲线在窗口起点归 1；灰带是高点到低点。</p>",
        '<div id="cases"></div>',
        f"<footer>由 ml_deliverable 构建器（{SCHEMA}）只用保存的输出生成，没有重新拟合。输入哈希 {stamp['inputs_sha256'][:16]}；"
        f"统计量与 quantstats {stamp['quantstats']['version']} 对过，最大差 {stamp['quantstats']['max_gap']:.1e}；plotly.js {stamp['plotly']}。</footer></main>",
    ]
    return "".join(parts)


def _dumps(obj) -> str:
    return json.dumps(
        obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).replace("</", "<\\/")


def _clean(obj):
    """JSON-safe: NaN and inf become null."""
    if isinstance(obj, float):
        return obj if np.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    return obj


def build(
    folder: Path, out: Optional[Path] = None, normal_paths: int = st.NORMAL_PATHS
) -> Built:
    """Load, check, compute and write the page; returns its path, size and every table it shows."""
    try:
        import plotly
        from plotly.offline import get_plotlyjs
    except ImportError as exc:
        raise BuildError(
            "plotly is not in this env (DX79: install nothing, say which package)"
        ) from exc
    dlv = load_deliverable(Path(folder))
    built = datetime.now(timezone.utc)
    if dlv.kind == "ml":
        try:
            import sklearn  # noqa: F401
        except ImportError as exc:
            raise BuildError(
                "scikit-learn is not in this env (DX79: install nothing, say which package)"
            ) from exc
    panels = page_panels(
        dlv.kind,
        compare=dlv.compare is not None,
        controls=any(r.controls is not None for r in dlv.runs),
    )
    text = it.resolve(panels, dlv.config.get("intuition"))
    events = dlv.events["events"]
    payload, numbers, checks = {}, {}, []
    packers: Dict[str, pk.Underlying] = {}
    for at, run in enumerate(dlv.runs):
        nums = run_numbers(run, events, normal_paths=normal_paths)
        checks.append(crosscheck_quantstats(run, nums["stats"]))
        nums["events"] = events
        payload[run.run_id], _ = run_payload(
            run, nums, events, text, dlv.kind, packers, at
        )
        numbers[run.run_id] = {
            k: v for k, v in nums.items() if isinstance(v, pd.DataFrame)
        }
    sha, _ = write_manifest(
        dlv.folder
    )  # inputs_manifest.json when a run keeps large inputs outside git
    stamp = {
        "schema": SCHEMA,
        "kind": dlv.kind,
        "inputs_sha256": sha,
        "plotly": plotly.__version__,
        "quantstats": {
            "version": checks[0]["version"],
            "max_gap": max(c["max_gap"] for c in checks),
        },
        "panels": {p: text[p] for p in panels},
        # where the numbers come from (G51e): a real run and the looks it read, or made-up data
        "data_source": dlv.source,
        "looks": [look.stamp() for look in dlv.looks],
        "built": built.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    # one packed blob per underlying, holding every run's series (G51c)
    under = {}
    for t, u in packers.items():
        while len(u.slots) < len(dlv.runs):
            u.run()
        under[t] = u.blob()
    for run_payload_ in payload.values():
        # the tables, model figures and case notes are text that packs about four to one (G51c)
        parts = _clean({k: run_payload_.pop(k) for k in PACKED_TEXT})
        if dlv.source == "synthetic":
            parts = fake_labels(parts)
        run_payload_["text"] = pk.packed(
            json.dumps(
                parts, ensure_ascii=False, separators=(",", ":"), allow_nan=False
            ).encode()
        )
    summary = {
        rid: _clean(n["stats"].drop(columns=["legs"]).to_dict("records"))
        for rid, n in numbers.items()
    }
    body = body_html(
        dlv, text, stamp, compare_html(dlv, numbers) if dlv.compare is not None else ""
    )
    if dlv.source == "synthetic":
        body = fake_labels(body)
    page = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<meta name="ml-deliverable" content="{SCHEMA};{dlv.kind};{stamp["inputs_sha256"]}">'
        f"<title>{html.escape(dlv.config['title'])}</title>"
        f"<style>{(STATIC / 'page.css').read_text(encoding='utf-8')}</style></head><body>"
        f"{body}"
        f'<script type="application/json" id="build-stamp">{_dumps(_clean(stamp))}</script>'
        f'<script type="application/json" id="numbers">{_dumps(summary)}</script>'
        f'<script>const SOURCE="{dlv.source}";const B85="{pk.ALPHABET}";'
        f'const PLOTLY="{pk.packed(get_plotlyjs().encode())}";'
        f"const KINDS={_dumps([[k, v.per, int(v.log)] for k, v in pk.KINDS.items()])};"
        f"const UNDER={_dumps(under)};const PAGE={_dumps(_clean(payload))};"
        f"{(STATIC / 'page.js').read_text(encoding='utf-8')}</script></body></html>\n"
    )
    size = len(page.encode()) / 1024
    if size > MAX_KB:
        raise BuildError(
            f"page is {size:,.0f} KB, above {MAX_KB:,} KB: sample the per-underlying view less often "
            "(sample_every), list fewer position_fields or drop books from the page"
        )
    target = Path(out) if out else dlv.folder / "deliverable.html"
    target.write_text(page, encoding="utf-8")
    return Built(target, size, numbers, stamp["inputs_sha256"])


# ---------------------------------------------------------------------------
# Reading a built page back (G51e): ``validate`` and the lead's check use the same items
# ---------------------------------------------------------------------------


def _fragments(text: str) -> List[str]:
    """The page's HTML: the body before the scripts, then each run's packed tables, figures and case notes."""
    out = [text.split("<script", 1)[0]]
    at = text.find("const PAGE=")
    if at < 0:
        return out
    payload, _ = json.JSONDecoder().raw_decode(text, at + len("const PAGE="))

    def strings(obj):
        if isinstance(obj, str):
            yield obj
        elif isinstance(obj, dict):
            for v in obj.values():
                yield from strings(v)
        elif isinstance(obj, list):
            for v in obj:
                yield from strings(v)

    for p in payload.values():
        if isinstance(p.get("text"), str):
            p = dict(p, **json.loads(pk.unpacked(p.pop("text"))))
        out += list(strings({k: p.get(k) for k in PACKED_TEXT}))
        # each case's two charts are drawn by the page script with the case's basis
        out += [
            f'<div class="chart" data-basis="{c.get("basis")}">' * 2
            for c in p.get("cases") or []
        ]
    return out


def check_page(
    text: str, cfg: Dict[str, Any], folder: Path
) -> List[tuple]:  # (item, passed, detail)
    """Where a built page says its numbers come from (G51e), item by item: the banner, the title, the basis of every
    section, table and chart, and for a real page the look-log rows it cites."""
    from .schema import NOT_REAL, cited_looks

    items = []
    want = str(cfg.get("data_source"))
    stamp_m = re.search(
        r'<script type="application/json" id="build-stamp">(.+?)</script>', text
    )
    stamp = json.loads(stamp_m.group(1)) if stamp_m else {}
    script = re.search(r'const SOURCE="([a-z]+)"', text)
    banner = re.search(
        r'<div id="source-banner" class="banner ([a-z]+)" data-source="([a-z]+)"[^>]*>([^<]*)</div>',
        text,
    )
    said = banner.group(3) if banner else ""
    looks = stamp.get("looks") or []
    if not banner:
        items.append(
            ("banner", False, "no source banner: rebuild with the G51e builder")
        )
    else:
        sources = {
            banner.group(1),
            banner.group(2),
            stamp.get("data_source"),
            script.group(1) if script else None,
        }
        gaps = [
            w
            for w in (
                [SYNTHETIC_MARK]
                if want == "synthetic"
                else ["真实运行", BACKTEST]
                + [str(x["row"]) for x in looks]
                + [x["commit"][:7] for x in looks]
                + [x["data_to"] for x in looks]
            )
            if w not in said
        ]
        ok = sources == {want} and not gaps
        items.append(
            (
                "banner",
                ok,
                f"'{said[:90]}'"
                + (
                    ""
                    if sources == {want}
                    else f"; says {sorted(map(str, sources))}, the spec says '{want}'"
                )
                + (f"; lacks {', '.join(gaps)}" if gaps else ""),
            )
        )
    title = re.search(r"<title>(.*?)</title>", text, re.S)
    title = html.unescape(title.group(1)) if title else ""
    if want == "synthetic":
        ok = title.startswith(SYNTHETIC_MARK)
        items.append(
            (
                "title",
                ok,
                f"'{title[:60]}'"
                + ("" if ok else f" does not start with {SYNTHETIC_MARK}"),
            )
        )
    else:
        hit = NOT_REAL.search(title)
        items.append(
            (
                "title",
                not hit,
                f"'{title[:60]}'" + (f" says '{hit.group(0)}'" if hit else ""),
            )
        )
    frags = "".join(_fragments(text))
    counts, gaps = {}, []
    for what, pattern in (
        ("tables", r"<table\b[^>]*>"),
        ("sections", r"<h2\b[^>]*>"),
        ("charts", r'<div [^>]*class="chart"[^>]*>'),
    ):
        tags = re.findall(pattern, frags)
        bad = [
            t for t in tags if not re.search(r'data-basis="(real|control|mixed)"', t)
        ]
        counts[what] = len(tags)
        if bad:
            gaps.append(f"{len(bad)} of {len(tags)} {what} without a basis")
    old = frags.count('<div class="panel"><div id=')
    if old:
        gaps.append(f"{old} charts without a basis label")
    labels = {k: frags.count(f'class="basis {k}"') for k in ("real", "control", "fake")}
    if want == "synthetic" and (
        labels["real"] or labels["control"] or not labels["fake"]
    ):
        gaps.append("a synthetic page labels everything 假数据")
    if want == "real" and labels["fake"]:
        gaps.append("a real page has 假数据 labels")
    items.append(
        (
            "basis",
            not gaps,
            "; ".join(gaps)
            or ", ".join(f"{n} {k}" for k, n in counts.items())
            + f" each declare real or control; labels {labels['real']} real, {labels['control']} control"
            + (
                f", {labels['fake']} 假数据, charts watermarked"
                if want == "synthetic"
                else ""
            ),
        )
    )
    if want == "synthetic":
        ok = not looks and cfg.get("look") is None
        items.append(
            (
                "look rows",
                ok,
                "a synthetic page cites no look"
                if ok
                else "a synthetic page cites looks",
            )
        )
        return items
    try:
        built = datetime.strptime(
            str(stamp.get("built")), "%Y-%m-%dT%H:%M:%SZ"
        ).replace(tzinfo=timezone.utc)
        now = cited_looks(folder, cfg, now=built)
        same = [x.stamp() for x in now] == looks
        items.append(
            (
                "look rows",
                same,
                (
                    f"rows {', '.join(str(x.row) for x in now)} of the look log exist, are real reads and predate "
                    f"the build ({stamp['built']})"
                )
                if same
                else f"the page cites {looks}, the spec and look log say {[x.stamp() for x in now]}: rebuild",
            )
        )
    except (
        ValueError,
        TypeError,
    ) as exc:  # SchemaError is a ValueError; a page with no build time is a TypeError
        items.append(("look rows", False, str(exc)))
    return items


__all__ = [
    "Built",
    "BuildError",
    "MAX_KB",
    "build",
    "compare_html",
    "controls_html",
    "inputs_sha256",
    "page_panels",
    "render_math",
    "run_numbers",
]
