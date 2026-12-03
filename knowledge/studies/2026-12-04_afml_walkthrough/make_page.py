# 2026-12-04: created by researcher afml-etf-meta, assignment G49 (owner decision DX68). Reads saved results only.
"""Build page.html: one self-contained page with the equity curves, positions per ETF and trades.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_walkthrough/make_page.py

Reads data/ and writes page.html; it computes nothing new from market data.
"""

from __future__ import annotations

import base64
import gzip
import html
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from plotly.subplots import make_subplots

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DATA = HERE / "data"

PRIMARY_NAME = {"trend": "趋势主信号（SMA50/200）", "reversion": "均值回归主信号（布林带）"}
BOOK_NAME = {
    "primary": "主信号本身",
    "gate_logistic": "门控·逻辑回归",
    "gate_hgb": "门控·HGB",
    "sized_logistic": "按概率定大小·逻辑",
    "sized_hgb": "按概率定大小·HGB",
    "equal_weight": "等权持有（对照）",
    "inverse_vol": "波动率倒数持有（对照）",
}
COLORS = {
    "primary": "#111827",
    "gate_logistic": "#2563eb",
    "gate_hgb": "#d97706",
    "sized_logistic": "#60a5fa",
    "sized_hgb": "#fbbf24",
    "equal_weight": "#059669",
    "inverse_vol": "#9333ea",
}
SCOPE_NAME = {"all": "全部事件", "long": "只做多事件", "short": "只做空事件"}
PERIOD_NAME = {"all": "整段样本外", "to_2021": "2006–2021", "seen_2022on": "2022–2025-09"}
NULL_NAME = {"side_asset_shuffle": "同侧同标的打散", "calendar_shift": "整体日历平移（非配对，仅参考）"}
MODEL_NAME = {"logistic": "逻辑回归", "hgb": "HGB"}


def b64gz(raw: bytes) -> str:
    return base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode()


def fig_json(fig: go.Figure) -> dict:
    return json.loads(fig.to_json())


def layout(fig: go.Figure, height: int, **kw) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=60, r=20, t=40, b=40),
        font=dict(size=12),
        **kw,
    )
    return fig


# ----------------------------------------------------------------------------- figures
def equity_figure(folder: Path, daily: pd.DataFrame, scope: str) -> go.Figure:
    dates = pd.to_datetime(daily["date"])
    draws = np.load(folder / "null_draws.npz")
    names = [n for n in BOOK_NAME if f"{scope}__{n}__total" in daily]
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.68, 0.32],
        vertical_spacing=0.04,
    )

    def weekly(values: np.ndarray, how: str = "last") -> pd.Series:
        s = pd.Series(values, index=dates)
        return getattr(s.resample("W-FRI"), how)().dropna()

    for model, colour in (("gate_logistic", "37,99,235"), ("gate_hgb", "217,119,6")):
        q = draws[f"{scope}__{model}__side_asset_shuffle__equity_q"]
        lo, mid, hi = (weekly(q[i]) for i in range(3))
        group = f"null_{model}"
        visible = True if model == "gate_logistic" else "legendonly"
        name = f"随机门 5–95%（对应{BOOK_NAME[model]}）"
        common = dict(mode="lines", legendgroup=group, visible=visible)
        fig.add_trace(
            go.Scatter(
                x=lo.index,
                y=lo.round(4),
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
                **common,
            ),
            1,
            1,
        )
        fig.add_trace(
            go.Scatter(
                x=hi.index,
                y=hi.round(4),
                line=dict(width=0),
                fill="tonexty",
                fillcolor=f"rgba({colour},0.15)",
                name=name,
                hoverinfo="skip",
                **common,
            ),
            1,
            1,
        )
        fig.add_trace(
            go.Scatter(
                x=mid.index,
                y=mid.round(4),
                line=dict(width=1, dash="dot", color=f"rgb({colour})"),
                name=f"随机门中位数（{BOOK_NAME[model]}）",
                **common,
            ),
            1,
            1,
        )
    for n in names:
        eq = np.cumprod(1 + daily[f"{scope}__{n}__total"].to_numpy())
        dd = eq / np.maximum.accumulate(np.maximum(eq, 1.0)) - 1
        e, d = weekly(eq), weekly(dd, "min")
        visible = (
            True
            if n
            in ("primary", "gate_logistic", "gate_hgb", "equal_weight", "inverse_vol")
            else "legendonly"
        )
        line = dict(color=COLORS[n], width=2.2 if n == "primary" else 1.4)
        fig.add_trace(
            go.Scatter(
                x=e.index,
                y=e.round(4),
                name=BOOK_NAME[n],
                line=line,
                legendgroup=n,
                visible=visible,
                mode="lines",
            ),
            1,
            1,
        )
        fig.add_trace(
            go.Scatter(
                x=d.index,
                y=(100 * d).round(2),
                name=BOOK_NAME[n],
                line=line,
                legendgroup=n,
                visible=visible,
                showlegend=False,
                mode="lines",
            ),
            2,
            1,
        )
    if dates.max() >= pd.Timestamp("2022-01-01"):
        fig.add_vrect(
            x0="2022-01-01",
            x1=str(dates.max().date()),
            fillcolor="#9ca3af",
            opacity=0.12,
            line_width=0,
            annotation_text="2022 起：本次之后算看过",
            annotation_position="top left",
        )
    fig.update_yaxes(title_text="净值（起点 1，含现金利息）", row=1, col=1)
    fig.update_yaxes(title_text="回撤 %", row=2, col=1)
    return layout(
        fig, 620, legend=dict(orientation="h", y=-0.08), hovermode="x unified"
    )


def auc_figure(aucs: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    years = aucs[aucs["span"].str.fullmatch(r"\d{4}") & (aucs["side"] == "both")]
    for model, colour in (
        ("logistic", COLORS["gate_logistic"]),
        ("hgb", COLORS["gate_hgb"]),
    ):
        x = years[years["model"] == model]
        fig.add_trace(
            go.Scatter(
                x=x["span"].astype(int),
                y=x["auc"].round(4),
                name=MODEL_NAME[model],
                mode="lines+markers",
                line=dict(color=colour),
            )
        )
    fig.add_hline(
        y=0.5, line_dash="dash", line_color="#6b7280", annotation_text="0.5 = 抛硬币"
    )
    return layout(fig, 300, title="逐年样本外 AUC", legend=dict(orientation="h"))


def bucket_figure(hit: pd.DataFrame) -> go.Figure:
    fig = make_subplots(
        rows=1, cols=2, subplot_titles=("做多事件", "做空事件"), shared_yaxes=True
    )
    for j, side in enumerate(("long", "short"), 1):
        for model, colour in (
            ("logistic", COLORS["gate_logistic"]),
            ("hgb", COLORS["gate_hgb"]),
        ):
            x = hit[(hit["side"] == side) & (hit["model"] == model) & (hit["n"] > 0)]
            label = [f"{a:.2f}–{b:.2f}" for a, b in zip(x["p_from"], x["p_to"])]
            fig.add_trace(
                go.Bar(
                    x=label,
                    y=x["hit_rate"].round(4),
                    name=MODEL_NAME[model],
                    marker_color=colour,
                    legendgroup=model,
                    showlegend=j == 1,
                    customdata=x["n"],
                    text=x["n"],
                    textposition="outside",
                    hovertemplate="%{x}<br>命中率 %{y:.3f}<br>n=%{customdata}",
                ),
                1,
                j,
            )
    fig.update_xaxes(categoryorder="category ascending", title_text="模型给的概率 p")
    fig.update_yaxes(title_text="实际命中率", range=[0, 1], row=1, col=1)
    return layout(fig, 340, barmode="group", legend=dict(orientation="h", y=1.18))


def importance_figure(imp: pd.DataFrame) -> go.Figure:
    features = [c for c in imp.columns if c not in ("year", "model")]
    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=[MODEL_NAME[m] for m in MODEL_NAME],
        shared_yaxes=True,
    )
    bound = float(np.nanmax(np.abs(imp[features].to_numpy()))) or 1e-6
    for j, model in enumerate(MODEL_NAME, 1):
        x = imp[imp["model"] == model]
        fig.add_trace(
            go.Heatmap(
                x=x["year"],
                y=features,
                z=(1000 * x[features].to_numpy().T).round(3),
                zmin=-1000 * bound,
                zmax=1000 * bound,
                colorscale="RdBu",
                reversescale=True,
                showscale=j == 2,
                colorbar=dict(title="×1000"),
                hovertemplate="%{y} %{x}: %{z}<extra></extra>",
            ),
            1,
            j,
        )
    return layout(fig, 340, title="特征重要性（打乱后对数损失上升 ×1000；红 = 有用，蓝 = 打乱反而更好）")


def barrier_figure(trades: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    done = trades[~trades["censored"]]
    edges = np.linspace(-0.15, 0.15, 61)
    mid = (edges[:-1] + edges[1:]) / 2
    for code, name, colour in (
        (1, "碰到止盈", "#059669"),
        (-1, "碰到止损", "#dc2626"),
        (0, "到期（时间障碍）", "#6b7280"),
    ):
        counts, _ = np.histogram(
            done.loc[done["barrier"] == code, "ret"].clip(-0.15, 0.15), edges
        )
        fig.add_trace(
            go.Bar(x=(100 * mid).round(2), y=counts, name=name, marker_color=colour)
        )
    return layout(
        fig,
        280,
        barmode="stack",
        title="每笔事件的持仓收益（按方向，成本前；两端各归到 ±15%）",
        xaxis_title="%",
        legend=dict(orientation="h"),
    )


# ----------------------------------------------------------------------------- tables
def html_table(head: list, rows: list) -> str:
    th = "".join(f"<th>{html.escape(str(h))}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def pct(x, digits=1) -> str:
    return "–" if pd.isna(x) else f"{100 * x:.{digits}f}%"


def num(x, digits=2) -> str:
    return "–" if pd.isna(x) else f"{x:.{digits}f}"


def stats_table(books: pd.DataFrame, scope: str, scaling: str, period: str) -> str:
    x = books[
        (books["scope"] == scope)
        & (books["scaling"] == scaling)
        & (books["period"] == period)
    ]
    rows = [
        [
            BOOK_NAME[r.book],
            pct(r.cagr, 2),
            pct(r.vol, 2),
            num(r.sharpe_gross),
            num(r.sharpe_net),
            pct(r.max_drawdown),
            num(r.avg_exposure),
            num(r.max_exposure),
            num(r.turnover_per_year, 1),
            pct(r.cost_per_year, 2),
            num(r.factor),
        ]
        for r in x.itertuples()
    ]
    head = [
        "组合",
        "年化总收益",
        "超额波动",
        "毛夏普",
        "净夏普",
        "最大回撤",
        "平均总敞口",
        "最大总敞口",
        "年换手",
        "年成本",
        "缩放倍数",
    ]
    return html_table(head, rows)


def lift_table(null: pd.DataFrame, scope: str, period: str) -> str:
    x = null[(null["scope"] == scope) & (null["period"] == period)]
    rows = []
    for book in [b for b in BOOK_NAME if b in set(x["book"])]:
        for kind in NULL_NAME:
            net = x[
                (x["book"] == book) & (x["null"] == kind) & (x["returns"] == "net")
            ].iloc[0]
            gross = x[
                (x["book"] == book) & (x["null"] == kind) & (x["returns"] == "gross")
            ].iloc[0]
            rows.append(
                [
                    BOOK_NAME[book],
                    NULL_NAME[kind],
                    num(net.sharpe_book),
                    num(net.lift_vs_primary),
                    num(net.null_p50),
                    f"{num(net.null_p5)} … {num(net.null_p95)}",
                    pct(net.share_of_null_below, 0),
                    num(gross.sharpe_book),
                    num(gross.lift_vs_primary),
                    pct(gross.share_of_null_below, 0),
                ]
            )
    head = [
        "组合",
        "随机对照",
        "净夏普",
        "对主信号的提升",
        "对照中位数",
        "对照 5–95%",
        "对照中低于本组合的比例",
        "毛夏普",
        "毛提升",
        "毛：低于比例",
    ]
    return html_table(head, rows)


def yearly_table(yearly: pd.DataFrame, scope: str) -> str:
    x = yearly[yearly["scope"] == scope]
    names = [b for b in BOOK_NAME if b in set(x["book"])]
    wide = x.pivot(index="year", columns="book", values="total_return")[names]
    rows = []
    for year, r in wide.iterrows():
        cells = [f"{year}{' *' if year >= 2022 else ''}"]
        for v in r:
            a = min(abs(v) / 0.25, 1) * 0.55
            colour = (
                f"rgba(5,150,105,{a:.2f})" if v >= 0 else f"rgba(220,38,38,{a:.2f})"
            )
            cells.append(f'<span style="background:{colour}">{pct(v)}</span>')
        rows.append(cells)
    return html_table(["年份（样本外）"] + [BOOK_NAME[b] for b in names], rows)


def hold_tables(hold: dict) -> str:
    out = []
    blocks = [
        (
            "with_hold",
            f"加上最短持有期（DX38）；面板 {hold['panel_etfs']} 只里 {hold['panel_etfs_with_hold']} 只带持有期",
        )
    ]
    if "only_etfs_without_hold" in hold:
        blocks.append(
            ("only_etfs_without_hold", f"只用不受持有期约束的 {hold['etfs_without_hold']} 只")
        )
    for key, title in blocks:
        rows = []
        for book, by in hold[key].items():
            for period, s in by.items():
                rows.append(
                    [
                        BOOK_NAME[book],
                        PERIOD_NAME[period],
                        pct(s["cagr"], 0),
                        num(s["sharpe_net"]),
                        pct(s["max_drawdown"], 0),
                        num(s["avg_exposure"]),
                        num(s["turnover_per_year"], 1),
                    ]
                )
        out.append(
            f"<h4>{html.escape(title)}</h4>"
            + html_table(["组合", "区间", "年化总收益", "净夏普", "最大回撤", "平均总敞口", "年换手"], rows)
        )
    return "".join(out)


def step_cards(summary: dict, metrics: dict) -> str:
    s = summary
    cards = [
        (
            "事件",
            f"{s['events']:,}",
            f"每只 ETF 每年 {s['per_etf_year']:.1f} 个；{s['censored']} 个到数据末尾还没出结果",
        ),
        (
            "样本外事件",
            f"{metrics['oos_events']:,}",
            f"{metrics['return_days'][0]} 起，{metrics['return_days'][2]:,} 个收益日",
        ),
        (
            "平均唯一性",
            f"{s['mean_uniqueness']:.2f}",
            f"有效样本约 {s['effective_n']:,.0f}（同一只 ETF 内；不含 ETF 之间的相关）",
        ),
    ]
    for side, name in (("long", "做多"), ("short", "做空")):
        b = s["by_side"][side]
        cards.append(
            (
                f"{name}事件 {b['n']:,}",
                f"{pct(b['meta_share'])} 赚钱",
                f"止盈 {pct(b['profit_take'], 0)} · 止损 {pct(b['stop'], 0)} · 到期 {pct(b['time'], 0)}；平均每笔 {pct(b['mean_return'], 2)}，持有 {b['mean_sessions_held']:.1f} 天",
            )
        )
    return (
        '<div class="cards">'
        + "".join(
            f'<div class="card"><div class="k">{a}</div><div class="v">{b}</div><div class="n">{c}</div></div>'
            for a, b, c in cards
        )
        + "</div>"
    )


# ----------------------------------------------------------------------------- blobs
def positions_blob(folder: Path) -> dict:
    z = np.load(folder / "positions.npz")
    dates = pd.to_datetime(z["dates"])
    out = {"tickers": [str(t) for t in z["tickers"]], "books": {}}
    for name in ("primary", "gate_logistic", "gate_hgb", "sized_logistic", "sized_hgb"):
        frame = pd.DataFrame(z[name].astype(np.float32), index=dates)
        week = frame.resample("W-FRI").last().dropna()
        month = frame.resample("ME").mean()
        out["weeks"] = [str(d.date()) for d in week.index]
        out["months"] = [str(d.date())[:7] for d in month.index]
        out["books"][name] = {
            "week": b64gz(week.to_numpy().T.astype(np.int8).tobytes()),
            "month": b64gz(np.round(month.to_numpy().T).astype(np.int8).tobytes()),
        }
    return out


def trades_blob(trades: pd.DataFrame) -> str:
    t = trades.sort_values(["t0", "ticker"])
    tickers = sorted(t["ticker"].unique())
    code = {k: i for i, k in enumerate(tickers)}
    cols = {
        "tickers": tickers,
        "k": [code[x] for x in t["ticker"]],
        "t0": t["t0"].tolist(),
        "t1": t["t1"].tolist(),
        "side": t["side"].astype(int).tolist(),
        "held": t["held"].astype(int).tolist(),
        "barrier": [9 if c else int(b) for b, c in zip(t["barrier"], t["censored"])],
        "ret": np.round(1e4 * t["ret"]).astype(int).tolist(),
        "pl": np.round(1000 * t["p_logistic"]).astype(int).tolist(),
        "ph": np.round(1000 * t["p_hgb"]).astype(int).tolist(),
    }
    return b64gz(json.dumps(cols, separators=(",", ":")).encode())


def primary_payload(primary: str) -> dict:
    folder = DATA / primary
    read = lambda f: pd.read_csv(folder / f)  # noqa: E731
    summary = json.loads((folder / "events_summary.json").read_text())
    metrics = json.loads((folder / "metrics.json").read_text())
    hold = json.loads((folder / "hold.json").read_text())
    daily, books, null, yearly = (
        read("daily.csv.gz"),
        read("books.csv"),
        read("null.csv"),
        read("yearly.csv"),
    )
    trades = read("trades.csv.gz")
    scopes = {}
    for scope in SCOPE_NAME:
        tables = []
        for period in [p for p in PERIOD_NAME if p in set(books["period"])]:
            tables.append(
                f"<h4>{PERIOD_NAME[period]} · 等敞口（都缩放到主信号的平均总敞口）</h4>"
                + stats_table(books, scope, "equal_gross", period)
            )
            tables.append(
                f"<h4>{PERIOD_NAME[period]} · 对随机对照的读数</h4>"
                + lift_table(null, scope, period)
            )
        tables.append(
            "<details><summary>不缩放的版本（整段样本外）</summary>"
            + stats_table(books, scope, "unscaled", "all")
            + "</details>"
        )
        scopes[scope] = {
            "figure": fig_json(equity_figure(folder, daily, scope)),
            "tables": "".join(tables),
            "yearly": yearly_table(yearly, scope),
        }
    return {
        "cards": step_cards(summary, metrics),
        "scopes": scopes,
        "auc": fig_json(auc_figure(read("auc.csv").astype({"span": str}))),
        "buckets": fig_json(bucket_figure(read("hit_rate.csv"))),
        "importance": fig_json(importance_figure(read("importance.csv"))),
        "barriers": fig_json(barrier_figure(trades)),
        "hold": hold_tables(hold),
        "positions": positions_blob(folder),
        "trades": trades_blob(trades),
    }


# ----------------------------------------------------------------------------- page
CSS = """
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif;margin:0;background:#f8fafc;color:#111827}
main{max-width:1180px;margin:0 auto;padding:20px}
h1{margin:0 0 6px;font-size:24px}h2{margin:34px 0 8px;font-size:19px}h3{font-size:15px}h4{font-size:13px;margin:16px 0 4px}
p{line-height:1.65}
.label{display:inline-block;background:#fef3c7;border:1px solid #f59e0b;border-radius:6px;padding:4px 10px;font-weight:600}
.tabs{position:sticky;top:0;background:#f8fafc;padding:10px 0;z-index:5;border-bottom:1px solid #e5e7eb}
button{border:1px solid #cbd5e1;background:#fff;border-radius:6px;padding:6px 12px;margin-right:6px;cursor:pointer;font-size:13px}
button.on{background:#111827;color:#fff;border-color:#111827}
select{padding:5px;margin-right:10px;font-size:13px}
.panel{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:10px;margin:8px 0}
.cards{display:flex;flex-wrap:wrap;gap:10px}.card{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:10px 12px;flex:1 1 200px}
.card .k{font-size:12px;color:#6b7280}.card .v{font-size:20px;font-weight:700}.card .n{font-size:12px;color:#4b5563}
.scroll{overflow-x:auto}table{border-collapse:collapse;font-size:12px;width:100%;background:#fff}
th,td{border:1px solid #e5e7eb;padding:4px 7px;text-align:right;white-space:nowrap}th{background:#f1f5f9}td:first-child,th:first-child{text-align:left}
td span{display:block;padding:0 3px}
"""

JS = r"""
const un = async b64 => {
  const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
};
const $ = id => document.getElementById(id);
const state = {primary: 'trend', scope: 'all', book: 'primary', ticker: 0, tTicker: -1, tBar: 'any', page: 0};
const cache = {};
const draw = (id, fig) => Plotly.react($(id), fig.data, fig.layout, {responsive: true, displaylogo: false});
const buttons = (id, items, key, after) => {
  const el = $(id); el.innerHTML = '';
  Object.entries(items).forEach(([k, label]) => {
    const b = document.createElement('button'); b.textContent = label; b.className = state[key] === k ? 'on' : '';
    b.onclick = () => { state[key] = k; buttons(id, items, key, after); after(); };
    el.appendChild(b);
  });
};
function showScope() {
  const s = PAGE[state.primary].scopes[state.scope];
  draw('equity', s.figure); $('tables').innerHTML = s.tables; $('yearly').innerHTML = s.yearly;
}
async function positions() {
  const P = PAGE[state.primary].positions, key = state.primary + state.book;
  if (!cache[key]) cache[key] = {
    week: new Int8Array((await un(P.books[state.book].week)).buffer),
    month: new Int8Array((await un(P.books[state.book].month)).buffer)};
  const c = cache[key], nm = P.months.length, nw = P.weeks.length;
  const z = P.tickers.map((_, i) => Array.from(c.month.subarray(i * nm, (i + 1) * nm), v => v / 100));
  const top = state.book.startsWith('sized') ? Math.max(0.02, ...z.map(r => Math.max(...r.map(Math.abs)))) : 1;
  draw('heat', {data: [{type: 'heatmap', x: P.months, y: P.tickers, z: z, zmin: -top, zmax: top, colorscale: 'RdBu', reversescale: true,
    hovertemplate: '%{y} %{x}<br>信号仓位 %{z:.2f}<extra></extra>'}],
    layout: {height: 1500, margin: {l: 60, r: 20, t: 30, b: 40}, yaxis: {autorange: 'reversed', dtick: 1, tickfont: {size: 9}},
    title: {text: '每只 ETF 的信号仓位（月均值；红 = 做空，蓝 = 做多）', font: {size: 13}}}});
  const i = state.ticker, y = Array.from(c.week.subarray(i * nw, (i + 1) * nw), v => v / 100);
  draw('line', {data: [{type: 'scatter', mode: 'lines', x: P.weeks, y: y, line: {shape: 'hv', width: 1}}],
    layout: {height: 260, margin: {l: 50, r: 20, t: 30, b: 30}, template: 'plotly_white',
    title: {text: P.tickers[i] + '：信号仓位（周末值，−1 到 1；组合权重 = 它 / 当天合格 ETF 数）', font: {size: 13}}}});
}
function selectors() {
  const P = PAGE[state.primary].positions;
  state.ticker = Math.max(0, P.tickers.indexOf('SPY'));
  $('ticker').innerHTML = P.tickers.map((t, i) => `<option value="${i}" ${i === state.ticker ? 'selected' : ''}>${t}</option>`).join('');
}
async function loadTrades() {
  const key = state.primary + 'trades';
  if (!cache[key]) cache[key] = JSON.parse(new TextDecoder().decode(await un(PAGE[state.primary].trades)));
  return cache[key];
}
async function trades(reset) {
  const T = await loadTrades();
  if (reset) {
    state.tTicker = Math.max(0, T.tickers.indexOf('SPY')); state.page = 0;
    $('tticker').innerHTML = '<option value="-1">全部 ETF</option>' +
      T.tickers.map((t, i) => `<option value="${i}" ${i === state.tTicker ? 'selected' : ''}>${t}</option>`).join('');
    $('tbar').value = state.tBar = 'any';
  }
  const rows = [];
  for (let i = T.k.length - 1; i >= 0; i--)
    if ((state.tTicker < 0 || T.k[i] === state.tTicker) && (state.tBar === 'any' || String(T.barrier[i]) === state.tBar)) rows.push(i);
  const per = 100, pages = Math.max(1, Math.ceil(rows.length / per));
  state.page = Math.min(Math.max(state.page, 0), pages - 1);
  const name = {'1': '止盈', '-1': '止损', '0': '到期', '9': '未结束'};
  const body = rows.slice(state.page * per, (state.page + 1) * per).map(i =>
    `<tr><td>${T.tickers[T.k[i]]}</td><td>${T.t0[i]}</td><td>${T.t1[i]}</td><td>${T.side[i] > 0 ? '多' : '空'}</td><td>${T.held[i]}</td>` +
    `<td>${name[T.barrier[i]]}</td><td style="color:${T.ret[i] >= 0 ? '#047857' : '#b91c1c'}">${(T.ret[i] / 100).toFixed(2)}%</td>` +
    [T.pl[i], T.ph[i]].map(p => { const q = Math.min(Math.max(p / 1000, 1e-6), 1 - 1e-6), z = (q - .5) / Math.sqrt(q * (1 - q));
      return `<td>${(p / 1000).toFixed(3)}</td><td>${p > 500 ? '做' : '不做'}</td><td>${Math.max(0, erf(z / Math.SQRT2)).toFixed(3)}</td>`; }).join('') + '</tr>').join('');
  $('trades').innerHTML = '<table><thead><tr><th>ETF</th><th>进场（收盘）</th><th>出场（收盘）</th><th>方向</th><th>天数</th><th>碰到哪个障碍</th><th>这笔盈亏（成本前）</th>' +
    '<th>p 逻辑</th><th>门控</th><th>大小</th><th>p HGB</th><th>门控</th><th>大小</th></tr></thead><tbody>' + body + '</tbody></table>';
  $('count').textContent = `${rows.length.toLocaleString()} 笔，第 ${state.page + 1} / ${pages} 页（新的在前）`;
}
function erf(x) {
  const s = Math.sign(x), a = Math.abs(x), t = 1 / (1 + 0.3275911 * a);
  return s * (1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-a * a));
}
async function showPrimary() {
  const p = PAGE[state.primary];
  $('cards').innerHTML = p.cards; $('hold').innerHTML = p.hold;
  showScope(); draw('auc', p.auc); draw('buckets', p.buckets); draw('importance', p.importance); draw('barriers', p.barriers);
  selectors(); await positions(); await trades(true);
}
async function start() {
  try {
    const code = new TextDecoder().decode(await un(PLOTLY));
    const s = document.createElement('script'); s.textContent = code; document.head.appendChild(s);
    buttons('primaries', NAMES, 'primary', showPrimary);
    buttons('scopes', SCOPES, 'scope', showScope);
    $('book').onchange = e => { state.book = e.target.value; positions(); };
    $('ticker').onchange = e => { state.ticker = +e.target.value; positions(); };
    $('tticker').onchange = e => { state.tTicker = +e.target.value; state.page = 0; trades(false); };
    $('tbar').onchange = e => { state.tBar = e.target.value; state.page = 0; trades(false); };
    $('prev').onclick = () => { state.page--; trades(false); };
    $('next').onclick = () => { state.page++; trades(false); };
    await showPrimary();
    $('loading').remove();
  } catch (err) {
    $('loading').textContent = '页面加载失败（需要较新的浏览器：Chrome、Edge、Safari 16.4+、Firefox 113+）：' + err;
  }
}
start();
"""

BODY = """<main>
<h1>AFML 元标签走通演示：104 只核心 ETF 日线</h1>
<div class="label">backtest, not holdings, not advice · 回测，不是持仓，不是建议</div>
<p>一条流水线从价格走到盈亏：CUSUM 挑出事件 → 主信号给方向 → 三重障碍看这一笔结果如何 → 元模型学"这一笔要不要做、做多大"→ 组合 → 扣成本。
这是走通演示，不是检验：没有卡、没有试验、没有结论性判定。数据只读到 2025-09-30。样本外从 2006 年起，每年用之前的数据重训。
按主人的选择，2022-01 到 2025-09 在这次运行之后算"看过了"。空头是研究持仓。图上的仓位和交易清单都是加最短持有期之前的信号仓位。</p>
<p id="loading">正在加载……</p>
<div class="tabs" id="primaries"></div>
<h2>1. 事件和标签</h2><div id="cards"></div><div class="panel"><div id="barriers"></div></div>
<h2>2. 组合净值与回撤</h2>
<p>看什么：彩色线对黑线（主信号本身）是元模型加了什么；彩色线对同色阴影是它和"保留同样多、但随机挑"有什么不同；对绿线和紫线是和单纯持有比。所有组合缩放到主信号的平均总敞口。注意缩放倍数：按概率定大小的组合原本很小，要放大约 9–19 倍（单侧读数里到约 39 倍），个别时段总敞口是净值的几倍（见表里的“最大总敞口”），回撤也随之放大。</p>
<p><b>两种随机对照都有局限，读数不能当显著性。</b>阴影是"同侧同标的打散"（方案里规定的那一种）：每一侧的保留比例和模型完全一样，但它把每个决定单独打散，而真实门控的决定是成串的，所以带子偏窄。"整体日历平移"是跑真实数据前加的第二种，用来保留这种成串；跑完趋势主信号后检查发现，它<b>没有保持每一侧的保留比例</b>（偏离模型），所以不是配对对照，只列出来，不用它下读数。看到结果后没有改对照，也没有重跑。</p>
<div id="scopes"></div><div class="panel"><div id="equity"></div></div><div id="tables"></div>
<h2>3. 逐年总收益（含现金利息，扣成本；* = 2022 起）</h2><div id="yearly"></div>
<h2>4. 元模型看起来学到了什么</h2>
<p><b>合起来的读数里混着“分多空”。</b>方向没有作为特征放进模型，但特征在多头和空头事件上分布不同：用模型给的概率去猜一笔是多还是空，AUC 约 0.73–0.77。所以要看分方向的命中率（中间这张图）和分方向的 AUC（报告里）。趋势主信号上，只看方向就猜输赢的合并 AUC 0.561，高于两个模型的 0.537 / 0.545。</p>
<div class="panel"><div id="auc"></div></div><div class="panel"><div id="buckets"></div></div><div class="panel"><div id="importance"></div></div>
<h2>5. 每只 ETF 的仓位</h2>
<p><label>组合 <select id="book"><option value="primary">主信号本身</option><option value="gate_logistic">门控·逻辑回归</option><option value="gate_hgb">门控·HGB</option><option value="sized_logistic">按概率定大小·逻辑（不缩放）</option><option value="sized_hgb">按概率定大小·HGB（不缩放）</option></select></label>
<label>折线图看哪只 <select id="ticker"></select></label></p>
<div class="panel"><div id="line"></div></div><div class="panel"><div id="heat"></div></div>
<h2>6. 交易清单（样本外事件）</h2>
<p><label>ETF <select id="tticker"></select></label><label>障碍 <select id="tbar"><option value="any">全部</option><option value="1">止盈</option><option value="-1">止损</option><option value="0">到期</option><option value="9">未结束</option></select></label>
<button id="prev">上一页</button><button id="next">下一页</button> <span id="count"></span></p>
<div class="scroll" id="trades"></div>
<h2>7. 加上最短持有期之后（只有汇总数字）</h2>
<p>持有期让一部分仓位到点也出不去，总敞口不再等于缩放目标（均值回归尤其明显）；放大过的“按概率定大小”组合在这种情况下回撤可以非常极端，读门控那两个组合更有意义。</p><div id="hold"></div>
<p>方案、代码和中文报告在同一个文件夹：plan.md、walk.py、run_walkthrough.py、walkthrough.ipynb、report.md。</p>
</main>"""


def main() -> None:
    payload = {p: primary_payload(p) for p in PRIMARY_NAME}
    js_data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace(
        "</", "<\\/"
    )
    page = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>AFML 元标签走通演示（回测，不是持仓，不是建议）</title>"
        f"<style>{CSS}</style></head><body>{BODY}"
        f'<script>const PLOTLY="{b64gz(get_plotlyjs().encode())}";'
        f"const NAMES={json.dumps(PRIMARY_NAME, ensure_ascii=False)};"
        f"const SCOPES={json.dumps(SCOPE_NAME, ensure_ascii=False)};"
        f"const PAGE={js_data};{JS}</script></body></html>\n"
    )
    (HERE / "page.html").write_text(page)
    print(f"page.html {len(page.encode()) / 1e6:.2f} MB, plotly {plotly.__version__}")


if __name__ == "__main__":
    main()
